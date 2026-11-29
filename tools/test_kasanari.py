"""tools/kasanari.py（物の種類をまたいで ID が重ならないこと。SCHEMA.md §2）のテスト。"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kasanari  # noqa: E402


class TestKasanari(unittest.TestCase):
    def test_kasanari(self):
        """2つ以上の種類にある字だけを、種類とともに返す。"""
        sp = {"事項": {"teiin", "hiyo"}, "項目": {"teiin", "taiki"}, "資料": {"doc:a"}}
        self.assertEqual(kasanari.kasanari(sp), [("teiin", ["事項", "項目"])])
        self.assertEqual(kasanari.kasanari({"事項": {"a"}, "項目": {"b"}}), [])

    def test_matome_katachi(self):
        """まとまりの表のテーマが資料・施設の頭の字のとき、「:」を含まない種類の ID に「:」があるときに止める。"""
        self.assertEqual(kasanari.matome_katachi({"事項": {"a"}}, {"hoiku", "b33"}), [])
        self.assertEqual(len(kasanari.matome_katachi({"事項": {"a"}}, {"doc"})), 1)
        self.assertEqual(len(kasanari.matome_katachi({"項目": {"x:y"}}, {"hoiku"})), 1)

    def test_jitsubutsu(self):
        """実際の表：物の種類をまたいで重なる ID は無い。項目「定員」の ID は shisetsu-teiin（2026-11-29 に teiin から改めた）。"""
        sp = kasanari.atsumeru()
        self.assertEqual(kasanari.kasanari(sp), [])
        self.assertIn("shisetsu-teiin", sp["項目"])
        self.assertNotIn("teiin", sp["項目"])
        self.assertIn("teiin", sp["事項"])
        self.assertEqual(kasanari.matome_katachi(sp, {r["theme"] for r in kasanari._rows("matome.tsv")}), [])


if __name__ == "__main__":
    unittest.main()
