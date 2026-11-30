"""質問項目のページ（docs/design.md 4節の「論点ノートの画面」の「質問項目のページ」）を作る。

  python3 -B tools/build_tsukoku.py <通告の表> <質問項目と論点の表> [--name NAME] [--out DIR]
  python3 -B tools/build_tsukoku.py --rei [--out DIR]     試作の例（令和8年6月定例会議の一般質問）

通告の表は TSV（列 kaigi・giin・n・title・yoshi・bunya）、質問項目と論点の表は TSV（列 n・ronten・yomi）。形は
docs/design.md 4節。ページは build/gamen/tsukoku-<NAME>.html（例は tsukoku-rei.html）。論点のページへのリンクは、
同じフォルダに論点のページがある論点にだけ付ける（先に tools/build_gamen.py を動かす）。作ったあと、目次を作り直す。
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_gamen as bg  # noqa: E402
import gamen  # noqa: E402
import gamen_sagasu as gs  # noqa: E402
import gamen_tsukoku as gt  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("tsuuchi", nargs="?")
    ap.add_argument("ronten", nargs="?")
    ap.add_argument("--rei", action="store_true")
    ap.add_argument("--name", default="")
    ap.add_argument("--out", default=bg.OUT)
    a = ap.parse_args(argv)
    out = os.path.abspath(a.out)
    G = gamen.Data()
    pr = bg.design_problems(G)
    if pr:
        raise SystemExit("止めた：docs/design.md 3節の表との対応\n" + "\n".join(pr))
    if a.rei:
        T = gt.rei_tsuuchi(G)
        name = "rei"
    else:
        if not (a.tsuuchi and a.ronten):
            raise SystemExit("止めた：2つの表（通告の表と、n・ronten・yomi の表）を指定する（例は --rei）")
        T = gt.yomu_tsuuchi(G, a.tsuuchi, a.ronten)
        name = a.name or os.path.splitext(os.path.basename(a.tsuuchi))[0]
    if not re.fullmatch(r"[a-z0-9-]+", name):
        raise SystemExit(f"止めた：ページの名前は英小文字・数字・「-」だけにする（{name}）")
    os.makedirs(out, exist_ok=True)
    C = gs.keisan(G)
    files = {i: f"ronten-{i}.html" for i in gt.ronten_ids(T) if os.path.exists(os.path.join(out, f"ronten-{i}.html"))}
    fn = f"tsukoku-{name}.html"
    P = gt.Tsukoku(G, T, files, C["basho"], fn)
    h = P.html()
    with open(os.path.join(out, fn), "w", encoding="utf-8") as f:
        f.write(h)
    bg.kaku_index(G, C, out)
    print(fn, len(h.encode()), "バイト", "n", len(T.dais), "ronten", len(gt.ronten_ids(T)), "ronten-*.html", len(files))
    return 0


if __name__ == "__main__":
    sys.exit(main())
