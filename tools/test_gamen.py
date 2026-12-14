"""論点ノートの画面のツール（tools/gamen*.py。docs/design.md 4節の「論点ノートの画面」）のテスト。"""
import os
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import build_gamen as bg  # noqa: E402
import build_suji as bs  # noqa: E402
import gamen  # noqa: E402
import gamen_kensa as gk  # noqa: E402
import gamen_tsukai as gt  # noqa: E402
import gamen_yoten as gy  # noqa: E402
import inputs  # noqa: E402


def ichi_rei(hyo=None):
    """テストで使う ichi.json の中身（撮らずに、表 docs/gamen-tsukai.tsv の撮影の行から作る。印は左上から斜めに並べる）。"""
    hyo = hyo or gt.Hyo()
    return {"gazo": {g: dict(file=f"{gt.DIR}/{g}.png", setsu=r["setsu"], haba=int(r["haba"]), page=r["page"], w=800, h=600,
                             yohaku=[0, 0, 0, 0], bytes=1, moji="",
                             shirushi=[dict(n=int(x["n"]), x=10.0 * int(x["n"]), y=10.0 * int(x["n"]), zurashi=False)
                                       for x in hyo.gyo if x["gazo"] == g])
                     for g, r in hyo.gazo.items()}}


class TestKatachi(unittest.TestCase):
    def test_rei(self):
        # docs/gamen-yoten.tsv の例（rei）は、どれもその形に当たる
        self.assertEqual(gy.kt().mondai(), [])

    def test_kijun(self):
        k = gy.kt().kijun
        for x in ("max-bun", "max-ji", "min-ji", "muki-ato-min", "iinaoshi-nagasa", "tadaima-nagasa", "iinaoshi-nagai", "jaku-df",
                  "sub-max"):
            self.assertIn(x, k)

    def test_katachi(self):
        R = gy.kt().re
        self.assertTrue(R["uke"].search("まちづくりの観点からということでご質問を頂きました。"))
        self.assertTrue(R["tou"].search("この点について、町の考えを伺います。"))
        self.assertTrue(R["muki"].search("引き続き検討してまいります。"))
        self.assertFalse(R["muki"].search("令和3年3月に22名のメンバーで活動を開始いたしました。"))
        self.assertTrue(R["kazu-bun"].search("令和３年３月に22名のメンバーで活動を開始いたしました。"))
        self.assertFalse(R["kazu-bun"].search("１点目の質問です。"))

    def test_nozoku(self):
        # 受けの文は除く。問いを言い直す形の長い文と、「ただいま」で始まる数字の文は除かない（docs/design.md 4節。2026-12-01）
        class H:
            kind = "kotae"

            def __init__(self, bun):
                self.bun = [(0, i, x) for i, x in enumerate(bun)]
        uke = "ただいま齋藤議員より、議第13号、令和２年度一般会計補正予算の関係でご質問いただきました。"
        kazu = "ただいまご質問いただきました歩道のないところでの事故の件数ですけれども、10件中、歩道がないところは３件でした。"
        nagai = ("そういった中で、唯一歩道がない必佐小学校の前というのは、果たしてこのご時世ほんでいいのかという思いがやはりあったので、"
                 "この交付金が使えるときに、迅速に判断をしていきたいという思いがあったということでございます。")
        mijikai = "行政懇談会での災害等に関連する要望はあったかということでございます。"
        self.assertEqual([f["nozoku"] for f in gy.bun_kata(H([uke, kazu, nagai, mijikai]))], [True, False, False, True])
        # 受けの文だけの発言は、同じ側に選べる文のある発言があれば先に表示しない
        a, b = H([uke]), H([kazu])
        self.assertTrue(gy.uke_dake(a))
        self.assertEqual(gy.mieru([a, b]), ([b], [a]))
        self.assertEqual(gy.mieru([a]), ([a], []))

    def test_sid(self):
        # 発言の ID の英字の部分まで読む
        m = gy.SID.search("https://x.example/#sid=0000004568_gijiroku_0062&p=3")
        self.assertEqual(m.groups(), ("0000004568_gijiroku_0062", "3"))

    def test_bad_columns(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "x.tsv")
            with open(p, "w", encoding="utf-8") as f:
                f.write("id\tshu\tkatachi\n")
            with self.assertRaises(SystemExit):
                gy.Katachi(p)

    def test_bunkatsu(self):
        # かっこの中では区切らない。つなげると、もとの字に戻る
        t = "「〇〇です。」と答弁がありました。次に伺います。"
        b = gy.bunkatsu(t)
        self.assertEqual("".join(b), t)
        self.assertEqual(len(b), 2)


class TestDesign(unittest.TestCase):
    def test_design(self):
        # 論点ノートの画面のツールと docs/design.md 3節の表が合う
        G = gamen.Data()
        self.assertEqual(bg.design_problems(G), [])

    def test_kihon_mei(self):
        # 基本施策を特定していない論点の節（x・t・h）の字は sagasu-sonota-bunya で、基本施策の中の「そのほか」（sagasu-sonota）と
        # 違う字（docs/design.md 4節。2026-12-03）。基本施策の節は、基本施策の名前
        G = gamen.Data()
        sb = G.K.bun("sagasu-sonota-bunya")
        self.assertEqual(sb, "この分野のそのほかの論点")
        self.assertNotEqual(sb, G.K.bun("sagasu-sonota"))
        for k in gamen.SONOTA:
            self.assertEqual(gamen.kihon_mei({"k": k, "kn": ""}, G.K), sb)
            self.assertIn(">" + gamen.E(sb) + "<", gamen.bunya_lis({"b": "①", "bn": "分野", "k": k, "kn": "", "hi": 0, "y": 1}, G.K, None))
        self.assertEqual(gamen.kihon_mei({"k": "3", "kn": "基本施策"}, G.K), "基本施策")

    def test_gamen_moji(self):
        # 画面のツールで探すのは、説明の文と注を除いた文字列だけ
        src = '"""論点のページ"""\nx = 1  # 論点のページ\ny = "質問項目のページ"\n'
        m = bs.gamen_moji(src)
        self.assertNotIn("論点のページ", m)
        self.assertIn("質問項目のページ", m)


class TestKensa(unittest.TestCase):
    def test_norm(self):
        self.assertEqual(gk.norm("「a<b>b</b>\n c」"), "abc")
        self.assertEqual(gk.norm("「a」", False), "「a」")

    def test_resp_quotes(self):
        t = "- 「一行め\n  二行め」終わり」\n  - もとの資料：x　1ページ　https://a.example/x\n- 内訳\n  - 【新規】a\n"
        q = gk.resp_quotes(t, "内訳")
        self.assertIn("一行め二行め」終わり", q)
        self.assertIn("【新規】a", q)
        self.assertIn("https://a.example/x", gk.resp_soto(t))

    def test_yoten(self):
        h = ('<article class="ln-qa"><p class="ln-yq"><span class="inyo">…あい…</span></p>'
             '<blockquote>xxあいyy</blockquote></article>')
        self.assertEqual(gk.yoten(h), (1, []))
        h2 = h.replace("xxあいyy", "xxyy")
        self.assertEqual(gk.yoten(h2)[1], ["あい"])


class TestHyo(unittest.TestCase):
    """町の資料の記述の中の、表とグラフの字の並びを替えた印（docs/design.md 4節。SCHEMA.md 7.13。2026-12-01）。"""

    @classmethod
    def setUpClass(cls):
        cls.G = gamen.Data()
        T = cls.G.teikei
        cls.T = T
        link = T["kisai-hyo-link-mcp"].format(link=T["kisai-hyo-link"].format(page=81), url="https://a.example/x.pdf#page=81")
        cls.resp = ("- 「前の文。\n  " + T["kisai-hyo-kumi-shirushi"].format(dai="(16)事業〔新規〕") + "\n  あと"
                    + T["kisai-hyo-kumi-shirushi-mae"].format(dai="(16)事業〔新規〕") + "\n  " + link + "」\n"
                    "  - " + T["kisai-hyo-kumi"].format(dai="(16)事業〔新規〕") + "\n"
                    "    | 項目 | R7 |\n    | --- | ---: |\n    | a\\|b | 121 |\n"
                    "    - " + T["kisai-hyo-setsumei"] + "\n"
                    "  - もとの資料：x　81ページ　https://a.example/x.pdf#page=81\n")

    def test_html(self):
        it = gamen.parse_blocks(self.resp.split("\n"))[0][1][0]
        h = gamen.Kiji(self.G, gamen.Fuda(self.G)).html(it)
        # 表の印の所で引用を区切り、表を1つだけ置く。2回目の印は表示しない。ページへの文はリンクにする（URL は表示しない）
        self.assertEqual(h.count("<figure"), 1)
        self.assertEqual(h.count("<blockquote>"), 2)
        self.assertNotIn("一部", h)
        self.assertIn('<td class="r">121</td>', h)
        self.assertIn("a|b", h)
        self.assertIn('href="https://a.example/x.pdf#page=81"', h)
        self.assertNotIn("https://a.example/x.pdf#page=81　", h)

    def test_kensa(self):
        # 検査は、表で区切った引用を1つに戻し、応答の印を除いて比較する
        it = gamen.parse_blocks(self.resp.split("\n"))[0][1][0]
        h = gamen.Kiji(self.G, gamen.Fuda(self.G)).html(it)
        self.assertEqual(set(gk.page_quotes(h)), set(gk.resp_quotes(self.resp, "内訳", gamen.HyoShirushi(self.G))))

    def test_md_hyo(self):
        self.assertEqual(gamen.md_hyo(["| a | b\\|c |", "| --- | ---: |", "| 1 | 2 |"]), (["a", "b|c"], [False, True], [["1", "2"]]))
        with self.assertRaises(SystemExit):
            gamen.md_hyo(["| a | b |", "| --- | --- |", "| 1 |"])


class TestZen(unittest.TestCase):
    """「掲載している部分をすべて表示」の中身を、論点ごとの別のファイルに置く形（docs/design.md 4節の「ページの大きさ」）。"""

    def test_yomikaki(self):
        parts = ['<div class="ln-turn toi"><blockquote>あ<span class="ln-ys">い</span></blockquote></div>', "う\"え"]
        iid, got = gamen.zen_yomu(gamen.zen_js("地域で育てる", parts))
        self.assertEqual(iid, "地域で育てる")
        self.assertEqual(got, parts)
        with self.assertRaises(ValueError):
            gamen.zen_yomu("window.X=1;")

    def test_tenkai(self):
        d = ('<details class="ln-more ln-yzen" data-zen="{k}"><summary>s</summary><p class="ln-ynote">n</p>'
             '<div class="ln-zenin"></div></details>')
        h = "<article>" + d.format(k=0) + "</article><article>" + d.format(k=1) + "</article>"
        out = gamen.zen_tenkai(h, ["<p>A</p>", "<p>B</p>"])
        self.assertIn('<div class="ln-zenin"><p>A</p></div>', out)
        self.assertIn('<div class="ln-zenin"><p>B</p></div>', out)
        with self.assertRaises(ValueError):
            gamen.zen_tenkai(h, ["<p>A</p>"])
        with self.assertRaises(ValueError):
            gamen.zen_tenkai(h, ["<p>A</p>", "<p>B</p>", "<p>C</p>"])

    def test_page(self):
        # 論点のページは、スクリプトを外のファイルから読み、body に論点の ID と、読めなかったときの文を持つ。
        # 質問項目のページ（inline_css）は、スクリプトをページの中に写す
        G = gamen.Data()
        h = gamen.page(G.K, "t", "a", "h", "<p>b</p>", zen="x1")
        self.assertIn(f'<script src="{gamen.JS_NAME}"></script>', h)
        self.assertIn('data-zen="x1"', h)
        self.assertIn(G.K.bun("gamen-yo-zenbun-yomenai"), h)
        h2 = gamen.page(G.K, "t", "a", "h", "<p>b</p>", inline_css=True)
        self.assertIn(gamen.SCRIPT, h2)
        self.assertIn('<body id="top">', h2)


class TestKeikaku(unittest.TestCase):
    def test_kei(self):
        # 計画の章立てに該当する論点だけに、計画の名前を添える（docs/design.md 4節の「論点の名前に添える計画の名前」）
        G = gamen.Data()
        ch = [i for i, r in G.jiko.items() if r["taikei"] != "nashi"]
        self.assertEqual(sorted(G.kei), sorted(ch))
        i = ch[0]
        self.assertEqual(G.kei_soe_ji(i), G.K.bun("ronten-keikaku", keikaku=G.kei[i]))
        nashi = next(i for i, r in G.jiko.items() if r["taikei"] == "nashi")
        self.assertEqual(G.kei_soe_ji(nashi), "")
        self.assertEqual(G.kei_soe(nashi), "")


