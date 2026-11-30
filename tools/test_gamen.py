"""論点ノートの画面のツール（tools/gamen*.py。docs/design.md 4節の「論点ノートの画面」）のテスト。"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import build_gamen as bg  # noqa: E402
import build_suji as bs  # noqa: E402
import gamen  # noqa: E402
import gamen_kensa as gk  # noqa: E402
import gamen_yoten as gy  # noqa: E402


class TestKatachi(unittest.TestCase):
    def test_rei(self):
        # docs/gamen-yoten.tsv の例（rei）は、どれもその形に当たる
        self.assertEqual(gy.kt().mondai(), [])

    def test_kijun(self):
        k = gy.kt().kijun
        for x in ("max-bun", "max-ji", "min-ji", "muki-ato-min", "iinaoshi-nagasa", "tadaima-nagasa", "jaku-df", "sub-max"):
            self.assertIn(x, k)

    def test_katachi(self):
        R = gy.kt().re
        self.assertTrue(R["uke"].search("まちづくりの観点からということでご質問を頂きました。"))
        self.assertTrue(R["tou"].search("この点について、町の考えを伺います。"))
        self.assertTrue(R["muki"].search("引き続き検討してまいります。"))
        self.assertFalse(R["muki"].search("令和3年3月に22名のメンバーで活動を開始いたしました。"))
        self.assertTrue(R["kazu-bun"].search("令和３年３月に22名のメンバーで活動を開始いたしました。"))
        self.assertFalse(R["kazu-bun"].search("１点目の質問です。"))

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


if __name__ == "__main__":
    unittest.main()
