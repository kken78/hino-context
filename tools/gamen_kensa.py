"""論点ノートの画面の検査（docs/design.md 4節の「論点ノートの画面」の「検査」）。tools/kensa.py から呼ぶ。

  python3 -B tools/gamen_kensa.py [--dir build/gamen]

build/gamen/ の全部のページ（論点のページ、質問項目のページ、目次、論点を探す）で、次を行う。1つでも合わなければ、
件数と該当を示して終了コード 1。
  1. 画面の言葉に、docs/design.md 2節の使わない言葉が無い（引用と名前を除く。tools/build_note.py の kotoba_problems）
  2. 論点のページの、引用・会議録の行・リンクの先・額が、MCP の応答の同じ論点の文と同じ集まり
  3. 先に表示する文（p.ln-yq）を「…」で分けた字が、どれも、同じ質問のカードの掲載している部分の字の中にそのままある
  4. ページの中とページの間のリンクが切れていない（# の先の id と、ページのファイル）。読むファイル（link の href、script の src、
     form の action）と、論点を探すが読む本文の検索用のデータも、実在する
  5. 作業の途中の言葉（試作、仮、TODO、未実装、ダミー、/tmp/、/home/）が、ページの文と属性の文と、画面の定型文（gamen- と
     sagasu- の行）に無い（引用と名前と、MCP の応答の文にそのままある字のかたまりを除く。資料の名前の「（仮称）」は除く）。
     /tmp/ と /home/ は、スクリプト・CSS・別のファイルの字（base64 の字の並びを除く）でも探す
  6. どのページにも、題の下の断り（gamen-hikoshiki）と、論点ノートについてのページ（about.html）へのリンクがある
  7. どのページにも、head に検索エンジンに表示させない設定（gamen.ROBOTS）がある。hino-portal の共通の部品（portal-shared の印、
     hino-portal の URL のうちフッターの gamen-foot-portal-url 以外のもの、portal- の名前）が、どのページにも無い
フッターも、ほかの部分と同じに検査する（docs/design.md 4節。2026-12-01）。
論点のページの「掲載している部分をすべて表示」の中身は、論点ごとの別のファイル（zen/ronten-<ID>.js）から読み、ページの中に
戻した形で 1〜4 を行う（中身のファイルが無い、番号が合わない、使うページの無いファイルがある、も止める）。
"""
import collections
import glob
import html
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_note as bn  # noqa: E402
import gamen  # noqa: E402
from gamen import E  # noqa: E402

URL = re.compile(r"https?://[^\s　<>\"]+")
# 作業の途中の言葉（docs/design.md 4節の「論点ノートの画面」。2026-12-01）。資料の名前の「（仮称）」は除く
SAGYO = re.compile(r"試作|TODO|未実装|ダミー|/tmp/|/home/|仮(?!称)")
PATH = re.compile(r"/tmp/|/home/")
B64 = re.compile(r"[A-Za-z0-9+/=]{80,}")
ATTR = re.compile(r'\s(?:aria-label|title|alt|placeholder)="([^"]*)"')


def norm(t, kakko=True):
    t = html.unescape(re.sub(r"<br\s*/?>", "", t))
    t = re.sub(r"<[^>]+>", "", t)
    t = re.sub(r"\s+", "", t)
    return t.strip("「」") if kakko else t


def strip_span(t, cls):
    """class に cls がある span・a の中身を消す（入れ子の同じタグも数える）。"""
    out, i = [], 0
    pat = re.compile(r'<(span|a)\b[^>]*class="[^"]*\b' + cls + r'\b[^"]*"[^>]*>')
    while True:
        m = pat.search(t, i)
        if not m:
            out.append(t[i:])
            break
        out.append(t[i:m.start()])
        tag, depth, j = m.group(1), 1, m.end()
        op = re.compile(r"<" + tag + r"\b")
        while depth:
            o = op.search(t, j)
            c = t.find("</" + tag + ">", j)
            if c < 0:
                raise SystemExit("止めた：閉じていないタグ")
            if o and o.start() < c:
                depth += 1
                j = o.end()
            else:
                depth -= 1
                j = c + len(tag) + 3
        i = j
    return "".join(out)


def body(h):
    return re.sub(r"<style>.*?</style>|<script>.*?</script>", "", h, flags=re.S)


