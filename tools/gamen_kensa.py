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
  6. どのページにも、非公式の表示がある（論点のページは断りの1行 gamen-hikoshiki-ronten、トップページだけ補足の1行 gamen-hikoshiki、
     どのページもフッターの gamen-foot-sakusei。使い方 about.html へのリンクが、上の帯にある）
  7. どのページにも、head に検索エンジンに表示させない設定（gamen.ROBOTS）がある。hino-portal の共通の部品（portal-shared の印、
     hino-portal の URL のうちフッターの gamen-foot-portal-url 以外のもの、portal- の名前）が、どのページにも無い
  8. 公開する画面に、質問項目のページ（tsukoku-*.html）と、それへのリンクが無い
  9. 全部のファイル（html、js、css、json と、zen/ の中身を展開したもの）に、読めない字（SCHEMA.md 7.13。私用領域の文字、
     置き換えの文字 U+FFFD、制御文字（改行・タブ・復帰を除く）など。範囲は tools/shogo.py の YOMENAI_HANI）が無い。
     MCP の応答から来た字も例外にしない（2026-12-01）
 11. 共通の枠（docs/design.md 4節）：どのページにも上の帯の検索の欄（sagasu.html への form、label、欄の中の薄い字）がある。論点の
     ページと論点を探すと使い方のページには左のメニュー（ln-side）があり、トップページには無い。ページの中の目次の行（ln-toc）が無い
 12. 初めから見えている説明の段落（閉じた開け閉めの中、引用、名前、もとの資料の行を除く）が、どれも 200字を超えない
 13. 使い方のページ（docs/design.md 4節の「使い方」。2026-12-02）：題と上の帯の字、前半の節、後半の節（初めはたたむ）、画像と
     ichi.json と表 docs/gamen-tsukai.tsv の一致、番号の印の数と位置、説明の中の「」の字が撮った画面にあること、トップページの1行
 10. どの論点のページにも、トップページから検索か分野の表示でたどり着ける（トップページに検索の欄があり、論点を探すの
     データに全部の論点のページがあり、分野に分類されている論点は、その分野と基本施策の表示のデータに入っている）
 14. 分野の表示の基本施策の中の順（docs/design.md 4節の「基本施策の中の順」。2026-12-03）：論点を探すのデータから、表示の並び
     （kihon_narabi。型の JavaScript と同じ決まり）を作り、基本施策そのものの論点が最初、計画の見出しがグループより前（論点の多い
     計画が先、同じ数なら計画の名前の順）、そのほかが最後であること。基本施策そのものの論点の印（データの j）が、その基本施策の
     名前と同じ名前で、置いた基本施策がそこだけの論点に付き、事項の表の順に並ぶこと（ID の字では見ない。2026-12-13）。並べ替えの前と後で、基本施策ごとの論点の集まりが
     同じであること。ブラウザでの表示が kihon_narabi と同じかは、tools/gamen_browser.py が見る
 15. 論点のページの左のメニューの「同じグループの論点」の欄（docs/design.md 4節の論点のページの5。2026-12-03）：見出しのリンクの
     # の b・k・g が指す、分野の表示の見出し（kihon_narabi の見出しで、gamen.bloc_g が g と同じもの）があり、その中にそのページの
     論点があり、欄の中の論点の並びがその見出しの中の並びと同じ。欄の無いページは、論点が基本施策そのものの論点か、どの分野にも
     分類していない論点であること
 16. 論点のページの印刷（docs/design.md 4節の「論点のページの印刷」。2026-12-03）：ボタンと窓があり、窓の字と各ページの上と下の欄の
     字が言葉の表の文から作ったもの。印刷する領域の行が、そのページの中身のある領域と同じ並びで、名前が見出しの字と同じ。「一般質問
     だけ」の行は、一般質問と議案への質疑の両方があるページだけ。印刷だけの経過の表の一般質問の行の数と、議案への質疑の質問の数の和が、
     質問のカードの数と同じ
 17. 分野の表示の印刷（docs/design.md 4節の「分野の表示の印刷」。2026-12-03）：sagasu.html と sagasu-hitotsu.html の件数の行に
     リンク、窓（2つの範囲の行）、印刷だけの欄があり、窓の字と各ページの上と下の欄の字と、スクリプトが使う言葉の字が言葉の表の文と
     同じ。窓の CSS と、上と下の欄の規則を作る関数が、論点のページと同じもの。印刷の中身の行の数と並びは、tools/gamen_browser.py が見る
 18. テーマでの位置（docs/design.md 4節の論点のページの6。2026-12-14）：theme と field の応答ごとに、全部の応答をつないで1つの
     応答として読んだ論点の位置と、応答ごとに分けて読んだ位置（tools/gamen.py の Ichi）が同じ（theme_ichi_kensa）
 19. 町の資料の一覧の行（docs/design.md 4節の論点のページの6。2026-12-14）：質問の数が0件の行に「議会で取り上げられた質問 0件」の
     字が無い（shiryo_zero_kensa）
 20. 計画の指標の表の段落（docs/design.md 4節の「計画の指標の表の段落」。2026-12-14）：前の形の字（「計画の指標の表です。」）が無い。
     指標の表組の見出しの1つめの欄が kisai-shihyo-ran-shihyo で、記述の中で表の形の表組より後ろにあり、記述の最後の指標の表組のすぐ後ろに
     gamen-shihyo-chui の開け閉めがある（shihyo_kensa）
