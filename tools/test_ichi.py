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
        many = {("a", 1): [gyo("p1", "①"), gyo("p1", "④"), gyo("p1", "㉚"), gyo("p1", "㉞"), gyo("p2", "①")],
                ("b", 1): ok[("b", 1)]}
        self.assertIn("読み手 a の束 1：論点 p1 の分野が 3 を超える（㉜を含まない）", ichi.check_yomi(t, many, set(BJUN), KIHON))
        # ㉜を含む論点は、4つ以上の分野でもよい（SKILL.md 4.12 の P5 の、複数の施設をまとめた論点。2026-11-30）
        shisetsu = {("a", 1): [gyo("p1", "①"), gyo("p1", "④(3)"), gyo("p1", "㉚"), gyo("p1", "㉞"), gyo("p1", "㉜"), gyo("p2", "①")],
                    ("b", 1): ok[("b", 1)]}
        self.assertEqual(ichi.check_yomi(t, shisetsu, set(BJUN), KIHON), [])


class TestNaoshi(unittest.TestCase):
    def test_naoshi(self):
        # 決まりを改めて読み直す束（riyu のある束）は、同じ材料でも止めない。riyu の無い束は止まる（SCHEMA.md 7.17。2026-11-30）
        texts = {"p1": "## p1 a\n", "p2": "## p2 b\n"}
        t0 = dict(kyotsu=ichi.sha256_of("k"), ban={}, taba=[dict(n=1, jiko=["p1", "p2"], sha256=ichi.sha256_of(ichi.taba_ji(texts, ["p1", "p2"])))])
        z0 = [dict(taba="1", jiko=j, sha256=ichi.sha256_of(texts[j])) for j in ("p1", "p2")]
        t, z = ichi.naoshi_tasu(t0, z0, texts, ["p2"], "P7 の改定")
        self.assertEqual((t["taba"][-1]["n"], t["taba"][-1]["jiko"], t["taba"][-1]["riyu"]), (2, ["p2"], "P7 の改定"))
        self.assertEqual(ichi.check_zairyo(t, z, "k", texts, ["p1", "p2"]), [])
        self.assertEqual(ichi.tsukau(t)["p2"], 2)
        t["taba"][-1]["riyu"] = ""
        self.assertIn("束 1 の論点 p2：後の束 2 で読み直したが、材料は作り直した材料と同じ（同じ材料を2回読ませた）",
                      ichi.check_zairyo(t, z, "k", texts, ["p1", "p2"]))
        with self.assertRaises(ichi.IchiError):
            ichi.naoshi_tasu(t0, z0, texts, ["p9"], "x")
        with self.assertRaises(ichi.IchiError):
            ichi.naoshi_tasu(t0, z0, texts, ["p1"], "")

    def test_naoshi_shinki(self):
        # 対象に新しく入った論点（どの束にも無い論点）は、読み直しの束に入れてよい。材料が変わった論点と同じ束にしてよい（2026-12-13）
        texts = {"p1": "## p1 a\n", "p2": "## p2 b\n", "p3": "## p3 c\n"}
        t0 = dict(kyotsu=ichi.sha256_of("k"), ban={}, taba=[dict(n=1, jiko=["p1", "p2"], sha256=ichi.sha256_of(ichi.taba_ji(texts, ["p1", "p2"])))])
        z0 = [dict(taba="1", jiko=j, sha256=ichi.sha256_of(texts[j])) for j in ("p1", "p2")]
        self.assertIn("対象の論点 p3 が、taba.json に無い", ichi.check_zairyo(t0, z0, "k", texts, ["p1", "p2", "p3"]))
        self.assertEqual(ichi.check_zairyo(t0, z0, "k", texts, ["p1", "p2", "p3"], {"p3"}), [])
        t, z = ichi.naoshi_tasu(t0, z0, texts, ["p3"], "論点を足した")
        self.assertEqual(ichi.check_zairyo(t, z, "k", texts, ["p1", "p2", "p3"]), [])
        texts2 = dict(texts, p2="## p2 B\n")
        t, z = ichi.naoshi_tasu(t0, z0, texts2, ["p2", "p3"], "論点を足し、材料が変わった")
        self.assertEqual(ichi.check_zairyo(t, z, "k", texts2, ["p1", "p2", "p3"]), [])
        with self.assertRaises(ichi.IchiError):
            ichi.naoshi_tasu(t0, z0, texts2, ["p1", "p2", "p3"], "材料が変わった論点に、ほかの読み直しの論点をまぜる")

    def test_naoshi_kawatta(self):
        # 材料が変わった論点を読み直しの束にする（SCHEMA.md 7.17。2026-11-30）
        mae = {"p1": "## p1 a\n", "p2": "## p2 b\n", "p3": "## p3 c\n"}
        t0 = dict(kyotsu=ichi.sha256_of("k"), ban={}, taba=[dict(n=1, jiko=["p1", "p2", "p3"], sha256=ichi.sha256_of(ichi.taba_ji(mae, ["p1", "p2", "p3"])))])
        z0 = [dict(taba="1", jiko=j, sha256=ichi.sha256_of(mae[j])) for j in ("p1", "p2", "p3")]
        texts = dict(mae, p2="## p2 b\n- 計画の章立ての見出し：x\n", p3="## p3 c\n- 計画の章立ての見出し：y\n")
        ids = ["p1", "p2", "p3"]
        self.assertEqual(ichi.kawatta(t0, z0, texts), ["p2", "p3"])
        p = ichi.check_zairyo(t0, z0, "k", texts, ids)
        self.assertIn("束 1 の論点 p2：読み手に渡した材料が、lock の版で作り直した材料と違う（読み直しが要る）", p)
        # 読み直す論点の分だけは、束を足す前の検査で数えない。ほかの論点の違いは数える
        self.assertEqual(ichi.check_zairyo(t0, z0, "k", texts, ids, {"p2", "p3"}), [])
        self.assertTrue(any("論点 p3：読み手に渡した材料" in m for m in ichi.check_zairyo(t0, z0, "k", texts, ids, {"p2"})))
        t, z = ichi.naoshi_tasu(t0, z0, texts, ["p2", "p3"], "章立てを入れた")
        self.assertEqual(z[:3], z0)                                      # 前の束の行は書き換えない
        self.assertEqual(z[3:], [dict(taba="2", jiko=j, sha256=ichi.sha256_of(texts[j])) for j in ("p2", "p3")])
        self.assertEqual(ichi.check_zairyo(t, z, "k", texts, ids), [])   # 足したあとは、検査の1が通る
        self.assertEqual(ichi.kawatta(t, z, texts), [])
        # 材料が変わった論点の一部だけ、材料の変わっていない論点をまぜる、は止まる
        for js in (["p2"], ["p1", "p2", "p3"]):
            with self.assertRaises(ichi.IchiError):
                ichi.naoshi_tasu(t0, z0, texts, js, "x")
        # 読み直しの束に入っていない論点は、いままでどおり止まる
        t2, z2 = ichi.naoshi_tasu(t0, z0, mae, ["p1"], "決まりの改定")
        self.assertTrue(any("論点 p2：読み手に渡した材料" in m for m in ichi.check_zairyo(t2, z2, "k", texts, ids)))
        # 作り直した材料が、前の束の材料の記録と同じなら止まる
        z3 = z0 + [dict(taba="2", jiko="p2", sha256=ichi.sha256_of("別\n"))]
        t3 = dict(t0, taba=t0["taba"] + [dict(n=2, jiko=["p2"], sha256="", riyu="r")])
        with self.assertRaises(ichi.IchiError):
            ichi.naoshi_tasu(t3, z3, mae, ["p2"], "x")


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


