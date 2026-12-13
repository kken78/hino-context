"""論点ノートの画面（docs/design.md 4節の「論点ノートの画面」）を作る：全部の論点のページ、論点を探す（本文の検索用のデータを
含む）、目次、ページの CSS。生成物は build/gamen/ に作り、コミットしない。

  python3 -B tools/build_gamen.py              全部を作る
  python3 -B tools/build_gamen.py --ids a,b    論点のページを、指定した論点だけ作る（ほかのページは作らない。試すとき）
  python3 -B tools/build_gamen.py --out DIR    作る場所

作ったあと、ページの数、かかった時間、大きさ、先に表示する文の数（docs/design.md 4節の「先に表示する文」）を表示し、
build/gamen/sakusei.json に書く（tools/gamen_kensa.py が読む）。
質問項目のページは tools/build_tsukoku.py で、公開する画面とは別の場所（build/tsukoku/）に作る（docs/design.md 4節）。
"""
import collections
import json
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_suji as bs  # noqa: E402
import gamen  # noqa: E402
from gamen import E  # noqa: E402
import gamen_ronten as mr  # noqa: E402
import gamen_sagasu as gs  # noqa: E402

OUT = os.path.join(gamen.REPO, "build", "gamen")
TOOL_FILES = ("gamen.py", "gamen_ronten.py", "gamen_yoten.py", "gamen_tsukoku.py", "gamen_sagasu.py", "build_gamen.py",
              "build_tsukoku.py", "gamen_tsukai.py")
NAGAI = 600   # 1文が非常に長い発言として数える、文の字の数


def design_problems(G):
    """論点ノートの画面のツールと docs/design.md 3節の表が合うか（tools/build_suji.py の design_problems）。"""
    out = []
    for name in TOOL_FILES:
        p = os.path.join(HERE, name)
        with open(p, encoding="utf-8") as f:
            src = f.read()
        out += [f"{name}：{x}" for x in bs.design_problems(G.design, src, path=p)]
    return out


def gazo_utsusu(G, out, bubun):
    """論点のページで使った資料の表の層の画像を、入力（lock の版）から build/gamen/hyo/<計画>/<名前>.png に写す。→ (枚数, バイト)。
    bubun（--ids で一部だけ作るとき）でなければ、前に写した画像を消してから写す。"""
    import inputs
    d = os.path.join(out, "hyo")
    if not bubun and os.path.isdir(d):
        shutil.rmtree(d)
    inp = inputs.Inputs()
    n = size = 0
    for path in sorted(gamen.sou_gamen(G).tsukatta):
        b = inp.read_bytes(inputs.SP, path)
        dst = os.path.join(out, gamen.gazo_src(path))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "wb") as f:
            f.write(b)
        n += 1
        size += len(b)
    return dict(n=n, bytes=size)


def ronten_ids(G):
    """MCP の応答に issue がある論点（事項の表の順）。"""
    O = G.d["outou"]["issue"]
    return [i for i in G.jiko if f"issue={i}" in O or f"issue={i}&page=1" in O]


