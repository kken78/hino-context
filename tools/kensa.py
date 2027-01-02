"""マージの前の検査を、まとめて行う（CLAUDE.md「進め方」のマージの項目）。

次の順に行い、1つでも失敗したら、そこで止まって終了コード 1 で終わる。全部通れば 0。
  1. 書き方の検査（tools/bunsho.py）
  2. build/ を消して、全部のテスト
  3. 数値と内容の表と、資料の一覧の表・資料の中の場所の表の検査（tools/suji.py）
  3.4 事項の表の検査（tools/jiko.py。まとまりの表の検査を含む）
  3.41 論点を並べる所の、見出しごとの論点の数（tools/midashi.py。論点が12を超える見出しの数と名前を出す。止めない）
  3.44 質問と事項の対応の表の検査（tools/yomi.py --kensa。生成AIの2回の読み取りの結果から作り直して、
       taio/shudai.tsv と同じであることを確認する。質問との対応の読み取りがまだの論点の表 taio/shudai-mada.tsv の検査を含む。
       SCHEMA.md 7.10。2026-12-13）
  3.45 質問が取り上げた資料と出来事の表の検査（tools/konkyo.py --kensa。入力の確定済みの記録と、読み取りの結果から
       作り直して、taio/konkyo.tsv と同じであることを確認する）
  3.46 一般質問の題と分野の対応の表の検査（tools/bunya.py --kensa。読み取りの結果から作り直して、taio/bunya.tsv と
       同じであることを確認する。台帳の題の全部に行があること、分野と話題の名前の検査を含む）
  3.47 施策検証結果報告書の記述の表の検査（tools/kensho.py --kensa。読み取りの結果から作り直して、taio/kensho-bunya.tsv と
       同じであることを確認する。入力の施策検証シートの表と検収の台帳の読み込み、総合戦略の取り組みとの結び付けを含む）
  3.48 資料の段落と事項の対応の表の検査（tools/kisai.py --kensa。読み取りの結果から作り直して、taio/kisai.tsv と同じで
       あることを確認する。読み手に渡した段落と、入力から作り直した段落が同じであることを含む）
  3.485 もとの資料の文字に読めない字のあるページの数（tools/kisai.py --kuzure。SCHEMA.md 7.13 の「読めない字」。資料ごとの
       ページの数の上位10と合計を出す。止めない）
  3.4852 書き写しの検査（tools/kakiutsushi.py --kensa。もとの資料の文字が無い計画の、ページの画像から2人が書き写した字
       taio/yomi-kakiutsushi/ の形と、全部のページがそろっていること、OCR の下書きと3字以上違う行の一覧が作り直した行と同じで、判定が
       全部の行にあることを確認する。SCHEMA.md 3.1・7.13 の「書き写しの段落」。2026-12-12）
  3.4855 計画の読み取りの続きの準備の表の検査（tools/kisai_junbi.py --kensa。入力の lock の版で作り直して、
       taio/yomi-kisai/junbi/junbi.tsv と同じであることを確認する。SCHEMA.md 7.13 の「計画の読み取りの続きの準備」。2026-12-12）
  3.486 表とグラフの字の並びの検査（tools/kisai_hyo.py --kensa。SCHEMA.md 7.13 の「表とグラフの字の並び」。出す記述の全部で、
       替えたあとに残る字の行に、並びに当たる行が無いこと。表組にした記述と表の数、文に替えた並びと記述の数を出す。記述と表の対応の表
       taio/kisai-hyo.tsv の形と、2人の読みが一致した記述で出した表が対応の表と同じであることを含む。2026-12-11）
  3.487 記述と表の対応の表の検査（tools/kisai_hyo_taio.py --kensa。リポジトリの中の読み taio/yomi-kisai-hyo/ と依頼者の決まりから
       作り直して、taio/kisai-hyo.tsv と同じであることを確認する。2026-12-11）
  3.488 指標の表の段落と、計画ライブラリの指標と表の対応の表の検査（tools/kisai_shihyo.py --kensa。リポジトリの中の読み
       taio/yomi-shihyo/ から作り直して、taio/kisai-shihyo.tsv・taio/kisai-shihyo-hyo.tsv・taio/kisai-shihyo-gyo.tsv と同じであることと、
       読み手に渡した束の字が、入力の lock の版で作り直した束の字と同じであることを確認する。SCHEMA.md 7.22。2026-12-14）
  3.49 予算の事業と事項の対応の表の検査（tools/yosan.py --kensa。読み取りの結果から作り直して、taio/yosan.tsv と同じで
       あることを確認する。読み手に渡した事業の字と、入力から作り直した事業の字が同じであることを含む）
  3.495 テーマの論点と分野の対応の表の検査（tools/ichi.py --kensa。読み手に渡した材料を lock の版で作り直して照合し、
       読み取りの結果の形を検査し、読み取りの結果から作り直して、taio/ichi.tsv と同じであることを確認する。SCHEMA.md 7.17）
  3.4955 都市計画マスタープランの章立てに入れる論点の検査（tools/taikei_toshi.py --kensa。書き写しの見出しと論点の段落から
       作り直して、teigi/taikei.tsv の toshimaster の行と事項の表の taikei と同じであることを確認する。SCHEMA.md 7.9。2026-12-13）
  3.496 足した論点のグループの読み取りの検査（tools/matome_yomi.py --kensa。taio/yomi-matome/ の読みと読みと違う置き方の表から
       置き方を決め、事項の表の matome と同じであることを確認する。SCHEMA.md 7.9。2026-12-13）
  3.4965 足した論点の読み取りの検査（tools/tashita_taio.py --kensa。対象の一覧、束の並びを入力から作り直した字、読み手の
       出力の形と範囲、まだの論点の表との合いを確認する。SCHEMA.md 7.10。2026-12-14）
  3.497 計画の案の表と、後期基本計画（素案）の分野のページの検査（tools/soan.py --kensa。素案の文字から分野ごとの
       ページを求め、34の分野の全部が順に1回ずつあり、範囲がページ数の中で重ならないこと。SCHEMA.md 7.18）
  3.498 総合計画の分野の目標の字とページの検査（tools/mezasu.py --kensa。入力の総合計画の字が34の分野に1つずつあり、
       書き写しの一致した字の中にあるページが1つに決まること。SCHEMA.md 7.19。2026-12-13）
  3.5 設計の物と関係に当たる表の検査（tools/sekkei.py。当たる表が無い物と関係の数と名前を出す）
  3.55 数値にかかわる列の表の検査（tools/retsu.py。teigi/retsu.tsv の列が、表の列名の行と同じ並びで、kubun と sasu の決まりに
       合うこと。入力の表は lock に行がある repo だけを照合し、無い repo は名前と行の数を出す。SCHEMA.md 7.20。2026-12-13）
  3.56 記述と統計の対応の照合し直し（tools/kijutsu_tokei.py --kensa。入力の hino-tokei の taio/kijutsu-tokei.tsv の形を検査し、
       行ごとに、版が lock と同じで、引用が lock の版の本文にあるかを照合する。合わない行は使わずに数と行を出し、使える行のうち論点に
       付いた記述の行と論点の数を出す。SCHEMA.md 7.21。2026-12-13）
  3.57 新しい版の論点ノートの表の検査（tools/ronten_hyo.py --kensa。表のもと taio/yomi-ronten/ と、inputs-ronten.lock.json の版の
       入力から作り直して、teigi/ronten*.tsv と taio/ronten-*.tsv の12の表と同じであることを確認し、表の形、ID が入力にあること、
       引用の照合、ID の台帳、数値の項目の名前の直し、数値と引用の本文との照合など52の検査を行う。SCHEMA.md §9。2026-12-29）
  3.58 新しい版の論点ノートの、テーマのまとめの表の検査（tools/ronten_thema.py --kensa。表のもと taio/yomi-thema/ と、
       inputs-ronten.lock.json の版の入力から作り直して、taio/ronten-thema*.tsv と teigi/dekigoto.tsv の9つの表と同じであることを
       確認し、表の形と、SCHEMA.md 9.17.11 の13の検査を行う。2027-01-01）
  3.59 新しい版の論点ノートの MCP の応答の作成と検査（tools/ronten_mcp.py --kensa。build/mcp-ronten/ に作る。公開する MCP とは別の場所。
       docs/mcp.md 7節。2027-01-02）
  3.6 物の種類をまたいで ID が重ならないことの検査（tools/kasanari.py。SCHEMA.md §2。2026-11-29）
  4. 試作のページの作成（tools/build_note.py hoiku、kaigo、kokyo、chiiki）と、分野の試作のページの作成（tools/build_bunya.py）
  4.5 論点ノートの画面の作成（tools/build_gamen.py。全部の論点のページ、論点を探す、目次）と、質問項目のページの例の作成
      （tools/build_tsukoku.py --rei。公開する画面とは別の build/tsukoku/）と、その全部のページの検査（tools/gamen_kensa.py。docs/design.md 4節の
      「論点ノートの画面」の「検査」）。ブラウザで開く確認は、ここに入れず、tools/gamen_browser.py で行う
  4.6 公開した論点の ID のページが、作った画面にあることの検査（tools/kokai_id.py。SCHEMA.md §2。2026-12-03）
  4.7 新しい版の論点ノートの画面の作成（tools/ronten_gamen.py。build/gamen-ronten/。公開する画面とは別の場所）と、その検査
      （tools/ronten_gamen.py --kensa。引用の照合と画面の文は全部のページ、ブラウザで開く確認は形の違うページ。docs/design.md 6節。2026-12-30）
  5. 数値のページの作成（tools/build_suji.py taiki）
  6. 資料の表のページの作成（tools/build_hyo.py pt:youho/honpen 4）
  7. 資料の表のページの作成（tools/build_hyo.py pt:kodomo/honpen 4）
  8. 資料の表のページの作成（tools/build_hyo.py pt:youho/honpen-202503 6）
  9. 資料の表のページの作成（tools/build_hyo.py doc:shingi-youho-teigen 4）
  10. 資料の表のページの作成（tools/build_hyo.py doc:jigyo-shinkodomoen-kousou 4）
  11. 資料の表のページの作成（tools/build_hyo.py pt:kodomo/honpen 37）
  12. テーマのページの作成（tools/build_theme.py hoiku）
  13. MCP の応答の作成と比較（tools/build_mcp.py。build/mcp/outou.json.gz に作り、展開した JSON が、リポジトリの
      mcp/data/outou.json.gz を展開した JSON と同じであることを確認する。リポジトリのファイルは書き換えない）

使い方：
  python3 -B tools/kensa.py
  python3 -B tools/kensa.py --hayai
      画面と試作のページの作成と検査（4〜12。Playwright と Chrome が要り、時間の大半を占める）を除いた検査（GitHub Actions の
      プルリクエストの検査。.github/workflows/kensa.yml）。マージの前の検査は、--hayai を付けずに行う。
結果は終了コードで判定する。出力を、最後の行だけを見る命令につないで判定しない。
"""
import os
import shutil
import subprocess
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(TOOLS)
PY = [sys.executable, "-B"]

