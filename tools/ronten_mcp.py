"""新しい版の論点ノートの MCP の応答（docs/mcp.md 7節、docs/design.md 4節の「新しい版の MCP の応答」。2027-01-02）を作る。

  python3 -B tools/ronten_mcp.py                 応答を作る
  python3 -B tools/ronten_mcp.py --kensa         作り直して、検査する（tools/kensa.py に入っている）
  python3 -B tools/ronten_mcp.py --search 言葉 [番号]   search の応答を出す（ほかのツールは tools/hiku.py --json で引く）

出力は build/mcp-ronten/outou.json.gz（コミットしない）。公開している MCP（mcp/data/ と mcp/src/）には何も書かない。
材料は、新しい版の表（SCHEMA.md §9）と inputs-ronten.lock.json の版の入力（読み方と名前の引き方は tools/ronten_gamen.py の Data、
テーマのまとめは tools/ronten_gamen_thema.py の Thema）、旧版の表のうち一般質問の質問項目と分野の表（taio/bunya.tsv）、
旧版の応答（mcp/data/outou.json.gz。引き継ぐ応答と節を、字を変えずに写す）。
応答の言葉は docs/design.md 3節の表から読み、ここに書かない。応答の分け方は tools/build_mcp.py の Outou を使う。
表の字（要約、引用、数値など）は、変えずに出す。引用の中の、もとの資料の改行だけは、1つのものはつなげ、2つ以上続くものは改行にする。
"""
import argparse
import collections
import functools
import hashlib
import html
import json
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_bunya as bb  # noqa: E402
import build_mcp as bm  # noqa: E402
import build_note as bn  # noqa: E402
import build_suji as bs  # noqa: E402
import inputs  # noqa: E402
import jiko  # noqa: E402
import ronten_gamen as rg  # noqa: E402
import ronten_gamen_thema as rt  # noqa: E402
import ronten_hyo as rh  # noqa: E402
import shogo  # noqa: E402

REPO = os.path.dirname(HERE)
OUT = os.path.join(REPO, "build", "mcp-ronten", "outou.json.gz")
MAE_PATH = bm.OUT_PATH                     # 旧版の応答
HEAD_RM = "| ID | 応答の文 | データの側 |"   # docs/design.md 3節の、新しい版の MCP の言葉の表
VERSION = "0.2.0"
JOGEN = bm.JOGEN
BUN_MAX, BUN_CHUI = 20_000, 18_000         # 応答の文の数：Cloudflare に置けるファイルの数の上限（docs/mcp.md 5節）と、注意を出す数
SKILL_SETSU = "## 5. "                     # SKILL.md の、新しい版の MCP の応答を読むときの節
E, S, tomeru = bn.E, bn.S, rg.tomeru
PAGE = bm.TSUZUKI
MAE_TOOL = ("item", "facility", "review")  # 旧版の応答を全部写すツール
MAE_THEMA = ("hoiku", "kaigo", "kokyo", "chiiki")
THEMA_SETSU = ("町内の施設", "施設の一覧", "項目の一覧")      # 旧版のテーマの応答から写す節（見出しの字）
FIELD_SETSU = ("めざす姿", "第6次日野町総合計画後期基本計画（素案）", "関連する個別計画", "指標と目標値", "町の検証（総合戦略の施策検証結果報告書）")
DOC_SETSU = ("ほかの資料について書いている文", "この資料について書いている、ほかの資料の文", "この資料に掲載されている項目", "資料の表の一覧")
SHIRUSHI = {"corona": ("rg-shirushi-1", "rg-corona"), "bukka": ("rg-shirushi-2", "rg-bukka")}
NASHI = "nashi"                            # field：分野に分類していない事業・制度
KENSAKU = 20                               # search の1回の件数
TOOLS = bm.TOOLS + (
    ("question", (("question", "string", True), (PAGE, "integer", False))),
    ("search", (("search", "string", True), (PAGE, "integer", False))))
RX_IKARI = re.compile(r'<i n="([^"]*)"></i>')         # 目次の番号を引くために、見出しに付けておく印
TSUZUKU = '<i n=""></i>'                              # 同じ見出しの、次の項目のブロックの頭に付けておく印
RX_GYO = r"（行：([a-z]+:?[0-9]+)）"
RX_ID = re.compile(r"(theme|issue|item|facility|document|event|field|review|question)：([^（）、\s]+(?:\([^()]*\))?[^（）、\s]*)）")


# ---- 言葉 ----

def read_rm(path=bs.DESIGN_PATH):
    """docs/design.md 3節の、新しい版の MCP の言葉の表 → (ID → 文, データの側の名前 → {値: ID})。"""
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()
    s = next((i for i, x in enumerate(lines) if x.startswith(bs.SETSU3)), len(lines))
    e = next((j for j in range(s + 1, len(lines)) if lines[j].startswith("## ")), len(lines))
    bun, data = {}, {}
    for k, (t, d) in bs._table(lines[s:e], HEAD_RM, 3, path).items():
        if not k.startswith("rm-"):
            tomeru(f"新しい版の MCP の言葉の ID が rm- で始まらない（{k}）")
        bun[k] = t
        m = re.fullmatch(r"([^「」]+)「([^「」]*)」", d)
        if m:
            data.setdefault(m.group(1), {})[m.group(2)] = k
        elif d != "－":
            tomeru(f"新しい版の MCP の言葉の表の、データの側の形が違う（{k}：{d}）")
    return bun, data


def read_instructions(path=bm.SKILL_PATH):
    """SKILL.md §1 の行のうち、§5 で「使わない」としたもののほかと、§5 の行。→ 文。"""
    with open(path, encoding="utf-8") as f:
        t = f.read()
    setsu = next((x for x in re.split(r"(?m)^(?=## )", t) if x.startswith(SKILL_SETSU)), None)
    if setsu is None:
        tomeru(f"SKILL.md に、新しい版の MCP の応答を読むときの節（{SKILL_SETSU}）が無い")
    nozoku = re.findall(r"(?m)^- 使わない行：`(.+)`$", setsu)
    gyo = re.findall(r"(?m)^- .+$", setsu.partition("### 5.1")[2])
    out = bm.read_skill(path).split("\n")
    for x in nozoku:
        ate = [y for y in out if y.startswith("- " + x)]
        if len(ate) != 1:
            tomeru(f"SKILL.md §5 の使わない行に当たる §1 の行が、{len(ate)} ある（{x}）")
        out.remove(ate[0])
    if not nozoku or not gyo:
        tomeru("SKILL.md §5 に、使わない行か、新しい版の行が無い")
    return "\n".join(out + gyo)


class Haba:
    """Outou に渡す言葉。続きの見出しに「（続き）」を足しても上限を超えないように、番号の行の長さに余りを持たせる。"""

    def __init__(self, design):
        self.design = design

    def bun(self, key, **kw):
        t = self.design.bun(key, **kw)
        return t + "　" * 12 if key == "mcp-tsuzuki-dai" and kw == dict(n=99, m=99) else t


class Setsu:
    """見出しの階層ごとの項目を、Outou のブロックにする。前のブロックと同じ見出しは、応答の頭から始まるときだけ、もう1度出す。"""

    def __init__(self):
        self.blocks, self.ima = [], []

    def tasu(self, midashi, items, atarashii=False):
        """midashi は、見出しの行の並び（上の階層から）。行の中の改行のあとは、見出しの下の文。atarashii は、新しい応答から始めるか。"""
        items = [x for x in items if x]
        if not items:
            return
        n = 0
        while n < min(len(midashi), len(self.ima)) and midashi[n] == self.ima[n]:
            n += 1
        n = min(n, len(midashi) - 1)
        kashira = [x.split("\n")[0] for x in midashi[:n]]
        self.blocks.append((list(midashi[n:]), items[:1], atarashii, kashira))
        # 項目1つを1つのブロックにして、応答の残りの長さに、次の項目から詰められるようにする（間の空の行は、dasu で除く）
        zen = [x.split("\n")[0] for x in midashi]
        self.blocks += [([TSUZUKU], [x], False, zen) for x in items[1:]]
        self.ima = list(midashi)


def owari(s):
    return bm.owari(s)


def shiryo_id(m):
    """資料の中の場所か予算の事業の ID → document の ID。会議録と、補正予算の事業は空。"""
    a, _, r = m.partition(":")
    p = r.split("/")
    return f"pt:{p[0]}/{p[1]}" if a == "pt" and len(p) > 1 else f"{a}:{p[0]}" if a in ("doc", "plan", "fh") else f"plan:{p[0]}" if a == "node" else ""


def page_no(m):
    """資料の中の場所 → ページの字。ページの無いものは空。"""
    a, _, r = m.partition(":")
    p = r.split("/")
    return p[2] if a == "pt" and len(p) == 3 else p[1] if a == "doc" and len(p) == 2 else ""


def inyo_ji(s):
    """引用の字。もとの資料の中の改行は、1つのものはつなげ、2つ以上続くものは改行にする。"""
    return re.sub(r"\n+", lambda m: "\n    " if len(m.group(0)) > 1 else "", rg.modosu(s).replace("\f", "\n").strip("\n"))


def inyo_shogo(D, x):
    """行の引用が、もとの場所の本文にあるか（tools/ronten_hyo.py の Honbun）。省略の印の所だけで分けて調べる。離れた所の字を、省略の印なしで
    つないでいることが分かっている行（taio/yomi-ronten/shogo-nokori.tsv）は、改行でも分けて調べる。本文を引けない場所があるときは None。"""
    if not hasattr(D, "hon"):
        D.hon = rh.Honbun(D.nyu)
    a = D.hon.aru(x["inyo"], x["moto"])
    return True if a is False and D.hon.aru(x["inyo"].replace("\\n", "…"), x["moto"]) else a


def kakomi(s):
    """字の全体が、1組のかぎかっこで囲まれているか。"""
    n = 0
    for i, c in enumerate(s):
        n += (c == "「") - (c == "」")
        if n <= 0:
            return i > 0 and i == len(s) - 1 and c == "」"
    return False


def kakko(s):
    """引用の字に「」を付ける。もとの字の全体がかぎかっこで囲まれているときは、重ねない。"""
    return s if kakomi(s) else f"「{s}」"


def setsu_wakeru(pages):
    """旧版の応答の文の並び（1つの ID の、全部の続き）→ 見出しの字 → (見出しの下の行の並び)。続きの見出しは、もとの見出しに続ける。"""
    out = collections.OrderedDict()
    for t in pages:
        ima = None
        for x in t.split("\n")[2:]:
            if x.startswith("## "):
                m = re.sub("（続き）$", "", x[3:])
                ima = out.setdefault(m, [])
            elif ima is not None and x and not x.startswith("続きがあります。"):
                ima.append(x)
    return out


def koumoku_wakeru(lines):
    """節の行の並び → (節の頭の文, 項目の並び)。項目は、行の頭の「- 」か「### 」から、次の項目の前まで。"""
    atama, items = [], []
    for x in lines:
        if x.startswith(("- ", "### ", "もとの資料", "表の注")):
            if items and re.fullmatch(r"### .*", items[-1]):
                items[-1] += "\n" + x
            else:
                items.append(x)
        elif items:
            items[-1] += "\n" + x
        else:
            atama.append(x)
    return atama, items


