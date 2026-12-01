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
              "build_tsukoku.py")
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


def ronten_ids(G):
    """MCP の応答に issue がある論点（事項の表の順）。"""
    O = G.d["outou"]["issue"]
    return [i for i in G.jiko if f"issue={i}" in O or f"issue={i}&page=1" in O]


def index_html(G, C, files, out):
    """トップページ（docs/design.md 4節の「トップページ」）：論点ノートが何かの文、検索の例の1行（検索の欄は上の帯）、
    総合計画の分野の一覧（分野の表示へのリンク）、論点ノートについての入口だけ。左のメニューは置かない。"""
    from urllib.parse import quote
    K = G.K
    bas = C["basho"]
    SAGASU = gamen.SAGASU
    rei = "".join(f'<a href="{E(SAGASU + "?q=" + quote(w, safe=""))}">{E(w)}</a>'
                  for w in (K.bun("sagasu-rei-1"), K.bun("sagasu-rei-2"), K.bun("sagasu-rei-3")))
    form = f'<p class="ln-irei"><span>{E(K.bun("sagasu-rei"))}</span>{rei}</p>'
    # 分野ごとの論点の数（ページのある論点を重ねずに数える。docs/design.md 4節の「論点の数の数え方」。件数の順には並べない）
    per = collections.OrderedDict((no, set()) for no in C["bjun"])
    for i in files:
        for p in (bas[i]["p"] if i in bas else []):
            per[p["b"]].add(i)
    ichiran = gamen.bunya_ichiran(K, C["kk"], {k: len(v) for k, v in per.items()})
    about = (f'<ul class="ln-idx"><li><a href="{E(gamen.ABOUT)}"><span class="t">{E(K.bun("gamen-nav-about"))}</span>'
             f'<span class="d">{E(K.bun("gamen-i-about"))}</span></a></li></ul>')
    body = form + f'<div class="ln-iview">{ichiran}</div>' + about
    return gamen.page(K, K.bun("gamen-i-title"), "", E(K.bun("gamen-i-dai")), body, current="index.html",
                      lead=E(K.bun("gamen-i-bun")))