フッターも、ほかの部分と同じに検査する（docs/design.md 4節。2026-12-01）。
--tsukoku DIR を指定すると、DIR の質問項目のページ（build/tsukoku/。公開する画面とは別の場所）にも、1・3・5・6・7・9 を行い、
論点のページへのリンクの先が、公開する画面にあることを確認する。
論点のページの「掲載している部分をすべて表示」の中身は、論点ごとの別のファイル（zen/ronten-<ID>.js）から読み、ページの中に
戻した形で 1〜4 を行う（中身のファイルが無い、番号が合わない、使うページの無いファイルがある、も止める）。
"""
import collections
import glob
import html
import json
import os
import re
import sys
import time
from urllib.parse import quote, unquote

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_note as bn  # noqa: E402
import gamen  # noqa: E402
from shogo import yomenai as yomenai_moji  # noqa: E402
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


def hen_moji(t):
    """読めない字（SCHEMA.md 7.13。docs/design.md 4節の「検査」。2026-12-01）→ [(文字の番号 U+XXXX, 前後の字)]"""
    return yomenai_moji(t)


def honbun_text(s):
    """sagasu-honbun.js の中身（gzip で縮めて base64 にしたもの）を展開した字。"""
    import base64
    import gzip
    k = s.index("window.HONBUN=")
    j = json.loads(s[k + len("window.HONBUN="):].rstrip().rstrip(";"))
    return gzip.decompress(base64.b64decode(j["z"])).decode("utf-8")


def sagasu_data(h):
    """論点を探すのページの中のデータ（const D=…）。"""
    k = h.find("const D=")
    if k < 0:
        raise ValueError("論点を探すのデータ（const D=）が無い")
    return json.JSONDecoder().raw_decode(h[k + len("const D="):])[0]


def todoku(names, index_h, D):
    """どの論点のページにも、入口から検索か分野の絞り込みでたどり着けるか。→ (問題の並び, 分野に分類されていない論点のページの数)"""
    out = []
    if not re.search(r'<(?:a [^>]*href|form [^>]*action)="' + re.escape(gamen.SAGASU) + r'[?#"]', index_h):
        out.append(f"トップページから {gamen.SAGASU} へのリンクが無い")
    if 'role="search"' not in index_h:
        out.append("トップページに検索の欄が無い")
    bunya = {}
    for hs in D["taikei"]:
        for b in hs["b"]:
            for code, _, gs in b["sec"]:
                bunya[(b["no"], code)] = {x[0] for _, xs in gs for x in xs}
    nashi = 0
    for n in sorted(names):
        if not n.startswith("ronten-"):
            continue
        i = n[len("ronten-"):-len(".html")]
        r = D["R"].get(i)
        if r is None or not r.get("pg"):
            out.append(f"{n}：論点を探すのデータに、ページのある論点として無い")
            continue
        if not r["p"]:
            nashi += 1
        for p in r["p"]:
            if i not in bunya.get((p[0], p[1]), ()):
                out.append(f"{n}：分野 {p[0]} の基本施策 {p[1]} の表示のデータに無い")
    return out, nashi


def kihon_narabi(D):
    """論点を探すのデータ → 分野の表示の、基本施策ごとの表示の並び（gamen.kihon_narabi）。"""
    R = D["R"]
    return gamen.kihon_narabi([b for hs in D["taikei"] for b in hs["b"]], lambda i: R[i].get("pg"), lambda i: R[i].get("k"))


def side_kensa(d, names, D, K):
    """論点のページの左のメニューの「同じグループの論点」の欄（上の 15）。→ (問題の並び, 数 dict)。"""
    from urllib.parse import unquote
    import gamen_ronten as mr
    N = kihon_narabi(D)
    R = D["R"]
    midashi = {E(K.bun("gamen-side-group")), E(K.bun("gamen-side-kihon"))}
    out = []
    c = collections.Counter()
    for n in sorted(names):
        if not n.startswith("ronten-"):
            continue
        i = n[len("ronten-"):-len(".html")]
        with open(os.path.join(d, n), encoding="utf-8") as f:
            h = f.read()
        m = re.search(r'<details class="ln-side"[^>]*>.*?<nav aria-label="' + re.escape(E(K.bun("gamen-mokuji-aria"))) + r'">(.*?)</nav>', h, re.S)
        side = m.group(1) if m else ""
        k = None
        for hm in re.finditer(r'<p class="ln-sideh">([^<]*)</p><a class="ln-sidel" href="sagasu\.html#([^"]+)">([^<]*)</a><div class="ln-sidein">(.*?)</div>(?=</div>)', side, re.S):
            if hm.group(1) in midashi:
                k = hm
                break
        if k is None:
            p0 = (R.get(i) or {}).get("p") or []
            if not p0:
                c["分類なし"] += 1
                continue
            bl = N.get((p0[0][0], gamen.kihon_code(p0[0][1])), {}).get("bloc", [])
            if any(t == "j" and i in v for t, _, v in bl):
                c["基本施策そのもの"] += 1
                continue
            out.append(f"{n}：左のメニューに「同じグループの論点」の欄が無い")
            continue
        q = dict(x.split("=", 1) for x in unquote(html.unescape(k.group(2))).split("&"))
        g = q.get("g", "")
        bl = N.get((q.get("b"), q.get("k")), {}).get("bloc", [])
        hit = [t for t in bl if gamen.bloc_g(t) == g[len(q.get("k", "")) + 1:] and g.startswith(q.get("k", "") + ".")]
        if not hit:
            out.append(f"{n}：左のメニューのリンクの先 {q} の見出しが、分野の表示に無い")
            continue
        t = hit[0]
        if i not in t[2]:
            out.append(f"{n}：左のメニューのリンクの先 {q} の見出しに、この論点が無い")
        # 欄の論点（いまの論点は aria-current）。12 を超えるときは、前後あわせて10の窓と、残り（並びの順）に分かれる（docs/design.md 4節）
        sid = [unquote(x) if x else i for x in re.findall(r'<li>(?:<a href="ronten-([^"]+)\.html">|<span aria-current="page">)', k.group(4))]
        exp = t[2]
        if len(exp) > mr.Ronten.SIDE_MAX:
            w = mr.Ronten.SIDE_MADO
            a_ = next((j for j in range(len(exp)) if exp[j:j + w] == sid[:w]), None)
            ok = a_ is not None and sid[w:] == [x for x in exp if x not in sid[:w]]
        else:
            ok = sid == exp
        if not ok or sid.count(i) != 1 or k.group(4).count('<span aria-current="page">') != 1:
            out.append(f"{n}：左のメニューの欄の論点の並びが、分野の表示の見出しの中と違う")
        c[{"g": "グループ", "k": "計画", "s": "そのほか"}[t[0]]] += 1
    return out, dict(c)


def narabi_kensa(D):
    """基本施策の中の順の検査（上の 14）。→ (問題の並び, 数 dict)。"""
    out = []
    N = kihon_narabi(D)
    R = D["R"]
    jun = list(R)
    mei = {}
    for hs in D["taikei"]:
        for b in hs["b"]:
            for c, label, _ in b["sec"]:
                if c not in gamen.SONOTA and label.startswith(f"({c})"):
                    mei[(b["no"], c)] = label[len(f"({c})"):]
    for (no, code), x in N.items():
        kinds = "".join(t[0] for t in x["bloc"])
        if not re.fullmatch(r"j?k*g*s?", kinds):
            out.append(f"{no} {code}：並びが、基本施策そのもの・計画・グループ・そのほかの順でない（{kinds}）")
        ks = [(len(v), n) for t, n, v in x["bloc"] if t == "k"]
        if ks != sorted(ks, key=lambda t: (-t[0], t[1])):
            out.append(f"{no} {code}：計画の見出しが、論点の多い順・名前の順でない（{ks}）")
        # 基本施策そのものの論点の印（データの j）は、基本施策の名前と同じ名前で、置いた基本施策がそこだけの論点（jiko.kihon_gyo と
        # jiko.kihon_gyo_oki の印）に付き、事項の表の順（R の並び）に並ぶ。ID の字では見ない（2026-12-13）
        js = [i for t, _, v in x["bloc"] if t == "j" for i in v]
        if code not in gamen.SONOTA:
            kmei = mei.get((no, code))
            want = [i for i in jun if i in x["ids"] and R[i].get("n") == kmei
                    and {(f, c) for f, c, *_ in R[i].get("p", []) if c not in gamen.SONOTA} == {(no, code)}]
            if js != want:
                out.append(f"{no} {code}：基本施策そのものの論点の印 {js} が、名前と置いた先から決まるもの {want} と違う")
        elif js:
            out.append(f"{no} {code}：基本施策を特定していない節に、基本施策そのものの論点の印がある（{js}）")
        shown = {i for _, _, v in x["bloc"] for i in v}
        if shown != set(x["ids"]):
            out.append(f"{no} {code}：並べ替えたあとの論点の集まりが、基本施策の論点と違う（{len(shown)} と {len(x['ids'])}）")
        for t, n, v in x["bloc"]:
            if t == "k" and any(R[i].get("k") != n for i in v):
                out.append(f"{no} {code}：計画の見出し「{n}」に、ほかの計画の論点がある")
    kazu = dict(
        jishin=sum(len(v) for x in N.values() for t, _, v in x["bloc"] if t == "j"),
        kei=sum(len(v) for x in N.values() for t, _, v in x["bloc"] if t == "k"),
        kei_basho=sum(1 for x in N.values() if any(t == "k" for t, _, _ in x["bloc"])),
        kei_midashi=sum(1 for x in N.values() for t, _, _ in x["bloc"] if t == "k"),
        sonota=sum(len(v) for x in N.values() for t, _, v in x["bloc"] if t == "s"),
        sonota_basho=sum(1 for x in N.values() if any(t == "s" for t, _, _ in x["bloc"])),
        kihon=sum(1 for x in N.values() if x["ids"]), nobe=sum(len(x["ids"]) for x in N.values()),
        # 見出しが基本施策の全体とそのほかだけで、そのほかを開いて出す基本施策（docs/design.md 4節。2026-12-13）
        ake=sum(1 for x in N.values() if [t for t, _, _ in x["bloc"]] == ["j", "s"]))
    return out, kazu


def kazu_kensa(names, index_h, D, K):
    """論点の数（docs/design.md 4節の「論点の数の数え方」）：入口の分野ごとの数、論点を探すのデータの分野ごとの数（ページのある
    論点）、分野の中の基本施策ごとの論点を重ねずに合わせた数が同じで、論点を探すのページのある論点の数が論点のページの数と同じか。
    → (問題の並び, 基本施策ごとの数の和が分野の数と違う分野の {分野: (和, 分野の数)})"""
    out, wa = [], {}
    pages = {n[len("ronten-"):-len(".html")] for n in names if n.startswith("ronten-")}
    pg = {i for i, r in D["R"].items() if r.get("pg")}
    if pg != pages:
        out.append(f"論点を探すのページのある論点 {len(pg)} と、論点のページ {len(pages)} が違う")
    t = K.bun("gamen-kazu", n="\0").split("\0")
    iriguchi = {}
    for m in re.finditer(r'href="' + re.escape(gamen.SAGASU) + r'#b=([^"]+)"[^>]*>.*?<span class="ln-hosoku">' + re.escape(E(t[0])) + r"(\d+)"
                         + re.escape(E(t[1])) + "</span>", index_h):
        iriguchi[unquote(html.unescape(m.group(1)))] = int(m.group(2))
    for hs in D["taikei"]:
        for b in hs["b"]:
            ids, kihon = set(), collections.defaultdict(set)
            for code, _, gsegs in b["sec"]:
                for _, xs in gsegs:
                    for x in xs:
                        if x[0] in pg:
                            ids.add(x[0])
                            kihon[gamen.kihon_code(code)].add(x[0])
            n = len(ids)
            if iriguchi.get(b["no"]) != n:
                out.append(f"分野 {b['no']}：入口 {iriguchi.get(b['no'])}、論点を探す {n}")
            if set().union(*kihon.values()) != ids:
                out.append(f"分野 {b['no']}：基本施策ごとの論点を合わせたものが、分野の論点と違う")
            w = sum(len(v) for v in kihon.values())
            if w != n:
                wa[b["no"]] = (w, n)
    if len(iriguchi) != sum(len(hs["b"]) for hs in D["taikei"]):
        out.append(f"入口の分野の数 {len(iriguchi)} が、総合計画の分野の数と違う")
    return out, wa


def hikoshiki(name, h, K):
    """非公式の表示（docs/design.md 4節の「共通の枠」の右の本文と、フッター）があるか。論点のページは断りの1行（gamen-hikoshiki-ronten）、
    トップページは補足の1行（gamen-hikoshiki）で、ほかのページにはその文が無いこと（2026-12-02）。上の帯の使い方のページへのリンク。
    どのページもフッターの gamen-foot-sakusei。→ 足りないものの並び。"""
    b = body(h)
    out = []
    notice = re.findall(r'<p class="ln-notice">(.*?)</p>', b, re.S)
    if name.startswith("ronten-"):
        if not any(x.startswith(E(K.bun("gamen-hikoshiki-ronten"))) for x in notice):
            out.append("題の下の断りの1行（gamen-hikoshiki-ronten）が無い")
    elif name == "index.html":
        if E(K.bun("gamen-hikoshiki")) not in notice:
            out.append("題の下の断りの1行（gamen-hikoshiki だけ）が無い")
    # トップページのほかの表示の題の下に、gamen-hikoshiki の文が無い（docs/design.md 4節。2026-12-02）
    if name != "index.html":
        honbun = re.sub(r'<footer class="ln-foot">.*?</footer>', "", b, flags=re.S)
        if E(K.bun("gamen-hikoshiki")) in honbun:
            out.append("トップページのほかの表示に、題の下の断りの1行（gamen-hikoshiki）がある")
    foot = re.search(r'<footer class="ln-foot">.*?</footer>', b, re.S)
    if not foot or E(K.bun("gamen-foot-sakusei")) not in foot.group(0):
        out.append("フッターの非公式の表示（gamen-foot-sakusei）が無い")
    t = re.search(r"<title>(.*?)</title>", h, re.S)
    if not t or not t.group(1).endswith("｜" + E(K.bun("gamen-title-ato"))):
        out.append("title の非公式の表示（gamen-title-ato）が無い")
    # 使い方（about.html）へのリンクは、どの幅でも上の帯（ln-babout）にあり、字は「使い方」（使い方のページ自身を除く。2026-12-02）
    a = r'(?:[^"#]*/)?' + re.escape(gamen.ABOUT) + r'">' + re.escape(E(K.bun("gamen-nav-tsukai"))) + "</a>"
    if name != gamen.ABOUT and not re.search(r'<a class="ln-babout" href="' + a, b):
        out.append(f"上の帯に {gamen.ABOUT} へのリンク（{K.bun('gamen-nav-tsukai')}）が無い")
    return out


SETSUMEI_DD = 80   # 説明の「項目｜内容」の内容の字の数の上限（docs/design.md 4節の「説明の書き方」。2026-12-01）
SETSUMEI_BUN = 2   # 説明の欄の段落の文の数の上限（使い方のページの後半の「論点ノートとは」は 3）


def setsumei_katachi(name, h):
    """説明の欄（論点のページと検索のページの「このページについて」、検索のしかた、使い方のページの前半の節と後半の領域）の形 → 問題の並び：
    SETSUMEI_BUN 文を超える段落、SETSUMEI_DD 字を超える「項目｜内容」の内容（名前とリンクの字を数えない。箇条書きを含む内容は除く）。"""
    b = body(h)
    areas = []
    if name.startswith("ronten-"):
        areas += re.findall(r'<section class="ln-sec" id="s-about".*?</section>', b, re.S)
    elif name in (gamen.SAGASU, "sagasu-hitotsu.html"):
        areas += re.findall(r'<details class="ln-(?:about|howto)" id="(?:about|howto)".*?</details>', b, re.S)
    elif name == gamen.ABOUT:
        # 使い方のページ：前半の節（t-N）と後半の領域（s-note。その中の「論点ノートとは」の段落は3文まで）
        areas += [(m.group(1), m.group(0)) for m in re.finditer(r'<section class="ln-sec[^"]*" id="(t-\d+|' + gamen.ABOUT_ATO + ')".*?</section>', b, re.S)]
    out = []
    for a in areas:
        sid, a = a if isinstance(a, tuple) else ("", a)
        mx = 3 if sid == gamen.ABOUT_ATO else SETSUMEI_BUN
        for p in re.findall(r"<p\b[^>]*>(.*?)</p>", a, re.S):
            t = norm(strip_span(p, "namae"), kakko=False)
            n = len([x for x in t.split("。") if x])
            if n > mx:
                out.append(f"{n}文の段落：{t[:30]}")
        for d in re.findall(r"<dd>(.*?)</dd>", a, re.S):
            if "<ul" in d or "<ol" in d:
                continue
            # リンクの字（行き先の名前）と名前は数えない
            t = norm(re.sub(r"<a\b[^>]*>.*?</a>", "", strip_span(d, "namae"), flags=re.S), kakko=False)
            if len(t) > SETSUMEI_DD:
                out.append(f"{len(t)}字の内容：{t[:30]}")
    return out


NAGAI_MAX = 200  # 初めから見えている説明の段落の字の数の上限（docs/design.md 4節の「検査」。2026-12-01）
KAKUSU = {"inyo", "ln-yq", "namae", "ln-printonly", "ln-pr", "ln-side-about", "ln-src", "ln-sr"}


def nagai_setsumei(h, mx=NAGAI_MAX):
    """初めから見えている説明の段落（p、li、dd）のうち、字が mx を超えるもの → [(字の数, 頭の字)]。閉じた開け閉め（open の無い
    details）の中、引用（blockquote、inyo、先に表示する文 ln-yq）、名前（namae）、もとの資料の行（ln-src）、印刷のときだけの文、
    見えない字（ln-sr、ln-side-about、hidden）、スクリプト、フッターは除く。"""
    from html.parser import HTMLParser

    class Y(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.st, self.hide, self.out, self.cur = [], 0, [], None

        def handle_starttag(self, t, a):
            if t in ("br", "input", "meta", "link", "img", "hr", "path", "circle"):
                return
            a = dict(a)
            h = ((t == "details" and "open" not in a) or t in ("blockquote", "script", "style", "footer", "head", "svg")
                 or bool(KAKUSU & set((a.get("class") or "").split())) or "hidden" in a)
            self.st.append((t, h))
            self.hide += h
            if t in ("p", "li", "dd") and not self.hide:
                self.cur = [""]
                self.out.append(self.cur)
                self.cur_n = len(self.st)

        def handle_endtag(self, t):
            while self.st:
                tt, h = self.st.pop()
                self.hide -= h
                if self.cur is not None and len(self.st) < self.cur_n:
                    self.cur = None
                if tt == t:
                    break

        def handle_data(self, d):
            if self.cur is not None and not self.hide:
                self.cur[0] += d
    y = Y()
    y.feed(h)
    xs = [re.sub(r"\s+", "", x[0]) for x in y.out]
    return [(len(x), x[:40]) for x in xs if len(x) > mx]


def waku_kyotsu(name, h, K):
    """共通の枠（docs/design.md 4節の「共通の枠」）：上の帯の検索の欄、左のメニュー（論点のページと論点を探すにあり、トップページと
    使い方のページにあり、トップページに無い）、ページの中の目次の行が無いこと。→ 問題の並び"""
    b = body(h)
    out = []
    bar = re.search(r'<header class="ln-bar"[^>]*>(.*?)</header>', b, re.S)
    lbl = E(K.bun("sagasu-q-label"))
    sg = re.escape(gamen.SAGASU)

    def form_mondai(where, x):
        f = re.search(r'<form [^>]*role="search"[^>]*action="(?:[^"]*/)?' + sg + r'"[^>]*>(.*?)</form>', x, re.S)
        if not f:
            return [f"{where}に {gamen.SAGASU} への検索の欄が無い"]
        o = []
        if not re.search(r'<label [^>]*for="(b?q)"[^>]*>' + re.escape(lbl) + "</label>", f.group(1)):
            o.append(f"{where}の検索の欄に label が無い")
        if f'placeholder="{lbl}"' not in f.group(1):
            o.append(f"{where}の検索の欄に、欄の中の薄い字が無い")
        if E(K.bun("sagasu-go")) + "</span></button>" not in f.group(1):
            o.append(f"{where}の検索の欄に「検索」のボタンが無い")
        return o
    if not bar:
        out.append("上の帯が無い")
    else:
        # トップページは本文に欄、上の帯にボタンを置かない。検索のページは本文に欄と、分野の表示のための上の帯のボタン。
        # ほかのページは、上の帯の「検索」のボタン（検索のページへのリンク）と、開く欄（docs/design.md 4節の「上の帯と検索の欄」）
        btn = re.search(r'<a class="ln-bbtn" href="(?:[^"]*/)?' + sg + r'"[^>]*>.*?</a>', bar.group(1), re.S)
        honbun = b.replace(bar.group(0), "")
        if name == "index.html":
            if btn or "<form" in bar.group(1):
                out.append("トップページの上の帯に検索がある")
            out += form_mondai("本文", honbun)
        else:
            if name in (gamen.SAGASU, "sagasu-hitotsu.html"):
                out += form_mondai("本文", honbun)
            if not btn or E(K.bun("sagasu-go")) not in btn.group(0):
                out.append("上の帯に「検索」のボタンが無い")
            out += form_mondai("上の帯の開く欄", bar.group(1))
    side = 'class="ln-side"' in b
    if name.startswith("ronten-") or name in (gamen.SAGASU, "sagasu-hitotsu.html", gamen.ABOUT):
        if not side:
            out.append("左のメニューが無い")
    elif name == "index.html" and side:
        out.append("左のメニューがある（トップページには置かない）")
    if 'class="ln-toc"' in b and not name.startswith("tsukoku-"):
        out.append("ページの中の目次の行（ln-toc）がある")
    return out


# 論点のページの印刷（docs/design.md 4節の「論点のページの印刷」。2026-12-03）
INSATSU_JUN = ("s-gikai", "s-setsumei", "s-kongo", "s-shiryo", "s-mokuteki", "s-yosan", "s-kanren")


def insatsu_kensa(h, K, T):
    """論点のページの印刷のボタンと窓、印刷する領域の行、印刷だけの経過の表 → (問題の並び, 経過の表の行の数)。
    (1) ボタン（gamen-insatsu-btn）と窓（題、gamen-insatsu-midashi、印刷する・閉じる、gamen-insatsu-setsumei）がある。
    (2) 印刷する領域の行（data-ryoiki）が、そのページの中身のある領域と同じ並び（経過は議会での質問と答弁があるときだけ、先頭）で、
        行の名前が領域の見出しの字と同じ。「一般質問だけ」の行は、一般質問と議案への質疑の両方があるページだけ。
    (3) 経過の表の一般質問の行の数が、一般質問のカードの数と同じで、議案への質疑の質問の数の和が、議案への質疑のカードの数と同じ。
    (4) 各ページの上と下の欄の字（data-ue など）が、言葉の表の文から作ったもの。"""
    b = body(h)
    out = []
    if not re.search(r'<button type="button" class="ln-plink" id="ln-insbtn"[^>]*hidden>' + re.escape(E(K.bun("gamen-insatsu-btn"))) + "</button>", b):
        out.append("印刷のボタン（gamen-insatsu-btn）が無い")
    dlg = re.search(r'<dialog class="ln-insp" id="ln-insp"([^>]*)>(.*?)</dialog>', b, re.S)
    if not dlg:
        return out + ["印刷する領域を選ぶ窓（dialog）が無い"], 0
    a, d = dlg.group(1), dlg.group(2)
    for k in ("gamen-insatsu-btn", "gamen-insatsu-midashi", "gamen-insatsu-suru", "gamen-insatsu-tojiru", "gamen-insatsu-setsumei"):
        if E(K.bun(k)) not in d:
            out.append(f"印刷の窓に {k} の字が無い")
    out += mado_data_kensa(a, K)
    # (5) 印刷の終わり（2026-12-13）と、1ページめの頭に非公式と作成者の文が無いこと
    iid = re.search(r'<span class="ln-prurl">([^<]*)</span>', b)
    mi = re.search(r"ronten-(.+)\.html$", html.unescape(iid.group(1))) if iid else None
    rows = [("gamen-insatsu-id", {"id": unquote(mi.group(1)) if mi else ""}),
            ("gamen-insatsu-url", {"url": html.unescape(iid.group(1)) if iid else ""}), ("gamen-insatsu-moto", {})]
    if 'id="s-gikai"' in b and '<article class="ln-qa"' in b:
        rows.append(("gamen-insatsu-hanni", {"bun": K.bun("gamen-yo-insatsu")}))
    out += owari_kensa(b, K, rows, hi_of(a, K))
    ph = re.search(r'<div class="ln-pr ln-prhead">(.*?)</div>', b, re.S)
    if ph and E(K.bun("gamen-foot-sakusei")) in ph.group(1):
        out.append("印刷の1ページめの頭に、gamen-foot-sakusei の文がある")
    # (2) 領域の行
    gyo = re.findall(r'<input type="checkbox" checked data-ryoiki="([^"]+)"><span>(.*?)</span>', d)
    secs = re.findall(r'<section class="ln-sec[^"]*" id="(s-[a-z]+)" aria-labelledby="[^"]+"><div class="ln-sech"><h2 id="[^"]+">(.*?)</h2>', b)
    want = [(i, n) for i, n in secs if i in INSATSU_JUN]
    cards = re.findall(r'<article class="ln-qa"( data-shitsugi="1")?>', b)
    if cards:
        want.insert(0, ("s-keika", E(K.bun("gamen-insatsu-keika"))))
    if gyo != want:
        out.append(f"印刷する領域の行が、中身のある領域と違う：行 {gyo}、領域 {want}")
    n_sg = sum(1 for c in cards if c)
    n_ip = len(cards) - n_sg
    ippan = 'data-ippan="1"' in d
    if ippan != bool(n_ip and n_sg):
        out.append(f"「一般質問だけ」の行の有無が違う（一般質問 {n_ip}、議案への質疑 {n_sg}）")
    # (3) 経過の表
    kts3 = re.findall(r'<table class="ln-keika( ln-keika-maet)?( ln-k-nosg)?">(.*?)</table>', b, re.S)
    kts = [(m, x) for m, _, x in kts3]
    # 議案への質疑の列を出さない印（ln-k-nosg）は、列があって、その表に議案への質疑が無い表にだけ付く（2026-12-04）
    for m, ns, x in kts3:
        if bool(ns) != ('<th scope="col" class="ln-k-shitsugi">' in x and not re.search(r'<td class="ln-k-shitsugi"><span', x)):
            out.append(f"経過の表の議案への質疑の列を出さない印が違う（印 {bool(ns)}）")
    kt = "".join(x for _, x in kts)
    n_rows = 0
    if bool(kts) != bool(cards):
        out.append(f"経過の表の有無が、質問のカードの有無と違う（カード {len(cards)}）")
    if kts:
        out += keika_mae_kensa(b, kts, K)
        n_rows = len({re.sub(r"<[^>]+>", "", n) for _, x in kts for n in re.findall(r'<th scope="row">(.*?)</th>', x)})  # 年の行（区切った年は1つ）
        sk = re.compile(tmpl_re_bun(K.bun("gamen-kazu-shitsumon", n="\0")))
        i_li = s_n = 0
        for row in [r for _, x in kts for r in re.findall(r"<tr[^>]*>(.*?)</tr>", x, re.S)[1:]]:
            for cls, cell in re.findall(r'<td( class="ln-k-shitsugi")?>(.*?)</td>', row, re.S):
                lis = re.findall(r"<li>(.*?)</li>", cell, re.S)
                if cls:
                    for x in lis:
                        m = sk.search(re.sub(r"<[^>]+>", "", x))
                        if not m:
                            out.append(f"経過の表の議案への質疑の行に、質問の数が無い：{x[:40]}")
                        else:
                            s_n += int(m.group(1))
                else:
                    i_li += len(lis)
        if (i_li, s_n) != (n_ip, n_sg):
            out.append(f"経過の表の数が、質問の一覧と違う：表 一般質問 {i_li}・議案への質疑 {s_n}、カード {n_ip}・{n_sg}")
        # 経過の表の質問項目と議案の名前は、その質問のカードの頭（id q-<番号>）へのリンクで、リンクの字がカードの題と同じ
        # （docs/design.md 4節の「画面の組み方の見直し」。2026-12-04 の案）
        dai = dict(re.findall(r'<header id="(q-\d+)"><h3><span class="namae">(.*?)</span></h3>', b))
        if len(dai) != len(cards):
            out.append(f"質問のカードの頭の id の数（{len(dai)}）が、カードの数（{len(cards)}）と違う")
        for q, x in re.findall(r'<a href="#(q-\d+)"><span class="namae">(.*?)</span></a>', kt):
            if dai.get(q) != x:
                out.append(f"経過の表のリンクの先のカードの題が違う：{q} {x[:30]} / {(dai.get(q) or '（カードが無い）')[:30]}")
    return out, n_rows


def zero_kensa(h, K, mada=False):
    """質問が0件の論点のページ（docs/design.md 4節の論点のページの6の「質問が0件の論点」。2026-12-13）→ (問題の並び, 0件のページか)。
    質問のカードが無いページの議会での質問と答弁の領域の中身が gamen-gikai-zero の1行（mada が真のとき、つまり論点が
    taio/shudai-mada.tsv にあるときは mcp-issue-hani-mada の1行）だけで、見出しの行に件数と、すべて開く・閉じるが
    無く、左のメニューの項目と印刷の窓の行に件数が無いこと。質問のカードがあるページには、gamen-gikai-zero と mcp-issue-hani-mada の文が無いこと。"""
    b = body(h)
    zero = E(K.bun("gamen-gikai-zero"))
    mada_bun = E(K.bun("mcp-issue-hani-mada"))
    k, k_hoka = ("mcp-issue-hani-mada", "gamen-gikai-zero") if mada else ("gamen-gikai-zero", "mcp-issue-hani-mada")
    bun, hoka = (mada_bun, zero) if mada else (zero, mada_bun)
    sec = re.search(r'<section class="ln-sec" id="s-gikai"[^>]*><div class="ln-sech">(.*?)</div><div class="ln-secb">(.*?)</div></section>', b, re.S)
    if '<article class="ln-qa"' in b:
        return [f"質問のカードがあるのに {x} の文がある" for x, t in (("gamen-gikai-zero", zero), ("mcp-issue-hani-mada", mada_bun))
                if t in b], False
    if not sec:
        return [], False
    out = []
    head, naka = sec.groups()
    if naka != f'<p class="ln-zero">{bun}</p>':
        out.append(f"議会での質問と答弁の領域の中身が {k} の1行でない：{naka[:80]}")
    if hoka in b:
        out.append(f"{k_hoka} の文がある（{k} のページ）")
    if "ln-hosoku" in head or "data-akeru" in head:
        out.append("議会での質問と答弁の見出しの行に、件数か、すべて開く・閉じるがある")
    nm = re.search(r'<h2 id="s-gikai-h">(.*?)</h2>', head).group(1)
    if f'<a href="#s-gikai" data-spy="1" data-ima="{nm}">{nm}</a>' not in b:
        out.append("左のメニューの議会での質問と答弁の項目が、領域の名前だけでない")
    if f'data-ryoiki="s-gikai"><span>{nm}</span></label>' not in b:
        out.append("印刷の窓の議会での質問と答弁の行が、領域の名前だけでない")
    for k in ("gamen-sx-bubun", "gamen-sx-yoten"):
        if E(K.bun(k).partition("｜")[2]) in b:
            out.append(f"質問が0件のページに {k} の行がある")
    return out, True


def shiryo_zero_kensa(h, T):
    """町の資料の一覧の行の質問の数（docs/design.md 4節の論点のページの6。2026-12-14）→ 問題の並び。質問の数が0件の行の字
    （shiryo-ichiran-gyo の文の質問の字に 0 を入れたもの。「議会で取り上げられた質問 0件」）が、ページのどこにも無いこと。"""
    b = body(h)
    zeros = []
    for k in ("shiryo-ichiran-gyo", "shiryo-ichiran-gyo-sakutei"):
        q = T[k].split("　")[2].split("{q}")
        zeros.append(q[0] + "0" + q[1].split("{")[0].split("（")[0])
    return [f"資料の一覧の行に「{z}」がある" for z in dict.fromkeys(zeros) if E(z) in b]


def shihyo_kensa(h, T, K):
    """計画の指標の表の段落の記述（docs/design.md 4節の「計画の指標の表の段落」。SCHEMA.md 7.22。2026-12-14）→ (問題の並び, 指標の表組の数)。
    前の形の字（kisai-shihyo-setsumei の1文目「計画の指標の表です。」）がページに無いこと。指標の表組（figure.ln-hyo.ln-shihyo-hyo）の
    見出しの1つめの欄が kisai-shihyo-ran-shihyo で、表組は表の形の表組より後ろにあり、記述ごとの最後の指標の表組のすぐ後ろに、
    gamen-shihyo-chui の開け閉めがあること。"""
    b = body(h)
    out = []
    atama = T["kisai-shihyo-setsumei"].partition("。")[0] + "。"
    if E(atama) in b:
        out.append(f"前の形の字「{atama}」がある")
    n = 0
    for q in re.findall(r'<div class="ln-q">(?:(?!<div class="ln-q">).)*?<figure class="ln-hyo ln-shihyo-hyo">.*?(?=<div class="ln-q">|</section>|$)',
                        b, flags=re.S):
        figs = re.findall(r'<figure class="ln-hyo(?: ln-shihyo-hyo)?">', q)
        k = [f.endswith('ln-shihyo-hyo">') for f in figs]
        if k != sorted(k):
            out.append("指標の表組の後ろに、表の形の表組がある")
        for f in re.findall(r'<figure class="ln-hyo ln-shihyo-hyo">.*?</figure>', q, flags=re.S):
            n += 1
            th = re.search(r'<th scope="col"[^>]*>(.*?)</th>', f, flags=re.S)
            if not th or html.unescape(th.group(1)) != T["kisai-shihyo-ran-shihyo"]:
                out.append(f"指標の表組の見出しの1つめの欄が「{T['kisai-shihyo-ran-shihyo']}」でない")
        last = q.rfind('<figure class="ln-hyo ln-shihyo-hyo">')
        rest = q[q.find("</figure>", last) + len("</figure>"):]
        if not rest.startswith(f'<details class="ln-more ln-shihyo"><summary>{E(K.bun("gamen-shihyo-chui"))}</summary>'):
            out.append("最後の指標の表組のすぐ後ろに、gamen-shihyo-chui の開け閉めが無い")
    return out, n


def tsunagu(pages, tsuzuki):
    """続きのある応答の並び → 1つの応答の字（2つめからの応答の頭の注意の行・題・（N／M）の行と、続きの見出し
    mcp-midashi-tsuzuki の行を除いてつなぐ）。"""
    out = []
    for i, b in enumerate(pages):
        ls = b.split("\n")
        if i:
            if len(ls) < 3 or not re.fullmatch(r"（[0-9]+／[0-9]+）", ls[2]):
                raise SystemExit(f"止めた：続きの応答の頭の形が分からない：{ls[:3]}")
            ls = ls[3:]
        out += [l for l in ls if not (l.startswith("## ") and re.fullmatch(gamen.tmpl_re(tsuzuki), l[3:]))]
    return "\n".join(out)


def theme_ichi_kensa(D):
    """テーマでの位置（docs/design.md 4節の論点のページの6。2026-12-14）→ (問題の並び, 調べた応答の数)。theme と field の応答ごとに、
    全部の応答をつないで1つの応答として読んだ論点の位置と、応答ごとに分けて読んだ位置（画面が使う tools/gamen.py の Ichi）が
    同じであること。位置の有無と中身が、応答の区切りに左右されないことを確認する。"""
    I = gamen.ichi(D)
    out, n = [], 0
    for tool in ("theme", "field"):
        for base in sorted({re.sub(r"(^|&)page=\d+$", "", k) for k in D.d["outou"][tool]} - {""}):
            pages = D.pages(tool, base)
            J = gamen.Ichi(D, yomu=False)
            J.read(D, tool, base, [tsunagu(pages, D.teikei["mcp-midashi-tsuzuki"])])
            n += 1
            bunke = {i: [p for p in ps if p["tool"] == tool and p["base"] == base] for i, ps in I.places.items()}
            bunke = {i: ps for i, ps in bunke.items() if ps}
            for i in sorted(set(bunke) | set(J.places)):
                if bunke.get(i) != J.places.get(i):
                    out.append(f"{tool} {base} の {i}：分けて読んだ位置 {bunke.get(i)} と、つないで読んだ位置 {J.places.get(i)} が違う")
    return out, n



def hn_mada_kensa(h, K, mada):
    """「このページについて」の作り方の読んだ範囲の行（gamen-hn-。docs/design.md 4節の issue の5。2026-12-14）→ 問題の並び。
    論点が taio/shudai-mada.tsv にあるとき（mada が真）は gamen-hn-mada の行があって、ほかの gamen-hn- の行が無いこと。
    無いときは gamen-hn-mada の行が無いこと。"""
    b = body(h)
    a, _, z = K.ji("gamen-hn-mada").partition("｜")
    gyo = f"<dt>{E(a)}</dt><dd>{E(z)}</dd>"
    if not mada:
        return ["taio/shudai-mada.tsv に無い論点に gamen-hn-mada の行がある"] if gyo in b else []
    out = [] if gyo in b else ["gamen-hn-mada の行が無い"]
    for k, t in K.h2.items():
        if k.startswith("gamen-hn-") and k != "gamen-hn-mada" and f"<dt>{E(t.partition('｜')[0])}</dt>" in b:
            out.append(f"読み取りがまだの論点に {k} の行がある")
    return out


def keika_mae_kensa(b, kts, K):
    """経過の以前の質問のたたみ（docs/design.md 4節。2026-12-04）→ 問題の並び。kts は経過の表の [(たたんだ欄の表の印, 中身)]。
    質問の行（一般質問の質問項目と、議案への質疑の議案）が KEIKA_MISERU を超える論点は、上の表の質問の行が KEIKA_MISERU で、たたんだ欄
    （ln-keika-mae）が1つあってその中に2つめの表があり、欄の見出しの年の範囲と質問の数が、たたんだ表と合う。同じ年の字が2つの表に出るのは、
    上の表の最後の行とたたんだ表の最初の行だけ。超えない論点は、たたんだ欄も2つめの表も無い。"""
    import gamen_ronten
    out = []
    miseru = gamen_ronten.KEIKA_MISERU
    nen = [[re.sub(r"<[^>]+>", "", n) for n in re.findall(r'<th scope="row">(.*?)</th>', x)] for _, x in kts]
    mae = re.findall(r'<details class="ln-keika-mae"><summary>(.*?)</summary><table class="ln-keika ln-keika-maet(?: ln-k-nosg)?">', b)
    if not kts[0][0] == "" or any(not m for m, _ in kts[1:]) or len(kts) > 2:
        return [f"経過の表の並びが違う（上の表 1つと、たたんだ欄の表 0か1つ）：{[m for m, _ in kts]}"]
    sk = re.compile(tmpl_re_bun(K.bun("gamen-kazu-shitsumon", n="\0")))

    def gyo(x):  # 質問の行の数と、質問の数（議案への質疑は質問の数）
        ip = len(re.findall(r'<li>[^<]*　<a href="#q-', x))
        sg = [sk.search(re.sub(r"<[^>]+>", "", li)) for li in re.findall(r"<li>(<a .*?)</li>", x, re.S)]
        return ip + len(sg), ip + sum(int(m.group(1)) for m in sg if m)
    g = [gyo(x) for _, x in kts]
    zen = sum(x[0] for x in g)
    if zen > miseru:
        if g[0][0] != miseru or len(kts) != 2 or len(mae) != 1:
            return [f"経過の質問の行が {zen} あるのに、上の表の質問の行が {g[0][0]}、たたんだ欄が {len(mae)}（{miseru} 件のあとをたたむ）"]
        kara, made = nen[1][-1], nen[1][0]
        n = g[1][1]
        want = K.bun("gamen-keika-izen", kara=kara, made=made, n=n) if kara != made else K.bun("gamen-keika-izen-1", nen=kara, n=n)
        if mae[0] != E(want):
            out.append(f"経過のたたんだ欄の見出しが違う：{mae[0]} / {want}")
        zenbu = nen[0] + (nen[1][1:] if nen[0][-1] == nen[1][0] else nen[1])
        if len(set(zenbu)) != len(zenbu):
            out.append(f"経過の表で、同じ年の行が、区切りのほかにもある：{nen}")
    elif len(kts) != 1 or mae:
        out.append(f"経過の質問の行が {zen} なのに、たたんだ欄がある")
    return out


def mado_data_kensa(a, K):
    """印刷の窓の data 属性（a）の、各ページの上と下の欄の字が、言葉の表の文から作ったものか → 問題の並び（論点のページと分野の表示）。"""
    out = []
    if f'data-ue="{E(K.bun("gamen-app"))}"' not in a or not re.search(r'data-hi="' + ".+?".join(re.escape(E(x)) for x in K.bun("gamen-insatsu-ue-hi", hi="\0").split("\0")) + '"', a):
        out.append("各ページの上の欄の字が、言葉の表の文と違う")
    pg = K.bun("gamen-insatsu-page", p="\x01", n="\x02")
    pa, rest = pg.split("\x01")
    pb, pc = rest.split("\x02")
    if f'data-pa="{E(pa)}" data-pb="{E(pb)}" data-pc="{E(pc)}"' not in a:
        out.append("ページの番号の字が、言葉の表の文（gamen-insatsu-page）と違う")
    return out


def owari_kensa(x, K, rows, hi):
    """印刷の終わりの「この印刷について」（docs/design.md 4節の「論点のページの印刷」の「印刷の終わり」。2026-12-13）→ 問題の並び。
    x の中に、まとまり（ln-prowari）が1つあり、見出しが gamen-insatsu-owari で、「項目｜内容」の行が、rows（言葉の表の ID と、
    {…} に入れる字の組の並び）、作成日（hi が空でないとき。gamen-insatsu-hi）、位置づけ（gamen-insatsu-ichizuke）の順で、言葉の表の文から作ったものと同じ。"""
    m = re.findall(r'<div class="(?:ln-pr )?ln-prowari"><p class="ln-prowari-h">(.*?)</p><dl class="ln-dl">(.*?)</dl></div>', x, re.S)
    if len(m) != 1:
        return [f"印刷の終わり（ln-prowari）が1つでない：{len(m)}"]
    out = []
    if m[0][0] != E(K.bun("gamen-insatsu-owari")):
        out.append(f"印刷の終わりの見出しが gamen-insatsu-owari でない：{m[0][0]}")
    want = [K.bun(k, **kw).partition("｜")[::2] for k, kw in rows]
    if hi:
        want.append(K.bun("gamen-insatsu-hi", hi=hi).partition("｜")[::2])
    want.append(K.bun("gamen-insatsu-ichizuke").partition("｜")[::2])
    got = [(html.unescape(a), html.unescape(re.sub(r"<[^>]+>", "", z))) for a, z in re.findall(r"<dt>(.*?)</dt><dd>(.*?)</dd>", m[0][1], re.S)]
    if got != [tuple(w) for w in want]:
        out.append(f"印刷の終わりの行が、言葉の表の文と違う：{got}")
    return out


def hi_of(a, K):
    """窓の data-hi（gamen-insatsu-ue-hi）→ 作成日の字。"""
    m = re.search(r'data-hi="([^"]*)"', a)
    p, _, s = K.ji("gamen-insatsu-ue-hi").partition("{hi}")
    t = re.fullmatch(re.escape(p) + "(.+)" + re.escape(s), html.unescape(m.group(1))) if m else None
    return t.group(1) if t else ""


# 分野の表示の印刷（docs/design.md 4節の「分野の表示の印刷」。2026-12-03）：型のスクリプトが使う言葉の行
BUNYA_INSATSU_K = ("sagasu-insatsu-ichiran", "sagasu-insatsu-id", "sagasu-insatsu-shita", "gamen-kokai-url", "gamen-kazu")


def bunya_insatsu_kensa(h, K):
    """分野の表示（sagasu.html と sagasu-hitotsu.html）の印刷 → 問題の並び。(1) 件数の行の中に、リンク（gamen-insatsu-btn。初めは
    hidden）がある。(2) 窓（題、sagasu-insatsu-midashi、2つの範囲の行 sagasu-insatsu-zenbu と sagasu-insatsu-kihon〔初めは全部〕、
    印刷する・閉じる、gamen-insatsu-setsumei）があり、各ページの上と下の欄の字が言葉の表の文から作ったもの。(3) 印刷だけの欄
    （1ページめの頭と本文）が空である。(4) スクリプトが使う言葉の字（データの K）が、言葉の表の文と同じ。(5) 窓の CSS と、上と下の欄の
    規則を作る関数が、論点のページと同じもの（tools/gamen.css の LN-MADO の間と、tools/gamen.py の HAKO_SCRIPT）で、用紙と余白が PAPER。"""
    b = body(h)
    out = []
    row = re.search(r'<div class="ln-kazurow" id="kazurow"><p class="ln-hosoku" id="hosoku"></p>(.*?)</div>', b, re.S)
    if not row or row.group(1) != gamen.insatsu_btn(K):
        out.append("件数の行に、印刷のリンク（gamen-insatsu-btn。初めは hidden）が無い")
    dlg = re.search(r'<dialog class="ln-insp" id="ln-insp"([^>]*)>(.*?)</dialog>', b, re.S)
    if not dlg:
        return out + ["印刷する範囲を選ぶ窓（dialog）が無い"]
    a, d = dlg.group(1), dlg.group(2)
    for k in ("gamen-insatsu-btn", "sagasu-insatsu-midashi", "gamen-insatsu-suru", "gamen-insatsu-tojiru", "gamen-insatsu-setsumei"):
        if E(K.bun(k)) not in d:
            out.append(f"印刷の窓に {k} の字が無い")
    hani = re.findall(r'<input type="radio" name="ln-hani" value="([a-z]+)"( checked)?><span>(.*?)</span>', d)
    if hani != [("zen", " checked", E(K.bun("sagasu-insatsu-zenbu"))), ("kihon", "", E(K.bun("sagasu-insatsu-kihon")))]:
        out.append(f"印刷する範囲の行が、この分野の全部（初めに選ぶ）と、いま表示している基本施策だけの2つでない：{hani}")
    out += mado_data_kensa(a, K)
    for x in ('<div class="ln-pr ln-prhead" id="ln-prhead"></div>', '<div class="ln-pr" id="ln-prb"></div>'):
        if b.count(x) != 1:
            out.append(f"印刷だけの欄が無いか、空でない：{x}")
    try:
        D = sagasu_data(h)
    except ValueError as e:
        return out + [str(e)]
    for k in BUNYA_INSATSU_K:
        if D["K"].get(k) != K.h2[k]:
            out.append(f"スクリプトが使う言葉 {k} が、言葉の表の文と違う")
    # 印刷の終わりの型（2026-12-13）。分野の表示の URL は、印刷の準備でスクリプトが入れるので、型では空
    tp = re.findall(r'<template id="ln-prowari-t">(.*?)</template>', b, re.S)
    if len(tp) != 1:
        out.append(f"印刷の終わりの型（ln-prowari-t）が1つでない：{len(tp)}")
    else:
        out += owari_kensa(tp[0], K, [("sagasu-insatsu-url", {"url": ""}), ("sagasu-insatsu-id-gyo", {}), ("gamen-insatsu-kakunin-gyo", {})],
                           D.get("hi", ""))
    if not D.get("hi") or f'data-hi="{E(K.bun("gamen-insatsu-ue-hi", hi=D["hi"]))}"' not in a:
        out.append(f"作成日（データの hi）が、各ページの上の欄の作成日と違う：{D.get('hi')}")
    P = gamen.PAPER
    css = gamen.mado_css() + f"@page ln-bp{{size:A4 portrait;margin:{P['ue']}mm {P['hidari']}mm}}"
    if h.count(css) != 1:
        out.append("窓の CSS（tools/gamen.css の LN-MADO の間）か、用紙と余白（PAPER）が、論点のページと同じでない")
    if h.count(gamen.HAKO_SCRIPT) != 1:
        out.append("上と下の欄の規則を作る関数（tools/gamen.py の HAKO_SCRIPT）が無い")
    return out


# トップページの印刷（docs/design.md 4節の「トップページの印刷」。2026-12-04）：印刷だけの欄の「項目｜内容」の行
TOP_INSATSU_GYO = ("gamen-i-insatsu-page", "gamen-i-insatsu-kotoba", "gamen-i-insatsu-bunya", "gamen-i-insatsu-id", "gamen-i-insatsu-tsukai")


def top_insatsu_kensa(index_h, K, n_bunya):
    """トップページの印刷 → (問題の並び, 印刷の欄の分野の数)。(1)「総合計画の分野」の見出しの行の中に、リンク（gamen-insatsu-btn。
    初めは hidden）がある。(2) 印刷だけの欄が1つあり、「項目｜内容」の行の字が言葉の表の文から作ったもの（URL は gamen-kokai-url と、
    そのあとに about.html）で、見出し、補足、終わりの行の字が言葉の表の文と同じ。(3) 印刷の欄の分野が n_bunya（34）で、分野ごとの
    番号と名前と論点の数が、画面の分野の一覧と同じ。(4) head の style に、用紙と余白（PAPER）と上の欄の字（gamen-app、
    gamen-insatsu-ue-hi）の @page の規則がある。"""
    b = body(index_h)
    out = []
    bt = E(K.bun("gamen-insatsu-btn"))
    if not re.search(r'<div class="ln-ibh"><h2 id="s-bunya-h">' + re.escape(E(K.bun("gamen-i-bunya"))) + r'</h2><button type="button" '
                     r'class="ln-plink" id="ln-itopbtn" hidden>' + re.escape(bt) + "</button></div>", b):
        out.append("「総合計画の分野」の見出しの行に、印刷のリンク（gamen-insatsu-btn。初めは hidden）が無い")
    pr = re.findall(r'<div class="ln-pr ln-ipr" id="ln-ipr">(.*?</div>)(<div class="ln-prowari">.*?</dl></div>)</div>', b, re.S)
    if len(pr) != 1:
        return out + [f"印刷だけの欄（ln-ipr）が1つでない：{len(pr)}"], 0
    x, foot = pr[0]
    url = K.bun("gamen-kokai-url")
    want = []
    for k in TOP_INSATSU_GYO:
        a, _, z = K.h2[k].partition("｜")
        want.append((a, z.replace("{url}", url + (gamen.ABOUT if k == "gamen-i-insatsu-tsukai" else ""))))
    got = [(html.unescape(a), html.unescape(re.sub(r"<[^>]+>", "", z)))
           for a, z in re.findall(r"<dt>(.*?)</dt><dd>(.*?)</dd>", x.split("<h2>")[0], re.S)]
    if got != want:
        out.append(f"印刷の欄の「項目｜内容」の行が、言葉の表の文と違う：{got}")
    if not re.search(r'<span data-ln-url="">' + re.escape(E(url)) + "</span>", x) or \
            not re.search(r'<span data-ln-url="' + re.escape(gamen.ABOUT) + '">' + re.escape(E(url + gamen.ABOUT)) + "</span>", x):
        out.append("印刷の欄の URL の字に、開いている場所に替える印（data-ln-url）が無い")
    if f'<h2>{E(K.bun("gamen-i-bunya"))}</h2><p class="ln-iprl">{E(K.bun("gamen-i-insatsu-kazu"))}</p>' not in x:
        out.append("印刷の欄の見出し（gamen-i-bunya）と補足（gamen-i-insatsu-kazu）が無い")
    # 印刷の終わり（2026-12-13）。トップページは1枚で、上の欄に作成日があるので、作成日の行を置かない
    out += owari_kensa(foot, K, [("gamen-insatsu-kakunin-gyo", {})], "")
    if E(K.bun("gamen-foot-sakusei")) in x:
        out.append("トップページの印刷の欄に、gamen-foot-sakusei の文がある")
    # (3) 画面の分野の一覧と、印刷の欄の分野
    t = [E(y) for y in K.bun("gamen-kazu", n="\0").split("\0")]
    gamen_b = re.findall(r'<a class="pm p\d" href="' + re.escape(gamen.SAGASU) + r'#b=[^"]+"><span class="namae">(.*?)</span>'
                         r'<span class="ln-hosoku">(' + re.escape(t[0]) + r"\d+" + re.escape(t[1]) + ")</span></a>", b)
    pr_b = re.findall(r'<li data-bunya="[^"]+"><span class="namae">(.*?)</span><span class="k">(.*?)</span></li>', x)
    if len(pr_b) != n_bunya or pr_b != gamen_b:
        out.append(f"印刷の欄の分野（{len(pr_b)}）が、{n_bunya} でないか、画面の分野の一覧（{len(gamen_b)}）と番号と名前と数が違う")
    hashira_g = re.findall(r'<div class="ln-ihashira (p\d)"><h3><span class="no">(.*?)</span><span class="namae">(.*?)</span></h3>', b)
    hashira_p = re.findall(r'<div class="ln-iprp (p\d)"><h3><span class="no">(.*?)</span>(.*?)</h3>', x)
    if hashira_g != hashira_p:
        out.append("印刷の欄の政策の柱が、画面の分野の一覧と違う")
    # (4) 用紙と余白と上の欄
    P = gamen.PAPER
    hk = re.findall(r"<style>@media print\{@page ln-ip\{(.*?)\}\}</style>", index_h, re.S)
    if len(hk) != 1 or not hk[0].startswith(f"size:A4 portrait;margin:{P['ue']}mm {P['hidari']}mm;") \
            or f'@top-left{{content:"{K.bun("gamen-app")}";' not in hk[0] \
            or f'@top-right{{content:"{K.bun("gamen-insatsu-ue-hi", hi=gamen.han()["hi"])}";' not in hk[0] or "@bottom" in hk[0]:
        out.append("head の style に、トップページの印刷の用紙と余白（PAPER）と上の欄の字（gamen-app、gamen-insatsu-ue-hi）の @page の規則が無い")
    return out, len(pr_b)


def tmpl_re_bun(t):
    """言葉の表の文（数の所を \\0 にしたもの）→ 数を取り出す正規表現。"""
    a, _, z = t.partition("\0")
    return re.escape(html.unescape(a)) + r"(\d+)" + re.escape(html.unescape(z))


# ---- MCP の応答の文から ----

def resp_quotes(text, uchiwake, H=None):
    """応答の文の引用（「- 「…」」の行と、「- ラベル：「…」」の行と、予算の事業の内訳の行）。H（gamen.HyoShirushi）があれば、
    町の資料の記述の表の印を除き、もとの資料のページへの文を画面の形にする（docs/design.md 4節。2026-12-01）。"""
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
                if H is not None:
                    t = H.nozoku(t)
                if norm(t):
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
    # 町の資料の記述の表（figure）と、表の画像（ln-gazo）で区切った引用は、1つの引用に戻す（docs/design.md 4節。2026-12-01）
    h = re.sub(r'<figure class="ln-gazo">(?:(?!</figure>).)*</figure>', "\x00", h, flags=re.S)
    fig = r'<figure class="ln-hyo">(?:(?!</figure>).)*</figure>'
    h = re.sub(r"</blockquote>(?:" + fig + "|\x00)+<blockquote>", "", h, flags=re.S).replace("\x00", "")
    h = re.sub(fig, "", h, flags=re.S)
    out = collections.Counter()
    for m in re.finditer(r"<blockquote>(.*?)</blockquote>", h, re.S):
        out[norm(strip_span(m.group(1), "ln-sr"))] += 1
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
    pq, rq = set(page_quotes(b)), set(resp_quotes(resp, G.teikei["yosan-uchiwake"], gamen.HyoShirushi(G)))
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


def hyo_ran(h):
    """論点のページの表組（figure.ln-hyo の table。計画の指標の表組 figure.ln-hyo.ln-shihyo-hyo を含む）→ 欄の字の集まり（空を除く）。"""
    out = set()
    for f in re.findall(r'<figure class="ln-hyo(?: ln-shihyo-hyo)?">.*?</table>', h, flags=re.S):
        for m in re.finditer(r"<t[hd][^>]*>(.*?)</t[hd]>", f, flags=re.S):
            v = html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip()
            if v:
                out.add(v)
    return out


def resp_hyo_ran(resp):
    """応答の表組の Markdown の行 → (見出しの行の欄の字の集まり, ほかの行の欄の字の集まり)（空と区切りの行を除く）。"""
    head, rows = set(), set()
    L = resp.split("\n")
    for j, l in enumerate(L):
        s = l.strip()
        if s.startswith("- |"):
            s = s[2:]   # 計画の指標の表組は、題の行を持たず、項目の行が見出しの行から始まる（SCHEMA.md 7.22。2026-12-14）
        if not (s.startswith("|") and s.endswith("|")):
            continue
        cs = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", s[1:-1])]
        if all(re.fullmatch(r"-+:?", c) for c in cs):
            continue
        nxt = L[j + 1].strip() if j + 1 < len(L) else ""
        is_head = nxt.startswith("|") and all(re.fullmatch(r"-+:?", c.strip()) for c in nxt.strip("|").split("|"))
        (head if is_head else rows).update(c for c in cs if c)
    return head, rows


def hyo_shogo(h, resp):
    """論点のページの表組の欄の字と、応答の表組の欄の字を比較する（docs/design.md 4節。2026-12-01）。応答の見出しの行は、
    資料の表の層の表で2行以上の見出しを「／」でつないだ字なので、ページの見出しの欄の字は、つないだ字か、その一部であればよい。→ 違いの並び"""
    p = hyo_ran(h)
    rh, rr = resp_hyo_ran(resp)
    hsplit = {x for v in rh for x in v.split("／")} | rh
    out = []
    dake = sorted(v for v in p if v not in rr and v not in hsplit)
    if dake:
        out.append(f"表の欄：ページだけ {dake[:3]}")
    nai = sorted(rr - p)
    if nai:
        out.append(f"表の欄：応答だけ {nai[:3]}")
    return out


KAGI = re.compile(r"「([^「」]+)」")


def tsukai_kensa(d, h, index_h, K):
    """使い方のページ（docs/design.md 4節の「使い方」と「検査」。2026-12-02）→ 問題の並び。h は about.html の字、index_h はトップページの字。
    題と上の帯の字、前半の節の並び、後半の節（初めはたたむ）、画像と ichi.json と表 docs/gamen-tsukai.tsv の一致、印の数と位置、
    説明の中の「」の字が、撮った画面か、節の setsu の行の page のページにあること、トップページの使い方への1行。"""
    import gamen_tsukai as gt
    out = []
    b = body(h)
    # 作成者は、フッター（gamen-foot-sakusei）には無く、後半の作成者・ライセンス・連絡先の節（s-renraku）の gamen-ab-sk-2 にある（2026-12-13）
    sk = re.search(r'id="s-renraku".*?</details>', b, re.S)
    for k in ("gamen-ab-sk-1", "gamen-ab-sk-2"):
        a, _, z = K.bun(k).partition("｜")
        if not sk or f"<dt>{E(a)}</dt><dd>{E(z)}</dd>" not in sk.group(0):
            out.append(f"使い方のページの作成者・ライセンス・連絡先の節に {k} の行が無い")
    try:
        hyo = gt.Hyo()
        ichi = gt.yomu_ichi(d)
    except SystemExit as e:
        return [str(e)]
    tsukai = E(K.bun("gamen-nav-tsukai"))
    if f'<h1 class="ln-title">{tsukai}</h1>' not in b or not re.search(r"<title>" + re.escape(tsukai) + "｜", h):
        out.append("題か title が「使い方」でない")
    if f'<span class="ln-babout" aria-current="page">{tsukai}</span>' not in b:
        out.append("上の帯の字が「使い方」でない")
    setsu = re.findall(r'<section class="ln-sec ln-tsec" id="t-(\d+)"', b)
    if setsu != sorted(hyo.setsu, key=int):
        out.append(f"前半の節の並びが表と違う：{setsu}")
    ato = re.search(r'<section class="ln-sec ln-abt" id="' + gamen.ABOUT_ATO + r'".*?</section>', b, re.S)
    ATO = ["s-toha", "s-tsukuri", "s-mikata", "s-kensaku", "s-shiryo", "s-chui", "s-renraku", "s-han"]
    if not ato:
        out.append(f"後半の領域（{gamen.ABOUT_ATO}）が無い")
    else:
        ds = re.findall(r'<details class="ln-abd"( open)? id="([^"]+)">', ato.group(0))
        if [i for _, i in ds] != ATO:
            out.append(f"後半の節が違う：{[i for _, i in ds]}")
        if any(o for o, _ in ds):
            out.append("後半の節に、初めから開いているものがある")
        if f'<h2 id="{gamen.ABOUT_ATO}-h">{E(K.bun("gamen-nav-about"))}</h2>' not in ato.group(0):
            out.append("後半の見出しが「論点ノートについて」でない")
    # 画像：ページ、ichi.json、表、build/gamen/tsukai/ の集まりが同じ
    gz = ichi.get("gazo", {})
    srcs = re.findall(r'<img src="(' + gt.DIR + r'/[^"]+)"', b)
    if set(gz) != set(hyo.gazo):
        out.append(f"ichi.json の画像が、表の撮影の行と違う：{sorted(set(gz) ^ set(hyo.gazo))}")
    if sorted(srcs) != sorted(v["file"] for v in gz.values()):
        out.append("ページの画像が、ichi.json の画像と違う")
    tdir = os.path.join(d, gt.DIR)
    ari = {f"{gt.DIR}/{f}" for f in os.listdir(tdir) if f.endswith(".png")} if os.path.isdir(tdir) else set()
    for x in sorted(set(v["file"] for v in gz.values()) ^ ari):
        out.append(f"{gt.DIR}/ の画像と ichi.json が合わない：{x}")
    for m in re.finditer(r'<div class="ln-tgw"><a href="([^"]+)"[^>]*><img [^>]*></a>(.*?)</div></figure>', b, re.S):
        v = next((x for x in gz.values() if x["file"] == m.group(1)), None)
        mk = [(float(x), float(y), t) for x, y, t in re.findall(r'<span class="ln-tm" style="left:([\d.]+)%;top:([\d.]+)%"[^>]*>(.)</span>', m.group(2))]
        if v is None:
            continue
        if [(s_["x"], s_["y"], gt.maru(s_["n"])) for s_ in v["shirushi"]] != mk:
            out.append(f"{m.group(1)} の番号の印が ichi.json と違う")
        if len(mk) > gt.SHIRUSHI_MAX:
            out.append(f"{m.group(1)} の番号の印が {len(mk)}")
    # 説明の中の「」の字：その節の撮った画面の字か、setsu の行の page のページの字にある（空白を除いて比較する）
    sp = re.compile(r"\s+")
    cache = {}

    def page_text(pn):
        if pn not in cache:
            p = os.path.join(d, pn)
            cache[pn] = None
            if os.path.isfile(p):
                with open(p, encoding="utf-8") as f:
                    cache[pn] = sp.sub("", html.unescape(re.sub(r"<[^>]+>", "", body(f.read()))))
        return cache[pn]
    for no, sr in hyo.setsu.items():
        pool = "".join(sp.sub("", v["moji"]) for v in gz.values() if v["setsu"] == no)
        if sr["page"]:
            t = page_text(sr["page"])
            if t is None:
                out.append(f"節 {no} の確認のページ {sr['page']} が無い")
            else:
                pool += t
        moji = [sr["koumoku"]] + [x for r in hyo.gyo if r["setsu"] == no for x in (r["koumoku"], r["naiyo"])]
        for w in sorted({k for x in moji for k in KAGI.findall(x)}):
            if sp.sub("", w) not in pool:
                out.append(f"節 {no} の「{w}」が、撮った画面に無い")
    if f'<p class="ln-itsukai"><a href="{gamen.ABOUT}">{E(K.bun("gamen-i-tsukai"))}</a></p>' not in index_h:
        out.append("トップページに、使い方への1行（gamen-i-tsukai）が無い")
    return out


def rei_kensa(index_h, sagasu_h, K):
    """検索の例（docs/design.md 4節のトップページと検索のページの初めの表示。2026-12-03）：例の行の最後が論点の ID の例
    （sagasu-rei-4。押すと sagasu-rei-4-q で検索）で、その下に補足の1行（sagasu-rei-id）があること。検索のしかたの例の行にも、
    論点の ID の例があること。→ 問題の並び"""
    out = []
    t4, q4 = E(K.bun("sagasu-rei-4")), K.bun("sagasu-rei-4-q")
    ido = f'<p class="ln-hosoku ln-irei-id">{E(K.bun("sagasu-rei-id"))}</p>'
    if f'<a href="{gamen.SAGASU}?q={quote(q4, safe="")}">{t4}</a></p>' + ido not in index_h:
        out.append("トップページの例の行の最後に論点の ID の例（sagasu-rei-4）が無いか、その下に sagasu-rei-id の1行が無い")
    btn = f'<button type="button" class="ln-lbtn" data-q="{E(q4)}">{t4}</button>'
    ichiran = re.search(r'<div id="ichiran"[^>]*>(.*?)</div>', sagasu_h, re.S)
    if not ichiran or btn + "</p>" + ido not in ichiran.group(1):
        out.append("検索のページの初めの表示の例の行の最後に論点の ID の例（sagasu-rei-4）が無いか、その下に sagasu-rei-id の1行が無い")
    howto = re.search(r'<details class="ln-howto"[^>]*>(.*?)</details>', sagasu_h, re.S)
    if not howto or btn not in howto.group(1):
        out.append("検索のページの検索のしかたの例の行に、論点の ID の例（sagasu-rei-4）が無い")
    return out


def links(d, names, ids_of):
    """→ (ページの中のリンクの数, ページの間のリンクの数, 読むファイルの数, 切れているものの並び)。
    a の href のほか、link の href、script の src、form の action も見る（ファイルが build/gamen/ に実在するか）。"""
    bad = []
    n_in = n_page = n_file = 0
    for name in names:
        with open(os.path.join(d, name), encoding="utf-8") as f:
            h = re.sub(r"<script>.*?</script>", "", f.read(), flags=re.S)
        for m in re.finditer(r'<(?:link [^>]*href|script [^>]*src|form [^>]*action|img [^>]*src)="([^"]+)"', h):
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
            if not f_.endswith(".html"):
                # 表の画像（hyo/…png。docs/design.md 4節。2026-12-01）などのファイルへのリンク
                n_file += 1
                if not os.path.isfile(os.path.join(d, f_)):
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
    ap.add_argument("--tsukoku", default="", help="質問項目のページの場所（公開する画面とは別。例 build/tsukoku）")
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
    n_yo = n_zen = n_sagyo = n_robots = n_waku = n_hyo = n_ins = n_keika = n_bunya_ins = n_zero = n_mada = n_shihyo = n_shihyo_p = 0
    gazo_used = set()
    atama = T["mcp-atama"]
    # 画面の定型文（論点を探すのスクリプトが表示する文を含む）
    for k, v in sorted(T.items()):
        if k.startswith(("gamen-", "sagasu-")):
            for w in SAGYO.findall(v):
                mondai["作業の途中の言葉"].append(f"docs/design.md の {k}：{w}")
    # 公開する画面に、質問項目のページとそれへのリンクが無い（docs/design.md 4節。2026-12-01）
    for n in names:
        if n.startswith("tsukoku-"):
            mondai["質問項目のページ"].append(f"公開する画面に {n} がある")
    # 全部のファイルの、読めない字（MCP の応答から来た字も例外にしない。2026-12-01）
    n_moji = 0

    def moji_kensa(label, s):
        for c, x in hen_moji(s):
            mondai["読めない字"].append(f"{label}：{c}　{x}")
    for root, _, fs in os.walk(d):
        for fn in sorted(fs):
            if fn.rsplit(".", 1)[-1] not in ("html", "js", "css", "json"):
                continue
            pth = os.path.join(root, fn)
            with open(pth, encoding="utf-8") as f:
                s = f.read()
            n_moji += 1
            moji_kensa(os.path.relpath(pth, d), s)
            if root == os.path.join(d, gamen.ZEN_DIR) and fn.endswith(".js"):
                try:
                    _, parts = gamen.zen_yomu(s)
                except ValueError:
                    continue
                moji_kensa(f"{gamen.ZEN_DIR}/{fn} の中身", "".join(parts))
            if fn == "sagasu-honbun.js":
                moji_kensa(f"{fn} の中身", honbun_text(s))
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
        m = re.search(r'<body id="top"(?: class="[^"]*")? data-zen="([^"]+)"', h)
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
        if re.search(r'href="(?:[^"]*/)?tsukoku-[^"]*\.html', h):
            mondai["質問項目のページ"].append(f"{name}：質問項目のページへのリンクがある")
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
        for x in waku_kyotsu(name, h, G.K):
            mondai["共通の枠"].append(f"{name}：{x}")
        for x in setsumei_katachi(name, h):
            mondai["説明の欄の形"].append(f"{name}：{x}")
        for n, x in nagai_setsumei(h):
            mondai["初めから見えている長い説明"].append(f"{name}：{n}字　{x}")
        n_waku += 1
        wk = waku(h, G.K)
        n_robots += not any(x.startswith("head に") for x in wk)
        for x in wk:
            mondai["ページの枠"].append(f"{name}：{x}")
        if name.startswith("ronten-"):
            iid = name[len("ronten-"):-len(".html")]
            for x in shogo(G, iid, h, kaigi_re, gaku_re):
                mondai["応答との比較"].append(f"{name}：{x}")
            for x in hyo_shogo(h, resp):
                mondai["表組の欄"].append(f"{name}：{x}")
            n_hyo += len(re.findall(r'<figure class="ln-hyo">', h))
            x, nr = insatsu_kensa(h, G.K, T)
            n_ins += 1
            n_keika += nr
            for y in x:
                mondai["印刷"].append(f"{name}：{y}")
            for y in shiryo_zero_kensa(h, T):
                mondai["町の資料の一覧"].append(f"{name}：{y}")
            x, z = shihyo_kensa(h, T, G.K)
            n_shihyo += z
            n_shihyo_p += bool(z)
            for y in x:
                mondai["計画の指標の表"].append(f"{name}：{y}")
            md = name[len("ronten-"):-len(".html")] in G.taio_mada
            x, z = zero_kensa(h, G.K, md)
            n_zero += z
            n_mada += z and md
            for y in x:
                mondai["質問が0件の論点"].append(f"{name}：{y}")
            for y in hn_mada_kensa(h, G.K, md):
                mondai["質問が0件の論点"].append(f"{name}：{y}")
            gazo_used.update(html.unescape(u) for u in re.findall(r'<img [^>]*src="(hyo/[^"]+)"', h))
        elif name in (gamen.SAGASU, "sagasu-hitotsu.html"):
            n_bunya_ins += 1
            for y in bunya_insatsu_kensa(h, G.K):
                mondai["分野の表示の印刷"].append(f"{name}：{y}")
        if name.startswith(("ronten-", "tsukoku-")):
            n, bad = yoten(h)
            n_yo += n
            for x in bad:
                mondai["先に表示する文"].append(f"{name}：{x}")
    # 資料の表の層の画像（docs/design.md 4節。2026-12-01）：build/gamen/hyo/ に、どのページからも使われていない画像が無い。
    # MCP の応答の文に、画像のファイルの名前が無い
    hd = os.path.join(d, "hyo")
    ari = {os.path.relpath(os.path.join(r, f), d).replace(os.sep, "/") for r, _, fs in os.walk(hd) for f in fs} if os.path.isdir(hd) else set()
    for x in sorted(ari - gazo_used):
        mondai["表の画像"].append(f"どのページからも使われていない画像：{x}")
    for i, v in enumerate(G.d["bun"]):
        if isinstance(v, str) and ("data/hyo_gazo" in v or re.search(r"\.png\b", v)):
            mondai["表の画像"].append(f"MCP の応答の文（{i}）に画像のファイルの名前がある")
    x, n_ti = theme_ichi_kensa(G)
    if x:
        mondai["テーマでの位置"] += x
    print(f"テーマでの位置：つないで読んだ位置と比較した応答 {n_ti}（theme と field）、違う位置 {len(x)}")
    print(f"質問が0件の論点のページ {n_zero}（議会での質問と答弁の領域を1行にしたもの。gamen-gikai-zero {n_zero - n_mada}、"
          f"質問との対応の読み取りがまだの論点の mcp-issue-hani-mada {n_mada}）")
    if n_mada != len(G.taio_mada):
        mondai["質問が0件の論点"].append(f"taio/shudai-mada.tsv の論点 {len(G.taio_mada)} のうち、mcp-issue-hani-mada のページが {n_mada}")
    print(f"印刷：ボタンと窓を調べた論点のページ {n_ins}、経過の表の行 {n_keika}。リンクと窓を調べた分野の表示のページ {n_bunya_ins}")
    print(f"計画の指標の表組 {n_shihyo}（論点のページ {n_shihyo_p}）")
    print(f"表組 {n_hyo}（論点のページ）、表の画像 {len(gazo_used)}（build/gamen/hyo/ に {len(ari)}）")
    # 使い方のページ（docs/design.md 4節。2026-12-02）
    if gamen.ABOUT in names:
        with open(os.path.join(d, gamen.ABOUT), encoding="utf-8") as f:
            ah = f.read()
        with open(os.path.join(d, "index.html"), encoding="utf-8") as f:
            index_h = f.read()
            for x in tsukai_kensa(d, ah, index_h, G.K):
                mondai["使い方のページ"].append(x)
        with open(os.path.join(d, gamen.SAGASU), encoding="utf-8") as f:
            for x in rei_kensa(index_h, f.read(), G.K):
                mondai["検索の例"].append(x)
        import gamen_tsukai as gt
        try:
            ic = gt.yomu_ichi(d)["gazo"]
            print(f"使い方のページの画像 {len(ic)}（合計 {sum(v['bytes'] for v in ic.values()):,} バイト）、番号の印 {sum(len(v['shirushi']) for v in ic.values())}")
        except SystemExit:
            pass
    # 入口から、どの論点のページにもたどり着けるか
    n_nashi = 0
    try:
        with open(os.path.join(d, "index.html"), encoding="utf-8") as f:
            ih = f.read()
        with open(os.path.join(d, gamen.SAGASU), encoding="utf-8") as f:
            SD = sagasu_data(f.read())
        bad, n_nashi = todoku(names, ih, SD)
        if bad:
            mondai["入口からたどり着けない論点のページ"] += bad
        bad, wa = kazu_kensa(names, ih, SD, G.K)
        if bad:
            mondai["論点の数"] += bad
        print(f"論点の数：入口・論点を探す・基本施策を合わせた数を、{sum(len(hs['b']) for hs in SD['taikei'])} の分野で照合した"
              f"（基本施策ごとの数の和が分野の数と違う分野 {len(wa)}：{wa}）")
        bad, sk = side_kensa(d, names, SD, G.K)
        if bad:
            mondai["論点のページの左のメニュー"] += bad
        print(f"論点のページの左のメニューの「同じグループの論点」の欄：{sk}")
        bad, nb = top_insatsu_kensa(ih, G.K, sum(len(hs["b"]) for hs in SD["taikei"]))
        if bad:
            mondai["トップページの印刷"] += bad
        print(f"トップページの印刷：印刷の欄の分野 {nb}（画面の分野の一覧と照合した）")
        bad, nk = narabi_kensa(SD)
        if bad:
            mondai["基本施策の中の順"] += bad
        print(f"基本施策の中の順：基本施策 {nk['kihon']}（論点 延べ {nk['nobe']}）。グループに入っていない論点のうち、基本施策そのもの {nk['jishin']}、"
              f"計画の章立て 延べ {nk['kei']}・{nk['kei_basho']} か所（見出し {nk['kei_midashi']}）、そのほか 延べ {nk['sonota']}・{nk['sonota_basho']} か所（見出しが基本施策の全体とそのほかだけで、そのほかを開いて出す基本施策 {nk['ake']}）")
    except (OSError, ValueError) as e:
        mondai["入口からたどり着けない論点のページ"].append(str(e))
    # 質問項目のページ（公開する画面とは別の場所）
    n_ts = 0
    if a.tsukoku:
        for pth in sorted(glob.glob(os.path.join(a.tsukoku, "tsukoku-*.html"))):
            name = os.path.basename(pth)
            n_ts += 1
            with open(pth, encoding="utf-8") as f:
                h = f.read()
            for c, x in hen_moji(h):
                mondai["読めない字"].append(f"tsukoku/{name}：{c}　{x}")
            iids = set(re.findall(r'href="(?:[^"]*/)?ronten-([^"/]+)\.html"', h)) | set(re.findall(r'data-ronten="([^"]+)"', h))
            for i in sorted(iids):
                if f"ronten-{i}.html" not in names:
                    mondai["リンク"].append(f"tsukoku/{name} → ronten-{i}.html が公開する画面に無い")
            resp = "\n".join("\n".join(G.pages("issue", f"issue={i}")) for i in iids if f"issue={i}" in G.d["outou"]["issue"]
                             or f"issue={i}&page=1" in G.d["outou"]["issue"])
            resp += "\n".join(G.d["bun"][v] for k, v in G.d["outou"]["field"].items())
            for p in kotoba(h, ng, ok, resp):
                mondai["使わない言葉"].append(f"tsukoku/{name}：{p[1]}")
            for w, x in sagyo(h, resp.replace(atama, ""), T["gamen-title-ato"]):
                mondai["作業の途中の言葉"].append(f"tsukoku/{name}：{w}　{x}")
            for x in path_moji(h):
                mondai["作業の途中の言葉"].append(f"tsukoku/{name}：{x}")
            for x in hikoshiki(name, h, G.K) + waku(h, G.K):
                mondai["ページの枠"].append(f"tsukoku/{name}：{x}")
            n, bad = yoten(h)
            n_yo += n
            for x in bad:
                mondai["先に表示する文"].append(f"tsukoku/{name}：{x}")
    for zn in sorted(zfiles - zused):
        mondai["すべて表示の中身"].append(f"{gamen.ZEN_DIR}/{zn}：使うページが無い")
    n_in, n_page, n_file, bad = links(d, set(names), lambda n: cache[n])
    for x in bad:
        mondai["リンク"].append(f"{x[0]} → {x[1]}")
    print(f"ページ {len(names)}（検索エンジンに表示させない設定のあるページ {n_robots}、共通の枠を調べたページ {n_waku}）、すべて表示の中身 {len(zused)} ファイル・{n_zen} か所、先に表示する文の部分 {n_yo}、"
          f"ページの中のリンク {n_in}、ページの間のリンク {n_page}、読むファイル {n_file}、"
          f"文字を調べたファイル {n_moji}、"
          f"分野に分類されていない論点のページ {n_nashi}、別の場所の質問項目のページ {n_ts}、"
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