class TestKokai(unittest.TestCase):
    """公開できる状態の点検（docs/design.md 4節。2026-12-01）：作業の途中の言葉、非公式の表示、読むファイル、公開の手順。"""

    def test_sagyo(self):
        h = ("<html><head><title>布引の森（仮称）｜論点ノート（非公式）</title></head><body>"
             "<p>この試作では</p><blockquote>試作の段階に</blockquote><span class=\"namae\">ひの若者会議（仮）</span>"
             "<p>布引の森（仮称）</p><p>TODO</p><p>仮の値</p><button aria-label=\"ダミー\">x</button></body></html>")
        w = [x for x, _ in gk.sagyo(h, ato="論点ノート（非公式）")]
        self.assertEqual(sorted(w), sorted(["試作", "TODO", "仮", "ダミー"]))
        # 応答の文にそのままある字のかたまりは除く（引数で渡す応答の文に mcp-atama を入れないのは呼ぶ側）
        self.assertEqual([x for x, _ in gk.sagyo("<p>仮の値</p>", "前の文\n仮の値")], [])
        # 題の論点の名前は除き、後ろの字は見る
        self.assertEqual([x for x, _ in gk.sagyo("<title>仮設｜論点ノート（試作）</title>", ato="論点ノート（試作）")], ["試作"])

    def test_path(self):
        self.assertEqual(len(gk.path_moji("var a='/home/claude/x';")), 1)
        self.assertEqual(gk.path_moji("x=\"" + "A" * 40 + "/tmp/" + "B" * 40 + "\";"), [])

    def test_hikoshiki(self):
        G = gamen.Data()
        # 題の下の断りの1行（gamen-hikoshiki）は、トップページだけ（docs/design.md 4節。2026-12-02）
        h = gamen.page(G.K, "t", "a", "h", "<p>b</p>", notice=gamen.hikoshiki(G.K))
        h0 = gamen.page(G.K, "t", "a", "h", "<p>b</p>")
        self.assertEqual(gk.hikoshiki("index.html", h, G.K), [])
        self.assertEqual(len(gk.hikoshiki("index.html", h0, G.K)), 1)
        self.assertEqual(gk.hikoshiki("sagasu.html", h0, G.K), [])
        self.assertEqual(gk.hikoshiki(gamen.ABOUT, h0.replace('class="ln-babout" href="about.html"', 'class="x"'), G.K), [])
        self.assertTrue(any("トップページのほか" in x for x in gk.hikoshiki("sagasu.html", h, G.K)))
        self.assertNotIn(gamen.E(G.K.bun("gamen-hikoshiki")), h0.split('<footer')[0])
        self.assertIn(f'href="{gamen.ABOUT}"', gamen.bar(G.K, "index.html"))
        self.assertNotIn(f'href="{gamen.ABOUT}"', gamen.bar(G.K, gamen.ABOUT))
        # フッター、title、使い方へのリンクの3つが無い（トップページは断りの1行も無い）
        self.assertEqual(len(gk.hikoshiki("x.html", "<body><p>b</p></body>", G.K)), 3)
        self.assertEqual(len(gk.hikoshiki("index.html", "<body><p>b</p></body>", G.K)), 4)
        self.assertEqual(len(gk.hikoshiki(gamen.ABOUT, "<body><p>b</p></body>", G.K)), 2)
        # 論点のページは断りの1行（gamen-hikoshiki-ronten）
        hr = gamen.page(G.K, "t", "", "h", "<p>b</p>", notice=gamen.hikoshiki_ronten(G.K))
        self.assertEqual(gk.hikoshiki("ronten-x.html", hr, G.K), [])
        self.assertEqual(len(gk.hikoshiki("ronten-x.html", h0, G.K)), 1)
        self.assertNotIn("非公式", gamen.hikoshiki_ronten(G.K))
        # 断りは枠の無い補足の1行で、題の下に置く
        self.assertRegex(h, r'<h1 class="ln-title">h</h1>\n<p class="ln-notice">')

    def test_waku(self):
        # 共通の枠（docs/design.md 4節）：上の帯の検索の欄、左のメニュー、ページの中の目次の行
        G = gamen.Data()
        # 上の帯：トップページは検索のボタンを置かない。ほかは「検索」のボタン（検索のページへのリンク）と開く欄
        b0 = gamen.bar(G.K, "index.html", kensaku=False)
        self.assertNotIn("ln-bbtn", b0)
        self.assertNotIn("<form", b0)
        self.assertIn('class="ln-babout" href="about.html"', b0)
        b = gamen.bar(G.K, "x.html")
        self.assertIn(f'<a class="ln-bbtn" href="{gamen.SAGASU}"', b)
        self.assertIn(gamen.E(G.K.bun("sagasu-go")) + "</span></a>", b)
        self.assertIn('id="ln-bpanel" hidden', b)
        f = gamen.kensaku_form(G.K, "q", q="公民館")
        self.assertIn('role="search"', f)
        self.assertIn(f'action="{gamen.SAGASU}"', f)
        self.assertIn('value="公民館"', f)
        self.assertIn(f'placeholder="{gamen.E(G.K.bun("sagasu-q-label"))}"', f)
        self.assertIn("Escape", gamen.WAKU_SCRIPT)
        sd = gamen.side(G.K, [("見出し", '<ul><li><a href="#s-a" data-spy="1">a</a></li></ul>')], "このページ", "a")
        self.assertIn('<details class="ln-side" open data-keep="1">', sd)
        self.assertIn('<span class="ln-side-ima">a</span>', sd)
        h1 = gamen.page(G.K, "t", "", "h", gamen.kensaku_form(G.K, "q"), current="index.html", kensaku=False)
        h2 = gamen.page(G.K, "t", "", "h", "<p>b</p>", side=sd)
        self.assertEqual(gk.waku_kyotsu("index.html", h1, G.K), [])
        self.assertEqual(gk.waku_kyotsu("ronten-x.html", h2, G.K), [])
        self.assertIn("ln-has-side", h2)
        def has(name, h, w):
            return any(w in x for x in gk.waku_kyotsu(name, h, G.K))
        self.assertTrue(has("ronten-x.html", h1, "左のメニューが無い"))
        self.assertTrue(has("ronten-x.html", h1, "「検索」のボタンが無い"))
        self.assertTrue(has("index.html", h2, "左のメニューがある"))
        self.assertTrue(has("index.html", h2, "トップページの上の帯に検索がある"))
        self.assertTrue(has(gamen.ABOUT, h1, "左のメニューが無い"))
        self.assertEqual(len(gk.waku_kyotsu("x.html", "<body><nav class=\"ln-toc\"></nav></body>", G.K)), 2)
        # すべて開く・閉じるは、領域の id を指定すると、その領域の中だけに効く
        self.assertIn('data-scope="s-gikai"', gamen.tools(G.K, scope="s-gikai"))
        self.assertIn("data-scope", gamen.SCRIPT)
        self.assertTrue(gamen.SCRIPT.startswith(gamen.WAKU_SCRIPT))

    def test_teikei(self):
        # 画面の定型文（論点を探すのスクリプトが表示する文を含む）に、作業の途中の言葉が無い
        G = gamen.Data()
        bad = {k: v for k, v in G.teikei.items() if k.startswith(("gamen-", "sagasu-")) and gk.SAGYO.search(v)}
        self.assertEqual(bad, {})

    def test_links_file(self):
        with tempfile.TemporaryDirectory() as d:
            for n, t in (("a.html", '<link rel="stylesheet" href="gamen.css"><script src="gamen.js"></script>'
                                    '<form action="b.html?x=1"></form><a href="b.html#s1">b</a>'),
                         ("b.html", '<p id="s1">x</p>'), ("gamen.js", "")):
                with open(os.path.join(d, n), "w", encoding="utf-8") as f:
                    f.write(t)
            names = {"a.html", "b.html"}
            ids = {"a.html": set(), "b.html": {"s1"}}
            n_in, n_page, n_file, bad = gk.links(d, names, lambda n: ids[n])
            self.assertEqual((n_page, n_file), (1, 3))
            self.assertEqual(bad, [("a.html", "gamen.css")])

    def test_han(self):
        old = dict(gamen._HAN)
        try:
            gamen._HAN.clear()
            os.environ["HINO_CONTEXT_COMMIT"] = "0" * 40
            H = gamen.han()
            self.assertEqual((H["commit"], H["henko"]), ("0" * 40, False))
            self.assertRegex(H["hi"], r"^\d{4}年\d{1,2}月\d{1,2}日$")
            self.assertEqual([r for r, _ in H["lock"]][0], "council-dashboard")
            # 画面に出す入力は5つで、統計（hino-tokei）は出さない（2026-12-13。tools/inputs.py の GAMEN_REPOS）
            self.assertEqual([r for r, _ in H["lock"]], ["council-dashboard", "hino-council-search", "shiga-hino-plans",
                                                         "hino-town-docs", "hino-ronten"])
            self.assertIn("hino-tokei", inputs.load_lock())
            gamen._HAN.clear()
            os.environ["HINO_CONTEXT_COMMIT"] = "abc"
            with self.assertRaises(SystemExit):
                gamen.han()
        finally:
            os.environ.pop("HINO_CONTEXT_COMMIT", None)
            gamen._HAN.clear()
            gamen._HAN.update(old)

    def test_about(self):
        G = gamen.Data()
        h = bg.about_html(G, ichi_rei())
        for i in ("s-toha", "s-tsukuri", "s-mikata", "s-kensaku", "s-shiryo", "s-chui", "s-renraku", "s-han"):
            self.assertIn(f'<details class="ln-abd" id="{i}">', h)
        self.assertNotIn('id="s-tsukaikata"', h)
        # 題と title は「使い方」。前半の節は表の節の順。後半は h2「論点ノートについて」の下
        self.assertIn(f'<h1 class="ln-title">{gamen.E(G.K.bun("gamen-nav-tsukai"))}</h1>', h)
        hyo = gt.Hyo()
        for no in hyo.setsu:
            self.assertIn(f'id="t-{no}"', h)
        self.assertIn(f'<h2 id="{gamen.ABOUT_ATO}-h">{gamen.E(G.K.bun("gamen-nav-about"))}</h2>', h)
        for k in ("gamen-ab-mk-itchi", "gamen-sx-ikkai", "gamen-sx-hito-m", "gamen-ab-tk-3", "gamen-ab-sk-1"):
            self.assertIn(gamen.E(G.K.bun(k).partition("｜")[2]), h)
        # 説明の欄の形（2文を超える段落と、80字を超える内容が無い）
        self.assertEqual(gk.setsumei_katachi(gamen.ABOUT, h), [])
        # 「生成AIの判断：2回とも」の印は表示しない（docs/design.md 4節の「生成AIの判断の目印」。2026-12-01）
        self.assertNotIn(gamen.E(G.taio["質問と事項の対応の表 yomi が「一致」"]), h)
        self.assertIn(gamen.han()["commit"], h)
        self.assertEqual(gk.hikoshiki(gamen.ABOUT, h, G.K), [])
        self.assertEqual(gk.sagyo(h, ato=G.teikei["gamen-title-ato"]), [])

    def test_utsusu(self):
        import kokai
        with tempfile.TemporaryDirectory() as d:
            g = os.path.join(d, "gamen")
            os.makedirs(os.path.join(g, "zen"))
            for n in ("index.html", kokai.KIROKU, "zen/ronten-a.js"):
                with open(os.path.join(g, n), "w", encoding="utf-8") as f:
                    f.write(n)
            site = os.path.join(d, "site")
            kokai.utsusu(g, site)
            L = kokai.ichiran(site)
            self.assertEqual([p for p, _, _ in L], [".nojekyll", "index.html", "zen/ronten-a.js"])
            import hashlib
            self.assertEqual(L[1][1:], (len(b"index.html"), hashlib.sha256(b"index.html").hexdigest()))


class TestWaku(unittest.TestCase):
    """ページの枠を論点ノートの自分の部品にしたこと（hino-portal の共通の部品を使わない）、検索エンジンの設定、フッター、連絡先
    （docs/design.md 4節の「ページの枠」「フッター」「検索エンジン」、5節の値の表。2026-12-01）。"""

    def test_atai(self):
        A = dict(gamen.atai())
        self.assertEqual(gamen.hensu_mondai(), [])
        fs = {k: v for k, v in A.items() if k.startswith("--ln-fs")}
        self.assertEqual(sorted(int(v[:-2]) for v in fs.values()), [14, 16, 18, 20, 24])  # 文字の5つの段（docs/design.md 5節。2026-12-01）
        # CSS のファイルと型に、値（色）を直に書いていない変数の定義が無い（値は5節の表だけ）
        for p in (gamen.KIHON_PATH, gamen.CSS_PATH, gamen.SAGASU_TPL):
            with open(p, encoding="utf-8") as f:
                s = f.read()
            self.assertNotRegex(s, r"--ln-[a-z0-9-]+\s*:")
            self.assertNotIn("portal", s)

    def test_page(self):
        G = gamen.Data()
        h = gamen.page(G.K, "t", "a", "h", "<p>b</p>")
        head = h[:h.index("</head>")]
        self.assertEqual(head.count(gamen.ROBOTS), 1)
        self.assertEqual(gk.waku(h, G.K), [])
        self.assertNotIn("portal", h.replace(G.K.bun("gamen-foot-portal-url"), ""))
        foot = h[h.index('<footer class="ln-foot">'):h.index("</footer>")]
        for k in ("gamen-foot-sakusei", "gamen-nav-about", "gamen-nav-tsukai", "gamen-foot-portal"):
            self.assertIn(gamen.E(G.K.bun(k)), foot)
        # フッターの1行めは括弧を使わない文の形で、作成者の名前を入れない（作成者は使い方のページの gamen-ab-sk-2。2026-12-13）
        self.assertNotIn("（", G.K.bun("gamen-foot-sakusei"))
        self.assertNotIn(G.K.bun("gamen-ab-sk-2").partition("｜")[2], foot)
        # リンクの字は行き先で使い分ける：about.html は「使い方」、後半は「論点ノートについて」（docs/design.md 4節。2026-12-02）
        self.assertIn(f'<a href="{gamen.ABOUT}">{gamen.E(G.K.bun("gamen-nav-tsukai"))}</a>', foot)
        self.assertIn(f'<a href="{gamen.ABOUT}#{gamen.ABOUT_ATO}">{gamen.E(G.K.bun("gamen-nav-about"))}</a>', foot)
        self.assertIn(f'href="{G.K.bun("gamen-foot-portal-url")}"', foot)
        self.assertIn(gamen.han()["commit"][:12], foot)
        self.assertEqual(gk.sagyo(foot), [])
        # 検査：noindex が無い、2つある、ポータルの部品の名前、フッターの外の hino-portal の URL
        self.assertEqual(len(gk.waku("<html><head></head><body></body></html>", G.K)), 1)
        self.assertEqual(len(gk.waku(f"<head>{gamen.ROBOTS}{gamen.ROBOTS}</head>", G.K)), 1)
        self.assertEqual(len(gk.waku(f'<head>{gamen.ROBOTS}</head><div class="portal-wrap"></div>', G.K)), 1)
        self.assertEqual(len(gk.waku(f'<head>{gamen.ROBOTS}</head><a href="https://kken78.github.io/hino-portal/#g-plan">x</a>', G.K)), 1)

    def test_renraku(self):
        G = gamen.Data()
        h = bg.about_html(G, ichi_rei())
        self.assertIn(gamen.E(G.K.bun("gamen-ab-sk-3").partition("｜")[2]), h)
        r = h[h.index('id="s-renraku"'):h.index('id="s-han"')]
        self.assertIn(gamen.E(G.K.bun("gamen-ab-sk-5").partition("｜")[2]), r)
        self.assertIn("町の公式の問い合わせ先ではありません", G.K.bun("gamen-ab-sk-5"))
        self.assertIn(G.K.bun("gamen-foot-url") + "/issues", set(__import__("re").findall(r'href="(https?://[^"]+)"', r)))


