"""論点を探す（docs/design.md 4節の「論点ノートの画面」の「論点を探す」）を作る。

- 論点の置き先の計算（keisan）と、ページを書くこと（kaku）を分けた。論点のページのパンくずと「ほかの分野での分類」、
  質問項目のページの論点の置き先は、keisan の basho を使う（3つのページで、置き先が食い違わないようにするため）。
- 分野ごとの論点の並びは、MCP の field と同じ関数（tools/build_bunya.py の ronten_ichiran。ichi_dasu を真）で作る。
  テーマの論点は、テーマの論点と分野の対応の表（taio/ichi.tsv）の分野と基本施策に表示する。
- 節に、URL の # で使う記号（基本施策の番号、x＝基本施策の下に分類していない論点、t＝テーマごとの作業で作った論点、
  h＝ほかの分野にかかわる話題）を持たせた。論点の置き先は [分野, 節の記号, グループの ID, 読み] で持つ。
- 本文の検索用のデータ（sagasu-honbun.js）は、論点のページと同じ応答の文から取り出した本文の行（honbun）。
- 画面の文は、すべて docs/design.md の定型文（sagasu- と gamen- の行）から読む。型（tools/gamen_sagasu.html）には、
  画面の文を書かない。
"""
import base64
import collections
import csv
import gzip
import hashlib
import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_bunya as bb  # noqa: E402
import build_mcp as bm  # noqa: E402
import build_note as bn  # noqa: E402
import bunya as bu  # noqa: E402
import gamen  # noqa: E402
import ichi  # noqa: E402
import inputs  # noqa: E402
import jiko  # noqa: E402
import yomi as ym  # noqa: E402

REPO = gamen.REPO
TEMPLATE = os.path.join(HERE, "gamen_sagasu.html")
PAGE_NAME = "ronten-{id}.html"
RE_KEY = re.compile(r'K\["((?:gamen|sagasu)-[a-z0-9-]+)"\]|\{\{((?:gamen|sagasu)-[a-z0-9-]+)\}\}')


def kcode(x):
    m = re.fullmatch(r"[（(](\d+)[)）]", x)
    if not m:
        raise SystemExit(f"基本施策の番号の形が違う：{x}")
    return m.group(1)



class Moji:
    """応答の文を読むときの字（見出しと行の頭）。docs/design.md の表から作る（このファイルに、表の字を書かない）。"""

    def __init__(self, G):
        T, A = G.teikei, G.taio
        b = gamen.base_name
        self.gikai = b(T["mcp-midashi-issue-gikai"].replace("（{n}件）", ""))
        self.shiryo = b(T["mcp-midashi-issue-shiryo"])
        self.yosan = b(T["mcp-midashi-issue-yosan"])
        self.setsumei = b(T["mcp-midashi-issue-setsumei"])
        self.kongo = b(T["mcp-midashi-issue-kongo"])
        self.mokuteki = A["つながりの記録 link が「目的と手段」"]
        self.hyo = gamen.HyoShirushi(G)    # 町の資料の記述の、表とグラフの字の並びを替えた印（docs/design.md 4節。2026-12-01）
        self.mitei = T["kisai-sou-mitei"]   # 資料の表の層の表の、読みを確定できなかった欄の印（本文に入れない）
        self.main = (self.gikai, self.shiryo, self.yosan, self.setsumei, self.kongo, self.mokuteki)
        self.re_gikai_kazu = re.compile("^## " + re.escape(self.gikai) + r"（(\d+)件）")
        self.ippan = "　" + T["mcp-issue-ippan"] + "　"
        self.shitsugi = "　" + T["mcp-issue-shitsugi"] + "　"
        self.moto = A["資料の一覧の表 namae と、shiryo のページ"] + "："
        pg = T["page"].split("{n}")
        self.re_shiryo = re.compile("^  - " + re.escape(self.moto) + r"(.+?)　\d+" + re.escape(pg[1]))
        self.re_moto_doc = re.compile(r"^(.+?)　(\d+)" + re.escape(pg[1]) + r"　(\S+)")
        self.page = pg[1]
        self.shihyo = T["kisai-shihyo-setsumei"].split("。")[0] + "。"
        self.shihyo_nozoku = tuple(x.split("{")[0].rstrip("：") for x in (T["kisai-shihyo-shutten"], T["mcp-issue-jiki"]))
        self.kakunin = "　" + T["kisai-shihyo-kakunin-ari"]
        self.jiki = T["mcp-issue-jiki"].split("{")[0]
        self.bunsho = A["つながりの記録 quote"] + "：「"
        self.gaiyo = tuple(T[k].split("「")[0] for k in ("yosan-gaiyo-fuhyo", "yosan-gaiyo-jisshi"))
        self.nendo = tuple(T[k].split("{")[0] for k in ("yosan-nendo-fuhyo", "yosan-nendo-kai", "yosan-nendo-jisshi"))
        self.uchiwake = "  - " + T["yosan-uchiwake"]
        dr = gamen.tmpl_re(T["danraku"])
        self.kaigi = T["kaigiroku-toben"].split("{hi}")[0]
        kg = re.escape(self.kaigi)
        self.re_kaigi = re.compile("^(" + kg + r"(\d+)年(\d+)月(\d+)日　(.+?))(?:　" + dr + ")?$")
        self.re_moto_kaigi = re.compile("^(" + kg + r"(\d+)年(\d+)月(\d+)日　(.+?))　(https://\S+)$")
        self.giin = T["kaigiroku-giin"].split("{shimei}")[1]
        self.toben = T["kaigiroku-toben"].split("{shimei}")[1]
        self.yomi = tuple(v for k, v in A.items() if k.endswith("yomi が「一致」") or k.endswith("yomi が「1回だけ」"))
        # 書き写しの段落の記述の、引用の下の行（docs/design.md 4節の「書き写しの段落の記述の見分け方」。2026-12-13）
        self.kaki = "  - " + T["kisai-kaki-chu"]


def ichi_path():
    p = os.path.join(REPO, "taio", "ichi.tsv")
    if not os.path.exists(p):
        raise SystemExit(f"止めた：{p} が無い（テーマの論点と分野の対応の表）")
    return p, "taio/ichi.tsv"


