"""計画どうしの関係から、論点の町の資料の並びを決める（SCHEMA.md 7.13 の「計画の位置づけによる並び」。2026-11-30）。

もとにするもの（どれも、計画や資料が自分で記していることか、依頼者が決めた表。並びを、その場の基準（日付、件数）や推し量りで決めない）：
- 入力の計画のメタデータ（shiga-hino-plans data/meta/<id>.json。PLAN_SCHEMA.md §13）の kankei（ほかの計画との関係）、keifu（版のつながり）、
  keika（策定の経過）、sakutei（策定の年月）、sogo6 の sogo（総合計画の分野ごとの「関連する個別計画」）
- このリポジトリの資料どうしの関係の表（teigi/bunsho-kankei.tsv。SCHEMA.md 7.6）
- このリポジトリの総合計画の関連する個別計画の別名の表（teigi/keikaku-betsumei.tsv。SCHEMA.md 7.15）
- 事項の表の taikei（論点を、どの計画の章立てから取ったか。SCHEMA.md 7.9）と、入力の計画の章立ての表（hino-ronten ref/taikei.tsv）
- 論点の分野（事項の表の theme と kihon、taio/ichi.tsv）

主に扱う計画の決まり方（KIMARI）：章立て（論点の定義）→ (a) 計画の関係 → (b) 総合計画の関連する個別計画。どれでも決まらなければ None。
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import inputs  # noqa: E402
import shogo  # noqa: E402

SOGO = "sogo6"
MARU = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳㉑㉒㉓㉔㉕㉖㉗㉘㉙㉚㉛㉜㉝㉞"
# 相手を上位として挙げる関係の種類（PLAN_SCHEMA.md 13.5。shurui が joui・saijoui・sokusu・motozuku なら相手が上位、kai なら相手が下位）
UE_SHURUI = ("joui", "saijoui", "sokusu", "motozuku")
KAI = "kai"
SHOTATE, A, B = "章立て", "計画の関係", "関連する個別計画"
# 資料どうしの関係の表の表現のうち、(a) の手がかりにするもの（相手が上位であることを記した表現。2026-11-30。案）
BK_UE = re.compile(r"上位計画とし")
BK_HOKA_UE = re.compile(r"上位|下位|最上位|即")
BUNSHO_KANKEI_PATH = os.path.join(inputs.ROOT, "teigi", "bunsho-kankei.tsv")
BETSUMEI_PATH = os.path.join(inputs.ROOT, "teigi", "keikaku-betsumei.tsv")
ICHI_PATH = os.path.join(inputs.ROOT, "taio", "ichi.tsv")


class KankeiError(Exception):
    pass


def _tsv(path):
    with open(path, encoding="utf-8") as f:
        return inputs.read_tsv(f.read(), os.path.relpath(path, inputs.ROOT))


def pid_of(b):
    """資料の ID → 計画の id（計画の資料でなければ None）。"""
    if b.startswith("plan:"):
        return b[5:]
    if b.startswith("pt:"):
        return b[3:].split("/")[0]
    return None


def ym_matsu(ym):
    """YYYY-MM → その月の末日の YYYY-MM-DD（比較用に「-31」）。YYYY だけなら「-12-31」。"""
    return ym + ("-31" if len(ym) == 7 else "-12-31")


class Kankei:
    """入力ごとに1つ。計画どうしの関係の辺と、論点ごとの並びを決める。"""

    def __init__(self, inp, jiko_rows, bunsho_rows, taikei_rows, bk_rows=None, betsumei_rows=None, ichi_rows=None):
        self.inp = inp
        self.meta = inp.metas()
        self.names = {r["bunsho"]: r["namae"] for r in bunsho_rows}
        self.hiduke = {r["bunsho"]: r["hiduke"] for r in bunsho_rows}
        self.bunsho_ids = [r["bunsho"] for r in bunsho_rows]
        self.series = {}
        for pid, m in self.meta.items():
            for k in m.get("keifu") or []:
                self.series[pid] = k["series"]
        # 上位の辺：(下位の系列, 上位の系列, もと)。もとは ("meta", 記した計画, 項目) か ("bk", 表の行)
        self.ue = []
        for pid, m in self.meta.items():
            for k in m.get("kankei") or []:
                s = self.aite_ser(k["aite"])
                if not s or s == self.ser(pid):
                    continue
                if k.get("shurui") in UE_SHURUI:
                    self.ue.append((self.ser(pid), s, ("meta", pid, k)))
                elif k.get("shurui") == KAI:
                    self.ue.append((s, self.ser(pid), ("meta", pid, k)))
        bk_rows = _tsv(BUNSHO_KANKEI_PATH) if bk_rows is None else bk_rows
        self.bk = bk_rows
        for r in bk_rows:
            if BK_UE.search(r["hyogen"]):
                self.ue.append((self.node(r["kara"]), self.node(r["e"]), ("bk", r)))
            elif BK_HOKA_UE.search(r["hyogen"]):
                raise KankeiError(f"資料どうしの関係の表の表現「{r['hyogen']}」は、上位と下位の向きを決める決まりが無い（{r['kara']} → {r['e']}）")
        # 総合計画の関連する個別計画：分野の番号 → [(系列, sogo の項目, 別名の表の行か None)]（総合計画の並びの順）
        betsumei_rows = _tsv(BETSUMEI_PATH) if betsumei_rows is None else betsumei_rows
        self.kanren = {}
        for it in (self.meta.get(SOGO) or {}).get("sogo") or []:
            xs = self.kanren.setdefault(it["bunya_no"], [])
            s = self.aite_ser(it["aite"])
            if s:
                if s not in [x[0] for x in xs]:
                    xs.append((s, it, None))
                continue
            for r in betsumei_rows:
                if r["namae"] == it["aite"].get("yobikata") and r["plan"] in self.meta:
                    t = self.ser(r["plan"])
                    if t not in [x[0] for x in xs]:
                        xs.append((t, it, r))
        # 論点の分野と章立て
        self.jiko = {r["name"]: r for r in jiko_rows}
        ichi_rows = _tsv(ICHI_PATH) if ichi_rows is None else ichi_rows
        self.ichi = {}
        for r in ichi_rows:
            if r["oku"] and r["oku"][0] in MARU:
                self.ichi.setdefault(r["jiko"], set()).add(r["oku"][0])
        self.taikei = {}
        for k, r in taikei_rows.items():
            if k.endswith("/0"):
                m = re.match(r"pt:([a-z0-9][a-z0-9-]*)/([A-Za-z0-9_.-]+)/([0-9]+)$", r["source"])
                if m:
                    self.taikei[r["taikei"]] = dict(pid=m.group(1), file=m.group(2), page=int(m.group(3)), name=r["name"])
        self.taikei_yoso = taikei_rows

    # ---- 系列 ----

    def ser(self, pid):
        return self.series.get(pid, pid)

    def node(self, b):
        """資料の ID → 並べる単位（計画は系列、計画でない資料は資料の ID）。"""
        p = pid_of(b)
        return self.ser(p) if p else b

    def aite_ser(self, a):
        if a.get("hakko") in ("県", "国", "その他"):
            return None
        if a.get("id"):
            return self.ser(a["id"])
        ate = a.get("ate") or {}
        if ate.get("lin"):
            return ate["lin"].split("/")[0]
        if ate.get("series"):
            return ate["series"]
        return None

    def bunya(self, P):
        r = self.jiko.get(P)
        if not r:
            return []
        out = set(self.ichi.get(r["id"], set()))
        for t in r["theme"].split(","):
            if re.fullmatch(r"b\d\d", t):
                out.add(MARU[int(t[1:]) - 1])
        if r["kihon"] and r["kihon"][0] in MARU:
            out.add(r["kihon"][0])
        return sorted(out, key=MARU.index)

    # ---- 主に扱う計画 ----

    def shu(self, P, S):
        """論点 P と、記述のある資料の並べる単位の集まり S → (主に扱う単位の集まり, 決まり方, 根拠の並び)。
        根拠は ("shotate", 体系) / ("ue", 下位, 上位, もと) / ("kanren", 分野, 系列, sogo の項目, 別名の行)。"""
        sogo = self.ser(SOGO)
        r = self.jiko.get(P)
        if r and r["taikei"] and r["taikei"] != "nashi":
            tk = r["taikei"].split(":", 1)[1].split("/", 1)[0]
            t = self.taikei.get(tk)
            if t and self.ser(t["pid"]) in S:
                return {self.ser(t["pid"])}, SHOTATE, [("shotate", tk, r["taikei"])]
        a, konkyo = set(), []
        for s in S:
            if s == sogo:
                continue
            ages = [e for e in self.ue if e[0] == s and (e[1] in S or e[1] == sogo) and e[1] != s]
            agerare = [e for e in self.ue if e[1] == s and e[0] in S and e[0] != s]
            if ages and not agerare:
                a.add(s)
                konkyo += [("ue",) + e for e in ages]
        if a:
            return a, A, konkyo
        b, konkyo = set(), []
        for n in self.bunya(P):
            for s, it, br in self.kanren.get(n, []):
                if s in S and s != sogo:
                    b.add(s)
                    konkyo.append(("kanren", n, s, it, br))
        if b:
            return b, B, konkyo
        return set(), None, []

    def kanren_jun(self, P, s):
        """総合計画の関連する個別計画の並びの中の位置（論点の分野のうち、いちばん前）。無ければ大きな数。"""
        out = 10 ** 6
        for n in self.bunya(P):
            for i, (t, _, _) in enumerate(self.kanren.get(n, [])):
                if t == s:
                    out = min(out, MARU.index(n) * 1000 + i)
        return out

    def ue_tadoru(self, M, S):
        """M が上位として挙げる単位を、関係をたどって近い順に（S の中だけ）→ {単位: たどった数}。"""
        out, front = {}, list(M)
        d = 0
        while front:
            d += 1
            nxt = []
            for s in sorted(front):
                for lo, up, _ in self.ue:
                    if lo == s and up in S and up not in M and up not in out:
                        out[up] = d
                        nxt.append(up)
            front = nxt
        return out

    def sakutei_shiryo(self, M, bs):
        """主に扱う計画の資料が、資料どうしの関係の表で記している資料（kara が主に扱う計画の資料、e がその資料。e は計画でない資料）。
        → {資料の ID: [表の行]}。bs は論点の記述のある資料の ID の集まり。"""
        out = {}
        for r in self.bk:
            if self.node(r["kara"]) in M and r["e"] in bs and not pid_of(r["e"]):
                out.setdefault(r["e"], []).append(r)
        return out

    # ---- 策定の期間 ----

    def mae_kaishi(self, pid):
        """計画の版のつながり（keifu）で、その計画のすぐ前の期の計画の計画期間の始めの年度（無ければ None）。版は、同じ系列の
        入力の計画の keifu と、mae_han（入力に無い前の期の版）から取る。"""
        ks = (self.meta.get(pid) or {}).get("keifu") or []
        if not ks or not ks[0].get("start_fy"):
            return None
        s, jibun = ks[0]["series"], ks[0]["start_fy"]
        fy = []
        for m in self.meta.values():
            for k in m.get("keifu") or []:
                if k["series"] == s:
                    fy += [k.get("start_fy")] + [x.get("start_fy") for x in k.get("mae_han") or []]
        mae = [x for x in fy if isinstance(x, int) and x < jibun]
        return max(mae) if mae else None

    def sakutei_kikan(self, pid):
        """計画の策定の期間 (始めの日, 終わりの日) か None（SCHEMA.md 7.13。2026-11-30）。
        始めは、策定の経過（keika）の時期のいちばん早い日。ただし、すぐ前の期の計画の計画期間の始め（その年度の4月1日）より前の時期は
        使わない（前の期の計画の策定の経過か、もとの資料の字の誤りで、その計画の策定の経過として扱えないため）。終わりは、策定の年月（sakutei の
        ym のうち、shu が空か「策定」の最初の項目）の月の末日。どちらかが無ければ None。"""
        m = self.meta.get(pid) or {}
        mk = self.mae_kaishi(pid)
        shita = f"{mk}-04-01" if mk else ""
        hi = []
        for k in m.get("keika") or []:
            for x in (k.get("jiki") or "").split("/"):
                if re.fullmatch(r"[0-9]{4}(-[0-9]{2}(-[0-9]{2})?)?", x) and x >= shita:
                    hi.append(x)
        sk = [s for s in m.get("sakutei") or [] if s.get("ym") and s.get("shu", "") in ("", "策定")]
        if not hi or not sk:
            return None
        return min(hi), ym_matsu(sk[0]["ym"])

def kankei_of(inp):
    """入力ごとに1つの Kankei（ツールの読み込みはここだけ）。"""
    import jiko as jk
    import kisai as ks
    import ronten
    k = ("kankei", id(inp))
    if k not in _CACHE:
        _CACHE[k] = Kankei(inp, jk.read(), ks.bunsho_rows(), ronten.taikei(inp))
    return _CACHE[k]


_CACHE = {}


def check_inyo(inp, pid, k):
    """メタデータの項目の引用が出典のページ（page_end があれば2ページ）に、見出しが見出しのページに、もとの資料の文字として
    あるかを、SCHEMA.md §3 の正規化（ページ番号の除去をしない）で確認する。合わなければ KankeiError（守ること1）。"""
    f = os.path.splitext(k["shutten"]["file"])[0]

    def aru(q, pages):
        for layer in ("text", "text_raw"):
            t = inp.pt_text(pid, f, layer)
            if t is not None and shogo.norm(q, page_bango=False) in shogo.norm("".join(shogo.page_of(t, p) or "" for p in pages),
                                                                               page_bango=False):
                return True
        return False
    pages = [k["shutten"]["page"]] + ([k["shutten"]["page_end"]] if k["shutten"].get("page_end") else [])
    if not k.get("inyo") or not aru(k["inyo"], pages):
        raise KankeiError(f"計画のメタデータの引用が、もとの資料の文字に無い（{pid} {k['shutten']}：{k.get('inyo')}）")
    if k.get("midashi") and not aru(k["midashi"]["inyo"], [k["midashi"]["page"]]):
        raise KankeiError(f"計画のメタデータの見出しが、もとの資料の文字に無い（{pid} {k['midashi']}）")

LABEL_PDF = re.compile(r"\s*[(（]PDF形式[^)）]*[)）]\s*$")


def basho_ji(inp, pid, shuttens):
    """出典の並び（{file, page, page_end}）→ 「6・7ページ」の字。計画の読むファイルが2つ以上なら、頭にファイルのリンクの文字
    （台帳 sources_index.tsv の label。「(PDF形式、…)」を除く）を「」で付ける。ファイルが2つ以上にわたれば、ファイルごとに「、」でつなぐ。"""
    rows = [r for r in inp.sources_index() if r["id"] == pid and r["file"].endswith(".pdf")]
    label = {r["file"]: LABEL_PDF.sub("", r["label"]) for r in rows}
    yomu = [f["file"] for f in ((inp.metas().get(pid) or {}).get("files") or []) if f.get("yomu")]
    by = {}
    for s in shuttens:
        ps = by.setdefault(s["file"], set())
        ps.add(s["page"])
        if s.get("page_end"):
            ps.add(s["page_end"])
    out = []
    for f, ps in by.items():
        p = "・".join(str(x) for x in sorted(ps)) + "ページ"
        out.append(f"「{label.get(f, f)}」{p}" if len(yomu) > 1 else p)
    return "、".join(out)


def keikaku_mei(K, pid):
    """計画の id → 名前（資料の一覧の表にあれば、その計画の行のうち日付のいちばん新しい行の namae。無ければ入力の meta.name）。"""
    xs = sorted(((K.hiduke.get(b, ""), b) for b in K.bunsho_ids if pid_of(b) == pid), reverse=True)
    if xs:
        return K.names[xs[0][1]]
    return ((K.inp.plan(pid) or {}).get("meta") or {}).get("name", pid)


def riyu_bun(D, K, riyu, P, docs, mei):
    """並びの根拠 → 画面と応答に出す文の並び（字のまま。HTML にするときは呼ぶ側で escape する）。docs は並べた資料の並び、
    mei は資料の ID → 資料の名前。主に扱う計画が決まらなければ、決まらなかったことの文1つ（narabi-kimaranai）。
    メタデータの引用と見出しは、出す前にもとの資料の文字と照合する（check_inyo）。"""
    inp = K.inp
    # そのほかの資料（決まらない論点は全部の資料）に、資料の日付が無い資料があれば、最後に hiduke-nashi-setsumei の文
    # （docs/design.md 4節の issue の2。2026-11-30）
    nashi = [D.bun("hiduke-nashi-setsumei")] if any(d["dan"] == 4 and not d["hiduke"] for d in docs) else []
    if not riyu["kimari"]:
        return [D.bun("narabi-kimaranai")] + nashi
    node = riyu["node"]

    def node_mei(n):
        bs = [d["bunsho"] for d in docs if node.get(d["bunsho"]) == n]
        return mei(bs[0]) if bs else n

    out = []
    if riyu["kimari"] == SHOTATE:
        for _, tk, yoso in riyu["konkyo"]:
            y = K.taikei_yoso[yoso]
            m = re.match(r"pt:([a-z0-9][a-z0-9-]*)/([A-Za-z0-9_.-]+)/([0-9]+)$", y["source"])
            if not m:
                raise KankeiError(f"章立ての要素の source の形が違う（{yoso}：{y['source']}）")
            src = shogo.source_texts(inp, y["source"]) or []
            if not any(shogo.norm(y["name"], page_bango=False) in shogo.norm(t, page_bango=False) for t in src):
                raise KankeiError(f"章立ての要素の名前が、もとの資料の文字に無い（{yoso}：{y['name']}）")
            n = K.ser(K.taikei[tk]["pid"])
            out.append(D.bun("narabi-shotate", keikaku=node_mei(n), midashi=y["name"],
                             basho=basho_ji(inp, m.group(1), [dict(file=m.group(2) + ".pdf", page=int(m.group(3)))])))
    elif riyu["kimari"] == A:
        mieta = set()
        for lo in riyu["shu"]:
            es = [e for e in riyu["konkyo"] if e[1] == lo]
            joui = [e for e in es if e[3][0] == "meta" and K.ser(e[3][1]) == lo and e[3][2].get("shurui") == "joui"]
            if joui:
                for e in joui:
                    check_inyo(inp, e[3][1], e[3][2])
                aite = list(dict.fromkeys(e[3][2]["aite"]["yobikata"] for e in joui))
                out.append(D.bun("narabi-ue-joui", keikaku=node_mei(lo), aite="".join(f"「{a}」" for a in aite),
                                 basho=basho_ji(inp, joui[0][3][1], [e[3][2]["shutten"] for e in joui])))
                mieta |= {(lo, e[2]) for e in joui}
            for e in es:
                if (lo, e[2]) in mieta or e in joui:
                    continue
                mieta.add((lo, e[2]))
                moto = e[3]
                if moto[0] == "meta":
                    pid, k = moto[1], moto[2]
                    check_inyo(inp, pid, k)
                    kmei = node_mei(lo) if K.ser(pid) == lo else keikaku_mei(K, pid)
                    kw = dict(keikaku=kmei, inyo=k["inyo"], basho=basho_ji(inp, pid, [k["shutten"]]))
                    if k.get("midashi"):
                        out.append(D.bun("narabi-ue-midashi", midashi=k["midashi"]["inyo"], **kw))
                    else:
                        out.append(D.bun("narabi-ue-inyo", **kw))
                else:
                    r = moto[1]
                    src = shogo.source_texts(inp, r["tokoro"]) or []
                    if not any(shogo.norm(r["inyo"]) in shogo.norm(t) for t in src):
                        raise KankeiError(f"資料どうしの関係の表の引用が、もとの資料の文字に無い（{r['tokoro']}）")
                    pg = r["tokoro"].rsplit("/", 1)[1]
                    pk = pid_of(r["kara"])
                    kmei = node_mei(lo) if K.node(r["kara"]) == lo else mei(r["kara"])
                    if pk:
                        out.append(D.bun("narabi-ue-inyo", keikaku=kmei, inyo=r["inyo"],
                                         basho=basho_ji(inp, pk, [dict(file=r["kara"].split("/")[1] + ".pdf", page=int(pg))])))
                    else:
                        out.append(D.bun("narabi-ue-inyo-shiryo", keikaku=kmei, inyo=r["inyo"], basho=f"{pg}ページ"))
    else:
        sogo_mei = keikaku_mei(K, SOGO)
        gr = {}
        for _, n, s, it, br in riyu["konkyo"]:
            gr.setdefault((s, it["aite"]["yobikata"]), []).append((n, it, br))
        for (s, namae), xs in gr.items():
            out.append(D.bun("narabi-kanren", sogo=sogo_mei, bunya="、".join(f"{n}{it['bunya']}" for n, it, _ in xs), namae=namae,
                             basho=basho_ji(inp, SOGO, [it["shutten"] for _, it, _ in xs])))
            if any(br for _, _, br in xs):
                out.append(D.bun("narabi-kanren-betsumei", namae=namae, keikaku=node_mei(s)))
    for b, rows in riyu["sakutei"].items():
        for r in rows:
            src = shogo.source_texts(inp, r["tokoro"]) or []
            if not any(shogo.norm(r["inyo"]) in shogo.norm(t) for t in src):
                raise KankeiError(f"資料どうしの関係の表の引用が、もとの資料の文字に無い（{r['tokoro']}）")
            pk = pid_of(r["kara"])
            pg = r["tokoro"].rsplit("/", 1)[1]
            kw = dict(shiryo=mei(b), keikaku=node_mei(K.node(r["kara"])), inyo=r["inyo"])
            if pk:
                out.append(D.bun("narabi-sakutei", basho=basho_ji(inp, pk, [dict(file=r["kara"].split("/")[1] + ".pdf", page=int(pg))]),
                                 **kw))
            else:
                out.append(D.bun("narabi-sakutei-shiryo", basho=f"{pg}ページ", **kw))
    names = [node_mei(n) for n in riyu["shu"]]
    out.append(D.bun("narabi-saki", keikaku="、".join(names)))
    return out + nashi
