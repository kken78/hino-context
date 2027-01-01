"""新しい版の論点ノートの、テーマのまとめの9つの表を作るツールと検査（SCHEMA.md 9.17。2027-01-01）。

表のもと（taio/yomi-thema/hitozukuri/）、リポジトリの表（teigi/ronten.tsv、teigi/jiko.tsv、taio/ronten-keika.tsv）、論点の ID の台帳
（taio/yomi-ronten/id-ronten.tsv）、inputs-ronten.lock.json の版の入力だけから、次の表を作る。手で行を書かない。
  taio/ronten-thema.tsv・ronten-thema-shitsumon.tsv・ronten-thema-midashi.tsv・ronten-thema-komoku.tsv・ronten-thema-tsui.tsv・
  ronten-thema-tokubetsu.tsv・ronten-thema-dekigoto.tsv・ronten-thema-zentai.tsv
  teigi/dekigoto.tsv
あわせて、見出し、項目、対、特別職の答弁、出来事の ID の台帳（taio/yomi-thema/hitozukuri/id-thema.tsv）を作る。

ID の台帳は、読んでから書く。台帳にある物は台帳の ID をそのまま使い、無い物には、これまでに使った番号の最大の次から続きの番号を付ける。
台帳に在って、表のもとに無くなった物は、列 hazushita を 1 にして残し、番号を使い回さない（SCHEMA.md 9.2）。

テーマの論点と、テーマのために足した論点の行は、tools/ronten_hyo.py が teigi/ronten.tsv に作る（SCHEMA.md 9.3）。表のもとの論点を
足したときは、tools/ronten_hyo.py を先に動かす。

使い方：
  python3 -B tools/ronten_thema.py
      9つの表と、ID の台帳を作って書く。
  python3 -B tools/ronten_thema.py --kensa
      作り直し、コミット済みのファイルと1字も違わないことを確認し、表の形と、SCHEMA.md 9.17.11 の13の検査を行う
      （tools/kensa.py に入っている）。違いか、止まった検査があれば、件数と該当を示して終了コード 1 で終わる。ファイルは書かない。

入力の場所と読み方は、tools/ronten_hyo.py と同じ（環境変数 HINO_CONTEXT_INPUTS、`git show <SHA>:<path>`）。
"""
import collections
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import inputs  # noqa: E402
import kasanari  # noqa: E402
import ronten_hyo as rh  # noqa: E402

REPO = rh.REPO
HS, SP, TD = rh.HS, rh.SP, rh.TD
FOLDER = "hitozukuri"
YOMI = f"{rh.THEMA}/{FOLDER}"
ID_THEMA = f"{YOMI}/id-thema.tsv"
COLUMNS_ID = ["shu", "bango", "id", "hazushita"]

TH, SH, MI, KO, TS, TO, DT, ZE = (f"taio/ronten-thema{x}.tsv" for x in
                                  ("", "-shitsumon", "-midashi", "-komoku", "-tsui", "-tokubetsu", "-dekigoto", "-zentai"))
DE = "teigi/dekigoto.tsv"
COLUMNS = {f: c.split() for f, c in {
    TH: "ronten kugiri kugiri_mae kugiri_nendo chu",
    SH: "ronten shitsumon n ireta riyu yomi chu",
    MI: "id ronten oki bunya name name_jotai yoyaku yoyaku_jotai yoyaku_mae yoyaku_mae_jotai chu",
    KO: "id midashi shu ki bun bun_jotai tsui ronten ronten_yomi chu",
    TS: "id ronten shitsumon n kubun ronshi ronshi_jotai toi toben toben_jotai moto saishitsumon shiryo_toi shiryo_toben soshiki chu",
    TO: "id ronten shitsumon n moto toi toi_yoshi toi_yoshi_jotai uketa uketa_jotai yoshi yoshi_jotai midashi chu",
    DE: "id hi name shutai naiyo naiyo_jotai moto chu",
    DT: "ronten dekigoto midashi yomi chu",
    ZE: "ronten ki shu bun bun_jotai komoku shirushi chu"}.items()}