def keisan(G=None):
    """論点ごとの置き先・件数・説明などを計算する。ページは書かない。G は gamen.Data。"""
    G = G or gamen.Data()
    D = G.design
    T = G.teikei
    MJ = Moji(G)
    inp = inputs.Inputs()
    kk = bu.keikaku(inp)
    jrows = jiko.read()
    jun = {r["id"]: i for i, r in enumerate(jrows)}
    mrows = jiko.read_matome()
    mrow = {(r["theme"], r["matome"]): r for r in mrows}

    notes = bm.read_notes(inp)
    bnotes = bm.read_bunya_notes(inp, kk)
    alln = {th: (T, None) for th, T in list(notes.items()) + list(bnotes.items())}
    bmat, pr = bb.yomu(inp)
    if pr:
        raise SystemExit("分野の読み込みで止まった：" + "；".join(pr[:5]))
    ip_, ip_moto = ichi_path()
    bmat["ichi"] = ichi.read(ip_)
    # 4つの題材の分野の基本施策そのものの論点（kihon が空で、テーマの論点と分野の対応の表で1つの基本施策だけに置き、名前がその
    # 基本施策の名前と同じ論点。jiko.kihon_gyo_oki。docs/design.md 4節の「基本施策の中の順」の1。2026-12-13）
    oki_of = collections.defaultdict(list)
    for x in bmat["ichi"]:
        oki_of[x["jiko"]].append(x["oku"])
    jishin_oki = jiko.kihon_gyo_oki(jrows, jiko.kihon_names_of(inp), oki_of)
    bmat.setdefault("inp", inp)  # tools/build_mcp.py と同じ（annai_jumbi が読む）
    gun = bb.midashi_gun(inp, alln, bmat)

    d = G.d
    O, BUN = d["outou"]["issue"], d["bun"]
    atama = D.h2["mcp-atama"]

    def pages(i):
        out, p = [], 1
        while f"issue={i}&page={p}" in O:
            out.append(BUN[O[f"issue={i}&page={p}"]])
            p += 1
        return out

    re_q = MJ.re_gikai_kazu

    def kazu(i):
        """論点の、町の資料の記述、一般質問、議案への質疑、予算の事業の数（応答の文から数える）。"""
        c, qs, sec, sub, nq = collections.Counter(), set(), None, False, None
        for b in pages(i):
            lines = b.split("\n")
            for j, l in enumerate(lines):
                if l.startswith("# "):
                    continue
                if l.startswith("## "):
                    sec, sub = l[3:], False
                    m = re_q.match(l)
                    if m:
                        nq = int(m.group(1))
                    continue
                if l.startswith("### "):
                    sub = True
                    continue
                if not l.startswith("- ") or sec is None:
                    continue
                if sec.startswith(MJ.shiryo):
                    c["s"] += 1
                elif sec.startswith(MJ.yosan):
                    c["y"] += 1
                elif sec.startswith(MJ.gikai) and not sub:
                    url = next((x for x in lines[j + 1:j + 6] if "#sid=" in x), "")
                    if (l, url) in qs:
                        continue
                    qs.add((l, url))
                    if MJ.ippan in l:
                        c["i"] += 1
                    elif MJ.shitsugi in l:
                        c["g"] += 1
                    else:
                        raise SystemExit(f"{i}：質問の種類が分からない行（{l}）")
        if (nq or 0) != c["i"] + c["g"]:
            raise SystemExit(f"{i}：質問の数が見出しと合わない（{nq} と {c['i'] + c['g']}）")
        return [c["s"], c["i"], c["g"], c["y"]]

    re_kazu_dai = re.compile(r"^（\d+／\d+）$")

    def setsumei(i):
        if f"issue={i}" not in O:
            return []
        out = []
        for x in BUN[O[f"issue={i}"]].split("\n"):
            if not x.strip() or x == atama or x.startswith("# ") or re_kazu_dai.match(x):
                continue
            if x.startswith("#"):
                break
            out.append(x)
        if not out:
            raise SystemExit(f"{i}：issue の応答に、題の下の行が無い")
        return out

    bunya_info, bunya_hashira = {}, {}
    for hi, h in enumerate(kk["hashira"]):
        for x in h["bunya"]:
            bunya_info[x["no"]] = x
            bunya_hashira[x["no"]] = hi
    bjun = list(bunya_info)
    kei_name = kk["name"]
    D.dasanai("事項の表 shurui")
    SHURUI = {"kadai": D.kotoba("事項の表 shurui が「kadai」"), "torikumi": D.kotoba("事項の表 shurui が「torikumi」"),
              "atai": D.kotoba("事項の表 shurui が「atai」")}
    YOMI = {ichi.ICCHI: 1, ichi.IKKAI: 2}

    def matome_bun(m):
        if m is not None and m["moto"]:
            if m["moto"].startswith("node:"):
                x = jiko.sogo6_tori(inp, m["moto"].split("/", 1)[1])
                ji = T["matome-moto-kihon"].format(keikaku=kei_name, kihon=x[0] + x[1])
            else:
                from keys import source_name
                ji = source_name(inp, m["moto"])
            return T["ronten-matome-setsumei-moto-kettei" if m["jotai"] == "決定" else "ronten-matome-setsumei-moto"].format(moto=ji)
        if m is not None and m["jotai"] == "案":
            return T["ronten-matome-setsumei-an"]
        return T["ronten-matome-setsumei"]

    matome_d = {}

    def mref(th, mt, mid):
        if not mt:
            return None
        if mid not in matome_d:
            matome_d[mid] = dict(n=mt, s=matome_bun(mrow.get((th, mt))))
        return mid

    # ---- 検索に使うグループの名前（tansaku と同じく、midashi_gun の全部の見出し） ----
    gnames = collections.defaultdict(set)
    for g in gun:
        if g["mt"] and g["ue"][0] != "hoka":
            for r in g["rows"]:
                gnames[r["id"]].add(g["mt"])

    # ---- 分野ごとの論点の並び（field と同じ） ----
    tree = collections.OrderedDict()
    jishin_all = {}                           # 分野 → {節の記号: 基本施策そのものの論点の ID の並び（事項の表の順）}
    place = collections.defaultdict(list)     # id → [分野, 節, グループの名前, 読み（0 か 1・2）]
    for no in bjun:
        th = jiko.bunya_theme(no)
        yonda, secs = bb.ronten_ichiran(bmat, no, alln, {}, True)
        if yonda is False:
            raise SystemExit(f"{no}：置き先の表を読んでいない形で返った")
        out = collections.OrderedDict()

        code_of = {}

        def add(sec, mk, items):
            if not items:
                return
            out.setdefault(sec, []).append([mk, [[r["id"], y] for r, y in items]])
            for r, y in items:
                place[r["id"]].append([no, code_of[sec], mk or "", y])

        def setcode(sec, c):
            if code_of.setdefault(sec, c) != c:
                raise SystemExit(f"{no}：節 {sec} の記号が2つになった（{code_of[sec]} と {c}）")

        jishin_of = {}     # 節の記号 → 基本施策そのものの論点の ID の並び（事項の表の順。docs/design.md 4節の「基本施策の中の順」の1）
        for kind, mi, rs in secs:
            if kind == "kihon":
                sec = f"{mi[0]}{mi[1]}"
                setcode(sec, kcode(mi[0]))
                out.setdefault(sec, [])
                jishin = rs[0]
                if jishin is not None:
                    jishin_of.setdefault(code_of[sec], []).append(jishin["id"])
                    add(sec, None, [(jishin, 0)])
                for mt, xs in rs[1:]:
                    mk = mref(th, mt, jiko.matome_id(bb.kihon_midashi_id(th, jishin, mi[0]), mt)) if mt else None
                    add(sec, mk, [(r, 0) for r in xs])
            elif kind == "ichi":
                sec = f"{mi[0]}{mi[1]}" if mi else T["ronten-kihon-nashi"].format(keikaku=kei_name)
                setcode(sec, kcode(mi[0]) if mi else "x")
                out.setdefault(sec, [])
                for t, mt, xs in rs:
                    # 基本施策そのものの論点は、まとまりに入れず、基本施策の頭に置く（基本施策の行と同じ。2026-12-13）
                    js = [(r, y) for r, y in xs if mi and jishin_oki.get(r["id"]) == no + mi[0]]
                    for r, y in js:
                        jishin_of.setdefault(code_of[sec], []).append(r["id"])
                        add(sec, None, [(r, YOMI[y])])
                    xs = [(r, y) for r, y in xs if (r, y) not in js]
                    mk = mref(t, mt, jiko.matome_id(t, mt)) if mt else None
                    add(sec, mk, [(r, YOMI[y]) for r, y in xs])
            elif kind == "nashi":
                sec = T["ronten-kihon-nashi"].format(keikaku=kei_name)
                setcode(sec, "x")
                out.setdefault(sec, [])
                for mt, xs in rs:
                    mk = mref(th, mt, jiko.matome_id(th, mt)) if mt and mt != jiko.HOKA else None
                    add(sec, mk, [(r, 0) for r in xs])
            elif kind == "theme":
                setcode(T["ronten-theme-ronten"], "t")
                add(T["ronten-theme-ronten"], None, [(r, 0) for r in rs])
            elif kind == "hoka":
                setcode(jiko.HOKA, "h")
                add(jiko.HOKA, None, [(r, 0) for r in rs])
            else:
                raise SystemExit(f"{no}：知らない節の種類 {kind}")
        tree[no] = [(code_of[s], s, gs) for s, gs in out.items()]
        jishin_all[no] = {c: sorted(v, key=jun.get) for c, v in jishin_of.items()}

    # ---- 一般質問の質問項目と論点 ----
    ip = inp.ippan()
    dai = bm.dai_jiko(inp, ym.read())
    titles, rt = [], collections.defaultdict(list)
    for (f, n), js in sorted(dai.items(), key=lambda x: x[0]):
        r = next(x for x in ip[f] if x["n"] == n)
        y, mo, dd = r["date"].split("-")
        hi = f"{int(y)}年{int(mo)}月{int(dd)}日"
        dmei = "「" + r["title"] + "」" if r["title"] else T["bunya-dai-nashi"]
        if not r["member"]:
            raise SystemExit(f"止めた：data/ippan.tsv の member が空：{f} {n}")
        titles.append([r["title"], hi + "　" + dmei + "　" + T["shitsumon-giin"].format(shimei=r["member"])])
        for j in sorted(set(js), key=lambda x: jun[x]):
            rt[j].append(len(titles) - 1)
    n_pairs = len({tuple(sorted(p)) for js in dai.values() for p in __import__("itertools").combinations(sorted(set(js)), 2)})

    C = dict(R0=jrows, place=place, bjun=bjun, tree=tree, jishin=jishin_all, matome_d=matome_d, gnames=gnames, kazu=kazu, setsumei=setsumei,
             O=O, SHURUI=SHURUI, rt=rt, titles=titles, n_pairs=n_pairs, kk=kk, kei_name=kei_name, G=G, MJ=MJ,
             ip_moto=ip_moto, bmat=bmat, bunya_info=bunya_info, bunya_hashira=bunya_hashira, BUN=BUN, pages=pages, FA=d["outou"]["facility"], inp=inp)
    C["basho"] = basho_of(C)
    C["kanren"] = kanren_of(C, bmat, alln)
    return C