def about_html(G):
    """論点ノートについて（docs/design.md 4節）。文は docs/design.md の定型文と、3節の対応の表の目印の言葉から読む。"""
    K, T = G.K, G.taio
    F = gamen.Fuda(G)
    url, owner = gamen.github_base(K)
    H = gamen.han()

    def ps(*xs):
        return "".join(f"<p>{E(x)}</p>" for x in xs)
    an = T["事項の表 jotai が「案」"]
    # 「生成AIの判断：2回とも」の印は表示しないので、印の無いものの意味を文で書く（docs/design.md 4節の「生成AIの判断の目印」）
    mejirushi = [(T["質問と事項の対応の表 yomi が「1回だけ」"], K.bun("gamen-ab-ikkai")),
                 (K.bun("shitsumon-kakutei"), K.bun("gamen-ab-hito")),
                 (an, K.bun("sagasu-an-setsumei", an=an))]
    dl = "".join(f'<dt>{F.mark(w) if w in F.words else E(w)}</dt><dd>{E(t)}</dd>' for w, t in mejirushi)
    han = [K.bun("gamen-ab-han-commit", commit="\0").split("\0")]
    c_a = gamen.a_ext(f"{url}/commit/{H['commit']}", E(H["commit"][:12]))
    lic_url = f"{url}/blob/{H['commit']}/LICENSE-DATA.md"
    han_h = (f'<li>{E(han[0][0])}{c_a}{E(han[0][1])}{E(K.bun("gamen-ab-han-henko")) if H["henko"] else ""}</li>'
             f'<li>{E(K.bun("gamen-ab-han-hi", hi=H["hi"]))}</li>'
             f'<li>{E(K.bun("gamen-ab-han-nyuryoku"))}<ul>'
             + "".join("<li>" + K.bun("gamen-ab-han-repo", repo=E(r), sha=gamen.a_ext(f"{owner}/{r}/tree/{sha}", E(sha[:12]))) + "</li>"
                       for r, sha in H["lock"]) + "</ul></li>")
    # 検索のしかたと並び（docs/design.md 4節の「論点ノートについて」。小見出しと箇条書き。2026-12-01）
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
    body = "".join([
        gamen.sec("s-sakusei", K.bun("gamen-ab-h-sakusei"), "",
                  ps(K.bun("gamen-hikoshiki-nagai"), K.bun("gamen-ab-sakusei"), K.bun("gamen-ab-kensaku"), K.bun("gamen-i-bun-mcp"))),
        gamen.sec("s-kensaku", K.bun("gamen-ab-h-kensaku"), "", kensaku),
        gamen.sec("s-mokuteki", K.bun("gamen-ab-h-mokuteki"), "",
                  ps(K.bun("gamen-ab-mokuteki-1"), K.bun("gamen-ab-mokuteki-2"), K.bun("gamen-ab-mokuteki-3"))),
        gamen.sec("s-shiryo", K.bun("gamen-ab-h-shiryo"), "",
                  ps(K.bun("gamen-foot-shutten"), K.bun("gamen-ab-shiryo"), K.bun("gamen-ab-link"), K.bun("gamen-foot-tsukurikata"))),
        gamen.sec("s-mikata", K.bun("gamen-ab-h-mikata"), "",
                  ps(K.bun("gamen-ab-itchi")) + f'<dl class="ln-abdl">{dl}</dl>'
                  + ps(K.bun("gamen-ab-obi"), K.bun("sagasu-annai-2"), K.bun("gamen-ab-kensu"), K.bun("gamen-ab-bango"), K.bun("sagasu-hantei"), K.bun("sagasu-group-setsumei"),
                       K.bun("gamen-kazu-setsumei"))),
        gamen.sec("s-chui", K.bun("gamen-ab-h-chui"), "", ps(K.bun("gamen-ab-chui-1"), K.bun("gamen-ab-chui-2"))),
        gamen.sec("s-license", K.bun("gamen-ab-h-license"), "",
                  ps(K.bun("gamen-foot-license"))
                  + f'<p>{gamen.a_ext(lic_url, E(K.bun("gamen-ab-license-link")))}</p>'),
        gamen.sec("s-renraku", K.bun("gamen-ab-h-renraku"), "",
                  ps(K.bun("gamen-ab-renraku")) + f'<p>{gamen.a_ext(f"{url}/issues", E(K.bun("gamen-ab-renraku-link")))}</p>'),
        gamen.sec("s-han", K.bun("gamen-ab-h-han"), "", f'<ul class="ln-abhan">{han_h}</ul>'),
    ])
    crumb = (f'<nav class="ln-crumb" aria-label="{E(K.bun("gamen-crumb-aria"))}"><ol><li><a href="index.html">'
             f'{E(K.bun("gamen-app"))}</a></li></ol></nav>')
    return gamen.page(K, K.bun("gamen-nav-about"), "", E(K.bun("gamen-nav-about")), body,
                      current=gamen.ABOUT, lead=E(K.bun("gamen-ab-lead")), crumb=crumb)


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
    t2 = time.time()
    gs.kaku(C, os.path.join(out, "sagasu.html"), out)
    t3 = time.time()
    kaku_index(G, C, out)
    with open(os.path.join(out, gamen.ABOUT), "w", encoding="utf-8") as f:
        f.write(about_html(G))
    kiroku["yoten_rei"] = {k: (v if k == "f" else v[:20]) for k, v in yrei.items()}
    sizes = {fn: os.path.getsize(os.path.join(out, fn)) for fn in os.listdir(out) if os.path.isfile(os.path.join(out, fn))}
    zdir = os.path.join(out, gamen.ZEN_DIR)
    zsizes = {fn: os.path.getsize(os.path.join(zdir, fn)) for fn in os.listdir(zdir)}
    big = max(((kiroku["ronten"][i]["bytes"], i) for i in ids), default=(0, ""))
    kiroku["jikan"] = dict(junbi=round(t1 - t0, 1), ronten=round(t2 - t1, 1), sagasu=round(t3 - t2, 1),
                           zenbu=round(time.time() - t0, 1))
    zbig = max(((kiroku["ronten"][i]["zen"], i) for i in ids), default=(0, ""))
    kiroku["ookisa"] = dict(files=len(sizes) + len(zsizes), goukei=sum(sizes.values()) + sum(zsizes.values()),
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
    print("時間（秒）", kiroku["jikan"])
    y = kiroku["yoten"]
    print(f"先に表示する文：発言 {y['hatsugen']}、(a) 1つも無い {y['a']}、(b) 選ばない文の形だけ {y['b']}、"
          f"(c) {NAGAI}字を超える文がある {y['c']}、(d) 受けの文だけで先に表示しなかった {y['d']}、"
          f"(e) 受けの文だけで、ほかの部分を掲載している論点を添えた {y['e']}、(f) 添えられなかった {y['f']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
