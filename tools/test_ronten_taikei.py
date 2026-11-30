"""tools/ronten.py の計画の章立ての表（入力の表と、このリポジトリの teigi/taikei.tsv。SCHEMA.md 7.9。2026-11-30）のテスト。"""
import unittest

import inputs
import ronten
from test_shogo import FakeInputs

HONBUN = "計画の名前\n\f第４章 方針\n\n４－１ 課題の見出し\n本文\f"
NYU = [dict(taikei="kaigo9", n="0", oya="", name="介護の計画", source="pt:kaigo9/honpen/1")]


def gyo(**kw):
    r = dict(taikei="kk", n="0", oya="", name="計画の名前", source="pt:kk/honpen/1", chu="注")
    r.update(kw)
    return r


def fake():
    return FakeInputs(pt_texts={("kk", "honpen", "text"): HONBUN, ("kk", "honpen", "text_raw"): HONBUN},
                      ronten={ronten.TAIKEI: NYU})


class TaikeiTest(unittest.TestCase):
    def test_awaseru(self):
        """入力の表に、このリポジトリの表を合わせる。"""
        t = ronten.taikei(fake(), [gyo(), gyo(n="1", name="４－１ 課題の見出し", source="pt:kk/honpen/2")])
        self.assertEqual(sorted(t), ["tk:kaigo9/0", "tk:kk/0", "tk:kk/1"])

    def test_kasanari(self):
        """同じ体系が入力の表にもあるか、要素が重なれば止まる。"""
        with self.assertRaises(inputs.InputError):
            ronten.taikei(fake(), [gyo(taikei="kaigo9")])
        with self.assertRaises(inputs.InputError):
            ronten.taikei(fake(), [gyo(), gyo()])

    def test_kensa_ok(self):
        rows = [gyo(), gyo(n="1", name="第４章 方針", source="pt:kk/honpen/2"),
                gyo(n="2", oya="1", name="４－１ 課題の見出し", source="pt:kk/honpen/2")]
        self.assertEqual(ronten.taikei_kensa(fake(), rows), [])

    def test_kensa_ng(self):
        """名前がもとの資料の文字に無い、oya が小さい番号でない、番号 0 が無い、source の形が違う、chu が空。"""
        f = fake()
        self.assertEqual(len(ronten.taikei_kensa(f, [gyo(), gyo(n="1", name="無い見出し", source="pt:kk/honpen/2")])), 1)
        self.assertEqual(len(ronten.taikei_kensa(f, [gyo(), gyo(n="1", oya="2", name="第４章 方針",
                                                                source="pt:kk/honpen/2")])), 1)
        self.assertEqual(len(ronten.taikei_kensa(f, [gyo(n="1", name="第４章 方針", source="pt:kk/honpen/2")])), 1)
        self.assertEqual(len(ronten.taikei_kensa(f, [gyo(source="doc:kk/1")])), 1)
        self.assertEqual(len(ronten.taikei_kensa(f, [gyo(chu="")])), 1)
        self.assertEqual(len(ronten.taikei_kensa(f, [gyo(source="pt:kk/honpen/9")])), 1)


if __name__ == "__main__":
    unittest.main()
