"""tools/mezasu.py と、分野の目標の字（SCHEMA.md 7.19、docs/design.md 4節の field の2 と分野の表示）のテスト。"""
import html
import os
import re
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_bunya as bb  # noqa: E402
import build_mcp as bm  # noqa: E402
import build_suji as bs  # noqa: E402
import gamen  # noqa: E402
import gamen_sagasu as gs  # noqa: E402
import inputs  # noqa: E402
import mezasu  # noqa: E402

KIDASHI = "め" + "ざす姿"   # 入力の desc の頭の字（このファイルの検査で、表の字と取り違えないように分けて書く）


class TestJi(unittest.TestCase):
    def test_ji_of(self):
        self.assertEqual(mezasu.ji_of(f"{KIDASHI}:安心して暮らせるまち\n基本施策:(1)何か"), "安心して暮らせるまち")
        self.assertEqual(mezasu.ji_of(f"{KIDASHI}：全角のコロン\n基本施策:x"), "全角のコロン")
        self.assertEqual(mezasu.ji_of(f"{KIDASHI}:改行の無い字"), "改行の無い字")
        self.assertIsNone(mezasu.ji_of(f"{KIDASHI}:\n基本施策:x"))
        self.assertIsNone(mezasu.ji_of("基本施策:x"))
        self.assertIsNone(mezasu.ji_of(f"前に字がある{KIDASHI}:x"))
        self.assertIsNone(mezasu.ji_of(None))


def kk_of(*bunya):
    return dict(id="plan:sogo6", name="計画", hashira=[dict(no="柱1", name="柱", bunya=[
        dict(no=no, name=name, tokoro=[f"pt:sogo6/honpen-03/{p}"]) for no, name, p in bunya])])


class TestMatome(unittest.TestCase):
    """入力と書き写しを差し替えて、止まるときと求めるページを見る。"""

    def kakeru(self, items, pages, kk):
        with mock.patch.object(mezasu, "items", return_value=items), \
                mock.patch.object(mezasu.ku, "_files", return_value={("sogo6", "honpen-03", p): {} for p in pages}), \
                mock.patch.object(mezasu.ku, "danraku", side_effect=lambda k, f, p: pages.get(p)):
            return mezasu.matome(None, kk)

    def test_page(self):
        kk = kk_of(("①", "子ども", 5), ("②", "学校", 8))
        items = [dict(key="e1", no="①", name="子ども", desc=f"{KIDASHI}:地域で 支える まち\n基本施策:x"),
                 dict(key="e2", no="②", name="学校", desc=f"{KIDASHI}:学ぶまち\n基本施策:y")]
        pages = {4: ["めざす", "地域で支える", "まち"], 7: ["学ぶまち"], 2: ["体系"]}
        out = self.kakeru(items, pages, kk)
        self.assertEqual(out["①"], dict(ji="地域で 支える まち", tokoro="pt:sogo6/honpen-03/4"))
        self.assertEqual(out["②"]["tokoro"], "pt:sogo6/honpen-03/7")

    def test_tomaru(self):
        kk = kk_of(("①", "子ども", 5), ("②", "学校", 8))
        ok = [dict(key="e1", no="①", name="子ども", desc=f"{KIDASHI}:A\n"), dict(key="e2", no="②", name="学校", desc=f"{KIDASHI}:B\n")]
        cases = [
            (ok, {4: ["A"]}),                                                   # ② のページが無い
            (ok, {4: ["A"], 7: ["B"], 9: ["B"]}),                               # ② のページが2つ
            (ok[:1], {4: ["A"]}),                                               # 分野の数が違う
            ([ok[0], dict(ok[1], name="教育")], {4: ["A"], 7: ["B"]}),          # 名前が違う
            ([ok[0], dict(ok[1], desc="基本施策:B")], {4: ["A"], 7: ["B"]}),    # 頭の字が無い
            ([ok[1], ok[0]], {4: ["A"], 7: ["B"]}),                             # 並びが違う
        ]
        for items, pages in cases:
            with self.assertRaises(mezasu.MezasuError):
                self.kakeru(items, pages, kk)


def inp_or_none():
    try:
        return inputs.Inputs()
    except (inputs.InputError, OSError):
        return None


class TestReal(unittest.TestCase):
    """lock の版の入力から：34の分野の全部の字とページと、MCP の応答と画面の中身が同じこと。"""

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
        mz = self.m["mezasu"]
        self.assertEqual(list(mz), list(self.m["bunya"]))
        self.assertEqual(len(mz), 34)
        self.assertEqual(mz["①"]["tokoro"], "pt:sogo6/honpen-03/4")
        self.assertEqual(mz["⑨"]["tokoro"], "pt:sogo6/honpen-04/1")
        self.assertEqual(mz["㉞"]["tokoro"], "pt:sogo6/honpen-05/25")
        self.assertEqual(mz["⑩"]["ji"], "森林や里山が保全され、豊かな森林資源の循環が可能なまち")
        for no, y in mz.items():
            # 分野の最初のページ（基本施策のページの1つ前）
            self.assertEqual(int(y["tokoro"].rsplit("/", 1)[1]) + 1, int(self.m["bunya"][no]["tokoro"][0].rsplit("/", 1)[1]), no)
            self.assertTrue(y["url"].endswith(f"#page={y['tokoro'].rsplit('/', 1)[1]}"), no)

    def test_onaji(self):
        """MCP の field の行と、画面の分野の表示の「項目｜内容」の行が、同じ字とリンクの先であること。"""
        t = bm.Tsukuru.__new__(bm.Tsukuru)
        t.D, t.bu, t.inp = self.D, self.m, self.inp
        t.bunsho_kagi = lambda k: f"（document：{k}）"
        C = dict(G=gamen.Data(), bjun=list(self.m["bunya"]), bmat=self.m)
        mz = gs.mezasu_of(C)
        self.assertEqual(sorted(mz), sorted(self.m["bunya"]))
        for no in self.m["bunya"]:
            (head, items), = t.field_mezasu(no)
            h = mz[no]
            dts = [html.unescape(re.sub(r"<[^>]+>", "", a)) for a in re.findall(r"<dt>(.*?)</dt>", h)]
            dds = re.findall(r"<dd>(.*?)</dd>", h)
            self.assertEqual(bm.owari(head[0])[3:], dts[0])
            self.assertEqual(bm.owari(items[0])[2:], html.unescape(dds[0]))
            self.assertEqual(html.unescape(dds[0]), "「" + self.m["mezasu"][no]["ji"] + "」")
            u = html.unescape(re.search(r'href="([^"]+)"', dds[1]).group(1))
            self.assertTrue(bm.owari(items[1]).endswith("　" + u), no)
            self.assertTrue(bm.owari(items[1]).startswith(dts[1] + "："), no)
            # 注の文（bunya-mezasu-chu）は MCP の応答には残し、画面には置かない（使い方のページの gamen-ab-mk-mezasu。2026-12-13）
            self.assertIn(C["G"].K.ji("bunya-mezasu-chu").split("{keikaku}")[0], bm.owari(head[1]))
            self.assertNotIn('<p class="ln-hosoku">', h)
            self.assertNotIn("<", "".join(items))


if __name__ == "__main__":
    unittest.main()
