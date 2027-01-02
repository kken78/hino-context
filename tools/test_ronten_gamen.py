"""tools/ronten_gamen.py と tools/ronten_gamen_kensa.py のテスト（docs/design.md 4節の「新しい版の論点ノートの画面」。2026-12-30）。"""
import collections
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import build_note as bn  # noqa: E402
import ronten_gamen as rg  # noqa: E402
import ronten_gamen_kensa as rk  # noqa: E402
import ronten_gamen_thema as rgt  # noqa: E402
import ronten_gamen_tsukai as rt  # noqa: E402


class TestHiduke(unittest.TestCase):
    def test_wareki(self):
        for d, t in (("2026-06-11", "令和8年6月11日"), ("2019-04-30", "平成31年4月30日"), ("2019-05", "令和元年5月"), ("2019", "令和元年"),
                     ("1989-01-07", "昭和64年1月7日"), ("1931", "昭和6年")):
            self.assertEqual(rg.hi(d), t)
        self.assertEqual(rg.hi("2021-09", True), "2021年9月")

    def test_nendo(self):
        self.assertEqual(rg.nendo("2026-03-31"), "令和7年度")
        self.assertEqual(rg.nendo("2019-04-01"), "令和元年度")
        self.assertEqual(rg.nendo("2025"), "令和7年")          # 月が分からなければ、年度を決めない
        self.assertEqual(rg.nendo(""), "")

    def test_hi_bun(self):
        for a, b in (("2023-03-09 の答弁", "令和5年3月9日の答弁"), ("2024年度に2025年4月から", "令和6年度に令和7年4月から"), ("2018年に廃止", "平成30年に廃止"),
                     ("平成30年（2018年）に廃止", "平成30年（2018年）に廃止"), ("2028年（R10）から", "2028年（R10）から"), ("「2024年度」の字", "「2024年度」の字")):
            self.assertEqual(rg.hi_bun(a), b)
        for a in ("2025年問題", "2040年代", "2050年カーボンニュートラル", "2015年世界農林業センサス", "2017年〜2036年"):
            self.assertEqual(rg.hi_bun(a), a)

    def test_bun_wakeru(self):
        self.assertEqual(rg.bun_wakeru("「あ。い。」と書く。次。"), ["「あ。い。」と書く。", "次。"])


class TestKensa(unittest.TestCase):
    def test_tool(self):
        # いまのツールと docs/design.md 3節の表は合っている。ツールの中に言葉を書いたとき、行をツールが引かないときは止まる
        K = rg.Kotoba()
        src = rk.tool_src()
        with open(rg.SAGASU_PATH, encoding="utf-8") as f:
            js = f.read()
        self.assertEqual(rk.kotoba_kensa(K, src, js), [])
        t = K.rg["rg-kazu-chui"]
        self.assertIn(f"ツールの中に、表の字「{t}」が書かれている", rk.kotoba_kensa(K, [*src, f'X = "{t}"'], js))
        self.assertEqual(len(rk.kotoba_kensa(K, src, js + f'"{t}";K["rg-nai"]')), 2)      # スクリプトの中の画面の字と、表に無い ID
        K.rg["rg-amari"] = "あまりの行"
        self.assertEqual(rk.kotoba_kensa(K, src, js), ["新しい版の画面の言葉の行「rg-amari」を、ツールが引いていない"])

    def test_yomu(self):
        y = rk.Yomu('<p id="a">画面の文<span data-d>データの字</span></p><blockquote><span data-q="k:1">引<span hidden>\n</span>用</span></blockquote>'
                    '<details><blockquote><span data-q="k:1">の続き</span></blockquote></details><a href="#a">先</a><img src="http://x/a.png">')
        self.assertEqual((y.q, y.data, y.ids, y.href, y.yomikomi), ({"k:1": "引\n用の続き"}, ["データの字"], ["a"], ["#a"], ["http://x/a.png"]))
        self.assertEqual(y.bun, ["画面の文", "先"])
        with self.assertRaises(ValueError):
            rk.Yomu("<p><b>あ</p>")

    def test_yomu_gyo(self):
        # 数値の表の行、質問と答弁の行の対象の議案の数と、質問項目のページへのリンク
        y = rk.Yomu('<table><tr data-r="suji:1"><td>1</td></tr></table><article id="k1"><a href="iq-a-1.html">名前</a><ul class="rg-gian"><li>一</li></ul>'
                    '<details><ul class="rg-gian"><li>二</li></ul></details></article><ul><li>外</li></ul>')
        self.assertEqual((y.gyo, y.gian, dict(y.gyo_link)), (["suji:1"], {"k1": 2}, {"k1": ["iq-a-1.html"]}))

    def test_tsukawanai(self):
        ng, ok = bn.read_kotoba()
        self.assertEqual(rk.tsukawanai("論点と、時点と、数値", ng, ok), [])
        self.assertEqual([a for a, _ in rk.tsukawanai("この点の記載", ng, ok)], ["点", "記載"])


class TestPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.D = rg.Data()
        cls.hyo = {f[:-4]: rg.rh.read_tsv(f) for f in rg.rh.COLUMNS}
        cls.want, _ = rk.inyo_hoshii(cls.hyo, set())

    def yomu(self, i):
        P = rg.Page(self.D, i)
        return P, rk.Yomu(P.tsukuru())

    def test_inyo(self):
        # 論点のあるページ、論点の無いページで、引用が表の字と同じ。字を変えると分かる
        for i in ("r00009", "r01695"):
            _, y = self.yomu(i)
            self.assertEqual(set(y.q), set(self.want[i]))
            for k, v in y.q.items():
                self.assertIn(v, self.want[i][k])
                self.assertNotIn(v + "。", self.want[i][k])

    def test_ran(self):
        # 論点の無いページにも、「これから」の行があれば出す。行の無い欄は出さない
        P, y = self.yomu("r01695")
        self.assertEqual(P.naka, [])
        self.assertIn("s-korekara", y.ids)
        self.assertNotIn("s-suji", y.ids)

    def test_tatami(self):
        # 論点1つの中の「残りを表示」は1つまで。初めに見せる行は、種類を合わせて3つ
        P, y = self.yomu("r00009")
        self.assertGreater(len(y.mae), 1)
        self.assertLessEqual(max(y.mae), 1)
        rows = max(rg.group(P.k, "naka").values(), key=lambda r: len({x["shu"] for x in r}))
        mae, sep, ato = P.keika_naka(rows).partition('<details class="ln-keika-mae rg-mae">')
        gyo = [sum(f' id="{x["id"]}"' in h for x in rows) for h in (mae, ato)]
        self.assertEqual((gyo, bool(sep)), ([rg.MISERU, len(rows) - rg.MISERU], True))

    def test_yukiki(self):
        # 論点の経過、要因、数値を行き来するリンクの先がある。論点に付かない行（そのほかの経過）には置かない
        P, y = self.yomu("r00009")
        saki = {h[1:] for h in y.href if h[:3] in ("#n-", "#y-", "#v-")}
        self.assertEqual(saki - set(y.ids), set())
        self.assertTrue({"y-", "v-"} <= {h[:2] for h in saki})
        self.assertEqual(P.ikisaki(""), "")

    def test_obi(self):
        # 欄の帯のリンク。短い名前には、読み上げのもとの名前を添える。左のメニューは置かない
        P, y = self.yomu("r00009")
        menu = [rg.koumoku_menu("a", "ながい名前", 3, "名前"), rg.koumoku_menu("b", "欄")]
        self.assertEqual(rk.Yomu(P.obi(menu)).href, ["#a", "#b"])
        self.assertIn('<span aria-hidden="true">名前</span><span class="ln-sr">ながい名前</span><span class="ln-hosoku">3</span>', P.obi(menu))
        h = P.tsukuru()
        self.assertEqual((h.count('<nav class="rg-obi"'), "ln-side" in h), (1, False))
        # 幅の狭い画面では頭のあとに出すので、HTML の中では、頭と本文の間に1つだけ置く
        self.assertLess(h.index('<div class="ln-page">'), h.index('<nav class="rg-obi"'))
        self.assertLess(h.index('<nav class="rg-obi"'), h.index("<main"))

    def test_ronten_ichiran(self):
        # 欄の帯の「論点の一覧」は、経過の欄の論点の全部を、同じ並びで持つ。ボタンと並びは、初めは hidden。論点の無いページと、質問項目のページには置かない
        P, y = self.yomu("r00009")
        h = P.tsukuru()
        self.assertEqual(rk.ichiran_mondai(h, y, P.naka), [])
        self.assertRegex(h, f'<button type="button" class="rg-ichiran-btn" aria-expanded="false" aria-controls="ronten-ichiran" hidden>{self.D.K.B("sagasu-insatsu-ichiran")}</button>'
                            '<div class="rg-ichiran" id="ronten-ichiran" hidden>')
        a, z = [f'<li><a href="#n-{n}">{P.namae(n)}</a></li>' for n in P.naka_jun()[:2]]
        self.assertIn(a + z, h)
        self.assertTrue(rk.ichiran_mondai(h.replace(a + z, z + a), y, P.naka))          # 並びを変えるか、1つ除くと、検査が止まる
        self.assertTrue(rk.ichiran_mondai(h.replace(a, ""), y, P.naka))
        for h in (rg.Page(self.D, "r01695").tsukuru(), rg.Shitsumon(self.D, next(iter(self.D.shitsumon))).tsukuru()):
            self.assertNotIn("rg-ichiran", h)
            self.assertIn("rg-obi", h)

    def test_css(self):
        # 幅の切り替えは、決めた値だけ。新しい版の側で、折り返しの指定は1か所だけで、画面だけに使う。増やすと、検査が止まる
        c = rg.css()
        self.assertEqual(rk.kirikae_mondai(c), [])
        self.assertTrue(rk.kirikae_mondai(c + "@media screen and (min-width:1400px){a{color:red}}"))
        with open(rg.CSS_PATH, encoding="utf-8") as f:
            css = f.read()
        self.assertEqual((css.count("line-break:strict"), css.count("text-wrap:pretty"), css.count("1560px")), (1, 1, 1))
        self.assertIn(".ln-rp .ln-bar{position:static}", css)

    def test_youyaku(self):
        # 要約にだけ、文節で折り返す印を付ける。字は変えない
        P = rg.Page(self.D, "r00009")
        h = P.youyaku("質問：あ。答弁：い。")
        self.assertEqual(h.count('<span class="rg-yo">'), 2)
        self.assertEqual(rk.Yomu(h).data, ["あ。", "い。"])

    def test_toji(self):
        # 初めに開いている欄は、説明と経過だけ。経過の行が無いページは、説明と次の1つ。閉じた欄の中身も、HTML の中にある
        P, y = self.yomu("r00009")
        self.assertEqual([i for i in y.ran if y.toji.get(i, True)], ["s-setsumei", "s-keika"])
        self.assertEqual(rk.ran_mondai(y, True), [])
        y.toji["s-suji"] = True
        self.assertTrue(rk.ran_mondai(y, True))
        i = next(i for i in self.D.page if not self.D.keika[i])
        _, y = self.yomu(i)
        self.assertEqual([k for k in y.ran if y.toji.get(k, True)], y.ran[:2])
        self.assertEqual(rk.ran_mondai(y, False), [])
        # 質問項目のページと分野の一覧は、欄を閉じない
        k = next(iter(self.D.shitsumon))
        self.assertEqual((rk.Yomu(rg.Shitsumon(self.D, k).tsukuru()).toji, rk.Yomu(rg.Ichiran(self.D).bunya("②")).toji), ({}, {}))

    def test_owari(self):
        # 開いた欄の終わりに、次の欄へのリンク。論点の終わりに、次の論点へのリンク。最後には置かない
        P, y = self.yomu("r00009")
        self.assertEqual(y.tsugi, {a: "#" + b for a, b in zip(y.ran, y.ran[1:]) if a in y.toji})
        self.assertNotIn(y.ran[-1], y.tsugi)
        self.assertIn(self.D.K.B("rg-tsugi", name="数値"), y.bun)
        self.assertNotIn("<a", P.owari(ronten=True))
        self.assertIn(f'<a href="#n-x">{self.D.K.B("rg-tsugi-ronten", name="名前")}</a>', P.owari(True, ("n-x", "名前")))
        self.assertIn(self.D.K.B("rg-toji-ronten"), P.owari(ronten=True))

    def test_miseru(self):
        # 初めに見せる数：数値は論点ごとに3行、これからは区分ごとに2つ、指摘は資料ごとに1つ。残りの数を「残りを表示」に出す
        P, _ = self.yomu("r00009")
        nokori = '<details class="ln-keika-mae rg-mae">'
        n = max(rg.group(self.D.suji["r00009"], "naka").values(), key=len)
        mae, sep, ato = P.suji_hyo("", n).partition(nokori)
        self.assertEqual((mae.count(" data-r="), ato.count(" data-r="), bool(sep)), (rg.MISERU_SUJI, len(n) - rg.MISERU_SUJI, True))
        self.assertIn(self.D.K.B("rg-nokori-suji", n=len(n) - rg.MISERU_SUJI), ato)
        # 論点に付かない行の表では、「この論点の」と書かない
        self.assertIn(self.D.K.B("rg-nokori", n=len(n) - rg.MISERU_SUJI), P.suji_hyo("", n, False))
        self.assertNotIn("rg-onaji", ato.partition("<tbody>")[2].partition("</th>")[0])      # たたむ表の初めの行に、項目の名前が見える
        self.assertNotIn(nokori, P.suji_hyo("", n[:rg.MISERU_SUJI]))
        for h, kazu in ((P.korekara_html(), rg.MISERU_KOREKARA), (P.shiteki_html(), rg.MISERU_SHITEKI)):
            for x in h.split('<h3 class="rg-h3">')[1:]:
                self.assertLessEqual(x.partition(nokori)[0].count('class="rg-gyo"'), kazu)

    def test_nokori(self):
        # 経過の「残りを表示」は、残りの中身を、並びのとおりに、種類と数で書く。種類が1つでも、種類の名前を書く。字を変えると、検査が止まる
        K = self.D.K
        shu = {x["id"]: x["shu"] for v in self.D.keika.values() for x in v}
        for i in ("r00009", "r00272", "b33-01"):
            P, y = self.yomu(i)
            naka = {x["_q"]: x["naka"] for x in self.D.suji[i]}
            self.assertEqual(rk.nokori_mondai(y, K, shu, naka), [])
            x = next(x for x in y.nokori if x["ran"] == "s-keika")
            x["ji"] = x["ji"].replace("（", "（ほか")
            self.assertEqual(len(rk.nokori_mondai(y, K, shu, naka)), 1)
        rows = [x for x in P.k if x["shu"] in rg.SHITSUMON][:rg.MISERU + 1]
        self.assertIn(K.B("rg-nokori-shu", shu=K.B("gamen-waku-gikai-m") + " 1"), P.keika_naka(rows))
        # 数値の欄の終わりの残りの論点は、別の文で、残りの行の数を書く
        P, y = self.yomu("r00272")
        x = [x for x in y.nokori if x["ran"] == "s-suji" and x["hyo"]]
        self.assertEqual([a["ji"] for a in x], [K.B("rg-nokori-suji-hoka", n=len(x[0]["gyo"]))])

    def test_ue(self):
        # ページの上へ戻るボタンの言葉は、読み上げと title にだけ出す
        t = self.D.K.B("gamen-totop")
        h = rg.Buhin(self.D).ue()
        self.assertIn(f'title="{t}"><span class="ln-sr">{t}</span><svg', h)
        self.assertEqual(h.count(t), 2)
        # 「戻る」は、欄の帯のあるページだけに置き、初めは hidden
        self.assertNotIn("rg-modoru", h)
        t = self.D.K.ji("rg-modoru-e")
        self.assertIn(f'<button type="button" class="rg-modoru" data-e="{t}" hidden>', rg.Buhin(self.D).ue(True))
        self.assertIn("{name}", t)
        self.assertEqual([h.count('class="rg-modoru"') for h in (rg.Page(self.D, "r00009").tsukuru(), rg.Ichiran(self.D).top())], [1, 0])

    def test_hidari(self):
        # 左の一覧は、論点の行と、名前、数、日、並びが同じ。論点の行が2つより少ないページには置かない。わざと変えると、検査が止まる
        K = self.D.K
        P, _ = self.yomu("r00009")
        h = P.tsukuru()
        self.assertEqual(rk.hidari_mondai(K, h), [])
        ichi = h.partition('<nav class="rg-hidari"')[2].partition("</nav>")[0]
        li = ichi.split("<li>")[1]
        for a, z in (("<li>" + li, ""), (li, li.replace("</span></a>", " 1</span></a>")), ('<div class="rg-owari rg-owari-ronten">', '<div class="rg-owari">'),
                     ('<span class="rg-zen" hidden>', "<span>")):
            self.assertIn(a, h)
            self.assertTrue(rk.hidari_mondai(K, h.replace(a, z, 1)), a[:40])
        g = rg.group(P.k, "naka")
        tsugi = [a for a, _ in rk.RE_TSUGI_RONTEN.findall(h)]
        self.assertEqual(tsugi, [f"n-{n}" for n in P.naka_jun() if n and g.get(n)][1:] + [""] * (1 + bool(g.get(""))))
        hitotsu = next(i for i in self.D.page if len({x["naka"] for x in self.D.keika[i]}) == 1 and self.D.naka.get(i))
        for i in (hitotsu, "r01695"):
            h = rg.Page(self.D, i).tsukuru()
            self.assertNotIn("rg-hidari", h)
            self.assertEqual(rk.hidari_mondai(K, h), [])

    def test_sosa(self):
        # 操作の並びは、初めは hidden で、論点の名前の行と帯に同じものを置く。「すべて開く」は、中のたたみが2つ以上の論点だけ
        P, _ = self.yomu("r00009")
        for n, rows in rg.group(P.k, "naka").items():
            h = P.naka_gyo(n, rows)
            zen = P.keika_naka(rows).count('<details class="ln-more') > 1
            self.assertEqual(h.count(P.sosa(zen)), 2)
            self.assertEqual(h.count(self.D.K.B("gamen-akeru")), 2 * zen)
            # この中の並び：行き先があり、見出しの字と同じ。種類と年度が1つだけのときは置かない
            midashi = []
            P.keika_naka(rows, "h", midashi)
            f = [x for *_, x in midashi]
            self.assertEqual("rg-konaka" in h, max(f.count(0), f.count(1)) > 1)
            y = rk.Yomu(h)
            self.assertLessEqual({a[1:] for a in y.href if a.startswith("#h-")}, set(y.ids))
        self.assertNotIn(' id="h', P.keika_naka(P.k))

    def test_maru(self):
        # 「…を表示」の字と、開いたあとの字は、組になっている。組にならない字と、ほかの形の「…を表示」は、検査が止まる
        K = self.D.K
        for a, z in rg.TOJI_JI.items():
            self.assertEqual(K.ji(z), rk.toji_ji(K.ji(a)))
            self.assertNotEqual(K.ji(z), K.ji(a))
        h = rg.Page(self.D, "r00009").tsukuru()
        self.assertEqual(rk.maru_mondai(h), [])
        self.assertTrue(rk.maru_mondai(h.replace("引用を閉じる", "引用をたたむ", 1)))
        self.assertTrue(rk.maru_mondai(h + f'<summary>{K.B("rg-inyo-miru")}</summary>'))

    def test_insatsu(self):
        # 印刷のボタンと、印刷だけに出す、作った日とファイルの名前。ボタンは、スクリプトが動くときだけ出す。トップページと検索のページと部品の一覧には置かない
        k, I = next(iter(self.D.shitsumon)), rg.Ichiran(self.D)
        for h, f in ((rg.Page(self.D, "r00009").tsukuru(), "r00009.html"), (rg.Shitsumon(self.D, k).tsukuru(), rg.shitsumon_file(k)), (I.bunya("㉕"), "bunya-25.html"), (I.nashi(), rg.NASHI),
                     *((rg.ShirushiIchiran(self.D, s).tsukuru(), p) for s, (p, _) in rg.SHIRUSHI_PAGE.items())):
            y = rk.Yomu(h)
            self.assertEqual((y.insatsu, y.zenbu.split("\n").count(f)), (1, 1))
            jigyo = f == "r00009.html"          # 作った日とファイルの名前は、事業・制度のページでは、紙の領域の終わりに置く
            self.assertRegex(h, f'<button type="button" class="ln-plink rg-insatsu" hidden[^>]*>{self.D.K.B("gamen-insatsu-btn")}</button></div>'
                             + ("<dialog" if jigyo else '<p class="ln-pr rg-insatsu-atama">'))
            self.assertNotIn(f[:-5], y.hako["data-shita"])          # 各ページの下の左には、名前だけを出し、ID は出さない
            self.assertEqual(rk.erabu_mondai(y, self.D.K, jigyo, self.D.name("r00009") if jigyo else ""), [])
            self.assertEqual(("ln-insp" in h, "rg-kami" in h, 'class="ln-rp rg-k"' in h), (jigyo,) * 3)          # 欄を選ぶ画面と、紙の領域は、事業・制度のページだけ
            self.assertRegex(h, self.D.K.B("gamen-insatsu-hi", hi="").partition("｜")[0] + ("</dt><dd>" if jigyo else "　") + r"令和\S+?年\d+月\d+日")
        # 印の一覧の、下の左に出すページの名前は、一覧の題。わざと変えると、検査が止まる
        for s, (p, d) in rg.SHIRUSHI_PAGE.items():
            y = rk.Yomu(rg.ShirushiIchiran(self.D, s).tsukuru())
            self.assertEqual(rk.erabu_mondai(y, self.D.K, False, self.D.K.B(d)), [])
            y.hako["data-shita"] = "別の名前"
            self.assertTrue(rk.erabu_mondai(y, self.D.K, False, self.D.K.B(d)))
        for h in (I.top(), rg.BuhinIchiran(self.D, rg.BUHIN_REI).tsukuru()):
            self.assertEqual(rk.Yomu(h).insatsu, 0)

    def test_erabu(self):
        # 印刷する欄を選ぶ画面：チェックの行は、紙の領域の欄の並びのまま。「引用も出す」は、経過に引用があるページだけ。説明は外せない。違うときは止まる
        K = self.D.K
        nashi = next(i for i in self.D.page if not self.D.naka.get(i) and self.D.keika[i])
        kara = next(i for i in self.D.page if not self.D.keika[i])
        for i, setsumei, hajime in (("r00009", K.B("rg-kami-setsumei"), list(rg.KAMI_HAJIME)), (nashi, K.T("項目の表 nani"), list(rg.KAMI_HAJIME)), (kara, K.T("項目の表 nani"), ["s-setsumei"])):
            h = rg.Page(self.D, i).tsukuru()
            y = rk.Yomu(h)
            self.assertEqual(rk.erabu_mondai(y, K, True, self.D.name(i)), [])
            self.assertEqual([x[0] for x in y.erabu if x[1]], hajime)
            self.assertEqual(y.erabu[0], ["s-setsumei", True, [setsumei]])
            self.assertEqual([x[2] for x in y.erabu if not x[0]], [[K.B("rg-insatsu-inyo")]] * any(x["inyo"] for x in self.D.keika[i]))
            self.assertEqual((h.count(" disabled "), ' disabled data-ryoiki="s-setsumei"' in h), (1, True))
            self.assertNotIn("s-about", dict(y.kami_ran))
        y.erabu.pop()
        y.hanni += "あ"
        y.hako["data-shita"] = ""
        y.kami_ran.pop()
        self.assertEqual(len(rk.erabu_mondai(y, K, True, self.D.name(i))), 4)

    def test_kami(self):
        # 紙の領域：表の行が全部あり、字が表と同じ。字を変えるか、行を減らすか、並びを変えると、検査が止まる
        onaji = rk.onaji_hoshii(self.hyo, self.D)
        kasanari = rk.inyo_hoshii(self.hyo, set())[1]
        yosan = next(i for i in self.D.page if self.D.yosan[i] and self.D.kisai[i])
        for i in ("r00009", "r00272", "b33-01", "r01767", yosan):
            _, y = self.yomu(i)
            self.assertEqual(rk.kami_mondai(y, self.D, i, self.want[i], kasanari, onaji.get(i, [])), [])
        _, y = self.yomu("r00009")

        def mondai():
            return rk.kami_mondai(y, self.D, "r00009", self.want["r00009"], kasanari, onaji["r00009"])
        gyo = {t: next(x for x in y.kami if x["k"].startswith(t + ":")) for t in ("keika", "suji", "yoin", "korekara", "yosan", "shiteki", "onaji")}
        for x, k in ((gyo["keika"], "yo"), (gyo["keika"], "inyo"), (gyo["shiteki"], "inyo")):
            mae, x[k] = x[k], x[k] + "。"
            self.assertEqual(len(mondai()), 1)
            x[k] = mae
        y.kami_h3[1] += "あ"
        self.assertEqual(len(mondai()), 1)
        y.kami_h3[1] = self.D.K.B("rg-ronten")
        for t, n in (("keika", 0), ("keika", 2), ("suji", 2), ("yoin", 0), ("korekara", 0), ("yosan", 2), ("onaji", 0)):
            mae, gyo[t]["cells"][n] = gyo[t]["cells"][n], "違う字"
            self.assertGreaterEqual(len(mondai()), 1)
            gyo[t]["cells"][n] = mae
        self.assertEqual(mondai(), [])
        nendo = next(x for x in y.kami if x["ran"] == "s-nendo" and x["cells"][1].count("議員") > 2)
        mae, li = nendo["cells"][1], [t for t in nendo["cells"][1].split("\n") if t]
        nendo["cells"][1] = "\n".join(sorted(li, key=lambda t: t.split("　")[-1]))          # 議員の氏名でまとめた並び
        self.assertEqual(len(mondai()), 1)
        nendo["cells"][1] = mae
        y.kami.remove(gyo["keika"])
        self.assertIn("表の行", mondai()[0])

    def test_kami_yoyaku(self):
        # 質問と答弁を分けて書いている要約は、紙でも分ける。字は変えない。引用は、いつも HTML の中に持ち、初めは出さない（rg-kq-deru が無い）
        P = rg.Page(self.D, "r00009")
        x = next(x for x in P.k if x["yoyaku"].startswith("質問：") and "。答弁：" in x["yoyaku"])
        h = P.kami_gyo(x)
        self.assertEqual((h.count("<b>"), "<br><b>答弁</b>：" in h), (2, True))
        self.assertIn('class="rg-kq"', h)
        self.assertIn('<div class="ln-pr rg-kami">', P.tsukuru())
        # 議案が MISERU_GIAN より多い質疑は、画面の、たたんだ形と同じに、議案の数だけを書く
        for n in (1, 3, 4):
            x = next(x for v in self.D.keika.values() for x in v if x["toi"].startswith("sq:") and len(self.D.gian_narabi(x)) == n)
            h = P.kami_gyo(x)
            self.assertEqual((all(rg.E(t) in h for t in self.D.gian_narabi(x)), self.D.K.B("rg-gian-taisho") in h), (n <= rg.MISERU_GIAN, n > rg.MISERU_GIAN))

    def test_kami_inyo(self):
        # 数値と計画の記述の引用は、改行のある字も、画面の引用と同じ形で出す。時期とその後は、あるときだけ出し、変えると検査が止まる
        onaji, kasanari = rk.onaji_hoshii(self.hyo, self.D), rk.inyo_hoshii(self.hyo, set())[1]
        B = self.D.K.B
        i, x = next((i, x) for i, v in self.D.kisai.items() for x in v if "\\n" in x["inyo"] and x["_q"] not in kasanari and any(z["inyo"] for z in self.D.suji[i]))
        h = rg.Page(self.D, i).kami_kisai("あ")
        self.assertIn(f'<blockquote>{rg.ji_html(rg.modosu(x["inyo"]))}</blockquote>', h)
        # 引用の字を1字減らすか、引用を無くすと、検査が止まる
        y = self.yomu(i)[1]
        rows = [next(r for r in y.kami if r["k"] == x["_q"]), next(r for r in y.kami if r["ran"] == "s-suji" and r["inyo"])]
        self.assertEqual((rows[0]["cells"][1].split("\n")[1], rows[1]["cells"][5:]), (B("rg-inyo"), ["\n" + B("rg-inyo")]))
        for r in rows:
            for a in (r["inyo"], r["inyo"][:-1], ""):
                mae, r["inyo"] = r["inyo"], a
                self.assertEqual(len(rk.kami_mondai(y, self.D, i, self.want[i], kasanari, onaji.get(i, []))), int(a != mae))
                r["inyo"] = mae
        i = next(i for i in self.D.page if any(x["jiki"] and x["sonogo"] for x in self.D.korekara[i]) and any(not x["jiki"] and not x["sonogo"] for x in self.D.korekara[i]))
        y = self.yomu(i)[1]
        for x in self.D.korekara[i]:
            r = next(r for r in y.kami if r["k"] == x["_q"])
            self.assertEqual((B("hyo-jiki") + "：" + x["jiki"] in r["cells"][0], B("rg-sonogo") + "：" in r["cells"][0]), (bool(x["jiki"]), bool(x["sonogo"])))
            if x["jiki"] and x["sonogo"]:
                for t in (x["jiki"], rg.hi_bun(x["sonogo"])):
                    mae, r["cells"][0] = r["cells"][0], r["cells"][0].replace(t, "違う字")
                    self.assertGreaterEqual(len(rk.kami_mondai(y, self.D, i, self.want[i], kasanari, onaji.get(i, []))), 1)
                    r["cells"][0] = mae
        self.assertEqual(rk.kami_mondai(y, self.D, i, self.want[i], kasanari, onaji.get(i, [])), [])

    def test_insatsu_css(self):
        # 用紙と余白は、旧版の論点のページの印刷と同じ（名前付きのページ ln-rp）。新しい版の側で、用紙の決まりを足さない
        P = rg.gamen.PAPER
        self.assertIn(f"@page ln-rp{{size:A4 portrait;margin:{P['ue']}mm {P['hidari']}mm}}", rg.css())
        self.assertEqual(rk.KAMI, round((P["tate"] - 2 * P["hidari"]) / 25.4 * 96))
        with open(rg.CSS_PATH, encoding="utf-8") as f:
            css = f.read()
        self.assertNotIn("@page", css)
        # 印の一覧では、閉じている月と年度の中身を出さない。紙の途中で切ってよいのは、行の名前がくり返して出る形の行（rg-kf と rg-kz）だけで、短い引用（rg-kirazu）は切らない
        for t in (".ln-rp .rg-jun details:is(.rg-toji,.rg-naka):not([open])::details-content{content-visibility:hidden}", ".rg-kt tr{break-inside:avoid}",
                  ".rg-kt .rg-kf,.rg-kt .rg-kz{break-inside:auto}", ".rg-kt .rg-kirazu{break-inside:avoid}"):
            self.assertIn(t, css)
        self.assertEqual(css.count("break-inside:auto"), 1)

    def test_kireme(self):
        # 紙の途中で切ってよい行：年度ごとの表の1年度の全部と、指摘の長い引用だけ。資料の名前と行の名前が、見出しの行にある。わざと変えると、検査が止まる
        onaji, kasanari = rk.onaji_hoshii(self.hyo, self.D), rk.inyo_hoshii(self.hyo, set())[1]
        _, y = self.yomu("r00295")
        kire = [x for x in y.kami if x["kire"] and x["k"]]
        self.assertEqual({x["ran"] for x in kire}, {"s-nendo", "s-shiteki"})
        self.assertTrue(all(x["cells"][0] for x in kire))
        self.assertTrue([x for x in self.yomu("r00272")[1].kami if x["ran"] == "s-shiteki" and x["k"] and not x["kire"]])          # 短い引用
        for x in (kire[0], kire[-1], next(x for x in y.kami if x["ran"] == "s-keika")):
            x["kire"] = not x["kire"]
            self.assertEqual(len(rk.kami_mondai(y, self.D, "r00295", self.want["r00295"], kasanari, onaji["r00295"])), 1)
            x["kire"] = not x["kire"]

    def test_onaji(self):
        # 同じ質問項目で取り上げられた事業・制度は、日の新しい順。自分のページは出さない。無いページには欄を出さない
        hoshii = rk.onaji_hoshii(self.hyo, self.D)
        P, y = self.yomu("r00009")
        self.assertEqual(P.onaji(), hoshii["r00009"])
        self.assertEqual(y.onaji, [f"{i}.html" for i, _ in P.onaji()])
        self.assertNotIn("r00009.html", y.onaji)
        d = [d for _, d in P.onaji()]
        self.assertEqual(d, sorted(d, reverse=True))
        i = next(i for i in self.D.page if not hoshii.get(i))
        self.assertNotIn("s-onaji", self.yomu(i)[1].ids)

    def test_bunya(self):
        # 分野の一覧の頭の、基本施策の一覧から、基本施策の欄へ移れる
        h = rg.Ichiran(self.D).bunya("②")
        li = h.partition('<nav class="rg-kihon"')[2].partition("</nav>")[0]
        self.assertEqual(li.count("<li>"), 7)
        self.assertLessEqual(set(rk.Yomu(f"<nav{li}</nav>").href), {"#" + i for i in rk.Yomu(h).ids})
        # 欄の帯では、基本施策を番号だけにし、読み上げに名前を出す
        obi = h.partition('<nav class="rg-obi"')[2].partition("</nav>")[0]
        for a, n in self.D.bunya["②"][1]:
            self.assertIn(f'<span aria-hidden="true">{rg.M(a)}</span><span class="ln-sr">{rg.M(a + n)}</span>', obi)

    def test_buhin(self):
        # 部品の一覧の部品の名前は、docs/design.md 5節の表にある。引用は、中身に使った事業・制度の表の字と同じ
        dai, mei = rg.read_buhin()
        y = rk.Yomu(rg.BuhinIchiran(self.D, rg.BUHIN_REI).tsukuru())
        self.assertIn(dai, y.data)
        self.assertTrue({i[2:] for i in y.ids if i.startswith("b-") and not i.endswith("-h")} <= set(mei))
        for k, v in y.q.items():
            self.assertIn(v, self.want[rg.BUHIN_REI][k])

    def test_giin_kazu(self):
        self.assertTrue(rk.RE_GIIN_KAZU.search("山田 議員\n12\n"))
        self.assertFalse(rk.RE_GIIN_KAZU.search("山田 議員\n令和8年6月11日\n"))
        # 紙の領域では、前の枠の終わりの氏名と、次の枠の番号は続けて読まない。同じ行の中の数は止める
        kami = '<div class="rg-kami"><div data-kami="s-keika"><h2>あ</h2><table><tr data-k="a:1"><td>山田 議員</td>{}</tr></table><h2>(2)　い</h2></div></div>'
        for td, aru in (("", False), ("<td>12</td>", True)):
            self.assertEqual(bool(rk.RE_GIIN_KAZU.search(rk.Yomu(kami.format(td)).zenbu)), aru)

    def test_kazoe(self):
        # 一般質問は、区切りごとではなく質問項目ごとに数える
        rows = self.D.keika["hoiku11"]
        kugiri = {x["toi"] for x in rows if x["toi"].startswith("iq:")}
        koumoku = {self.D.shitsumon_no(x) for x in rows if x["toi"].startswith("iq:")}
        self.assertEqual((len(kugiri), len(koumoku)), (18, 20))
        self.assertEqual(rg.Buhin(self.D).kazoe(rows)[0][1], 20)

    def test_shitsumon(self):
        # 質問項目のページ：行の全部が出る。同じ区切りのほかの質問項目へ移れる。名前の無いものは、日と議員の名前で示す
        k = next(k for k in self.D.shitsumon if (k[0], 3 - k[1]) in self.D.shitsumon)
        y = rk.Yomu(rg.Shitsumon(self.D, k).tsukuru())
        self.assertEqual({x["id"] for x in self.D.shitsumon[k]} - set(y.ids), set())
        self.assertIn(rg.shitsumon_file((k[0], 3 - k[1])), y.href)
        k = next(k for k in self.D.shitsumon if not self.D.shitsumon_mei(k))
        self.assertRegex(rg.Buhin(self.D).shitsumon_ji(k), r"^(平成|令和)\S+日　\S+ 議員$")

    def test_gian(self):
        # 議案が1つなら「議案」、2つ以上なら全部。4つ以上は、全部をたたんで、見出しに数を出す
        P = rg.Page(self.D, "r00444")
        for n, miseru in ((2, 2), (3, 3), (4, 0)):
            x = next(x for v in self.D.keika.values() for x in v if x["toi"].startswith("sq:") and len(self.D.gian_narabi(x)) == n)
            h = P.koumoku(x)
            self.assertIn(self.D.K.B("rg-gian-taisho"), h)
            self.assertEqual((h.count("<li>"), h.partition("<details")[0].count("<li>")), (n, miseru))
            midashi = f'<details class="ln-more rg-midasu rg-tatami"><summary>{self.D.K.B("rg-gian-taisho")}（{n}）<span class="rg-hk" aria-hidden="true">'
            self.assertEqual(midashi in h, miseru == 0)

    def test_suji(self):
        # 論点ごとに1つの表。行は全部出る。ページの論点の並びは、経過の欄と同じ
        P, y = self.yomu("r00009")
        rows = self.D.suji["r00009"]
        self.assertEqual(sorted(y.gyo), sorted(x["_q"] for x in rows))
        naka = {x["_q"]: x["naka"] for x in rows}
        jun = list(dict.fromkeys(naka[q] for q in y.gyo))
        self.assertEqual(jun, [n for n in P.naka_jun() if n in set(naka.values())])
        self.assertEqual(sum(naka[a] != naka[b] for a, b in zip(y.gyo, y.gyo[1:])), len(jun) - 1)

    def test_suji_moto(self):
        # 発言がもとの資料に触れていない数値は、「数値のもとの資料」の欄を空にする。その論点の全部の行が空のときは、列を出さない
        P, _ = self.yomu("r00009")
        kara = [x for x in self.D.suji["r00009"] if x["genten_kankei"] == "出どころを述べていない"]
        aru = [x for x in self.D.suji["r00009"] if x["genten_kankei"] != "出どころを述べていない"]
        self.assertTrue(kara and aru)
        midashi = self.D.K.B("rg-suji-moto")
        for rows, n in ((kara, 0), (aru[:1] + kara, len(kara))):
            h = P.suji_hyo("", rows)
            self.assertEqual(h.count(" data-r="), len(rows))
            self.assertEqual((midashi in h, h.count(f'<td data-l="{midashi}" class=rg-c-moto><div></div></td>')), (n > 0, n))
            self.assertNotIn(self.D.K.B("rg-kankei-5"), h)

    def test_wakareta(self):
        # 3回読んで分かれた行にだけ、注を付ける
        for i, aru in ((next(x["ronten"] for x in self.hyo["taio/ronten-korekara"] if x["nani_jotai"] == "分かれた"), True), ("r00009", False)):
            _, y = self.yomu(i)
            self.assertEqual(self.D.K.B("rg-wakareta") in y.bun, aru)

    def test_hiduke(self):
        # 資料の一覧の表には、資料ごとの行（pt、doc）と計画ごとの行（plan）がある
        self.assertEqual(self.D.hiduke("pt:kodomo/honpen/4"), "2025-03")
        self.assertEqual(self.D.hiduke("pt:youho/honpen-202503/6"), "2025-03")
        self.assertEqual(self.D.hiduke("doc:shingi-youho-teigen/4"), "2024-02")
        self.assertEqual(self.D.hiduke("plan:nogyo-tamen"), "")

    def test_oku(self):
        # 旧版の分野だけの位置づけ（事項の表の theme）も使い、同じ分野の基本施策があるときは、分野だけの行を除く
        self.assertEqual(self.D.oku("b02-78"), ["②"])
        self.assertEqual(self.D.oku("kaigo20"), ["⑱(1)"])