def top_insatsu(K, kk, per):
    """トップページの印刷だけの欄（ln-ipr。docs/design.md 4節の「トップページの印刷」）：探し方の「項目｜内容」の行、総合計画の分野
    （政策の柱ごとに、分野の番号と名前と論点の数。per は bunya_ichiran と同じ分野ごとの論点の数）、非公式であることと作成者の行。
    URL の字は data-ln-url を持ち、http か https で開いたときに、スクリプト（tools/gamen.py の TOP_SCRIPT）が開いている場所に替える。"""
    url = K.bun("gamen-kokai-url")
    rows = [gamen.gyo(K, "gamen-i-insatsu-page", url="\0", naiyo=f'<span data-ln-url="">{E(url)}</span>'),
            gamen.gyo(K, "gamen-i-insatsu-kotoba"), gamen.gyo(K, "gamen-i-insatsu-bunya"), gamen.gyo(K, "gamen-i-insatsu-id"),
            gamen.gyo(K, "gamen-i-insatsu-tsukai", url="\0", naiyo=f'<span data-ln-url="{gamen.ABOUT}">{E(url + gamen.ABOUT)}</span>')]
    hashira = []
    for hi, h in enumerate(kk["hashira"], 1):
        li = "".join(f'<li data-bunya="{E(x["no"])}"><span class="namae">{E(x["no"])} {E(x["name"])}</span>'
                     f'<span class="k">{E(K.bun("gamen-kazu", n=per.get(x["no"], 0)))}</span></li>' for x in h["bunya"])
        hashira.append(f'<div class="ln-iprp p{hi}"><h3><span class="no">{E(str(h["no"]))}</span>{E(h["name"])}</h3><ul>{li}</ul></div>')
    if gamen.INSATSU_AN:
        # 見本（tools/gamen.py の INSATSU_AN）：終わりの行を、3つの印刷で同じ「この印刷について」にする
        return (f'<div class="ln-pr ln-ipr" id="ln-ipr">{gamen.insatsu_hi_migi(K)}{gamen.dl(rows)}<h2>{E(K.bun("gamen-i-bunya"))}</h2>'
                f'<p class="ln-iprl">{E(K.bun("gamen-i-insatsu-kazu"))}</p><div class="ln-iprc">{"".join(hashira)}</div>'
                + gamen.insatsu_owari(K, [gamen.an_gyo("owari-kakunin")], hi=False).replace('class="ln-pr ln-prowari"', 'class="ln-prowari"') + '</div>')
    return (f'<div class="ln-pr ln-ipr" id="ln-ipr">{gamen.dl(rows)}<h2>{E(K.bun("gamen-i-bunya"))}</h2>'
            f'<p class="ln-iprl">{E(K.bun("gamen-i-insatsu-kazu"))}</p><div class="ln-iprc">{"".join(hashira)}</div>'
            f'<p class="ln-iprf">{E(K.bun("gamen-foot-sakusei"))}{E(K.bun("gamen-i-insatsu-kakunin"))}</p></div>')


def index_html(G, C, files, out):
    """トップページ（docs/design.md 4節の「トップページ」）：論点ノートが何かの文、検索の例の1行（検索の欄は上の帯）、
    総合計画の分野の一覧（分野の表示へのリンク）、論点ノートについての入口だけ。左のメニューは置かない。印刷だけの欄（4節の
    「トップページの印刷」）を本文の終わりに置く。"""
    from urllib.parse import quote
    K = G.K
    bas = C["basho"]
    SAGASU = gamen.SAGASU
    rei = "".join(f'<a href="{E(SAGASU + "?q=" + quote(q, safe=""))}">{E(t)}</a>' for t, q in gamen.rei(K))
    # 例の行の下に、論点の ID でも検索できることの補足の1行（sagasu-rei-id。2026-12-03 の依頼者の決定）
    form = (f'<p class="ln-irei"><span>{E(K.bun("sagasu-rei"))}</span>{rei}</p>'
            f'<p class="ln-hosoku ln-irei-id">{E(K.bun("sagasu-rei-id"))}</p>')
    # 分野ごとの論点の数（ページのある論点を重ねずに数える。docs/design.md 4節の「論点の数の数え方」。件数の順には並べない）
    per = collections.OrderedDict((no, set()) for no in C["bjun"])
    for i in files:
        for p in (bas[i]["p"] if i in bas else []):
            per[p["b"]].add(i)
    kazu = {k: len(v) for k, v in per.items()}
    ichiran = gamen.bunya_ichiran(K, C["kk"], kazu)
    about = (f'<ul class="ln-idx"><li><a href="{E(gamen.ABOUT)}#{gamen.ABOUT_ATO}"><span class="t">{E(K.bun("gamen-nav-about"))}</span>'
             f'<span class="d">{E(K.bun("gamen-i-about"))}</span></a></li></ul>')
    # 検索の欄と例の下に、使い方へのリンクを1行（docs/design.md 4節の「トップページ」。2026-12-02）
    tsukai = f'<p class="ln-itsukai"><a href="{E(gamen.ABOUT)}">{E(K.bun("gamen-i-tsukai"))}</a></p>'
    # 検索の欄は、本文の頭（題と1行の説明の下）に置き、上の帯には検索のボタンを置かない（docs/design.md 4節の「上の帯と検索の欄」）
    # 印刷だけの欄は、画面の分野の一覧と同じ数から作る（docs/design.md 4節の「トップページの印刷」。2026-12-04）
    body = (f'<p class="ln-ibun">{E(K.bun("gamen-i-bun"))}</p>' + gamen.kensaku_form(K, "q") + form + tsukai
            + f'<div class="ln-iview">{ichiran}</div>' + about + top_insatsu(K, C["kk"], kazu))
    return gamen.page(K, K.bun("gamen-i-title"), "", E(K.bun("gamen-i-dai")), body, current="index.html", kensaku=False,
                      notice=gamen.hikoshiki(K), body_cls="ln-ip", head=gamen.top_hako_css(K))