# 表のもとのファイルと列（taio/yomi-thema/hitozukuri/README.md）
COLUMNS_MOTO = {f: c.split() for f, c in {
    "thema": "bango kugiri kugiri_mae kugiri_nendo chu",
    "ronten": " ".join(rh.COLUMNS_THEMA),
    "bunya-taio": "bunya_mei bunya",
    "midashi": "bango name name_jotai oki bunya_mei yoyaku yoyaku_jotai yoyaku_mae yoyaku_mae_jotai",
    "shitsumon": "shitsumon n bango hantei riyu yomi chu",
    "tsui": "bango shitsumon n kubun ronshi ronshi_jotai toi toben toben_jotai moto saishitsumon shiryo_toi shiryo_toben soshiki chu",
    "komoku": "bango midashi shu ki nen bun bun_jotai shoku tsui ronten ronten_yomi chu",
    "tokubetsu": "bango shitsumon n moto toi toi_yoshi toi_yoshi_jotai uketa uketa_jotai yoshi yoshi_jotai midashi chu",
    "dekigoto": "bango hi name shutai naiyo naiyo_jotai moto midashi midashi_chu chu",
    "zentai": "ki shu bun bun_jotai komoku shirushi chu",
    "irenai": "hyo bango nani riyu"}.items()}
# ID の種類 → (頭の字、桁、表)
SHU_ID = {"見出し": ("m", 5, MI), "項目": ("j", 6, KO), "対": ("t", 6, TS), "特別職の答弁": ("s", 5, TO), "出来事": ("d", 4, DE)}

IRETA, NASHI, IRENAI = "入れた", "読んだが、見出しに入った要素が無い", "入れなかった"
TOKUBETSUSHOKU = {"町長", "副町長", "教育長"}
KOTAENAOSHI = "あとで答え直した答弁"          # 対の注にこの字がある行の答弁は、同じ議員の一般質問の別の題の所にあってよい
TSUKAWANAI = ("問うた", "問われた")
MARU = [chr(c) for c in (*range(0x2460, 0x2474), *range(0x3251, 0x325f))]      # ①〜⑳、㉑〜㉞


class ThemaError(rh.RontenError):
    """表のもとか入力の誤り。該当を示して止める。"""


def wake(s):
    return [t for t in s.split(",") if t]


# ---- 読む ----

class Moto:
    """表のもとと、リポジトリの表。"""

    def __init__(self, root=REPO):
        for f, c in COLUMNS_MOTO.items():
            path = f"{YOMI}/{f}.tsv"
            with open(os.path.join(root, path), encoding="utf-8", newline="") as fh:
                setattr(self, f.replace("-", "_"), inputs.read_tsv(fh.read(), path, c))
        self.daicho = inputs.read_tsv(rh.yomu((ID_THEMA,), root)[ID_THEMA], ID_THEMA, COLUMNS_ID) \
            if os.path.exists(os.path.join(root, ID_THEMA)) else []
        self.hyo = {t: rh.read_tsv(t, root) for t in ("teigi/ronten.tsv", "teigi/jiko.tsv", "taio/ronten-keika.tsv")}
        self.id_ronten = {r["kotogara"]: r["id"] for r in rh.read_tsv(rh.ID_RONTEN, root)
                          if r["page"] == f"{rh.THEMA_PAGE}{FOLDER}" and r["hazushita"] != rh.HAZUSHITA}


class Nyuryoku:
    """inputs-ronten.lock.json の版の入力のうち、テーマのまとめに要るもの。"""

    def __init__(self):
        self.n = rh.Nyuryoku()
        self.idx = self.n.idx
        self.ippan = {("iq:" + r["from"], r["n"]): r for r in self.n.tsv(HS, "data/ippan.tsv")}
        self.idk = rh.IdKensa(self.n)
        sogo = self.n.inp.read_json(SP, self.n.plans["sogo6"])
        self.bunya = {g["name"]: g["no"] for t in sogo["tabs"] if t["id"] == "mokuhyo"
                      for b in t["blocks"] if b.get("type") == "programs" for g in b["groups"]}
        if sorted(self.bunya.values()) != sorted(MARU):
            raise ThemaError("総合計画の分野が34でない")
        # 一般質問の表の turns にある発言 → 質問項目
        self.turns = collections.defaultdict(set)
        for k, r in self.ippan.items():
            for t in filter(None, r["turns"].split(";")):
                self.turns[t.split(":")[0]].add(k)
        self.narabi = collections.defaultdict(list)
        for s in sorted(self.idx):
            self.narabi[s.rsplit("_", 1)[0]].append(s)
        self.ichi = {s: i for v in self.narabi.values() for i, s in enumerate(v)}

    def dai(self, sid):
        """発言 → 質問項目の集まり。一般質問の表の turns にある議員の発言は、その質問項目。ほかの発言は、同じ会議の中で前にさかのぼり、
        最初に見つかった議員の発言の質問項目とする。"""
        v = self.narabi[sid.rsplit("_", 1)[0]]
        for i in range(self.ichi[sid], -1, -1):
            if v[i] in self.turns:
                return self.turns[v[i]]
        return set()

    def hanasu(self, sid):
        return self.idx[sid]["role"], self.idx[sid]["name"]