class TestShirushi(unittest.TestCase):
    """印の一覧（新型コロナと物価高騰）と、経過の行の印のリンク。"""

    @classmethod
    def setUpClass(cls):
        cls.D = rg.Data()
        cls.hyo = {"taio/ronten-keika": rg.rh.read_tsv("taio/ronten-keika.tsv")}
        cls.S = {f: rg.ShirushiIchiran(cls.D, k) for k, (f, _) in rg.SHIRUSHI_PAGE.items()}
        cls.h = {f: S.tsukuru() for f, S in cls.S.items()}
        cls.ids = {f"{i}.html": {x["id"] for x in v} for i, v in cls.D.keika.items()}

    def miru(self, f, h):
        return rk.shirushi_kensa(self.D.K, self.hyo, self.D, f, h, self.ids)

    def test_nendo(self):
        self.assertEqual([rg.nendo_su(d) for d in ("2020-03-31", "2020-04-01", "2026-03", "2020-05")], [2019, 2020, 2025, 2020])
        for d in ("2020", ""):
            with self.assertRaises(SystemExit):
                rg.nendo_su(d)

    def test_gyo(self):
        # 行の数と、2つの印が付いた行が両方に出ること。わざと変えると、検査が止まる
        self.assertEqual({f: (len(S.rows), len({x["ronten"] for x in S.rows})) for f, S in self.S.items()}, {"corona.html": (1081, 173), "bukka.html": (295, 58)})
        self.assertEqual(len({x["id"] for x in self.S["corona.html"].rows} & {x["id"] for x in self.S["bukka.html"].rows}), 17)
        for f, h in self.h.items():
            self.assertEqual(self.miru(f, h), [])
            i, t = rg.nendo_id(list(self.S[f].nen)[0]), self.S[f].rows[0]
            for a, z in ((rg.hi(t["hi"]), "令和1年1月1日"), (f'#{t["id"]}"', '#k0"'), (rg.E(rg.hi_bun(t["yoyaku"])), "別の文"), (f'id="{i}"', 'id="nd-1999"'),
                         ('<span class="rg-hanni" ', '<span class="rg-hanni" hidden '), (f'<h1 class="ln-title">', '<h1 class="ln-title">池元法子'), (f'<h3>{rg.hi(t["hi"][:7])}</h3>', "<h3>池元法子</h3>"),
                         ('<span class="ln-qshu">', '<span>池元法子</span><span class="ln-qshu">')):
                self.assertIn(a, h)
                self.assertTrue(self.miru(f, h.replace(a, z, 1)), a)

    def test_tsuki(self):
        # 月の行の数の合計が、年度の行の数と同じで、全部の行がどれかの月に入り、日の無い行が月の初めに来る。わざと変えると、検査が止まる
        for f, S in self.S.items():
            h = self.h[f]
            self.assertEqual(sum(int(x[3]) for x in rk.RE_TSUKI.findall(h)), len(S.rows))
            self.assertEqual(len(rk.RE_TSUKI.findall(h)), len({x["hi"][:7] for x in S.rows}))
            for x in S.rows:
                if len(x["hi"]) == 7:
                    maru = h.partition(f'id="{rg.tsuki_id(x["hi"])}"')[2]
                    self.assertTrue(all(len(y["hi"]) == 7 for y in S.rows if y["hi"].startswith(x["hi"]) and maru.index(y["id"]) < maru.index(x["id"])))
            for a, z in (('</h3><span class="ln-hosoku"><span>', '</h3><span class="ln-hosoku"><span>9'), ('<details class="rg-naka" ', '<details class="rg-naka" open '),
                         ('<details class="rg-naka" id="m-', '<div id="m-')):
                self.assertIn(a, h)
                self.assertTrue(self.miru(f, h.replace(a, z, 1)), a)

    def test_shimei(self):
        # 要約の字の中の議員の氏名は、表の字のまま出す。表の字と違えば、検査が止まる
        h, y = self.h["corona.html"], next(x["yoyaku"] for x in self.S["corona.html"].rows if x["id"] == "k003014")
        self.assertIn("池元法子", y)
        self.assertEqual(h.count(rg.E(rg.hi_bun(y))), 1)
        self.assertTrue(any("氏名" in x for x in self.miru("corona.html", h.replace(rg.E(rg.hi_bun(y)), rg.E(rg.hi_bun(y)) + "。", 1))))

    def test_link(self):
        # 事業・制度のページの印は、一覧のその月へのリンク。質問項目のページの印は、リンクにしない
        i = next(x["ronten"] for x in self.S["corona.html"].rows if ";" in x["shirushi"])
        ids = {f: set(rk.Yomu(h).ids) for f, h in self.h.items()}
        h = rg.Page(self.D, i).tsukuru()
        ng, n = rk.shirushi_link(self.D.K, self.D, i, h, ids)
        self.assertEqual((ng, n > 0), ([], True))
        self.assertTrue(rk.shirushi_link(self.D.K, self.D, i, h.replace("corona.html#m-", "corona.html#m-1"), ids)[0])
        k = next(k for k, v in self.D.shitsumon.items() if any(x["shirushi"] == "新型コロナ" for x in v))
        h = rg.Shitsumon(self.D, k).tsukuru()
        self.assertIn('class="rg-shirushi"', h)
        self.assertNotIn("rg-shirushi-e", h)

    def test_iriguchi(self):
        h = rg.Ichiran(self.D).top()
        self.assertEqual([x for x in rk.Yomu(h).href if x in self.h], list(self.h))
        self.assertGreater(h.index("corona.html"), h.index(rg.NASHI))