def tsukai_html(G, ichi, hyo, ato):
    """使い方のページの前半（docs/design.md 4節の「使い方」）：はじめの文と、節ごとの画面の画像（番号の印を重ねる）と、番号と内容の行。
    文は表 docs/gamen-tsukai.tsv から、画像の大きさと印の位置は ichi（tools/gamen_tsukai.py の ichi.json）から読む。
    ato は、後半の節の id → 題（列 href の行の、行き先の名前）。→ (本文の HTML, [(節の id, 題)])"""
    import gamen_tsukai as gt
    K = G.K
    gz = ichi.get("gazo", {})
    nai = sorted(set(hyo.gazo) - set(gz))
    if nai:
        raise SystemExit(f"止めた：{gt.DIR}/{gt.ICHI} に無い画像：{nai}（tools/gamen_tsukai.py で撮り直す）")

    def naiyo(r):
        t = r["naiyo"]
        if " → " in t:
            h = '<ol class="ln-tejun">' + "".join(f"<li>{E(x)}</li>" for x in t.split(" → ")) + "</ol>"
        else:
            h = E(t)
        if r["href"]:
            i = r["href"].lstrip("#")
            if i not in ato:
                raise SystemExit(f"止めた：docs/gamen-tsukai.tsv の href の行き先 {r['href']} が、後半の節に無い")
            h += f'（<a href="#{E(i)}">{E(ato[i])}</a>）'
        return h

    def gyo(rows):
        out = []
        for r in rows:
            mae = f'<span class="ln-tn">{gt.maru(r["n"])}</span>' if r["n"] else ""
            out.append((mae + E(r["koumoku"]), naiyo(r), True))
        return gamen.dl(out) if out else ""

    body, menu = [f'<p class="ln-ibun">{E(hyo.hajime)}</p>'], []
    for no in sorted(hyo.setsu, key=int):
        dai = hyo.setsu[no]["koumoku"]
        sid = f"t-{no}"
        inner = []
        for g in hyo.gazo_of(no):
            v = gz[g]
            src = E(v["file"])
            mk = "".join(f'<span class="ln-tm" style="left:{m["x"]}%;top:{m["y"]}%" aria-hidden="true">{gt.maru(m["n"])}</span>'
                         for m in v["shirushi"])
            hiro = " ln-hiro" if v["w"] > gt.HIRO else ""
            inner.append(f'<figure class="ln-tg"><div class="ln-tgw{hiro}"><a href="{src}" target="_blank" rel="noopener">'
                         f'<img src="{src}" width="{v["w"]}" height="{v["h"]}" loading="lazy" alt="{E(K.bun("gamen-tg-alt", setsu=dai))}">'
                         f'<span class="ln-sr">{E(gamen.NEWTAB)}</span></a>{mk}</div></figure>')
            inner.append(gyo([r for r in hyo.gyo if r["gazo"] == g]))
        inner.append(gyo([r for r in hyo.gyo if r["setsu"] == no and not r["gazo"]]))
        t = K.bun("gamen-tg-midashi", n=no, dai=dai)
        body.append(gamen.sec(sid, t, "", "".join(inner), cls="ln-tsec"))
        menu.append((sid, t))
    return "".join(body), menu