class TestHoka(unittest.TestCase):
    """受けの文だけの発言に添える、ほかの部分を掲載している論点（docs/design.md 4節の「受けの文だけの発言の続きの場所」）。"""

    def mk(self, idx, files, iid="x"):
        class D:
            pass
        d = D()
        d._keisai_basho = (idx, {"a": "論点A", "b": "論点B", "c": "論点C", "x": "論点X"})
        H = gy.Hyoji.__new__(gy.Hyoji)
        H.D, H.iid, H.files = d, iid, files
        H.K = gamen.Data().K
        H.hoka_soeta, H.hoka_nashi, H.card_hoka = [], [], {}
        return H

    class Bu:
        def __init__(self, p):
            self.p = p

    class Ha:
        kind = "kotae"

        def __init__(self, sid, ps, bun):
            self.sid = sid
            self.parts = [TestHoka.Bu(p) for p in ps]
            self.bun = [(0, i, x) for i, x in enumerate(bun)]

    def test_narabi(self):
        # 部分の番号の小さい順（件数の順にしない）。同じなら論点の ID の順。この論点と、ページの無い論点は並べない
        idx = {"s1": {"1": {"x"}, "2": {"b"}, "3": {"a", "c"}, "4": {"a"}, "5": {"z"}}}
        H = self.mk(idx, {"a": "ronten-a.html", "b": "ronten-b.html", "c": "ronten-c.html", "x": "ronten-x.html"})
        uke = "ただいま齋藤議員より、議第13号、令和２年度一般会計補正予算の関係でご質問いただきました。"
        h = self.Ha("s1", ["1"], [uke])
        self.assertEqual(H.hoka(h), ["b", "a", "c"])
        out = H.hoka_html(h)
        self.assertIn("この発言のほかの部分は、論点「", out)
        self.assertLess(out.index("ronten-b.html"), out.index("ronten-a.html"))
        self.assertIn('<span class="namae">論点B</span>', out)
        self.assertEqual(H.hoka_soeta, [("s1", ["b", "a", "c"])])
        # 受けの文だけでない発言には添えない
        self.assertEqual(H.hoka_html(self.Ha("s1", ["1"], ["10件中、歩道がないところは３件でした。"])), "")
        # ほかの部分がどの論点のページにも無い発言には添えず、記録に残す
        H2 = self.mk({"s2": {"1": {"x"}}}, {"x": "ronten-x.html"})
        self.assertEqual(H2.hoka_html(self.Ha("s2", ["1"], [uke])), "")
        self.assertEqual(H2.hoka_nashi, [("s2", ["1"], ["1"])])


class TestIriguchi(unittest.TestCase):
    """入口と、公開する画面の中身（docs/design.md 4節の「目次」「検査」。2026-12-01）。"""

    def test_moji(self):
        self.assertEqual([c for c, _ in gk.hen_moji("あ\ue000い\ue001う\ufffd\x07え\nお\t")], ["U+E000", "U+E001", "U+FFFD", "U+0007"])
        self.assertEqual(gk.hen_moji("ふつうの字\n"), [])

    def test_kei_soe(self):
        # 計画の名前を添える所に、資料からの文の目印（私用領域の字）が残らない
        G = gamen.Data()
        i = next(i for i, r in G.jiko.items() if r["taikei"] != "nashi")
        s = G.kei_soe(i)
        self.assertTrue(s)
        self.assertEqual(gk.hen_moji(s), [])

    def test_todoku(self):
        idx = '<form role="search" action="sagasu.html" method="get"></form>'
        D = {"taikei": [{"b": [{"no": "①", "sec": [["1", "x", [["g", [["a", 1]]]]]]}]}],
             "R": {"a": {"pg": True, "p": [["①", "1", "g", 1]]}, "b": {"pg": True, "p": []},
                   "c": {"pg": True, "p": [["①", "2", "", 1]]}}}
        bad, nashi = gk.todoku({"ronten-a.html", "ronten-b.html", "ronten-c.html", "ronten-d.html"}, idx, D)
        self.assertEqual(nashi, 1)
        self.assertEqual(len(bad), 2)   # c は分野の表示のデータに無い、d は論点を探すのデータに無い
        bad, _ = gk.todoku({"ronten-a.html"}, "<p>x</p>", D)
        self.assertEqual(len(bad), 2)   # 論点を探すへのリンクと検索の欄が無い

    def test_index(self):
        G = gamen.Data()
        h = gamen.bar(G.K, "index.html")
        self.assertNotIn("tsukoku", h)
        self.assertNotIn(gamen.E(G.K.bun("gamen-t-title")), h)

    def test_base(self):
        import build_tsukoku as bt
        h = ('<a href="ronten-a.html">a</a><a href="#s1">b</a><a href="https://x.example/">c</a><a class="k" href="about.html#s">d</a>'
             '<form class="ln-bform" role="search" action="sagasu.html" method="get"></form>')
        out, n = bt.base_tsukeru(h, "https://example.org/ronten/")
        self.assertEqual(n, 3)
        self.assertIn('action="https://example.org/ronten/sagasu.html"', out)
        self.assertIn('href="https://example.org/ronten/ronten-a.html"', out)
        self.assertIn('href="https://example.org/ronten/about.html#s"', out)
        self.assertIn('href="#s1"', out)


class TestSide(unittest.TestCase):
    """論点のページの左のメニューの「同じグループの論点」（docs/design.md 4節の論点のページの5）。"""

    def test_group_side(self):
        import types
        import gamen_ronten as mr
        G = gamen.Data()
        ids = sorted(G.jiko)[:15]
        files = {i: f"ronten-{i}.html" for i in ids}
        C = {"tree": {"①": [["1", "", [["g1", [[i, 0] for i in ids]]]]]}, "matome_d": {"g1": {"n": "グループの名前"}}, "jishin": {}}
        pl = {"b": "①", "k": "1", "g": "g1"}
        R = types.SimpleNamespace(C=C, D=G, files=files, iid=ids[7], SIDE_MAX=12, SIDE_MADO=10)
        R.narabi = lambda: mr.Ronten.narabi(R)
        midashi, h = mr.Ronten.group_side(R, pl)
        self.assertEqual(midashi, G.K.bun("gamen-side-group"))
        self.assertIn("グループの名前", h)
        self.assertIn("#b=%E2%91%A0&amp;k=1&amp;g=1.g1", h)
        self.assertEqual(h.count('aria-current="page"'), 1)
        # 15 は 12 を超えるので、いまの論点の前後あわせて 10、残りの 5 は開け閉めの中
        mado = h.split("<details>")[0]
        self.assertEqual(mado.count("<li>"), 10)
        self.assertIn(gamen.E(G.K.bun("gamen-nokori-ronten", n=5)), h)
        # グループに入っていない論点は、同じ基本施策の「そのほか」
        ids = [i for i in ids if i not in G.kei]
        C2 = {"tree": {"①": [["1", "", [[None, [[i, 0] for i in ids[:3]]]]]]}, "matome_d": {}, "jishin": {}}
        R2 = types.SimpleNamespace(C=C2, D=G, files=files, iid=ids[0], SIDE_MAX=12, SIDE_MADO=10)
        R2.narabi = lambda: mr.Ronten.narabi(R2)
        midashi, h = mr.Ronten.group_side(R2, {"b": "①", "k": "1", "g": ""})
        self.assertEqual(midashi, G.K.bun("gamen-side-kihon"))
        self.assertIn("g=1.-", h)
        self.assertNotIn("<details>", h)


class TestGamenJi(unittest.TestCase):
    """応答の言葉の、画面だけの言葉への読み替え（docs/design.md 4節の「画面だけの言葉」）と、テーマの名前。"""

    def test_gamen_ji(self):
        G = gamen.Data()
        x = G.gamen_ji("高齢者福祉・介護　日野町高齢者福祉計画・介護保険事業計画（第９期）の章立てに該当しない論点の、関連")
        self.assertEqual(x, "高齢者福祉・介護　" + G.K.ji("gamen-sonota-shou") + "の、関連")
        self.assertEqual(G.gamen_ji("（" + G.K.ji("ronten-mada") + "）"), "（" + G.K.ji("gamen-mada") + "）")
        tb = G.themes_bun()
        self.assertEqual(tb["n"], len(tb["themes"].split("、")))
        self.assertNotIn("{", G.K.bun("gamen-sx-s-bunya", n=tb["n"]))


class TestNagai(unittest.TestCase):
    """初めから見えている説明の段落が 200字を超えないことの検査（docs/design.md 4節の「検査」）。"""

    def test_nagai(self):
        x = "あ" * 201
        self.assertEqual(len(gk.nagai_setsumei(f"<body><p>{x}</p></body>")), 1)
        self.assertEqual(gk.nagai_setsumei(f"<body><details><summary>s</summary><p>{x}</p></details></body>"), [])
        self.assertEqual(len(gk.nagai_setsumei(f"<body><details open><summary>s</summary><p>{x}</p></details></body>")), 1)
        self.assertEqual(gk.nagai_setsumei(f'<body><p><span class="inyo">{x}</span>a</p><blockquote><p>{x}</p></blockquote></body>'), [])
        # 段落が閉じたあとの字は、その段落に数えない
        self.assertEqual(gk.nagai_setsumei(f"<body><ul><li>a</li></ul><div>{x}</div></body>"), [])

    def test_hikoshiki_link(self):
        G = gamen.Data()
        # 題の下の断りは gamen-hikoshiki だけで、リンクの文は置かない
        self.assertNotIn("<a", gamen.hikoshiki(G.K))
        self.assertIn('class="ln-babout" href="about.html"', gamen.bar(G.K, "index.html"))

    def test_shihyo(self):
        # 計画の指標の表の段落（docs/design.md 4節。2026-12-14）：引用のあとに指標の表組、その下に gamen-shihyo-chui の開け閉め
        G = gamen.Data()
        F = gamen.Fuda(G)
        KJ = gamen.Kiji(G, F)
        T = G.teikei
        it = gamen.Item("「体系\n住宅関連の」")
        hy = gamen.Item(f"| {T['kisai-shihyo-ran-shihyo']} | {T['kisai-shihyo-ran-suchi']} |\n| --- | ---: |\n| 入居率 | 95% |")
        hy.kids = [gamen.Item(T["kisai-shihyo-kakunin-ari"]), gamen.Item(T["kisai-shihyo-setsumei"].partition("。")[2])]
        it.kids = [hy, gamen.Item("日付：2023年3月")]
        h = KJ.html(it)
        self.assertIn("<blockquote>体系<br>住宅関連の</blockquote>", h)
        self.assertIn('<figure class="ln-hyo ln-shihyo-hyo">', h)
        self.assertIn('<th scope="row">入居率</th><td class="r">95%</td>', h)
        self.assertLess(h.index("</figure>"), h.index(gamen.E(G.K.bun("gamen-shihyo-chui"))))
        self.assertNotIn(T["kisai-shihyo-setsumei"].partition("。")[0], h)
        self.assertEqual(gk.nagai_setsumei("<body>" + h + "</body>"), [])
        # 引用に残す行が無い記述（空の「」）は、引用の枠を出さない
        it2 = gamen.Item("「」")
        it2.kids = [hy]
        self.assertNotIn("<blockquote>", KJ.html(it2))


class TestSetsumei(unittest.TestCase):
    """説明の書き方（docs/design.md 4節）：4つの小見出しと「項目｜内容」の行、その形の検査。"""

    def test_gyo(self):
        G = gamen.Data()
        a, b = gamen.gyo(G.K, "gamen-sx-iken")
        self.assertEqual((a, b), ("意見や評価", "加えていません"))
        a, b = gamen.gyo(G.K, "gamen-sx-nai-kanren", names="\0", naiyo='<a href="x">y</a>')
        self.assertIn('<a href="x">y</a>', b)
        with self.assertRaises(SystemExit):
            gamen.gyo(G.K, "gamen-about")
        h = gamen.setsumei(G.K, [("a", "b")], [], [("c", "d")], [])
        self.assertEqual(h.count("<h3"), 2)
        self.assertIn(gamen.E(G.K.bun("gamen-sx-h-mikata")), h)
        self.assertNotIn(gamen.E(G.K.bun("gamen-sx-h-tsukuri")), h)

    def test_katachi(self):
        x = '<section class="ln-sec" id="s-about"><p>あ。い。う。</p><dl><dt>a</dt><dd>' + "え" * 81 + '</dd></dl></section>'
        self.assertEqual(len(gk.setsumei_katachi("ronten-x.html", "<body>" + x + "</body>")), 2)
        # 使い方のページ：後半の領域（「論点ノートとは」の段落）は3文まで、前半の節は2文まで。手順の箇条書きのある内容は字の数を見ない
        y = f'<section class="ln-sec ln-abt" id="{gamen.ABOUT_ATO}"><p>あ。い。う。</p></section>'
        self.assertEqual(gk.setsumei_katachi(gamen.ABOUT, "<body>" + y + "</body>"), [])
        self.assertEqual(len(gk.setsumei_katachi(gamen.ABOUT, "<body>" + y.replace(gamen.ABOUT_ATO, "t-1") + "</body>")), 1)
        z = '<section class="ln-sec ln-tsec" id="t-9"><dl><dt>a</dt><dd><ol class="ln-tejun"><li>' + "え" * 90 + '</li></ol></dd></dl></section>'
        self.assertEqual(gk.setsumei_katachi(gamen.ABOUT, "<body>" + z + "</body>"), [])


