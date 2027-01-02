"""新しい版の論点ノートの12の表を作るツールと検査（SCHEMA.md §9。2026-12-29）。

表のもと（taio/yomi-ronten/）、旧版の事項の表（teigi/jiko.tsv）、inputs-ronten.lock.json の版の入力だけから、次の表を作る。手で行を書かない。
  teigi/ronten.tsv・ronten-naka.tsv・ronten-mae.tsv・ronten-page.tsv
  taio/ronten-ichi.tsv・ronten-keika.tsv・ronten-yoin.tsv・ronten-korekara.tsv・ronten-yosan.tsv・ronten-kisai.tsv・
  ronten-suji.tsv・ronten-shiteki.tsv
あわせて、ID の台帳（taio/yomi-ronten/id-ronten.tsv・id-keika.tsv）と、表に入れなかった行の一覧（irenai.tsv）を作る。

ID の台帳は、読んでから書く。台帳にある物は台帳の ID をそのまま使い、無い物には、これまでに使った番号の最大の次から続きの番号を付ける。
台帳に在って、表のもとに無くなった物は、列 hazushita を 1 にして残し、番号を使い回さない（SCHEMA.md 9.2）。台帳のファイルが無いときだけ、
初めから番号を付ける。

論点の表には、テーマのまとめ（SCHEMA.md 9.17）のテーマの論点と、テーマのために足した論点の行も作る。もとは、taio/yomi-thema/<テーマ>/ronten.tsv。
番号は、同じ台帳（id-ronten.tsv）で、ページの論点のあとに付ける。台帳の page は「thema/<テーマ>」、kotogara は ronten.tsv の bango（2027-01-01）。
テーマの論点は、ページの表に行を持ち（種類は kadai-hoshin、説明の文は thema.tsv の setsumei、説明の文のもとは空）、テーマのために足した論点は、
論点の中に論点が入る関係の表で、テーマの論点に入る（2027-01-02）。

数値の表の komoku（数値の項目の名前）には、直しの表（taio/yomi-ronten/komoku-naoshi.tsv）を当てる（SCHEMA.md 9.10。2026-12-30）。
数値の表のもとの場所、値、引用と、出さない行の理由には suji-naoshi.tsv を、経過の表と計画の記述の表の引用などには inyo-naoshi.tsv を当てる。
全部の列が同じになった数値の行は、1つにまとめる（SCHEMA.md 9.10 の「読み直して照合した直し」。2027-01-02）。

使い方：
  python3 -B tools/ronten_hyo.py
      12の表と、上の3つのファイルを作って書く。
  python3 -B tools/ronten_hyo.py --kensa
      作り直し、コミット済みのファイルと1字も違わないことを確認し、52の検査を行う（tools/kensa.py に入っている）。違いか、止まった
      検査があれば、件数と該当を示して終了コード 1 で終わる。ファイルは書かない。

入力の場所は tools/inputs.py と同じ（環境変数 HINO_CONTEXT_INPUTS）。inputs-ronten.lock.json の SHA のファイルを
`git show <SHA>:<path>` で読むので、入力の作業ツリーの HEAD は、どの版でもよい（旧版の inputs.lock.json の版のままで動く）。
"""
import collections
import csv
import functools
import hashlib
import io
import json
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import inputs  # noqa: E402
import kakiutsushi  # noqa: E402

REPO = os.path.dirname(HERE)
LOCK_PATH = os.path.join(REPO, "inputs-ronten.lock.json")
YOMI = "taio/yomi-ronten"
THEMA = "taio/yomi-thema"                      # テーマのまとめの表のもと。フォルダ1つがテーマ1つ（tools/ronten_thema.py）
THEMA_PAGE, TEMA = "thema/", "テーマ"           # 論点の台帳の page の頭の字と、テーマの論点の行の番号
COLUMNS_THEMA = ["bango", "name", "name_jotai", "shurui", "shurui_jotai", "chu"]
# thema.tsv の列。chu までは tools/ronten_thema.py が使い、ここでは、ページの説明の文（setsumei からの3つ）を使う
COLUMNS_THEMA_TSV = ["bango", "kugiri", "kugiri_mae", "kugiri_nendo", "chu", "setsumei", "setsumei_jotai", "setsumei_chu"]
HS, SP, TD = inputs.HS, inputs.SP, inputs.TD
REPOS = (HS, TD, SP)

COLUMNS = {
    "teigi/ronten.tsv": ["id", "name", "name_jotai", "shurui", "shurui_jotai", "chu"],
    "teigi/ronten-naka.tsv": ["ue", "naka", "yomi", "chu"],
    "teigi/ronten-mae.tsv": ["mae", "saki", "wake", "yomi", "chu"],
    "teigi/ronten-page.tsv": ["id", "shu", "setsumei", "setsumei_jotai", "setsumei_moto", "chu"],
    "taio/ronten-ichi.tsv": ["jiko", "oku", "yomi", "riyu", "chu"],
    "taio/ronten-keika.tsv": ["id", "ronten", "naka", "shu", "hi", "moto", "toi", "shutai", "yoyaku", "yoyaku_jotai", "inyo",
                              "inyo_shu", "shirushi", "gian", "sanpi", "chu"],
    "taio/ronten-yoin.tsv": ["ronten", "naka", "yoin", "yoin_jotai", "moto", "chu"],
    "taio/ronten-korekara.tsv": ["ronten", "naka", "nani", "nani_jotai", "kubun", "jiki", "moto", "sonogo", "sonogo_jotai",
                                 "sonogo_moto", "ato_shiryo", "chu"],
    "taio/ronten-yosan.tsv": ["jigyo", "ronten", "naka", "yomi", "chu"],
    "taio/ronten-kisai.tsv": ["moto", "ronten", "naka", "naiyo", "naiyo_jotai", "inyo", "inyo_shu", "yomi", "chu"],
    "taio/ronten-suji.tsv": ["ronten", "naka", "komoku", "kubun", "jiten", "atai", "shurui", "moto", "inyo", "genten_kankei",
                             "genten", "genten_shogo", "ato", "dasanai", "yomi", "chu"],
    "taio/ronten-shiteki.tsv": ["moto", "ronten", "yomi", "riyu", "chu"],
}
ID_RONTEN, ID_KEIKA, IRENAI = f"{YOMI}/id-ronten.tsv", f"{YOMI}/id-keika.tsv", f"{YOMI}/irenai.tsv"
NAOSHI = f"{YOMI}/komoku-naoshi.tsv"   # 数値の項目の名前の直しの表
COLUMNS_NAOSHI = ["ronten", "komoku_mae", "atai", "komoku"]
# 数値の行の直しの表。初めの6つの列で行を決める（komoku_mae は、表のもとの名前）。moto、atai、inyo、dasanai が空の欄は、直さない
SUJI_NAOSHI = f"{YOMI}/suji-naoshi.tsv"
COLUMNS_SUJI_NAOSHI = ["ronten", "komoku_mae", "kubun", "jiten", "atai_mae", "moto_mae", "atsukai", "moto", "atai", "inyo", "dasanai", "chu"]
SUJI_ATSUKAI = ("場所", "引用", "資料", "出さない")
ONAJI_ATAI = "同じ値の計画の行が表にある"
DASANAI = (ONAJI_ATAI, "発言に値の字が無い")          # 数値の表の列 dasanai の字
# 経過と計画の記述の、引用などの直しの表。経過は id、計画の記述は ronten、moto_mae、inyo_mae で行を決める
INYO_NAOSHI = f"{YOMI}/inyo-naoshi.tsv"
COLUMNS_INYO_NAOSHI = ["hyo", "id", "ronten", "moto_mae", "inyo_mae", "atsukai", "moto", "yoyaku", "inyo"]
INYO_ATSUKAI = ("引用", "引用なし", "場所")
# 照合で合わないことが分かっていて、まだ直していない行の一覧。ji は、引用か、数値の値
NOKORI = f"{YOMI}/shogo-nokori.tsv"
COLUMNS_NOKORI = ["hyo", "ronten", "moto", "ji", "riyu"]
HAZUSHITA = "1"        # ID の台帳の列 hazushita。表のもとに無くなった物の行
COLUMNS_MOTO = {
    ID_RONTEN: ["page", "kotogara", "id", "name", "hazushita"],
    ID_KEIKA: ["id", "key", "page", "gyo", "hazushita"],
    IRENAI: ["表", "ページ", "ページの名前", "行", "理由"],
}

JOTAI = {"決定", "一致", "3人め", "分かれた", "1人", "照合", "機械"}
SHITSUMON = ("求めたことと答え", "委員会での問い")
SHU = {*SHITSUMON, "議案の説明", "討論", "計画や指摘の資料", "国や県などの動き", "住民や団体の動き", "議会の動き", "町のできごと"}
SHIRUSHI = ("新型コロナ", "物価高騰", "事業や制度の質問と答弁ではない")
KUBUN = ("行うと答えた", "検討・研究すると答えた", "時期を示した", "")
SHITEKI_MOTO = ("施策検証の指摘", "決算審査意見書の意見")
# 数値と、もとの資料との関係の6つの字。表のもとの字のまま
KONO_SHIRYO, *_ = GENTEN_KANKEI = re.findall("「(.+?)」", """
    「この資料の記載が原典」「原典につながり、値を確かめた」「原典は分かるが、値を確かめられていない」
    「発言が出どころを述べているが、資料を特定できていない」「出どころを述べていない」「その場の計算、発言者が自分で調べたもの」""")

KONO_SUCHI, = re.findall("「(.+?)」", "「この数値が原典」")          # 資料に書かれた値の行の、列 genten_shogo の字。表のもとの字のまま

