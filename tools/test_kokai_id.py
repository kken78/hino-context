"""tools/kokai_id.py のテスト（SCHEMA.md §2 の「論点のページの URL と、公開した論点の ID」）。"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kokai_id  # noqa: E402


class T(unittest.TestCase):
    def test_ichiran(self):
        ids = kokai_id.yomu()
        self.assertGreaterEqual(len(ids), 2520)   # 行は消さない
        self.assertIn("hoiku02", ids)

    def test_nai(self):
        self.assertEqual(kokai_id.nai(["a", "b", "c"], ["a", "c", "d"]), ["b"])
        self.assertEqual(kokai_id.nai(["a"], ["a", "d"]), [])

    def test_gamen_ids(self):
        with tempfile.TemporaryDirectory() as d:
            for n in ("ronten-b01-1.html", "ronten-hoiku02.html", "index.html", "ronten-x.js"):
                open(os.path.join(d, n), "w").close()
            self.assertEqual(kokai_id.gamen_ids(d), ["b01-1", "hoiku02"])

    def test_narabi(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "k.tsv")
            with open(p, "w", encoding="utf-8") as f:
                f.write("id\nb\na\n")
            with self.assertRaises(SystemExit):
                kokai_id.yomu(p)


if __name__ == "__main__":
    unittest.main()
