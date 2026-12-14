"""tools/kisai_shihyo.py と tools/shihyo_taba.py のテスト（SCHEMA.md 7.22。指標の表の段落の記述と、計画ライブラリの指標と表の対応。
2026-12-14）。"""
import io
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import inputs  # noqa: E402
import kisai_shihyo as ksh  # noqa: E402
import shihyo_taba as st  # noqa: E402


class TestKimari(unittest.TestCase):
    """出す決まりの小さな部品。"""

    def test_gyo_awase(self):
        # 2人の扱いが分かれた行は、nokosu を含む組は nokosu、kuzure と nozoku の組は kuzure
        self.assertEqual(ksh.gyo_awase("nozoku", "nozoku"), "nozoku")
        self.assertEqual(ksh.gyo_awase("kuzure", "nokosu"), "nokosu")
        self.assertEqual(ksh.gyo_awase("nozoku", "nokosu"), "nokosu")
        self.assertEqual(ksh.gyo_awase("kuzure", "nozoku"), "kuzure")
        self.assertEqual(ksh.gyo_awase("nozoku", "kuzure"), "kuzure")

    def test_deru(self):
        # 2人とも dasu か zu のときだけ出す
        self.assertTrue(ksh.deru("dasu", "zu"))
        self.assertFalse(ksh.deru("dasu", "fumei"))
        self.assertFalse(ksh.deru("dasanai", "dasu"))

    def test_page_no(self):
        # ページの番号だけの行（「- 4 -」の形）。項目の番号の行（「（１）」）には当てない
        self.assertTrue(ksh.RE_PAGE_NO.match("- 4 -"))
        self.assertTrue(ksh.RE_PAGE_NO.match("－ １２ －"))
        self.assertFalse(ksh.RE_PAGE_NO.match("（１）"))
        self.assertFalse(ksh.RE_PAGE_NO.match("4"))

    def test_nums(self):
        self.assertEqual(ksh.nums("79,527千円 ９５％ 2.5"), {"79527", "95", "2.5"})
        self.assertEqual(ksh.suji2("1人 12人 3.5 10.0"), {"12", "3.5", "10.0"})

    def test_hyo_musubu(self):
        rows = [["①日野町営バス利用者数", "60,000人", "70,000人"], ["②行政負担額", "79,527千円", "80,000千円"],
                ["合計", "", ""]]
        # 行の名前が nozoku の行の字にある行と、数値の字（数字が2つ以上）がある行だけ
        self.assertEqual(ksh.hyo_musubu(rows, ["②行政負担額 79527 千円"]), [2])
        self.assertEqual(ksh.hyo_musubu(rows, ["① 日野町営バス 利用者数"]), [1])
        # 結べた行が無いときは全部の行
        self.assertEqual(ksh.hyo_musubu(rows, ["別の字"]), [1, 2, 3])
        self.assertEqual(ksh.hyo_musubu(rows, []), [1, 2, 3])

    def test_kumi_kimari(self):
        # 表の候補のある記述は束07〜09、残りは束06 にあれば束06、無ければ束01〜05（束01 は a2-01）
        ids = {"a-07.json": ["x"], "a-08.json": [], "a-09.json": ["y"], "a-06.json": ["x", "z"],
               "a2-01.json": ["w"], "a-02.json": ["z", "v"], "a-03.json": [], "a-04.json": [], "a-05.json": ["y"]}
        k = ksh.kumi_kimari(ids)
        self.assertEqual(k, {"x": ("a-07.json", "b-07.json"), "y": ("a-09.json", "b-09.json"), "z": ("a-06.json", "b-06.json"),
                             "w": ("a2-01.json", "b2-01.json"), "v": ("a-02.json", "b-02.json")})
        with self.assertRaises(ksh.ShihyoError):
            ksh.kumi_kimari(dict(ids, **{"a-03.json": ["v"]}))