SID = r"\d{10}_[^/、, :]+_\d{4}"
RX_BASHO = re.compile(rf"^({SID})(?:/(\d+)(?:-(\d+))?)?$")
RX_SHIRYO = re.compile(r"^(pt:[^/]+/[^/]+/\d+|doc:[^/]+/\d+|plan:[^/]+|(node|fh|hj|hz):[^/]+/[^/]+)$")
RX_SHORYAKU = re.compile(r"・・・+|…+|\n")
RX_GIAN = re.compile(r"(?:議第|請願第|決議案第|報第|意見書案第|発議第|認第|諮第|同意第|選第)\d+号")
RX_HATSUGENSHA = re.compile(r"議員|委員|町長|課長|主監|当局|教育長|参事|議長|次長|管理者|局長|監査|執行")


class RontenError(ValueError):
    """表のもとか入力の誤り。該当を示して止める。"""


# ---- 読む ----

def load_lock(path=LOCK_PATH):
    """新しい版の表の lock を読み、3つの入力・40桁の sha・files の形を確認する。"""
    try:
        with open(path, encoding="utf-8") as f:
            lock = json.load(f)
    except (OSError, ValueError) as e:
        raise inputs.InputError(f"{os.path.basename(path)} を読めない（{e}）")
    if not isinstance(lock, dict) or sorted(lock) != sorted(REPOS):
        raise inputs.InputError(f"{os.path.basename(path)}: 入力が {list(REPOS)} でない")
    for repo, v in lock.items():
        if not isinstance(v, dict) or sorted(v) != ["files", "sha"] or not re.fullmatch(r"[0-9a-f]{40}", str(v["sha"])) or \
                not isinstance(v["files"], list) or not all(isinstance(p, str) and p for p in v["files"]):
            raise inputs.InputError(f"{os.path.basename(path)}: {repo} の sha（40桁の16進数）か files（文字列の配列）の形が違う")
    return lock


def norm(s):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s or ""))


def danraku(text):
    return inputs.paragraphs(text)


class Nyuryoku:
    """inputs-ronten.lock.json の版の入力。作業ツリーの HEAD は確認しない（SHA を指して読むため）。"""

    def __init__(self, lock=None):
        self.inp = inputs.Inputs(lock or load_lock(), check=False)
        self.idx = {}
        for path in sorted(self.inp.files(HS, "public/data/index/*.json")):
            for r in self.inp.read_json(HS, path):
                self.idx[r["sid"]] = r
        if not self.idx:
            raise inputs.InputError(f"{HS}: 会議録の索引に発言が無い")
        self.gian = self.inp.read_json(HS, "public/data/gian.json")
        self.proceedings = self.inp.read_json(HS, "public/data/proceedings.json")
        self.plans = {os.path.basename(p)[:-5]: p for p in self.inp.files(SP, "data/plans/*.json")}
        self._honbun = {}

    def honbun(self, sid):
        """正規化した発言の本文。"""
        if sid not in self._honbun:
            self._honbun[sid] = norm(self.idx[sid]["text"])
        return self._honbun[sid]

    def basho(self, b):
        """会議録の場所の字1つが、索引の発言と段落にあるか。"""
        m = RX_BASHO.match(b)
        if not m or m.group(1) not in self.idx:
            return False
        n = len(danraku(self.idx[m.group(1)]["text"]))
        return all(1 <= int(g) <= n for g in m.groups()[1:] if g)

    def tsv(self, repo, path):
        return inputs.read_tsv(self.inp.read_bytes(repo, path), f"{repo} {path}")


def read_tsv(path, root=REPO):
    with open(os.path.join(root, path), encoding="utf-8", newline="") as f:
        return inputs.read_tsv(f.read(), path)


class Moto:
    """表のもと（taio/yomi-ronten/）と、旧版の事項の表。"""

    def __init__(self, root=REPO):
        def yomi(name):
            return read_tsv(f"{YOMI}/{name}", root)
        ichiran = yomi("page-ichiran.tsv")
        self.pages = [r["ページID"] for r in ichiran]
        self.name = {r["ページID"]: r["ページの名前"] for r in ichiran}
        self.page = {}
        for p in self.pages:
            with open(os.path.join(root, YOMI, "page", p + ".json"), encoding="utf-8") as f:
                self.page[p] = json.load(f)
        with open(os.path.join(root, YOMI, "suji.json"), encoding="utf-8") as f:
            self.suji = json.load(f)
        self.naoshi = inputs.read_tsv(yomu((NAOSHI,), root).get(NAOSHI, ""), NAOSHI, COLUMNS_NAOSHI)
        self.suji_naoshi, self.inyo_naoshi, self.nokori = (
            inputs.read_tsv(yomu((f,), root).get(f) or "\t".join(c) + "\n", f, c)
            for f, c in ((SUJI_NAOSHI, COLUMNS_SUJI_NAOSHI), (INYO_NAOSHI, COLUMNS_INYO_NAOSHI), (NOKORI, COLUMNS_NOKORI)))
        self.jiko = {r["id"]: r for r in read_tsv("teigi/jiko.tsv", root)}
        self.page_ronten = {r["page"]: r["ronten"] for r in yomi("page-ronten.tsv")}
        self.toi = {r["gyo"]: r for r in yomi("id-taio.tsv")}
        self.mae, self.ikisaki = yomi("mae-an.tsv"), yomi("ikisaki-saigo.tsv")
        self.shiteki_nashi, self.iken_nashi = yomi("shiteki-nashi.tsv"), yomi("iken-nashi.tsv")
        self.thema = {t: inputs.read_tsv(s, f, COLUMNS_THEMA) for t in sorted(os.listdir(os.path.join(root, THEMA)))
                      for f, s in yomu((f"{THEMA}/{t}/ronten.tsv",), root).items()} if os.path.isdir(os.path.join(root, THEMA)) else {}
        self.thema_tsv = {t: read_tsv(f"{THEMA}/{t}/thema.tsv", root) for t in self.thema}
        self.daicho = {f: inputs.read_tsv(s, f, COLUMNS_MOTO[f]) for f, s in yomu((ID_RONTEN, ID_KEIKA), root).items()}
        if len(self.daicho) == 1:
            raise RontenError(f"ID の台帳の片方が無い（あるのは {list(self.daicho)[0]}）。番号を付け直さずに、無いほうを戻す")


# ---- ID の台帳 ----

def daicho_key(f, r):
    """台帳の行の、物を1つに決める字。論点はページの番号と中の論点の番号、経過の行は列 key。"""
    return (r["page"], r["kotogara"]) if f == ID_RONTEN else r["key"]


def bango(f, i):
    """新しい版で付けた ID の番号。旧版の論点の ID なら None。"""
    m = re.match(r"^r(\d{5})$" if f == ID_RONTEN else r"^k(\d{6})$", i)
    return int(m.group(1)) if m else None


class Daicho:
    """ID の台帳1つ。行の順は、いまの台帳の順のまま。足した物は終わりに置く。"""

    def __init__(self, f, rows):
        self.f = f
        self.rows = {daicho_key(f, r): dict(r, hazushita=HAZUSHITA) for r in rows}   # 使った行の印は hiku で消す
        ids = [r["id"] for r in rows if bango(f, r["id"]) is not None]
        if len(self.rows) != len(rows) or kasanaru(ids):
            raise RontenError(f"{f}：台帳のキーか ID が重なっている（{kasanaru([daicho_key(f, r) for r in rows] + ids)[:5]}）")
        self.saigo = max((bango(f, i) for i in ids), default=0)

    def hiku(self, key, old="", /, **ran):
        """物の ID。old は旧版の論点の ID（あれば、それを使う）。ran は台帳の行のほかの列。"""
        r = self.rows.get(key)
        if r is None:
            if not old:
                self.saigo += 1
                old = f"r{self.saigo:05d}" if self.f == ID_RONTEN else f"k{self.saigo:06d}"
                if bango(self.f, old) is None:
                    raise RontenError(f"{self.f}：番号の桁が足りない（{old}）")
            r = self.rows[key] = {"id": old}
        elif (old and r["id"] != old) or (not old and self.f == ID_RONTEN and bango(self.f, r["id"]) is None):
            raise RontenError(f"{self.f}：台帳の ID（{r['id']}）と、表のもとの旧版の ID（{old or '無い'}）が違う（{key}）")
        r.update(ran, hazushita="")
        return r["id"]

    def narabi(self):
        return [[r[c] for c in COLUMNS_MOTO[self.f]] for r in self.rows.values()]


def keika_key(p, x, kazu):
    """経過の行の、台帳のキー。質問と答弁の番号があれば、その番号。無ければ、ページの番号、行の中身（種類、日、場所、引用。引用が空のときは
    要約）のハッシュ、同じページの同じ中身の中の順番。kazu は、ページの中で出たハッシュの数（呼ぶたびに数える）。"""
    if x.get("gyo"):
        return x["gyo"]
    naka = [x["shurui"], x.get("hi") or "", x["basho"], x.get("inyo") or x.get("naiyo") or ""]
    h = hashlib.sha256(json.dumps(naka, ensure_ascii=False).encode("utf-8")).hexdigest()[:12]
    kazu[h] += 1
    return f"{p}/{h}/{kazu[h]}"


# ---- 場所の字を ID にする ----

def narabi(b, kugiri=r"[、,;]"):
    xs = b if isinstance(b, list) else re.split(kugiri, str(b or ""))
    return [t for t in (str(x).strip() for x in xs) if t]


def is_kaigiroku(b):
    xs = b if isinstance(b, list) else [b]
    return bool(xs) and all(re.match(r"^\d{10}_", str(x or "")) for x in xs)


def shiryo_id(x):
    """資料の行 → (ID の並び, 理由)。確認した ID だけを返す。名前だけで決めた候補は返さない。"""
    k = x.get("shiryo_key") or x.get("shiryo_id") or []
    k = [k] if isinstance(k, str) else list(k)
    kekka = str(x.get("shiryo_key_kekka") or "")
    if not k or not all(RX_SHIRYO.match(t) for t in k):
        return None, "資料の ID が無いか、形が合わない"
    if "名前で" in kekka or "年度が読めない" in kekka:
        return None, "資料を名前だけで決めた（ページを確認していない）"
    return k, ""


def inyo_shu(ids):
    """引用の字の種類。もとの資料の文字が無い2つの計画は、画像から書き写した字（SCHEMA.md 9.8）。"""
    return "kakiutsushi" if any(t.startswith(("pt:sogo6/", "pt:toshimaster/")) for t in ids) else "moji"