class Tsukuru:
    """応答を作る。D は tools/ronten_gamen.py の Data、mae は旧版の応答の JSON。"""

    def __init__(self, D, mae):
        self.D, self.K, self.mae = D, D.K, mae
        self.rm, self.data = read_rm()
        self.haba = Haba(D.K.design)
        self.inyo_nashi = {}                    # 引用が、もとの会議録か資料の字と一致しない行
        self.tsukatta = set()                   # 使った rm- の ID
        self.oya = collections.OrderedDict()    # 論点 → 入っている事業・制度の並び
        for p in D.page:
            for n in D.naka.get(p, []):
                self.oya.setdefault(n, []).append(p)
        self.ippan = {(x["from"], int(x["n"])): x for x in inputs.read_tsv(D.inp.read_bytes(rg.HS, "data/ippan.tsv"), "ippan.tsv")}
        self.T = {i: rt.Thema(D, i) for i in D.thema}
        self.group = {m["id"]: (i, m) for i, t in self.T.items() for m in t.T.midashi}
        self.deki = {x["id"]: (i, x) for i, t in self.T.items() for x in t.T.deki.values()}
        self.keika = {x["id"]: x for v in D.keika.values() for x in v}
        self.shiryo_gyo()

    # ---- 言葉と部品（どれも HTML の断片。表と入力の字には S の印を付ける） ----

    def B(self, key, **kw):
        if key.startswith("rm-"):
            self.tsukatta.add(key)
            if key not in self.rm:
                tomeru(f"docs/design.md 3節の表に無い ID：{key}")
            return E(self.rm[key]).format(**kw)
        return E(self.K.ji(key)).format(**kw)

    def moto_na(self):
        return E(self.K.T("資料の一覧の表 namae と、shiryo のページ"))

    def kagi(self, name, tool, i):
        return self.B("mcp-kagi", name=S(name), hikisu=tool, ji=S(i))

    def issue(self, i):
        return self.kagi(self.D.name(i), "issue", i)

    def y(self, v):
        """読みの状態の字。"""
        k = self.data["状態"].get(v)
        if not k:
            tomeru(f"状態の字が、docs/design.md 3節の表に無い（{v}）")
        return self.B("rm-kakko", ji=self.B(k))

    def gyo(self, x):
        """行の ID。経過の行は表の ID、ほかは表の名前と行の番号。"""
        return self.B("rm-gyo", id=x["id"] if x["_q"].startswith("keika:") else x["_q"])

    def hi(self, d):
        """日 → 西暦。月まであるときは和暦の年を添える。"""
        return self.B("rm-hi", hi=rg.hi(d, True), nen=rg.nen(*map(int, d.split("-"))))

    def hi_naosu(self, s):
        """文の中の「2023-03-09」の形の日を、ほかの行と同じ、西暦に和暦の年を添えた形にする。"""
        return re.sub(r"\d{4}-\d{2}(-\d{2})?(?!\d)(?: (?=の))?", lambda m: owari(self.hi(m.group(0).strip())), s)

    def kaigiroku(self, m):
        """発言の場所 → 会議録の日、会議の名前、発言者、URL。"""
        h = self.D.hatsugen(m)
        url = rg.KAIGIROKU.format(h["sid"]) + (f'&p={h["p"]}' if h["p"] else "")
        hokoku = self.B("rg-hokoku") + "　" if self.D.seg.get(h["sid"], {}).get("kind") == "report" else ""
        return f'{self.hi(h["x"]["date"])}　{S(h["x"]["meeting"])}　{hokoku}{self.hito(h)}　{S(url)}'

    def hito(self, h):
        return self.B("rg-giin", name=S(h["x"]["name"])) if h["giin"] else S(f'{h["x"]["role"]} {h["x"]["name"]}'.strip())

    def shiryo(self, m):
        """資料の場所 → 名前（document の ID）、ページ、URL。"""
        if m.split(":")[0] in ("node", "hj", "hz"):
            s, i = self.D.jigyo(m)["shiryo"], self.jigyo_doc(m)
        elif m.startswith("doc:") and "/" not in m:
            d, i = self.D.doc[m[4:]], m
            s = dict(name=d["title"], page="", url=d["archive_url"] or d["url"])
        else:
            s, i = self.D.shiryo(m), shiryo_id(m)
        p = "　" + self.B("page", n=S(s["page"])) if s["page"] else ""
        return f'{self.kagi(s["name"], "document", i)}{p}　{S(s["url"])}'

    def jigyo_doc(self, j):
        if j.startswith(("hj:", "hz:")):
            a, _, key = j[3:].partition("/")
            return "doc:" + self.D.hosei[a, key]["doc"]
        return shiryo_id(j)

    def basho(self, moto, jisage="  "):
        """もとの場所の並び（「,」か「;」でつないだ字）→「もとの資料：」の行の並び。同じ資料の2つ以上のページは、1行にまとめる。"""
        ms = [m for m in dict.fromkeys(re.split("[,;]", moto)) if m]
        g = collections.OrderedDict()
        for m in ms:
            g.setdefault(shiryo_id(m) if page_no(m) else m, []).append(m)
        out = []
        for v in g.values():
            if v[0].startswith("sp:"):
                out.append(self.kaigiroku(v[0]))
            elif len(v) == 1:
                out.append(self.shiryo(v[0]))
            else:
                x, pg = self.D.shiryo(v[0]), sorted({page_no(m) for m in v}, key=int)
                out.append(f'{self.kagi(x["name"], "document", shiryo_id(v[0]))}　{self.B("page", n=S("、".join(pg)))}　{S(x["url"].split("#page=")[0])}')
        return [f"{jisage}- {self.moto_na()}：{x}" for x in dict.fromkeys(out)]

    def inyo(self, x):
        if not x["inyo"]:
            return []
        if inyo_shogo(self.D, x) is False:          # もとの会議録か資料の字と一致しない引用は出さない
            self.inyo_nashi[x["_q"]] = x
            return [f'  - {self.B("rm-inyo-nashi")}']
        kaki = [f'    - {self.B(self.K.data["引用の字の種類"][x["inyo_shu"]])}'] if x.get("inyo_shu") in self.K.data["引用の字の種類"] else []
        return [f'  - {self.B(self.D.inyo_midashi(x) if x.get("toi") else "rg-inyo")}：{S(kakko(inyo_ji(x["inyo"])))}'] + kaki

    def shitsumon(self, k):
        """質問項目（区切りの ID、番号）→ 名前（question の ID）。経過の行が無いものは、名前だけ。"""
        na = self.ippan[k]["title"]
        na = S("「" + na + "」") if na.strip() else self.B("bunya-dai-nashi")
        return self.B("mcp-kagi", name=na, hikisu="question", ji=S(f"iq:{k[0]}/{k[1]}")) if k in self.D.shitsumon else na

    # ---- 欄ごとの行 ----

    def keika_gyo(self, x, toi=True):
        """経過の行。toi が偽のとき（質問項目の応答）は、質問項目の名前と質問した議員を出さない。"""
        D = self.D
        shitsumon = x["shu"] in rg.SHITSUMON
        shu = self.B({"iq": "mcp-issue-ippan", "sq": "mcp-issue-shitsugi", "sp": "rg-iinkai"}[x["toi"][:2]]) if shitsumon else self.B(self.K.data["経過の種類"][x["shu"]])
        t = [(self.hi(x["hi"]) + "　" if x["hi"] else "") + shu]
        if x["sanpi"]:
            t[0] += "　" + self.B(self.K.data["討論の賛否"][x["sanpi"]])
        t[0] = f"- {t[0]}{self.gyo(x)}"
        if x["shirushi"]:
            t.append(f'  - {self.B("rm-shirushi")}：{"、".join(self.B(self.K.data["経過の印"][s]) for s in x["shirushi"].split(";") if s)}')
        if x["shutai"]:
            t.append(f'  - {self.B("rg-dare")}：{S(x["shutai"])}')
        if x["toi"].startswith("iq:") and toi:
            t.append(f'  - {self.B("gamen-t-qno")}：{self.shitsumon(D.shitsumon_no(x))}')
        if x["toi"].startswith("sq:"):
            g = D.gian_narabi(x)
            if g:
                t.append(f'  - {self.B("rg-gian" if len(g) == 1 else "rg-gian-taisho")}：{"、".join(map(S, g))}')
        if x["gian"]:
            t.append(f'  - {self.B("rg-gian")}：{S(D.gian_mei(*x["gian"][3:].split("/")))}')
        if shitsumon:
            if x["toi"].startswith("sp:"):
                t.append(f'  - {self.B("rg-t-giin")}：{self.B("rg-iin")}')
            else:
                if toi:
                    t.append(f'  - {self.B("rg-t-giin")}：{self.hito(D.hatsugen("sp:" + x["toi"][3:]))}')
                kotae = dict.fromkeys(self.hito(h) for h in map(D.hatsugen, x["moto"].split(",")) if not h["giin"])
                t.append(f'  - {self.B("rm-kotae")}：{"、".join(kotae) or self.B("rg-kotae-nashi")}')
        t.append(f'  - {self.B("rg-youyaku")}：{S(x["yoyaku"])}{self.y(x["yoyaku_jotai"])}')
        return "\n".join(t + self.inyo(x) + self.basho(x["moto"]))

    def yoin_gyo(self, x):
        return "\n".join([f'- {S(x["yoin"])}{self.y(x["yoin_jotai"])}{self.gyo(x)}'] + self.basho(x["moto"]))

    def suji_gyo(self, x):
        T = self.K.T
        cols = ((E(T("施設の記録 kind")), "kubun"), (self.B("kisai-shihyo-ran-jiten"), "jiten"), (self.B("kisai-shihyo-ran-suchi"), "atai"), (E(T("事項の表 shurui")), "shurui"))
        t = [f'- {S(x["komoku"])}　' + "　".join(f"{a}：{S(x[c])}" for a, c in cols if x[c]) + self.y(x["yomi"]) + self.gyo(x)] + self.inyo(x) + self.basho(x["moto"])
        k = self.D.kankei(x)
        ms = [m for m in x["genten"].split(",") if m and x["genten"] != x["moto"]]
        if k:
            t.append(f'  - {self.B("rg-suji-moto")}：{E(k)}')
        elif ms:
            t.append(f'  - {self.B("rg-suji-moto")}')
        t += [f"    - {self.shiryo(m)}" for m in ms]
        if x["ato"]:
            t.append(f'  - {self.B("rg-suji-ato")}')
        return "\n".join(t)

    def korekara_gyo(self, x):
        t = [f'- {S(x["nani"])}{self.y(x["nani_jotai"])}{self.gyo(x)}', f'  - {E(self.K.T("施設の記録 kind"))}：{self.B(self.K.data["これからの区分"][x["kubun"]])}']
        if x["jiki"]:
            t.append(f'  - {self.B("hyo-jiki")}：{S(x["jiki"])}')
        t += self.basho(x["moto"])
        if x["sonogo"]:
            t += [f'  - {self.B("rg-sonogo")}：{S(self.hi_naosu(x["sonogo"]))}{self.y(x["sonogo_jotai"])}'] + self.basho(x["sonogo_moto"], "    ")
        if x["ato_shiryo"]:
            t.append(f'  - {self.B("rg-ato")}（{self.B("rg-ato-chu")}）：{S(self.hi_naosu(x["ato_shiryo"]))}')
        return "\n".join(t)

    def yosan_gyo(self, x):
        v = self.D.jigyo(x["jigyo"])
        shu, gk = {"tousho": ("rg-yosan-tousho", "rg-yosan-gaku"), "hosei": ("rg-yosan-hosei", "rg-yosan-gaku"), "jisshi": ("rg-yosan-jisshi", "rg-yosan-gaisan")}[v["hyo"]]
        t = f'- {E(v["nendo"])}　{self.B(shu)}　{S(v["name"])}　{self.B(gk)}：{S(v["gaku"])}'
        t += f'　{S(v["kubun"])}' if v["kubun"] else ""
        t += f'　{S(v["kai"])}' if v["kai"] else ""
        return "\n".join([t + self.y(x["yomi"]) + self.gyo(x)] + self.basho(x["jigyo"]))

    def kisai_gyo(self, x):
        d = self.D.hiduke(x["moto"])
        h = [f'  - {E(self.K.T("資料の一覧の表 hiduke、発言の日"))}：{self.hi(d)}'] if d else []
        t = f'- {self.B("rg-youyaku")}：{S(x["naiyo"])}{self.y(x["naiyo_jotai"])}{self.gyo(x)}' if x["naiyo"] else f'- {self.B("rg-kisai")}{self.gyo(x)}'
        return "\n".join([t] + self.inyo(x) + self.basho(x["moto"]) + h)

    def shiteki_gyo(self, x):
        v = self.D.shiteki_yomu(x["moto"])
        t = [f'- {self.hi(v["hi"])}　{self.B("rg-ran")}：{S(v["ran"])}{self.y(x["yomi"])}{self.gyo(x)}']
        if v["tori"]:
            t.append(f'  - {E(self.K.T("事項の表 shurui が「torikumi」"))}：{S(v["tori"])}')
        return "\n".join(t + [f'  - {self.B("rg-inyo")}：{S(kakko(inyo_ji(v["ji"])))}'] + self.basho(f'doc:{v["doc"]}/{v["page"]}'))

    RAN = (("keika", "rg-keika"), ("yoin", "rg-yoin"), ("suji", "kisai-shihyo-ran-suchi"), ("korekara", "rg-korekara"), ("yosan", ""), ("kisai", "rg-kisai"))

    def ran_na(self, t):
        return E(self.K.T("資料の一覧の表 shurui が「yosan」")) if t == "yosan" else self.B(dict(self.RAN).get(t, "rg-shiteki"))

    @functools.lru_cache(maxsize=None)
    def pg(self, p):
        """事業・制度のページ（行の並びの決まりを、画面と同じにするため）。"""
        return rg.Page(self.D, p)

    @functools.lru_cache(maxsize=None)
    def gyo_of(self, p, t):
        """事業・制度 p の、欄 t の行の並び（画面と同じ並び）。"""
        P = self.pg(p)
        if t == "keika":
            return sorted(sorted(P.k, key=lambda x: x["moto"]), key=lambda x: x["hi"], reverse=True)
        if t in ("yoin", "suji"):
            return [x for _, r in getattr(P, t + "_jun")() for x in r]
        if t == "korekara":
            return [x for _, r in P.korekara_jun() for x in r]
        if t == "yosan":
            return [x for _, _, r in P.yosan_jun() for x, _ in r]
        return P.kisai_jun()

    def ran(self, st, p, n, ue):
        """事業・制度 p の論点 n（空は、論点に分類していない行）の、全部の欄を st に足す。ue は、上の見出しの並び。→ (欄, 行の数) の並び。"""
        h, out = "#" * (len(ue) + 2), []
        for t, _ in self.RAN:
            rows = [x for x in self.gyo_of(p, t) if x["naka"] == n]
            if not rows:
                continue
            m = ue + [f'{h} {self.ran_na(t)}<i n="{n}/{t}"></i>']
            f = getattr(self, t + "_gyo")
            if t != "keika":
                st.tasu(m, [f(x) for x in rows])
            else:
                g = collections.OrderedDict()
                for x in rows:
                    g.setdefault(rg.nendo(x["hi"]), []).append(x)
                for nd, r in g.items():
                    st.tasu(m + [f'{h}# {E(nd) if nd else self.B("rm-hi-nashi")}'], [f(x) for x in r])
            out.append((t, len(rows)))
        return out

    # ---- 応答 ----

    def dasu(self, title, intro, blocks):
        """→ 応答の文（印の付いた HTML の断片）の並び。続きの応答の頭の見出しに「（続き）」を足す。"""
        pages = bm.Outou(title, intro, blocks).pages(self.haba)
        mita, out = set(), []
        for i, p in enumerate(pages):
            ls = re.sub(f"\n?\n{TSUZUKU}", "", p).split("\n")
            ms = [j for j, x in enumerate(ls) if x.startswith("## ")]
            moto = [re.sub("（続き）$", "", RX_IKARI.sub("", ls[j])) for j in ms]
            if i and ms and moto[0] in mita and not RX_IKARI.sub("", ls[ms[0]]).endswith("（続き）"):
                ls[ms[0]] = "## " + self.B("mcp-midashi-tsuzuki", midashi=ls[ms[0]][3:])
            mita |= set(moto)
            out.append("\n".join(ls))
        return out

    def hitotsu(self, title, intro, blocks):
        """全部を1回の応答にした文（続きの無い Outou と同じ形）。上限を超えるときは None。"""
        out = [self.B("mcp-atama"), f"# {title}"] + intro
        for b in blocks:
            out += ([] if b[0] == [TSUZUKU] else ["", *b[0]]) + b[1]
        t = "\n".join(out)
        return t if len(owari(t)) <= JOGEN else None

    def bunya(self, o):
        """置く先（分野か、分野と基本施策）→ 名前。"""
        na, ks = self.D.bunya[o[0]]
        return self.kagi(o[0] + na, "field", o[0]) + ("　" + S(o[1:] + dict(ks)[o[1:]]) if o[1:] else "")

    def saishin(self, rows):
        d = max((x["hi"] for x in rows), default="")
        return "　" + self.B("rg-saishin", hi=self.hi(d)) if d else ""

    def namae_jotai(self, i):
        return f'- {self.B("rm-namae")}{self.y(self.D.name_jotai(i))}'

    def setsumei(self, p):
        """説明の文：1文ずつ、もとの資料を添える。"""
        out = []
        for bun, moto in self.pg(p).setsumei_bun():
            t = [f'- {S(bun)}{self.y(self.D.page[p]["setsumei_jotai"])}']
            for m in moto:
                if m in self.keika:
                    t += [x + self.gyo(self.keika[m]) for x in self.basho(self.keika[m]["moto"])]
                elif re.match("(pt|doc|plan|fh|node|hj|hz):", m):
                    t += self.basho(m)
                else:
                    v = self.D.shiteki_yomu(m)
                    t += self.basho(f'doc:{v["doc"]}/{v["page"]}')
            out.append("\n".join(t))
        return out

    def jigyo(self, p):
        """事業・制度1つ。全部が1回の上限に収まるときは、1回で返す（目次を作らない）。収まらないときは、1回めに、説明、論点の一覧、目次、
        続きに、論点ごとの全部の欄。"""
        D, P = self.D, self.pg(p)
        ns, oku, st = P.naka_jun(), D.oku(p), Setsu()
        kz = collections.OrderedDict()
        for n in ns:
            ue = [f'## {self.B("rg-ronten")}：{self.issue(n)}' if n else f'## {self.B("rm-hoka")}'] if D.naka.get(p) else []
            kz[n] = self.ran(st, p, n, ue)
        rows = [x for _, r in P.shiteki_jun() for x, _ in r]
        st.tasu([f'## {self.B("rg-shiteki")}<i n="/shiteki"></i>'], [self.shiteki_gyo(x) for x in rows])
        onaji = [f"- {self.issue(i)}　{self.hi(d)}" for i, d in P.onaji()]
        st.tasu([f'## {self.B("rg-onaji-toi")}<i n="/onaji"></i>\n{self.B("rm-onaji")}'], onaji)
        naka = [(a, b, n == 0, c) for n, (a, b, _, c) in enumerate(st.blocks)]
        nai = [self.ran_na(t) for t in (*dict(self.RAN), "shiteki") if not (D.shiteki.get(p) if t == "shiteki" else any(t == a for v in kz.values() for a, _ in v))]
        intro = [*[f'- {self.B("rm-bunya")}：{self.bunya(o)}' for o in oku]] + ([] if oku else [f'- {self.B("rg-bunya-nashi")}'])
        intro += [self.namae_jotai(p), *self.thema_annai(), self.B("rm-ai")]
        if nai:
            intro.append(self.B("rm-nashi", ran="、".join(nai)))

        def tsukuru(no):
            """no は、欄 → page の番号。None のときは、目次を作らずに、全部を1回にまとめる（収まらなければ None）。"""
            hon = Setsu()
            hon.tasu([f'## {E(self.K.T("項目の表 nani"))}'], self.setsumei(p))
            li = []
            for n in ns[:-1]:
                k = "、".join(f"{self.ran_na(t)} {c}" for t, c in kz[n]) or self.B("rm-gyo-nashi")
                li.append(f'- {self.issue(n)}　{k}{self.saishin([x for x in P.k if x["naka"] == n])}')
            hon.tasu([f'## {self.B("mcp-midashi-ronten")}\n{self.B("rm-kazu")}'], li)
            if no is None:
                return self.hitotsu(self.issue(p), [self.B("rm-jigyo-zenbu")] + intro, hon.blocks + naka)
            mo = []
            for n in ns:
                if kz[n]:
                    na = (S(D.name(n)) if n else self.B("rm-hoka")) + "：" if D.naka.get(p) else ""
                    mo.append(f"- {na}" + "、".join(self.B("rm-page", name=self.ran_na(t), n=no.get(f"{n}/{t}", 99)) for t, _ in kz[n]))
            for i, na, aru in (("/shiteki", "rg-shiteki", rows), ("/onaji", "rg-onaji-toi", onaji)):
                mo += ["- " + self.B("rm-page", name=self.B(na), n=no.get(i, 99))] if aru else []
            hon.tasu([f'## {self.B("rm-mokuji")}\n{self.B("rm-mokuji-setsu")}'], mo)
            return self.dasu(self.issue(p), [self.B("rm-jigyo")] + intro, hon.blocks + naka)
        zenbu = tsukuru(None)
        if zenbu:
            return [zenbu]
        no = {}
        for _ in range(6):
            out = tsukuru(no)
            ima = {}
            for i, t in enumerate(out, 1):
                for m in RX_IKARI.findall(t):
                    ima.setdefault(m, i)
            if ima == no:
                return out
            no = ima
        return tomeru(f"目次の番号が決まらない（{p}）")

    def naka(self, n):
        """論点1つ：入っている事業・制度と、その論点の行の全部。"""
        ps, st = self.oya[n], Setsu()
        kz = {p: self.ran(st, p, n, [f'## {self.B("rm-jigyo-na")}：{self.issue(p)}'] if len(ps) > 1 else []) for p in ps}
        aru = {t for v in kz.values() for t, _ in v}
        nai = [self.ran_na(t) for t, _ in self.RAN if t not in aru]
        intro = [f'- {self.B("rm-haitte")}：{self.issue(p)}' for p in ps] + [self.namae_jotai(n), self.B("rm-ai")]
        intro += [self.B("rm-nashi", ran="、".join(nai))] if nai else []
        return self.dasu(self.issue(n), intro, st.blocks)

    def thema_ronten(self, n):
        """テーマのまとめのために足した論点：名前と、その論点にかかわる質問と答弁の要旨がある、論点のグループ。"""
        i, T = next((i, t.T) for i, t in self.T.items() if n in self.D.naka.get(i, []))
        st, g = Setsu(), collections.OrderedDict()
        for x in T.komoku:
            if n in rt.wake(x["ronten"]):
                g.setdefault(x["midashi"], []).append(x)
        for m, xs in g.items():
            st.tasu([f'## {self.B("rg-th-group")}', f'### {self.kagi(T.mid[m]["name"], "issue", m)}'], [self.komoku(self.T[i], x, True) for x in xs])
        intro = [f'- {self.B("rg-th-matome")}：{self.kagi(self.D.name(i), "theme", i)}', self.namae_jotai(n), self.B("rm-thema-ronten"), self.B("rm-ai")]
        return self.dasu(self.issue(n), intro, st.blocks)

    def thema_annai(self):
        """テーマのまとめと、論点のグループの一覧への案内の行（事業・制度、分野、質問項目の応答に出す）。"""
        return [f'- {self.B("rm-thema-annai", thema="、".join(self.kagi(self.D.name(i), "theme", i) for i in self.D.thema))}'] if self.D.thema else []

    def annai(self, i, bun, **kw):
        """名前と、案内の文だけの応答。"""
        return self.dasu(self.issue(i), [self.B(bun, **kw)], [])

    def mae_id(self, i):
        """前の ID：移った先の名前と ID。"""
        bun = {self.K.data["移った先の分け方"].get(x["wake"], "rg-mae-saki") for x in self.D.mae[i]}
        if len(bun) != 1:
            tomeru(f"前の ID の移った先の分け方が、2つ以上ある（{i}）")
        bun = bun.pop()
        li = []
        for x in self.D.mae[i]:
            s = x["saki"]
            if s:
                ue = "" if s in self.D.page else "　" + self.B("rm-haitte") + "：" + "、".join(map(self.issue, self.oya[s]))
                li.append(f"- {self.issue(s)}{ue}{self.y(x['yomi'])}")
            else:
                li.append(f'- {self.B("rg-th-riyu")}：{S(x["chu"])}{self.y(x["yomi"])}')
        return self.dasu(self.issue(i), [self.B("rm-mae")], [([f'## {self.B("rm-saki")}', self.B("rm-mae-kisai" if bun == "rg-mae-kisai" else bun)], li)])

    def question(self, k):
        """質問項目1つ：質問した議員、取り上げられた事業・制度と論点、会議録の順の質問と答弁。"""
        D, G = self.D, rg.Shitsumon(self.D, k).g
        t, st = D.hatsugen("sp:" + k[0]), Setsu()
        intro = [f'- {self.B("rg-t-hi")}：{self.hi(D.seg[k[0]]["date"])}', f'- {self.B("rg-t-kaigi")}：{S(t["x"]["meeting"])}', f'- {self.B("rg-t-giin")}：{self.hito(t)}', *self.thema_annai(), self.B("rm-ai")]
        li = []
        for p, naka in G.items():
            li.append(f"- {self.issue(p)}" + "".join(f"\n  - {self.issue(n)}" for n in naka if n))
        st.tasu([f'## {self.B("rg-t-toriage")}'], li)
        for p, naka in G.items():
            for n, rows in naka.items():
                m = f'### {self.issue(p)}' + (f'　{self.B("rg-ronten")}：{self.issue(n)}' if n else "")
                st.tasu([f'## {self.B("gamen-waku-gikai-m")}\n{self.B("rm-junjo")}', m], [self.keika_gyo(x, False) for x in rows])
        return self.dasu(self.shitsumon(k), intro, st.blocks)

    # ---- 分野 ----

    def copy_setsu(self, tool, i, setsu):
        """旧版の応答の節を、字を変えずに写したブロックの並び。中身の無い節は写さない。"""
        o = self.mae["outou"][tool]
        if f"{tool}={i}" not in o:
            return []
        n, pages = 1, []
        while f"{tool}={i}&page={n}" in o:
            pages.append(self.mae["bun"][o[f"{tool}={i}&page={n}"]])
            n += 1
        d, out = setsu_wakeru(pages), []
        for m in setsu:
            atama, items = koumoku_wakeru(d.get(m, []))
            if items:
                out.append(([S("## " + m).replace(bn.A + "## ", "## " + bn.A)] + [S(x) for x in atama], [S(x) for x in items], False, []))
        return out

    def bunya_dai(self, fid):
        """分野か話題の、一般質問の質問項目の一覧（旧版と同じ並び。論点の名前は添えない）。"""
        m2id = {x["matome"]: x["id"] for x in self.wadai}
        g = collections.OrderedDict()
        for x in self.bunya_gyo:
            g.setdefault((x["from"], int(x["n"])), []).append(x)
        out = []
        for k, rows in sorted(g.items(), key=lambda a: (self.ippan[a[0]]["date"], a[0]), reverse=True):
            na = lambda x: x["bunya"] or m2id[x["wadai"]]  # noqa: E731
            mine = [x for x in rows if na(x) == fid]
            if not mine:
                continue
            p = self.ippan[k]
            t = [f'- {self.hi(p["date"])}　{self.shitsumon(k)}　{self.B("rg-giin", name=S(p["member"]))}', f"  - {E(bb.yomi_go(self.K.design, mine[0]))}"]
            hoka = [x for x in rows if x is not mine[0]]
            if hoka:
                t.append("  - " + self.B("bunya-hoka", hoka="、".join(self.kagi(x["bunya"] + self.D.bunya[x["bunya"]][0] if x["bunya"] else x["wadai"], "field", na(x)) for x in hoka)))
            sid, _, q = p["start"].partition(":")
            t.append(f'  - {self.moto_na()}：{S(rg.KAIGIROKU.format(sid) + (f"&p={q}" if q else ""))}')
            out.append("\n".join(t))
        return [([f'## {self.B("bunya-midashi-dai", n=len(out))}', self.B("rm-dai")], out, False, [])] if out else []

    def yomu_bunya(self):
        r = lambda p: rh.read_tsv(p)  # noqa: E731
        self.bunya_gyo, self.wadai = r("taio/bunya.tsv"), r("teigi/bunya-wadai.tsv")
        self.wadai_na = collections.OrderedDict((x["id"], x["matome"]) for x in self.wadai)

    def jigyo_gyo(self, p, I):
        """分野の一覧の中の、事業・制度1つ：名前、最も新しい日、説明の初めの1文、論点の名前と ID。"""
        bun = self.pg(p).setsumei_bun()[0][0]
        t = f'- {self.issue(p)}{self.saishin(self.D.keika.get(p, []))}\n  - {S(bun)}{self.y(self.D.page[p]["setsumei_jotai"])}'
        ns = self.D.naka.get(p, [])
        return t + (f'\n  - {self.B("rg-ronten")}：{"、".join(map(self.issue, ns))}' if ns else "")

    def field_ichiran(self):
        D, st = self.D, Setsu()
        for h, na in D.hashira_mei.items():
            st.tasu([f'## {S("柱" + h + " " + na)}'], [f"- {self.kagi(no + D.bunya[no][0], 'field', no)}" for no in D.bunya if D.hashira[no] == h])
        st.tasu([f'## {self.B("rm-hoka-bunya")}'], ["- " + self.B("mcp-kagi", name=self.B("rg-bunya-nashi"), hikisu="field", ji=NASHI)])
        st.tasu([f'## {E(self.K.T("質問の題と分野の対応の表 wadai"))}\n{self.B("bunya-wadai-setsumei")}'], [f"- {self.kagi(na, 'field', i)}" for i, na in self.wadai_na.items()])
        return self.dasu(self.B("rm-field-dai"), [self.B("rm-field"), *self.thema_annai()], st.blocks)

    def field(self, no):
        I = self.ichiran
        st = Setsu()
        if no == NASHI:
            st.tasu([f'## {self.B("rg-page")}\n{self.B("rm-narabi")}'], [self.jigyo_gyo(p, I) for p in I.narabi(I.nashi_ids())])
            return self.dasu(self.B("mcp-kagi", name=self.B("rg-bunya-nashi"), hikisu="field", ji=NASHI), [*self.thema_annai(), self.B("rm-ai")], st.blocks)
        if no in self.wadai_na:
            return self.dasu(self.kagi(self.wadai_na[no], "field", no), [self.B("bunya-wadai-setsumei"), *self.thema_annai()], self.bunya_dai(no))
        na, ks = self.D.bunya[no]
        ids = [i for i in self.D.page if any(o[0] == no for o in I.oku[i])]
        ue = f'## {self.B("rm-jigyo-ichiran")}\n{self.B("rm-narabi")}'
        for a, n in ks:
            li = [self.jigyo_gyo(p, I) for p in I.narabi(i for i in ids if no + a in I.oku[i])]
            st.tasu([ue, f"### {S(a + n)}"], li or [self.B("rm-kihon-nashi")])
        st.tasu([ue, f'### {self.B("rg-bunya-hoka")}'], [self.jigyo_gyo(p, I) for p in I.narabi(i for i in ids if no in I.oku[i])])
        intro = [f"- {S('柱' + self.D.hashira[no] + ' ' + self.D.hashira_mei[self.D.hashira[no]])}", *self.thema_annai(), self.B("rm-ai"), self.B("rm-bunya-yomi")]
        return self.dasu(self.kagi(no + na, "field", no), intro, st.blocks + self.copy_setsu("field", no, FIELD_SETSU) + self.bunya_dai(no))

    # ---- テーマ ----

    def theme_ichiran(self):
        st = Setsu()
        st.tasu([f'## {self.B("rg-th-matome")}'], [f'- {self.kagi(self.D.name(i), "theme", i)}' for i in self.D.thema])
        st.tasu([f'## {self.B("rm-shirushi-ichiran")}'], ["- " + self.B("mcp-kagi", name=self.B(d), hikisu="theme", ji=i) for i, (_, d) in SHIRUSHI.items()])
        st.tasu([f'## {self.B("rm-mae-thema")}'], [f'- {self.kagi(self.mae_thema_na(i), "theme", i)}' for i in MAE_THEMA])
        return self.dasu(self.B("mcp-midashi-theme"), [self.B("rm-theme")], st.blocks)

    def mae_thema_na(self, i):
        """旧版のテーマの名前（旧版の応答の題の字）。"""
        return self.mae["bun"][self.mae["outou"]["theme"][f"theme={i}"]].split("\n")[1][2:]

    def mae_thema(self, t):
        """旧版のテーマの ID：旧版のそのテーマの論点が移った先の事業・制度と、旧版から写す節。"""
        D, ps = self.D, set()
        for i, x in D.jiko.items():
            if t in jiko.themes_of(x):
                for s in [i] if i in D.page or i in self.oya else [y["saki"] for y in D.mae.get(i, []) if y["saki"]]:
                    ps |= {s} if s in D.page else set(self.oya[s])
        st = Setsu()
        st.tasu([f'## {self.B("rm-saki")}\n{self.B("rm-saki-setsu")}'], [f"- {self.issue(p)}" for p in D.page if p in ps])
        return self.dasu(self.kagi(self.mae_thema_na(t), "theme", t), [self.B("rm-mae-thema-setsu")], st.blocks + self.copy_setsu("theme", t, THEMA_SETSU))

    def shirushi(self, i):
        """新型コロナか物価高騰の印の付いた行を、日の古い順に、月ごとに。"""
        st, (s, dai) = Setsu(), SHIRUSHI[i]
        g = collections.OrderedDict()
        for x in rg.ShirushiIchiran(self.D, s).rows:
            g.setdefault(x["hi"][:7], []).append(x)
        for d, rows in g.items():
            li = []
            for x in rows:
                n = f'　{self.B("rg-ronten")}：{self.issue(x["naka"])}' if x["naka"] else ""
                shu = {"iq": "mcp-issue-ippan", "sq": "mcp-issue-shitsugi", "sp": "rg-iinkai"}[x["toi"][:2]] if x["shu"] in rg.SHITSUMON else self.K.data["経過の種類"][x["shu"]]
                li.append("\n".join([f'- {self.hi(x["hi"])}　{self.B(shu)}{self.gyo(x)}', f'  - {self.B("rm-jigyo-na")}：{self.issue(x["ronten"])}{n}',
                                     f'  - {self.B("rg-youyaku")}：{S(x["yoyaku"])}{self.y(x["yoyaku_jotai"])}'] + self.basho(x["moto"])))
            st.tasu([f'## {self.B("rg-keika")}：{E(rg.nen(int(d[:4]), int(d[5:7])))}{int(d[5:7])}月'], li)
        return self.dasu(self.B("mcp-kagi", name=self.B(dai), hikisu="theme", ji=i), [self.B("rg-ichi-narabi"), self.B("rg-ichi-ai"), self.B("rm-ai"), self.B("rm-shirushi-inyo")], st.blocks)

    def thema(self, i):
        """テーマのまとめ：説明、全体の要約、論点のグループの一覧、時期の表、出来事、読んだ質問項目。"""
        H, D, st = self.T[i], self.D, Setsu()
        T, ko = H.T, {x["id"]: x for x in H.T.komoku}
        p, a = D.thema[i], E(rg.hi(rt.mae_tsuki(H.kugiri)))
        gk = lambda m: self.kagi(T.mid[m]["name"], "issue", m)  # noqa: E731
        st.tasu([f'## {E(self.K.T("項目の表 nani"))}'], [f'- {S(p["setsumei"])}{self.y(p["setsumei_jotai"])}'])
        ms = [m for m in T.midashi if m["oki"] == "本体"]
        ue = f'## {self.B("rg-th-group-ichiran")}\n{self.B("rm-group")}'
        st.tasu([ue, f'### {self.B("rg-th-hontai")}'], [f'- {gk(m["id"])}' for m in ms])
        st.tasu([ue, f'### {self.B("rg-th-kanren")}'], [f'- {gk(m["id"])}　{self.bunya(m["bunya"]) if m["bunya"] else self.B("rg-th-bunya-nashi")}' for m in T.midashi if m["oki"] == "関連"])
        st.tasu([ue, f'### {self.B("rg-th-mae", a=a)}'], [f'- {gk(m["id"])}' for m in T.midashi if m["oki"] == "前だけ"])
        ue = f'## {self.B("rg-th-zentai")}' + (f'\n{self.B("rg-th-ninki", n=E(rg.nendo(H.ninki)), a=E(rg.hi(H.ninki[:7])))}' if H.ninki else "")
        for k in H.ki:
            g = rg.group([x for x in T.zentai if x["ki"] == k], "shu")

            def li(x):
                ks = [ko[j] for j in rt.wake(x["komoku"])]
                s = f'　{self.B(self.K.data["全体の要約の印"][x["shirushi"]])}' if x["shirushi"] else ""
                t = [f'- {S(x["bun"])}{self.y(x["bun_jotai"])}{s}']
                if x["shu"] == rt.TOBEN:
                    d = dict.fromkeys(S(h["x"]["role"]) for y in ks for j in rt.wake(y["tsui"]) if H.jiki(H.hi_tsui(j)) == k for h in H.hitotachi(T.tsui[j]["moto"]))
                    t.append(f'  - {self.B("rm-kotae")}：{"、".join(d)}')
                if ks:
                    t.append(f'  - {self.B("rg-th-group")}：{"、".join(gk(m) for m in dict.fromkeys(y["midashi"] for y in ks))}')
                    t.append(f'  - {self.B("rm-tsui")}：{"、".join(S(j) for j in dict.fromkeys(j for y in ks for j in rt.wake(y["tsui"]) if H.jiki(H.hi_tsui(j)) == k))}')
                return "\n".join(t)
            for shu, na in (("まとめ", "rm-matome"), ("質問", "rg-th-toriage"), (rt.TOBEN, "rg-th-omona")):
                st.tasu([ue, f"### {S(k)}", f"#### {self.B(na)}"], [li(x) for x in g[shu]])
        li = []
        for m in ms:
            c = collections.Counter(H.jiki(H.hiq(q)) for q in H.qs(H.kikan(m)[0]))
            li.append(f'- {gk(m["id"])}：{"、".join(f"{S(k)} {c[k]}" for k in H.ki if c[k])}')
        st.tasu([f'## {self.B("rg-th-hyo")}\n{self.B("rm-hyo")}'], li)
        for k, v in H.deki_jun().items():
            st.tasu([f'## {self.B("rg-th-dekigoto")}', f"### {S(k)}"], [f'- {S(H.deki_hi(x["hi"]))}　{self.kagi(x["name"], "event", x["id"])}' for _, x in v])
        ari = {x["id"] for v in H.deki_jun().values() for _, x in v}
        st.tasu([f'## {self.B("rg-th-dekigoto")}', f'### {self.B("rm-kikan-mae")}'], [f'- {S(H.deki_hi(x["hi"]))}　{self.kagi(x["name"], "event", x["id"])}' for x in T.deki.values() if x["id"] not in ari])
        for v, na in self.K.data["質問項目の扱い"].items():
            li = []
            for x in sorted((x for x in T.shitsumon if x["ireta"] == v), key=lambda x: (H.hiq(H.q(x)), x["shitsumon"], int(x["n"]))):
                q = (x["shitsumon"][3:], int(x["n"]))
                li.append(f'- {self.hi(H.hiq(H.q(x)))}　{self.shitsumon(q)}　{self.B("rg-giin", name=S(D.sid[q[0]]["name"]))}{self.y(x["yomi"])}'
                          + (f'\n  - {self.B("rg-th-riyu")}：{S(x["riyu"])}' if x["riyu"] else ""))
            st.tasu([f'## {self.B("rg-th-ichiran")}', f"### {self.B(na)}"], li)
        return self.dasu(self.kagi(D.name(i), "theme", i), [self.B("rm-thema"), self.B("rm-ai")], st.blocks)

    def komoku(self, H, x, shu=False):
        """論点のグループの、質問か答弁の要旨の1項目。shu は、項目の種類を添えるか（種類の見出しの無い所）。"""
        ts = [H.T.tsui[j] for j in rt.wake(x["tsui"])]
        toben = x["shu"] == rt.TOBEN
        t = [f'- {S(x["bun"])}{self.y(x["bun_jotai"])}' + (f'　{self.B(self.K.data["項目の種類"][x["shu"]])}' if shu else "")]
        if toben:
            t.append(f'  - {self.B("rm-kotae")}：' + "、".join(dict.fromkeys(self.hito(h) for y in ts for h in H.hitotachi(y["moto"]))))
        d = collections.OrderedDict()
        for y in sorted(sorted(ts, key=lambda y: y["id"]), key=lambda y: H.hiq(H.q(y)), reverse=True):
            d.setdefault(rg.nendo(H.hiq(H.q(y))), dict()).setdefault(self.hito(H.hitotachi(y["toi"])[0]))
        t.append(f'  - {self.B("rm-toi-nendo")}：' + "／".join(E(n) + ("" if toben else "　" + "、".join(v)) for n, v in d.items()))
        if x["ronten"]:
            t.append(f'  - {self.B("rg-ronten")}：{"、".join(map(self.issue, rt.wake(x["ronten"])))}{self.y(x["ronten_yomi"])}')
        t.append(f'  - {self.B("rm-tsui")}：{"、".join(S(y["id"]) for y in ts)}')
        return "\n".join(t)

    def tsui(self, H, t):
        """質問と答弁の組1つ。"""
        q = (t["shitsumon"][3:], int(t["n"]))
        h = H.hitotachi(t["toi"])[0]
        out = [f'- {self.hi(H.hiq(H.q(t)))}　{self.shitsumon(q)}　{self.hito(h)}{self.B("rm-gyo", id=t["id"])}',
               f'  - {self.B("rg-th-toi")}：{S(t["ronshi"])}{self.y(t["ronshi_jotai"])}' + (f'　{self.B("rg-th-sai")}' if t["saishitsumon"] == "あり" else "")] + self.basho(t["toi"], "    ")
        if not t["moto"]:
            return "\n".join(out + [f'  - {self.B("rg-th-nashi")}'])
        return "\n".join(out + [f'  - {self.B("rg-th-shu-4")}：{S(t["toben"])}{self.y(t["toben_jotai"])}'] + self.basho(t["moto"], "    "))

    def tokubetsu(self, H, x):
        q = (x["shitsumon"][3:], int(x["n"]))
        return "\n".join([f'- {self.hi(H.hiq(H.q(x)))}　{self.shitsumon(q)}　{self.B("rg-giin", name=S(self.ippan[q]["member"]))}{self.B("rm-gyo", id=x["id"])}',
                          f'  - {self.B("rg-th-toi")}：{S(x["toi_yoshi"])}{self.y(x["toi_yoshi_jotai"])}'] + self.basho(x["toi"], "    ")
                         + [f'  - {self.B("rg-th-uketa")}：{S(x["uketa"])}{self.y(x["uketa_jotai"])}',
                            f'  - {self.B("rg-th-shu-4")}：{S(x["yoshi"])}{self.y(x["yoshi_jotai"])}'] + self.basho(x["moto"], "    "))

    def matome(self, g):
        """論点のグループ1つ。対象の期間と、それより前に分ける（画面と同じ）。"""
        i, m = self.group[g]
        H, st = self.T[i], Setsu()
        T, a = H.T, E(rg.hi(rt.mae_tsuki(H.kugiri)))
        toku = H.atarashii(sorted((x for x in T.toku if g in rt.wake(x["midashi"])), key=lambda x: (H.q(x), x["moto"])), lambda x: H.hiq(H.q(x)))

        def youshi(ue, ks):
            for s in (*rt.SHITSUMON_SHU, rt.TOBEN):
                xs = H.atarashii([x for x in ks if x["shu"] == s], lambda x: max(map(H.hi_tsui, rt.wake(x["tsui"]))))
                st.tasu(ue + [("#" * (len(ue) + 2)) + " " + self.B(self.K.data["項目の種類"][s])], [self.komoku(H, x) for x in xs])

        def kobetsu(ue, ks, f):
            d = collections.OrderedDict()
            for j in H.atarashii(sorted(H.ids(ks), key=lambda j: (H.q(T.tsui[j]), j)), H.hi_tsui):
                d.setdefault(f(H.hi_tsui(j)), []).append(T.tsui[j])
            for k, ts in d.items():
                st.tasu(ue + [f"{'#' * (len(ue) + 2)} {E(k)}"], [self.tsui(H, t) for t in ts])
        ato, mae = H.kikan(m)
        ta, tb = ([x for x in toku if (H.hiq(H.q(x)) >= H.kugiri) == f] for f in (True, False))
        st.tasu([f'## {self.B("rg-youyaku")}'], [f'- {S(m["yoyaku"])}{self.y(m["yoyaku_jotai"])}'] if m["yoyaku"] else [])
        youshi([f'## {self.B("rm-youshi")}'], ato)
        st.tasu([f'## {self.B("rg-th-toku")}\n{self.B("rg-th-toku-setsu")}'], [self.tokubetsu(H, x) for x in ta])
        kobetsu([f'## {self.B("rg-th-kobetsu")}'], ato, H.jiki)
        ue = f'## {self.B("rg-th-maeran", a=a)}'
        st.tasu([ue, f'### {self.B("rg-youyaku")}'], [f'- {S(m["yoyaku_mae"])}{self.y(m["yoyaku_mae_jotai"])}'] if m["yoyaku_mae"] else [])
        x, z = E(rg.hi(H.shimon[:7])) if H.shimon else "", a
        for t, f in ((self.B("rg-th-saku", a=x, b=z), True), (self.B("rg-th-saki", a=x), False)):
            youshi([ue, f"### {t}"], [k for k in mae if any(H.hi_tsui(j) >= H.shimon for j in rt.wake(k["tsui"])) == f])
            st.tasu([ue, f"### {t}", f'#### {self.B("rg-th-toku")}'], [self.tokubetsu(H, k) for k in tb if (H.hiq(H.q(k)) >= H.shimon) == f])
        kobetsu([ue, f'### {self.B("rg-th-kobetsu")}'], mae, rg.nendo)
        oki = {"本体": self.B("rg-th-hontai"), "関連": self.B("rg-th-kanren"), "前だけ": self.B("rg-th-mae", a=a)}[m["oki"]]
        intro = [f'- {self.B("rg-th-matome")}：{self.kagi(self.D.name(i), "theme", i)}　{oki}', f'- {self.B("rm-namae-group")}{self.y(m["name_jotai"])}', self.B("rm-ai"), self.B("rm-tsui-setsu")]
        return self.dasu(self.kagi(m["name"], "issue", g), intro, st.blocks)

    def event(self, d):
        i, x = self.deki[d]
        H = self.T[i]
        t = [f'- {self.B("rm-nakami")}：{S(x["naiyo"])}{self.y(x["naiyo_jotai"])}']
        for m in rt.wake(x["moto"]):
            t += [y + self.gyo(self.keika[m]) for y in self.basho(self.keika[m]["moto"])] if m in self.keika else self.basho(m)
        ms = [y["midashi"] for y in H.T.taio if y["dekigoto"] == d]
        intro = [f'- {self.B("rm-dekigoto-hi")}：{S(H.deki_hi(x["hi"]))}', f'- {self.B("rg-th-matome")}：{self.kagi(self.D.name(i), "theme", i)}']
        intro += [f'- {self.B("rg-dare")}：{S(x["shutai"])}'] if x["shutai"] else []
        b = [([f'## {self.B("rg-th-dekigoto")}'], ["\n".join(t)])]
        if ms:
            b.append(([f'## {self.B("rg-th-kakawaru")}'], [f'- {self.kagi(H.T.mid[m]["name"], "issue", m)}' for m in ms]))
        return self.dasu(self.kagi(x["name"], "event", d), intro, b)

    # ---- 資料 ----

    def shiryo_gyo(self):
        """資料の ID → 事業・制度 → 欄 → ページの並び。"""
        D, self.doc = self.D, collections.defaultdict(lambda: collections.defaultdict(lambda: collections.OrderedDict()))

        def tasu(m, p, na, pg=None):
            i = self.jigyo_doc(m)
            if i:
                self.doc[i][p].setdefault(na, []).append(page_no(m) if pg is None else pg)
        for p in D.page:
            for t, _ in self.RAN:
                for x in getattr(D, t).get(p, []):
                    for m in re.split("[,;]", x["jigyo"] if t == "yosan" else x["moto"]):
                        tasu(m, p, t, D.jigyo(m)["shiryo"]["page"] if t == "yosan" else None)
                    for m in x.get("genten", "").split(","):
                        if m:
                            tasu(m, p, "genten", D.jigyo(m)["shiryo"]["page"] if m.split(":")[0] in ("node", "hj", "hz") else None)
            for x in D.shiteki.get(p, []):
                v = D.shiteki_yomu(x["moto"])
                tasu("doc:" + v["doc"], p, "shiteki", v["page"])
        for i, t in self.T.items():          # テーマの出来事のもとの資料
            for x in t.T.deki.values():
                for m in rt.wake(x["moto"]):
                    if m.startswith(("pt:", "doc:", "plan:", "fh:")):
                        self.doc[shiryo_id(m)]
        self.mae_doc = {}
        for k in self.mae["outou"]["document"]:
            if "&" not in k:
                self.mae_doc[k.partition("=")[2]] = self.mae["bun"][self.mae["outou"]["document"][k]].split("\n")
        self.doc_id = list(dict.fromkeys([*D.bunsho, *self.mae_doc, *sorted(self.doc)]))

    def doc_na(self, i):
        """資料の ID → (名前, URL)。"""
        a, _, r = i.partition(":")
        if a == "doc":
            d = self.D.doc.get(r)
            return (d["title"], d["archive_url"] or d["url"]) if d else None
        pl = self.D.plan(r.split("/")[0]) if a in ("pt", "plan") else None
        if a == "pt":
            s = self.D.src.get(tuple(r.split("/")))
            return (pl["meta"]["name"], s["url"]) if pl and s else None
        if a == "fh":
            f = self.D.fuhyo(r)
            s = next((v for (b, _), v in self.D.src.items() if b == r and v["file"] == f["source"]["file"]), None)
            return (re.sub(r"\.pdf.*$", "", s["label"]), s["url"]) if s else None
        return (pl["meta"]["name"], pl["meta"].get("url") or "") if pl else None

    def document(self, i):
        """資料1つ：名前、日付、根拠、掲載している事業・制度と欄とページ、旧版から写す節。"""
        na, mae = self.doc_na(i), self.mae_doc.get(i)
        intro = [self.B("mcp-shiryo-hani")]
        if mae:          # 名前と、種類、根拠、もとの資料の行は、旧版の応答の字
            title = S(mae[1][2:])
            e = next((n for n, x in enumerate(mae) if x.startswith("## ")), len(mae))
            intro += [S(x) for x in mae[2:e] if x.startswith(("- ", "  - "))]
        elif na:
            title = self.kagi(na[0], "document", i)
            d = self.D.hiduke(i)
            intro += [f'- {E(self.K.T("資料の一覧の表 hiduke、発言の日"))}：{self.hi(d)}'] if d else []
            intro += [f"- {self.moto_na()}：{S(na[1])}"] if na[1] else []
        else:
            tomeru(f"資料の名前を引けない（{i}）")
        kei = i.partition(":")[2].split("/")[0] if i.startswith(("pt:", "plan:")) else ""
        hoka = [j for j in self.doc_id if j != i and kei and j.startswith(("pt:", "plan:")) and j.partition(":")[2].split("/")[0] == kei]
        if hoka:
            intro.append(f'- {self.B("rm-doc-onaji")}：{"、".join(self.kagi(self.doc_na(j)[0], "document", j) for j in hoka)}')
        li = []
        for p, v in self.doc[i].items() if i in self.doc else ():
            t = [f"- {self.issue(p)}"]
            for t_, pg in v.items():
                pg = sorted({x for x in pg if x}, key=lambda x: (int(x) if x.isdigit() else 0, x))
                na_ = self.B("rg-suji-moto") if t_ == "genten" else self.ran_na(t_)
                t.append(f"  - {na_}" + (f'：{self.B("page", n=S("、".join(pg)))}' if pg else ""))
            li.append("\n".join(t))
        st = Setsu()
        st.tasu([f'## {self.B("rm-doc-jigyo")}'], li)
        if not li:
            intro.append(self.B("rm-doc-nashi"))
        return self.dasu(title, intro, st.blocks + self.copy_setsu("document", i, DOC_SETSU))

    # ---- 検索 ----

    def sagasu(self):
        """search の索引：名前と説明の文の字をそろえたものと、結果の1件の文。並びは、事業・制度、テーマ、論点、前の ID。"""
        J = dict(v=self.D.inp.read_json(rg.HS, "dict/variants.json"), s=self.D.inp.read_json(rg.HS, "dict/synonyms.json"))
        nz = Sagasu(dict(J, gyo=[], s=[]))
        gyo = []

        def tasu(i, na, setsu, t):
            gyo.append([i, nz.soroe(na), nz.soroe(setsu), owari(t)])
        for p, x in self.D.page.items():
            tasu(p, self.D.name(p), x["setsumei"], f'- {self.issue(p)}　{self.B("rm-jigyo-na")}\n  - {S(self.pg(p).setsumei_bun()[0][0])}{self.y(x["setsumei_jotai"])}')
        for i, x in self.D.thema.items():
            tasu(i, self.D.name(i), x["setsumei"], f'- {self.kagi(self.D.name(i), "theme", i)}　{self.B("rg-th-matome")}')
        for n, ps in self.oya.items():
            tasu(n, self.D.name(n), "", f'- {self.issue(n)}　{self.B("rg-ronten")}　{self.B("rm-haitte")}：{"、".join(map(self.issue, ps))}')
        for i in self.D.thema:
            for n in self.D.naka.get(i, []):
                if n not in self.oya and n not in self.D.page:
                    tasu(n, self.D.name(n), "", f'- {self.issue(n)}　{self.B("rg-ronten")}　{self.B("rg-th-matome")}：{self.kagi(self.D.name(i), "theme", i)}')
        for m in self.D.mae:
            tasu(m, self.D.name(m), "", f'- {self.issue(m)}　{self.B("rg-mae-dai")}')
        t = lambda k: owari(E(self.rm[k]))  # noqa: E731
        bun = {k: t("rm-sagasu-" + k) for k in ("dai", "setsu", "nashi", "ichibu", "midashi")}
        self.tsukatta |= {"rm-sagasu-" + k for k in bun}
        bun.update(atama=self.K.ji("mcp-atama"), bango=self.K.ji("mcp-tsuzuki-dai"), tsuzuki=self.K.ji("mcp-tsuzuki"), ji1=self.K.ji("rg-sagasu-1ji"))
        groups = [[nz.soroe(w) for w in g] for g in J["s"]]
        return dict(v=J["v"], s=groups, kazu=KENSAKU, bun=bun, gyo=gyo)

    # ---- ツールの説明 ----

    def tools(self):
        mae = {t["name"]: t for t in self.mae["tools"]}
        b = lambda k: owari(self.B(k))  # noqa: E731
        out = []
        for name, args in TOOLS:
            if name in MAE_TOOL:
                out.append(mae[name])
                continue
            a = []
            for n, kata, hitsuyo in args:
                if n == PAGE:
                    d = next(x for x in mae["item"]["args"] if x["name"] == PAGE)["description"]
                elif n == "table":
                    d = next(x for x in mae["document"]["args"] if x["name"] == n)["description"]
                elif n == "field":
                    erabu = "、".join([f"{no}（{v[0]}）" for no, v in self.D.bunya.items()] + [f"{NASHI}（{self.K.B('rg-bunya-nashi')}）"] + [f"{i}（{v}）" for i, v in self.wadai_na.items()])
                    d = owari(self.B("rm-hikisu-field", erabu=S(erabu)))
                elif n == "theme":
                    erabu = "、".join([f"{i}（{self.D.name(i)}）" for i in self.D.thema] + [f"{i}（{self.K.B(v[1])}）" for i, v in SHIRUSHI.items()] + [f"{i}（{self.mae_thema_na(i)}）" for i in MAE_THEMA])
                    d = owari(self.B("rm-hikisu-theme", erabu=S(erabu)))
                else:
                    d = b(f"rm-hikisu-{n}")
                a.append(dict(name=n, type=kata, required=hitsuyo, description=d))
            out.append(dict(name=name, description=b(f"rm-tool-{name}"), args=a))
        return out