STEPS = [
    ("書き方の検査", PY + [os.path.join(TOOLS, "bunsho.py")]),
    ("全部のテスト", PY + ["-m", "unittest", "discover", "-s", TOOLS, "-p", "test_*.py"]),
    ("表の検査", PY + [os.path.join(TOOLS, "suji.py")]),
    ("事項の表の検査", PY + [os.path.join(TOOLS, "jiko.py")]),
    ("見出しごとの論点の数（止めない）", PY + [os.path.join(TOOLS, "midashi.py")]),
    ("質問と事項の対応の表の検査", PY + [os.path.join(TOOLS, "yomi.py"), "--kensa"]),
    ("質問が取り上げた資料と出来事の表の検査", PY + [os.path.join(TOOLS, "konkyo.py"), "--kensa"]),
    ("一般質問の題と分野の対応の表の検査", PY + [os.path.join(TOOLS, "bunya.py"), "--kensa"]),
    ("施策検証結果報告書の記述の表の検査", PY + [os.path.join(TOOLS, "kensho.py"), "--kensa"]),
    ("資料の段落と事項の対応の表の検査", PY + [os.path.join(TOOLS, "kisai.py"), "--kensa"]),
    ("読めない字のあるページの数（止めない）", PY + [os.path.join(TOOLS, "kisai.py"), "--kuzure"]),
    ("書き写しの検査", PY + [os.path.join(TOOLS, "kakiutsushi.py"), "--kensa"]),
    ("計画の読み取りの続きの準備の表の検査", PY + [os.path.join(TOOLS, "kisai_junbi.py"), "--kensa"]),
    ("表とグラフの字の並びの検査", PY + [os.path.join(TOOLS, "kisai_hyo.py"), "--kensa"]),
    ("記述と表の対応の表の検査", PY + [os.path.join(TOOLS, "kisai_hyo_taio.py"), "--kensa"]),
    ("指標の表の段落と、計画ライブラリの指標と表の対応の表の検査", PY + [os.path.join(TOOLS, "kisai_shihyo.py"), "--kensa"]),
    ("予算の事業と事項の対応の表の検査", PY + [os.path.join(TOOLS, "yosan.py"), "--kensa"]),
    ("テーマの論点と分野の対応の表の検査", PY + [os.path.join(TOOLS, "ichi.py"), "--kensa"]),
    ("都市計画マスタープランの章立てに入れる論点の検査", PY + [os.path.join(TOOLS, "taikei_toshi.py"), "--kensa"]),
    ("足した論点のグループの読み取りの検査", PY + [os.path.join(TOOLS, "matome_yomi.py"), "--kensa"]),
    ("足した論点の読み取りの検査", PY + [os.path.join(TOOLS, "tashita_taio.py"), "--kensa"]),
    ("計画の案の表と、後期基本計画（素案）の分野のページの検査", PY + [os.path.join(TOOLS, "soan.py"), "--kensa"]),
    ("総合計画の分野の目標の字とページの検査", PY + [os.path.join(TOOLS, "mezasu.py"), "--kensa"]),
    ("設計の物と関係に当たる表の検査", PY + [os.path.join(TOOLS, "sekkei.py")]),
    ("数値にかかわる列の表の検査", PY + [os.path.join(TOOLS, "retsu.py")]),
    ("記述と統計の対応の照合し直し", PY + [os.path.join(TOOLS, "kijutsu_tokei.py"), "--kensa"]),
    ("新しい版の論点ノートの表の検査", PY + [os.path.join(TOOLS, "ronten_hyo.py"), "--kensa"]),
    ("新しい版の論点ノートの、テーマのまとめの表の検査", PY + [os.path.join(TOOLS, "ronten_thema.py"), "--kensa"]),
    ("新しい版の論点ノートの MCP の応答の作成と検査", PY + [os.path.join(TOOLS, "ronten_mcp.py"), "--kensa"]),
    ("物の種類をまたいで ID が重ならないことの検査", PY + [os.path.join(TOOLS, "kasanari.py")]),
    ("試作のページの作成（幼保）", PY + [os.path.join(TOOLS, "build_note.py"), "hoiku"]),
    ("試作のページの作成（高齢者福祉・介護）", PY + [os.path.join(TOOLS, "build_note.py"), "kaigo"]),
    ("試作のページの作成（公共施設の再編）", PY + [os.path.join(TOOLS, "build_note.py"), "kokyo"]),
    ("試作のページの作成（地域のあり方・自治会活動）", PY + [os.path.join(TOOLS, "build_note.py"), "chiiki"]),
    ("分野の試作のページの作成", PY + [os.path.join(TOOLS, "build_bunya.py")]),
    ("論点ノートの画面の作成", PY + [os.path.join(TOOLS, "build_gamen.py")]),
    ("質問項目のページの例の作成",
     PY + [os.path.join(TOOLS, "build_tsukoku.py"), "--rei", "--base", "../gamen/"]),
    ("論点ノートの画面の検査", PY + [os.path.join(TOOLS, "gamen_kensa.py"), "--tsukoku",
                                os.path.join(REPO, "build", "tsukoku")]),
    ("公開した論点の ID のページがあること", PY + [os.path.join(TOOLS, "kokai_id.py")]),
    ("新しい版の論点ノートの画面の作成", PY + [os.path.join(TOOLS, "ronten_gamen.py")]),
    ("新しい版の論点ノートの画面の検査", PY + [os.path.join(TOOLS, "ronten_gamen.py"), "--kensa"]),
    ("数値のページの作成", PY + [os.path.join(TOOLS, "build_suji.py"), "taiki"]),
    ("資料の表のページの作成（再編整備計画の表4）", PY + [os.path.join(TOOLS, "build_hyo.py"), "pt:youho/honpen", "4"]),
    ("資料の表のページの作成（子ども・子育て支援事業計画の表4）",
     PY + [os.path.join(TOOLS, "build_hyo.py"), "pt:kodomo/honpen", "4"]),
    ("資料の表のページの作成（再編整備計画 令和7年3月の版の表6）",
     PY + [os.path.join(TOOLS, "build_hyo.py"), "pt:youho/honpen-202503", "6"]),
    ("資料の表のページの作成（懇話会の提言の表4）",
     PY + [os.path.join(TOOLS, "build_hyo.py"), "doc:shingi-youho-teigen", "4"]),
    ("資料の表のページの作成（基本構想の表4）",
     PY + [os.path.join(TOOLS, "build_hyo.py"), "doc:jigyo-shinkodomoen-kousou", "4"]),
    ("資料の表のページの作成（子ども・子育て支援事業計画の表37）",
     PY + [os.path.join(TOOLS, "build_hyo.py"), "pt:kodomo/honpen", "37"]),
    ("テーマのページの作成（幼保）", PY + [os.path.join(TOOLS, "build_theme.py"), "hoiku"]),
    ("MCP の応答の作成と比較", PY + [os.path.join(TOOLS, "build_mcp.py"), "--out",
                                os.path.join(REPO, "build", "mcp", "outou.json.gz"),
                                "--hikaku", os.path.join(REPO, "mcp", "data", "outou.json.gz")]),
]