class TestJijitsu(unittest.TestCase):
    """ページごとの事実（町の資料の並びの根拠、質問の読んだ範囲）を、短い行にして残す（docs/design.md 4節）。"""

    def test_kata(self):
        G = gamen.Data()
        T = G.teikei
        l = T["narabi-ue-joui"].format(keikaku="計画A", aite="「総合計画」", basho="10ページ")
        k, v = gamen.katachi_yomu(T, ["narabi-ue-inyo", "narabi-ue-joui"], l)
        self.assertEqual((k, v["keikaku"], v["aite"], v["basho"]), ("narabi-ue-joui", "計画A", "「総合計画」", "10ページ"))
        a, b, raw = gamen.gyo_kata(G.K.ji("gamen-nb-joui"), v)
        self.assertTrue(raw)
        self.assertIn('<span class="namae">計画A</span>', a)
        self.assertIn("10ページ", b)
        self.assertIsNone(gamen.katachi_yomu(T, ["narabi-ue-joui"], "ちがう文"))

    def test_hoiku11(self):
        import gamen_ronten as mr
        G = gamen.Data()
        R = mr.Ronten(G, "hoiku11", {}, {}, yoten_mode=False)
        R.take_shirushi()
        rows = R.hani_rows()
        t = "".join(a + b for a, b, _ in rows)
        for w in ("16", "2025年3月〜2025年12月", "76", "2017年3月〜2026年6月", "520"):
            self.assertIn(w, t)
        h = R.ichiran_html()
        self.assertIn(gamen.E(G.K.bun("gamen-nb-sum")), h)
        # 2026-12-13：再編整備計画の記述が hoiku11 に付いたので、資料の並びの根拠は、再編整備計画の章立ての要素の文とページになった（前は「8ページ」）
        self.assertIn("26ページ", h)

    def test_shiryo_zero(self):
        # 町の資料の一覧の行の質問の数が0件のときは、質問の字を出さない（docs/design.md 4節の論点のページの6。2026-12-14）
        import gamen_kensa as gk
        import gamen_ronten as mr
        G = gamen.Data()
        R = mr.Ronten(G, "b24-121", {"b24-121": "ronten-b24-121.html"}, {}, yoten_mode=False)
        rows = R.ichiran_rows()
        self.assertTrue(any(q == "0" for _, _, q, _ in rows))
        h = R.html()
        self.assertEqual(gk.shiryo_zero_kensa(h, G.teikei), [])
        self.assertNotIn("議会で取り上げられた質問 0件", h)
        self.assertTrue(gk.shiryo_zero_kensa(h.replace("</ul>", "<li>議会で取り上げられた質問 0件</li></ul>", 1), G.teikei))
        # 1件以上の行は前のまま
        R2 = mr.Ronten(G, "hoiku02", {"hoiku02": "ronten-hoiku02.html"}, {}, yoten_mode=False)
        n = [q for _, _, q, _ in R2.ichiran_rows() if q != "0"]
        self.assertTrue(n)
        self.assertIn(f"議会で取り上げられた質問 {n[0]}件", R2.ichiran_html())

    def test_theme_ichi(self):
        # テーマでの位置は、theme の応答の続きも通して読む（docs/design.md 4節の論点のページの6。2026-12-14）。
        # hoiku100 のグループ「障がいのある子どもへの支援」は theme=hoiku の続きの応答にあり、前は ### の見出しを落としていた
        import gamen_kensa as gk
        G = gamen.Data()
        self.assertEqual(gk.theme_ichi_kensa(G)[0], [])
        ps = [p for p in gamen.ichi(G).of("hoiku100") if p["tool"] == "theme"]
        self.assertEqual([(p["h3"], p["gid"]) for p in ps],
                         [("日野町幼児教育保育施設再編整備計画の章立てに該当しない論点", "hoiku:障がいのある子どもへの支援")])
        t = G.K.bun("mcp-midashi-tsuzuki", midashi="論点の一覧")
        x = gk.tsunagu(["a\n# 題\n（1／2）\n## 論点の一覧\n### 見出し", f"注意\n# 題\n（2／2）\n## {t}\n#### グループ"], t)
        self.assertEqual(x, "a\n# 題\n（1／2）\n## 論点の一覧\n### 見出し\n#### グループ")

    def test_zero(self):
        # 質問が0件の論点（docs/design.md 4節の論点のページの6の「質問が0件の論点」。2026-12-13）：領域は gamen-gikai-zero の1行、
        # 件数とすべて開く・閉じるを出さない。読んだ範囲の行は、節の頭の文から作る
        import gamen_kensa as gk
        import gamen_ronten as mr
        G = gamen.Data()
        K = G.K
        # b24-100 は taio/shudai-mada.tsv に無い（gamen-gikai-zero）。b24-123 はある（mcp-issue-hani-mada。SCHEMA.md 7.10。2026-12-13）。
        # b24-121 は 2026-12-14 に足した論点の読み取りを取り込んで表から外した
        self.assertNotIn("b24-100", G.taio_mada)
        self.assertIn("b24-123", G.taio_mada)
        self.assertNotIn("b24-121", G.taio_mada)
        R0 = mr.Ronten(G, "b24-100", {"b24-100": "ronten-b24-100.html"}, {}, yoten_mode=False)
        h0 = R0.html()
        self.assertEqual(gk.zero_kensa(h0, K), ([], True))
        self.assertIn(f'<p class="ln-zero">{gamen.E(K.bun("gamen-gikai-zero"))}</p>', h0)
        self.assertNotIn(gamen.E(K.bun("mcp-issue-hani-mada")), h0)
        self.assertTrue(gk.zero_kensa(h0, K, True)[0])   # 表にあるはずのページに gamen-gikai-zero があると止まる
        R = mr.Ronten(G, "b24-123", {"b24-123": "ronten-b24-123.html"}, {}, yoten_mode=False)
        h = R.html()
        self.assertEqual(gk.zero_kensa(h, K, True), ([], True))
        self.assertTrue(gk.zero_kensa(h, K)[0])   # 表に無いはずのページに mcp-issue-hani-mada があると止まる
        self.assertIn(f'<p class="ln-zero">{gamen.E(K.bun("mcp-issue-hani-mada"))}</p>', h)
        self.assertNotIn(gamen.E(K.bun("gamen-gikai-zero")), h)
        self.assertNotIn("data-akeru", h)
        # 見出しの横、左のメニュー、印刷の窓に「0件」が無い（町の資料の一覧の「議会で取り上げられた質問 0件」も、2026-12-14 から出さない）
        self.assertNotIn(f'<span class="ln-hosoku">{gamen.E(K.bun("gamen-kazu-shitsumon", n=0))}</span>', h)
        self.assertNotIn(gamen.E(K.bun("gamen-kazu-shurui", shu=R.N["gikai"], n=0)), h)
        self.assertNotIn(f'<span class="ln-hosoku">{gamen.E(K.bun("gamen-kazu", n=0))}</span>', h)
        self.assertNotIn(gamen.E(K.bun("gamen-sx-bubun").partition("｜")[2]), h)
        self.assertNotIn(gamen.E(K.bun("gamen-yo-insatsu")), h)
        # 読み取りがまだの論点の読んだ範囲の行は gamen-hn-mada の1行だけ（docs/design.md 4節の issue の5。2026-12-14）。表に無い論点は前のまま
        self.assertEqual(R.hani_rows(), [gamen.gyo_kata(K.ji("gamen-hn-mada"), {})])
        self.assertEqual(gk.hn_mada_kensa(h, K, True), [])
        self.assertTrue(gk.hn_mada_kensa(h, K, False))
        self.assertEqual(gk.hn_mada_kensa(h0, K, False), [])
        self.assertTrue(gk.hn_mada_kensa(h0, K, True))
        t = "".join(a + b for a, b, _ in R0.hani_rows())
        for w in ("2017年3月〜2026年6月", "520", "2017年3月〜2026年7月"):
            self.assertIn(w, t)
        # 件数とすべて開くが残っていると止まる
        x = h.replace('<h2 id="s-gikai-h">', '<span class="ln-tools"><button data-akeru="1"></button></span><h2 id="s-gikai-h">')
        self.assertTrue(gk.zero_kensa(x, K, True)[0])
        self.assertTrue(gk.zero_kensa(h.replace(gamen.E(K.bun("mcp-issue-hani-mada")), "x"), K, True)[0])
        # 質問のあるページには、gamen-gikai-zero の文が無い
        R2 = mr.Ronten(G, "hoiku02", {"hoiku02": "ronten-hoiku02.html"}, {}, yoten_mode=False)
        h2 = R2.html()
        self.assertEqual(gk.zero_kensa(h2, K), ([], False))
        x = h2.replace('<article class="ln-qa"', f'<p>{gamen.E(K.bun("mcp-issue-hani-mada"))}</p><article class="ln-qa"', 1)
        self.assertTrue(gk.zero_kensa(x, K)[0])


class TestSideMei(unittest.TestCase):
    """左のメニューの論点の名前には、計画の名前を添えない（同じ名前になるときだけ添える）。docs/design.md 4節。"""

    def test_mei(self):
        import types
        import gamen_ronten as mr
        G = gamen.Data()
        ids = [i for i in sorted(G.jiko) if i in G.kei][:3]
        files = {i: f"ronten-{i}.html" for i in ids}
        C = {"tree": {"①": [["1", "", [["g1", [[i, 0] for i in ids]]]]]}, "matome_d": {"g1": {"n": "グループ"}}, "jishin": {}}
        R = types.SimpleNamespace(C=C, D=G, files=files, iid=ids[0], SIDE_MAX=12, SIDE_MADO=10)
        R.narabi = lambda: mr.Ronten.narabi(R)
        _, h = mr.Ronten.group_side(R, {"b": "①", "k": "1", "g": "g1"})
        self.assertNotIn(gamen.E(G.kei_soe_ji(ids[1])), h)
        # 同じ名前の論点が2つあるときは、その行に計画の名前を添える
        G.jiko[ids[1]] = dict(G.jiko[ids[1]], name=G.jiko[ids[2]]["name"], jotai=G.jiko[ids[2]]["jotai"])
        _, h = mr.Ronten.group_side(R, {"b": "①", "k": "1", "g": "g1"})
        self.assertIn(gamen.E(G.kei_soe_ji(ids[2])), h)


class TestKumikata(unittest.TestCase):
    """画面の組み方（docs/design.md 4節の「画面の組み方の見直し」と5節の「画面の組み方」。2026-12-04 の依頼者の指摘による見直しの案）。"""

    def test_gamen_dake(self):
        # tools/gamen.css の LN-DS の間の規則は、どれも @media screen の中（印刷の形を変えない）
        c = gamen.ds_css()
        d, top = 0, []
        i = 0
        while i < len(c):
            if c.startswith("/*", i):
                i = c.index("*/", i) + 2
                continue
            ch = c[i]
            if ch == "{":
                if d == 0:
                    top.append(c[:i].rsplit("}", 1)[-1].split("*/")[-1].strip())
                d += 1
            elif ch == "}":
                d -= 1
            i += 1
        self.assertEqual(d, 0)
        self.assertTrue(top)
        self.assertTrue(all(x.startswith("@media screen") for x in top), top)
        # 幅の値は5節の値の表から入る（--ln-honbun、--ln-honbun-1retsu）
        A = dict(gamen.atai())
        self.assertEqual((A["--ln-honbun"], A["--ln-honbun-1retsu"]), ("760px", "1050px"))
        self.assertIn("var(--ln-honbun)", c)
        # 分野の表示と検索結果の型に、写す所が1つある
        with open(gamen.SAGASU_TPL, encoding="utf-8") as f:
            self.assertEqual(f.read().count("<!--LN-DS-CSS-->"), 1)