def about_html(G, ichi, hyo=None):
    """使い方（about.html。docs/design.md 4節の「使い方」）。前半は使い方（tsukai_html）、後半は h2「論点ノートについて」の下に、
    節ごとにたたんだ欄（初めは全部たたむ。URL の # でその節を指すと開く）。後半の文は docs/design.md の定型文と、3節の対応の表の
    目印の言葉から読む。ichi は tools/gamen_tsukai.py の ichi.json、hyo は docs/gamen-tsukai.tsv（無ければ読む）。"""
    import gamen_tsukai as gt
    hyo = hyo or gt.Hyo()
    K, T = G.K, G.taio
    F = gamen.Fuda(G)  # noqa: F841（新しいタブの読み上げの字を docs/design.md から入れる）
    url, owner = gamen.github_base(K)
    H = gamen.han()

    dl = gamen.dl
    an = T["事項の表 jotai が「案」"]
    c_a = gamen.a_ext(f"{url}/commit/{H['commit']}", E(H["commit"][:12])) + (E(K.bun("gamen-ab-han-henko")) if H["henko"] else "")
    lic_url = f"{url}/blob/{H['commit']}/LICENSE-DATA.md"
    repos = "<ul>" + "".join("<li>" + K.bun("gamen-ab-han-repo", repo=E(r), sha=gamen.a_ext(f"{owner}/{r}/tree/{sha}", E(sha[:12]))) + "</li>"
                             for r, sha in H["lock"]) + "</ul>"

    # 検索のしかたと並び（小見出しと箇条書き）
    def ul(*xs):
        return "<ul>" + "".join(f"<li>{x}</li>" for x in xs) + "</ul>"
    hani = ul(E(K.bun("gamen-ab-hani-1")) + ul(E(K.bun("gamen-ab-hani-2")), E(K.bun("gamen-ab-hani-3")), E(K.bun("gamen-ab-hani-4")),
                                                E(K.bun("gamen-ab-hani-5")), E(K.bun("gamen-ab-hani-6"))),
              E(K.bun("gamen-ab-hani-7")), E(K.bun("gamen-ab-hani-8")))
    kensaku = (f'<h3 class="ln-h3">{E(K.bun("gamen-ab-h-wake"))}</h3>'
               + ul(E(K.bun("gamen-ab-wake-1")), E(K.bun("gamen-ab-wake-2")), E(K.bun("gamen-ab-wake-3")))
               + f'<h3 class="ln-h3">{E(K.bun("gamen-ab-h-hani"))}</h3>' + hani
               + f'<h3 class="ln-h3">{E(K.bun("gamen-ab-h-narabi"))}</h3>'
               + ul(E(K.bun("gamen-ab-narabi-1")), E(K.bun("gamen-ab-narabi-2")), E(K.bun("gamen-ab-narabi-3")), E(K.bun("gamen-ab-narabi-4")),
                    E(K.bun("gamen-ab-narabi-5")), E(K.bun("gamen-ab-narabi-6")), E(K.bun("gamen-ab-narabi-7")), E(K.bun("gamen-ab-narabi-8"))))
    lic = K.bun("gamen-ab-sk-4")
    ren = K.bun("gamen-ab-sk-5")
    # 後半の節（docs/design.md 4節の「使い方」。2026-12-02 に、前の「使い方」の節を前半に移した）。どの節も「項目｜内容」の行か、短い箇条書き
    secs = [
        ("s-toha", K.bun("gamen-ab-h-toha"), f'<p>{E(K.bun("gamen-ab-toha"))}</p>' + dl([gamen.gyo(K, "gamen-ab-toha-mcp"),
                                                                                      gamen.gyo(K, "gamen-ab-tg-4")])),
        ("s-tsukuri", K.bun("gamen-ab-h-tsukuri"), dl([gamen.gyo(K, "gamen-ab-tk-1"), gamen.gyo(K, "gamen-ab-tk-2"), gamen.gyo(K, "gamen-ab-tk-3"), gamen.gyo(K, "gamen-ab-tk-4"),
                                                       gamen.gyo(K, "gamen-ab-tk-5"), gamen.gyo(K, "gamen-ab-tk-6")])),
        ("s-mikata", K.bun("gamen-ab-h-mikata"), dl([
            gamen.gyo(K, "gamen-ab-mk-itchi"), gamen.gyo(K, "gamen-sx-ikkai"), gamen.gyo(K, "gamen-sx-hito-m"), gamen.gyo(K, "gamen-sx-an-m", an=an),
            gamen.gyo(K, "gamen-sx-bubun"), gamen.gyo(K, "gamen-ab-mk-yoten"), gamen.gyo(K, "gamen-ab-mk-futoji"), gamen.gyo(K, "gamen-ab-mk-sentaku"),
            gamen.gyo(K, "gamen-ab-mk-kensu"), gamen.gyo(K, "gamen-ab-mk-shitsumon"), gamen.gyo(K, "gamen-ab-mk-kasho"), gamen.gyo(K, "gamen-sx-kensu"),
            gamen.gyo(K, "gamen-ab-mk-obi"), gamen.gyo(K, "gamen-ab-mk-bunya"), *([gamen.an_gyo("ab-mk-mezasu")] if gamen.INSATSU_AN else []), gamen.gyo(K, "gamen-sx-group"), gamen.gyo(K, "gamen-sx-bango"),
            gamen.gyo(K, "gamen-ab-mk-shiryo"), gamen.gyo(K, "gamen-ab-mk-kankei"), gamen.gyo(K, "gamen-ab-mk-gikai"),
            gamen.gyo(K, "gamen-sx-gaku"), gamen.gyo(K, "gamen-sx-shihyo"), gamen.gyo(K, "gamen-ab-mk-hyo"), gamen.gyo(K, "gamen-ab-mk-hyo-ai2"),
            gamen.gyo(K, "gamen-ab-mk-hyo-hito"), gamen.gyo(K, "gamen-ab-mk-hyo-link"), gamen.gyo(K, "gamen-ab-mk-hyo-mitei"),
            gamen.gyo(K, "gamen-ab-mk-hyo-gazo"), gamen.gyo(K, "gamen-sx-r"),
            gamen.gyo(K, "gamen-sx-sankaku")])),
        ("s-kensaku", K.bun("gamen-ab-h-kensaku"), kensaku),
        ("s-shiryo", K.bun("gamen-ab-h-shiryo"), dl([gamen.gyo(K, "gamen-ab-sr-1"), gamen.gyo(K, "gamen-ab-sr-2"), gamen.gyo(K, "gamen-ab-sr-3"),
                                                     gamen.gyo(K, "gamen-ab-sr-4"), gamen.gyo(K, "gamen-ab-sr-5")])),
        ("s-chui", K.bun("gamen-ab-h-chui"), dl([gamen.gyo(K, "gamen-ab-ch-1"), gamen.gyo(K, "gamen-ab-ch-2"), gamen.gyo(K, "gamen-ab-ch-3"), gamen.gyo(K, "gamen-ab-ch-5"),
                                                 gamen.gyo(K, "gamen-ab-ch-4", naiyo=f'<a href="#s-renraku">{E(K.bun("gamen-ab-ch-4").partition("｜")[2])}</a>')])),
        ("s-renraku", K.bun("gamen-ab-h-sakusei"), dl([
            gamen.gyo(K, "gamen-ab-sk-1"), gamen.gyo(K, "gamen-ab-sk-2"), gamen.gyo(K, "gamen-ab-sk-3"),
            gamen.gyo(K, "gamen-ab-sk-4", naiyo=E(lic.partition("｜")[2]) + "（" + gamen.a_ext(lic_url, E(K.bun("gamen-ab-license-link"))) + "）"),
            gamen.gyo(K, "gamen-ab-sk-7"),
            gamen.gyo(K, "gamen-ab-sk-5", naiyo=E(ren.partition("｜")[2]) + "（" + gamen.a_ext(f"{url}/issues", E(K.bun("gamen-ab-renraku-link"))) + "）"),
            gamen.gyo(K, "gamen-ab-sk-6")])),
        ("s-han", K.bun("gamen-ab-h-han"), dl([gamen.gyo(K, "gamen-ab-hn-hi", hi=H["hi"]), gamen.gyo(K, "gamen-ab-hn-commit", commit="\0", naiyo=c_a),
                                               gamen.gyo(K, "gamen-ab-hn-nyuryoku", repos="\0", naiyo=repos)])),
    ]
    mae, menu = tsukai_html(G, ichi, hyo, {i: t for i, t, _ in secs})
    ato = "".join(f'<details class="ln-abd" id="{i}"><summary><h3 class="ln-h3">{E(t)}</h3></summary><div class="in">{c}</div></details>'
                  for i, t, c in secs)
    body = mae + gamen.sec(gamen.ABOUT_ATO, K.bun("gamen-nav-about"), "", ato, cls="ln-abt")

    def li(xs):
        return "<ul>" + "".join(f'<li><a href="#{i}" data-spy="1" data-ima="{E(t)}">{E(t)}</a></li>' for i, t in xs) + "</ul>"
    side = gamen.side(K, [(K.bun("gamen-nav-tsukai"), li(menu)), (K.bun("gamen-nav-about"), li([(i, t) for i, t, _ in secs]))],
                      K.bun("gamen-side-page"), menu[0][1])
    crumb = (f'<nav class="ln-crumb" aria-label="{E(K.bun("gamen-crumb-aria"))}"><ol><li><a href="index.html">'
             f'{E(K.bun("gamen-app"))}</a></li></ol></nav>')
    return gamen.page(K, K.bun("gamen-nav-tsukai"), "", E(K.bun("gamen-nav-tsukai")), body,
                      current=gamen.ABOUT, crumb=crumb, side=side)


