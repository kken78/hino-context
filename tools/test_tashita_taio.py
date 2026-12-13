"""tools/tashita_taio.py（足した論点の読み取りの材料。SCHEMA.md 7.10）のテスト。入力は読まない。"""
import tempfile
import unittest

import tashita_taio as tt


class FakeHonbun(tt.Honbun):
    """入力を読まずに、発言の並びだけを返す Honbun。"""

    def __init__(self, hs):
        self.hs = hs

    def hatsugen(self, question, n):
        return [f"# 一般質問 {question}"], self.hs


HS = [("q1", "議員", [(1, "前置き"), (2, "地区計画について問う")]),
      ("a1", "町長", [(1, "お答えします"), (2, "地区計画は"), (3, "ほかの話")]),
      ("q2", "議員", [(1, "次の問い")]),
      ("a2", "課長", [(1, "次の答え")])]


class TestGo(unittest.TestCase):
    def test_nozoku(self):
        self.assertEqual(tt.go_of("人権擁護活動の推進"), ["人権擁護活動"])
        self.assertEqual(tt.go_of("地区計画"), ["地区計画"])


class TestTaba(unittest.TestCase):
    def test_wake(self):
        size = {"a": 50, "b": 40, "c": 100, "d": 10}
        self.assertEqual(tt.taba_wake(["a", "b", "c", "d"], size, 80), [["a"], ["b"], ["c"], ["d"]])
        self.assertEqual(tt.taba_wake(["a", "d", "b"], size, 80), [["a", "d"], ["b"]])


class TestKouhoHon(unittest.TestCase):
    def test_gikai_no_hatsugen(self):
        """議員の発言の候補：その発言の全部と、答弁の候補の段落。次の議員の発言は出さない。"""
        t, shown = FakeHonbun(HS).kouho_hon("iq:x", "1", {("q1", 2), ("a1", 2)}, ["地区計画（b24-121）"])
        self.assertEqual(shown, {("q1", 1), ("q1", 2), ("a1", 1), ("a1", 2), ("a1", 3)})
        self.assertIn("＊[2] 地区計画について問う", t)
        self.assertIn("[1] 前置き", t)
        self.assertNotIn("次の問い", t)

    def test_toben_ni_kouho_ga_nai(self):
        """答弁に候補の段落が無いときは、答弁の発言の全部を出す。"""
        _, shown = FakeHonbun(HS).kouho_hon("iq:x", "1", {("q2", 1)}, ["x"])
        self.assertEqual(shown, {("q2", 1), ("a2", 1)})

    def test_toben_dake(self):
        """答弁の発言の候補：その発言の全部だけ。"""
        _, shown = FakeHonbun(HS).kouho_hon("iq:x", "1", {("a1", 3)}, ["x"])
        self.assertEqual(shown, {("a1", 1), ("a1", 2), ("a1", 3)})


if __name__ == "__main__":
    unittest.main()