class TestMae(unittest.TestCase):
    """前の ID からの案内。"""

    @classmethod
    def setUpClass(cls):
        cls.D = rg.Data()
        cls.hyo = {t: rg.rh.read_tsv(f"{t}.tsv") for t in ("teigi/ronten", "teigi/ronten-page", "teigi/ronten-naka", "teigi/ronten-mae")}
        cls.hoshii, cls.mei = rk.mae_hoshii(cls.D.K, cls.hyo)

    def miru(self, i, h):
        return rk.mae_mondai(self.D.K, h, i, self.mei[i], self.hoshii[i])

    def test_kazu(self):
        # 前の ID は1,071。新しい版の ID と重ならない（検索で、どちらを出すかを迷わない）
        self.assertEqual((len(self.D.mae), len(self.hoshii)), (1071, 1071))
        self.assertFalse(set(self.D.mae) & (set(self.D.page) | {n for v in self.D.naka.values() for n in v}))
        self.assertEqual(sum(len(v) for v in self.D.mae.values()), 1475)      # 読みの状態だけが違う行は、1つにする
        self.assertEqual([f for _, f in rk.mae_erabu(self.hyo)][-1], "mae-b17-k2.html")

    def test_page(self):
        # 文の形ごとに、わざと変えると、検査が止まる
        for i, a, z in (("b09-96", 'href="r', 'href="x'), ("kaigo29", "#s-kisai", "#s-keika"), ("kaigo07", "結び付いた質問と資料が無い", "別の理由"),
                        ("b17-k2", self.D.name("b17-k2"), "別の名前"), ("b17-k2", self.D.K.B("rg-mae-saki"), self.D.K.B("rg-mae-nashi")),
                        ("kaigo29", "ID：kaigo29", "ID：kaigo2")):
            h = rg.Mae(self.D, i).tsukuru()
            self.assertEqual(self.miru(i, h), [])
            a = a if a in h else f'#n-{self.D.mae[i][0]["saki"]}'          # b09-96 は、移った先が、ページの中の論点
            self.assertIn(a, h)
            self.assertTrue(self.miru(i, h.replace(a, z)), (i, a))

    def test_tomaru(self):
        # 理由の無い「使わない」と、計画の行の欄が無い移った先では、作るときに止まる
        for i, x in (("kaigo07", dict(chu="")), ("kaigo29", dict(saki=next(j for j in self.D.page if not self.D.kisai.get(j))))):
            P = rg.Mae(self.D, i)
            P.rows = [{**P.rows[0], **x}]
            with self.assertRaises(SystemExit):
                P.tsukuru()