def kanren_of(C, m, notes):
    """関連する分野（2026-11-30 の依頼者の了承。ほかの分野への案内）。hino-context の tools/build_bunya.py の annai（MCP の field の
    annai-group・annai-taikei の行と同じ数え方）から作る。→ {分野: {"f": [相手の分野ごとの [分野, 論点の数, 1回だけか, 行の並び]],
    "g": {グループの ID: [[分野, 数, 1回だけか, 移る先]]}}}。行は [種類, 名前, この分野の数, 相手の分野の数, 1回だけか, 移る先]。
    相手の分野の論点の数は、行の論点のうち相手の分野に出ている論点の和集合（同じ論点を2回数えない）。移る先は、論点を探すの
    # の状態（b・k・g）。グループが相手の分野の見出しにあれば、そのグループに絞り込んだ状態、無ければ分野。"""
    bb.annai_jumbi(m, notes)
    gun_ids = {}
    for g in m["_gun"]:
        if g["id"] and g["id"] not in gun_ids:
            gun_ids[g["id"]] = list(dict.fromkeys(r["id"] for r in g["rows"]))
    tk = bb.taikei_ronten(m, notes)
    deru = {f: bb.deru(m, f, notes) for f in C["bjun"]}
    tree = C["tree"]

    def saki(f, gid=None):
        if gid:
            for c, _, gs in tree[f]:
                if any(mk == gid for mk, _ in gs):
                    return dict(b=f, k=c, g=c + "." + gid)
        return dict(b=f)

    out = {}
    for fid in C["bjun"]:
        xs = bb.annai(m, fid, notes, m["_gun"], m["_taikei_names"])
        if not xs:
            continue
        per, g_of = {}, {}
        for shu, k, name, oki in xs:
            ids = gun_ids[k] if shu == "group" else tk[k]
            here = next(n for f, n, _ in oki if f == fid)
            for f, n, kk in oki:
                if f == fid:
                    continue
                x = per.setdefault(f, [set(), []])
                x[0].update(j for j in ids if j in deru[f])
                x[1].append([shu, name, here, n, kk == n, saki(f, k if shu == "group" else None)])
                if shu == "group":
                    g_of.setdefault(k, []).append([f, n, kk == n, saki(f, k)])
        f_rows = []
        for f in C["bjun"]:
            if f in per:
                ids, rows = per[f]
                f_rows.append([f, len(ids), all(deru[f][j] for j in ids), rows])
        for k in g_of:
            g_of[k].sort(key=lambda x: C["bjun"].index(x[0]))
        out[fid] = dict(f=f_rows, g=g_of)
    return out


RE_FA = re.compile(r"^# (.+?)（facility：")
RE_KAKKO = re.compile(r"[（(][^（）()]*[)）]")
RE_ATAMA = re.compile(r"^(?:第[0-9０-９]+[期次]\s*)?(?:日野町)?")
RE_KANJI = re.compile(r"[一-鿿゠-ヿ]")


def namae_kawari(x, matsu=()):
    """物の名前から、検索の言葉の区切りに使う形を作る（括弧の中、頭の「第N期」「日野町」を除いた形。空白と「」で分けた部分）。
    matsu に挙げた字で終わるときは、それを除いた形も作る（予算の事業の「事業」）。3字以上で、漢字かカタカナを含むものだけ。"""
    out = {x}
    y = RE_KAKKO.sub("", x).strip()
    out.add(y)
    for p in re.split(r"[\s「」『』～〜]+", y):
        out.add(p)
        out.add(RE_ATAMA.sub("", p))
    out.add(RE_ATAMA.sub("", y.replace(" ", "")))
    for m in matsu:
        for z in list(out):
            if z.endswith(m):
                out.add(z[:-len(m)])
    return sorted(z for z in out if len(z) >= 3 and RE_KANJI.search(z))