class TestBunyaInsatsu(unittest.TestCase):
    """分野の表示の印刷（docs/design.md 4節の「分野の表示の印刷」。2026-12-03）。"""

    def test_onaji_buhin(self):
        # 窓とリンクの CSS は tools/gamen.css の LN-MADO の間で、論点のページの ID の行の CSS は入れない
        c = gamen.mado_css()
        for x in (".ln-plink{", ".ln-pbtn{", ".ln-insp{", ".ln-insl,", ".ln-insb{"):
            self.assertIn(x, c)
        self.assertNotIn("ln-idrow", c)
        self.assertNotIn("ln-rp", c)
        with open(gamen.CSS_PATH, encoding="utf-8") as f:
            self.assertEqual(f.read().count(c.strip()), 1)
        # 上と下の欄の規則を作る関数は1つで、論点のページのスクリプトは、それを使う
        self.assertIn("function lnHako(d,shita)", gamen.HAKO_SCRIPT)
        self.assertLess(gamen.SCRIPT.index(gamen.HAKO_SCRIPT), gamen.SCRIPT.index(gamen.INSATSU_SCRIPT))
        self.assertIn("mb=lnHako(d,d.shita)", gamen.INSATSU_SCRIPT)
        self.assertNotIn("@top-left", gamen.INSATSU_SCRIPT)

    def test_kata(self):
        # 型：画面と印刷は、同じ関数（kihonNaka）で基本施策の中を作り、並びの決まり（計画の見出しの並べ替え）は1か所
        import gamen_sagasu as gs
        with open(gs.TEMPLATE, encoding="utf-8") as f:
            t = f.read()
        self.assertEqual(t.count("function kihonNaka(b,sel,pr)"), 1)
        self.assertEqual(t.count("kihonNaka(b,sel,false)"), 1)
        self.assertEqual(t.count("kihonNaka(b,s,true)"), 1)
        self.assertEqual(t.count("b.ids.length-a.ids.length"), 1)
        for x in ("<!--LN-INSBTN-->", "<!--LN-INSP-->", "<!--LN-INSATSU-CSS-->", "/*LN-HAKO-SCRIPT*/",
                  '<div class="ln-pr ln-prhead" id="ln-prhead"></div>', '<div class="ln-pr" id="ln-prb"></div>'):
            self.assertEqual(t.count(x), 1, x)
        # 用紙と余白は PAPER から作る
        P = gamen.PAPER
        self.assertIn(f"@page ln-bp{{size:A4 portrait;margin:{P['ue']}mm {P['hidari']}mm}}", gs.insatsu_css())

    def test_kensa(self):
        import gamen_sagasu as gs
        import json
        G = gamen.Data()
        K = G.K
        hi = gamen.han()["hi"]
        KD = {k: K.h2[k] for k in gk.BUNYA_INSATSU_K}

        def page(mado, kd=KD, hi=hi, btn=None, owari=None):
            btn = gamen.insatsu_btn(K) if btn is None else btn
            owari = gs.prowari_html(K) if owari is None else owari
            return (f'<html><head><style>x</style>{gs.insatsu_css()}</head><body>'
                    f'<div class="ln-kazurow" id="kazurow"><p class="ln-hosoku" id="hosoku"></p>{btn}</div>'
                    '<div class="ln-pr ln-prhead" id="ln-prhead"></div><div class="ln-pr" id="ln-prb"></div>' + owari +
                    f'{mado}<script>{gamen.HAKO_SCRIPT}</script><script>\nconst D=' + json.dumps(dict(K=kd, hi=hi), ensure_ascii=False)
                    + ';\n</script></body></html>')
        m = gs.insatsu_mado(G)
        self.assertEqual(gk.bunya_insatsu_kensa(page(m), K), [])
        # リンクが無い、範囲の行が1つ、言葉の字が違う、作成日が違う
        self.assertTrue(gk.bunya_insatsu_kensa(page(m, btn=""), K))
        m1 = m.replace('<input type="radio" name="ln-hani" value="kihon">', '<input type="checkbox" name="ln-hani" value="kihon">')
        self.assertTrue(any("範囲の行" in x for x in gk.bunya_insatsu_kensa(page(m1), K)))
        kd = dict(KD, **{"sagasu-insatsu-id": "ID {id}"})
        self.assertTrue(any("sagasu-insatsu-id" in x for x in gk.bunya_insatsu_kensa(page(m, kd=kd), K)))
        self.assertTrue(any("作成日" in x for x in gk.bunya_insatsu_kensa(page(m, hi="2000年1月1日"), K)))
        # 印刷の終わり（2026-12-13）：型が無い、行の字が違う
        self.assertTrue(any("ln-prowari-t" in x for x in gk.bunya_insatsu_kensa(page(m, owari=""), K)))
        o = gs.prowari_html(K).replace(gamen.E(K.bun("gamen-insatsu-ichizuke").partition("｜")[2]), "x")
        self.assertTrue(any("印刷の終わりの行" in x for x in gk.bunya_insatsu_kensa(page(m, owari=o), K)))

    def test_owari(self):
        # 印刷の終わり（docs/design.md 4節の「印刷の終わり」。2026-12-13）：3つの印刷で同じ部品。行の並びは、固有の行、作成日、位置づけ
        K = gamen.Data().K
        x = gamen.insatsu_owari(K, [gamen.gyo(K, "gamen-insatsu-kakunin-gyo")])
        self.assertEqual(gk.owari_kensa(x, K, [("gamen-insatsu-kakunin-gyo", {})], gamen.han()["hi"]), [])
        self.assertEqual(x.count("<dt>"), 3)
        self.assertNotIn(gamen.E(K.bun("gamen-foot-sakusei")), x)
        # トップページは作成日の行を置かない
        y = gamen.insatsu_owari(K, [gamen.gyo(K, "gamen-insatsu-kakunin-gyo")], hi=False)
        self.assertEqual(y.count("<dt>"), 2)
        self.assertEqual(gk.owari_kensa(y, K, [("gamen-insatsu-kakunin-gyo", {})], ""), [])
        self.assertTrue(gk.owari_kensa(y, K, [("gamen-insatsu-kakunin-gyo", {})], gamen.han()["hi"]))
        self.assertTrue(gk.owari_kensa(x + x, K, [("gamen-insatsu-kakunin-gyo", {})], gamen.han()["hi"]))
        # 位置づけの行は、言葉の表の文のまま（作業用の値が空のとき）
        a, _, z = K.bun("gamen-insatsu-ichizuke").partition("｜")
        self.assertEqual(gamen.ichizuke_gyo(K), (a, gamen.E(z)))
        # CSS は1か所（tools/gamen.css の LN-MADO の間。分野の表示にも写す）
        self.assertIn(".ln-prowari{", gamen.mado_css())

    def test_print_wakeru(self):
        # ページの中の <style> では、@media print の中だけ印刷の文字の大きさを使ってよい
        import gamen_browser as gb
        x = ".a{font-size:var(--ln-fs)}@media print{.b{font-size:var(--ln-pfs)}.c{font-size:var(--ln-pfs-sub)}}.d{color:red}"
        soto, naka = gb.print_wakeru(x)
        self.assertNotIn("--ln-pfs", soto)
        self.assertIn(".d{color:red}", soto)
        self.assertEqual(naka.count("--ln-pfs"), 2)
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "a.html"), "w", encoding="utf-8") as f:
                f.write("<style>.a{font-size:var(--ln-pfs)}@media print{.b{font-size:var(--ln-pfs)}}</style>")
            out = gb.moji_ookisa(d, ["a.html"])
        self.assertEqual(len(out), 1)
        self.assertIn("var(--ln-pfs)", out[0])


if __name__ == "__main__":
    unittest.main()


class TestMinaoshi(unittest.TestCase):
    """論点ノートの画面の見直し（docs/design.md 4節・5節。2026-12-01）：印の表示、論点の行の形、論点の数、文字の段（大きさと太さ）。"""

    @classmethod
    def setUpClass(cls):
        cls.G = gamen.Data()

    def test_mark(self):
        G = self.G
        F = gamen.Fuda(G)
        self.assertEqual(F.mark(G.taio["質問と事項の対応の表 yomi が「一致」"]), "")
        self.assertEqual(F.mark(G.taio["質問と事項の対応の表 question"]), "")
        self.assertIn("ln-j ikkai", F.mark(G.taio["質問と事項の対応の表 yomi が「1回だけ」"]))
        self.assertIn("ln-j hito", F.mark(G.teikei["shitsumon-kakutei"]))

    def test_ronten_item(self):
        G = self.G
        P = gamen.Page(G, "x", {"kokyo11": "ronten-kokyo11.html"})
        h = P.ronten_item("地区公民館制度（issue：kokyo11）　あわせて取り上げられた質問項目 9件　グループ：公民館（issue：chiiki:公民館）"
                          "　グループ：公民館の制度と運営（issue：kokyo:公民館の制度と運営）　（テーマ：公共施設の再編）")
        self.assertTrue(h.startswith('<a class="namae" href="ronten-kokyo11.html">地区公民館制度</a><span class="ln-hosoku">'))
        # 欄の名前と値を離さず、グループは「、」でつなぎ、テーマはかっこで囲まない
        self.assertIn('グループ：<span class="namae">公民館</span>、<span class="namae">公民館の制度と運営</span>', h)
        self.assertIn('テーマ：<span class="namae">公共施設の再編</span>', h)
        self.assertNotIn("（テーマ", h)

    def test_kazu_kensa(self):
        K = self.G.K
        def k(x):
            return f'<span class="ln-hosoku">{gamen.E(K.bun("gamen-kazu", n=x))}</span>'
        n = k(2)
        ih = f'<a href="sagasu.html#b=%E2%91%A0">① 子ども {n}</a><a href="sagasu.html#b=%E2%91%A1">② 学校 {k(1)}</a>'
        D = {"R": {"a": {"pg": True}, "b": {"pg": True}, "c": {"pg": False}},
             "taikei": [{"b": [{"no": "①", "sec": [["1", "", [[None, [["a", 0], ["c", 0]]]]], ["t", "", [[None, [["b", 0]]]]]]},
                               {"no": "②", "sec": [["1", "", [[None, [["a", 0]]]]], ["2", "", [[None, [["a", 0]]]]]]}]}]}
        out, wa = gk.kazu_kensa(["ronten-a.html", "ronten-b.html"], ih, D, K)
        self.assertEqual(out, [])
        self.assertEqual(wa, {"②": (2, 1)})
        out, _ = gk.kazu_kensa(["ronten-a.html", "ronten-b.html"], ih.replace(n, k(3)), D, K)
        self.assertEqual(len(out), 1)

    def test_dan(self):
        import gamen_browser as gb
        x = gb.dan_mondai({"bad": [[32, 800, "a"], [16, 400, "b"], [15, 700, "c"]], "h": [["H4", 18, "d"], ["H2", 24, "e"], ["H3", 18, "f"]]})
        self.assertEqual(len(x), 5)


class TestHoumon(unittest.TestCase):
    """クリック済みのリンクの色（docs/design.md 5節。2026-12-02）。"""

    def test_houmon(self):
        import gamen_browser as gb
        self.assertAlmostEqual(gb.akarusa_hi("#6B2A8C", "#0C2547"), 1.70, places=2)
        self.assertEqual(round(gb.akarusa_hi("#000000", "#FFFFFF"), 1), 21.0)
        rows, mondai = gb.houmon_kensa()
        self.assertEqual(mondai, [])
        hiku = [x for x, c, hi, t in rows if hi < gb.HOUMON_MIN]
        self.assertIn(".ln-bar", hiku)
        self.assertIn(".ln-foot", hiku)
        self.assertEqual(gb.css_kisoku("a{color:red}@media print{b{color:blue}}@media (max-width:1px){c{x:y}}"),
                         [("a", "color:red"), ("c", "x:y")])