def kaku_index(G, C, out):
    files = {i: f"ronten-{i}.html" for i in ronten_ids(G) if os.path.exists(os.path.join(out, f"ronten-{i}.html"))}
    with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as f:
        f.write(index_html(G, C, files, out))


def yoten_kazu(H, nagai=NAGAI):
    """先に表示する文の集計：(a) 先に表示する文が1つも無い発言、(b) 選ばない文の形に当たって、選べる文が残らない発言、
    (c) 1文が非常に長い（nagai 字を超える文がある）発言、(d) 受けの文だけで、同じ側にほかの発言があるので先に表示しなかった発言
    （docs/design.md 4節の「受けの文だけの発言」）。→ Counter と例。"""
    import gamen_yoten as gy
    c, rei = collections.Counter(), collections.defaultdict(list)
    for h, sel0, sel in H.zen:
        c["hatsugen"] += 1
        kata = gy.bun_kata(h)
        if not sel:
            c["a"] += 1
            rei["a"].append(h.sid)
        if all(k["nozoku"] for k in kata):
            c["b"] += 1
            rei["b"].append(h.sid)
        if any(len(s) > nagai for _, _, s in h.bun):
            c["c"] += 1
            rei["c"].append(h.sid)
    for h in H.kakushi:
        c["d"] += 1
        rei["d"].append(h.sid)
    # (e) 受けの文だけで表示し、ほかの部分を掲載している論点を添えた発言、(f) 添えられなかった発言
    # （docs/design.md 4節の「受けの文だけの発言の続きの場所」）
    for sid, ids in H.hoka_soeta:
        c["e"] += 1
        rei["e"].append(f"{sid}→{';'.join(ids)}")
    for sid, ps, zen in H.hoka_nashi:
        c["f"] += 1
        rei["f"].append(f"{sid}（掲載 {';'.join(p or '-' for p in ps)}／掲載のある部分 {';'.join(p or '-' for p in zen)}）")
    return c, rei


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--ids", default="")
    a = ap.parse_args(argv)
    out = os.path.abspath(a.out)
    t0 = time.time()
    G = gamen.Data()
    pr = design_problems(G)
    if pr:
        raise SystemExit("止めた：docs/design.md 3節の表との対応\n" + "\n".join(pr))
    C = gs.keisan(G)
    bas = C["basho"]
    t1 = time.time()
    all_ids = ronten_ids(G)
    ids = [i for i in a.ids.split(",") if i] or all_ids
    bad = [i for i in ids if i not in all_ids]
    if bad:
        raise SystemExit(f"止めた：MCP の応答に無い論点：{bad}")
    if not a.ids and os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out, exist_ok=True)
    shutil.copyfile(gamen.CSS_PATH, os.path.join(out, gamen.CSS_NAME))
    with open(os.path.join(out, gamen.JS_NAME), "w", encoding="utf-8") as f:
        f.write(gamen.SCRIPT)
    os.makedirs(os.path.join(out, gamen.ZEN_DIR), exist_ok=True)
    files = {i: f"ronten-{i}.html" for i in ids}
    kiroku = dict(ronten={}, yoten=collections.Counter(), yoten_rei={}, tomatta=[])
    yrei = collections.defaultdict(list)
    for i in ids:
        t = time.time()
        R = mr.Ronten(G, i, files, bas, zen_soto=True, C=C)
        h = R.html()
        with open(os.path.join(out, files[i]), "w", encoding="utf-8") as f:
            f.write(h)
        zj = R.zen_js()
        zp = os.path.join(out, gamen.ZEN_DIR, f"ronten-{i}.js")
        if zj is not None:
            with open(zp, "w", encoding="utf-8") as f:
                f.write(zj)
        elif os.path.exists(zp):
            os.remove(zp)
        kiroku["ronten"][i] = dict(bytes=len(h.encode()), zen=len(zj.encode()) if zj else 0, sec=round(time.time() - t, 3))
        if R.yoten is not None:
            c, rei = yoten_kazu(R.yoten)
            kiroku["yoten"].update(c)
            for k, v in rei.items():
                yrei[k] += [f"{i}:{x}" for x in v]
    # 資料の表の層の画像（docs/design.md 4節。2026-12-01）：論点のページで使った画像だけを、入力から build/gamen/hyo/ に写す
    kiroku["gazo"] = gazo_utsusu(G, out, a.ids)
    t2 = time.time()
    gs.kaku(C, os.path.join(out, "sagasu.html"), out)
    t3 = time.time()
    kaku_index(G, C, out)
    # 使い方の画面の画像（docs/design.md 4節の「使い方の画面の画像」）：作った画面を撮ってから、使い方のページを作る。
    # --ids で一部だけ作るときは、撮る画面が無ければ、前に撮った画像と ichi.json を使う
    import gamen_tsukai as gt
    hyo = gt.Hyo()
    if not a.ids or all(os.path.exists(os.path.join(out, r["page"].split("?")[0].split("#")[0])) for r in hyo.gazo.values()):
        ichi = gt.satsuei(out, hyo)
    else:
        ichi = gt.yomu_ichi(out)
    kiroku["tsukai"] = dict(n=len(ichi["gazo"]), bytes=sum(v["bytes"] for v in ichi["gazo"].values()))
    with open(os.path.join(out, gamen.ABOUT), "w", encoding="utf-8") as f:
        f.write(about_html(G, ichi, hyo))
    kiroku["yoten_rei"] = {k: (v if k == "f" else v[:20]) for k, v in yrei.items()}
    sizes = {fn: os.path.getsize(os.path.join(out, fn)) for fn in os.listdir(out) if os.path.isfile(os.path.join(out, fn))}
    zdir = os.path.join(out, gamen.ZEN_DIR)
    zsizes = {fn: os.path.getsize(os.path.join(zdir, fn)) for fn in os.listdir(zdir)}
    big = max(((kiroku["ronten"][i]["bytes"], i) for i in ids), default=(0, ""))
    kiroku["jikan"] = dict(junbi=round(t1 - t0, 1), ronten=round(t2 - t1, 1), sagasu=round(t3 - t2, 1),
                           zenbu=round(time.time() - t0, 1))
    zbig = max(((kiroku["ronten"][i]["zen"], i) for i in ids), default=(0, ""))
    kiroku["ookisa"] = dict(files=len(sizes) + len(zsizes) + kiroku["gazo"]["n"],
                            goukei=sum(sizes.values()) + sum(zsizes.values()) + kiroku["gazo"]["bytes"],
                            gazo=kiroku["gazo"],
                            ronten=sum(v for k, v in sizes.items() if k.startswith("ronten-")),
                            zen=dict(files=len(zsizes), goukei=sum(zsizes.values()), ichiban=dict(id=zbig[1], bytes=zbig[0])),
                            ichiban=dict(id=big[1], bytes=big[0]), sagasu=sizes.get("sagasu.html"),
                            honbun=sizes.get(gs.HONBUN_NAME), hitotsu=sizes.get(gs.HITOTSU_NAME), css=sizes.get(gamen.CSS_NAME),
                            js=sizes.get(gamen.JS_NAME))
    with open(os.path.join(out, "sakusei.json"), "w", encoding="utf-8") as f:
        json.dump(kiroku, f, ensure_ascii=False, indent=1)
    oo = kiroku["ookisa"]
    print(f"ronten-*.html {len(ids)}、ファイル {oo['files']}、合計 {oo['goukei']:,} バイト"
          f"（ronten-*.html {oo['ronten']:,}。いちばん大きいもの {big[1]} {big[0]:,}）")
    print(f"{gamen.ZEN_DIR}/ronten-*.js {oo['zen']['files']}、合計 {oo['zen']['goukei']:,}"
          f"（いちばん大きいもの {zbig[1]} {zbig[0]:,}）")
    print(f"sagasu.html {sizes.get('sagasu.html', 0):,}、本文のデータ {sizes.get(gs.HONBUN_NAME, 0):,}、"
          f"1つに収めた形 {sizes.get(gs.HITOTSU_NAME, 0):,}")
    print(f"hyo/ の表の画像 {kiroku['gazo']['n']}、合計 {kiroku['gazo']['bytes']:,} バイト")
    print(f"{gt.DIR}/ の使い方の画面の画像 {kiroku['tsukai']['n']}、合計 {kiroku['tsukai']['bytes']:,} バイト")
    print("時間（秒）", kiroku["jikan"])
    y = kiroku["yoten"]
    print(f"先に表示する文：発言 {y['hatsugen']}、(a) 1つも無い {y['a']}、(b) 選ばない文の形だけ {y['b']}、"
          f"(c) {NAGAI}字を超える文がある {y['c']}、(d) 受けの文だけで先に表示しなかった {y['d']}、"
          f"(e) 受けの文だけで、ほかの部分を掲載している論点を添えた {y['e']}、(f) 添えられなかった {y['f']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
