"""tools/ichi.py（テーマの論点と分野の対応の表と、読み手に渡す材料。SCHEMA.md 7.17）の検査。"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import ichi  # noqa: E402
import inputs  # noqa: E402
import jiko  # noqa: E402

BJUN = {"①": 0, "④": 3, "㉚": 29, "㉜": 31, "㉞": 33}
KIHON = {"①(1)", "①(2)", "①(3)", "④(3)", "㉚(2)", "㉜(1)", "㉞(1)"}


def taba(*jss):
    return dict(kyotsu="k", ban={}, taba=[dict(n=i, jiko=list(js), sha256="") for i, js in enumerate(jss, 1)])


def gyo(j, oku, mayoi="", riyu=""):
    return dict(jiko=j, oku=oku, mayoi=mayoi, riyu=riyu)


class TestWakeru(unittest.TestCase):
    def test_wakeru(self):
        ids = [f"x{i}" for i in range(423)]
        ts = ichi.wakeru(ids)
        self.assertEqual(len(ts), 8)
        self.assertEqual([len(t) for t in ts], [53] * 7 + [52])
        self.assertEqual(sum(ts, []), ids)                  # 表の順のまま

    def test_oku(self):
        self.assertEqual(ichi.oku_bunya("①(3)"), "①")
        self.assertEqual(ichi.oku_bunya("㉜"), "㉜")
        self.assertIsNone(ichi.oku_bunya("①（3）"))         # 全角の括弧は形が違う
        self.assertIsNone(ichi.oku_bunya("1(3)"))


class TestYomi(unittest.TestCase):
    def test_make_rows(self):
        t = taba(["p1", "p2", "p3"])
        yomi = {("a", 1): [gyo("p1", "㉜(1)"), gyo("p1", "④(3)"), gyo("p2", "①(3)", "1", "①(2)か"), gyo("p3", "", "", "無い")],
                ("b", 1): [gyo("p1", "④(3)"), gyo("p1", "㉜(1)"), gyo("p2", "①"), gyo("p3", "", "", "分野に無い")]}
        rows = ichi.make_rows(t, yomi, ["p1", "p2", "p3"], BJUN)
        self.assertEqual([(r["jiko"], r["oku"], r["yomi"]) for r in rows],
                         [("p1", "④(3)", "一致"), ("p1", "㉜(1)", "一致"),
                          ("p2", "①", "1回だけ"), ("p2", "①(3)", "1回だけ"),    # 分野だけと基本施策は別の置く先
                          ("p3", "", "一致")])
        self.assertEqual(rows[3]["chu"], "a；迷い：a")
        self.assertEqual(rows[4]["riyu"], "a：無い／b：分野に無い")
        self.assertEqual(rows[0]["riyu"], "")

    def test_yomi_naoshi(self):
        # 同じ論点を後の束で読み直したときは、番号の大きい束の読み取りを使う
        t = taba(["p1"], ["p1"])
        yomi = {("a", 1): [gyo("p1", "①(1)")], ("b", 1): [gyo("p1", "①(1)")],
                ("a", 2): [gyo("p1", "①(2)")], ("b", 2): [gyo("p1", "①(2)")]}
        rows = ichi.make_rows(t, yomi, ["p1"], BJUN)
        self.assertEqual([(r["oku"], r["yomi"]) for r in rows], [("①(2)", "一致")])

    def test_check_yomi(self):
        t = taba(["p1", "p2"])
        ok = {("a", 1): [gyo("p1", "①(3)"), gyo("p2", "", "", "無い")], ("b", 1): [gyo("p1", "①"), gyo("p2", "㉞(1)")]}
        self.assertEqual(ichi.check_yomi(t, ok, set(BJUN), KIHON), [])
        bad = {("a", 1): [gyo("p1", "①(3)"), gyo("p1", "①(1)"), gyo("p2", ""), gyo("p9", "①")],
               ("b", 1): [gyo("p1", "①(9)"), gyo("p2", "", "1", ""), gyo("p2", "㉜(1)")]}
        p = ichi.check_yomi(t, bad, set(BJUN), KIHON)
        self.assertIn("a-1.tsv 4 行目：置かない行に理由が無い（p2）", p)
        self.assertIn("a-1.tsv 5 行目：束に無い論点（p9）", p)
        self.assertIn("読み手 a の束 1：論点 p1 に、同じ分野が2回ある", p)
        self.assertIn("b-1.tsv 2 行目：置く先が、入力の分野か基本施策に無い（①(9)）", p)
        self.assertIn("b-1.tsv 3 行目：迷いの印の行に理由が無い", p)
        self.assertIn("読み手 b の束 1：論点 p2 に、置かない行と置く行が両方ある", p)
        p = ichi.check_yomi(t, {("a", 1): ok[("a", 1)]}, set(BJUN), KIHON)
        self.assertIn("読み手 b の束 1 の結果が無い", p)
        many = {("a", 1): [gyo("p1", "①"), gyo("p1", "④"), gyo("p1", "㉚"), gyo("p1", "㉜"), gyo("p2", "①")],
                ("b", 1): ok[("b", 1)]}
        self.assertIn("読み手 a の束 1：論点 p1 の分野が 3 を超える", ichi.check_yomi(t, many, set(BJUN), KIHON))


class TestZairyo(unittest.TestCase):
    def setUp(self):
        self.texts = {"p1": "一\n", "p2": "二\n", "p3": "三\n"}
        self.kyo = "共通"
        self.taba, self.zrows = ichi.taba_tsukuru(self.kyo, self.texts, ["p1", "p2", "p3"], {})

    def check(self, taba=None, zrows=None, texts=None, kyo=None, ids=("p1", "p2", "p3")):
        return ichi.check_zairyo(taba or self.taba, zrows or self.zrows, kyo or self.kyo, texts or self.texts, list(ids))

    def test_ok(self):
        self.assertEqual(self.check(), [])
        self.assertEqual(len(self.taba["taba"]), ichi.TABA_KAZU)

    def test_kawatta(self):
        texts = dict(self.texts, p2="二の2\n")
        p = self.check(texts=texts)
        self.assertTrue(any("論点 p2：読み手に渡した材料が" in m for m in p))
        self.assertIn("共通の材料が、lock の版で作り直した共通の材料と違う（読み直しが要る）", self.check(kyo="別"))

    def test_taisho(self):
        self.assertIn("対象の論点 p4 が、taba.json に無い", self.check(ids=("p1", "p2", "p3", "p4")))
        p = self.check(ids=("p1", "p2"))
        self.assertIn("taba.json の論点 p3 が、いまの対象の論点に無い", p)

    def test_onaji_zairyo(self):
        # 材料の変わっていない論点を、後の束でもう一度読ませた
        t = dict(self.taba, taba=self.taba["taba"] + [dict(n=9, jiko=["p1"], sha256=ichi.sha256_of("一\n\n"))])
        z = self.zrows + [dict(taba="9", jiko="p1", sha256=ichi.sha256_of("一\n"))]
        p = self.check(taba=t, zrows=z)
        self.assertTrue(any("同じ材料を2回読ませた" in m for m in p))

    def test_kiroku(self):
        p = self.check(zrows=self.zrows[:-1])
        self.assertTrue(any("zairyo.tsv に、束" in m for m in p))

    def test_shiji(self):
        with tempfile.TemporaryDirectory() as d:
            fs = ichi.shiji_kaku(d, self.kyo, self.texts, self.taba)
            shiji = [f for f in fs if os.path.basename(f).startswith("shiji-")]
            self.assertEqual(len(shiji), 2 * len(self.taba["taba"]))
            with open(os.path.join(d, "shiji-1-a.md"), encoding="utf-8") as f:
                t = f.read()
            self.assertIn(f"{ichi.DIR}/a-1.tsv", t)               # 書き出す先
            self.assertIn(f"{ichi.DIR}/b-1.tsv", t)               # 開かないファイルとして名指しする
            self.assertIn(f"{d}/tmp-b/", t)
            self.assertNotIn("{", t)


class TestReal(unittest.TestCase):
    """lock の版の入力と、いまの表で材料を作る。"""

    @classmethod
    def setUpClass(cls):
        cls.inp = inputs.Inputs()
        cls.rows = jiko.read()
        cls.kyo, cls.texts, cls.ids = ichi.zairyo(cls.inp, cls.rows)

    def test_taisho(self):
        want = [r["id"] for r in self.rows if any(t in ichi.THEMES for t in jiko.themes_of(r))]
        self.assertEqual(self.ids, want)
        self.assertEqual(set(self.texts), set(want))
        for j in self.ids:
            self.assertTrue(self.texts[j].startswith(f"## {j} "))

    def test_kyotsu(self):
        self.assertIn("①(3) 幼児教育・保育の充実（主な取組：", self.kyo)
        self.assertIn("- 関連する個別計画：", self.kyo)
        self.assertNotIn("node:sogo6/", self.kyo)

    def test_onaji(self):
        # 同じ表と入力なら、同じ字になる
        kyo, texts, ids = ichi.zairyo(self.inp, self.rows)
        self.assertEqual((kyo, texts, ids), (self.kyo, self.texts, self.ids))

    def test_kiroku(self):
        # taio/yomi-ichi/ の記録があれば、作り直した材料と合う
        if not os.path.exists(ichi.TABA_PATH):
            self.skipTest("taba.json が無い")
        self.assertEqual(ichi.check_zairyo(ichi.read_taba(), ichi.read_zairyo(), self.kyo, self.texts, self.ids), [])


if __name__ == "__main__":
    unittest.main()
