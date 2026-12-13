"""tools/taikei_toshi.py のテスト（SCHEMA.md 7.9。2026-12-13）。"""
import unittest

import taikei_toshi as tt


class TestKatachi(unittest.TestCase):
    def test_level_sugata(self):
        self.assertEqual([tt.level(x) for x in ("第３章　全体構想", "7. 分野別方針", "(2) 地区計画", "1）住宅地", "① 農地", "【土地区画整理事業】", "本文")],
                         [1, 2, 3, 4, 5, 6, None])
        self.assertEqual(tt.sugata("(2) 地区計画"), "地区計画")
        self.assertEqual(tt.sugata("【土地区画整理事業】"), "土地区画整理事業")

    def test_ue(self):
        H = [("f", 1, 1, "第１章　序論", 1), ("f", 1, 2, "1. とは", 2), ("f", 1, 3, "(1) 目的", 3), ("f", 2, 1, "(2) 位置づけ", 3)]
        self.assertEqual(tt.ue(H, H[3]), [H[0], H[1], H[3]])


class TestRepo(unittest.TestCase):
    def test_repo(self):
        self.assertEqual(tt.main(["--kensa"]), 0)


if __name__ == "__main__":
    unittest.main()