class TestTsukai(unittest.TestCase):
    """使い方のページ（docs/design.md 4節の「使い方」と「使い方の画面の画像」。2026-12-02）。"""

    def test_hyo(self):
        hyo = gt.Hyo()
        self.assertTrue(hyo.hajime)
        self.assertEqual(sorted(hyo.setsu, key=int), [str(i) for i in range(1, 12)])
        # 節 10 は印刷（2026-12-04）。前の節 10「そのほか」は 11 で、印刷の1行は無い
        self.assertEqual(hyo.setsu["10"]["koumoku"], "印刷する・PDF に保存する")
        self.assertEqual(hyo.setsu["11"]["koumoku"], "そのほか")
        self.assertNotIn("印刷", [r["koumoku"] for r in hyo.gyo if r["setsu"] == "11"])
        self.assertEqual([r["n"] for r in hyo.gyo if r["setsu"] == "10" and r["n"]], ["1", "2", "3", "4"])
        for g, r in hyo.gazo.items():
            self.assertLessEqual(len([x for x in hyo.gyo if x["gazo"] == g]), gt.SHIRUSHI_MAX)
            self.assertIn(r["haba"], ("1280", "390"))
        # 例は、論点「待機児童数」（hoiku02）で通す（トップページ、検索、分野の表示を除く撮影は、そのページ）
        self.assertEqual({r["page"] for r in hyo.gazo.values() if r["page"].startswith("ronten-")}, {"ronten-hoiku02.html"})
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "t.tsv")
            with open(p, "w", encoding="utf-8") as f:
                f.write("\t".join(gt.COLS) + "\nsetsu\t1\t\t\t\t\t\t\t\t\tx\ngyo\t1\tg\t1\t\t\t\t#a\t\t\tk\tn\n")
            with self.assertRaises(SystemExit):
                gt.Hyo(p)   # 撮影の行の無い画像

    def test_oku(self):
        # 印どうしは縦か横に aida 以上離れ、前の印に重なるときは別の候補に置く
        aida = gt.aida_of(1280)
        self.assertGreater(aida, gt.SHIRUSHI_SEMAI)
        z = gt.oku([(100, 100, 300, 120), (100, 110, 300, 130), (100, 120, 300, 140)], aida, gt.hanare_of(1280))
        for i in range(len(z)):
            for j in range(i + 1, len(z)):
                self.assertTrue(abs(z[i][0] - z[j][0]) >= aida or abs(z[i][1] - z[j][1]) >= aida)
        self.assertFalse(z[0][2])
        self.assertTrue(z[1][2])
        # 列 ichi の候補を先に試す
        z = gt.oku([(100, 100, 300, 120)], aida, 20, ["migi"])
        self.assertEqual(z[0][:2], (320, 110))
        # 画面の字と部品に重なる候補は使わない（左に字があれば右に置き、どこにも置けなければ止める）
        z = gt.oku([(100, 100, 300, 120)], aida, 20, (), [(60, 95, 95, 125)], 10)
        self.assertEqual(z[0][:2], (320, 110))
        with self.assertRaises(SystemExit):
            gt.oku([(100, 100, 300, 120)], aida, 20, (), [(0, 0, 1000, 1000)], 10)
        # 画像の外に出る印のために、まわりに余白を足す
        self.assertEqual(gt.kakucho([(0, 50, False)], 100, 100, 20), (10, 0, 0, 0))

    def test_page_url(self):
        u = gt.page_url("/x", "sagasu.html?q=待機児童#b=①&k=3")
        self.assertTrue(u.startswith("file:///x/sagasu.html?q=%E5%BE%85"))
        self.assertIn("#b=%E2%91%A0&k=3", u)

    def test_page(self):
        G = gamen.Data()
        hyo = gt.Hyo()
        ichi = ichi_rei(hyo)
        h = bg.about_html(G, ichi, hyo)
        # 画像ごとに印を重ね、番号と内容の行を置く。手順の行は番号の箇条書き。href の行は後半の節へのリンク
        self.assertEqual(h.count('<figure class="ln-tg">'), len(hyo.gazo))
        self.assertEqual(h.count('class="ln-tm"'), sum(len(v["shirushi"]) for v in ichi["gazo"].values()))
        self.assertIn('<ol class="ln-tejun">', h)
        self.assertIn('loading="lazy"', h)
        for r in hyo.gyo:
            if r["href"]:
                self.assertIn(f'<a href="{r["href"]}">', h)
        self.assertEqual(gk.setsumei_katachi(gamen.ABOUT, h), [])
        self.assertEqual(gk.waku_kyotsu(gamen.ABOUT, h, G.K), [])
        # ichi.json に無い画像があれば止める
        del ichi["gazo"][next(iter(ichi["gazo"]))]
        with self.assertRaises(SystemExit):
            bg.about_html(G, ichi, hyo)

    def test_kensa(self):
        G = gamen.Data()
        hyo = gt.Hyo()
        ichi = ichi_rei(hyo)
        h = bg.about_html(G, ichi, hyo)
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, gt.DIR))
            for v in ichi["gazo"].values():
                open(os.path.join(d, v["file"]), "wb").close()
            # 「」の字は、撮った画面の字か、節の確認のページにある
            moji = "\n".join(w for r in hyo.gyo + list(hyo.setsu.values()) for x in (r["koumoku"], r["naiyo"]) for w in gk.KAGI.findall(x))
            for v in ichi["gazo"].values():
                v["moji"] = moji
            for r in hyo.setsu.values():
                if r["page"]:
                    with open(os.path.join(d, r["page"]), "w", encoding="utf-8") as f:
                        f.write("<body>" + moji + "</body>")
            with open(os.path.join(d, gt.DIR, gt.ICHI), "w", encoding="utf-8") as f:
                __import__("json").dump(ichi, f, ensure_ascii=False)
            idx = f'<p class="ln-itsukai"><a href="{gamen.ABOUT}">{gamen.E(G.K.bun("gamen-i-tsukai"))}</a></p>'
            self.assertEqual(gk.tsukai_kensa(d, h, idx, G.K), [])
            # 撮った画面に無い字、トップページの1行が無い、初めから開いた後半の節
            for v in ichi["gazo"].values():
                v["moji"] = ""
            with open(os.path.join(d, gt.DIR, gt.ICHI), "w", encoding="utf-8") as f:
                __import__("json").dump(ichi, f, ensure_ascii=False)
            x = gk.tsukai_kensa(d, h.replace('<details class="ln-abd" id="s-han">', '<details class="ln-abd" open id="s-han">'), "", G.K)
            self.assertTrue(any("撮った画面に無い" in y for y in x))
            self.assertTrue(any("トップページ" in y for y in x))
            self.assertTrue(any("初めから開いている" in y for y in x))

    def test_index(self):
        # トップページの検索の例の下に、使い方への1行
        G = gamen.Data()
        self.assertIn(f'class="ln-babout" href="{gamen.ABOUT}">{gamen.E(G.K.bun("gamen-nav-tsukai"))}</a>', gamen.bar(G.K, "index.html"))

    def test_rei(self):
        # 検索の例の最後の論点の ID と、その下の補足の1行（docs/design.md 4節。2026-12-03）
        import gamen_sagasu as gs
        G = gamen.Data()
        K = G.K
        rei = gamen.rei(K)
        self.assertEqual(rei[-1], (K.bun("sagasu-rei-4"), K.bun("sagasu-rei-4-q")))
        self.assertEqual(len(rei), 4)
        ido = f'<p class="ln-hosoku ln-irei-id">{gamen.E(K.bun("sagasu-rei-id"))}</p>'
        idx = f'<p class="ln-irei"><a href="{gamen.SAGASU}?q={K.bun("sagasu-rei-4-q")}">{gamen.E(K.bun("sagasu-rei-4"))}</a></p>' + ido
        sg = (f'<details class="ln-howto" id="howto">{gs.howto_html(G)}</details>'
              f'<div id="ichiran"><p class="ln-ex">{gamen.rei_buttons(K)}</p>{ido}</div>')
        self.assertEqual(gk.rei_kensa(idx, sg, K), [])
        x = gk.rei_kensa(idx.replace(ido, ""), sg.replace(ido, ""), K)
        self.assertEqual(len(x), 2)
        self.assertTrue(any("トップページ" in y for y in x) and any("初めの表示" in y for y in x))


class TestKihonNarabi(unittest.TestCase):
    """分野の表示の基本施策の中の順（docs/design.md 4節の「基本施策の中の順」。2026-12-03）と、検索のしかたの論点の ID の行。"""

    @staticmethod
    def data(j):
        # 基本施策そのものの印は、名前が基本施策の名前（節の名前の番号のあと）と同じで、置いた基本施策がそこだけの論点（2026-12-13）。
        # b01-k3 は ID の形の論点、t9 はテーマの形の ID の論点（4つの題材の分野の形）で、どちらも同じ印で決まる
        R = {i: {"pg": True, "n": i, "p": [["①", "3", "", 0]]} for i in ("b01-k3", "p1", "p2", "p3", "p4", "q", "a", "r", "s", "t9")}
        R["b01-k3"]["n"] = R["t9"]["n"] = "基本施策C"
        R["r"]["p"] = [["①", "t", "", 0]]
        R["q"]["p"] = [["①", "3", "", 0], ["①", "x", "", 0]]
        for i, k in (("p1", "計画B"), ("p2", "計画B"), ("p3", "計画A"), ("p4", "計画C"), ("r", "計画A")):
            R[i]["k"] = k
        R["s"]["pg"] = False
        return {"R": R, "taikei": [{"b": [{"no": "①", "j": j, "sec": [
            ["3", "(3)基本施策C", [[None, [["b01-k3", 0]]], ["g1", [["a", 0], ["p1", 0]]],
                                  [None, [["p1", 0], ["p3", 0], ["q", 0], ["p2", 0], ["p4", 0], ["s", 0]]], [None, [["t9", 1]]]]],
            ["x", "", [[None, [["q", 0]]]]], ["t", "", [[None, [["r", 0]]]]]]}]}]}

    def test_narabi(self):
        D = self.data({"3": ["b01-k3", "t9"]})
        N = gk.kihon_narabi(D)
        # 基本施策そのもの（2つ以上はデータの j の並び＝事項の表の順）、計画（多い順、同じ数なら名前の順。中の並びは前のまま）、
        # グループ、そのほか
        self.assertEqual(N[("①", "3")]["bloc"], [("j", "", ["b01-k3", "t9"]), ("k", "計画B", ["p1", "p2"]), ("k", "計画A", ["p3"]),
                                                ("k", "計画C", ["p4"]), ("g", "g1", ["a", "p1"]), ("s", "", ["q"])])
        # j の並びが表示の順を決める（出てくる順ではない）
        self.assertEqual(gk.kihon_narabi(self.data({"3": ["t9", "b01-k3"]}))[("①", "3")]["bloc"][0], ("j", "", ["t9", "b01-k3"]))
        # 基本施策を特定していない節（x・t）は1つにまとめ、同じ順にする
        self.assertEqual(N[("①", "x")]["bloc"], [("k", "計画A", ["r"]), ("s", "", ["q"])])
        out, kazu = gk.narabi_kensa(D)
        self.assertEqual(out, [])
        self.assertEqual((kazu["jishin"], kazu["kei"], kazu["kei_basho"], kazu["sonota"], kazu["sonota_basho"]), (2, 5, 2, 2, 2))

    def test_kensa(self):
        # 印が無い（名前と置いた先が基本施策そのものの論点が「そのほか」に入る）。テーマの形の ID でも見落とさない
        x = gk.narabi_kensa(self.data({"3": ["b01-k3"]}))[0]
        self.assertTrue(any("t9" in y for y in x))
        self.assertTrue(any("b01-k3" in y for y in gk.narabi_kensa(self.data({}))[0]))
        # 名前が基本施策の名前でない論点に印がある
        self.assertTrue(any("['q']" in y for y in gk.narabi_kensa(self.data({"3": ["q"]}))[0]))
        # 並びが事項の表の順（R の順）でない
        self.assertTrue(any("['t9', 'b01-k3']" in y for y in gk.narabi_kensa(self.data({"3": ["t9", "b01-k3"]}))[0]))
        # 置いた基本施策が2つある論点は、名前が同じでも基本施策そのものではない（b11-k3 の形）
        D = self.data({"3": ["b01-k3"]})
        D["R"]["t9"]["p"].append(["②", "1", "", 0])
        self.assertEqual(gk.narabi_kensa(D)[0], [])

    def test_jitsubutsu(self):
        # いまのデータの数と例（docs/design.md 4節の「基本施策の中の順」。数の数え方は、ページのある論点を、x・t・h をまとめた節で数える）
        import contextlib
        import io
        import json
        import gamen_sagasu as gs
        C = gs.keisan()
        with tempfile.TemporaryDirectory() as d:
            for r in C["R0"]:
                if f"issue={r['id']}" in C["O"]:
                    open(os.path.join(d, gs.PAGE_NAME.format(id=r["id"])), "w").close()
            with contextlib.redirect_stdout(io.StringIO()):
                gs.kaku(C, os.path.join(d, gamen.SAGASU), d)
            with open(os.path.join(d, gamen.SAGASU), encoding="utf-8") as f:
                D = gk.sagasu_data(f.read())
        out, kazu = gk.narabi_kensa(D)
        self.assertEqual(out, [])
        self.assertEqual((kazu["jishin"], kazu["kei"], kazu["kei_basho"], kazu["sonota"], kazu["sonota_basho"]), (71, 175, 30, 202, 60))   # 2026-12-13（その3）：書き写しの段落の記述を出して、ページのある論点が増えた（その前は 67, 148, 28, 177, 51）。2026-12-13（その2）：4つの題材の分野の基本施策そのものの論点10（ページのあるもの。kaigo92 はページが無い）に印を付けた。基本施策そのものが 57 → 67、そのほかが6・6か所減った（hoiku159〜162、kaigo90、kokyo137。kaigo91、chiiki01、chiiki02、kokyo10 はグループから移った）。前は (57, 148, 28, 183, 57)。2026-12-13：再編整備計画の章立ての論点が11・1か所増えた（33・5か所 → 44・6か所。足した論点と、再編整備計画の記述が付いた論点）、そのほかが19・11か所増えた（足した論点。都市計画マスタープランの章立てに入れた論点は、この形ではページが無いので数に入らない）。前は (57, 137, 27, 164, 46)
        N = gk.kihon_narabi(D)
        # 2026-12-13：①(3)の再編整備計画の章立ての論点が6増えた。前は 20
        # 2026-12-13（その2）：基本施策そのものとして足した hoiku161（幼児教育・保育の充実）は、ID はテーマの形だが、名前と置いた先
        # （taio/ichi.tsv）で基本施策そのものの印（j）が付き、最初に出る。前は計画2・グループ16のあとの「そのほか」
        b = N[("①", "3")]["bloc"]
        self.assertEqual(b[0], ("j", "", ["hoiku161"]))
        self.assertEqual([(t, n, len(v)) for t, n, v in b[1:3]],
                         [("k", "日野町幼児教育保育施設再編整備計画", 26), ("k", "日野町公共施設等総合管理計画", 1)])
        # 2026-12-13（その3）：書き写しの段落の記述を出して、グループに入っていない論点（hoiku154、hoiku156）のページができ、終わりに「そのほか」が付いた
        self.assertEqual([t for t, _, _ in b[3:]], ["g"] * 16 + ["s"])
        # 4つの題材の分野の基本施策そのものの論点（kaigo92 はページが無い）。グループにあった論点も、基本施策の頭に移る
        for k, i in ((("①", "1"), "hoiku159"), (("①", "2"), "hoiku160"), (("①", "4"), "hoiku162"), (("⑱", "1"), "kaigo90"),
                     (("⑱", "2"), "kaigo91"), (("㉚", "1"), "chiiki01"), (("㉚", "2"), "kokyo10"), (("㉚", "3"), "chiiki02"),
                     (("㉜", "1"), "kokyo137")):
            self.assertEqual(N[k]["bloc"][0], ("j", "", [i]))
            self.assertEqual(sum(v.count(i) for _, _, v in N[k]["bloc"]), 1)
        # テーマの論点として出る、ほかの分野（この分野のそのほかの論点）は前のまま
        self.assertIn("kokyo10", [i for _, _, v in N[("④", "x")]["bloc"] for i in v])
        # 見出しが基本施策の全体とそのほかだけの基本施策（そのほかを開いて出す。2026-12-13）
        # 2026-12-13（その3）：書き写しの段落の記述を出して、⑦(3) にそのほかの論点のページができた（その前は 4）
        self.assertEqual(kazu["ake"], 5)
        self.assertEqual(sorted(k for k, x in N.items() if [t for t, _, _ in x["bloc"]] == ["j", "s"]),
                         [("②", "7"), ("⑤", "2"), ("⑦", "3"), ("⑪", "4"), ("㉘", "1")])
        self.assertTrue(all(len(v) == 1 for x in N.values() for t, _, v in x["bloc"] if t == "j"))   # 2つ以上の基本施策は、いまは無い
        # b11-k3（経営基盤の強化）は、名前が⑪(3)と同じだが kihon が2つなので、基本施策そのものではない（グループに残る）
        self.assertFalse(any(t == "j" and "b11-k3" in v for x in N.values() for t, _, v in x["bloc"]))
        b = N[("①", "3")]["bloc"]
        b = N[("㉓", "1")]["bloc"]
        self.assertEqual(b[0], ("j", "", ["b23-k1"]))
        self.assertEqual(D["R"]["b23-k1"]["n"], "災害に強いまちづくりの推進")
        self.assertEqual([(t, len(v)) for t, _, v in b[1:3]], [("k", 1), ("k", 1)])
        self.assertEqual(b[3][0], "g")
        # 論点のページの左のメニュー（docs/design.md 4節の論点のページの5）：計画の章立ての論点は同じ計画の見出し、基本施策そのものの
        # 論点は欄を出さない、どちらでもない論点は「そのほか」
        import gamen_ronten as mr
        from urllib.parse import quote
        G = C["G"]
        files = {r["id"]: gs.PAGE_NAME.format(id=r["id"]) for r in C["R0"] if f"issue={r['id']}" in C["O"]}

        def side(i):
            return mr.Ronten(G, i, files, C["basho"], C=C).group_side(C["basho"][i]["p"][0])
        h, x = side("hoiku02")
        self.assertEqual(h, G.K.bun("gamen-side-group"))
        self.assertIn("g=3." + quote(gamen.kei_g("日野町幼児教育保育施設再編整備計画"), safe=""), x)
        self.assertIn(gamen.E(G.K.bun("sagasu-keikaku-ronten", keikaku="日野町幼児教育保育施設再編整備計画")) + "</a>", x)
        self.assertIsNone(side("b23-k1"))
        # 4つの題材の分野の基本施策そのものの論点も、欄を出さない（2026-12-13）。kokyo10 はパンくずの分野が④（テーマの論点として
        # 置いた「この分野のそのほかの論点」）なので、欄は④の「そのほか」のまま
        for i in ("hoiku159", "kaigo91", "chiiki01"):
            self.assertIsNone(side(i))
        self.assertEqual(C["basho"]["kokyo10"]["p"][0]["b"], "④")
        s_ = next(i for t, _, v in N[("②", "3")]["bloc"] if t == "s" for i in v)
        h, x = side(s_)
        self.assertEqual(h, G.K.bun("gamen-side-kihon"))
        self.assertIn("g=3.-", x)

    def test_zentai(self):
        # 基本施策そのものの論点の上の小見出し「基本施策の全体」（docs/design.md 4節の「基本施策の中の順」の1。2026-12-13）。
        # 画面と印刷は同じ関数（kihonNaka）で作る。1 と 4 だけの基本施策は、4 を「そのほか」の開け閉めにする
        G = gamen.Data()
        self.assertEqual(G.K.bun("sagasu-kihon-zentai"), "基本施策の全体")
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gamen_sagasu.html"), encoding="utf-8") as f:
            t = f.read()
        self.assertIn('<div class="ln-zentai"><div class="zh"><h3>${esc(K["sagasu-kihon-zentai"])}</h3></div><ul class="ln-rows ln-jishin">', t)
        self.assertIn('if(gs.length===1&&gs[0].mk==="-"&&!sel.jishin.length)', t)
        self.assertEqual(t.count('K["sagasu-kihon-zentai"]'), 1)
        # 見出しが基本施策の全体とそのほかだけのときは、そのほかを開いて出す。条件は見出しの組み合わせで、基本施策の番号で決めない（2026-12-13）
        self.assertIn('const sonotaAke=sel.jishin.length>0&&gs.length===1&&gs[0].mk==="-";', t)
        self.assertIn("const open=pr||S.g===key||sonotaAke;", t)

    def test_bloc_g(self):
        # 計画の見出しの g の値は1か所（gamen.kei_g）で決め、論点を探すの型はデータの kg を使う
        self.assertEqual(gamen.bloc_g(("k", "計画A", ["a"])), gamen.KEI_G + "計画A")
        self.assertEqual(gamen.bloc_g(("s", "", ["a"])), "-")
        self.assertEqual(gamen.bloc_g(("g", "t:g1", ["a"])), "t:g1")
        self.assertIsNone(gamen.bloc_g(("j", "", ["a"])))
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gamen_sagasu.html"), encoding="utf-8") as f:
            t = f.read()
        self.assertIn("D.kg+k", t)
        self.assertNotIn('"@"', t)

    def test_side_kensa(self):
        G = gamen.Data()
        K = G.K
        D = self.data({"3": ["b01-k3"]})
        for i, r in D["R"].items():
            r["p"] = [["①", "3"]] if i != "r" else [["①", "t"]]
        side_h = (lambda h, href, name, lis: f'<div class="ln-sideb"><p class="ln-sideh">{gamen.E(K.bun(h))}</p>'
                  f'<a class="ln-sidel" href="sagasu.html#{href}">{name}</a><div class="ln-sidein"><ul>{lis}</ul></div></div>')

        def page(blocks):
            return (f'<details class="ln-side" open><summary>x</summary><nav aria-label="{gamen.E(K.bun("gamen-mokuji-aria"))}">'
                    + "".join(blocks) + "</nav></details>")
        kg = gamen.kei_g("計画B")
        ok = side_h("gamen-side-group", "b=%E2%91%A0&k=3&g=3." + kg, "x",
                    '<li><span aria-current="page">p1</span></li><li><a href="ronten-p2.html">p2</a></li>')
        with tempfile.TemporaryDirectory() as d:
            for n, h in (("ronten-p1.html", page([ok])), ("ronten-b01-k3.html", page([])),
                         ("ronten-q.html", page([side_h("gamen-side-kihon", "b=%E2%91%A0&k=3&g=3.-", "x",
                                                        '<li><a href="ronten-q.html">q</a></li>')]))):
                with open(os.path.join(d, n), "w", encoding="utf-8") as f:
                    f.write(h)
            out, c = gk.side_kensa(d, ["ronten-p1.html", "ronten-b01-k3.html", "ronten-q.html"], D, K)
            # q のページは aria-current が無い（欄の並びが違う）
            self.assertEqual(c, {"計画": 1, "基本施策そのもの": 1, "そのほか": 1})
            self.assertEqual(len(out), 1)
            self.assertIn("ronten-q.html", out[0])
            # 見出しが分野の表示に無い（g がほかの計画）
            with open(os.path.join(d, "ronten-p1.html"), "w", encoding="utf-8") as f:
                f.write(page([ok.replace(kg, gamen.kei_g("計画Z"))]))
            out, _ = gk.side_kensa(d, ["ronten-p1.html"], D, K)
            self.assertTrue(any("見出しが、分野の表示に無い" in x for x in out))

    def test_howto(self):
        import gamen_sagasu as gs
        G = gamen.Data()
        h = gs.howto_html(G)
        ji = [gamen.E(G.K.bun(k).partition("｜")[0]) for k in ("sagasu-howto-hyoki", "sagasu-howto-id", "sagasu-rei")]
        self.assertTrue(0 <= h.index(ji[0]) < h.index(ji[1]) < h.index(ji[2]))

    def test_tsukai_id(self):
        # 使い方の節 1 の、印の無い論点の ID の行
        hyo = gt.Hyo()
        x = [r for r in hyo.gyo if r["setsu"] == "1" and not r["gazo"]]
        self.assertEqual([(r["koumoku"], r["naiyo"]) for r in x],
                         [("論点の ID", "論点の ID（例：hoiku02）でも探せます。ID は、論点のページの題の下にあります")])


