"""質問項目のページ（docs/design.md 4節の「論点ノートの画面」の「質問項目のページ」）を作る。

  python3 -B tools/build_tsukoku.py <通告の表> <質問項目と論点の表> [--name NAME] [--out DIR] [--gamen DIR] [--base URL]
  python3 -B tools/build_tsukoku.py --rei [--out DIR] [--base URL]     例（令和8年6月定例会議の一般質問。テストと確認用）

通告の表は TSV（列 kaigi・giin・n・title・yoshi・bunya）、質問項目と論点の表は TSV（列 n・ronten・yomi）。形は
docs/design.md 4節。ページは、公開する画面とは別の場所の build/tsukoku/tsukoku-<NAME>.html（例は tsukoku-rei.html）。
1つのファイルだけで渡しても読めるように、CSS とスクリプトはページの中に写す。論点のページへのリンクは、公開する画面の場所
（--gamen。既定は build/gamen/）に論点のページがある論点にだけ付ける（先に tools/build_gamen.py を動かす）。
--base を指定すると、論点のページ・目次・論点を探す・論点ノートについてへのリンクを、その URL のあとにファイルの名前をつないだものにする
（指定が無いときは相対のまま）。公開する画面の目次は変えない。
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

OUT = os.path.join(gamen.REPO, "build", "tsukoku")
# --base を付けるリンク：同じフォルダの相対のリンクと、上の帯の検索の欄の行き先（# だけのページ内リンクと、http(s) の外のリンクは除く）
SOTO = re.compile(r'(<a [^>]*href="|<form [^>]*action=")(?!#|https?://)([^"]+)"')


def base_tsukeru(h, base):
    """ページの中の、公開する画面のページへの相対のリンクの前に base を付ける。→ (HTML, 付けた数)"""
    n = [0]

    def f(m):
        n[0] += 1
        return f'{m.group(1)}{base}{m.group(2)}"'
    return SOTO.sub(f, h), n[0]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("tsuuchi", nargs="?")
    ap.add_argument("ronten", nargs="?")
    ap.add_argument("--rei", action="store_true")
    ap.add_argument("--name", default="")
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--gamen", default=bg.OUT, help="公開する画面の場所（論点のページがあるかを見る）")
    ap.add_argument("--base", default="", help="論点のページなどへのリンクの前に付ける、公開の場所の URL（例 https://…/）")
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
    gdir = os.path.abspath(a.gamen)
    files = {i: f"ronten-{i}.html" for i in gt.ronten_ids(T) if os.path.exists(os.path.join(gdir, f"ronten-{i}.html"))}
    fn = f"tsukoku-{name}.html"
    P = gt.Tsukoku(G, T, files, C["basho"], fn)
    h = P.html()
    nb = 0
    if a.base:
        h, nb = base_tsukeru(h, a.base)
    with open(os.path.join(out, fn), "w", encoding="utf-8") as f:
        f.write(h)
    print(fn, len(h.encode()), "バイト", "n", len(T.dais), "ronten", len(gt.ronten_ids(T)), "ronten-*.html", len(files),
          "場所", out, "base", repr(a.base), "base を付けたリンク", nb)
    return 0


if __name__ == "__main__":
    sys.exit(main())