def waku(h, K):
    """検索エンジンの設定と、hino-portal の共通の部品が無いこと（docs/design.md 4節の「ページの枠」「検索エンジン」）。→ 問題の並び"""
    out = []
    head = h[:h.find("</head>")] if "</head>" in h else ""
    if head.count(gamen.ROBOTS) != 1:
        out.append(f"head に {gamen.ROBOTS} が1つでない（{head.count(gamen.ROBOTS)}）")
    if "portal-shared" in h or re.search(r"\bportal-[a-z]", h):
        out.append("hino-portal の共通の部品の名前（portal-…）がある")
    portal = K.bun("gamen-foot-portal-url")
    for u in re.findall(r'https?://[^"\s<>]*hino-portal[^"\s<>]*', h):
        if html.unescape(u) != portal:
            out.append(f"hino-portal の URL がある：{u}")
    return out


def kotoba(h, ng, ok, resp=""):
    """使わない言葉。resp（そのページのもとの MCP の応答の文）にそのままある字のかたまりは除く（応答の文は、tools/build_mcp.py が
    資料からの字を見分けて、同じ検査を通している）。"""
    h = body(h)
    if resp:
        h = re.sub(r">([^<>]+)<", lambda m: "><" if html.unescape(m.group(1)).strip() and html.unescape(m.group(1)).strip() in resp
                   else m.group(0), h)
    h = re.sub(r"<blockquote>.*?</blockquote>", "", h, flags=re.S)
    h = strip_span(h, "inyo")
    h = strip_span(h, "namae")
    return bn.kotoba_problems(h, ng, ok)


def sagyo(h, resp="", ato=""):
    """作業の途中の言葉 → [(言葉, 前後の字)]。ページの文（題を含む）と属性の文を見る。引用（blockquote、inyo）と名前（namae）と、
    resp（そのページのもとの MCP の応答の文）にそのままある字のかたまりは除く。resp には、mcp-atama の文を入れずに渡す。
    <title> は、ページの名前（論点の名前など）を除き、後ろの ato（gamen-title-ato の字）だけを見る。"""
    h = body(h)
    if ato:
        h = re.sub(r"<title>(.*?)</title>", lambda m: "<title>" + (E(ato) if m.group(1).endswith("｜" + E(ato)) else m.group(1))
                   + "</title>", h, flags=re.S)
    attrs = [html.unescape(x) for x in ATTR.findall(h)]
    if resp:
        h = re.sub(r">([^<>]+)<", lambda m: "><" if html.unescape(m.group(1)).strip() and html.unescape(m.group(1)).strip() in resp
                   else m.group(0), h)
    h = re.sub(r"<blockquote>.*?</blockquote>", "", h, flags=re.S)
    h = strip_span(h, "inyo")
    h = strip_span(h, "namae")
    t = text_lines(h) + "\n" + "\n".join(attrs)
    return [(m.group(0), t[max(0, m.start() - 20):m.end() + 20].replace("\n", " ")) for m in SAGYO.finditer(t)]


def path_moji(t):
    """スクリプト・CSS・別のファイルの字の中の、作業の場所のパス（base64 の字の並びは除く）→ [前後の字]。"""
    t = B64.sub("", t)
    return [t[max(0, m.start() - 20):m.end() + 20].replace("\n", " ") for m in PATH.finditer(t)]


def hikoshiki(name, h, K):
    """題の下の断りと、論点ノートについてのページへのリンクがあるか。→ 足りないものの並び。"""
    b = body(h)
    out = []
    if E(K.bun("gamen-hikoshiki")) not in b:
        out.append("題の下の断りが無い")
    if name != gamen.ABOUT and not re.search(r'<a [^>]*href="' + re.escape(gamen.ABOUT) + r'(?:#[^"]*)?"', b):
        out.append(f"{gamen.ABOUT} へのリンクが無い")
    return out


# ---- MCP の応答の文から ----