class TestTaio(unittest.TestCase):
    """リポジトリの中の読みから作り直した表と、出すもの（2026-12-14 の数）。"""

    @classmethod
    def setUpClass(cls):
        cls.inp = inputs.Inputs()
        cls.kij = [x for x in st.kijutsu_hyo(cls.inp) if x["hyo"]]

    def test_kensa(self):
        out = io.StringIO()
        self.assertEqual(ksh.kensa(self.inp, out=out), 0, out.getvalue())
        self.assertIn("記述 63（束の字が入力の lock の版と違う記述 0）", out.getvalue())
        self.assertEqual([len(ksh._tsv(ksh.PATH[k], ksh.RETSU[k])) for k in ("shihyo", "hyo", "gyo")], [368, 57, 907])

    def test_kazu(self):
        # 記述 88 の数（SCHEMA.md 7.22 の 2026-12-14 の数）
        ds = [ksh.dasu(self.inp, x) for x in self.kij]
        self.assertEqual(len(ds), 88)
        self.assertTrue(all(d is not None for d in ds))
        self.assertEqual(sum(len(d["kpi"]) + len(d["targets"]) for d in ds), 93)
        self.assertEqual(sum(len(d["hyo"]) for d in ds), 32)
        self.assertEqual(sum(1 for d in ds for t in d["hyo"] if t.get("kind") == "sou"), 3)
        self.assertEqual(sum(len(d["gyo"]) for d in ds), 470)
        self.assertEqual(sum(d["link"] for d in ds), 26)
        self.assertEqual(sum(len(d["kasanari"]) for d in ds), 38)

    def test_shogo(self):
        # 引用に出す行は、段落の字に、段落ごとに、その順にある
        for x in self.kij:
            self.assertTrue(ksh.shogo_ok(self.inp, x, ksh.dasu(self.inp, x)), x["source"] + "#" + x["hani"])

    def by(self, kid):
        s, h = kid.split("#")
        return ksh.dasu(self.inp, next(x for x in self.kij if (x["source"], x["hani"]) == (s, h)))

    def test_jyutaku_choju(self):
        # 町営住宅長寿命化計画22ページ：図や表の所（zu）の指標を出し、ページを示す文は出さない
        d = self.by("pt:jyutaku-choju/honpen/22#1")
        self.assertEqual([it["label"] for it in d["targets"]], ["町営住宅入居率(第6次日野町総合計画の指標)"])
        self.assertEqual((d["hyo"], d["link"], d["kakunin"]), ([], False, "nashi"))
        self.assertEqual(d["gyo"][-2:], ["住宅関連の", "指標"])

    def test_koutsu46(self):
        # 地域公共交通計画46ページの運行経費の記述：表の形のブロックの、行政負担額の行だけ。指標は表と重なるので出さない
        d = self.by("pt:koutsu/honpen/46#15-21")
        self.assertEqual((d["gyo"], d["link"], d["kpi"], d["targets"]), ([], False, [], []))
        self.assertEqual(len(d["hyo"]), 1)
        self.assertTrue(d["hyo"][0]["ichibu"])
        self.assertEqual([r[0] for r in d["hyo"][0]["rows"]], ["②行政負担額（日八線・町営バス・ＡＩ・デマンドタクシー）"])

    def test_sou(self):
        # 資料の表の層のファイルがあるページは、層の表を先に出す（緑の基本計画73ページ）
        d = self.by("pt:midori/honpen/73#13-15")
        self.assertEqual([(t.get("kind"), t["key"][3]) for t in d["hyo"]], [("sou", 2)])
        self.assertTrue(d["hyo"][0]["icchi"])

    def test_kawatta(self):
        # 束の字が入力の版で変わった記述（kumi.tsv の sha が違う）は、引用だけ（dasu が None）
        x = next(x for x in self.kij if x["source"] == "pt:jyutaku-choju/honpen/22")
        c = ksh._hyo_cache()
        km = c[1][(x["source"], x["hani"])]
        mae = dict(km)
        try:
            km["sha_gyo"] = "0" * 16
            ksh._CACHE.pop(("dasu", id(self.inp), x["source"], x["hani"]), None)
            self.assertIsNone(ksh.dasu(self.inp, x))
        finally:
            km.update(mae)
            ksh._CACHE.pop(("dasu", id(self.inp), x["source"], x["hani"]), None)


class TestTaba(unittest.TestCase):
    """束（tools/shihyo_taba.py）。"""

    def test_taba1(self):
        inp = inputs.Inputs()
        t = st.taba1(inp, "pt:koutsu/honpen/46", "15-21", ["b25-06"])
        self.assertEqual(t["kijutsu"]["id"], "pt:koutsu/honpen/46#15-21")
        self.assertEqual([h["n"] for h in t["hyo"]], [1])
        self.assertTrue(t["hyo"][0]["daseru"])
        self.assertTrue(all(not k.startswith("_") for s in t["shihyo"] for k in s))
        # 表の候補を持たない形の束（4つめの直しの前）は、表の候補を空とみて sha を作る
        self.assertEqual(st.taba_sha(dict(t, hyo=[]))[1], st.taba_sha({k: v for k, v in t.items() if k != "hyo"})[1])


if __name__ == "__main__":
    unittest.main()
