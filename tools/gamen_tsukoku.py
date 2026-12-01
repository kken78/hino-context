"""質問項目のページ（docs/design.md 4節の「論点ノートの画面」）。通告の質問項目ごとに、かかわる論点の、町の資料の記述、
これまでの議会での答弁（先に表示する文）、今後検討・決定するとされていること、予算の事業を並べる。印刷できる1つの HTML。

入力は Tsuuchi（通告）。tools/build_tsukoku.py が、通告の表（TSV）か、試作の例（--rei。一般質問の台帳と、
一般質問の題と分野の対応の表と、質問と事項の対応の表）から作る。
"""
import csv
import os
import re
from collections import OrderedDict

import gamen
from gamen import E
import gamen_ronten as mr
import gamen_yoten

KEN = {"shiryo": 2, "toben": 3, "yosan": 2}   # 論点ごとに表示する件数（町の資料の記述、議会での答弁、予算の事業）
OPEN_RONTEN = 1  # 質問項目ごとに、初めから開いておく論点の数
TSUUCHI_COLUMNS = ["kaigi", "giin", "n", "title", "yoshi", "bunya"]
RONTEN_COLUMNS = ["n", "ronten", "yomi"]
YOMI = ("一致", "1回だけ", "人")


class Dai:
    """質問項目1つ。bunya は [(分野の番号, 主な分野か, 分野の読みの言葉 か None)]。ronten は [(論点の ID, yomi)]。"""

    def __init__(self, n, title, yoshi="", bunya=(), ronten=()):
        self.n, self.title, self.yoshi = n, title, yoshi
        self.bunya = list(bunya)
        self.ronten = list(ronten)


class Tsuuchi:
    """通告1つ（1人の議員の一般質問）。rei は試作の例（例の質問の最初の発言の sid。例の質問の答弁を除くのに使う）。"""

    def __init__(self, kaigi, giin, dais, rei=None):
        self.kaigi, self.giin, self.dais, self.rei = kaigi, giin, dais, rei