def resp_quotes(text, uchiwake):
    """応答の文の引用（「- 「…」」の行と、「- ラベル：「…」」の行と、予算の事業の内訳の行）。"""
    out = collections.Counter()
    L = text.split("\n")
    j = 0
    while j < len(L):
        s = L[j].strip()
        if s == "- " + uchiwake:
            ind = len(L[j]) - len(L[j].lstrip(" "))
            k = j + 1
            while k < len(L) and L[k].startswith(" " * (ind + 2)) and L[k].strip().startswith("- "):
                out[norm(L[k].strip()[2:])] += 1
                k += 1
            j = k
            continue
        m = re.match(r"^- (?:[^「」：]{1,20}：)?「", s)
        if m:
            t = s[m.end() - 1:]
            k = j + 1
            while k < len(L) and L[k].startswith("  ") and not L[k].strip().startswith("- "):
                t += L[k].strip()
                k += 1
            if t.endswith("」"):
                out[norm(t)] += 1
            j = k
            continue
        j += 1
    return out


def resp_soto(text):
    """応答の文から、引用の行（「- 「…」」とその続きの行）を除いたもの（引用の中の URL は、リンクにしないため）。"""
    out, L, j = [], text.split("\n"), 0
    while j < len(L):
        s = L[j].strip()
        if re.match(r"^- (?:[^「」：]{1,20}：)?「", s):
            t = s
            k = j + 1
            while k < len(L) and L[k].startswith("  ") and not L[k].strip().startswith("- "):
                t += L[k].strip()
                k += 1
            if t.endswith("」"):
                j = k
                continue
        out.append(L[j])
        j += 1
    return "\n".join(out)


def page_quotes(h):
    h = re.sub(r'<p class="ln-yq">.*?</p>', "", h, flags=re.S)
    out = collections.Counter()
    for m in re.finditer(r"<blockquote>(.*?)</blockquote>", h, re.S):
        out[norm(m.group(1))] += 1
    for m in re.finditer(r'<span class="inyo">(.*?)</span>', h, re.S):
        out[norm(m.group(1))] += 1
    return out


def text_lines(h):
    t = html.unescape(re.sub(r"<[^>]+>", "\n", h))
    return "\n".join(x.strip() for x in t.split("\n") if x.strip())


def shogo(G, iid, h, kaigi_re, gaku_re):
    """論点のページと、MCP の応答（issue の続きの全部）の、引用・会議録の行・リンクの先・額の集まりを比較する。→ 違いの並び"""
    resp = "\n".join(G.pages("issue", f"issue={iid}"))
    # ページの枠のフッター（作った版と日野町データポータルへのリンク）は、応答の中身ではないので比較しない（ほかの検査は行う）
    b = re.sub(r'<footer class="ln-foot">.*?</footer>', "", body(h), flags=re.S)
    out = []
    pq, rq = set(page_quotes(b)), set(resp_quotes(resp, G.teikei["yosan-uchiwake"]))
    if pq != rq:
        out.append(f"引用：ページだけ {sorted(pq - rq)[:2]}、応答だけ {sorted(rq - pq)[:2]}")
    pu = {html.unescape(u) for u in re.findall(r'<a [^>]*href="(https?://[^"]+)"', b)}
    ru = set(URL.findall(resp_soto(resp)))
    if pu != ru:
        out.append(f"リンクの先：ページだけ {sorted(pu - ru)[:2]}、応答だけ {sorted(ru - pu)[:2]}")
    tb = text_lines(b)
    for lbl, rx in (("会議録の行", kaigi_re), ("額", gaku_re)):
        x, y = set(rx.findall(tb)), set(rx.findall(resp))
        if x != y:
            out.append(f"{lbl}：ページだけ {sorted(x - y)[:2]}、応答だけ {sorted(y - x)[:2]}")
    return out


def yoten(h):
    """先に表示する文が、同じ質問のカード（か、質問項目のページの答弁のまとまり）の掲載している部分にそのままあるか。"""
    out = []
    n = 0
    for m in re.finditer(r'<(article class="ln-qa"|div class="ln-ytb")>(.*?)(?=<article class="ln-qa"|<div class="ln-ytb"|</section>|</details></div></details>|$)', h, re.S):
        blk = m.group(2)
        zen = "".join(norm(x, False) for x in re.findall(r"<blockquote>(.*?)</blockquote>", blk, re.S))
        for q in re.findall(r'<p class="ln-yq"><span class="inyo">(.*?)</span></p>', blk, re.S):
            for part in norm(q, False).split("…"):
                if not part:
                    continue
                n += 1
                if part not in zen:
                    out.append(part[:40])
    return n, out