def yomi_futari(x):
    return "一致" if "作業者2人" in str(x.get("shiryo_key_kekka") or "") else "機械"


def sid_of(i):
    return i[3:].split("/")[0]


def cell(v):
    return str(v).replace("\t", " ").replace("\r", "").replace("\n", "\\n")


def tsv_ji(columns, rows, name):
    out = ["\t".join(columns)]
    for r in rows:
        if len(r) != len(columns):
            raise RontenError(f"{name}：列の数が {len(r)}（{len(columns)} のはず）：{r[:3]}")
        out.append("\t".join(cell(v) for v in r))
    return "\n".join(out) + "\n"


def naoshi_jisho(rows):
    """数値の項目の名前の直しの表 → {(論点の ID, もとの名前, 値): 直した名前}。表の形が合わなければ止める。"""
    key = [(r["ronten"], r["komoku_mae"], r["atai"]) for r in rows]
    for wake, bad in (("論点の ID、もとの名前、値の組が重なっている", kasanaru(key)),
                      ("直した名前が空", [k for k, r in zip(key, rows) if not r["komoku"].strip()]),
                      ("直した名前が、もとの名前と同じ", [k for k, r in zip(key, rows) if r["komoku"] == r["komoku_mae"]])):
        if bad:
            raise RontenError(f"{NAOSHI}：{wake}行が {len(bad)}（{bad[:5]}）")
    return dict(zip(key, (r["komoku"] for r in rows)))


def naoshi_key(jisho, ronten, komoku, atai):
    """数値の行に使う直しのキー。値も同じ直しを、値が空の直しより先に使う。当たる直しが無ければ None。"""
    return next((k for k in ((ronten, cell(komoku), cell(atai)), (ronten, cell(komoku), "")) if k in jisho), None)


def suji_naoshi_jisho(rows):
    """数値の行の直しの表 → {行を決める6つの字: 直しの行}。表の形が合わなければ止める。"""
    key = [tuple(r[c] for c in COLUMNS_SUJI_NAOSHI[:6]) for r in rows]
    for wake, bad in (("行を決める字の組が重なっている", kasanaru(key)),
                      ("扱いの字が決まりに無い", [k for k, r in zip(key, rows) if r["atsukai"] not in SUJI_ATSUKAI]),
                      ("扱いと、直す欄が合わない", [k for k, r in zip(key, rows) if (r["atsukai"] == "出さない") != (r["dasanai"] in DASANAI)
                                         or (r["atsukai"] in ("場所", "資料")) != bool(r["moto"]) or (r["atsukai"] == "出さない") == bool(r["inyo"])])):
        if bad:
            raise RontenError(f"{SUJI_NAOSHI}：{wake}行が {len(bad)}（{bad[:5]}）")
    return dict(zip(key, rows))


def suji_naosu(d, n):
    """数値の行 d（列の名前 → 値）に、直しの行 n を当てる。資料のページをもとの場所にした行は、もとの資料との関係の列も、資料の行の形にそろえる。"""
    d.update({c: n[c] for c in ("moto", "atai", "inyo", "dasanai") if n[c]}, chu=n["chu"])
    if n["atsukai"] == "資料":
        d.update(genten_kankei=KONO_SHIRYO, genten=n["moto"], genten_shogo=KONO_SUCHI, ato="")
    return d


def inyo_naoshi_jisho(rows):
    """経過と計画の記述の直しの表 → {行を決める字: 直しの行}。表の形が合わなければ止める。"""
    key = [inyo_naoshi_key(r["hyo"], r["id"], r["ronten"], r["moto_mae"], r["inyo_mae"]) for r in rows]
    for wake, bad in (("行を決める字の組が重なっている", kasanaru(key)),
                      ("表か扱いの字が決まりに無い", [k for k, r in zip(key, rows) if r["hyo"] not in ("keika", "kisai") or r["atsukai"] not in INYO_ATSUKAI
                                            or (r["hyo"] == "keika") != bool(r["id"])]),
                      ("扱いと、直す欄が合わない", [k for k, r in zip(key, rows) if (r["atsukai"] == "引用") != bool(r["inyo"]) or (r["atsukai"] == "場所") != bool(r["moto"])])):
        if bad:
            raise RontenError(f"{INYO_NAOSHI}：{wake}行が {len(bad)}（{bad[:5]}）")
    return dict(zip(key, rows))


def inyo_naoshi_key(hyo, i, ronten, moto, inyo):
    return (hyo, i) if hyo == "keika" else (hyo, ronten, moto, cell(inyo))


def kasanari_nashi(rows):
    return [list(t) for t in dict.fromkeys(tuple(r) for r in rows)]


# ---- 作る ----

