"""計画の読み取りの続きの準備（tools/kisai_junbi.py。SCHEMA.md 7.13 の「計画の読み取りの続きの準備」）。"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import inputs  # noqa: E402
import kisai_junbi as kj  # noqa: E402


def block(src, no):
    return {"type": "programs", "source": src, "groups": [{"no": no}]}


class TestKimari(unittest.TestCase):
    def test_sogo_pages(self):
        # 分野ごとの見開き：ファイルの最初の分野は source の始めの1つ前から、次の分野は前の分野の終わりの次から
        plan = {"tabs": [{"blocks": [block("honpen-03 p.5-6", "①"), block("honpen-03 p.8-9", "②"),
                                     block("honpen-03 p.11", "③"), block("honpen-04 p.2", "⑨"),
                                     {"type": "programs", "source": "honpen-03 p.2-3", "groups": [{"no": "柱1"}, {"no": "柱2"}]}]}]}
        m = kj.sogo_pages(plan)
        self.assertEqual([p for (f, p), no in sorted(m.items()) if f == "honpen-03"], [4, 5, 6, 7, 8, 9, 10, 11])
        self.assertEqual(m[("honpen-03", 7)], "②")
        self.assertEqual(m[("honpen-04", 1)], "⑨")
        self.assertNotIn(("honpen-03", 2), m)          # 分野が2つ以上のブロック（体系の見開き）は使わない

    def test_page_key(self):
        # 印刷のページ番号の行と空白の違いは、同じページとみる
        self.assertEqual(kj.page_key("１２\n本文 の字\n"), kj.page_key("本文の字\n10\n"))
        self.assertNotEqual(kj.page_key("通園区域"), kj.page_key("通園圏域"))

    def test_no_theme(self):
        self.assertEqual(kj.no_theme("①"), "hoiku")
        self.assertEqual(kj.no_theme("⑳"), "b20")
        self.assertEqual(kj.no_theme("㉑"), "b21")
        self.assertEqual(kj.no_theme("㉜"), "kokyo")
        self.assertEqual(kj.theme_bunya2("kokyo"), "32")
        self.assertEqual(kj.theme_bunya2("b24"), "24")


class TestReal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.inp = inputs.Inputs()
            cls.rows = kj.make_rows(cls.inp)
        except inputs.InputError as e:
            raise unittest.SkipTest(str(e))

    def test_kazu(self):
        # 2026-12-12 の数（SCHEMA.md 7.13）
        n = {}
        for r in self.rows:
            x = n.setdefault(r["keikaku"], [0, set(), set()])
            x[0] += 1
            x[1].add(r["shiryo"])
            x[2].add(r["taba"])
        self.assertEqual({k: (v[0], len(v[1]), len(v[2])) for k, v in n.items()},
                         {"sogo6": (72, 72, 34), "toshimaster": (351, 117, 6), "youho": (50, 50, 1),
                          "senryaku2": (133, 14, 27)})

    def test_toshimaster(self):
        ths = {r["theme"] for r in self.rows if r["keikaku"] == "toshimaster"}
        self.assertEqual(ths, {"b24", "b25", "b26"})
        self.assertTrue(all(r["moto"] == kj.KAKI for r in self.rows if r["keikaku"] in ("sogo6", "toshimaster")))

    def test_taba(self):
        # 束は、使った番号の次から振り、字の数とページの数の上限を超えない
        used = kj.taba_used()
        by = {}
        for r in self.rows:
            by.setdefault(r["taba"], []).append(r)
        for tb, rs in by.items():
            b2, nn = tb.split("-")
            self.assertGreater(int(nn), used.get(b2, -1))
            self.assertLessEqual(len(rs), kj.PAGE_MAX)
            self.assertTrue(sum(int(r["ji"]) for r in rs) <= kj.JI_MAX or len(rs) == 1)
            self.assertEqual(len({(r["keikaku"], r["theme"]) for r in rs}), 1)

    def test_youho(self):
        # youho のテーマは、割り当ての表の youho の行（①。依頼者の決定 2026-12-13）
        rs = [r for r in self.rows if r["keikaku"] == "youho"]
        self.assertEqual({r["theme"] for r in rs}, {"hoiku"})
        self.assertTrue(all("割り当ての表の youho の行" in r["riyu"] for r in rs))

    def test_taba_used(self):
        # 準備の表の束は、使った番号に数えない（取り込んだあとも、束の番号が変わらない）
        cur = {r["taba"] for r in kj.read()}
        self.assertEqual(kj.taba_used(), kj.taba_used(cur))
        self.assertEqual({r["taba"] for r in self.rows}, cur)

    def test_erabu(self):
        self.assertEqual({r["taba"] for r in kj.erabu(self.rows, ["01-3", "24-3"])}, {"01-3", "24-3"})
        self.assertIs(kj.erabu(self.rows, None), self.rows)
        with self.assertRaises(kj.JunbiError):
            kj.erabu(self.rows, ["99-9"])

    def test_torikomi(self):
        # 見本の出力（仮のもの）で、取り込みの確認、写すこと、束の記録に足すこと、止まる場合を確認する
        tb = "01-3"
        rs = [r for r in self.rows if r["taba"] == tb]
        s1, s2 = rs[2]["shiryo"], rs[3]["shiryo"]
        head = "shiryo\thani\tpoint\tkouho\tmayoi\triyu\thyo\n"
        a = head + f"{s1}\t1-2\t待機児童数\t\t\t\t\n{s2}\t1\t\t仮の候補\t1\t仮\t\n"
        b = head + f"{s1}\t1\t待機児童数\t\t\t\t\n"
        with tempfile.TemporaryDirectory() as d:
            src, saki = os.path.join(d, "out"), os.path.join(d, "yomi")
            os.makedirs(saki)

            def kaku(y, ji, fn=f"{tb}-%s.tsv"):
                os.makedirs(os.path.join(src, y), exist_ok=True)
                with open(os.path.join(src, y, fn % y), "w", encoding="utf-8") as f:
                    f.write(ji)
            kaku("a", a)
            with self.assertRaises(kj.JunbiError):          # 片方の読み手の出力しか無い
                kj.torikomi(self.inp, self.rows, src, yomi_dir=saki)
            kaku("b", b.replace("\t1\t待機", "\t999\t待機"))
            with self.assertRaises(kj.JunbiError):          # 無い段落
                kj.torikomi(self.inp, self.rows, src, yomi_dir=saki)
            self.assertEqual(os.listdir(saki), [])          # 止まったときは何も書かない
            kaku("b", b + f"{s1}\t2\t待機児童数\t\t\t\t\n")
            with self.assertRaises(kj.JunbiError):          # 同じ読み手、ページ、論点の行が2つ（tools/kisai.py の検査）
                kj.torikomi(self.inp, self.rows, src, yomi_dir=saki)
            kaku("b", b.replace("待機児童数", "無い論点の名前"))
            with self.assertRaises(kj.JunbiError):          # point が論点の一覧の名前に無い
                kj.torikomi(self.inp, self.rows, src, yomi_dir=saki)
            kaku("b", b)
            self.assertEqual(kj.torikomi(self.inp, self.rows, src, yomi_dir=saki), ([tb], 1))
            with open(os.path.join(saki, f"{tb}-a.tsv"), encoding="utf-8") as f:
                self.assertEqual(f.read(), a)
            with open(os.path.join(saki, "taba-01.json"), encoding="utf-8") as f:
                x = json.load(f)
            self.assertEqual(x[:3], [None, None, None])
            self.assertEqual(x[3], kj.taba_kiroku(self.inp, rs))
            # 同じ出力をもう一度取り込んでも同じ。出力の字が、写したファイルと違えば止まる
            self.assertEqual(kj.torikomi(self.inp, self.rows, src, yomi_dir=saki), ([tb], 1))
            kaku("a", a + f"{s2}\t2\t待機児童数\t\t\t\t\n")
            with self.assertRaises(kj.JunbiError):
                kj.torikomi(self.inp, self.rows, src, yomi_dir=saki)
            with self.assertRaises(kj.JunbiError):          # 準備の表に無い束
                kj.torikomi(self.inp, self.rows, src, ["99-9"], yomi_dir=saki)

    def test_jisshi(self):
        n, _ = kj.jisshi_hikaku(self.inp)
        self.assertEqual((n["pages"], n["danraku"], n["事業"], n["事業の続き"], n["年度と事業費"], n["見出し"], n["そのほか"]),
                         (18, 240, 114, 6, 108, 10, 2))


if __name__ == "__main__":
    unittest.main()