class TestHyo(unittest.TestCase):
    """taio/ichi.tsv（読み取りの結果が入ってから。2026-11-29）。"""

    @classmethod
    def setUpClass(cls):
        if not os.path.exists(ichi.PATH):
            raise unittest.SkipTest("taio/ichi.tsv が無い")
        cls.rows = ichi.read()

    def test_katachi(self):
        # 表の行は、読み取りの結果から作り直した行と同じ（tools/ichi.py --kensa と同じ）。読み取りの結果の形の検査を通る
        self.assertEqual(ichi.main(["--kensa"]), 0)

    def test_kazu(self):
        # 2026-11-29 の読み取り（束8、読み手16）は、論点423、行656（一致544、1回だけ112）。2026-11-30 に P7 の改定で15の論点を
        # 束9 で読み直して、行629（一致539、1回だけ90）。置かない論点0。束10・11（公共施設の論点に章立てを入れた）のあとは
        # 行625（一致537）。束12（kokyo61・kokyo71）と束13（P5 の改定。施設類型の節の論点8）のあとは、行636（一致543、1回だけ93）
        rows = self.rows
        self.assertEqual(len({r["jiko"] for r in rows}), 445)   # 2026-12-13：対象に入った論点22（足した論点21と、theme に chiiki を足した b11-16）。前は 423
        self.assertEqual((len(rows), sum(r["yomi"] == ichi.ICCHI for r in rows)), (663, 565))   # 2026-12-13：束14〜16 のあと。足した論点の行が加わった。前は (636, 543)
        # 束13：複数の施設をまとめた論点は、施設が使われる分野の全部と㉜に置く（SKILL.md 4.12 の P5。2026-11-30）。保健・福祉施設は、
        # 2人とも高齢者福祉の分野（⑱）と㉜(1) に置いた
        k80 = [(r["oku"], r["yomi"]) for r in rows if r["jiko"] == "kokyo80"]
        self.assertIn(("⑱", ichi.ICCHI), k80)
        self.assertIn(("㉜(1)", ichi.ICCHI), k80)
        # 束9：計画そのものの章の論点は、主に扱う1つの分野だけ（SKILL.md 4.12 の P7）
        for j, b in (("hoiku91", "①"), ("kaigo84", "⑱"), ("kokyo103", "㉗")):
            self.assertEqual([(r["oku"], r["yomi"]) for r in rows if r["jiko"] == j], [(b, ichi.ICCHI)])
        self.assertEqual([r for r in rows if not r["oku"]], [])
        # 決まりの例（SKILL.md 4.12 の P3）：児童虐待への対応は、2人とも主な取組の基本施策（①(2)）に置いた
        k = {(r["jiko"], r["oku"]): r["yomi"] for r in rows}
        self.assertEqual(k.get(("hoiku59", "①(2)")), ichi.ICCHI)