class Tsukuru:
    """12の表と、ID の対応と、入れなかった行を作る。順は、ページの一覧の順、ページの中は表のもとの並びの順。"""

    def __init__(self, moto, nyu):
        self.m, self.n = moto, nyu
        self.kazu = collections.Counter()
        self.irenai = []
        self.rid, self.ronten, self.naka_hyo = {}, [], []
        self.keika, self.shiteki, self.kid = [], [], {}
        self.inyo_naoshi, self.ateta = inyo_naoshi_jisho(moto.inyo_naoshi), set()
        self.id_ronten, self.id_keika = (Daicho(f, moto.daicho.get(f, [])) for f in (ID_RONTEN, ID_KEIKA))
        self.ronten_no_id()
        self.toi_junbi()
        self.keika_no_gyo()
        self.page_to_ichi()
        self.yoin_to_korekara()
        self.yosan_to_kisai()
        self.suji_no_gyo()
        self.shiteki_nashi()
        self.mae_no_id()
        nai = [k for k in self.inyo_naoshi if k not in self.ateta]
        if nai:
            raise RontenError(f"{INYO_NAOSHI}：当たる行が無い直しが {len(nai)}（{str(nai[:3])[:300]}）")

    def inyo_naosu(self, hyo, r, i=""):
        """経過か計画の記述の行（列の値の並び）に、引用などの直しの表を当てる。"""
        c = COLUMNS[f"taio/ronten-{hyo}.tsv"]
        d = dict(zip(c, r))
        k = inyo_naoshi_key(hyo, i, d["ronten"], d["moto"], d["inyo"])
        n = self.inyo_naoshi.get(k)
        if not n:
            return r
        if (n["ronten"], n["moto_mae"], n["inyo_mae"]) != (d["ronten"], d["moto"], cell(d["inyo"])):
            raise RontenError(f"{INYO_NAOSHI}：直す前の字が、表のもとの字と違う（{k}）")
        self.ateta.add(k)
        self.kazu[f"引用などの直しを当てた行：{hyo}：{n['atsukai']}"] += 1
        if n["atsukai"] == "場所":
            d["moto"] = n["moto"]
            d["chu"] = " ".join(t for t in (d["chu"], f"もとの場所を、{n['moto_mae']} から直した（2027-01-02）") if t)
        else:
            d["inyo"], d["inyo_shu"] = n["inyo"], d["inyo_shu"] if n["inyo"] else ""
        if n["yoyaku"]:
            d["yoyaku"], d["yoyaku_jotai"] = n["yoyaku"], "1人"
        return [d[x] for x in c]

    def nuku(self, hyo, p, nani, riyu):
        """表に入れない行を、理由を付けて一覧に出す。"""
        self.irenai.append([hyo, p, self.m.name.get(p, ""), nani, riyu])
        self.kazu[f"入れない：{hyo}：{riyu.split('（')[0]}"] += 1

    def ronten_no_id(self):
        """論点の ID。旧版の ID がある論点はその ID、無い論点は、台帳の ID か、続きの番号（r と5桁の数字）。"""
        jiko = self.m.jiko
        for p in self.m.pages:
            d, old, name = self.m.page[p], self.m.page_ronten.get(p, ""), self.m.name[p]
            if old and old not in jiko:
                raise RontenError(f"ページの論点が旧版の事項の表に無い（{p} {old}）")
            self.rid[p, None] = i = self.id_ronten.hiku((p, ""), old, page=p, kotogara="", name=name)
            if not old:
                if not d.get("ronten_shurui"):
                    raise RontenError(f"ページの論点の種類が無い（{p}）")
                self.ronten.append([i, name, d.get("namae_jotai") or "1人", d["ronten_shurui"], d.get("ronten_shurui_jotai") or "",
                                    " ".join(x for x in (d.get("namae_chu"), d.get("ronten_shurui_chu")) if x)])
            for k in d.get("kotogara") or []:
                old = k["id"] if k["id"] in jiko else ""
                self.rid[p, k["id"]] = i = self.id_ronten.hiku((p, k["id"]), old, page=p, kotogara=k["id"], name="")
                if not old:
                    if not k.get("shurui"):
                        raise RontenError(f"中の論点の種類が無い（{p} {k['id']}）")
                    self.ronten.append([i, k["namae"], "1人", k["shurui"], k.get("shurui_jotai") or "", ""])
                self.naka_hyo.append([self.rid[p, None], i, "1人", ""])
        for t, rows in self.m.thema.items():
            if [r["bango"] for r in rows if r["bango"] == TEMA] != [TEMA]:
                raise RontenError(f"{THEMA}/{t}/ronten.tsv：テーマの論点の行が1つでない")
            for r in rows:
                i = self.id_ronten.hiku((THEMA_PAGE + t, r["bango"]), page=THEMA_PAGE + t, kotogara=r["bango"], name=r["name"])
                self.ronten.append([i, *(r[c] for c in COLUMNS_THEMA[1:])])
                self.rid[THEMA_PAGE + t, r["bango"]] = i
            tema = self.rid[THEMA_PAGE + t, TEMA]
            self.naka_hyo += [[tema, self.rid[THEMA_PAGE + t, r["bango"]], "1人", ""] for r in rows if r["bango"] != TEMA]

    def naka(self, p, k):
        if k and (p, k) not in self.rid:
            self.kazu["中の論点の番号がページに無い（空にした）"] += 1
        return self.rid.get((p, k), "") if k else ""

    def basho_id(self, b):
        """会議録の場所（字か並び）→ sp の ID の並び。1つでも直せなければ None。"""
        xs = narabi(b)
        return ["sp:" + t for t in xs] if xs and all(self.n.basho(t) for t in xs) else None

    def moto_id(self, b, x):
        return self.basho_id(b) if is_kaigiroku(b) else shiryo_id(x)[0]

    # 質問と答弁の番号が無い行の、質問のまとまり

    def toi_junbi(self):
        self.kugiri = collections.defaultdict(list)
        for v in self.n.proceedings.values():
            for g in v["segments"]:
                if g.get("from") and g.get("to"):
                    (a, i), (_, j) = g["from"].rsplit("_", 1), g["to"].rsplit("_", 1)
                    self.kugiri[a].append((int(i), int(j)))
        self.toi_sid, self.toi_kugiri = collections.defaultdict(set), collections.defaultdict(set)
        for r in self.m.toi.values():
            if r["toi"]:
                for b in re.split(r"[、,]", r["basho"]):
                    s = b.strip().split("/")[0]
                    if s in self.n.idx:
                        self.toi_sid[s].add(r["toi"])
                        self.toi_kugiri[self.kugiri_of(s)].add(r["toi"])

    def kugiri_of(self, sid):
        """発言の sid → 会議録の区切り（proceedings.json の segments）。1つに決まらなければ None。"""
        a, i = sid.rsplit("_", 1)
        h = [(a, n) for n, (f, t) in enumerate(self.kugiri.get(a, ())) if f <= int(i) <= t]
        return h[0] if len(h) == 1 else None

    def toi_nashi(self, ids):
        """同じ発言の行か、同じ区切りの行の、質問のまとまりが1つに決まるときだけ、その ID。→ (ID, 決め方)"""
        sids = [sid_of(i) for i in ids if i.startswith("sp:")]
        a = set().union(*(self.toi_sid[s] for s in sids))
        if len(a) == 1:
            return a.pop(), "同じ発言の行"
        b = set().union(*(self.toi_kugiri[g] for g in {self.kugiri_of(s) for s in sids} - {None}))
        return (b.pop(), "同じ区切りの行") if not a and len(b) == 1 else ("", "")

    # 経過の行と、指摘の行

    def inyo_no_basho(self, inyo, ids):
        """引用が、場所の発言の本文にあるか。→ 足す発言の ID の並び（全部あれば空。1つに決まらない引用があれば None）。
        場所の発言に無い引用は、同じ会議のほかの発言を探し、ある発言が1つに決まるときだけ足す。"""
        ima = "".join(self.n.honbun(sid_of(i)) for i in ids)
        tasu = []
        for a in filter(None, map(norm, RX_SHORYAKU.split(inyo or ""))):
            if a in ima:
                continue
            h = [s for s in self.kaigi[ids[0][3:13]] if a in self.n.honbun(s)]
            if len(h) != 1:
                return None
            tasu.append("sp:" + h[0])
        return [t for t in dict.fromkeys(tasu) if t not in ids]

    def gian_id(self, x, shu, kai):
        """討論と議案の説明の行の、対象の議案の ID。番号が1つで、その会議の議案の一覧にあるときだけ。"""
        def bango(s):
            return list(dict.fromkeys(RX_GIAN.findall(unicodedata.normalize("NFKC", str(s or "")))))
        gs = bango(x.get("gian") or x.get("tachiba_no_taisho")) or bango(x.get("naiyo"))
        ari = {unicodedata.normalize("NFKC", a.get("no") or ""): a.get("no") for a in self.n.gian.get(kai, {}).get("agenda", [])}
        if len(gs) == 1 and gs[0] in ari:
            self.kazu[f"議案の ID を入れた：{shu}"] += 1
            return f"gi:{kai}/{ari[gs[0]]}"
        wake = "その会議の議案の一覧に無い" if len(gs) == 1 else "2つ以上ある" if gs else "行に無い"
        self.kazu[f"議案の番号が{wake}（空にした）：{shu}"] += 1
        return ""

    def keika_no_gyo(self):
        self.kaigi = collections.defaultdict(list)
        for s in self.n.idx:
            self.kaigi[s[:10]].append(s)
        kai = collections.Counter(x["gyo"] for p in self.m.pages for x in self.m.page[p]["keika"] if x.get("gyo"))
        if any(v > 1 for v in kai.values()):
            raise RontenError(f"同じ質問と答弁が2回ある（{[k for k, v in kai.items() if v > 1][:5]}）")
        for p in self.m.pages:
            kazu = collections.Counter()
            for i, x in enumerate(self.m.page[p]["keika"], 1):
                if x.get("shiteki_moto") and x.get("moto") in SHITEKI_MOTO:
                    self.shiteki.append([x["shiteki_moto"], self.rid[p, None], x.get("yomi_jotai") or "", "",
                                         x.get("shiteki_page_chu") or ""])
                    self.kid[p, i] = x["shiteki_moto"]
                    continue
                r, riyu = self.keika_1gyo(p, x)
                if r is None:
                    nani = f"行{i} {x.get('gyo') or ''} {str(x.get('naiyo') or x.get('inyo') or '')[:40]}"
                    self.nuku("keika", p, nani, riyu)
                    continue
                key = keika_key(p, x, kazu)
                self.kid[p, i] = k = self.id_keika.hiku(key, key=key, page=p, gyo=x.get("gyo") or "")
                self.keika.append(self.inyo_naosu("keika", [k, *r], k))

    def keika_1gyo(self, p, x):
        """→ (ID を除いた行, "")。表に入れない行は (None, 理由)。"""
        shu, b, chu_basho, chu_toi = x["shurui"], x["basho"], "", ""
        if shu == "決算の説明":
            shu = "議案の説明"
            self.kazu["「決算の説明」を「議案の説明」にした"] += 1
        if shu not in SHU:
            return None, f"行の種類が決まりに無い（{shu}）"
        if is_kaigiroku(b):
            ids = self.basho_id(b)
            if not ids:
                return None, f"会議録の場所を ID にできない（{str(b)[:50]}）"
            tasu = self.inyo_no_basho(x.get("inyo"), ids)
            if tasu is None:
                return None, "引用が、場所の発言にも、同じ会議のほかの1つの発言にも見つからない"
            if tasu:
                ids = ids + tasu
                chu_basho = "引用のある発言を、処理が場所に足した"
                self.kazu["引用のある発言を、場所に足した行（機械）"] += 1
        else:
            ids, riyu = shiryo_id(x)
            if not ids:
                return None, riyu
        toi = ""
        if shu in SHITSUMON and x.get("gyo"):
            toi = self.m.toi.get(x["gyo"], {}).get("toi", "")
            if not toi:
                return None, "質問のまとまりの ID を引けない"
        gian = ""
        if shu in ("討論", "議案の説明"):
            gian = self.gian_id(x, shu, ids[0][3:13] if ids[0].startswith("sp:") else "")
        if shu in SHITSUMON and not x.get("gyo"):
            toi, how = self.toi_nashi(ids)
            if not toi:
                return None, "質問と答弁の番号が無い行で、質問のまとまりの ID が1つに決まらない"
            chu_toi = f"質問のまとまりは、{how}から処理が入れた"
            self.kazu[f"質問と答弁の番号が無い行に、質問のまとまりを入れた（{how}）"] += 1
        dare = str(x.get("dare") or "")
        shutai = dare if shu in ("国や県などの動き", "住民や団体の動き") and not RX_HATSUGENSHA.search(dare) else ""
        shirushi = list(x.get("shirushi") or []) + ([SHIRUSHI[2]] if x.get("chui") else [])
        naiyo, inyo = x.get("naiyo") or "", x.get("inyo") or ""
        chu = " ".join(t for t in (x.get("naiyo_chu"), x.get("chui63"), x.get("chui"), chu_basho, chu_toi) if t)
        return [self.rid[p, None], self.naka(p, x.get("kotogara")), shu, x.get("hi") or "", ",".join(ids), toi, shutai,
                naiyo, x.get("naiyo_jotai") or ("1人" if naiyo else ""), inyo, inyo_shu(ids) if inyo else "",
                ";".join(shirushi), gian, x.get("tachiba") or "", chu], ""

    # ページと位置づけ

    def setsumei_moto(self, p):
        """説明の文ごとの、もとにした行（「行」は経過の行の並び、「記」は計画の記述の並び）を、ID にする。"""
        kijutsu, out = self.m.page[p].get("keikaku_no_kijutsu") or [], []
        for t in self.m.page[p].get("hani_ato_moto") or []:
            o = []
            for a, b in re.findall(r"(行|記)(\d+)", t):
                if a == "行":
                    v = self.kid.get((p, int(b)))
                else:
                    ids = shiryo_id(kijutsu[int(b) - 1])[0] if 1 <= int(b) <= len(kijutsu) else None
                    v = ",".join(ids) if ids else None
                if v is None:
                    self.nuku("page", p, f"説明の文のもとの {a}{b}", "もとにした行が、表に入っていない")
                else:
                    o.append(v)
            out.append(",".join(o))
        return ";".join(out)

    def page_to_ichi(self):
        self.page_hyo, self.ichi = [], []
        for p in self.m.pages:
            d, i = self.m.page[p], self.rid[p, None]
            self.page_hyo.append([i, "kadai-hoshin" if d.get("page_shu") == "課題・方針" else "jigyo", d.get("hani_ato") or "",
                                  d.get("hani_ato_jotai") or "", self.setsumei_moto(p), d.get("hani_ato_chu") or ""])
            if self.m.page_ronten.get(p):
                continue
            yomi = d.get("ichi_jotai") or ""
            if d.get("ichi_okanai"):
                self.ichi.append([i, "", yomi, d.get("ichi_okanai_riyu") or "", "置かない"])
            elif d.get("ichi"):
                self.ichi += [[i, o, yomi, (d.get("ichi_riyu") or {}).get(o, ""), ""] for o in d["ichi"]]
            else:
                raise RontenError(f"位置づけが無い（{p}）")
        for t, rows in self.m.thema_tsv.items():          # テーマの論点。説明の文は、経過の行をもとにした文ではないので、もとは空。位置づけも持たない
            if len(rows) != 1 or list(rows[0]) != COLUMNS_THEMA_TSV:
                raise RontenError(f"{THEMA}/{t}/thema.tsv：行が1つでないか、列が決まりと違う")
            r = rows[0]
            self.page_hyo.append([self.rid[THEMA_PAGE + t, TEMA], "kadai-hoshin", r["setsumei"], r["setsumei_jotai"], "", r["setsumei_chu"]])

    # 要因、これから、予算、計画の記述、数値

    def yoin_to_korekara(self):
        self.yoin, self.korekara = [], []
        riyu = "もとの場所を ID にできない（{}）"
        for p in self.m.pages:
            i = self.rid[p, None]
            for x in self.m.page[p].get("yoin") or []:
                b = x.get("basho") or []
                ids = self.moto_id(b, x)
                if not ids:
                    self.nuku("yoin", p, str(x.get("yoin"))[:40], riyu.format(str(b)[:40]))
                    continue
                self.yoin.append([i, self.naka(p, x.get("kotogara")), x["yoin"], "1人", ",".join(ids), ""])
            for x in self.m.page[p].get("korekara") or []:
                b = [x.get("basho")] + [t for t in re.split(r"[;、,]", x.get("basho_tasu") or "") if t]
                ids = self.moto_id(b, x)
                if not ids:
                    self.nuku("korekara", p, str(x.get("nani"))[:40], riyu.format(str(b)[:40]))
                    continue
                yomi, sonogo = x.get("yomi_jotai") or "", x.get("sono_go") or ""
                chu = " ".join(t for t in (x.get("nani_chu"), "時期の注：" + x["jiki_chu"] if x.get("jiki_chu") else "") if t)
                # 3人が読んでも決まらない区分は、空にする（SCHEMA.md 9.2 の状態の値）
                self.korekara.append([i, self.naka(p, x.get("kotogara")), x["nani"], yomi,
                                      "" if yomi == "分かれた" else x.get("jotai") or "", x.get("jiki") or "", ",".join(ids),
                                      sonogo, "1人" if sonogo else "", "", x.get("sono_go_shiryo") or "", chu])

    def yosan_to_kisai(self):
        self.yosan, self.kisai = [], []
        for p in self.m.pages:
            i = self.rid[p, None]
            for x in self.m.page[p].get("yosan") or []:
                ids, riyu = shiryo_id(x)
                if not ids or len(ids) != 1:
                    self.nuku("yosan", p, f"{x.get('nendo')} {x.get('jigyo')}", riyu or "予算の事業の ID が1つに決まらない")
                    continue
                self.yosan.append([ids[0], i, self.naka(p, x.get("kotogara")), yomi_futari(x), ""])
            for x in self.m.page[p].get("keikaku_no_kijutsu") or []:
                ids, riyu = shiryo_id(x)
                naiyo, inyo, old = x.get("naiyo") or "", x.get("inyo") or "", x.get("ronten") or ""
                if not ids:
                    self.nuku("kisai", p, (naiyo or inyo)[:40], riyu)
                    continue
                naka = self.rid.get((p, old), "") if old else ""
                self.kisai.append(self.inyo_naosu("kisai", [",".join(ids), i, naka, naiyo, x.get("naiyo_jotai") or ("1人" if naiyo else ""), inyo,
                                   inyo_shu(ids) if inyo else "", yomi_futari(x), f"旧版の論点 {old}" if old and not naka else ""]))

    def suji_no_gyo(self):
        self.suji = []
        jisho = naoshi_jisho(self.m.naoshi)
        ateta, irenai = set(), set()        # 当てた直しのキー。表に入れた行と、入れなかった行
        gyo_naoshi, gyo_ateta, c = suji_naoshi_jisho(self.m.suji_naoshi), set(), COLUMNS["taio/ronten-suji.tsv"]
        for q in self.m.suji:
            p, g, b, chu = q["_pid"], q.get("genten") or {}, str(q.get("basho") or ""), ""
            key = g.get("shiryo_key") or []
            genten = [t for t in key if RX_SHIRYO.match(t)]
            if is_kaigiroku(b):
                ids, riyu = self.basho_id(b), f"会議録の場所を ID にできない（{b[:40]}）"
            else:
                ids, riyu = [], f"もとの資料の ID が無い（場所：{b[:40]}）"
                if g.get("kankei") == KONO_SHIRYO:
                    ids = genten
                    plan = list(dict.fromkeys(t.split(":")[1].split("/")[0] for t in key if t.startswith(("pt:", "plan:"))))
                    if not ids and len(plan) == 1 and plan[0] in self.n.plans:
                        ids, chu = ["plan:" + plan[0]], f"資料のページは照合していない。行の字は「{b}」"
                        self.kazu["数値：資料を、計画の ID で持った行（ページは照合していない）"] += 1
            ronten, komoku, atai = self.rid[p, None], q.get("suji") or "", q.get("atai") or ""
            naoshi = naoshi_key(jisho, ronten, komoku, atai)
            if not ids:
                self.nuku("suji", p, str(q.get("suji"))[:40], riyu)
                irenai.add(naoshi)
                continue
            if naoshi:
                ateta.add(naoshi)
                komoku = jisho[naoshi]
                self.kazu[f"数値：項目の名前の直しを当てた行（{'その値の行だけの直し' if naoshi[2] else '名前ごとの直し'}）"] += 1
            d = dict(zip(c, [ronten, self.naka(p, q.get("kotogara")), komoku, q.get("kubun") or "", q.get("jiten") or "", atai,
                             q.get("shurui") or "", ",".join(ids), q.get("inyo") or "",
                             g.get("kankei") or "", ",".join(genten), g.get("shogo") or "", "1" if g.get("ato_no_shiryo") else "", "",
                             "1人", " ".join(t for t in (q.get("chu") or "", chu) if t)]))
            k = tuple(map(cell, (ronten, q.get("suji") or "", d["kubun"], d["jiten"], atai, d["moto"])))
            if k in gyo_naoshi:
                gyo_ateta.add(k)
                suji_naosu(d, gyo_naoshi[k])
                self.kazu[f"数値：行の直しを当てた行：{gyo_naoshi[k]['atsukai']}"] += 1
            self.suji.append([d[x] for x in c])
        nai = [k for k in gyo_naoshi if k not in gyo_ateta]
        if nai:
            raise RontenError(f"{SUJI_NAOSHI}：当たる数値の行が無い直しが {len(nai)}（{nai[:5]}）")
        mae = len(self.suji)
        self.suji = kasanari_nashi([[cell(v) for v in r] for r in self.suji])
        self.kazu["数値：全部の列が同じなので、1つにまとめて減った行"] = mae - len(self.suji)
        nai = [k for k in jisho if k not in ateta | irenai]
        if nai:
            raise RontenError(f"{NAOSHI}：当たる数値の行が無い直しが {len(nai)}（{nai[:5]}）")
        self.kazu["数値：項目の名前の直しのうち、表に入れなかった行にしか当たらない直し"] = len(set(jisho) & irenai - ateta)

    def shiteki_nashi(self):
        """当たるページが無い指摘と意見。"""
        for r in self.m.shiteki_nashi:
            self.shiteki.append(["/".join((r["資料のID"], r["sheet"], r["ran"], r["gyo"])), "", r["状態"], "当たるページが無い",
                                 "shiteki-nashi.tsv の n " + r["n"]])
        for r in self.m.iken_nashi:
            self.shiteki.append([f"{r['資料のID']}/{r['n']}", "", r["状態"], "当たるページが無い", "iken-nashi.tsv の n " + r["n"]])

    def mae_no_id(self):
        self.mae = []

        def saki(s):
            if s in self.m.name:
                return self.rid[s, None]
            return s if s in self.m.jiko or re.match(r"^r\d{5}$", s) else None

        for r in self.m.mae:
            if r["wake"] == "使わない":
                self.mae.append([r["mae"], "", "使わない", "1人", r["chu"] or "結び付いた質問と資料が無い"])
            elif saki(r["saki"]) is None:
                self.nuku("mae", r["saki"], r["mae"], f"移った先のページが、いまの一覧に無い（{r['wake']}）")
            else:
                self.mae.append([r["mae"], saki(r["saki"]), r["wake"], "1人", r["chu"]])
        aru = {(r[0], r[1]) for r in self.mae}          # 同じ組は「1人」の行を残し、「機械」の行を足さない（SCHEMA.md 9.5）
        for r in self.m.ikisaki:
            if r["ikisaki"] == "計画の記述":
                for t in [t for t in r["saki"].split(",") if t] or [""]:
                    if saki(t) is None:
                        self.nuku("mae", t, r["id"], "計画の記述の移った先のページが、いまの一覧に無い")
                    elif (r["id"], saki(t)) not in aru:
                        self.mae.append([r["id"], saki(t), "計画の記述", "機械", ""])

    def files(self):
        """→ {パス: ファイルの字}（12の表と、表のもとの3つ）。"""
        rows = {"teigi/ronten.tsv": self.ronten, "teigi/ronten-naka.tsv": kasanari_nashi(self.naka_hyo),
                "teigi/ronten-mae.tsv": kasanari_nashi(self.mae), "teigi/ronten-page.tsv": self.page_hyo,
                "taio/ronten-ichi.tsv": self.ichi, "taio/ronten-keika.tsv": self.keika, "taio/ronten-yoin.tsv": self.yoin,
                "taio/ronten-korekara.tsv": self.korekara, "taio/ronten-yosan.tsv": self.yosan,
                "taio/ronten-kisai.tsv": self.kisai, "taio/ronten-suji.tsv": self.suji, "taio/ronten-shiteki.tsv": self.shiteki,
                ID_RONTEN: self.id_ronten.narabi(), ID_KEIKA: self.id_keika.narabi(), IRENAI: self.irenai}
        return {f: tsv_ji(c, rows[f], f) for f, c in (COLUMNS | COLUMNS_MOTO).items()}


