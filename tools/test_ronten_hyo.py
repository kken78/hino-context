"""tools/ronten_hyo.py のテスト（SCHEMA.md §9。2026-12-29）。"""
import copy
import io
import json
import os
import tempfile
import unittest

import inputs
import ronten_hyo as rh


class TestKatachi(unittest.TestCase):
    def test_lock(self):
        lock = rh.load_lock()
        self.assertEqual(sorted(lock), sorted([inputs.HS, inputs.TD, inputs.SP]))
        for kowasu in (lambda x: x.pop(inputs.TD), lambda x: x[inputs.HS].update(sha="e701914")):
            bad = copy.deepcopy(lock)
            kowasu(bad)
            with tempfile.TemporaryDirectory() as d:
                path = os.path.join(d, "lock.json")
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(bad, f)
                with self.assertRaises(inputs.InputError):
                    rh.load_lock(path)

    def test_shiryo_id(self):
        self.assertEqual(rh.shiryo_id({"shiryo_key": ["pt:youho/honpen/4"]}), (["pt:youho/honpen/4"], ""))
        self.assertIsNone(rh.shiryo_id({"shiryo_key": "pt:youho/honpen"})[0])
        self.assertIsNone(rh.shiryo_id({"shiryo_key": ["doc:a/1"], "shiryo_key_kekka": "名前で決めた"})[0])
        self.assertIsNone(rh.shiryo_id({})[0])

    def test_inyo_shu(self):
        self.assertEqual(rh.inyo_shu(["pt:sogo6/honpen/3"]), "kakiutsushi")
        self.assertEqual(rh.inyo_shu(["pt:youho/honpen/4"]), "moji")

    def test_tsv_ji(self):
        self.assertEqual(rh.tsv_ji(["a", "b"], [["x\ty", "1\n2"]], "t"), "a\tb\nx y\t1\\n2\n")
        with self.assertRaises(rh.RontenError):
            rh.tsv_ji(["a", "b"], [["x"]], "t")

    def test_modoru(self):
        self.assertEqual(rh.modoru({"b": {"a"}, "c": {"b"}}), [])
        self.assertEqual(sorted(rh.modoru({"b": {"a"}, "a": {"b"}, "c": {"a"}})), ["a", "b"])

    def test_chigai(self):
        self.assertEqual(rh.chigai({"f": "h\n1\n2\n"}, {"f": "h\n1\n2\n"}), [])
        self.assertEqual(rh.chigai({"f": "h\n1\n2\n"}, {"f": "h\n1\n3\n"}),
                         ["f：違う行 1（最初は 3 行目。コミット済み 2 行、作り直し 2 行）"])
        self.assertEqual(rh.chigai({"f": "h\n"}, {}), ["f：ファイルが無い"])


class TestRepo(unittest.TestCase):
    """コミット済みの表が通ることと、字を変えた表が、当たる検査で止まること。"""

    @classmethod
    def setUpClass(cls):
        cls.moto, cls.nyu = rh.Moto(), rh.Nyuryoku()
        cls.aru = rh.yomu([*rh.COLUMNS, *rh.COLUMNS_MOTO])

    def tomaru(self, f, a, b):
        files = dict(self.aru)
        self.assertIn(a, files[f])
        files[f] = files[f].replace(a, b, 1)
        ck = rh.kensa38(files, self.moto.jiko, self.nyu)
        return [n for n, (_, bad) in enumerate(ck, 1) if bad]

    def test_repo(self):
        out = io.StringIO()
        self.assertEqual(rh.kensa(self.moto, self.nyu, out), 0, out.getvalue())
        self.assertIn("検査 38 は全部通った", out.getvalue())

    def test_tomaru(self):
        keika = self.aru["taio/ronten-keika.tsv"].split("\n")[1].split("\t")
        inyo = keika[rh.COLUMNS["taio/ronten-keika.tsv"].index("inyo")]
        self.assertIn(29, self.tomaru("taio/ronten-keika.tsv", "\t" + inyo + "\t", "\t" + inyo + "ほげ\t"))
        self.assertIn(23, self.tomaru("taio/ronten-keika.tsv", "\t" + keika[5] + "\t", "\t" + keika[5] + "/9999\t"))
        self.assertEqual([2], [n for n in self.tomaru("teigi/ronten.tsv", "\nr00002\t", "\nr2\t") if n == 2])
        self.assertIn(11, self.tomaru("teigi/ronten-mae.tsv", "\nkaigo21\t", "\nkaigo01\t"))
        self.assertEqual([32], [n for n in self.tomaru("taio/ronten-yosan.tsv", "\nfh:", "\nxx:") if n == 32])


if __name__ == "__main__":
    unittest.main()