# ---- 作る ----

class Daicho:
    """見出し、項目、対、特別職の答弁、出来事の ID の台帳。足した物は、種類ごとの続きの番号を付けて、終わりに置く。"""

    def __init__(self, rows):
        self.rows = {(r["shu"], r["bango"]): dict(r, hazushita=rh.HAZUSHITA) for r in rows}      # 使った行の印は hiku で消す
        kasanaru = rh.kasanaru([(r["shu"], r["bango"]) for r in rows]) + rh.kasanaru(r["id"] for r in rows)
        bad = [r["id"] for r in rows if r["shu"] not in SHU_ID or not katachi(r["shu"], r["id"])]
        if kasanaru or bad:
            raise ThemaError(f"{ID_THEMA}：番号か ID が重なっているか、ID の形が違う（{(kasanaru + bad)[:5]}）")
        self.saigo = collections.Counter()
        for r in rows:
            self.saigo[r["shu"]] = max(self.saigo[r["shu"]], int(r["id"][1:]))

    def hiku(self, shu, bango):
        r = self.rows.get((shu, bango))
        if r is None:
            self.saigo[shu] += 1
            r = self.rows[shu, bango] = {"shu": shu, "bango": bango, "id": f"{SHU_ID[shu][0]}{self.saigo[shu]:0{SHU_ID[shu][1]}d}"}
        elif r["hazushita"] == "":
            raise ThemaError(f"表のもとに、同じ番号が2つ以上ある（{shu} {bango}）")
        r["hazushita"] = ""
        return r["id"]

    def narabi(self):
        return [[r[c] for c in COLUMNS_ID] for r in self.rows.values()]


def katachi(shu, i):
    return re.fullmatch(rf"{SHU_ID[shu][0]}\d{{{SHU_ID[shu][1]}}}", i)