# ---- 検査 ----

class IdKensa:
    """もとの ID が、lock の版の入力にあるか。"""

    def __init__(self, nyu):
        self.n = nyu
        self.doc = {r["id"]: r["pages"] for r in nyu.tsv(TD, "data/sources.tsv")}
        self.pt = {(r["id"], re.sub(r"\.[A-Za-z0-9]+$", "", r["file"])): r["pages"]
                   for r in nyu.tsv(SP, "data/sources_index.tsv")}
        self.jigyo = {k: {(r["kai"], r["key"]) for r in nyu.tsv(TD, f"data/struct/hosei-{f}.tsv")}
                      for k, f in (("hj", "maru"), ("hz", "jiko"))}
        self.jigyo["fh"] = set()
        for path in nyu.inp.files(SP, "data/fuhyo/fuhyo-*.json"):
            j = nyu.inp.read_json(SP, path)
            self.jigyo["fh"] |= {(j["id"], it["key"]) for pl in j["pillars"] for it in pl["items"]}

    @staticmethod
    def page_ok(pages, n):
        """ページの数が台帳に無い資料は、ページの番号を確認しない。"""
        return not pages.isdigit() or int(pages) == 0 or 1 <= n <= int(pages)

    def ari(self, t):
        shu, _, k = t.partition(":")
        x = k.split("/")
        if shu == "sp":
            m = RX_BASHO.match(k)
            return self.n.basho(k) and (not m.group(3) or int(m.group(2)) < int(m.group(3)))
        if shu == "doc" and len(x) == 2 and x[1].isdigit():
            return x[0] in self.doc and self.page_ok(self.doc[x[0]], int(x[1]))
        if shu == "pt" and len(x) == 3 and x[2].isdigit():
            return (x[0], x[1]) in self.pt and self.page_ok(self.pt[x[0], x[1]], int(x[2]))
        if shu == "plan" and len(x) == 1:
            return x[0] in self.n.plans
        if shu == "node" and len(x) == 2:
            return x[0] in self.n.plans and f'"key": "{x[1]}"' in self.n.inp.read_text(SP, self.n.plans[x[0]])
        return len(x) == 2 and tuple(x) in self.jigyo.get(shu, ())


