"""tools/matome_yomi.py のテスト（SCHEMA.md 7.9。2026-12-13）。"""
import unittest

import matome_yomi as my


def gyo(i, t, g):
    return dict(id=i, theme=t, group=g, mayoi="", riyu="")


class TestKimeru(unittest.TestCase):
    def test_kimeru(self):
        taisho = [dict(id=x, theme="b24", name=x) for x in ("p1", "p2", "p3", "p4")]
        yomi = {"a": [gyo("p1", "b24", "G"), gyo("p2", "b24", "G"), gyo("p3", "b24", "H"), gyo("p4", "b24", "G")],
                "b": [gyo("p1", "b24", "G"), gyo("p2", "b24", "そのほか"), gyo("p3", "b24", "H"), gyo("p4", "b24", "G")]}
        at = [dict(id="p4", theme="b24", group="そのほか", kimari="仮", riyu="上限")]
        out, bad = my.kimeru(taisho, yomi, at)
        self.assertEqual(bad, [])
        self.assertEqual(out, {("p1", "b24"): "G", ("p2", "b24"): "", ("p3", "b24"): "H", ("p4", "b24"): ""})
        _, bad = my.kimeru(taisho, {"a": yomi["a"][:3], "b": yomi["b"]}, [dict(at[0], riyu="")])
        self.assertEqual(len(bad), 2)

    def test_matome_ji(self):
        r = dict(theme="b24,b26", matome="")
        self.assertEqual(my.matome_ji(r, "b24", "G"), "b24=G")
        self.assertEqual(my.matome_ji(dict(theme="b24", matome=""), "b24", "G"), "G")
        self.assertEqual(my.matome_ji(dict(theme="b24", matome="G"), "b24", ""), "")
        self.assertEqual(my.matome_ji(dict(theme="b24,b26", matome="b26=H"), "b24", "G"), "b24=G;b26=H")

    def test_group_names(self):
        m = [dict(theme="b24", matome="G")]
        self.assertEqual(my.check_group({"a": [gyo("p1", "b24", "G"), gyo("p2", "b24", "そのほか")]}, [], m), [])
        self.assertEqual(len(my.check_group({"a": [gyo("p1", "b24", "X")]}, [], m)), 1)


class TestRepo(unittest.TestCase):
    def test_repo(self):
        self.assertEqual(my.main(["--kensa"]), 0)


if __name__ == "__main__":
    unittest.main()
