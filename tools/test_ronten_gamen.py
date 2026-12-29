"""tools/ronten_gamen.py と tools/ronten_gamen_kensa.py のテスト（docs/design.md 4節の「新しい版の論点ノートの画面」。2026-12-30）。"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import build_note as bn  # noqa: E402
import ronten_gamen as rg  # noqa: E402
import ronten_gamen_kensa as rk  # noqa: E402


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
        with open(rk.TOOL, encoding="utf-8") as f:
            src = f.read()
        self.assertEqual(rk.kotoba_kensa(K, src), [])
        t = K.rg["rg-kazu-chui"]
        self.assertIn(f"ツールの中に、表の字「{t}」が書かれている", rk.kotoba_kensa(K, src + f'\nX = "{t}"\n'))
        K.rg["rg-amari"] = "あまりの行"
        self.assertEqual(rk.kotoba_kensa(K, src), ["新しい版の画面の言葉の行「rg-amari」を、ツールが引いていない"])

    def test_yomu(self):
        y = rk.Yomu('<p id="a">画面の文<span data-d>データの字</span></p><blockquote><span data-q="k:1">引<span hidden>\n</span>用</span></blockquote>'
                    '<details><blockquote><span data-q="k:1">の続き</span></blockquote></details><a href="#a">先</a><img src="http://x/a.png">')
        self.assertEqual((y.q, y.data, y.ids, y.href, y.yomikomi), ({"k:1": "引\n用の続き"}, ["データの字"], ["a"], ["#a"], ["http://x/a.png"]))
        self.assertEqual(y.bun, ["画面の文", "先"])
        with self.assertRaises(ValueError):
            rk.Yomu("<p><b>あ</p>")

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


if __name__ == "__main__":
    unittest.main()