def tsv(text_or_path):
    with open(text_or_path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


def yomu_tsuuchi(D, path, ronten_path):
    """通告の表と、質問項目と論点の表 → Tsuuchi。形が違えば、行を示して止まる。"""
    rows, rr = tsv(path), tsv(ronten_path)
    bad = []
    if not rows or list(rows[0].keys()) != TSUUCHI_COLUMNS:
        raise SystemExit(f"止めた：{path} の列が {TSUUCHI_COLUMNS} でない")
    if rr and list(rr[0].keys()) != RONTEN_COLUMNS:
        raise SystemExit(f"止めた：{ronten_path} の列が {RONTEN_COLUMNS} でない")
    kaigi, giin = rows[0]["kaigi"], rows[0]["giin"]
    bunya_ok = {k.split("=", 1)[1].split("&")[0] for k in D.d["outou"]["field"] if k.startswith("field=")}
    dais, seen = [], set()
    for r in rows:
        if r["kaigi"] != kaigi or r["giin"] != giin:
            bad.append(f"{path}：kaigi と giin は全部の行で同じにする（{r['n']}）")
        if not r["n"] or r["n"] in seen or not r["title"]:
            bad.append(f"{path}：n が空か重なっているか、title が空（{r['n']}）")
        seen.add(r["n"])
        bs_ = [b for b in r["bunya"].split(";") if b]
        for b in bs_:
            if b not in bunya_ok:
                bad.append(f"{path}：分野の番号が field の応答に無い（{r['n']}：{b}）")
        dais.append(Dai(r["n"], r["title"], r["yoshi"], [(b, i == 0, None) for i, b in enumerate(bs_)]))
    by = {d.n: d for d in dais}
    for r in rr:
        if r["n"] not in by:
            bad.append(f"{ronten_path}：通告の表に無い n（{r['n']}）")
            continue
        if r["ronten"] not in D.jiko:
            bad.append(f"{ronten_path}：事項の表に無い論点（{r['n']}：{r['ronten']}）")
        if f"issue={r['ronten']}" not in D.d["outou"]["issue"] and f"issue={r['ronten']}&page=1" not in D.d["outou"]["issue"]:
            bad.append(f"{ronten_path}：MCP の応答に無い論点（{r['n']}：{r['ronten']}）")
        if r["yomi"] not in YOMI:
            bad.append(f"{ronten_path}：yomi が {YOMI} のどれでもない（{r['n']}：{r['yomi']}）")
        by[r["n"]].ronten.append((r["ronten"], r["yomi"]))
    if bad:
        raise SystemExit("止めた：通告の表\n" + "\n".join(bad))
    return Tsuuchi(kaigi, giin, dais)


def rei_tsuuchi(D, tsuki="2026-06"):
    """試作の例：いちばん新しい定例会議（令和8年6月）の一般質問のうち、質問項目が3つ以上で、主な分野が2つ以上にまたがる
    質問の最初のもの。論点は質問と事項の対応の表（taio/shudai.tsv）、分野は一般質問の題と分野の対応の表（taio/bunya.tsv）。"""
    import inputs
    inp = inputs.Inputs()
    by = OrderedDict()
    for f, rs in inp.ippan().items():
        for r in rs:
            if r["date"].startswith(tsuki):
                by.setdefault(f, []).append(r)
    bun = {}
    for r in tsv(os.path.join(gamen.REPO, "taio", "bunya.tsv")):
        bun.setdefault((r["from"], r["n"]), []).append(r)
    cand = []
    for f, rs in sorted(by.items(), key=lambda x: x[1][0]["date"] + x[0]):
        if len(rs) < 3:
            continue
        chushin = {next((b["bunya"] or b["wadai"] for b in bun.get((f, r["n"]), []) if b["chushin"]), None) for r in rs}
        if len(chushin - {None}) >= 2:
            cand.append(f)
    if not cand:
        raise SystemExit("止めた：例の条件に合う質問が無い")
    frm = cand[0]
    rs = by[frm]
    shudai = [r for r in tsv(os.path.join(gamen.REPO, "taio", "shudai.tsv")) if r["question"] == "iq:" + frm]
    dais = []
    for r in rs:
        jk = OrderedDict()
        for s in shudai:
            if s["n"] == r["n"]:
                jk[s["jiko"]] = jk.get(s["jiko"], False) or s["yomi"] == "一致"
        bl = [(b["bunya"] or b["wadai"], bool(b["chushin"]), b) for b in bun.get((frm, r["n"]), [])]
        dais.append(Dai(r["n"], r["title"], "", bl, [(i, "一致" if v else "1回だけ") for i, v in jk.items()]))
    return Tsuuchi(None, rs[0]["member"], dais, rei=dict(frm=frm, date=rs[0]["date"]))


def ronten_ids(T):
    out = []
    for d in T.dais:
        for i, _ in d.ronten:
            if i not in out:
                out.append(i)
    return out


class Tsukoku:
    def __init__(self, D, T, files, bas, file_name):
        self.D, self.T = D, T
        self.files = files
        self.bas = bas
        self.file_name = file_name
        self.K = gamen.Kesu(D)
        self.F = gamen.Fuda(D)
        self.KJ = gamen.Kiji(D, self.F)
        self.KJ.gazo = False   # 1つのファイルで読むページなので、資料の表の層の画像は添えない（表組は出す）
        self.cache = {}
        self.hyoji = []   # 先に表示する文の記録（検査に使う）
        Tt = D.teikei
        m = re.search(r"「(.+)」", D.taio["shiryo が発言"])
        if not m:
            raise SystemExit("止めた：docs/design.md の「shiryo が発言」の言葉が読めない")
        self.kubun = m.group(1)
        self.jiki_kubun = re.compile("^" + gamen.tmpl_re(Tt["mcp-issue-jiki-kubun"]) + "$")
        self.toben_gyo = re.compile("^" + gamen.tmpl_re(Tt["kaigiroku-toben"]) + "(　|$)")
        self.hani_re = [re.compile("^" + gamen.tmpl_re(Tt[k]) + "$") for k in Tt if k.startswith("mcp-issue-hani")]

    def ronten(self, iid):
        if iid not in self.cache:
            self.cache[iid] = mr.Ronten(self.D, iid, self.files, self.bas)
        return self.cache[iid]

    def q_title(self, q):
        """答弁の前に添える質問の行（日付・種類・質問項目の名前・議員の氏名）→ 質問項目の名前。"""
        parts = q.split("　")
        giin_t = self.D.K.bun("shitsumon-giin", shimei="\0").split("\0")
        has = bool(giin_t[1]) and parts[-1].endswith(giin_t[1])
        return "　".join(parts[2:-1] if has else parts[2:])

    # ---- 分野 ----

    def field_dai(self, bunya, title=None):
        """分野の応答の、頭の柱と政策の行、分野の名前、論点の一覧の頭の文と、（title があれば）この質問項目の項目（Item）。"""
        pages = self.D.pages("field", f"field={bunya}")
        name = hashira = setsumei = None
        found = None
        sec = None
        midashi = self.D.teikei["mcp-midashi-ronten"]
        for b in pages:
            for line in b.split("\n"):
                if line.startswith("# ") and name is None:
                    name = self.K.kagi.sub("", line[2:])
                elif line.startswith("- 柱") and hashira is None and sec is None:
                    hashira = line[2:]
                elif line.startswith("## "):
                    sec = gamen.base_name(line[3:])
                elif sec == midashi and setsumei is None and line.strip() and not line.startswith(("-", "#")):
                    setsumei = line
            if found is None and title is not None:
                giin = self.D.K.bun("shitsumon-giin", shimei=self.T.giin)
                for kind, v in gamen.parse_blocks(b.split("\n")):
                    if kind == "ul":
                        for it in v:
                            if (it.text.endswith("「" + title + "」　" + giin)
                                    and it.text.startswith(self.rei_hi())):
                                found = it
        return name, hashira, setsumei, found

    def rei_hi(self):
        y, m, _ = self.T.rei["date"].split("-")
        return self.D.teikei["nengetsu"].format(nen=int(y), tsuki=int(m))

    def bunya_rows(self, d):
        """質問項目の分野の行：[(分野の行の HTML, 論点の一覧の頭の文, 項目か None, 分野の名前, 主な分野か)]。"""
        out = []
        for b, shu, _ in d.bunya:
            name, hashira, setsumei, it = self.field_dai(b, d.title if self.T.rei else None)
            if self.T.rei and it is None:
                raise SystemExit(f"止めた：field={b} の応答に、例の題が無い：{d.title}")
            m = re.match(r"柱(\d)", hashira or "")
            p = f"p{m.group(1)}" if m else "p0"
            chips = [c for c in (hashira.split("　") if hashira else [])] + [name]
            path = ('<ol class="ln-path">' + "".join(f'<li><span class="ln-chip {p}">{E(c)}</span></li>' for c in chips)
                    + "</ol>")
            label, marks, notes = "", [], []
            if it is not None:
                for k in it.kids:
                    if k.text.startswith(self.D.teikei["bunya-ronten"].split("{")[0]):
                        continue  # 論点は下に並べる
                    if gamen.URL.search(k.text):
                        continue  # 会議録へのリンクは質問項目の見出しの下に1つだけ表示する
                    segs = k.text.split("　")
                    if all(s in self.F.words for s in segs):
                        for s in segs:
                            if "分野" in s and not label:
                                label = s
                            else:
                                marks.append(self.F.mark(s))
                        continue
                    t = self.K.line(k.text)
                    if t:
                        notes.append(f'<p class="ln-pathnote">{gamen.inline(t, self.F)}</p>')
            row = (f'<div class="f"><span class="fl">{E(label)}</span>{path}{"".join(marks)}</div>' + "".join(notes))
            out.append((row, setsumei, it, name, shu))
        return out

    # ---- 論点 ----

    def rei_sids(self, R):
        """例の質問の、論点に関する部分の発言の sid。"""
        if not self.T.rei:
            return set()
        s = R.sec("gikai")
        sids = set()
        if s is None:
            return sids
        for key, g in s.groups.items():
            if not key:
                continue
            for it in g.items:
                for m in re.finditer(r"sid=([0-9_]+)", it.all_text()):
                    sids.add(m.group(1))
        frm = self.T.rei["frm"]
        return {x for x in sids if x.startswith(frm[:20])}

    def toben(self, R):
        """これまでの答弁：応答に「これまでの説明と答弁」があれば、そのうち議会での答弁。無ければ、議会での質問と答弁の
        部分のうち議会での答弁。どちらも新しい順で、例の質問の部分を除く。→ [(前に添える字, Item)]"""
        rei = self.rei_sids(R)

        def is_rei(it):
            return any(m.group(1) in rei for m in re.finditer(r"sid=([0-9_]+)", it.all_text()))

        def is_toben_kubun(it):
            for k in it.kids:
                m = self.jiki_kubun.match(k.text)
                if m and m.group(2) == self.kubun:
                    return True
            return False

        out = []
        s = R.sec("setsumei")
        if s is not None:
            for it in s.groups[""].items:
                if is_toben_kubun(it) and not is_rei(it):
                    out.append((None, it))
            return out
        s = R.sec("gikai")
        if s is None:
            return out
        g0 = s.groups[""]
        bubun_re = re.compile("^" + gamen.tmpl_re(self.D.teikei["mcp-issue-bubun"]) + "$")
        for q in g0.items:
            if self.T.rei and any(self.T.rei["frm"] in k.text for k in q.kids):
                continue
            bub = [c for c in q.kids if bubun_re.match(c.text)][0]
            g = s.groups[q.text + "　" + bub.text]
            for it in g.items:
                if any(self.toben_gyo.match(k.text) for k in it.kids) and not is_rei(it):
                    out.append((q.text, it))
        return out

    def kensu(self, n, m, hajime=False):
        K = self.D.K
        if m >= n:
            return K.bun("gamen-t-kensu-zen", n=n)
        return K.bun("gamen-t-kensu-hajime", n=n, m=m) if hajime else K.bun("gamen-t-kensu", n=n, m=m)

    @staticmethod
    def h4(title, cnt):
        return f'<h4>{E(title)}<span class="ln-cnt">{E(cnt)}</span></h4>'

    def yomi_go(self, yomi):
        D = self.D
        if yomi == "一致":
            return D.taio["質問と事項の対応の表 yomi が「一致」"]
        if yomi == "1回だけ":
            return D.taio["質問と事項の対応の表 yomi が「1回だけ」"]
        return D.K.bun("gamen-t-hito")

    def yoten(self, iid, yomi, P, hiraku=False):
        D = self.D
        K = D.K
        R = self.ronten(iid)
        name = R.name()
        body = []
        # 町の資料の記述（資料ごとの見出しがある応答は、先頭の資料から表示し、資料の名前を添える）
        s = R.sec("shiryo")
        n_s = 0
        if s is not None:
            flat = [(head, it) for head, g in s.groups.items() for it in g.items]
            n_s = len(flat)
            mi = any(head for head, _ in flat)
            m = min(KEN["shiryo"], len(flat))
            body.append(self.h4(re.sub(r"（\d+件）$", "", R.heads[s.name]), self.kensu(len(flat), m, hajime=mi)))
            last = None
            for head, it in flat[:m]:
                if mi and head != last:
                    body.append(f'<p class="ln-pq"><span class="namae">{E(R.K.kagi.sub("", head))}</span></p>')
                last = head
                body.append(self.KJ.html(it))
        # 議会での答弁（新しい順。同じ質問の、続いた部分をまとめ、まとめた部分から先に表示する文を選ぶ）
        tb = self.toben(R)
        if tb:
            m = min(KEN["toben"], len(tb))
            t = K.bun("gamen-t-toben-rei") if self.T.rei else K.bun("gamen-t-toben")
            body.append(self.h4(t, self.kensu(len(tb), m)))
            grp = []
            for q, it in tb[:m]:
                if grp and grp[-1][0] == q:
                    grp[-1][1].append(it)
                else:
                    grp.append((q, [it]))
            H = gamen_yoten.Hyoji(D, iid, self.KJ, files=self.files)
            for q, its in grp:
                if q is None:
                    # これまでの説明と答弁（人が内容を確認した記述）の答弁は、記述のまま表示する（すでに1か所ずつの記述のため）
                    body.append("".join(self.KJ.html(it) for it in its))
                    continue
                parts = q.split("　")
                body.append('<p class="ln-pq">' + "".join(
                    f'<span class="ln-kind">{E(x)}</span>' if i == 1 else f'<span class="namae">{E(x)}</span>'
                    for i, x in enumerate(parts)) + "</p>")
                body.append(H.toben_body(its, self.q_title(q)))
            self.hyoji.append((iid, H))
        # 今後検討・決定するとされていること
        s = R.sec("kongo")
        if s is not None:
            items = s.groups[""].items
            body.append(self.h4(R.heads[s.name], K.bun("gamen-kazu", n=len(items))))
            body.append("".join(self.KJ.html(i) for i in items))
            body.append(gamen.p_html(s.groups[""].post, self.F))
        # 予算の事業
        s = R.sec("yosan")
        n_y = 0
        if s is not None:
            flat = [(head, it) for head, g in s.groups.items() for it in g.items]
            n_y = len(flat)
            m = min(KEN["yosan"], len(flat))
            body.append(self.h4(R.heads[s.name], self.kensu(len(flat), m, hajime=True)))
            last = None
            Y = gamen.Yosan(D, self.F, iid)
            for head, it in flat[:m]:
                if head != last:
                    body.append(f'<p class="ln-pq"><span>{E(head)}</span></p>')
                    last = head
                body.append(Y.html(it))
        nai = R.nai_items(P, suji=False, toben=bool(tb))
        if nai:
            riyu = K.bun("nosete-inai-riyu") if any(k == "sagyo" for _, _, k in nai) else K.bun("gamen-nai-riyu-yonda")
            body.append(f'<div class="ln-calm"><h5>{E(K.bun("midashi-nosete-inai"))}</h5><ul>'
                        + "".join(f"<li>{E(lb)}：{r}</li>" for lb, r, _ in nai) + f"</ul><p>{E(riyu)}</p></div>")
        if iid in self.files:
            body.append(f'<p class="ln-all"><a href="{E(self.files[iid])}">{E(K.bun("gamen-t-zenbu"))}</a></p>')
        tani = K.bun("gamen-tani-ken")
        ns = [(K.bun("gamen-t-n-shiryo"), n_s), (K.bun("gamen-t-n-toben"), len(tb)),
              (gamen.base_name(K.bun("mcp-midashi-issue-yosan")), n_y)]
        nsh = '<ul class="ln-ns">' + "".join(
            f'<li class="ln-n{" zero" if v == 0 else ""}">{E(lb)} <b>{v}</b>{E(tani)}</li>' for lb, v in ns) + "</ul>"
        op = " open" if hiraku else ""
        h = (f'<details class="ln-rt" data-ronten="{E(iid)}"{op}><summary><span class="rn"><span class="namae">{E(name)}</span>{self.F.mark(self.yomi_go(yomi))}'
             f'</span>{gamen.mini_crumb(self.bas, iid, K, self.F)}{nsh}</summary><div class="rb">{"".join(body)}</div></details>')
        hani = []
        if R.sec("gikai"):
            for p in R.sec("gikai").groups[""].post:
                if any(r.match(p) for r in self.hani_re):
                    hani.append(p)
        return h, hani

    # ---- ページ ----

    def html(self):
        D, T = self.D, self.T
        K = D.K
        P = gamen.Page(D, None, self.files)
        giin = K.bun("shitsumon-giin", shimei=T.giin)
        kaigi = rei_kaigi(D, T) if T.rei else T.kaigi
        dai = K.bun("gamen-t-dai", kaigi=kaigi)
        yomanai = D.teikei["mcp-ronten-bunya-yomanai"]
        cards, toc = [], []
        tiles = [(K.bun("gamen-t-tile-dai"), len(T.dais), "", dai, None, None)]
        for d in T.dais:
            n, dtitle = d.n, d.title
            sid = f"q{n}"
            bl = self.bunya_rows(d)
            url = next((gamen.URL.search(k.text).group(0) for _, _, it, _, _ in bl if it is not None
                        for k in it.kids if gamen.URL.search(k.text)), None)
            link = gamen.a_ext(url, E(K.bun("bunya-link"))) if url else ""
            dn = K.bun("gamen-t-dai-n", n=n)
            toc.append(f'<li><a href="#{sid}">{E(dn)}　<span class="namae">「{E(dtitle)}」</span></a></li>')
            shu = [name for (_, _, _, name, s) in bl if s] or [x[3] for x in bl[:1]]
            tiles.append((K.bun("gamen-t-tile-n", n=n), len(d.ronten), K.bun("gamen-tani-ken"), "・".join(shu), sid,
                          K.bun("gamen-t-tile-go", n=n)))
            yoshi = (f'<p class="meta"><span>{E(K.bun("gamen-t-yoshi"))}：</span><span class="inyo">{E(d.yoshi)}</span></p>'
                     if d.yoshi else "")
            fields = (f'<div class="fields" aria-label="{E(K.bun("gamen-t-bunya"))}">{"".join(r for r, _, _, _, _ in bl)}</div>'
                      if bl else "")
            head = (f'<header><div class="ln-qno" aria-hidden="true"><span class="l">{E(K.bun("gamen-t-qno"))}</span>'
                    f'<span class="n">{E(n)}</span></div><div><h2 id="{sid}-h"><span class="ln-sr">{E(dn)}　</span>'
                    f'<span class="namae">「{E(dtitle)}」</span></h2>{yoshi}<p class="meta"><span>{E(giin)}</span>{link}</p></div>{fields}</header>')
            qb = [f'<h3>{E(K.bun("gamen-t-ronten"))}<span class="ln-cnt">{E(K.bun("gamen-kazu", n=len(d.ronten)))}</span></h3>']
            hani_all = []
            if not d.ronten:
                t = K.bun("gamen-t-ronten-nashi")
                ym = [name for _, setsumei, _, name, _ in bl if setsumei == yomanai]
                if ym:
                    t += K.bun("gamen-t-ronten-nashi-riyu", bunya="、".join(ym))
                qb.append(f'<div class="ln-calm"><p class="ln-calmp">{E(t)}</p></div>')
            for j, (iid, yomi) in enumerate(d.ronten):
                y, hani = self.yoten(iid, yomi, P, j < OPEN_RONTEN)
                qb.append(y)
                for x in hani:
                    if x not in hani_all:
                        hani_all.append(x)
            if hani_all:
                qb.append(f'<details class="ln-more"><summary>{E(K.bun("gamen-gikai-hani"))}</summary>'
                          + gamen.p_html(hani_all, self.F) + "</details>")
            cards.append(f'<article class="ln-qcard" id="{sid}" aria-labelledby="{sid}-h">{head}'
                         f'<div class="qb">{"".join(qb)}</div></article>')
        allt = "".join(cards)
        marks = [w for w in self.F.words if w in allt and "主な分野" not in w and "関係する分野" not in w]
        about_t = K.bun("gamen-t-about-rei") if T.rei else K.bun("gamen-t-about")
        about = (f'<details class="ln-about"><summary>{E(K.bun("gamen-about"))}</summary><div class="in"><p>{E(about_t)}</p>'
                 f'<p>{E(K.bun("gamen-t-about-yo"))}</p>'
                 f'<div class="ln-legend">{"".join(self.F.mark(w) for w in marks)}</div>'
                 f'<p>{E(K.bun("gamen-kazu-setsumei"))}</p></div></details>')
        mokuji = K.bun("gamen-t-mokuji")
        body = (gamen.tiles(tiles, K.bun("gamen-t-tiles-aria"))
                + f'<nav class="ln-toc" aria-label="{E(mokuji)}">{E(mokuji)}<ol>{"".join(toc)}</ol></nav>'
                + about + gamen.tools(K) + f'<p class="ln-printnote">{E(K.bun("gamen-t-print"))}</p>'
                + f'<p class="ln-printonly">{E(K.bun("gamen-t-insatsu"))}</p>' + allt + mr.fb_html(D))
        crumb = (f'<nav class="ln-crumb" aria-label="{E(K.bun("gamen-crumb-aria"))}"><ol><li><span>{E(K.bun("gamen-t-crumb"))}</span></li>'
                 f'<li><span>{E(dai)}</span></li><li><span class="cur" aria-current="page">{E(giin)}</span></li></ol></nav>')
        lead = K.bun("gamen-t-lead-rei") if T.rei else K.bun("gamen-t-lead", kaigi=kaigi)
        return gamen.page(K, K.bun("gamen-t-title"), K.bun("gamen-area-tsukoku"), E(dai + "　" + giin), body,
                          current=self.file_name, lead=E(lead), crumb=crumb, inline_css=True)


def rei_kaigi(D, T):
    """例の会議の名前（gamen-t-dai の {kaigi}）。例の文（gamen-t-lead-rei）の頭の、「の一般質問」の前の字。"""
    t = D.K.bun("gamen-t-lead-rei")
    a, z = D.K.bun("gamen-t-dai", kaigi="\0").split("\0")
    i = t.find(z)
    if i <= 0:
        raise SystemExit("止めた：gamen-t-lead-rei の文から、例の会議の名前が読めない")
    return t[:i]