class Tsukuru:
    """9つの表と、ID の台帳を作る。順は、表のもとの並びの順。"""

    def __init__(self, moto, nyu):
        self.m, self.n = moto, nyu
        self.daicho = Daicho(moto.daicho)
        self.ids = {shu: {r["bango"]: self.daicho.hiku(shu, r["bango"]) for r in rows} for shu, rows in
                    (("見出し", moto.midashi), ("項目", moto.komoku), ("対", moto.tsui), ("特別職の答弁", moto.tokubetsu),
                     ("出来事", moto.dekigoto))}
        self.th = self.ronten(rh.TEMA)
        self.rows = {TH: self.thema(), SH: self.shitsumon(), MI: [self.midashi(r) for r in moto.midashi],
                     KO: [self.komoku(r) for r in moto.komoku], TS: [self.tsui(r) for r in moto.tsui],
                     TO: [self.tokubetsu(r) for r in moto.tokubetsu],
                     DE: [[self.ids["出来事"][r["bango"]], *(r[c] for c in COLUMNS[DE][1:])] for r in moto.dekigoto],
                     DT: [[self.th, self.ids["出来事"][r["bango"]], self.hiku("見出し", m), r["naiyo_jotai"], r["midashi_chu"]]
                          for r in moto.dekigoto for m in wake(r["midashi"])],
                     ZE: [[self.th, r["ki"], r["shu"], r["bun"], r["bun_jotai"], self.hiku("項目", r["komoku"]), r["shirushi"], r["chu"]]
                          for r in moto.zentai]}

    def hiku(self, shu, s):
        """表のもとの番号の並び → ID の並び。"""
        nai = [b for b in wake(s) if b not in self.ids[shu]]
        if nai:
            raise ThemaError(f"表のもとに無い番号を指している（{shu} {nai[:5]}）")
        return ",".join(self.ids[shu][b] for b in wake(s))

    def ronten(self, s):
        """論点の ID か、テーマの表のもとの中の番号（仮1 など）→ 論点の ID。"""
        if s in {r["bango"] for r in self.m.ronten}:
            if s not in self.m.id_ronten:
                raise ThemaError(f"論点 {s} の ID が、論点の ID の台帳に無い。python3 -B tools/ronten_hyo.py を先に動かす")
            return self.m.id_ronten[s]
        return s

    def thema(self):
        if [r["bango"] for r in self.m.thema] != [rh.TEMA]:
            raise ThemaError("テーマの行が1つでない")
        r = self.m.thema[0]
        return [[self.th, *(self.hiku("出来事", r[c]) for c in ("kugiri", "kugiri_mae", "kugiri_nendo")), r["chu"]]]

    def shitsumon(self):
        tsukau = {t for r in self.m.komoku for t in wake(r["tsui"])}
        ireta = {(r["shitsumon"], r["n"]) for r in self.m.tsui if r["bango"] in tsukau}
        out = []
        for r in self.m.shitsumon:
            if r["hantei"] not in ("読んだ", "入れない"):
                raise ThemaError(f"質問項目の判定の字が違う（{r['shitsumon']} {r['hantei']}）")
            i = IRENAI if r["hantei"] == "入れない" else IRETA if (r["shitsumon"], r["n"]) in ireta else NASHI
            out.append([self.th, r["shitsumon"], r["n"], i, r["riyu"], r["yomi"], r["chu"]])
        return out

    def midashi(self, r):
        """関連の見出しの分野は、総合計画の分野の名前で引く。違う名前のものは、対応の表（bunya-taio.tsv）による。"""
        mei, bunya, chu = r["bunya_mei"], "", ""
        if mei in self.n.bunya:
            bunya = self.n.bunya[mei]
        elif mei:
            taio = {x["bunya_mei"]: x["bunya"] for x in self.m.bunya_taio}
            if mei not in taio or (taio[mei] and taio[mei] not in self.n.bunya):
                raise ThemaError(f"総合計画の分野に無い名前（{mei}）が、分野の名前の対応の表に無いか、対応の先が総合計画の分野に無い")
            bunya = self.n.bunya.get(taio[mei], "")
            chu = f"入力の分野の名前は「{mei}」。" + (f"総合計画の分野「{taio[mei]}」に、取りまとめ役が当てた" if bunya else
                                             "総合計画の34の分野に、同じ名前が無い")
        return [self.ids["見出し"][r["bango"]], self.th, r["oki"], bunya, r["name"], r["name_jotai"], r["yoyaku"], r["yoyaku_jotai"],
                r["yoyaku_mae"], r["yoyaku_mae_jotai"], chu]

    def komoku(self, r):
        chu = f"文の頭の年の字（{r['nen']}）を外した。年度は、もとの対の質問の日から引く" if r["nen"] else ""
        return [self.ids["項目"][r["bango"]], self.hiku("見出し", r["midashi"]), r["shu"], r["ki"], r["bun"], r["bun_jotai"],
                self.hiku("対", r["tsui"]), ",".join(map(self.ronten, wake(r["ronten"]))), r["ronten_yomi"],
                " ".join(t for t in (chu, r["chu"]) if t)]

    def tsui(self, r):
        return [self.ids["対"][r["bango"]], self.th, *(r[c] for c in COLUMNS[TS][2:])]

    def tokubetsu(self, r):
        return [self.ids["特別職の答弁"][r["bango"]], self.th,
                *(self.hiku("見出し", r[c]) if c == "midashi" else r[c] for c in COLUMNS[TO][2:])]

    def files(self):
        """→ {パス: ファイルの字}（9つの表と、ID の台帳）。"""
        return {f: rh.tsv_ji(c, self.rows[f], f) for f, c in COLUMNS.items()} | \
            {ID_THEMA: rh.tsv_ji(COLUMNS_ID, self.daicho.narabi(), ID_THEMA)}


# ---- 検査 ----

def nendo_no_ki(h, kugiri):
    """質問の日 → 全体の要約の時期。年度は4月から。年度の中を分ける出来事の日（kugiri）がある年度は、その月の前と後に分ける。"""
    def nendo(d):
        return int(d[:4]) - (int(d[5:7]) < 4)
    s = f"令和{nendo(h) - 2018}年度"
    if not kugiri or nendo(h) != nendo(kugiri):
        return s
    tsuki = int(kugiri[5:7])
    return s + (f"（{tsuki - 1}月まで）" if h < kugiri else f"（{tsuki}月から）")