RX_INYO = re.compile(r"・・・+|…+")          # 引用の中の、省略の印。改行では分けない（SCHEMA.md 9.2 の「引用の照合」）
RX_CHUKI = re.compile(r"〔表[「。の]|〔このページに表またはグラフがあります|https?://|生成AIの判断")          # 引用に入ってはいけない、ツールの注の字


def inyo_norm(s):
    """引用の照合の正規化：norm に、表の欄の区切りの「|」を除くことを足したもの。"""
    return norm(s).replace("|", "")


RX_SUJI = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")


def suji_ji(s, hon=False):
    """字の中の数の集まり。続いた数字を1つの数とし、桁の区切りの「,」は除く。hon は本文か引用の字で、空白（表の欄の間）で区切った数も入れる。"""
    return {t.replace(",", "") for x in ([norm(s)] + ([unicodedata.normalize("NFKC", s)] if hon else [])) for t in RX_SUJI.findall(x)}


class Honbun:
    """もとの場所の本文。会議録の発言、資料のページ（取り出した文字の2つの層、書き写しの一致した行、計画の JSON）。"""

    def __init__(self, nyu):
        self.n, self._page, self._hon = nyu, {}, {}

    def page(self, m):
        """もとの場所1つ → 本文の字の並び（層ごと。正規化しない）。計画の ID だけの場所は、計画の JSON の字。本文を引けない場所（予算の ID など）は空。"""
        kind, _, r = m.partition(":")
        p = r.split("/")
        if kind == "plan":
            return [self.json_ji(r)] if r in self.n.plans else []
        if kind == "sp":
            return [self.n.idx[p[0]]["text"]] if p[0] in self.n.idx else []
        if kind == "doc" and len(p) == 2:
            fs = [(TD, f"data/{s}/*.txt", f"data/{s}/{p[0]}.txt") for s in ("text", "text_raw")]
        elif kind == "pt" and len(p) == 3:
            fs = [(SP, f"data/{s}/*/*.txt", f"data/{s}/{p[0]}/{p[1]}.txt") for s in ("text", "text_raw")]
        else:
            return []
        n, out = int(p[-1]), []
        for repo, pattern, path in fs:
            if path in self.n.inp.files(repo, pattern):
                t = self.n.inp.read_text(repo, path).split("\f")
                out += t[n - 1:n]
        if kind == "pt" and p[0] in kakiutsushi.KEIKAKU:
            out.append("\n".join(kakiutsushi.danraku(p[0], p[1], n) or []))
            if p[0] in self.n.plans:
                out.append(self.json_ji(p[0]))
        return [t for t in out if t.strip()]

    @functools.lru_cache(maxsize=None)
    def json_ji(self, i):
        """計画の JSON の字を、並びのままつないだもの（書き写しの計画の、表の欄の字の引用の照合に使う）。"""
        out = []

        def aruku(o):
            if isinstance(o, dict):
                o = list(o.values())
            if isinstance(o, list):
                for v in o:
                    aruku(v)
            elif o is not None:
                out.append(str(o))
        aruku(self.n.inp.read_json(SP, self.n.plans[i]))
        return "\n".join(out)

    def hon(self, moto):
        """もとの場所の並びの字 → (引けなかった場所の並び, 正規化した本文の並び)。"""
        if moto not in self._hon:
            nai, out = [], []
            for m in filter(None, re.split("[,;]", moto)):
                if m not in self._page:
                    self._page[m] = [inyo_norm(t) for t in self.page(m)]
                out += self._page[m]
                nai += [] if self._page[m] else [m]
            self._hon[moto] = (nai, out)
        return self._hon[moto]

    def aru(self, inyo, moto):
        """引用が、もとの場所の本文にあるか。省略の印で分けたそれぞれが、1つの発言かページの中に続いてあり、同じ本文の中では、その順に並ぶこと。
        本文を引けない場所があって見つからないときは None。"""
        bu = [t for t in map(inyo_norm, RX_INYO.split(inyo.replace("\\n", "\n"))) if t]
        nai, hon = self.hon(moto)

        def jun(t):
            i = 0
            for b in bu:
                i = t.find(b, i) + len(b) if t.find(b, i) >= 0 else -1
                if i < 0:
                    return False
            return True
        if any(map(jun, hon)) or ("," in moto and all(any(b in t for t in hon) for b in bu)):
            return True
        return None if nai else False

    def suji_aru(self, x):
        """数値の行の値の数字が、引用か、もとの場所の本文に、続いた数としてあるか。
        本文を引けないときと、計画の ID だけでページが無いときは None。"""
        a = suji_ji(x["atai"])
        if a <= suji_ji(x["inyo"].replace("\\n", "\n"), True):
            return True
        ms = [m for m in re.split("[,;]", x["moto"]) if m]
        if any(m.startswith("plan:") or not self.page(m) for m in ms):
            return None
        return not a - {n for m in ms for t in self.page(m) for n in suji_ji(t, True)}


def bun(s):
    """説明の文を、「。」で文に分ける。"""
    return [t for t in re.split(r"(?<=。)", s) if t.strip()]


def kasanaru(xs):
    return [k for k, v in collections.Counter(xs).items() if v > 1]


def modoru(ue):
    """中の論点 → 入る先の集まり の辞書で、たどると自分に戻る論点の並び。"""
    out = []
    for a in ue:
        mita, st = set(), list(ue[a])
        while st:
            x = st.pop()
            if x == a:
                out.append(a)
                break
            if x not in mita:
                mita.add(x)
                st += ue.get(x, ())
    return out


def komoku_kensa(moto, daicho, suji):
    """数値の表の komoku を、表のもと（suji.json）と直しの表から、別に確認する。→ (当たる行が無い直し, 名前が合わない行)
    表に入れなかった行と、1つにまとめた行があるので、表の行を、表のもとの並びの順に、論点、区分、時点、値、引用の字（数値の行の直しの表を当てたあとの字）
    で対応させる。"""
    page = {r["page"]: r["id"] for r in daicho if not r["kotogara"] and r["hazushita"] != HAZUSHITA}
    jisho = {(r["ronten"], r["komoku_mae"], r["atai"]): r["komoku"] for r in moto.naoshi}
    gyo = collections.defaultdict(list)
    for r in moto.suji_naoshi:
        gyo[tuple(r[c] for c in COLUMNS_SUJI_NAOSHI[:5])].append(r)
    atatta, chigau, n = set(), [], 0
    for q in moto.suji:
        i, mae, atai, kubun, jiten, inyo = (cell(x or "") for x in (page.get(q["_pid"]), *(q.get(c) for c in ("suji", "atai", "kubun", "jiten", "inyo"))))
        key = (i, mae, atai) if (i, mae, atai) in jisho else (i, mae, "")
        atatta.add(key)
        r = suji[n] if n < len(suji) else None
        if r and any([i, x["atai"] or atai, kubun, jiten, x["inyo"] or inyo] == [r[c] for c in ("ronten", "atai", "kubun", "jiten", "inyo")]
                     for x in [*gyo[i, mae, kubun, jiten, atai], dict(atai="", inyo="")]):
            if r["komoku"] != jisho.get(key, mae) and n and [r[c] for c in ("ronten", "atai", "kubun", "jiten", "inyo")] == [
                    suji[n - 1][c] for c in ("ronten", "atai", "kubun", "jiten", "inyo")] and suji[n - 1]["komoku"] == jisho.get(key, mae):
                continue          # 前の行にまとめた行
            n += 1
            if r["komoku"] != jisho.get(key, mae):
                chigau.append((i, r["komoku"], "作るはずの名前", jisho.get(key, mae)))
    return [k for k in jisho if k not in atatta], chigau + [(r["ronten"], r["komoku"], "表のもとに無い") for r in suji[n:]]


