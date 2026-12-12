"""計画の読み取りの続きの準備（tools/kisai_junbi.py。SCHEMA.md 7.13 の「計画の読み取りの続きの準備」）。"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import inputs  # noqa: E402
import kisai_junbi as kj  # noqa: E402


def block(src, no):
    return {"type": "programs", "source": src, "groups": [{"no": no}]}


class TestKimari(unittest.TestCase):
    def test_sogo_pages(self):
        # 分野ごとの見開き：ファイルの最初の分野は source の始めの1つ前から、次の分野は前の分野の終わりの次から
        plan = {"tabs": [{"blocks": [block("honpen-03 p.5-6", "①"), block("honpen-03 p.8-9", "②"),
                                     block("honpen-03 p.11", "③"), block("honpen-04 p.2", "⑨"),
                                     {"type": "programs", "source": "honpen-03 p.2-3", "groups": [{"no": "柱1"}, {"no": "柱2"}]}]}]}
        m = kj.sogo_pages(plan)
        self.assertEqual([p for (f, p), no in sorted(m.items()) if f == "honpen-03"], [4, 5, 6, 7, 8, 9, 10, 11])
        self.assertEqual(m[("honpen-03", 7)], "②")
        self.assertEqual(m[("honpen-04", 1)], "⑨")
        self.assertNotIn(("honpen-03", 2), m)          # 分野が2つ以上のブロック（体系の見開き）は使わない

    def test_page_key(self):
        # 印刷のページ番号の行と空白の違いは、同じページとみる
        self.assertEqual(kj.page_key("１２\n本文 の字\n"), kj.page_key("本文の字\n10\n"))
        self.assertNotEqual(kj.page_key("通園区域"), kj.page_key("通園圏域"))

    def test_no_theme(self):
        self.assertEqual(kj.no_theme("①"), "hoiku")
        self.assertEqual(kj.no_theme("⑳"), "b20")
        self.assertEqual(kj.no_theme("㉑"), "b21")
        self.assertEqual(kj.no_theme("㉜"), "kokyo")
        self.assertEqual(kj.theme_bunya2("kokyo"), "32")
        self.assertEqual(kj.theme_bunya2("b24"), "24")


class TestReal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.inp = inputs.Inputs()
            cls.rows = kj.make_rows(cls.inp)
        except inputs.InputError as e:
            raise unittest.SkipTest(str(e))

    def test_kazu(self):
        # 2026-12-12 の数（SCHEMA.md 7.13）
        n = {}
        for r in self.rows:
            x = n.setdefault(r["keikaku"], [0, set(), set()])
            x[0] += 1
            x[1].add(r["shiryo"])
            x[2].add(r["taba"])
        self.assertEqual({k: (v[0], len(v[1]), len(v[2])) for k, v in n.items()},
                         {"sogo6": (72, 72, 34), "toshimaster": (351, 117, 6), "youho": (50, 50, 1),
                          "senryaku2": (133, 14, 27)})

    def test_toshimaster(self):
        ths = {r["theme"] for r in self.rows if r["keikaku"] == "toshimaster"}
        self.assertEqual(ths, {"b24", "b25", "b26"})
        self.assertTrue(all(r["moto"] == kj.KAKI for r in self.rows if r["keikaku"] in ("sogo6", "toshimaster")))

    def test_taba(self):
        # 束は、使った番号の次から振り、字の数とページの数の上限を超えない
        used = kj.taba_used()
        by = {}
        for r in self.rows:
            by.setdefault(r["taba"], []).append(r)
        for tb, rs in by.items():
            b2, nn = tb.split("-")
            self.assertGreater(int(nn), used.get(b2, -1))
            self.assertLessEqual(len(rs), kj.PAGE_MAX)
            self.assertTrue(sum(int(r["ji"]) for r in rs) <= kj.JI_MAX or len(rs) == 1)
            self.assertEqual(len({(r["keikaku"], r["theme"]) for r in rs}), 1)

    def test_jisshi(self):
        n, _ = kj.jisshi_hikaku(self.inp)
        self.assertEqual((n["pages"], n["danraku"], n["事業"], n["事業の続き"], n["年度と事業費"], n["見出し"], n["そのほか"]),
                         (18, 240, 114, 6, 108, 10, 2))


if __name__ == "__main__":
    unittest.main()