def hoka_no_id(moto, nyu):
    """テーマのまとめのほかの種類の ID → {種類: ID の集まり}。"""
    return {k: v for k, v in kasanari.atsumeru().items() if k not in kasanari.THEMA_HYO} | {
        "論点": {r["id"] for r in moto.hyo["teigi/ronten.tsv"]}, "経過の行": {r["id"] for r in moto.hyo["taio/ronten-keika.tsv"]},
        "町の資料": set(nyu.idk.doc), "計画": {k for k, _ in nyu.idk.pt} | set(nyu.n.plans), "発言": set(nyu.idx)}


def kensa_zenbu(files, moto, nyu):
    """9つの表と ID の台帳の字（files）の検査 → [(番号, 検査の名前, 合わない所の並び)]。番号は SCHEMA.md 9.17.11 の番号で、0 は表の形。"""
    nai = [f for f in (*COLUMNS, ID_THEMA) if f not in files]
    if nai:
        return [(0, "9つの表と ID の台帳がある", nai)]
    bad = [(f, n) for f, c in (COLUMNS | {ID_THEMA: COLUMNS_ID}).items() for n, line in enumerate(files[f].split("\n")[:-1], 1)
           if line.count("\t") != len(c) - 1 or "\r" in line or (n == 1 and line.split("\t") != c)]
    ck = [(0, "列の名前が決まりと同じで、どの行も列の数が見出しと同じ", bad)]
    if bad:
        return ck
    T = {f: inputs.read_tsv(files[f], f) for f in COLUMNS}
    D = inputs.read_tsv(files[ID_THEMA], ID_THEMA)
    J, idx = rh.JOTAI, nyu.idx

    def gyo(f, r):
        return r.get("id") or " ".join(str(v)[:30] for v in list(r.values())[1:4])

    # 0 表の形
    bad = []
    for shu, (_, _, f) in SHU_ID.items():
        ids = [r["id"] for r in T[f]]
        ima = {r["id"] for r in D if r["shu"] == shu and r["hazushita"] != rh.HAZUSHITA}
        no = {int(r["id"][1:]) for r in D if r["shu"] == shu}
        bad += [(f, i, "ID の形") for i in ids if not katachi(shu, i)] + [(f, i, "ID の重なり") for i in rh.kasanaru(ids)]
        bad += [(f, i, "表と台帳の片方だけにある") for i in sorted(set(ids) ^ ima)]
        bad += [(ID_THEMA, shu, n, "番号の抜け") for n in sorted(set(range(1, max(no, default=0) + 1)) - no)]
    bad += [(ID_THEMA, r["id"], "印の字") for r in D if r["hazushita"] not in ("", rh.HAZUSHITA)]
    ck.append((0, "ID の形、重なりと、ID の台帳との合い", bad))
    ck.append((0, "同じ組の行が2つ以上無い", [(f, k) for f, ks in (
        (DT, ("ronten", "dekigoto", "midashi")), (SH, ("ronten", "shitsumon", "n")), (MI, ("ronten", "name")),
        (KO, ("midashi", "shu", "ki", "bun", "tsui")), (TO, ("shitsumon", "n", "moto"))) for k in rh.kasanaru(tuple(r[c] for c in ks) for r in T[f])]))
    atai = ((MI, "oki", {"本体", "関連", "前だけ"}), (MI, "name_jotai", J), (KO, "shu", {"背景", "課題", "求め", "答弁"}), (KO, "ki", {"前", "あと"}),
            (KO, "ronten_yomi", J), (TS, "kubun", {"求める対応", "現状の確認", "課題", "状況の変化", "従前の状況", "その他"}),
            (TS, "saishitsumon", {"あり", "なし"}), (SH, "ireta", {IRETA, NASHI, IRENAI}), (SH, "yomi", J), (DT, "yomi", J),
            (ZE, "shu", {"まとめ", "質問", "答弁"}), (ZE, "shirushi", {"", "公約"}))
    ck.append((0, "決まった値の列", [(f, gyo(f, r), c, r[c]) for f, c, v in atai for r in T[f] if r[c] not in v]
               + [(SH, gyo(SH, r), "入れなかった理由の有無") for r in T[SH] if (r["ireta"] == IRENAI) != bool(r["riyu"])]
               + [(MI, r["id"], "分野は、関連の見出しだけに、総合計画の分野の番号で書く") for r in T[MI]
                  if r["bunya"] and (r["oki"] != "関連" or r["bunya"] not in MARU)]
               + [(MI, r["id"], "関連の見出しに、分野も注も無い") for r in T[MI] if r["oki"] == "関連" and not r["bunya"] and not r["chu"]]
               + [(DE, r["id"], "日の形", r["hi"]) for r in T[DE]
                  if not all(re.fullmatch(r"\d{4}(-\d{2}(-\d{2})?|年度)", h) for h in r["hi"].split(";"))]
               + [(ZE, gyo(ZE, r), "公約の印は質問の行だけ") for r in T[ZE] if r["shirushi"] and r["shu"] != "質問"]))

    # 1 ID の実在
    atarashii = {r["id"] for r in moto.hyo["teigi/ronten.tsv"]}
    ronten = atarashii | {r["id"] for r in moto.hyo["teigi/jiko.tsv"]}
    keika = {r["id"] for r in moto.hyo["taio/ronten-keika.tsv"]}
    mid, tsui, deki, komoku = ({r["id"]: r for r in T[f]} for f in (MI, TS, DE, KO))
    shitsu, tema = {(r["shitsumon"], r["n"]) for r in T[SH]}, {r["ronten"] for r in T[TH]}

    def sp_ari(t):
        return t.startswith("sp:") and t[3:] in idx

    def moto_ari(t):
        if t.startswith("sp:"):
            return sp_ari(t)
        if re.fullmatch(r"doc:[^/]+", t):
            return t[4:] in nyu.idk.doc
        return t in keika or (t.startswith("pt:") and nyu.idk.ari(t))

    def sasu(f, c, ari, kara=True):
        """列 c の ID の並びのうち、無いもの。kara が False の列は、空も止める。"""
        return [(f, gyo(f, r), c, x or "（空）") for r in T[f] for x in (r[c].split(",") if r[c] or not kara else ()) if not ari(x)]

    bad = [(TH, r["ronten"], "テーマの論点が、論点の表に無い") for r in T[TH] if r["ronten"] not in atarashii]
    for f in (SH, MI, TS, TO, DT, ZE):
        bad += sasu(f, "ronten", tema.__contains__, False)
    bad += sasu(TH, "kugiri", deki.__contains__, False) + sasu(TH, "kugiri_mae", deki.__contains__) + sasu(TH, "kugiri_nendo", deki.__contains__)
    bad += sasu(KO, "midashi", mid.__contains__, False) + sasu(KO, "ronten", ronten.__contains__) + sasu(KO, "tsui", tsui.__contains__, False)
    bad += sasu(TS, "toi", sp_ari, False) + sasu(TS, "moto", sp_ari) + sasu(TO, "toi", sp_ari) + sasu(TO, "moto", sp_ari, False)
    bad += sasu(TO, "midashi", mid.__contains__) + sasu(DE, "moto", moto_ari, False)
    bad += [(f, gyo(f, r), "質問項目の表に無い") for f in (TS, TO) for r in T[f] if (r["shitsumon"], r["n"]) not in shitsu]
    ck.append((1, "質問項目、発言、論点、見出し、対、出来事の ID が実在する", bad))

    # 2 対の発言。11 でも使う
    def hazure(f, r, c):
        """列 c の発言のうち、その行の質問項目の発言でないもの。答え直した答弁は、同じ一般質問の別の題の所にあってよい。"""
        for x in wake(r[c]):
            d = nyu.dai(x[3:]) if sp_ari(x) else {(r["shitsumon"], r["n"])}
            naoshi = f == TS and c == "moto" and KOTAENAOSHI in r["chu"] and r["shitsumon"] in {q for q, _ in d}
            if (r["shitsumon"], r["n"]) not in d and not naoshi:
                yield f, r["id"], c, x
    ck.append((2, "対の質問の発言と答弁の発言が、その質問項目の発言である（答え直した答弁を除く）",
               [b for r in T[TS] for c in ("toi", "moto") for b in hazure(TS, r, c)]))
    ck.append((3, "項目のもとの対が、全部、その見出しのテーマの対である",
               [(KO, r["id"], x) for r in T[KO] for x in r["tsui"].split(",")
                if x not in tsui or r["midashi"] not in mid or tsui[x]["ronten"] != mid[r["midashi"]]["ronten"]]))

    # 4 答弁者
    def tobensha(r):
        return {nyu.hanasu(y[3:]) for x in wake(r["tsui"]) if x in tsui for y in wake(tsui[x]["moto"]) if sp_ari(y)}
    shoku = {r["bango"]: r["shoku"] for r in moto.komoku}
    shoku = {r["id"]: shoku.get(r["bango"]) for r in D if r["shu"] == "項目"}
    bad = [(KO, r["id"], f"答弁者が{len(tobensha(r))}人", sorted(tobensha(r))) for r in T[KO] if r["shu"] == "答弁" and len(tobensha(r)) != 1]
    bad += [(KO, r["id"], f"表のもとの職名（{shoku.get(r['id'])}）と違う", sorted(tobensha(r))) for r in T[KO]
            if r["shu"] == "答弁" and len(tobensha(r)) == 1 and {s for s, _ in tobensha(r)} != {shoku.get(r["id"])}]
    ck.append((4, "答弁の項目の対の答弁者が、1人である", bad))

    # 5 期間
    def hi(r):
        """項目のもとの対の、質問の日の並び。"""
        return sorted({idx[tsui[x]["shitsumon"][3:]]["date"] for x in wake(r["tsui"]) if x in tsui and tsui[x]["shitsumon"][3:] in idx})

    def kugiri(c):
        return next((deki[r[c]]["hi"] for r in T[TH] if r[c] in deki), "")
    kg = kugiri("kugiri")
    ck.append((5, f"期間が「あと」の項目に、区切りの日（{kg}）より前の質問の対が無く、「前」の項目に、区切りの日からあとの質問の対が無い",
               [(KO, r["id"], r["ki"], hi(r)) for r in T[KO] if not kg or not hi(r) or any((h >= kg) != (r["ki"] == "あと") for h in hi(r))]))

    # 6 生成AIが書いた文
    bun = [(MI, "yoyaku"), (MI, "yoyaku_mae"), (KO, "bun"), (TS, "ronshi"), (TS, "toben"), (TO, "toi_yoshi"), (TO, "uketa"), (TO, "yoshi"),
           (DE, "naiyo"), (ZE, "bun")]
    kara = {"yoyaku", "yoyaku_mae", "toben"}        # 空でもよい文の列
    bad = [(f, gyo(f, r), c, r[c + "_jotai"]) for f, c in bun for r in T[f]
           if (r[c] and r[c + "_jotai"] not in J) or (not r[c] and (r[c + "_jotai"] or c not in kara))]
    bad += [(TS, r["id"], "答弁の要旨と答弁の発言の、片方だけがある") for r in T[TS] if bool(r["toben"]) != bool(r["moto"])]
    bad += [(MI, r["id"], "要約が2つとも無い") for r in T[MI] if not r["yoyaku"] and not r["yoyaku_mae"]]
    bad += [(f, gyo(f, r), c, w) for f in T for r in T[f] for c, v in r.items() for w in TSUKAWANAI if w in v]
    ck.append((6, f"生成AIが書いた文の列に状態が入っていて、使わない言葉（{'、'.join(TSUKAWANAI)}）が無い", bad))

    # 7 入れた質問項目
    aru = {(r["shitsumon"], r["n"]) for r in T[TS]}
    tsukau = {(tsui[x]["shitsumon"], tsui[x]["n"]) for r in T[KO] for x in wake(r["tsui"]) if x in tsui}
    ck.append((7, "入れた質問項目の全部に、対が1つ以上ある（見出しに入った要素の有無が、列 ireta と合う）",
               [(SH, r["shitsumon"], r["n"], r["ireta"]) for r in T[SH] for k in [(r["shitsumon"], r["n"])]
                if (r["ireta"] == IRENAI) == (k in aru) or (r["ireta"] == IRETA) != (k in tsukau)]))

    # 8 議員。字の列の中は、同じ氏名の人が町長などの職にあることがあるので、氏名だけのセルと、氏名に「議員」が続く字を見る
    giin = {re.sub(r"\s", "", r["member"]) for r in nyu.ippan.values()} - {""}
    zenbu = T | {f"{YOMI}/{f}.tsv": getattr(moto, f.replace("-", "_")) for f in COLUMNS_MOTO}
    ck.append((8, "議員ごとに数えた列や並びが無く、議員の氏名の列が無い（表のもとも同じ）",
               [(f, c) for f, c in [(f, c) for f, rows in zenbu.items() for c in (rows[0] if rows else ())]
                if re.search("giin|member|shimei|tobensha|kensu", c)]
               + [(f, gyo(f, r), c) for f, rows in zenbu.items() for r in rows for c, v in r.items() for g in giin
                  if g in v and (re.sub(r"\s", "", v) == g or g + "議員" in v)]))
    ck.append((9, "出来事と見出しの対応の、出来事と見出しの ID が実在する",
               sasu(DT, "dekigoto", deki.__contains__, False) + sasu(DT, "midashi", mid.__contains__, False)))

    # 10 全体の要約
    kn, bad = kugiri("kugiri_nendo"), []
    for r in T[ZE]:
        moto_no = [komoku[x] for x in wake(r["komoku"]) if x in komoku]
        g = (ZE, r["ki"], r["bun"][:30])
        if len(moto_no) != len(wake(r["komoku"])) or (r["shu"] != "まとめ" and not moto_no):
            bad.append((*g, "もとの項目が無い"))
        bad += [(*g, k["id"], "行の時期に、項目の質問が無い") for k in moto_no if r["ki"] not in {nendo_no_ki(h, kn) for h in hi(k)}]
        bad += [(*g, k["id"], "質問の行に答弁の項目、または答弁の行に質問の項目") for k in moto_no if (k["shu"] == "答弁") != (r["shu"] == "答弁")]
        if r["shu"] == "答弁" and len({s for k in moto_no for s, _ in tobensha(k)}) != 1:
            bad.append((*g, "答弁の行の答弁者の職が1つでない"))
    matome = collections.Counter(r["ki"] for r in T[ZE] if r["shu"] == "まとめ")
    bad += [(ZE, ki, "まとめの行が1つでない") for ki in {r["ki"] for r in T[ZE]} if matome[ki] != 1]
    ck.append((10, "全体の要約の行のもとの項目が実在し、行の時期に、その項目の質問がある", bad))

    # 11〜13
    ck.append((11, "特別職の答弁の発言が、その質問項目の中の特別職の発言である",
               [(TO, r["id"], x) for r in T[TO] for x in wake(r["moto"]) if sp_ari(x) and nyu.hanasu(x[3:])[0] not in TOKUBETSUSHOKU]
               + [b for r in T[TO] for c in ("moto", "toi") for b in hazure(TO, r, c)]))
    ck.append((12, "質問項目が、会議録検索の一般質問の表にある",
               [(f, r["shitsumon"], r["n"]) for f in (SH, TS, TO) for r in T[f] if (r["shitsumon"], r["n"]) not in nyu.ippan]))
    hoka = hoka_no_id(moto, nyu) | {shu: {r["id"] for r in T[f]} for shu, (_, _, f) in SHU_ID.items()}
    ck.append((13, "ほかの種類の ID と、同じ字の ID が無い",
               [x for x in kasanari.kasanari(hoka) if set(x[1]) & set(SHU_ID)]))
    return ck