class TestDashikata(unittest.TestCase):
    """field と分野の試作のページの、テーマの論点の置き方（docs/design.md 4節の field の8。2026-11-29）。"""

    @classmethod
    def setUpClass(cls):
        if not os.path.exists(ichi.PATH):
            raise unittest.SkipTest("taio/ichi.tsv が無い")
        import build_bunya as bb
        import build_mcp as bm
        cls.bb = bb
        cls.inp = inputs.Inputs()
        cls.m, p = bb.yomu(cls.inp)
        assert not p, p
        cls.notes = {th: (T, None) for th, T in list(bm.read_notes(cls.inp).items()) + list(bm.read_bunya_notes(cls.inp).items())}

    def test_subete(self):
        # 表の置き先の行は、どれも、その分野の応答に1回だけ出る。①⑱㉚㉜は ("ichi", 節) を返す
        bb = self.bb
        deta = []
        for fid in self.m["bunya"]:
            yonda, secs = bb.ronten_ichiran(self.m, fid, self.notes, {}, True)
            self.assertEqual(yonda == "ichi", fid in ("①", "⑱", "㉚", "㉜"), fid)
            for kind, mi, rs in secs:
                if kind == "ichi":
                    for _, _, xs in rs:
                        deta += [(r["id"], fid + (mi[0] if mi else ""), y) for r, y in xs]
        want = [(r["jiko"], r["oku"], r["yomi"]) for r in ichi.read()]
        self.assertEqual(sorted(deta), sorted(want))

    def test_issue_kawaranai(self):
        # まとまりの ID（issue の応答が使う midashi_gun）は、表があっても変わらない。ichi_dasu を付けない呼び出しは、前の形のまま
        bb = self.bb
        nashi = dict(self.m, ichi=None)
        self.assertEqual(bb.midashi_gun(self.inp, self.notes, self.m), bb.midashi_gun(self.inp, self.notes, nashi))
        for fid in self.m["bunya"]:
            self.assertEqual(bb.ronten_ichiran(self.m, fid, self.notes, {}), bb.ronten_ichiran(nashi, fid, self.notes, {}))
            self.assertNotIn("ichi", [k for k, _, _ in bb.ronten_ichiran(self.m, fid, self.notes, {})[1]])

    def test_theme_ronten(self):
        # 読んだ分野の「テーマごとの作業で作った論点」の節には、表でその分野に置いていない論点だけを残す
        bb = self.bb
        oki = {(r["jiko"], ichi.oku_bunya(r["oku"])) for r in ichi.read()}
        for fid in self.m["bunya"]:
            yonda, secs = bb.ronten_ichiran(self.m, fid, self.notes, {}, True)
            for kind, _, rs in secs:
                if kind == "theme":
                    self.assertEqual([r["id"] for r in rs if (r["id"], fid) in oki], [], fid)


if __name__ == "__main__":
    unittest.main()