class Sagasu:
    """search の引き方。mcp/src-ronten/sagasu.ts と同じ決まり（docs/mcp.md 7.3）。J は、索引（Tsukuru.sagasu）。"""

    def __init__(self, J):
        self.J = J
        self.onaji = {w: g for g in J["s"] for w in g}

    def soroe(self, s):
        """字をそろえる：異体字の表、NFKC、小文字。空白は除く。1字ずつ行う。"""
        v = self.J["v"]
        return "".join(re.sub(r"\s+", "", unicodedata.normalize("NFKC", v.get(c, c)).lower()) for c in s)

    KUGIRI = re.compile(r"[\s、。・「」『』（）()［］\[\]?？!！,，.．:：;；〜～\-/／\"'“”]+")

    def kotoba(self, q):
        """入力 → 言葉の並び。空白と記号で分け、どこにも無い言葉は、ひらがなの所でさらに分ける。1字の言葉は使わない。"""
        out = []
        for w in map(self.soroe, self.KUGIRI.split(q)):
            if len(w) < 2:
                continue
            ws = [w] if any(self.aru(w, x) for x in self.J["gyo"]) else [y for y in re.split("[ぁ-ゟ]+", w) if len(y) >= 2] or [w]
            out += [y for y in ws if y not in out]
        return out

    def aru(self, w, x):
        """言葉（か同じ意味の言葉）が、行 x のどこにあるか。2 は名前、1 は説明の文、0 は無い。"""
        ws = self.onaji.get(w, [w])
        return 2 if any(y in x[1] for y in ws) else 1 if any(y in x[2] for y in ws) else 0

    def sagasu(self, q):
        """→ (行の番号の並び, 全部の言葉がある行があるか, 言葉の数)。"""
        gyo, k = self.J["gyo"], q.strip()
        ate = [n for n, x in enumerate(gyo) if x[0] == k]
        if ate:
            return ate, True, 1
        ws, zen = self.kotoba(q), self.soroe("".join(self.KUGIRI.split(q)))
        ten = []
        for n, x in enumerate(gyo):
            a = [self.aru(w, x) for w in ws]
            if any(a):
                ten.append(((x[1] == zen, all(a), sum(v == 2 for v in a), sum(v > 0 for v in a), len(zen) > 1 and zen in x[1]), n))
        ten.sort(key=lambda t: ([-int(v) for v in t[0]], t[1]))
        return [n for _, n in ten], any(t[0][1] for t in ten), len(ws)

    def outou(self, q, page=1):
        """→ 応答の文。その番号の応答が無いときは None。"""
        b, n = self.J["bun"], self.J["kazu"]
        ns, zenbu, kazu = self.sagasu(q)
        atama = [b["atama"], "# " + b["dai"].replace("{q}", q.strip())]
        if not ns:
            return "\n".join(atama + [b["nashi"] if kazu else b["ji1"]]) if page == 1 else None
        m = -(-len(ns) // n)
        if not 1 <= page <= m:
            return None
        out = atama + ([b["bango"].replace("{n}", str(page)).replace("{m}", str(m))] if m > 1 else []) + [b["setsu"]] + ([] if zenbu else [b["ichibu"]])
        out += ["", "## " + b["midashi"]] + [self.J["gyo"][i][3] for i in ns[(page - 1) * n:page * n]]
        return "\n".join(out + (["", b["tsuzuki"].replace("{n}", str(page + 1))] if page < m else []))


# ---- 全部を作る ----

def tsukuru(D=None, mae=None):
    """→ (応答の JSON, Tsukuru, 印の付いた応答の文の並び（写したものは None）)。"""
    D = D or rg.Data()
    mae = mae or json.loads(bm.yomu(MAE_PATH))
    t = Tsukuru(D, mae)
    t.yomu_bunya()
    t.ichiran = rg.Ichiran(D)
    outou, bun, shirushi = {n: {} for n, _ in TOOLS if n != "search"}, [], []

    def ireru(tool, i, pages):
        k = bm.kagi([(tool, i)] if i else [])
        for n, p in enumerate(pages, 1):
            shirushi.append(p)
            bun.append(owari(p))
            outou[tool][bm.kagi(([(tool, i)] if i else []) + [(PAGE, str(n))])] = len(bun) - 1
            if n == 1:
                if k in outou[tool]:
                    tomeru(f"同じ ID の応答が2つある（{tool} {i}）")
                outou[tool][k] = len(bun) - 1

    def annai(tool, ids, k):
        """同じ案内の文を返す ID の並び。"""
        shirushi.append("\n".join([t.B("mcp-atama"), t.B(k)]))
        bun.append(owari(shirushi[-1]))
        for i in ids:
            if f"{tool}={i}" not in outou[tool]:
                outou[tool][f"{tool}={i}"] = len(bun) - 1

    for p in D.page:
        ireru("issue", p, t.jigyo(p))
    for n in t.oya:
        ireru("issue", n, t.naka(n))
    for i in D.thema:
        ireru("issue", i, t.annai(i, "rm-thema-issue", thema=t.kagi(D.name(i), "theme", i)))
        for n in D.naka.get(i, []):
            if n not in t.oya and n not in D.page:
                ireru("issue", n, t.thema_ronten(n))
    for m in D.mae:
        ireru("issue", m, t.mae_id(m))
    for g in t.group:
        ireru("issue", g, t.matome(g))
    mae_id = lambda tool: dict.fromkeys(k.split("&")[0].partition("=")[2] for k in mae["outou"][tool] if k)  # noqa: E731
    annai("issue", mae_id("issue"), "rm-mae-group")
    for k in D.shitsumon:
        ireru("question", f"iq:{k[0]}/{k[1]}", t.question(k))
    ireru("field", "", t.field_ichiran())
    for no in (*D.bunya, NASHI, *t.wadai_na):
        ireru("field", no, t.field(no))
    ireru("theme", "", t.theme_ichiran())
    for i in D.thema:
        ireru("theme", i, t.thema(i))
    for i in SHIRUSHI:
        ireru("theme", i, t.shirushi(i))
    for i in MAE_THEMA:
        ireru("theme", i, t.mae_thema(i))
    for d in t.deki:
        ireru("event", d, t.event(d))
    annai("event", mae_id("event"), "rm-mae-event")
    for i in t.doc_id:
        ireru("document", i, t.document(i))
    # 旧版から、字を変えずに写す応答
    utsushi = {}
    for tool in (*MAE_TOOL, "document"):
        for k, n in mae["outou"][tool].items():
            if tool in MAE_TOOL or "&table=" in k:
                if n not in utsushi:
                    utsushi[n] = len(bun)
                    bun.append(mae["bun"][n])
                    shirushi.append(None)
                outou[tool][k] = utsushi[n]
    nai = {n: owari(t.B("rm-nai", tool=n)) + owari(t.B("rm-hani-nai")) for n, _ in TOOLS}
    data = dict(name=bm.NAME, version=VERSION, description=owari(t.B("rm-setsumei")), instructions=read_instructions() + "\n- " + owari(t.B("rm-hani-nai")),
                top=owari(t.B("rm-top", name=bm.NAME)), tools=t.tools(), nai=nai, outou=outou, bun=bun, sagasu=t.sagasu())
    return data, t, shirushi


# ---- 検査 ----

def kakko_gyo(pages):
    """応答の文の並び → 行の ID のある項目の (ID, 項目の字) の並び。"""
    out = []
    for t in pages:
        for x in re.split(r"\n(?=- |#|\n)", t):
            m = re.search(RX_GYO + "$", x.split("\n")[0])
            if x.startswith("- ") and m:
                out.append((m.group(1), x))
    return out


def kensa(path=OUT, t=None, shirushi=None, mae=None, out=sys.stdout):
    """path の応答を、表の字から調べる。→ 終了コード。t と shirushi は、tsukuru が返すもの。"""
    data, D = json.loads(bm.yomu(path)), t.D
    O, bun = data["outou"], data["bun"]
    rm = lambda k: t.rm[k]  # noqa: E731
    r = lambda p: rh.read_tsv(p)  # noqa: E731
    kekka, kazu = [], collections.OrderedDict()

    def ck(na, ng):
        kekka.append((na, list(ng)))

    def pages(tool, i):
        n, ps = 1, []
        while f"{tool}={i}&page={n}" in O[tool]:
            ps.append(bun[O[tool][f"{tool}={i}&page={n}"]])
            n += 1
        return ps
    keys = lambda tool: {k for k in O[tool] if "&" not in k and not k.startswith("page=")}  # noqa: E731
    onaji = lambda s: re.sub(r"\s+", "", s.replace("\\n", ""))  # noqa: E731
    thema = [x["ronten"] for x in r("taio/ronten-thema.tsv")]
    page = [x["id"] for x in r("teigi/ronten-page.tsv")]
    naka = collections.OrderedDict()
    for x in r("teigi/ronten-naka.tsv"):
        naka.setdefault(x["naka"], []).append(x["ue"])
    midashi = r("taio/ronten-thema-midashi.tsv")

    # 1. どの ID にも応答がある
    hoshii = [("issue", "事業・制度とテーマ", page), ("issue", "論点", naka), ("issue", "論点のグループ", [x["id"] for x in midashi]),
              ("issue", "前の ID", dict.fromkeys(x["mae"] for x in r("teigi/ronten-mae.tsv"))), ("issue", "旧版の論点の表の ID", [x["id"] for x in r("teigi/jiko.tsv")]),
              ("question", "質問項目", [f"iq:{a}/{b}" for a, b in D.shitsumon]), ("field", "分野", [*D.bunya, NASHI]), ("theme", "テーマ", [*thema, *SHIRUSHI]),
              ("event", "出来事", [x["id"] for x in r("teigi/dekigoto.tsv")])]
    hoshii += [(tool, f"旧版の ID（{tool}）", dict.fromkeys(k.split("&")[0].partition("=")[2] for k in v if k and not k.startswith("page="))) for tool, v in mae["outou"].items()]
    for tool, na, ids in hoshii:
        ids = list(ids)
        kazu[f"ID：{na}"] = len(ids)
        ck(f"応答がある（{na}）", [i for i in ids if f"{tool}={i}" not in O[tool]])

    # 2. 表の行が、事業・制度の応答と論点の応答に、1回ずつ、表の字のまま出ている
    hikenai = {(f, n) for f, n, _, _ in D.hikenai}
    jotai = lambda v: "（" + rm(t.data["状態"][v]) + "）"  # noqa: E731
    aru_p, aru_n, gyo = collections.defaultdict(list), collections.defaultdict(list), {}
    for i in page:
        for k, x in kakko_gyo(pages("issue", i)):
            aru_p[i].append(k)
            gyo.setdefault(k, set()).add(x)
    for i in naka:
        for k, x in kakko_gyo(pages("issue", i)):
            aru_n[i].append(k)
            gyo.setdefault(k, set()).add(x)
    want_p, want_n, ji, url, inyo, nai_inyo, mita = collections.defaultdict(list), collections.defaultdict(list), [], [], [], [], {}
    dasanai, suji_nai, kankei, midashi_ng, chuki = [], [], [], [], []
    nokori = {(x["ronten"], x["moto"], x["atai"]) for x in ({**y, "atai": y["ji"]} for y in r(rh.NOKORI)) if x["hyo"] == "suji-atai"}
    inyo_na = {k: D.K.ji(k) for k in ("rg-inyo", "rg-inyo-toi", "rg-inyo-kotae", "rg-inyo-hokoku")}
    miteinai, bun_hyo = collections.Counter(), {x["line"] for x in D.bun.values()}
    for h in D.HYO:
        for n, x in enumerate(r(f"taio/ronten-{h}.tsv"), 1):
            if (f"taio/ronten-{h}.tsv", n) in hikenai or not x["ronten"]:
                continue
            if x.get("dasanai"):
                dasanai.append(f"suji:{n}")
                continue
            k = x["id"] if h == "keika" else f"{h}:{n}"
            if h == "kisai":          # 同じ場所、引用、要約、論点の行は1つにする
                s = (x["ronten"], x["naka"], x["moto"], x["inyo"], x["naiyo"])
                if s in mita:
                    continue
                mita[s] = k
            kazu[f"行：{h}"] = kazu.get(f"行：{h}", 0) + 1
            want_p[x["ronten"]].append(k)
            if x.get("naka"):
                want_n[x["naka"]].append(k)
            bs_ = gyo.get(k, set())
            if len(bs_) != 1:
                ji.append(f"{k}：項目の字が {len(bs_)} とおり")
                continue
            b = next(iter(bs_))
            kumi = {"keika": [("yoyaku", "yoyaku_jotai"), ("shutai", "")], "yoin": [("yoin", "yoin_jotai")], "korekara": [("nani", "nani_jotai"), ("sonogo", "sonogo_jotai"), ("ato_shiryo", ""), ("jiki", "")],
                    "suji": [("komoku", ""), ("kubun", ""), ("jiten", ""), ("atai", "")], "kisai": [("naiyo", "naiyo_jotai")], "yosan": [], "shiteki": []}[h]
            for c, j in kumi:
                if x[c] and (t.hi_naosu(x[c]) if c in ("sonogo", "ato_shiryo") else x[c]) + (jotai(x[j]) if j else "") not in b:
                    ji.append(f"{k} {c}")
            if "yomi" in x and h in ("suji", "yosan", "shiteki") and jotai(x["yomi"]) not in b.split("\n")[0]:
                ji.append(f"{k} yomi")
            if h == "yosan" and "：" + D.jigyo(x["jigyo"])["gaku"] not in b:
                ji.append(f"{k} gaku")
            # もとの資料
            for m in re.split("[,;]", x["jigyo"] if h == "yosan" else "" if h == "shiteki" else x["moto"]):
                if m and (f"#sid={m[3:].split('/')[0]}" if m.startswith("sp:") else f"（document：{t.jigyo_doc(m)}）") not in b:
                    url.append(f"{k} {m}")
                if page_no(m) and not re.search(rf"[　、]{page_no(m)}(、\d+)*ページ", b):
                    url.append(f"{k} {m} ページ")
            if "https://" not in b:
                url.append(k)
            # 引用
            q = re.search(r"\n  - (" + "|".join(map(re.escape, inyo_na.values())) + ")：(「.*?」)(?=\n  |$)", b, re.S)
            moto = D.shiteki_yomu(x["moto"])["ji"] if h == "shiteki" else x.get("inyo", "")
            if h == "shiteki":          # 本文は、ページの字の並びで途中に別の欄の字が入ることがあるので、入力の施策検証の文の表とも照合する
                ok = True if onaji(moto) in onaji(D.text(x["moto"].split("/")[0])) else None if moto in bun_hyo else False
            else:
                ok = inyo_shogo(D, x) if moto else None
            if moto and ok is False:
                nai_inyo.append(k)
                if q or rm("rm-inyo-nashi") not in b:
                    inyo.append(f"{k}：一致しない引用が出ている")
            elif moto:
                if not q or onaji(q.group(2)) != onaji(kakko(rg.modosu(moto).strip())):
                    inyo.append(f"{k}：引用の字が違う")
                kazu["引用"] = kazu.get("引用", 0) + 1
                miteinai["引用のうち、入力の本文と照合したもの" if ok else "引用のうち、入力の施策検証の文の表と照合したもの" if h == "shiteki" else "引用のうち、入力に本文が無く、表の字とだけ照合したもの"] += 1
            elif q:
                inyo.append(f"{k}：表に無い引用")
            # 引用の見出しと、答弁した人。発言した人の役職から、別に決める
            if q and rh.RX_CHUKI.search(q.group(2)):
                chuki.append(k)
            if h == "keika" and x["toi"]:
                hs = [D.sid[m[3:].split("/")[0]] for m in x["moto"].split(",")]
                giin_ = lambda y: bool(re.fullmatch(r"\d+番", y["role"] or ""))  # noqa: E731
                aru_ = {giin_(y) for y in hs if all(rh.inyo_norm(a) in rh.inyo_norm(y["text"]) for a in rh.RX_SHORYAKU.split(rg.modosu(x["inyo"])))}
                na = "rg-inyo-hokoku" if x["toi"].startswith("sp:") else "rg-inyo-toi" if aru_ == {True} else "rg-inyo-kotae" if aru_ == {False} else ""
                nashi_ = not x["toi"].startswith("sp:") and all(map(giin_, hs))
                kazu["答弁した人が無い質問と答弁の行"] = kazu.get("答弁した人が無い質問と答弁の行", 0) + nashi_
                if (q and q.group(1) != inyo_na.get(na)) or (f"\n  - {rm('rm-kotae')}：{D.K.ji('rg-kotae-nashi')}" in b) != nashi_:
                    midashi_ng.append(k)
                if q:
                    kazu[f"見出し：{q.group(1)}"] = kazu.get(f"見出し：{q.group(1)}", 0) + 1
            elif q and q.group(1) != inyo_na["rg-inyo"]:
                midashi_ng.append(k)
            if h == "suji":
                v = D.hon.suji_aru(x) if hasattr(D, "hon") else False
                kazu["数値のうち、値の数字を引用か本文と照合したもの"] = kazu.get("数値のうち、値の数字を引用か本文と照合したもの", 0) + (v is True)
                kazu["数値のうち、ページか本文が無いので照合していないもの"] = kazu.get("数値のうち、ページか本文が無いので照合していないもの", 0) + (v is None)
                if v is False and (x["ronten"], x["moto"], x["atai"]) not in nokori:
                    suji_nai.append(k)
                if x["moto"].startswith("sp:") and D.K.D("もとの資料との関係", rh.KONO_SHIRYO) in b:
                    kankei.append(k)
    ck("表の行が、事業・制度の応答に1回ずつある", [i for i in page if sorted(aru_p[i]) != sorted(want_p[i])])
    ck("論点の行が、論点の応答に1回ずつある", [n for n in naka if sorted(aru_n[n]) != sorted(want_n[n])])
    ck("要約、数値などと、読みの状態が、表の字のまま出ている", ji)
    ck("どの行にも、もとの資料と URL がある", url)
    ck("引用が、表の字と、入力の本文と一致する", inyo)
    ck("数値の値の数字が、引用か、もとの資料に示した発言か資料の本文にある", suji_nai)
    ck("会議録をもとの資料とする数値に、「この資料に書かれた数値」と出ていない", kankei)
    ck("引用に、ツールの注の字が無い", chuki)
    ck("引用の見出しと、答弁した人が無いことの文が、発言した人のとおりである", midashi_ng)
    ck("出さない数値の行が、応答に無い", [k for k in dasanai if k in gyo])
    kazu["出さない数値の行（表の dasanai）"] = len(dasanai)
    kazu.update(miteinai)
    kazu["引用を出していない行（本文と一致しない）"] = len(nai_inyo)
    kazu["出していない行（資料の名前を引けない）"] = len(hikenai)
    setsumei = {x["id"]: x for x in r("teigi/ronten-page.tsv")}
    na_s = D.K.T("項目の表 nani")
    ck("説明の文が、表の字のまま出ている", [i for i in page if i not in thema and onaji("".join(re.findall(r"(?m)^- (.*)" + re.escape(jotai(setsumei[i]["setsumei_jotai"])) + "$",
       "\n".join(x for x in "\n".join(pages("issue", i)).split("\n## ") if x.split("\n")[0] in (na_s, na_s + "（続き）"))))) != onaji(setsumei[i]["setsumei"])])
    ck("質問項目の応答に、経過の行が1回ずつある", [k for k, v in D.shitsumon.items() if sorted(a for a, _ in kakko_gyo(pages("question", f"iq:{k[0]}/{k[1]}"))) != sorted(x["id"] for x in v)])
    for i, (s, _) in SHIRUSHI.items():
        na = D.K.rg[s]
        want = sorted(x["id"] for x in r("taio/ronten-keika.tsv") if na in x["shirushi"].split(";"))
        kazu[f"印の行：{i}"] = len(want)
        ck(f"印の付いた行が、1回ずつある（{i}）", [] if sorted(k for k, _ in kakko_gyo(pages("theme", i))) == want else [i])

    # 3. テーマのまとめ
    ko, ts, tk, ng = r("taio/ronten-thema-komoku.tsv"), {x["id"]: x for x in r("taio/ronten-thema-tsui.tsv")}, r("taio/ronten-thema-tokubetsu.tsv"), []
    for m in midashi:
        g = "\n".join(pages("issue", m["id"]))
        rows = dict(kakko_gyo(pages("issue", m["id"])))
        ks = [x for x in ko if x["midashi"] == m["id"]]
        ng += [f"{m['id']} {x['id']}" for x in ks if f"- {x['bun']}{jotai(x['bun_jotai'])}" not in g]
        ids = {j for x in ks for j in rt.wake(x["tsui"])} | {x["id"] for x in tk if m["id"] in rt.wake(x["midashi"])}
        ng += [f"{m['id']}：行が合わない"] if set(rows) != ids or len(kakko_gyo(pages("issue", m["id"]))) != len(ids) else []
        for j in ids:
            x = ts.get(j) or next(y for y in tk if y["id"] == j)
            for c in ("ronshi", "toben") if j in ts else ("toi_yoshi", "uketa", "yoshi"):
                if x[c] and x[c] + jotai(x[c + "_jotai"]) not in rows.get(j, ""):
                    ng.append(f"{m['id']} {j} {c}")
            ng += [f"{m['id']} {j} {y}" for y in rt.wake(x["moto"]) if "#sid=" + y[3:].split("/")[0] not in rows.get(j, "")]
        ng += [f"{m['id']} {c}" for c in ("yoyaku", "yoyaku_mae") if m[c] and m[c] + jotai(m[c + "_jotai"]) not in g]
    for i in thema:
        g = "\n".join(pages("theme", i))
        ng += [f"{i} {x['bun'][:20]}" for x in r("taio/ronten-thema-zentai.tsv") if x["ronten"] == i and x["bun"] + jotai(x["bun_jotai"]) not in g]
        sh = [x for x in r("taio/ronten-thema-shitsumon.tsv") if x["ronten"] == i]
        kazu["テーマで読んだ質問項目"] = len(sh)
        ng += [f"{i} {x['shitsumon']}" for x in sh if f"（question：{x['shitsumon']}/{x['n']}）" not in g]
    for x in r("teigi/dekigoto.tsv"):
        g = "\n".join(pages("event", x["id"]))
        ng += [x["id"]] if x["naiyo"] + jotai(x["naiyo_jotai"]) not in g or "https://" not in g else []
    ck("テーマのまとめ、論点のグループ、出来事の文と行が、表のとおりにある", ng)

    # 4. 分野：事業・制度と、一般質問の質問項目の全部
    f = {no: "\n".join(pages("field", no)) for no in [*D.bunya, NASHI, *t.wadai_na]}
    ng = [f"{i} {o}" for i in D.page for o in {o[0] for o in D.oku(i)} or {NASHI} if not re.search(rf"(?m)^- .*（issue：{re.escape(i)}）", f[o])]
    ck("事業・制度が、置く先の分野の応答にある", ng)
    toi = {(x["from"], int(x["n"])) for x in t.bunya_gyo}
    kazu["一般質問の質問項目（分野の一覧）"], zen = len(toi), "\n".join(f.values())
    ck("一般質問の質問項目が、分野か話題の応答にある", [k for k in toi if (f"（question：iq:{k[0]}/{k[1]}）" if k in D.shitsumon else "「" + t.ippan[k]["title"] + "」") not in zen])

    # 5. 上限、続き、目次
    nagai = [n for n, x in enumerate(bun) if len(x) > JOGEN]
    kazu["いちばん長い応答（字）"], kazu["上限を超える応答（項目1つだけ）"] = max(map(len, bun)), len(nagai)
    ck("1回の応答が上限まで（超えるのは、項目1つだけのとき）", [n for n in nagai if len(re.findall(r"(?m)^- ", bun[n])) != 1])
    ck("続きの応答が、節の見出しから始まる", bm.setsu_nashi(bun, O))
    ng, tsuzuki = [], lambda n: D.K.ji("mcp-tsuzuki").format(n=n)
    for tool, v in O.items():
        g = collections.defaultdict(dict)
        for k, n in v.items():
            m = re.fullmatch(r"(.*?)&?page=(\d+)", k)
            if m:
                g[m.group(1)][int(m.group(2))] = n
        for k, ps in g.items():
            m = len(ps)
            if sorted(ps) != list(range(1, m + 1)) or v.get(k) != ps[1]:
                ng.append((tool, k))
            for a, n in ps.items():
                x = bun[n].split("\n")
                if (m > 1) != (x[2] == f"（{a}／{m}）") or (a < m) != (x[-1] == tsuzuki(a + 1)):
                    ng.append((tool, k, a))
    ck("続きの番号が、抜けなく続く", ng)
    # 事業・制度は、全部が上限に収まるときだけ1回で返し、そのとき目次が無い。続きが1つのものは、目次を除いて1回分につなぎ、上限を超えることを見る
    ng, hitotsu, mokuji = [], 0, f"## {rm('rm-mokuji')}"
    for i in page:
        ps = pages("issue", i)
        aru = any(re.search(rf"(?m)^{mokuji}$", x) for x in ps)
        if i in thema:
            continue
        hitotsu += len(ps) == 1
        if aru != (len(ps) > 1) or (rm("rm-jigyo-zenbu") in ps[0]) != (len(ps) == 1):
            ng.append(i)
        elif len(ps) == 2:
            a = ps[0].split("\n\n" + mokuji + "\n")[0].replace("（1／2）\n", "", 1).replace(rm("rm-jigyo"), rm("rm-jigyo-zenbu"), 1)
            if len(a) + 1 + len("\n".join(ps[1].split("\n")[3:])) <= JOGEN:
                ng.append(i)
    kazu["1回で全部を返す事業・制度"], kazu["1回めに目次を返す事業・制度"] = hitotsu, len(page) - len(thema) - hitotsu
    ck("事業・制度は、上限に収まるときだけ、目次を作らずに1回で返す", ng)
    ng, n_mo = [], 0
    for i in page:
        ps = pages("issue", i)
        mo = re.search(rf"(?ms)^## {rm('rm-mokuji')}\n(.*?)(?=^## (?!{rm('rm-mokuji')})|\Z)", "\n".join(ps))
        for x in re.findall(r"(?m)^- (.*（page：\d+）.*)$", mo.group(1)) if mo else []:
            ron = re.match(r"((?:(?!（page：).)*?)：(?=[^：]*（page：\d+）)", x)
            for na, n in re.findall(r"([^、：（）]+)（page：(\d+)）", x[ron.end():] if ron else x):
                n_mo += 1
                h = f"## {na}" if not ron else f"## {ron.group(1)}" if ron.group(1) == rm("rm-hoka") else f"## {D.K.ji('rg-ronten')}：{ron.group(1)}（"
                s, hit = None, None
                for a, p in enumerate(ps, 1):
                    for y in p.split("\n"):
                        s = y if y.startswith("## ") else s
                        if hit is None and (y.startswith(f"### {na}") and s and s.startswith(h) if ron else y == f"## {na}"):
                            hit = a
                ng += [(i, x[:30], na, n, hit)] if str(hit) != n else []
    kazu["目次の番号"] = n_mo
    kazu["1回めの応答に目次の初めが入らない事業・制度"] = sum(f"## {rm('rm-mokuji')}\n" not in pages("issue", i)[0] for i in page if i not in thema and len(pages("issue", i)) > 1)
    ck("目次の番号の先に、その欄がある", ng)

    # 6. 応答に出る ID に、応答がある
    ng = set()
    for x in bun:
        for tool, i in re.findall(r"（(theme|issue|item|facility|document|event|field|review|question)：([^（）]+(?:\([^()]*\))?)）", x):
            if f"{tool}={i}" not in O[tool]:
                ng.add((tool, i))
    ck("応答に出る ID に、応答がある", sorted(ng))

    # 7. 議員ごとの見出し、数、並びが無い。検索の索引は、名前と説明の文だけ
    giin = {x["member"] for x in t.ippan.values() if x["member"]}
    tsukutta = [b for b, y in zip(bun, shirushi) if y]
    ng = [x for b in tsukutta for x in b.split("\n") if x.startswith("#") and any(g + " 議員" in x or g + "議員" in x for g in giin)]
    ng += [x for b in bun for x in b.split("\n") if re.search("(" + "|".join(map(re.escape, giin)) + r") 議員[　 ：]*\d+(件|回|問)", x)]
    ng += [a["name"] for x in data["tools"] for a in x["args"] if a["name"] not in {*(n for n, _ in TOOLS), "table", "breakdown", PAGE}]
    ck("議員ごとの見出し、数、並び、引数が無い", ng)
    nz = Sagasu(dict(data["sagasu"])).soroe
    want = {i: (nz(D.name(i)), nz(setsumei[i]["setsumei"]) if i in setsumei else "") for i in [*page, *naka, *D.mae]}
    ck("検索の索引が、名前と説明の文だけで、全部ある", [x[0] for x in data["sagasu"]["gyo"] if want.get(x[0]) != (x[1], x[2])] + sorted(set(want) ^ {x[0] for x in data["sagasu"]["gyo"]}))
    kazu["検索の索引の行"] = len(data["sagasu"]["gyo"])

    # 8. 言葉
    ng, kotoba = [], bn.read_kotoba()
    hoka = [E(x) for x in [data["description"], data["top"], data["instructions"], *data["nai"].values()]] + [E(t.rm[k]) for k in t.rm]
    for x in [x for x in shirushi if x] + hoka:
        x = RX_IKARI.sub("", x)
        ng += [m for _, m in bn.kotoba_problems(f"<p>{x}</p>", *kotoba)]
        ng += [w for w in ("中の論点", "ページの論点", "対象の行") if w in bn.drop_marked(x)]
    ck("使わない言葉が無い", dict.fromkeys(ng))
    rx = re.compile("[" + bn.A + bn.B + "]|<i n=|</?span|&(amp|lt|gt|quot|#x27);|\\\\n|\\{[a-z]+\\}")
    ck("作業用の字と、読めない字が無い", [(n, m.group(0)) for n, x in enumerate(bun) for m in [rx.search(x)] if m] + [(n, c) for n, x in enumerate(bun) for c, _ in shogo.yomenai(x)])
    ck("rm- の言葉の行を、どれも使っている", sorted(set(t.rm) - t.tsukatta))

    # 9. 旧版から写したもの
    ng = [(tool, k) for tool in (*MAE_TOOL, "document") for k, n in mae["outou"][tool].items()
          if (tool in MAE_TOOL or "&table=" in k) and bun[O[tool][k]] != mae["bun"][n]]
    ck("旧版から写した応答が、旧版の字と同じ", ng)
    gyo_ = {x for tool in ("field", "theme", "document") for k, n in mae["outou"][tool].items() for x in mae["bun"][n].split("\n")}
    ng = []
    for tool, ids, setsu in (("field", D.bunya, FIELD_SETSU), ("theme", MAE_THEMA, THEMA_SETSU), ("document", t.mae_doc, DOC_SETSU)):
        for i in ids:
            d = setsu_wakeru(pages(tool, i))
            m = [x for s in setsu for x in d.get(s, []) if x not in gyo_]
            ng += [(tool, i, x[:40]) for x in m]
    ck("旧版から写した節の行が、旧版の字と同じ", ng)

    # 10. 大きさ
    kazu.update({"応答の文": len(bun), "組": sum(map(len, O.values())), "圧縮したデータ（バイト）": os.path.getsize(path), "展開した JSON（バイト）": len(bm.yomu(path).encode())})
    nobi = {(tool, k.split("&page=")[0]): 0 for tool, v in O.items() for k in v if "&page=" in k}
    for tool, v in O.items():
        for k in v:
            if "&page=" in k:
                nobi[tool, k.split("&page=")[0]] += 1
    (tool, k), n = max(nobi.items(), key=lambda a: a[1])
    kazu["いちばん続きの多い応答"] = f"{n}（{tool}：{k.partition('=')[2]}）"
    ck(f"応答の文の数が {BUN_MAX:,} まで", [len(bun)] if len(bun) > BUN_MAX else [])
    if len(bun) > BUN_CHUI:
        print(f"注意：応答の文が {len(bun):,}。上限は {BUN_MAX:,}", file=out)
    for k, v in kazu.items():
        print(f"  {k}：{v:,}" if isinstance(v, int) else f"  {k}：{v}", file=out)
    dame = [(na, ng) for na, ng in kekka if ng]
    for na, ng in dame:
        print(f"止めた：{na}：{len(ng)} 件", file=out)
        for x in ng[:10]:
            print(f"  - {x}", file=out)
    print(f"検査 {len(kekka)} のうち、通ったもの {len(kekka) - len(dame)}", file=out)
    return 1 if dame else 0


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def main(argv=None):
    p = argparse.ArgumentParser(description="新しい版の論点ノートの MCP の応答を作る")
    p.add_argument("--out", default=OUT)
    p.add_argument("--kensa", action="store_true")
    p.add_argument("--search", nargs="+")
    a = p.parse_args(sys.argv[1:] if argv is None else argv)
    if a.search:
        page = int(a.search[1]) if len(a.search) > 1 else 1
        data = json.loads(bm.yomu(a.out))
        print(Sagasu(data["sagasu"]).outou(a.search[0], page) or data["nai"]["search"])
        return 0
    if os.path.realpath(a.out).startswith(os.path.realpath(os.path.join(REPO, "mcp")) + os.sep):
        print("止めた：公開される場所（mcp/）には書かない", file=sys.stderr)
        return 1
    hajime, mae = sha(MAE_PATH), json.loads(bm.yomu(MAE_PATH))
    data, t, shirushi = tsukuru(mae=mae)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    n = bm.kaku(a.out, bm.dumps(data))
    print(f"{os.path.relpath(a.out, REPO)}：応答の文 {len(data['bun']):,}、{n:,} バイト")
    code = kensa(a.out, t, shirushi, mae) if a.kensa else 0
    if sha(MAE_PATH) != hajime:
        print("止めた：旧版の応答（mcp/data/outou.json.gz）が変わった", file=sys.stderr)
        return 1
    return code


if __name__ == "__main__":
    sys.exit(main())