def kensaku_of(C):
    """検索に使う、論点とつながる物の名前（2026-11-30。論点を探すの検索を、論点ノートの構造に沿ったものにする）。
    - 論点ごとの、掲載している町の資料の名前（応答の「町の資料の記述」の「もとの資料」）と、予算の事業の名前（応答の「予算の事業」の見出しの下の行）
    - 入力を言葉に区切るときに使う物の名前と種類（施設、計画と資料、予算の事業、総合計画の分野・政策・基本施策、項目）。
      論点の名前と別名、グループの名前は、画面の側で R と M から作る。
    → dict(DS=資料の名前の並び, Y=予算の事業の名前の並び, ds={id: [番号]}, ys={id: [番号]}, Z=[[言葉, 種類]])"""
    MJ = C["MJ"]
    ds, ys = collections.defaultdict(set), collections.defaultdict(set)
    for r in C["R0"]:
        i = r["id"]
        for b in C["pages"](i):
            sec = None
            for l in b.split("\n"):
                if l.startswith("## "):
                    sec = l[3:]
                    continue
                if l.startswith("#") or sec is None:
                    continue
                if sec.startswith(MJ.shiryo):
                    m = MJ.re_shiryo.match(l)
                    if m:
                        ds[i].add(m.group(1))
                    elif l.startswith("  - " + MJ.moto):
                        raise SystemExit(f"{i}：mcp-midashi-issue-shiryo の節の、資料の行の形が違う（{l[:60]}）")
                elif sec.startswith(MJ.yosan) and l.startswith("- "):
                    ys[i].add(l[2:])
    DS = sorted({x for v in ds.values() for x in v})
    Y = sorted({x for v in ys.values() for x in v})
    dn, yn = {x: k for k, x in enumerate(DS)}, {x: k for k, x in enumerate(Y)}
    Z = {}

    def add(w, kind):
        if len(w) >= 2:
            Z.setdefault(w, kind)
    # 施設（MCP の facility の名前）
    fa = sorted({RE_FA.match(C["BUN"][v].split("\n")[1]).group(1) for v in C["FA"].values()})
    for x in fa:
        add(x, "f")
    # 総合計画の分野・政策・基本施策
    for h in C["kk"]["hashira"]:
        for b in h["bunya"]:
            add(b["name"], "b")
            add(b["seisaku"][1], "b")
            for _, n in b["shisaku"]:
                add(n, "b")
    # 計画と資料（論点に掲載している資料の名前と、計画ライブラリの計画の名前）
    inp = C["inp"]
    plans = []
    for p in sorted(inp.files(inputs.SP, "data/plans/*.json")):
        meta = inp.read_json(inputs.SP, p).get("meta") or {}
        plans += [meta[k] for k in ("name", "name_short") if meta.get(k)]
    for x in DS + plans:
        for z in namae_kawari(x):
            add(z, "d")
    for x in Y:
        for z in namae_kawari(x, ("事業",)):
            add(z, "y")
    # 項目（teigi/suji.tsv の name）
    with open(os.path.join(REPO, "teigi", "suji.tsv"), encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            add(r["name"], "i")
    return dict(DS=DS, Y=Y, ds={i: sorted(dn[x] for x in v) for i, v in ds.items()},
                ys={i: sorted(yn[x] for x in v) for i, v in ys.items()}, Z=sorted([w, k] for w, k in Z.items()),
                fa=fa)


HONBUN_NAME = "sagasu-honbun.js"
HITOTSU_NAME = "sagasu-hitotsu.html"
COUNCIL_SEARCH = "https://kken78.github.io/hino-council-search/"
HONBUN_LICENSE = ("/* sagasu.html の本文の検索に使うデータ（ronten-*.html の本文：会議録の抜粋と、計画と予算などの引用）。\n"
                  "   gzip で縮めて base64 にしたもの。引用は、町と町議会が公開している資料の字で、このファイルのライセンスの対象外です。"
                  "検索のプログラムは sagasu.html にあり、外のソフトウェアは使っていません。 */\n")


def honbun_of(C, ids):
    """論点ごとの本文の行（honbun.py）。→ dict(H=行, P={論点: [行の番号]}, h=版の印, z=gzip と base64 にした JSON, n=節ごとの数)。
    画面の側で、字の正規化（会議録の検索と同じ異体字と NFKC）の表を作るため、本文に出る字の一覧（C）も入れる。"""
    H, P, n = honbun_tsukuru(C["MJ"], ids, C["pages"])
    chars = "".join(sorted({c for r in H for c in r[1]}))
    body = json.dumps(dict(H=H, P=P, C=chars), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    h = hashlib.sha256(body).hexdigest()[:12]
    z = base64.b64encode(gzip.compress(body, compresslevel=9, mtime=0)).decode("ascii")
    return dict(H=H, P=P, h=h, z=z, n=n)


def basho_of(C):
    """論点ごとの置き先（分野の名前、柱、節の名前、グループの名前を添える）。{id: {n: 名前, an: 案か, p: [置き先]}}。"""
    kk, tree, matome_d = C["kk"], C["tree"], C["matome_d"]
    bas = {}
    for r in C["R0"]:
        i = r["id"]
        rows = []
        for no, c, mk, y in sorted(C["place"][i], key=lambda p: C["bjun"].index(p[0])):
            hi = C["bunya_hashira"][no]
            sec = next(s for cc, s, _ in tree[no] if cc == c)
            rows.append(dict(h=kk["hashira"][hi]["no"], hn=kk["hashira"][hi]["name"], hi=hi + 1, b=no,
                             bn=C["bunya_info"][no]["name"], s=" ".join(C["bunya_info"][no]["seisaku"]), k=c, kn=sec, g=mk, gn=matome_d[mk]["n"] if mk else "", y=y))
        bas[i] = dict(n=r["name"], an=r["jotai"] == jiko.JOTAI[0], p=rows)
    return bas


def kotoba_of(C, tpl):
    """型が使う画面の文（ID → 文）。型の K["…"] と {{…}} の gamen- と sagasu- の行と、ツールが入れる3つ（案の印、
    分類の読みの目印、論点の名前に添える計画の名前）。"""
    G = C["G"]
    KT = {}
    for a, b in RE_KEY.findall(tpl):
        k = a or b
        KT[k] = G.K.h2[k]   # 型が引く行は、build_suji.py が型から数える
    KT["an"] = G.design.kotoba("事項の表 jotai が「案」")
    KT["yomi-2"] = G.design.kotoba("テーマの論点と分野の対応の表 yomi が「1回だけ」")
    KT["keikaku"] = G.K.ji("ronten-keikaku")
    return KT


def howto_html(G):
    """検索のしかた（docs/design.md 4節の検索結果の表示）：「項目｜内容」の行と、例。"""
    K = G.K
    E = html.escape
    rei = gamen.rei_buttons(K)
    nb = K.bun("sagasu-howto-narabi2").partition("｜")[2]
    return gamen.dl([gamen.gyo(K, "sagasu-howto-nyuryoku"), gamen.gyo(K, "sagasu-howto-hani"), gamen.gyo(K, "sagasu-howto-hyoki"),
                     gamen.gyo(K, "sagasu-howto-id"),
                     (K.bun("sagasu-rei"), f'<span class="ln-ex">{rei}</span>'),
                     gamen.gyo(K, "sagasu-howto-narabi2", naiyo=f'<a href="{gamen.ABOUT}#s-kensaku">{E(nb)}</a>')])


def about_html(G, n_nashi):
    """検索のページの「このページについて」（docs/design.md 4節）：4つの小見出しと「項目｜内容」の行。"""
    K = G.K
    E = html.escape
    tb = G.themes_bun()
    kb = K.bun("gamen-sx-kensaku").partition("｜")[2]
    sonota = ([gamen.gyo(K, "gamen-sx-nashi", n=n_nashi)] if n_nashi else []) + [
        gamen.gyo(K, "gamen-sx-kensaku", naiyo=f'<a href="{gamen.ABOUT}#s-kensaku">{E(kb)}</a>')]
    return gamen.setsumei(K, [gamen.gyo(K, "gamen-sx-s-naiyo")],
                          [gamen.gyo(K, "gamen-sx-s-bunya", n=tb["n"]), gamen.gyo(K, "gamen-sx-s-taio"), gamen.gyo(K, "gamen-sx-group"), gamen.gyo(K, "gamen-sx-kakunin")],
                          [gamen.gyo(K, "gamen-sx-ikkai")]
                          # 「（案）」の説明の行は、事項の表かまとまりの表に案の行があるときだけ（docs/design.md 3節。2026-12-14）
                          + ([gamen.gyo(K, "gamen-sx-an-m", an=G.design.kotoba("事項の表 jotai が「案」"))] if jiko.an_ga_aru() else [])
                          + [gamen.gyo(K, "gamen-sx-bango"), gamen.gyo(K, "gamen-sx-kensu-s"), gamen.gyo(K, "gamen-sx-narabi")], sonota)


def soan_of(C):
    """分野の番号 → 後期基本計画（素案）の案内の HTML（docs/design.md 4節の「分野の表示」。SCHEMA.md 7.18。2026-12-03）。
    中身は MCP の field と同じ関数（tools/build_bunya.py の soan_gyo）で作る。リンクは新しいタブで開く。使わない言葉が
    あれば止まる。資料からの文の印は、検査のあとで外す。"""
    G = C["G"]
    nt = G.K.bun("gamen-shintab")
    ng, ok = bn.read_kotoba()
    out = {}
    for no in C["bjun"]:
        h = []
        for midashi, gyo in bb.soan_gyo(G.design, C["bmat"], no):
            rows = [(a, (f'<a href="{html.escape(u)}" target="_blank" rel="noopener">{z}<span class="ln-nt" aria-hidden="true"></span>'
                         f'<span class="ln-sr">{html.escape(nt)}</span></a>') if u else z) for a, z, u in gyo]
            h.append(f'<section class="ln-box ln-soan ln-sec" aria-labelledby="soan-h"><div class="ln-sech"><h2 id="soan-h">{midashi}</h2></div>'
                     f'<div class="ln-secb">{gamen.dl(rows)}</div></section>')
        if h:
            x = "".join(h)
            probs = bn.kotoba_problems(x, ng, ok)
            if probs:
                raise SystemExit(f"止めた：{no} の素案の案内に、使わない言葉がある（{[p[1] for p in probs]}）")
            out[no] = x.replace(bn.A, "").replace(bn.B, "")
    return out


def mezasu_of(C):
    """分野の番号 → 分野の目標の字（tools/mezasu.py）の HTML（docs/design.md 4節の「分野の表示」。SCHEMA.md 7.19。2026-12-13）。
    中身は MCP の field と同じ関数（tools/build_bunya.py の mezasu_gyo）で作る。「項目｜内容」の行（ln-dl）2つ。
    リンクは新しいタブで開く。使わない言葉があれば止まる。資料からの文の印は、検査のあとで外す。"""
    G = C["G"]
    nt = G.K.bun("gamen-shintab")
    ng, ok = bn.read_kotoba()
    out = {}
    for no in C["bjun"]:
        y = bb.mezasu_gyo(G.design, C["bmat"], no)
        if not y:
            continue
        a = (f'<a href="{html.escape(y["url"])}" target="_blank" rel="noopener">{y["kei"]}　{y["page"]}<span class="ln-nt" aria-hidden="true"></span>'
             f'<span class="ln-sr">{html.escape(nt)}</span></a>')
        # 注の文（bunya-mezasu-chu）は、画面と印刷には置かず、使い方のページの「表示の見方」の gamen-ab-mk-mezasu で説明する（2026-12-13）
        x = gamen.dl([(y["midashi"], y["ji"], True), (y["moto"], a, True)])
        probs = bn.kotoba_problems(x, ng, ok)
        if probs:
            raise SystemExit(f"止めた：{no} の分野の目標の字の所に、使わない言葉がある（{[p[1] for p in probs]}）")
        out[no] = x.replace(bn.A, "").replace(bn.B, "")
    return out


def insatsu_mado(G):
    """分野の表示の印刷の窓（docs/design.md 4節の「分野の表示の印刷」）：印刷する範囲を2つのうち1つ選ぶ行（この分野の全部、いま表示して
    いる基本施策だけ）。補足の件数と基本施策の名前は、窓を開くときにスクリプトが入れる。下の左の欄の字（分野の名前）も、スクリプトが入れる。"""
    K = G.K
    E = html.escape
    li = "".join(f'<li><label><input type="radio" name="ln-hani" value="{v}"{" checked" if v == "zen" else ""}><span>{E(t)}</span>'
                 f'<span class="ln-hosoku" id="ln-hani-{v}"></span></label></li>'
                 for v, t in (("zen", K.bun("sagasu-insatsu-zenbu")), ("kihon", K.bun("sagasu-insatsu-kihon"))))
    return gamen.insatsu_mado(K, K.bun("sagasu-insatsu-midashi"), li, gamen.insatsu_data(K, ""))


def prowari_html(K):
    """分野の表示の印刷の終わり（tools/gamen.py の insatsu_owari）の型（template）：分野の表示の URL（中身はスクリプトが入れる）、論点の ID の
    使い方、もとの資料、作成日、位置づけ。"""
    rows = [gamen.gyo(K, "sagasu-insatsu-url", url="\0", naiyo='<span class="ln-prurl"></span>'), gamen.gyo(K, "sagasu-insatsu-id-gyo"),
            gamen.gyo(K, "gamen-insatsu-kakunin-gyo")]
    return f'<template id="ln-prowari-t">{gamen.insatsu_owari(K, rows)}</template>'


def insatsu_css():
    """分野の表示の印刷の CSS のうち、論点のページと同じ部品の所：窓とリンクの CSS（tools/gamen.css の LN-MADO の間）と、用紙と余白
    （tools/gamen.py の PAPER。名前付きのページ ln-bp）。"""
    P = gamen.PAPER
    return (f"<style>\n{gamen.mado_css()}@page ln-bp{{size:A4 portrait;margin:{P['ue']}mm {P['hidari']}mm}}\n</style>")


def kaku(C, out, page_dir):
    """sagasu.html を書く。page_dir にページがある論点だけ、論点のページへリンクする。"""
    G = C["G"]
    with open(TEMPLATE, encoding="utf-8") as f:
        tpl = f.read()
    KT = kotoba_of(C, tpl)
    place, bjun, tree, matome_d, gnames = C["place"], C["bjun"], C["tree"], C["matome_d"], C["gnames"]
    kazu, setsumei, O, SHURUI, rt, titles = C["kazu"], C["setsumei"], C["O"], C["SHURUI"], C["rt"], C["titles"]
    n_pairs, kk, kei_name, ip_moto, bmat = C["n_pairs"], C["kk"], C["kei_name"], C["ip_moto"], C["bmat"]
    jrows = C["R0"]
    jun = {r["id"]: i for i, r in enumerate(jrows)}
    page_ari = {i for i in jun if os.path.exists(os.path.join(page_dir, PAGE_NAME.format(id=i)))}
    KZ = kensaku_of(C)
    HB = honbun_of(C, [r["id"] for r in jrows if f"issue={r['id']}" in O])
    R = {}
    for r in jrows:
        i = r["id"]
        has = f"issue={i}" in O
        ps = sorted(place[i], key=lambda p: bjun.index(p[0]))
        R[i] = dict(n=r["name"], an=r["jotai"] == jiko.JOTAI[0], s=SHURUI[r["shurui"]],
                    b=[x for x in r["betsumei"].split(";") if x], p=ps, g=sorted(gnames[i]),
                    c=kazu(i) if has else [0, 0, 0, 0], d=setsumei(i) if has else [],
                    mcp=has, t=rt.get(i, []), pg=i in page_ari)
        if KZ["ds"].get(i):
            R[i]["ds"] = KZ["ds"][i]
        if KZ["ys"].get(i):
            R[i]["y"] = KZ["ys"][i]
        # 添える計画の名前（docs/design.md 4節の「論点の名前に添える計画の名前」）。表示だけに使い、検索で
        # 名前に該当したかを決める字（n）には含めない（計画の名前は、計画・資料の名前の言葉として検索する）。
        # 分野の表示では、k のある論点を「計画の章立てに入る論点」とし、グループに入っていなければ k の計画ごとの見出しに
        # まとめる（docs/design.md 4節の「基本施策の中の順」の2。計画の名前は、添える名前と同じもの）
        if i in G.kei:
            R[i]["k"] = G.kei[i]

    nashi = [i for i in R if not R[i]["p"]]
    masu = sum(len(R[i]["p"]) for i in R)
    # 分野ごとの論点の数は、ページのある論点を重ねずに数える（docs/design.md 4節の「論点の数の数え方」。入口と同じ）
    per = {no: len({x[0] for _, _, sec in tree[no] for g in sec for x in g[1] if x[0] in page_ari}) for no in bjun}
    SO = soan_of(C)
    MZ = mezasu_of(C)
    taikei = []
    for h in kk["hashira"]:
        taikei.append(dict(no=h["no"], n=h["name"],
                           b=[dict(no=x["no"], n=x["name"], s=x["seisaku"][1], sec=[[c, s, gs] for c, s, gs in tree[x["no"]]],
                                   j=C["jishin"][x["no"]],
                                   **({"so": SO[x["no"]]} if x["no"] in SO else {}),
                                   **({"mz": MZ[x["no"]]} if x["no"] in MZ else {})) for x in h["bunya"]]))
    stats = dict(ronten=len(R), matome=len(matome_d), matome_all=len({mt for v in gnames.values() for mt in v}),
                 masu=masu, nashi=len(nashi), titles=len(titles), pairs=n_pairs, ichi=ip_moto,
                 ichi_ronten=len({x["jiko"] for x in bmat["ichi"]}), page=len(page_ari), kotoba=len(KT),
                 per_max=max(per.values()), per_min=min(per.values()))
    data = dict(A=C["kanren"], R=R, M=matome_d, T=titles, taikei=taikei, kei=kei_name, kg=gamen.KEI_G, K=KT, pbase="", pname=PAGE_NAME,
                J=dict(v=C["inp"].read_json(inputs.HS, "dict/variants.json"),
                       s=C["inp"].read_json(inputs.HS, "dict/synonyms.json")),
                stats=stats, DS=KZ["DS"], Y=KZ["Y"], Z=KZ["Z"], hi=gamen.han()["hi"],
                hb=dict(f=HONBUN_NAME, h=HB["h"], n=len(HB["H"]), u=COUNCIL_SEARCH))

    # ---- 型と共通の部品 ----
    ja = re.findall(r"[　-ヿ一-鿿＀-￯]+", re.sub(r"/\*.*?\*/", "", tpl, flags=re.S))
    if ja:
        raise SystemExit(f"gamen_sagasu.html に、画面の文が直に書いてある（{len(ja)} か所。例：{ja[:5]}）")
    used = set(re.findall(r"\{\{([a-z0-9-]+)\}\}", tpl)) | set(re.findall(r'K\["([a-z0-9-]+)"\]', tpl))
    nai = sorted(k for k in used if k not in KT)
    if nai:
        raise SystemExit(f"gamen_sagasu.html が使う ID が、docs/design.md の定型文に無い：{nai}")
    # ページの枠は、論点のページと同じ部品（gamen.py。docs/design.md 4節の「ページの枠」。hino-portal の共通の部品は使わない）
    waku = {"<!--LN-ROBOTS-->": gamen.ROBOTS, "<!--LN-KIHON-CSS-->": gamen.kihon_css(), "<!--LN-FOOT-->": gamen.footer(G.K),
            "<!--LN-BAR-->": gamen.bar(G.K, gamen.SAGASU), "<!--LN-NOTICE-->": "",
            "/*LN-WAKU-SCRIPT*/": gamen.WAKU_SCRIPT, "<!--LN-KFORM-->": gamen.kensaku_form(G.K, "q", form_id="f"), "<!--LN-HOWTO-->": howto_html(G), "<!--LN-REI-->": gamen.rei_buttons(G.K), "<!--LN-ABOUT-->": about_html(G, len(R) - len(page_ari)),
            # 分野の表示の印刷（docs/design.md 4節の「分野の表示の印刷」。2026-12-03）：リンクと窓と、上と下の欄の規則を作る関数は、
            # 論点のページと同じ部品（tools/gamen.py）。窓の CSS は tools/gamen.css の LN-MADO の間を写す。用紙は PAPER から作る
            "<!--LN-INSBTN-->": gamen.insatsu_btn(G.K), "<!--LN-INSP-->": insatsu_mado(G), "<!--LN-INSATSU-CSS-->": insatsu_css(),
            "<!--LN-DS-CSS-->": f"<style>\n{gamen.ds_css()}</style>",
            "/*LN-HAKO-SCRIPT*/": gamen.HAKO_SCRIPT,
            # 印刷の終わり（docs/design.md 4節の「分野の表示の印刷」。2026-12-13）。分野の表示の URL は、印刷の準備でスクリプトが入れる
            "<!--LN-PROWARI-->": prowari_html(G.K)}
    for k in waku:
        if tpl.count(k) != 1:
            raise SystemExit(f"止めた：gamen_sagasu.html の {k} が1か所でない")
    page = tpl
    for k, v in waku.items():
        page = page.replace(k, v)
    page = re.sub(r"\{\{([a-z0-9-]+)\}\}", lambda m: html.escape(KT[m.group(1)]), page)
    js = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    page = page.replace("/*__DATA__*/null", js)

    ng, ok = bn.read_kotoba()
    probs = bn.kotoba_problems("<p>" + "</p><p>".join(html.escape(v) for v in KT.values()) + "</p>", ng, ok)
    if probs:
        for p in probs:
            print(p[1])
        raise SystemExit(f"使わない言葉が {len(probs)} か所ある")
    with open(out, "w", encoding="utf-8") as f:
        f.write(page)
    # 本文の検索のファイル（同じフォルダ。<script src> で読む）と、1つの HTML に収めた形
    hb_js = "window.HONBUN=" + json.dumps(dict(h=HB["h"], z=HB["z"]), separators=(",", ":")) + ";\n"
    hb_path = os.path.join(os.path.dirname(os.path.abspath(out)), HONBUN_NAME)
    with open(hb_path, "w", encoding="utf-8") as f:
        f.write(HONBUN_LICENSE + hb_js)
    one = os.path.join(os.path.dirname(os.path.abspath(out)), HITOTSU_NAME)
    marker = "<script>\nconst D="
    if page.count(marker) != 1:
        raise SystemExit("止めた：1つの HTML に収める所（<script>const D=）が1か所でない")
    with open(one, "w", encoding="utf-8") as f:
        f.write(page.replace(marker, "<script>\n" + hb_js + "</script>\n" + marker))
    print(json.dumps(stats, ensure_ascii=False))
    print("本文：行", len(HB["H"]), "字", sum(len(r[1]) for r in HB["H"]), "種類ごとの行", dict(collections.Counter(r[0] for r in HB["H"])),
          "種類ごとの字", {k: sum(len(r[1]) for r in HB["H"] if r[0] == k) for k in "qasy"}, "論点", len(HB["P"]),
          "論点と行の組", sum(len(v) for v in HB["P"].values()), "数", dict(HB["n"]))
    print("本文のファイル", hb_path, os.path.getsize(hb_path), "1つの HTML", one, os.path.getsize(one))
    print("分野ごとの論点", json.dumps(per, ensure_ascii=False))
    if nashi:
        print("どの分野にも出ない論点", len(nashi), [(i, R[i]["n"]) for i in nashi])
    print("検索：資料の名前", len(KZ["DS"]), "事業の名前", len(KZ["Y"]), "物の言葉", len(KZ["Z"]),
          collections.Counter(k for _, k in KZ["Z"]), "施設", KZ["fa"])
    print("bytes", os.path.getsize(out))
    return stats




# ---- 本文の検索用のデータ（論点のページの本文の行） ----
# もとにするのは、MCP の応答（issue。論点のページと同じもの）の文から取り出した本文の行。応答の文は、ツールがもとの資料と
# 照合して一致したものだけで、発言者の書き方も論点のページと同じ。
# 取り出す行（節は応答の ## の見出し）：議会での質問と答弁の引用、これまでの説明と答弁の引用（区分が議会での答弁なら会議録、
# 町の資料なら町の資料の記述）、町の資料の記述と目的と手段の資料の文の引用、計画の指標の表の行、予算の事業の概要と内訳。
# 取り出さないもの：決まった説明の文、生成AIの判断、もとの資料の行、URL、作成者の注、数値・金額の行、見出し。
# 同じ引用（字と、もとの資料の URL が同じもの）は1行にまとめ、どの論点に掲載しているかを持つ。
# 行の形：[種類, 文, 日付（並べるための形 YYYY-MM-DD か空）, 表示の頭]。種類：q＝議員の発言、a＝答弁、s＝町の資料、y＝予算の事業

RE_HI = re.compile(r"^(\d+)年(?:(\d+)月)?(?:(\d+)日)?")
RE_NEN = re.compile(r"令和(\d+)年度|(\d{4})年度")


def ymd(y, m=None, d=None):
    return f"{int(y):04d}-{int(m or 0):02d}-{int(d or 0):02d}"


def kaigi_shu(MJ, who):
    if who.endswith(MJ.giin):
        return "q"
    if who.endswith(MJ.toben):
        return "a"
    raise SystemExit(f"会議録の発言者の形が分からない：{who}")


def quote_lines(L, j):
    """j 行めの「- 「…」」の引用を、続きの行（2字下げで「- 」で始まらない行）を全部つないで返す（引用の中の行が「」」で
    終わっても続ける。論点のページの読み方 gamen.parse_blocks と同じ）。→ (文, 次の行の番号)"""
    t = L[j][2:]
    k = j + 1
    while k < len(L) and L[k].startswith("  ") and not L[k].startswith("  - "):
        t += L[k][2:]
        k += 1
    if not (t.startswith("「") and t.endswith("」")):
        raise SystemExit(f"引用の形が違う：{t[:60]}")
    return t[1:-1], k


def subs(L, k):
    out = []
    while k < len(L) and L[k].startswith("  "):
        out.append(L[k])
        k += 1
    return out


def hyo_honbun(MJ, sb):
    """記述の子の行 → 表組の題と欄の字の行（先頭に改行。表組が無ければ空）。"""
    out = []
    for a, x in enumerate(sb):
        if not x.startswith("  - ") or a + 1 >= len(sb) or not sb[a + 1].startswith("    |"):
            continue
        if MJ.hyo.dai_of(x[4:]) is None:
            continue
        out.append(x[4:])
        for y in sb[a + 1:]:
            if not y.startswith("    |"):
                break
            cs = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", y.strip()[1:-1])]
            if all(re.fullmatch(r"-+:?", c) for c in cs):
                continue
            cs = [c for c in cs if c and c != MJ.mitei]
            if cs:
                out.append(" ".join(cs))
    return "".join("\n" + x for x in out)


def honbun_tsukuru(MJ, ids, pages):
    """ids：論点の ID の並び、pages(i)：論点の応答の文（ページごと）。→ (行の並び, {論点: [行の番号]}, 数)"""
    rows, key_of, per = [], {}, collections.defaultdict(list)
    n_sec = collections.Counter()
    moto = "  - " + MJ.moto
    nozoku = re.compile("^  - (" + "|".join(map(re.escape, MJ.shihyo_nozoku + MJ.yomi + (MJ.moto,))) + ")")
    gaiyo = re.compile("^(" + "|".join(map(re.escape, MJ.gaiyo)) + ")「(.*)」$")

    def add(key, row, i):
        if key not in key_of:
            key_of[key] = len(rows)
            rows.append(row)
        x = key_of[key]
        if x not in per[i]:
            per[i].append(x)

    for i in ids:
        for b in pages(i):
            L = b.split("\n")
            sec, h3 = None, None
            j = 0
            while j < len(L):
                line = L[j]
                if line.startswith("## "):
                    s = re.sub(r"（.*", "", line[3:])
                    sec, h3 = (s if s in MJ.main else None), None
                    j += 1
                    continue
                if line.startswith("### "):
                    h3 = line[4:]
                    j += 1
                    continue
                if sec is None or not line.startswith("- "):
                    j += 1
                    continue
                if sec == MJ.yosan:
                    sb = subs(L, j + 1)
                    j_next = j + 1 + len(sb)
                    if h3 is None:
                        raise SystemExit(f"{i}：mcp-midashi-issue-yosan の節に、### の見出しが無い")
                    name = line[2:]
                    txt, nen, uchi = [], "", False
                    for x in sb:
                        if x.startswith("    "):
                            if not uchi:
                                raise SystemExit(f"{i}：内訳の見出しの無い4字下げの行：{x[:40]}")
                            txt.append(re.sub(r"^\s*- ", "", x))
                            continue
                        uchi = x == MJ.uchiwake
                        y = x[4:]
                        m = gaiyo.match(y)
                        if m:
                            txt.append(m.group(2))
                        elif y.startswith("「") and y.endswith("」"):
                            txt.append(y[1:-1])
                        elif y.startswith(MJ.nendo):
                            nen = y.split("：", 1)[1]
                    if txt:
                        m = RE_NEN.search(nen)
                        d = ymd(int(m.group(1)) + 2018, 4) if m and m.group(1) else ymd(m.group(2), 4) if m else ""
                        head = re.sub(r"（.*?）$", "", h3)
                        add(("y", h3, name, tuple(sb)), ["y", "\n".join(txt), d, f"{nen}　{head}　{name}"], i)
                        n_sec[sec] += 1
                    j = j_next
                    continue
                if not line.startswith("- 「"):
                    # 計画の指標の表（町の資料の記述）
                    if sec == MJ.shiryo and line.startswith("- " + MJ.shihyo):
                        sb = subs(L, j + 1)
                        vals = [x[4:].replace(MJ.kakunin, "") for x in sb if x.startswith("  - ") and "：" in x
                                and not nozoku.match(x)]
                        mo = next((x[4:].split("：", 1)[1] for x in sb if x.startswith(moto)), "")
                        hi = next((x[4:].split("：", 1)[1] for x in sb if x.startswith("  - " + MJ.jiki)), "")
                        m, md = MJ.re_moto_doc.match(mo), RE_HI.match(hi)
                        if vals and m:
                            add(("s", "\n".join(vals), m.group(3)), ["s", "\n".join(vals), ymd(*md.groups()) if md else "",
                                                                     f"{m.group(1)}　{m.group(2)}{MJ.page}"], i)
                            n_sec[sec + "（表）"] += 1
                        j += 1 + len(sb)
                        continue
                    if sec == MJ.mokuteki:
                        sb = subs(L, j + 1)
                        for a, x in enumerate(sb):
                            if x.startswith("  - " + MJ.bunsho):
                                t = x[len("  - " + MJ.bunsho):].rstrip("」")
                                mo = next((y[len("  " + moto):] for y in sb[a + 1:a + 2] if y.startswith("  " + moto)), "")
                                m = MJ.re_moto_doc.match(mo)
                                if not m:
                                    raise SystemExit(f"{i}：つながりの記録の quote の下に、資料の行が無い")
                                hm = re.search(r"、(\d+)年(\d+)月", m.group(1)) or re.search(r"（(\d+)年(\d+)月", m.group(1))
                                add(("s", t, m.group(3)), ["s", t, ymd(*hm.groups()) if hm else "",
                                                           f"{m.group(1)}　{m.group(2)}{MJ.page}"], i)
                                n_sec[sec] += 1
                        j += 1 + len(sb)
                        continue
                    j += 1
                    continue
                t, k = quote_lines(L, j)
                sb = subs(L, k)
                j = k + len(sb)
                if sec == MJ.shiryo:
                    # 表の印と、もとの資料のページへの文は、本文に入れない（表とグラフの字の並び。SCHEMA.md 7.13。2026-12-01）。
                    # 表組の題と欄の字は、表の中の言葉で検索できるように、表ごとに、題の行と、表の行ごとに欄の字を空白でつないだ行を足す
                    # （区切りの行、空の欄、未確定の印は除く。docs/design.md 4節の「論点を探す」。2026-12-01）
                    t = MJ.hyo.link.sub("", MJ.hyo.kumi.sub("", t))
                    t += hyo_honbun(MJ, sb)
                    if not t.strip():
                        continue
                if sec == MJ.gikai:
                    kl = next((x[4:] for x in sb if x.startswith("  - " + MJ.kaigi)), None)
                    url = next((x[len(moto):] for x in sb if x.startswith(moto)), "")
                    m = MJ.re_kaigi.match(kl or "")
                    if not m or "#sid=" not in url:
                        raise SystemExit(f"{i}：会議録の引用の下の行の形が違う：{kl}")
                    add(("k", t, url), [kaigi_shu(MJ, m.group(5)), t, ymd(*m.groups()[1:4]), m.group(1)], i)
                    n_sec[sec] += 1
                    continue
                mo = next((x[len(moto):] for x in sb if x.startswith(moto)), "")
                hi = next((x[4:].split("：", 1)[1].split("　")[0] for x in sb if x.startswith("  - " + MJ.jiki)), "")
                md = RE_HI.match(hi)
                mk = MJ.re_moto_kaigi.match(mo)
                if mk:
                    add(("k", t, mk.group(6)), [kaigi_shu(MJ, mk.group(5)), t, ymd(*mk.groups()[1:4]), mk.group(1)], i)
                else:
                    m = MJ.re_moto_doc.match(mo)
                    if not m:
                        raise SystemExit(f"{i}：{sec} の引用の下の、資料の行の形が違う：{mo[:80]}")
                    # 書き写しの段落の記述は、該当箇所の行の種類を w にする（sagasu-hb-kaki。KAKI_KENSAKU が偽なら本文に入れない）
                    shu = "s"
                    if MJ.kaki in sb:
                        import kisai as ks
                        if not ks.KAKI_KENSAKU:
                            continue
                        shu = "w"
                    add((shu, t, m.group(3)), [shu, t, ymd(*md.groups()) if md else "", f"{m.group(1)}　{m.group(2)}{MJ.page}"], i)
                n_sec[sec] += 1
    return rows, dict(per), n_sec
