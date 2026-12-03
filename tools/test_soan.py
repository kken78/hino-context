"""tools/soan.py と、後期基本計画（素案）の案内（SCHEMA.md 7.18、docs/design.md 4節の field の2）のテスト。"""
import html
import os
import re
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_bunya as bb  # noqa: E402
import build_mcp as bm  # noqa: E402
import build_suji as bs  # noqa: E402
import bunya as bu  # noqa: E402
import gamen  # noqa: E402
import gamen_sagasu as gs  # noqa: E402
import inputs  # noqa: E402
import soan  # noqa: E402

# 柱2つ、分野4つの計画（柱1：①②、柱2：③④）
BUNYA = [("①", "子ども", 1), ("②", "学校", 1), ("③", "農業", 2), ("④", "林業", 2)]


def pages(*xs):
    return list(xs)


class TestTaiou(unittest.TestCase):
    def test_hani(self):
        ps = pages("素 案", "政策の柱１\n未来\n1", "施策①\n分野１\n子ども\nめざす姿", "続き", "分 野 ２ 学 校\nめざす姿",
                   "政策の柱２\nしごと", "分 野 3\n農 業", "続き", "分野４\n林業・林産")
        out, tobira = soan.taiou(ps, BUNYA)
        self.assertEqual(tobira, [2, 6])
        self.assertEqual([(k, v["hajime"], v["owari"]) for k, v in out.items()],
                         [("①", 3, 4), ("②", 5, 5), ("③", 7, 8), ("④", 9, 9)])
        self.assertEqual(out["②"]["namae"], "学校")
        self.assertEqual(out["③"]["namae"], "農業")
        self.assertFalse(out["③"]["kawaru"])
        self.assertTrue(out["④"]["kawaru"])
        self.assertEqual(out["④"]["namae"], "林業・林産")

    def test_tomaru(self):
        base = ["政策の柱1", "分野1\n子ども", "分野2\n学校", "政策の柱2", "分野3\n農業", "分野4\n林業"]
        self.assertEqual(len(soan.taiou(base, BUNYA)[0]), 4)
        # 見出しが足りない
        with self.assertRaises(soan.SoanError):
            soan.taiou(base[:-1], BUNYA)
        # 順が違う
        with self.assertRaises(soan.SoanError):
            soan.taiou(["政策の柱1", "分野2\n学校", "分野1\n子ども", "政策の柱2", "分野3\n農業", "分野4\n林業"], BUNYA)
        # 1つのページに2つ
        with self.assertRaises(soan.SoanError):
            soan.taiou(["政策の柱1", "分野1\n子ども\n分野2\n学校", "政策の柱2", "分野3\n農業", "分野4\n林業"], BUNYA)
        # 扉の次の分野が、その柱の最初の分野でない
        with self.assertRaises(soan.SoanError):
            soan.taiou(["政策の柱1", "分野1\n子ども", "政策の柱2", "分野2\n学校", "分野3\n農業", "分野4\n林業"], BUNYA)
        # 名前が空
        with self.assertRaises(soan.SoanError):
            soan.taiou(["政策の柱1", "分野1\n子ども", "分野2\n学校", "政策の柱2", "分野3\n農業", "分野4"], BUNYA)

    def test_read(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "k.tsv")
            with open(p, "w", encoding="utf-8") as f:
                f.write("shiryo\tkeikaku\tboshu\n")
            with self.assertRaises(soan.SoanError):
                soan.read(p)
            self.assertEqual(soan.read(os.path.join(d, "nai.tsv")), [])


def inp_or_none():
    try:
        return inputs.Inputs()
    except (inputs.InputError, OSError):
        return None


class TestReal(unittest.TestCase):
    """lock の版の入力から：34の分野の全部の案内と、MCP の応答と画面の中身が同じこと。"""

    @classmethod
    def setUpClass(cls):
        cls.inp = inp_or_none()
        if cls.inp is None:
            raise unittest.SkipTest("lock の版の入力が無い")
        cls.m, more = bb.yomu(cls.inp)
        if more:
            raise AssertionError(more)
        cls.D = bs.read_design()

    def test_bunya(self):
        kk = self.m["kk"]
        self.assertEqual(len(self.m["soan"]), 1)
        x = self.m["soan"][0]
        self.assertEqual(x["shiryo"], "doc:jigyo-sogo6koki-keikakuan-202611")
        self.assertEqual(x["pages"], 85)
        self.assertEqual(list(x["bunya"]), [no for no, _, _ in soan.bunya_list(kk)])
        self.assertEqual(len(x["bunya"]), 34)
        self.assertEqual(soan.kensa(self.inp, kk, self.m["soan"]), [])
        self.assertEqual([no for no, y in x["bunya"].items() if y["kawaru"]], ["⑳"])
        self.assertEqual(x["bunya"]["⑳"]["namae"], "脱炭素・資源循環")
        self.assertEqual((x["bunya"]["①"]["hajime"], x["bunya"]["①"]["owari"]), (3, 6))
        self.assertEqual((x["bunya"]["㉞"]["hajime"], x["bunya"]["㉞"]["owari"]), (84, 85))
        for no, y in x["bunya"].items():
            self.assertTrue(y["url"].endswith(f"#page={y['hajime']}"), no)

    def test_onaji(self):
        """MCP の field の行と、画面の分野の表示の「項目｜内容」の行が、同じ字とリンクの先であること。"""
        t = bm.Tsukuru.__new__(bm.Tsukuru)
        t.D, t.bu = self.D, self.m
        C = dict(G=gamen.Data(), bjun=list(self.m["bunya"]), bmat=self.m)
        so = gs.soan_of(C)
        self.assertEqual(sorted(so), sorted(self.m["bunya"]))
        for no in self.m["bunya"]:
            (head, items), = t.field_soan(no)
            mcp_midashi = bm.owari(head[0])[3:]
            mcp = [bm.owari(i)[2:] for i in items]
            h = so[no]
            midashi = html.unescape(re.search(r"<h2[^>]*>(.*?)</h2>", h).group(1))
            self.assertEqual(mcp_midashi, midashi)
            dts = [html.unescape(re.sub(r"<[^>]+>", "", a)) for a in re.findall(r"<dt>(.*?)</dt>", h)]
            dds = re.findall(r"<dd>(.*?)</dd>", h)
            gamen_gyo = []
            for a, z in zip(dts, dds):
                u = re.search(r'href="([^"]+)"', z)
                z = re.sub(r'<span class="ln-sr">.*?</span>', "", z)
                z = html.unescape(re.sub(r"<[^>]+>", "", z))
                gamen_gyo.append(f"{a}：{z}" + (f"　{html.unescape(u.group(1))}" if u else ""))
            self.assertEqual(mcp, gamen_gyo, no)
            self.assertEqual(any("脱炭素・資源循環" in g for g in mcp), no == "⑳")
            self.assertNotIn("<", "".join(mcp))


if __name__ == "__main__":
    unittest.main()