def kensa_zenbu(files, moto, nyu):
    """12の表と ID の台帳の字（files）の検査 → [(検査の名前, 合わない所の並び)]（52）。"""
    jiko = moto.jiko
    T = {f: inputs.read_tsv(files[f], f) for f in COLUMNS if f in files}
    ck = [("表が12ある", [f for f in COLUMNS if f not in files])]
    if ck[0][1]:
        return ck
    R, NK, MA, PG = (T[f"teigi/ronten{x}.tsv"] for x in ("", "-naka", "-mae", "-page"))
    IC, KE, YO, KO, YS, KI, SU, ST = (T[f"taio/ronten-{x}.tsv"] for x in
                                      ("ichi", "keika", "yoin", "korekara", "yosan", "kisai", "suji", "shiteki"))
    name = {i: r["name"] for i, r in jiko.items()} | {r["id"]: r["name"] for r in R}
    atarashii = {r["id"] for r in R}
    page = [r["id"] for r in PG]
    daicho = [r for r in inputs.read_tsv(files[ID_RONTEN], ID_RONTEN) if r["page"].startswith(THEMA_PAGE) and r["hazushita"] != HAZUSHITA]
    tema = {r["id"] for r in daicho if r["kotogara"] == TEMA}          # テーマの論点
    pset, naka, kumi = set(page), {r["naka"] for r in NK}, {(r["ue"], r["naka"]) for r in NK}

    # 論点と、論点の中に論点が入る関係
    ids = [r["id"] for r in R]
    ck.append(("論点の ID の形と重なり", [i for i in ids if not re.match(r"^r\d{5}$", i) or i in jiko] + kasanaru(ids)))
    ck.append(("論点の名前、種類、状態", [r["id"] for r in R if not r["name"].strip() or r["shurui"] not in
                                ("kadai", "torikumi", "atai") or r["name_jotai"] not in JOTAI or r["shurui_jotai"] not in JOTAI]))
    ck.append(("「決定」の名前には、注に日付がある",
               [r["id"] for r in R if r["name_jotai"] == "決定" and not re.search(r"\d{4}-\d{2}-\d{2}", r["chu"])]))
    ck.append(("ページの論点は、論点の表か旧版の表にあり、重ならない", [i for i in page if i not in name] + kasanaru(page)))
    ck.append(("関係の表の両端が論点で、同じ組が無く、自分に入らない",
               [(r["ue"], r["naka"]) for r in NK if r["ue"] not in name or r["naka"] not in name or r["ue"] == r["naka"]]
               + kasanaru((r["ue"], r["naka"]) for r in NK)))
    ue, naka_no = collections.defaultdict(set), collections.defaultdict(list)
    for r in NK:
        ue[r["naka"]].add(r["ue"])
        naka_no[r["ue"]].append(name.get(r["naka"]))
    ck.append(("たどると自分に戻る並びが無い", modoru(ue)))
    ck.append(("入る先は、ページを持つ論点", [r["ue"] for r in NK if r["ue"] not in pset]))
    ck.append(("同じ論点に入る論点どうしで、名前が重ならない", [(u, k) for u, v in naka_no.items() for k in kasanaru(v)]))
    ck.append(("新しい ID のページの論点どうしで、名前が重ならない", kasanaru(name[i] for i in page if i in atarashii)))

    # 旧版の論点の行き先
    mae = collections.defaultdict(set)
    for r in MA:
        mae[r["mae"]].add(r["wake"])
    ck.append((f"旧版の論点 {len(jiko)} の全部に、行き先が1つある",
               [(i, sorted(mae.get(i, ()))) for i in jiko
                if (i in pset) + (i in naka) + (i in mae) != 1 or len(mae.get(i, ())) > 1]))
    ck.append(("前の ID と移った先の表の形",
               [(r["mae"], r["saki"]) for r in MA if r["mae"] not in jiko or r["yomi"] not in JOTAI
                or r["wake"] not in ("まとめた", "分かれた", "計画の記述", "使わない") or (r["wake"] == "使わない") != (not r["saki"])
                or (r["saki"] and r["saki"] not in name) or (r["wake"] == "使わない" and not r["chu"])]))
    ck.append(("移った先は、新しい版で使う論点", [(r["mae"], r["saki"]) for r in MA if r["saki"] and r["saki"] not in pset | naka]))

    # ページの説明の文と、位置づけ
    kisai_moto = {r["moto"] for r in KI}
    moto_ari = {r["id"] for r in KE} | {r["moto"] for r in ST} | kisai_moto | {t for m in kisai_moto for t in m.split(",")}
    ck.append(("ページの種類と説明の文の状態", [r["id"] for r in PG if r["shu"] not in ("jigyo", "kadai-hoshin") or not r["setsumei"]
                                   or r["setsumei_jotai"] not in JOTAI]))
    ck.append(("説明の文は4文まで、250字まで",
               [r["id"] for r in PG if len(bun(r["setsumei"])) > 4 or len(r["setsumei"]) > 250]))
    ck.append(("説明の文のもとの並びの数が、文の数と同じ（テーマの論点は、もとが空）",
               [r["id"] for r in PG if (bool(r["setsumei_moto"]) if r["id"] in tema else len(r["setsumei_moto"].split(";")) != len(bun(r["setsumei"])))]))
    ck.append(("説明の文のもとが、経過の行、指摘、計画の記述のどれかにある",
               [(r["id"], t) for r in PG for b in r["setsumei_moto"].split(";") if b not in kisai_moto
                for t in b.split(",") if t and t not in moto_ari]))
    ck.append(("説明の文のどの文にも、もとがある（テーマの論点を除く）", [r["id"] for r in PG if r["id"] not in tema and not all(r["setsumei_moto"].split(";"))]))
    ichi = {r["jiko"] for r in IC}
    ck.append(("位置づけは、新しい ID のページの論点の全部にあり、旧版の ID とテーマの論点には無い", sorted((pset & atarashii) - tema ^ ichi)))
    ck.append(("位置づけの置く先の形（丸数字と基本施策、または「置かない」）",
               [(r["jiko"], r["oku"]) for r in IC if r["yomi"] not in JOTAI or not
                (re.match(r"^[①-㉞](\(\d+\))?$", r["oku"]) or (not r["oku"] and r["chu"] == "置かない" and r["riyu"]))]))
    ck.append(("位置づけは1ページに3つまで", [k for k, v in collections.Counter(r["jiko"] for r in IC).items() if v > 3]))

    # 経過の行
    idk = IdKensa(nyu)

    def moto_nai(f, col="moto"):
        return [(f, t) for r in T[f"taio/ronten-{f}.tsv"] for t in r[col].split(",") if not idk.ari(t)]

    kid = [r["id"] for r in KE]
    shitsumon = [r for r in KE if r["shu"] in SHITSUMON]
    ck.append(("経過の行の ID の形と重なり", [i for i in kid if not re.match(r"^k\d{6}$", i)] + kasanaru(kid)))
    ck.append(("経過の行のもとの場所が、入力にある（発言と段落、資料とページ）", moto_nai("keika")))
    ck.append(("経過の行の種類、日、状態",
               [r["id"] for r in KE if r["shu"] not in SHU or not re.match(r"^(\d{4}(-\d{2}(-\d{2})?)?)?$", r["hi"])
                or (r["yoyaku"] and r["yoyaku_jotai"] not in JOTAI) or r["inyo_shu"] not in ("", "moji", "kakiutsushi")
                or bool(r["inyo"]) != bool(r["inyo_shu"]) or r["sanpi"] not in ("", "賛成", "反対")]))
    ck.append(("どの表でも、論点はページの論点で、中の論点はそのページに入っている",
               [(r["ronten"], r.get("naka")) for t in (KE, YO, KO, YS, KI, SU, ST) for r in t if r["ronten"] and
                (r["ronten"] not in pset or (r.get("naka") and (r["ronten"], r["naka"]) not in kumi))]))
    ck.append(("質問と答弁の行に、質問のまとまりの ID があり、入力にある",
               [r["id"] for r in shitsumon if not re.match(r"^(iq|sq|sp):", r["toi"]) or sid_of(r["toi"]) not in nyu.idx]))
    ck.append(("質問のまとまりの ID は、質問と答弁の行だけにある", [r["id"] for r in KE if r["toi"] and r["shu"] not in SHITSUMON]))
    gian = {f"gi:{k}/{a.get('no')}" for k, v in nyu.gian.items() for a in v.get("agenda", [])}
    ck.append(("議案の ID が、議案の一覧にある", [r["id"] for r in KE if r["gian"] and r["gian"] not in gian]))

    def inyo_nai(r):
        t = "".join(nyu.honbun(sid_of(i)) for i in r["moto"].split(",") if i.startswith("sp:") and sid_of(i) in nyu.idx)
        return r["moto"].startswith("sp:") and any(norm(a) not in t for a in RX_SHORYAKU.split(r["inyo"].replace("\\n", "\n")))

    ck.append(("会議録の引用が、もとの場所の発言の本文にある", [r["id"] for r in KE if inyo_nai(r)]))
    ck.append(("印の字", [r["id"] for r in KE for s in r["shirushi"].split(";") if s and s not in SHIRUSHI]))

    # ほかの表
    ck.append(("要因、これから、数値、計画の記述、予算のもとの ID が、入力にある",
               moto_nai("yoin") + moto_nai("korekara") + moto_nai("suji") + moto_nai("kisai") + moto_nai("yosan", "jigyo")))
    ck.append(("予算の ID は、fh、hj、hz、node のどれか1つ",
               [r["jigyo"] for r in YS if not re.match(r"^(fh|hj|hz|node):[^,]+$", r["jigyo"])]))
    ck.append(("これからの区分と状態", [r["nani"][:20] for r in KO if r["kubun"] not in KUBUN or r["nani_jotai"] not in JOTAI
                               or (not r["kubun"]) != (r["nani_jotai"] == "分かれた")]))
    ck.append(("数値のもとの資料との関係は6つのどれかで、値が空でない",
               [r["komoku"][:20] for r in SU if r["genten_kankei"] not in GENTEN_KANKEI or not r["atai"]]))
    ck.append(("指摘の表の形（ページが無い行には理由がある）",
               [r["moto"] for r in ST if not r["moto"] or not (r["ronten"] or r["riyu"]) or r["yomi"] not in JOTAI
                or (r["ronten"] and r["ronten"] not in pset)] + kasanaru((r["moto"], r["ronten"]) for r in ST)))
    sagyo = re.compile(r"^([JKMNPQRSYZ]\d{2,3}[A-Z]?|[A-Z]\d{2}|(t|s|h|mh|r\dh)\d+-)")
    ck.append(("どの表にも、作業場所の番号（ページの番号、質問と答弁の番号）が無い",
               [(f, r[c]) for f, rows in T.items() for r in rows for c in ("id", "ue", "naka", "ronten", "saki", "jiko", "toi")
                if sagyo.match(r.get(c) or "") and r[c] not in jiko]))
    ck.append(("どの行も、列の数が見出しと同じ（セルにタブと改行が無い）",
               [(f, n) for f in COLUMNS for n, line in enumerate(files[f].split("\n")[:-1], 1)
                if line.count("\t") != len(COLUMNS[f]) - 1 or "\r" in line or (n == 1 and line.split("\t") != COLUMNS[f])]))
    D = {f: inputs.read_tsv(files[f], f, COLUMNS_MOTO[f]) for f in (ID_RONTEN, ID_KEIKA)}
    ima = {f: [r for r in rows if r["hazushita"] != HAZUSHITA] for f, rows in D.items()}
    gyo = [r["gyo"] for r in ima[ID_KEIKA] if r["gyo"]]
    ck.append((f"1つの質問と答弁は、1回だけ置かれている（{len(gyo)}）", kasanaru(gyo)))

    # ID の台帳
    no = {f: [b for b in (bango(f, r["id"]) for r in rows) if b is not None] for f, rows in D.items()}
    ck.append(("台帳の ID に重なりが無い（旧版の ID は、2つ以上のページに入る論点があるので除く）",
               [(f, n) for f in D for n in kasanaru(no[f])]))
    ck.append(("台帳のキーに重なりが無い", [(f, k) for f, rows in D.items() for k in kasanaru(daicho_key(f, r) for r in rows)]))
    ck.append(("表に出る ID が全部、台帳に、外していない物としてある",
               sorted((set(ids) | pset | naka) - {r["id"] for r in ima[ID_RONTEN]})
               + sorted(set(kid) - {r["id"] for r in ima[ID_KEIKA]})))
    ck.append(("台帳の番号に抜けが無く、印の字が正しい（外した物の行を消していない）",
               [(f, n) for f in D for n in sorted(set(range(1, max(no[f], default=0) + 1)) - set(no[f]))]
               + [(f, r["id"]) for f, rows in D.items() for r in rows if r["hazushita"] not in ("", HAZUSHITA)]))

    # 数値の項目の名前
    nai, chigau = komoku_kensa(moto, D[ID_RONTEN], SU)
    ck.append((f"数値の項目の名前の直しの表の、どの行（{len(moto.naoshi):,}）にも、当たる数値の行がある", nai))
    ck.append(("数値の項目の名前が、表のもとの名前に直しの表を当てたものと同じ", chigau))

    # 前の ID と移った先の対は、1つが1行（読みの状態などが違っても、2行にしない）
    ck.append(("前の ID と移った先の表に、同じ mae と saki の組が2行無い", kasanaru((r["mae"], r["saki"]) for r in MA)))

    # テーマの論点と、テーマのために足した論点
    tasu = {(t, r["id"]) for t in tema for r in daicho if r["kotogara"] != TEMA and r["page"] == next(x["page"] for x in daicho if x["id"] == t)}
    ck.append(("テーマの論点に、ページの種類が kadai-hoshin の行があり、中に、テーマのために足した論点の全部が入り、ほかの論点が入らず、経過などの行が付かない",
               sorted(tema - {r["id"] for r in PG if r["shu"] == "kadai-hoshin"}) + sorted(tasu ^ {k for k in kumi if k[0] in tema})
               + [(f, r["ronten"]) for f, rows in T.items() for r in rows if r.get("ronten") in tema]))

    # 数値と引用の、もとの資料との照合（2027-01-02）。まだ直していない行の一覧（shogo-nokori.tsv）にある行だけが、合わないままでよい
    hon, nokori = Honbun(nyu), {tuple(r[c] for c in COLUMNS_NOKORI[:4]) for r in moto.nokori}
    dasu = [r for r in SU if not r["dasanai"]]
    awanai = {("suji-atai", r["ronten"], r["moto"], r["atai"]) for r in dasu if hon.suji_aru(r) is False}
    ck.append(("数値の値の数字が、引用か、もとの場所の発言か資料のページに、続いた数としてある",
               sorted(awanai ^ {k for k in nokori if k[0] == "suji-atai"})))
    awanai = {(h, r["ronten"], r["moto"], r["inyo"]) for h, rows in (("keika", KE), ("kisai", KI), ("suji", dasu)) for r in rows
              if r["inyo"] and hon.aru(r["inyo"], r["moto"]) is not True}
    ck.append(("引用が、もとの場所の発言か資料のページに、続いた並びである（省略の印の所だけで分ける）",
               sorted(awanai ^ {k for k in nokori if k[0] != "suji-atai"})))
    ck.append(("引用に、ツールの注の字が無い",
               [(h, r["ronten"], r["inyo"][:40]) for h, rows in (("keika", KE), ("kisai", KI), ("suji", SU)) for r in rows if RX_CHUKI.search(r["inyo"])]))
    ck.append(("数値の表に、全部の列が同じ行が無い", kasanaru(tuple(r.values()) for r in SU)))
    keikaku = {tuple(r[c] for c in ("ronten", "naka", "komoku", "jiten", "atai")) for r in dasu if r["moto"].startswith(("pt:", "plan:"))}
    ck.append(("出さない数値の行に、決まりの理由があり、「同じ値の計画の行」が、出す行にある",
               [(r["komoku"], r["dasanai"]) for r in SU if r["dasanai"] and (r["dasanai"] not in DASANAI or r["dasanai"] == ONAJI_ATAI and
                tuple(r[c] for c in ("ronten", "naka", "komoku", "jiten", "atai")) not in keikaku)]))
    ck.append(("資料のページをもとの場所とする数値の行は、発言よりあとの資料につないだ印を持たず、計画の行には引用がある",
               [(r["komoku"], r["moto"]) for r in SU if r["moto"].startswith(("pt:", "doc:")) and (r["ato"] or (r["moto"].startswith("pt:") and not r["inyo"]))]))
    return ck