def links(d, names, ids_of):
    """→ (ページの中のリンクの数, ページの間のリンクの数, 読むファイルの数, 切れているものの並び)。
    a の href のほか、link の href、script の src、form の action も見る（ファイルが build/gamen/ に実在するか）。"""
    bad = []
    n_in = n_page = n_file = 0
    for name in names:
        with open(os.path.join(d, name), encoding="utf-8") as f:
            h = re.sub(r"<script>.*?</script>", "", f.read(), flags=re.S)
        for m in re.finditer(r'<(?:link [^>]*href|script [^>]*src|form [^>]*action)="([^"]+)"', h):
            u = html.unescape(m.group(1))
            if u.startswith(("http://", "https://")):
                continue
            n_file += 1
            if not os.path.isfile(os.path.join(d, u.partition("?")[0].partition("#")[0])):
                bad.append((name, u))
        for m in re.finditer(r'<a [^>]*href="([^"]+)"', h):
            u = html.unescape(m.group(1))
            if u.startswith(("http://", "https://")):
                continue
            f_, _, frag = u.partition("#")
            f_ = f_.partition("?")[0]
            if not f_:
                n_in += 1
                if frag and frag != "top" and frag not in ids_of(name):
                    bad.append((name, u))
                continue
            n_page += 1
            if f_ not in names:
                bad.append((name, u))
            elif frag and f_ != gamen.SAGASU and frag not in ids_of(f_):
                bad.append((name, u))
    return n_in, n_page, n_file, bad


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=os.path.join(gamen.REPO, "build", "gamen"))
    a = ap.parse_args(argv)
    d = a.dir
    t0 = time.time()
    names = sorted(os.path.basename(p) for p in glob.glob(os.path.join(d, "*.html")))
    if not any(n.startswith("ronten-") for n in names):
        print(f"止めた：{d} に論点のページが無い（先に tools/build_gamen.py を動かす）")
        return 1
    G = gamen.Data()
    T = G.teikei
    kaigi_re = re.compile("(?:" + gamen.tmpl_re(T["kaigiroku-toben"]) + "|" + gamen.tmpl_re(T["kaigiroku-giin"]) + ")")
    kaigi_re = re.compile(re.escape(T["kaigiroku-toben"].split("{hi}")[0]) + r"\d{4}年\d+月\d+日　[^\n<]+?(?:"
                          + re.escape(T["kaigiroku-toben"].split("{shimei}")[1]) + "|"
                          + re.escape(T["kaigiroku-giin"].split("{shimei}")[1]) + ")")
    gaku_re = re.compile(r"[△\-]?[\d,]+千円")
    ng, ok = bn.read_kotoba()
    kagi = gamen.Kesu(G).kagi
    mondai = collections.defaultdict(list)
    cache = {}
    n_yo = n_zen = n_sagyo = n_robots = 0
    atama = T["mcp-atama"]
    # 画面の定型文（論点を探すのスクリプトが表示する文を含む）
    for k, v in sorted(T.items()):
        if k.startswith(("gamen-", "sagasu-")):
            for w in SAGYO.findall(v):
                mondai["作業の途中の言葉"].append(f"docs/design.md の {k}：{w}")
    # スクリプト・CSS・別のファイルの字のパス
    for p in sorted(glob.glob(os.path.join(d, "*.js")) + glob.glob(os.path.join(d, "*.css"))
                    + glob.glob(os.path.join(d, gamen.ZEN_DIR, "*.js"))):
        with open(p, encoding="utf-8") as f:
            for x in path_moji(f.read()):
                mondai["作業の途中の言葉"].append(f"{os.path.relpath(p, d)}：{x}")
    if gamen.SAGASU in names:
        import gamen_sagasu as gs
        if not os.path.isfile(os.path.join(d, gs.HONBUN_NAME)):
            mondai["リンク"].append(f"{gamen.SAGASU} が読む {gs.HONBUN_NAME} が無い")
    # 「掲載している部分をすべて表示」の中身（論点ごとの別のファイル）と、ページのスクリプト
    zdir = os.path.join(d, gamen.ZEN_DIR)
    zfiles = set(os.listdir(zdir)) if os.path.isdir(zdir) else set()
    zused = set()
    jp = os.path.join(d, gamen.JS_NAME)
    if not os.path.exists(jp) or open(jp, encoding="utf-8").read() != gamen.SCRIPT:
        mondai["スクリプト"].append(f"{gamen.JS_NAME} が無いか、tools/gamen.py の SCRIPT と違う")
    for name in names:
        with open(os.path.join(d, name), encoding="utf-8") as f:
            h = f.read()
        m = re.search(r'<body id="top" data-zen="([^"]+)"', h)
        if m:
            iid = html.unescape(m.group(1))
            zn = f"ronten-{iid}.js"
            try:
                if name != f"ronten-{iid}.html" or zn not in zfiles:
                    raise ValueError(f"中身のファイル {gamen.ZEN_DIR}/{zn} が無い")
                with open(os.path.join(zdir, zn), encoding="utf-8") as f:
                    zid, parts = gamen.zen_yomu(f.read())
                if zid != iid:
                    raise ValueError(f"中身のファイルの論点の ID が {zid}")
                h = gamen.zen_tenkai(h, parts)
                n_zen += len(parts)
                zused.add(zn)
            except ValueError as e:
                mondai["すべて表示の中身"].append(f"{name}：{e}")
        elif 'data-zen="' in h:
            mondai["すべて表示の中身"].append(f"{name}：data-zen の details があるが、body に論点の ID が無い")
        cache[name] = set(re.findall(r'\sid="([^"]+)"', h))
        resp = ""
        if name.startswith("ronten-"):
            resp = "\n".join(G.pages("issue", f"issue={name[len('ronten-'):-len('.html')]}"))
            resp += "\n" + kagi.sub("", resp)
        elif name.startswith("tsukoku-"):
            iids = set(re.findall(r'href="ronten-([^"]+)\.html"', h)) | set(re.findall(r'data-ronten="([^"]+)"', h))
            resp = "\n".join("\n".join(G.pages("issue", f"issue={i}")) for i in iids)
            resp += "\n".join(G.d["bun"][v] for k, v in G.d["outou"]["field"].items())
        for p in kotoba(h, ng, ok, resp):
            mondai["使わない言葉"].append(f"{name}：{p[1]}")
        for w, x in sagyo(h, resp.replace(atama, ""), T["gamen-title-ato"]):
            n_sagyo += 1
            mondai["作業の途中の言葉"].append(f"{name}：{w}　{x}")
        for x in path_moji(h):
            mondai["作業の途中の言葉"].append(f"{name}：{x}")
        for x in hikoshiki(name, h, G.K):
            mondai["非公式の表示"].append(f"{name}：{x}")
        wk = waku(h, G.K)
        n_robots += not any(x.startswith("head に") for x in wk)
        for x in wk:
            mondai["ページの枠"].append(f"{name}：{x}")
        if name.startswith("ronten-"):
            iid = name[len("ronten-"):-len(".html")]
            for x in shogo(G, iid, h, kaigi_re, gaku_re):
                mondai["応答との比較"].append(f"{name}：{x}")
        if name.startswith(("ronten-", "tsukoku-")):
            n, bad = yoten(h)
            n_yo += n
            for x in bad:
                mondai["先に表示する文"].append(f"{name}：{x}")
    for zn in sorted(zfiles - zused):
        mondai["すべて表示の中身"].append(f"{gamen.ZEN_DIR}/{zn}：使うページが無い")
    n_in, n_page, n_file, bad = links(d, set(names), lambda n: cache[n])
    for x in bad:
        mondai["リンク"].append(f"{x[0]} → {x[1]}")
    print(f"ページ {len(names)}（検索エンジンに表示させない設定のあるページ {n_robots}）、すべて表示の中身 {len(zused)} ファイル・{n_zen} か所、先に表示する文の部分 {n_yo}、"
          f"ページの中のリンク {n_in}、ページの間のリンク {n_page}、読むファイル {n_file}、"
          f"時間 {time.time() - t0:.1f}秒")
    if mondai:
        for k, v in mondai.items():
            print(f"止めた：{k} {len(v)}件")
            for x in v[:10]:
                print("  ", x)
        return 1
    print("論点ノートの画面の検査は全部通った")
    return 0


if __name__ == "__main__":
    sys.exit(main())
