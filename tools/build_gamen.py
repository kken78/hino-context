"""論点ノートの画面（docs/design.md 4節の「論点ノートの画面」）を作る：全部の論点のページ、論点を探す（本文の検索用のデータを
含む）、目次、ページの CSS。生成物は build/gamen/ に作り、コミットしない。

  python3 -B tools/build_gamen.py              全部を作る
  python3 -B tools/build_gamen.py --ids a,b    論点のページを、指定した論点だけ作る（ほかのページは作らない。試すとき）
  python3 -B tools/build_gamen.py --out DIR    作る場所

作ったあと、ページの数、かかった時間、大きさ、先に表示する文の数（docs/design.md 4節の「先に表示する文」）を表示し、
build/gamen/sakusei.json に書く（tools/gamen_kensa.py が読む）。
質問項目のページは tools/build_tsukoku.py で作る（目次は、そのときに作り直す）。
"""
import collections
import glob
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


def tsukoku_files(out):
    return sorted(os.path.basename(p) for p in glob.glob(os.path.join(out, "tsukoku-*.html")))


def index_html(G, C, files, out):
    """目次：論点を探すと質問項目のページへの入口と、総合計画の分野ごとの論点のページの一覧（分野ごとにたたむ）。"""
    K = G.K
    bas = C["basho"]
    an = G.taio["事項の表 jotai が「案」"]
    cards = [("sagasu.html", K.bun("gamen-nav-sagasu"), K.bun("gamen-i-sagasu"))]
    for fn in tsukoku_files(out):
        with open(os.path.join(out, fn), encoding="utf-8") as f:
            h = f.read()
        t = h[h.index('<h1 class="portal-title">') + 25:h.index("</h1>")]
        cards.append((fn, t, K.bun("gamen-i-tsukoku-rei") if fn == "tsukoku-rei.html" else K.bun("gamen-i-tsukoku")))
    li = "".join(f'<li><a href="{E(h)}"><span class="t">{t}</span><span class="d">{E(d)}</span></a></li>'
                 if h.startswith("tsukoku-") else
                 f'<li><a href="{E(h)}"><span class="t">{E(t)}</span><span class="d">{E(d)}</span></a></li>' for h, t, d in cards)
    # 分野ごと（総合計画の体系の順）。論点は、分野の中の置き先の順
    per = collections.OrderedDict((no, []) for no in C["bjun"])
    nashi = []
    for r in C["R0"]:
        i = r["id"]
        if i not in files:
            continue
        ps = bas[i]["p"] if i in bas else []
        if not ps:
            nashi.append(i)
        for p in ps:
            if i not in per[p["b"]]:
                per[p["b"]].append(i)

    def a(i):
        n = bas[i]["n"] + (an if bas[i]["an"] else "")
        # 計画の章立てに該当する論点は、計画の名前を添える（docs/design.md 4節の「論点の名前に添える計画の名前」）
        return f'<li><a class="namae" href="{E(files[i])}">{E(n)}{G.kei_soe(i)}</a></li>'
    det = []
    for no, ids in per.items():
        if not ids:
            continue
        b = C["bunya_info"][no]
        hi = C["bunya_hashira"][no] + 1
        det.append(f'<details class="ln-more"><summary><span class="pm p{hi}"><span class="no">{E(no)}</span><span class="namae">{E(b["name"])}</span></span>'
                   f'<span class="ln-cnt">{E(K.bun("gamen-kazu", n=len(ids)))}</span></summary>'
                   f'<ul class="ln-list ln-idxl">{"".join(a(i) for i in ids)}</ul></details>')
    if nashi:
        det.append(f'<details class="ln-more"><summary>{E(K.bun("gamen-i-ronten-nashi"))}'
                   f'<span class="ln-cnt">{E(K.bun("gamen-kazu", n=len(nashi)))}</span></summary>'
                   f'<ul class="ln-list ln-idxl">{"".join(a(i) for i in nashi)}</ul></details>')
    body = (f'<ul class="ln-idx">{li}</ul>'
            + f'<div id="s-tsukoku"></div>'
            + gamen.sec("s-ronten", K.bun("gamen-i-ronten"), K.bun("gamen-kazu", n=len(files)),
                        f'<p class="ln-lead">{E(K.bun("gamen-i-ronten-setsumei"))}</p>' + "".join(det)))
    return gamen.page(K, K.bun("gamen-i-title"), K.bun("gamen-area-index"), E(K.bun("gamen-i-dai")), body, current="index.html",
                      lead=E(K.bun("gamen-i-bun")), notice=K.bun("mcp-atama"))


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
        R = mr.Ronten(G, i, files, bas, zen_soto=True)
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
    kiroku["yoten_rei"] = {k: v[:20] for k, v in yrei.items()}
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
          f"(c) {NAGAI}字を超える文がある {y['c']}、(d) 受けの文だけで先に表示しなかった {y['d']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