class TestTsukai(unittest.TestCase):
    """「使い方」のページ。画像は撮らずに、作った値で確認する。"""

    @classmethod
    def setUpClass(cls):
        cls.D, cls.H = rg.Data(), rt.Hyo()

    def kaku(self, s):
        f = tempfile.NamedTemporaryFile("w", suffix=".tsv", delete=False, encoding="utf-8")
        self.addCleanup(os.remove, f.name)
        with f:
            f.write(s)
        return f.name

    def test_hyo(self):
        # 節は9つと後半。どの節にも、PC とスマホの画像がある。形の違う表は止まる
        self.assertEqual(list(self.H.setsu), [*"123456789", rt.ATO])
        self.assertEqual(set(self.H.kumi), set("123456789"))
        with open(rt.HYO, encoding="utf-8") as f:
            t = f.read()
        for a, z in (("01-kensaku-sp", "01-kensaku-pc"), ("gyo\t2\t03-kekka\t2", "gyo\t2\t03-kekka\t4"), ("gazo\t9\t16-id-sp\t\t390", "gazo\t9\t16-id-sp\t\t1280")):
            self.assertIn(a, t)
            with self.assertRaises(SystemExit):
                rt.Hyo(self.kaku(t.replace(a, z)))

    def test_page(self):
        ichi = {g: dict(file=f"tsukai/{g}.png", w=700 if g.endswith("pc") else 390, h=300, bytes=1,
                        shirushi=[dict(n=r["n"], x=10 * k, y=10) for k, r in enumerate(self.H.gyo_of(g[:-3]), 1)]) for g in self.H.gazo}
        h = rt.Tsukai(self.D, self.H, ichi).tsukuru()
        y = rk.Yomu(h)
        self.assertEqual([i for i in y.ran], [f"t-{n}" for n in range(1, 10)] + ["s-note"])
        self.assertEqual([g["alt"] for g in y.gazo], [r["naiyo"] for r in self.H.gazo.values()])
        self.assertEqual(h.count('class="ln-tm"'), 2 * sum(bool(r["n"]) for r in self.H.gyo))
        # PC の画像は、どれも、たたむ形の中に入れ、スマホの画像は、外に置く。初めは閉じておく
        self.assertEqual(h.count(f'<details class="ln-more rg-pcg">{rg.Buhin(self.D).maru("rg-pc-gazo")}<figure class="ln-tg">'), len(self.H.gazo) // 2)
        for x in h.split('<details class="ln-more rg-pcg">')[1:]:
            pc, _, sp = x.partition("</details>")
            self.assertEqual((pc.count("-pc.png\" width"), pc.count("-sp.png"), sp.partition("</div></figure></div>")[0].count("-sp.png\" width")), (1, 0, 1))
        self.assertEqual(y.insatsu, 1)
        self.assertNotIn(f'href="{rg.TSUKAI}"', h)          # 自分のページでは、上の帯の字をリンクにしない
        self.assertIn(f'class="ln-babout" href="{rg.TSUKAI}"', rg.Ichiran(self.D).top())
        for x in ("{hani}", "{sakusei}", "{han}"):
            self.assertNotIn(x, h)

    def test_hani(self):
        # 会議録の範囲は、発言のあった会議の日で決める（発言が述べている、昔のできごとの日では決めない）
        a, z = rt.kaigi_hani(self.D)
        hi = collections.Counter(x["hi"] for v in self.D.keika.values() for x in v if x["hi"])
        self.assertLess(min(hi), a)
        self.assertLessEqual(a, z)
        self.assertRegex(a, r"^20\d\d-\d\d-\d\d$")


class TestThema(unittest.TestCase):
    """テーマのページ（docs/design.md 4節の「テーマのページ」。2027-01-02）。"""

    @classmethod
    def setUpClass(cls):
        cls.D = rg.Data()
        cls.i, = cls.D.thema
        cls.T = rgt.Thema(cls.D, cls.i)
        cls.h = cls.T.tsukuru()

    def miru(self, h):
        return rk.thema_mondai(self.D.K, self.D, self.i, h, rk.Yomu(h), {})

    def test_page(self):
        # 表のとおりのページは通る。事業・制度のページには入れない
        self.assertEqual(self.miru(self.h), [])
        self.assertNotIn(self.i, self.D.page)
        self.assertNotIn(self.i, rg.Ichiran(self.D).nashi_ids())

    def test_tomaru(self):
        # 文を1字変える、項目を入れ替える、時期の表の数を変える、議員の見出しを足す、欄を開いておく、組を1つ減らす、注を出す、ID を出す、どれでも検査が止まる
        h, T = self.h, self.T.T
        bun = next(x["bun"] for x in T.komoku)
        li = [x + "</li>" for x in h.partition('<ul class="rg-items">')[2].partition("</ul>")[0].split("</li>")][:2]
        g = h.partition(' id="n-m00001"')[2].partition('<ul class="rg-items">')[2].partition("</ul>")[0].split("</li>")
        chu = next(x["chu"] for x in T.deki.values() if x["chu"])
        kara = next(m.group(0) for m in rk.re.finditer(r"<td><a href=#n-m00001-k1>\d+</a></td>", h))
        self.assertEqual(len(li), 2)
        for a, z in ((f"<p>{rg.M(bun)}</p>", f"<p>{rg.M(bun + '。')}</p>"), (g[0] + "</li>" + g[1], g[1] + "</li>" + g[0]), (kara, kara.replace("</a>", "0</a>")),
                     ('<h3 class="rg-h3n">', '<h3 class="rg-h3n">ある 議員</h3><h3 class="rg-h3n">'), ('<details class="rg-toji">', '<details class="rg-toji" open>'),
                     ('<div class="rg-kumi">', "<div>"), ('<section class="ln-sec', f"<p>{rg.M(chu)}</p><section class=\"ln-sec"), ('<section class="ln-sec', "<p>m00001</p><section class=\"ln-sec")):
            self.assertIn(a, h)
            self.assertTrue(self.miru(h.replace(a, z, 1)), a[:40])

    def test_nengetsu(self):
        # 年月の入った言葉は、文に年月を書かず、表の区切りの日から入れる
        K = self.D.K
        for k, t in K.rg.items():
            self.assertFalse(k.startswith("rg-th-") and rk.re.search(r"(?:令和|平成)", t), k)
        self.assertEqual((rgt.mae_tsuki("2020-07-11"), rgt.mae_tsuki("2021-01-05")), ("2020-06", "2020-12"))
        self.assertIn(K.B("rg-th-mae", a="令和2年6月"), self.h)

    def test_jiki(self):
        # 年度の中を分ける日の、前の日とその日。時期は、全体の要約の表の字と同じ
        self.assertEqual([self.T.jiki(d) for d in ("2024-07-01", "2024-07-02", "2025-03-31")], ["令和6年度（6月まで）", "令和6年度（7月から）", "令和6年度（7月から）"])

    def test_sosa(self):
        # 「すべて開く」は、名前のあるたたみが2つ以上の論点のグループだけ。要約と残りは「すべて開く」で開かない部品（rg-mae）
        for m in self.T.T.midashi:
            h = self.h.partition(f'<details class="rg-naka" id="n-{m["id"]}">')[2].partition('<div class="rg-owari rg-owari-ronten">')[0]
            self.assertEqual(h.count('class="rg-zen" hidden'), 2 * (h.count("rg-tatami") > 1), m["id"])
            self.assertEqual(h.count("rg-maru"), h.count('class="ln-keika-mae rg-mae"'))

    def test_iriguchi(self):
        # 入口は、トップページの欄。検索のデータには、終わりに入れる。事業・制度のページからのリンクは置かない
        I = rg.Ichiran(self.D)
        self.assertIn(f'<a href="{self.i}.html">', I.top().partition('id="s-thema"')[2].partition("</section>")[0])
        self.assertNotIn(self.i, rg.Page(self.D, "r00218").tsukuru())


if __name__ == "__main__":
    unittest.main()
