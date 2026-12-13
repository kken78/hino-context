"""tools/tashita_taio.py（足した論点の読み取りの材料。SCHEMA.md 7.10）のテスト。入力は読まない。"""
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