class TestTopInsatsu(unittest.TestCase):
    """トップページの印刷（docs/design.md 4節の「トップページの印刷」。2026-12-04）。"""

    def kk(self):
        return {"hashira": [{"no": "柱1", "name": "名前1", "bunya": [{"no": "①", "name": "分野1"}, {"no": "②", "name": "分野2"}]},
                            {"no": "柱2", "name": "名前2", "bunya": [{"no": "③", "name": "分野3"}]}]}

    def index(self, K, per, pr_per=None):
        kk = self.kk()
        return (f"<html><head>{gamen.top_hako_css(K)}</head><body>" + gamen.bunya_ichiran(K, kk, per)
                + bg.top_insatsu(K, kk, per if pr_per is None else pr_per) + "</body></html>")

    def test_hako(self):
        # 用紙と余白は PAPER、上の欄の字は gamen-app と gamen-insatsu-ue-hi。下の欄は置かない
        G = gamen.Data()
        P = gamen.PAPER
        c = gamen.top_hako_css(G.K)
        self.assertIn(f"@page ln-ip{{size:A4 portrait;margin:{P['ue']}mm {P['hidari']}mm;", c)
        self.assertIn(f'@top-left{{content:"{G.K.bun("gamen-app")}";', c)
        self.assertNotIn("@bottom", c)
        self.assertTrue(c.startswith("<style>@media print{"))
        self.assertIn(gamen.TOP_SCRIPT, gamen.SCRIPT)
        self.assertNotIn("<", gamen.TOP_SCRIPT.replace("<=", ""))

    def test_kensa(self):
        G = gamen.Data()
        K = G.K
        per = {"①": 3, "②": 0, "③": 12}
        h = self.index(K, per)
        out, n = gk.top_insatsu_kensa(h, K, 3)
        self.assertEqual(out, [])
        self.assertEqual(n, 3)
        # 印刷の欄の URL
        self.assertIn(f'<span data-ln-url="{gamen.ABOUT}">{gamen.E(K.bun("gamen-kokai-url") + gamen.ABOUT)}</span>', h)
        # 数が画面と違う、分野の数が違う、リンクが無い、上の欄が無い
        self.assertTrue(gk.top_insatsu_kensa(self.index(K, per, {"①": 3, "②": 1, "③": 12}), K, 3)[0])
        self.assertTrue(gk.top_insatsu_kensa(h, K, 34)[0])
        self.assertTrue(gk.top_insatsu_kensa(h.replace(gamen.top_btn(K), ""), K, 3)[0])
        self.assertTrue(gk.top_insatsu_kensa(h.replace(gamen.top_hako_css(K), ""), K, 3)[0])
        # 印刷の終わり（2026-12-13）：行の字が違うと止まる。1ページめの欄に非公式と作成者の文があると止まる
        x = h.replace(gamen.E(K.bun("gamen-insatsu-kakunin-gyo").partition("｜")[2]), "x")
        self.assertTrue(any("印刷の終わりの行" in y for y in gk.top_insatsu_kensa(x, K, 3)[0]))
        x = h.replace('<h2>', '<p>' + gamen.E(K.bun("gamen-foot-sakusei")) + '</p><h2>', 1)
        self.assertTrue(gk.top_insatsu_kensa(x, K, 3)[0])