class TestTorikomi(unittest.TestCase):
    """読み手の出力から行を作る（read_out・shudai_gyo）と、まだの論点の表の検査（check_mada）。入力は読まない。"""

    TABA = [dict(taba=0, theme="b24", jogen=80000, ronten=["b24-121"],
                 dai=[dict(question="iq:0000000001_20200101_0001", n="1", ronten=["b24-121"], kouho="sp:0000000001_20200101_0003/1-2,sp:0000000001_20200101_0004/1",
                           sha256="x")], ji=1, danraku=1, kouho=3)]
    JIKO = [dict(id="b24-04", name="市街化調整区域の地区計画制度", theme="b24"),
            dict(id="b24-121", name="地区計画", theme="b24")]

    def kaku(self, d, rows):
        import os
        for y in tt.YOMITE:
            for k, cols in tt.OUT_COLS.items():
                with open(os.path.join(d, f"{y}-0-{k}.tsv"), "w", encoding="utf-8") as f:
                    f.write("\t".join(cols) + "\n")
                    for r in rows.get((y, k), []):
                        f.write("\t".join(r) + "\n")

    def test_icchi_to_ikkai(self):
        with tempfile.TemporaryDirectory() as d:
            self.kaku(d, {("a", "shudai"): [["iq:0000000001_20200101_0001", "1", "地区計画", "sp:0000000001_20200101_0003/1-2", "", ""]],
                          ("b", "shudai"): [["iq:0000000001_20200101_0001", "1", "地区計画", "sp:0000000001_20200101_0003/2,sp:0000000001_20200101_0004/1", "1", "迷い"]]})
            out, bad = tt.read_out(d, self.TABA)
            self.assertEqual(bad, [])
            rows, bad = tt.shudai_gyo(out, self.JIKO)
            self.assertEqual(bad, [])
            got = {(r["hani"], r["yomi"]) for r in rows}
            self.assertEqual(got, {("sp:0000000001_20200101_0003/2", "一致"), ("sp:0000000001_20200101_0003/1", "1回だけ"), ("sp:0000000001_20200101_0004/1", "1回だけ")})
            self.assertTrue(all(r["jiko"] == "b24-121" and r["theme"] == "b24" for r in rows))

    def test_hani_no_soto(self):
        """読む範囲（＊の段落）の外の段落を付けた行は止める。"""
        with tempfile.TemporaryDirectory() as d:
            self.kaku(d, {("a", "shudai"): [["iq:0000000001_20200101_0001", "1", "地区計画", "sp:0000000001_20200101_0005/1", "", ""]]})
            _, bad = tt.read_out(d, self.TABA)
            self.assertEqual(len(bad), 1)

    def test_point_ga_chigau(self):
        """その組で読む論点でない名前（いまある論点）は止める。"""
        with tempfile.TemporaryDirectory() as d:
            self.kaku(d, {("a", "shudai"): [["iq:0000000001_20200101_0001", "1", "市街化調整区域の地区計画制度", "sp:0000000001_20200101_0003/1", "", ""]]})
            out, bad = tt.read_out(d, self.TABA)
            self.assertEqual(bad, [])
            self.assertEqual(len(tt.shudai_gyo(out, self.JIKO)[1]), 1)

    def test_file_ga_nai(self):
        with tempfile.TemporaryDirectory() as d:
            _, bad = tt.read_out(d, self.TABA)
            self.assertEqual(len(bad), 4)

    def test_mada(self):
        mada = [dict(jiko="b24-121", chu="x"), dict(jiko="b24-123", chu="x")]
        zen = self.TABA
        self.assertEqual(len(tt.check_mada(self.TABA, zen, mada, ["b24-121", "b24-123"])), 1)   # 読んだ論点が残っている
        self.assertEqual(tt.check_mada(self.TABA, zen, mada[1:], ["b24-121", "b24-123"]), [])
        self.assertEqual(len(tt.check_mada(self.TABA, zen, [], ["b24-121", "b24-123"])), 1)     # 読んでいない論点が無い


class TestIchibu(unittest.TestCase):
    """束の一部だけを取り込んだとき（SCHEMA.md 7.10。2026-12-14）。"""
    ZEN = [dict(taba=0, ronten=["x", "y"]), dict(taba=1, ronten=["y"]), dict(taba=2, ronten=["z"])]

    def test_yonda(self):
        self.assertEqual(tt.yonda(self.ZEN[:1], self.ZEN), {"x"})          # y は束1が残っているので読んでいない
        self.assertEqual(tt.yonda(self.ZEN[:2], self.ZEN), {"x", "y"})
        self.assertEqual(tt.yonda([self.ZEN[2]], self.ZEN), {"z"})

    def test_hikaku(self):
        self.assertEqual(tt.hikaku([self.ZEN[1]], self.ZEN), [])
        self.assertEqual(len(tt.hikaku([dict(taba=1, ronten=["x"])], self.ZEN)), 1)
        self.assertEqual(len(tt.hikaku([self.ZEN[1], self.ZEN[1]], self.ZEN)), 1)


class TestHani(unittest.TestCase):
    ROWS = [dict(id="b24-125", name="狭あい道路の改善"), dict(id="b09-119", name="農地の保全・維持管理への支援")]

    def test_hani(self):
        ok = [dict(id="b24-125", atsukai="読まない", go="", chu="x"), dict(id="b09-119", atsukai="語を外す", go="保全", chu="x")]
        self.assertEqual(tt.check_hani(ok, self.ROWS), [])
        self.assertEqual([r["id"] for r in tt.yomu_rows(self.ROWS, ok)], ["b09-119"])
        self.assertEqual(tt.go_hani(self.ROWS[1], ok), ["農地", "維持管理"])
        ng = [dict(id="b09-119", atsukai="語を外す", go="道路", chu="x"), dict(id="b99", atsukai="読まない", go="", chu="x")]
        self.assertEqual(len(tt.check_hani(ng, self.ROWS)), 2)


class TestAwase(unittest.TestCase):
    def test_narabi(self):
        import yomi
        jr = [dict(id="b24-04", theme="b24"), dict(id="b24-121", theme="b24"), dict(id="k1", theme="kaigo")]
        rows = [dict(question="iq:A", n="1", theme="kaigo", jiko="k1", yomi="一致", chu=""),
                dict(question="iq:B", n="2", theme="b24", jiko="b24-04", yomi="一致", chu="")]
        tr = [dict(question="iq:A", n="1", theme="b24", jiko="b24-121", yomi="一致", chu="")]
        got = [(r["question"], r["jiko"]) for r in yomi.tashita_awase(rows, tr, jr)]
        self.assertEqual(got, [("iq:A", "k1"), ("iq:A", "b24-121"), ("iq:B", "b24-04")])