def chigai(tsukutta, aru):
    """作り直した字と、コミット済みの字の違い → 説明の並び。"""
    out = []
    for f, s in tsukutta.items():
        if aru.get(f) is None:
            out.append(f"{f}：ファイルが無い")
        elif aru[f] != s:
            a, b = aru[f].split("\n"), s.split("\n")
            gyo = [n for n, (x, y) in enumerate(zip(a, b), 1) if x != y] or [min(len(a), len(b)) + 1]
            out.append(f"{f}：違う行 {len(gyo) + abs(len(a) - len(b))}（最初は {gyo[0]} 行目。"
                       f"コミット済み {len(a) - 2} 行、作り直し {len(b) - 2} 行）")
    return out


def yomu(files, root=REPO):
    out = {}
    for f in files:
        path = os.path.join(root, f)
        if os.path.exists(path):
            with open(path, encoding="utf-8", newline="") as fh:
                out[f] = fh.read()
    return out


def kensa(moto, nyu, out=sys.stdout):
    files = Tsukuru(moto, nyu).files()
    aru = yomu(files)
    chi = chigai(files, aru)
    print(f"作り直しとの違い：{len(chi)} 件（ファイル {len(files)}）", file=out)
    for c in chi:
        print(f"  - {c}", file=out)
    if any(f not in aru for f in (ID_RONTEN, ID_KEIKA)):
        print("止めた：ID の台帳が無い", file=out)
        return 1
    ck = kensa_zenbu(aru, moto, nyu)
    ng = [n for n, (_, bad) in enumerate(ck, 1) if bad]
    for n, (name, bad) in enumerate(ck, 1):
        print(f"{n:2d} {f'止まった（{len(bad)}）' if bad else '通った'} {name}", file=out)
        for b in bad[:5]:
            print(f"     {str(b)[:160]}", file=out)
    if chi or ng:
        print(f"止めた：コミット済みのファイルと違うもの {len(chi)}、止まった検査 {len(ng)}（{ng}）", file=out)
        return 1
    print(f"新しい版の論点ノートの表 {len(COLUMNS)} は、作り直したものと同じ。検査 {len(ck)} は全部通った", file=out)
    return 0


def kaku(moto, nyu, root=REPO):
    t = Tsukuru(moto, nyu)
    for f, s in t.files().items():
        with io.open(os.path.join(root, f), "w", encoding="utf-8", newline="") as fh:
            fh.write(s)
        print(f"{f}：{s.count(chr(10)) - 1} 行")
    print(f"新しい ID の論点 {len(t.ronten)}、経過の行の ID {len(t.keika)}、入れなかった行 {len(t.irenai)}")
    for d in (t.id_ronten, t.id_keika):
        print(f"{d.f}：最後の番号 {d.saigo}、外した物 {sum(r['hazushita'] == HAZUSHITA for r in d.rows.values())}")
    for k, v in sorted(t.kazu.items()):
        print(f"  {k} {v}")
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv not in ([], ["--kensa"]):
        print("使い方：python3 -B tools/ronten_hyo.py [--kensa]", file=sys.stderr)
        return 2
    csv.field_size_limit(1 << 24)
    try:
        moto, nyu = Moto(), Nyuryoku()
        return kensa(moto, nyu) if argv else kaku(moto, nyu)
    except (RontenError, inputs.InputError, OSError) as e:
        print(f"止めた：{e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