class TestInsatsu(unittest.TestCase):
    """論点のページの印刷（docs/design.md 4節の「論点のページの印刷」。2026-12-03）。"""

    def test_paper(self):
        # 用紙と余白は、tools/gamen.py の PAPER と gamen.css の @page で同じ
        with open(gamen.CSS_PATH, encoding="utf-8") as f:
            css = f.read()
        P = gamen.PAPER
        self.assertIn(f"@page ln-rp{{size:A4 portrait;margin:{P['ue']}mm {P['hidari']}mm}}", css)
        self.assertIn(f"@page ln-yoko{{size:A4 landscape;margin:{P['ue']}mm {P['hidari']}mm}}", css)
        self.assertIn(gamen.INSATSU_SCRIPT, gamen.SCRIPT)
        self.assertIn(f"TATE=({P['tate']}-2*{P['hidari']})*MM,YOKO=({P['yoko']}-2*{P['hidari']})*MM", gamen.INSATSU_SCRIPT)
        # 表の字の段階は、5節の --ln-pfs-hyo-1〜4 と、余白を詰めるだけの1段階
        A = dict(gamen.atai())
        self.assertEqual(gamen.HYO_DAN, 1 + len([k for k in A if k.startswith("--ln-pfs-hyo-")]))
        self.assertEqual(A["--ln-pfs-hyo-4"], "7pt")
        for i in range(2, gamen.HYO_DAN + 1):
            self.assertIn(f".ln-dan{i} :is(th,td){{font-size:var(--ln-pfs-hyo-{i - 1})}}", css)

    def test_kanren_10(self):
        # 関連する論点は10件まで：初めに見える SHOW 件と、開け閉めの中の初めの 10 - SHOW 件
        import gamen_ronten as mr
        with open(gamen.CSS_PATH, encoding="utf-8") as f:
            css = f.read()
        self.assertEqual(mr.SHOW["matome"], mr.SHOW["issho"])
        self.assertIn(f"#s-kanren details.ln-more>ul.ln-list>li:nth-child(n+{10 - mr.SHOW['matome'] + 1}){{display:none}}", css)

    def test_nendo(self):
        # 経過の年度（docs/design.md 4節の「これまでの経過の年度」）：4月から翌年の3月まで。字は nendo の行
        import gamen_ronten as mr
        K = gamen.Data().K
        self.assertEqual(mr.nendo_of("2025年3月10日", K), "2024年度")
        self.assertEqual(mr.nendo_of("2025年3月31日", K), "2024年度")
        self.assertEqual(mr.nendo_of("2025年4月1日", K), "2025年度")
        self.assertEqual(mr.nendo_of("2024年12月13日", K), "2024年度")
        with self.assertRaises(SystemExit):
            mr.nendo_of("令和7年3月10日", K)

    def test_nen(self):
        import gamen_ronten as mr
        # 経過の行の日付：4月〜12月は月日、1月〜3月は年を付ける（nengappi の行）
        K = gamen.Data().K
        self.assertEqual(mr.keika_hiduke("2025年6月13日", K), "6月13日")
        self.assertEqual(mr.keika_hiduke("2024年12月13日", K), "12月13日")
        self.assertEqual(mr.keika_hiduke("2025年3月10日", K), K.bun("nengappi", nen=2025, tsuki=3, hi=10))
        self.assertEqual(mr.keika_hiduke("2025年3月10日", K), "2025年3月10日")
        with self.assertRaises(SystemExit):
            mr.keika_hiduke("令和7年6月13日", K)

    def ronten(self, G, gyo):
        """質問の行の並び gyo から、議会での質問と答弁だけを持つ論点のページの部品（Ronten の関数を使う）。"""
        import types
        import gamen_ronten as mr
        S = types.SimpleNamespace(groups={"": types.SimpleNamespace(items=[types.SimpleNamespace(text=t, kids=[]) for t in gyo])})
        R = types.SimpleNamespace(D=G, iid="x1", title="論点の名前", K=gamen.Kesu(G), N=mr.section_names(G))
        R.sec = lambda k: S if k == "gikai" else None
        R.yoten = types.SimpleNamespace(soto=None)
        for f in ("q_parts", "is_shitsugi", "gikai_kinds", "name", "keika_rows", "keika_html", "insatsu_html", "count", "owari_html",
                  "shitsumon_ari"):
            setattr(R, f, getattr(mr.Ronten, f).__get__(R))
        return R

    def test_keika(self):
        G = gamen.Data()
        T, K = G.teikei, G.K
        ip, sg = T["mcp-issue-ippan"], T["mcp-issue-shitsugi"]
        gyo = [f"2025年6月13日　{ip}　「題A」　山田議員", f"2025年3月8日　{sg}　議第1号 予算　山田議員",
               f"2025年3月8日　{sg}　議第1号 予算　川田議員", f"2024年9月1日　{sg}　議第9号 条例　川田議員",
               f"2024年6月1日　{ip}　「題B」　川田議員"]
        R = self.ronten(G, gyo)
        rows = R.keika_rows()
        # 行の終わりの数は、質問のカードの番号（質問の一覧の順。カードの頭の id q-<番号>。議案への質疑は最初のカード）
        # 年度（2026-12-04）：2025年3月8日の議第1号は 2024年度
        self.assertEqual(rows, [("2025年度", [("6月13日", "「題A」", "山田議員", 1)], {}),
                                ("2024年度", [("6月1日", "「題B」", "川田議員", 5)], {"議第1号 予算": (2, 2), "議第9号 条例": (1, 4)})])
        nm = R.N["gikai"]
        cards = "".join(f'<article class="ln-qa"{" data-shitsugi=\"1\"" if sg in t else ""}><header id="q-{i}"><h3><span class="namae">'
                        f'{gamen.E(t.split("　")[2])}</span></h3></header></article>' for i, t in enumerate(gyo, 1))
        btn, dlg = R.insatsu_html([("s-keika", K.bun("gamen-insatsu-keika"), ""), ("s-gikai", nm, K.bun("gamen-kazu", n=5))])
        h = R.keika_html() + gamen.sec("s-gikai", nm, "", cards) + btn + dlg + R.owari_html()
        mondai, n = gk.insatsu_kensa(h, K, T)
        self.assertEqual(mondai, [])
        self.assertEqual(n, 2)
        # 印刷の終わり（2026-12-13）が無い、行が違う（印刷の範囲の行が無い）と止まる
        self.assertTrue(any("印刷の終わり" in x for x in gk.insatsu_kensa(h.replace(R.owari_html(), ""), K, T)[0]))
        self.assertTrue(any("印刷の終わりの行" in x for x in gk.insatsu_kensa(h.replace(gamen.E(K.bun("gamen-yo-insatsu")), "x"), K, T)[0]))
        self.assertIn('data-ippan="1"', dlg)
        # 経過の表の行を1つ消すと、数が合わない
        h2 = h.replace(gamen.E(K.bun("gamen-kazu-shitsumon", n=2)), gamen.E(K.bun("gamen-kazu-shitsumon", n=1)))
        self.assertTrue(any("経過の表の数" in x for x in gk.insatsu_kensa(h2, K, T)[0]))
        # 経過の表のリンク（2026-12-04 の案）：先のカードの題が違うと止まる
        self.assertIn('<a href="#q-5">', h)
        h3 = h.replace('<a href="#q-5">', '<a href="#q-1">')
        self.assertTrue(any("リンクの先のカードの題" in x for x in gk.insatsu_kensa(h3, K, T)[0]))
        # 画面だけの部品：幅の狭いときのたたんだ欄の見出し（年の範囲と質問の数）
        self.assertIn(gamen.E(K.bun("gamen-keika-tatami", kara="2024年度", made="2025年度", n=5)), h)
        # 領域の行が、中身のある領域と違う
        btn, dlg = R.insatsu_html([("s-gikai", nm, "")])
        self.assertTrue(any("印刷する領域の行" in x for x in gk.insatsu_kensa(R.keika_html() + gamen.sec("s-gikai", nm, "", cards) + btn + dlg, K, T)[0]))
        # 議案への質疑だけの論点には「一般質問だけ」の行を出さない
        R2 = self.ronten(G, gyo[1:4])
        self.assertNotIn("data-ippan", R2.insatsu_html([("s-gikai", nm, "")])[1])
        self.assertNotIn(f'<th scope="col">{gamen.E(ip)}</th>', R2.keika_html())

    def test_keika_mae(self):
        # 経過の以前の質問のたたみ（2026-12-04 の依頼者の決定）：質問の行（一般質問の質問項目、議案への質疑の議案）が6件以上なら、
        # 新しいほうから3件を上の表に、残りをたたんだ欄の表に。年の途中でも区切る（keika_wakeru は件数を引数で受ける）
        import gamen_ronten as mr
        G = gamen.Data()
        T, K = G.teikei, G.K
        ip, sg = T["mcp-issue-ippan"], T["mcp-issue-shitsugi"]
        gyo = [f"2025年6月13日　{ip}　「題A」　山田議員", f"2024年9月1日　{ip}　「題B」　川田議員", f"2024年6月1日　{sg}　議第1号 予算　山田議員",
               f"2024年6月1日　{sg}　議第1号 予算　川田議員", f"2024年5月1日　{ip}　「題C」　川田議員", f"2024年5月1日　{sg}　議第2号 条例　川田議員",
               f"2024年4月2日　{ip}　「題D」　山田議員", f"2023年9月1日　{sg}　議第9号 条例　川田議員"]
        R = self.ronten(G, gyo)
        self.assertEqual(mr.KEIKA_MISERU, 3)
        # keika_wakeru：上は2025年の1件と2024年の新しい4件（題B、議第1号、題C、議第2号）、残りは2024年の題Dと2023年
        ue, shita = mr.keika_wakeru(R.keika_rows(), 5)
        self.assertEqual([(n, [x[1] for x in a], list(b)) for n, a, b in ue],
                         [("2025年度", ["「題A」"], []), ("2024年度", ["「題B」", "「題C」"], ["議第1号 予算", "議第2号 条例"])])
        self.assertEqual([(n, [x[1] for x in a], list(b)) for n, a, b in shita],
                         [("2024年度", ["「題D」"], []), ("2023年度", [], ["議第9号 条例"])])
        self.assertEqual(mr.keika_wakeru(R.keika_rows(), 99)[1], [])
        h = R.keika_html()
        # 3件：上は2025年の題Aと2024年の題B・議第1号、残りは2024年の題C・議第2号・題Dと2023年（質問の数 4）
        self.assertEqual([(n, [x[1] for x in a], list(b)) for n, a, b in mr.keika_wakeru(R.keika_rows(), 3)[0]],
                         [("2025年度", ["「題A」"], []), ("2024年度", ["「題B」"], ["議第1号 予算"])])
        ue_t, mae_t = re.findall(r'<table class="ln-keika( ln-keika-maet)?">(.*?)</table>', h, re.S)
        self.assertEqual(re.findall(r'<th scope="row">(.*?)</th>', ue_t[1]), ["2025年度", "2024年度"])
        self.assertEqual(re.findall(r'<th scope="row">(.*?)</th>', mae_t[1]), ["2024年度", "2023年度"])
        self.assertIn(f'<details class="ln-keika-mae"><summary>{gamen.E(K.bun("gamen-keika-izen", kara="2023年度", made="2024年度", n=4))}</summary>', h)
        self.assertIn(gamen.E(K.bun("gamen-keika-tatami", kara="2023年度", made="2025年度", n=8)), h)
        nm = R.N["gikai"]
        cards = "".join(f'<article class="ln-qa"{" data-shitsugi=\"1\"" if sg in t else ""}><header id="q-{i}"><h3><span class="namae">'
                        f'{gamen.E(t.split("　")[2])}</span></h3></header></article>' for i, t in enumerate(gyo, 1))
        btn, dlg = R.insatsu_html([("s-keika", K.bun("gamen-insatsu-keika"), ""), ("s-gikai", nm, K.bun("gamen-kazu", n=8))])
        x = h + gamen.sec("s-gikai", nm, "", cards) + btn + dlg + R.owari_html()
        mondai, n = gk.insatsu_kensa(x, K, T)
        self.assertEqual(mondai, [])
        self.assertEqual(n, 3)
        # たたんだ欄の見出しの数が違うと止まる。たたんだ欄が無くても止まる
        x2 = x.replace(gamen.E(K.bun("gamen-keika-izen", kara="2023年度", made="2024年度", n=4)), gamen.E(K.bun("gamen-keika-izen", kara="2023年度", made="2024年度", n=5)))
        self.assertTrue(any("たたんだ欄の見出し" in m for m in gk.insatsu_kensa(x2, K, T)[0]))
        x3 = x.replace('<details class="ln-keika-mae">', '<details class="ln-keika-xx">')
        self.assertTrue(gk.insatsu_kensa(x3, K, T)[0])
        # たたんだ側が1つの年だけなら gamen-keika-izen-1
        R6 = self.ronten(G, gyo[:7])
        self.assertIn(gamen.E(K.bun("gamen-keika-izen-1", nen="2024年度", n=3)), R6.keika_html())
        # 3件以下には、たたんだ欄を作らない（議第1号は2つの質問で1行）。4件ならたたむ
        self.assertIn("ln-keika-mae", self.ronten(G, gyo[:5]).keika_html())
        R5 = self.ronten(G, gyo[:4])
        self.assertNotIn("ln-keika-mae", R5.keika_html())
        # 印刷の準備で1つの表に戻すスクリプトと、列をそろえる規則を、表の幅を測る間に効かせないこと
        self.assertIn("kmatome()", gamen.SCRIPT)
        with open(gamen.CSS_PATH, encoding="utf-8") as f:
            css = f.read()
        self.assertIn("html:not(.ln-sokutei) table.ln-keika{table-layout:fixed}", css)
        self.assertIn(".ln-rp .ln-keika-mae>summary", css)

    def test_tatami_kazu(self):
        # たたむ決まり（2026-12-04 の依頼者の決定）：初めに見せる質問 3、資料ごとの記述 1、予算の事業 5
        import gamen_ronten as mr
        self.assertEqual((mr.OPEN_Q, mr.SHIRYO_MISERU, mr.SHOW["yosan"]), (3, 1, 5))

    def test_keika_nosg(self):
        # 経過の表で、その表に議案への質疑が無いときは ln-k-nosg（幅の広い画面で列を出さない。2026-12-04）
        G = gamen.Data()
        T, K = G.teikei, G.K
        ip, sg = T["mcp-issue-ippan"], T["mcp-issue-shitsugi"]
        gyo = [f"2025年6月13日　{ip}　「題A」　山田議員", f"2025年5月1日　{ip}　「題B」　川田議員", f"2024年9月1日　{ip}　「題C」　川田議員",
               f"2024年6月1日　{ip}　「題D」　山田議員", f"2024年5月1日　{sg}　議第9号 条例　川田議員"]
        R = self.ronten(G, gyo)
        h = R.keika_html()
        self.assertIn('<table class="ln-keika ln-k-nosg">', h)
        self.assertIn('<table class="ln-keika ln-keika-maet">', h)
        nm = R.N["gikai"]
        cards = "".join(f'<article class="ln-qa"{" data-shitsugi=\"1\"" if sg in t else ""}><header id="q-{i}"><h3><span class="namae">'
                        f'{gamen.E(t.split("　")[2])}</span></h3></header></article>' for i, t in enumerate(gyo, 1))
        btn, dlg = R.insatsu_html([("s-keika", K.bun("gamen-insatsu-keika"), ""), ("s-gikai", nm, K.bun("gamen-kazu", n=5))])
        x = h + gamen.sec("s-gikai", nm, "", cards) + btn + dlg + R.owari_html()
        self.assertEqual(gk.insatsu_kensa(x, K, T)[0], [])
        self.assertTrue(gk.insatsu_kensa(x.replace(' ln-k-nosg">', '">'), K, T)[0])
        # 経過の全部に議案への質疑が無い論点は、列そのものが無いので印を付けない
        self.assertNotIn("ln-k-nosg", self.ronten(G, gyo[:4]).keika_html())
        with open(gamen.CSS_PATH, encoding="utf-8") as f:
            self.assertIn("html:not(.ln-sokutei) table.ln-keika.ln-k-nosg .ln-k-shitsugi{display:none}", f.read())

    def test_moji_ookisa(self):
        # 印刷の文字の大きさの変数は、@media print の中と .ln-sokutei の間だけ
        import gamen_browser as gb
        A = dict(gamen.atai())
        self.assertTrue(gb.ok_fs("var(--ln-pfs)", A, insatsu=True))
        self.assertFalse(gb.ok_fs("var(--ln-pfs)", A))
        self.assertFalse(gb.ok_fs("9pt", A, insatsu=True))
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "a.html"), "w", encoding="utf-8") as f:
                f.write('<link rel="stylesheet" href="x.css">')
            with open(os.path.join(d, "x.css"), "w", encoding="utf-8") as f:
                f.write(".a{font-size:var(--ln-pfs)}@media print{.b{font-size:var(--ln-pfs)}}.ln-sokutei .c{font-size:var(--ln-pfs-sub)}")
            out = gb.moji_ookisa(d, ["a.html"])
        self.assertEqual(len(out), 1)
        self.assertIn(".a", out[0])