def kensa(moto, nyu, out=sys.stdout):
    files = Tsukuru(moto, nyu).files()
    aru = rh.yomu(files)
    chi = rh.chigai(files, aru)
    print(f"作り直しとの違い：{len(chi)} 件（ファイル {len(files)}）", file=out)
    for c in chi:
        print(f"  - {c}", file=out)
    ck = kensa_zenbu(aru, moto, nyu)
    ng = [n for n, _, bad in ck if bad]
    for n, name, bad in ck:
        print(f"{n:2d} {f'止まった（{len(bad)}）' if bad else '通った'} {name}", file=out)
        for b in bad[:5]:
            print(f"     {str(b)[:200]}", file=out)
    if chi or ng:
        print(f"止めた：コミット済みのファイルと違うもの {len(chi)}、止まった検査 {len(ng)}（{ng}）", file=out)
        return 1
    print(f"テーマのまとめの表 {len(COLUMNS)} は、作り直したものと同じ。検査 {len(ck)}（表の形 {sum(not n for n, _, _ in ck)} と、"
          f"決まりの {len({n for n, _, _ in ck if n})}）は全部通った", file=out)
    return 0


def kaku(moto, nyu, root=REPO):
    t = Tsukuru(moto, nyu)
    for f, s in t.files().items():
        with io.open(os.path.join(root, f), "w", encoding="utf-8", newline="") as fh:
            fh.write(s)
        print(f"{f}：{s.count(chr(10)) - 1} 行")
    print(f"外した物 {sum(r['hazushita'] == rh.HAZUSHITA for r in t.daicho.rows.values())}、表に入れなかった行（irenai.tsv）{len(moto.irenai)}")
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv not in ([], ["--kensa"]):
        print("使い方：python3 -B tools/ronten_thema.py [--kensa]", file=sys.stderr)
        return 2
    try:
        moto, nyu = Moto(), Nyuryoku()
        return kensa(moto, nyu) if argv else kaku(moto, nyu)
    except (rh.RontenError, inputs.InputError, OSError) as e:
        print(f"止めた：{e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