def run(steps, cwd=REPO, out=sys.stdout):
    """steps（名前と命令の並び）を順に行う。→ 終了コード（失敗した所で止まって 1。全部通れば 0）。"""
    for name, cmd in steps:
        r = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        lines = r.stdout.rstrip("\n").split("\n")
        if r.returncode != 0:
            print(f"止めた：{name} が失敗した（終了コード {r.returncode}）", file=out)
            print("\n".join(lines[-40:]), file=out)
            return 1
        print(f"通った：{name}（{lines[-1]}）", file=out)
    print("検査は全部通った", file=out)
    return 0


GAMEN_HAJIME = "試作のページの作成（幼保）"   # ここから
GAMEN_OWARI = "MCP の応答の作成と比較"        # この前までが、画面と試作のページの作成と検査


def hayai_steps(steps=STEPS):
    """画面と試作のページの作成と検査を除いた検査の並び。"""
    names = [n for n, _ in steps]
    i, j = names.index(GAMEN_HAJIME), names.index(GAMEN_OWARI)
    return steps[:i] + steps[j:]


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv not in ([], ["--hayai"]):
        print("使い方：python3 -B tools/kensa.py [--hayai]")
        return 2
    shutil.rmtree(os.path.join(REPO, "build"), ignore_errors=True)
    return run(hayai_steps() if argv else STEPS)


if __name__ == "__main__":
    sys.exit(main())
