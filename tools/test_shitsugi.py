"""tools/shitsugi.py のテスト（議案への質疑の読み取りの行。SCHEMA.md 7.10。2026-11-28）。"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import inputs  # noqa: E402
import shitsugi as st  # noqa: E402

KIHON = {"②(1)": "確かな学力の育成", "①(1)": "幼児教育・保育の充実", "㉚(1)": "協働のまちづくりの推進"}
JIKO = [dict(id="b02-k1", theme="b02", name="確かな学力の育成"),
        dict(id="chiiki01", theme="chiiki,b31", name="協働のまちづくりの推進"),
        dict(id="b02-05", theme="b02", name="学校の給食"),
        dict(id="hoiku73", theme="hoiku", name="地域子育て支援拠点事業")]
Q = "sq:0000003851_20170313_0043"


def sh(y, point, hani, riyu="", gian="議第18号"):
    return dict(question=Q, gian=gian, point=point, hani=hani, mayoi="1" if riyu else "", riyu=riyu, yomite=y, taba=0)


def ko(y, bunya, namae, hani, gian="議第18号"):
    return dict(question=Q, gian=gian, bunya=bunya, hani=hani, namae=namae, mayoi="", riyu="", yomite=y, taba=0)


class TestShitsugi(unittest.TestCase):
    def test_gian_jun(self):
        self.assertEqual(sorted(["不明", "報第2号", "議第10号", "議題外", "議第9号", "決議案第1号"], key=st.gian_jun),
                         ["議第9号", "議第10号", "報第2号", "決議案第1号", "不明", "議題外"])

    def test_tsukeru(self):
        yomi = dict(shudai=[sh("a", "確かな学力の育成", "sp:0000003851_20170313_0043/2"),
                            sh("b", "確かな学力の育成", "sp:0000003851_20170313_0043/2-3", riyu="字は議第19号の話"),
                            sh("a", "幼児教育・保育の充実", "sp:0000003851_20170313_0043/4"),     # 中心の分野で、同じ名前の事項が無い
                            sh("a", "協働のまちづくりの推進", "sp:0000003851_20170313_0043/5")],  # 中心の分野で、同じ名前の事項がある
                    kouho=[ko("a", "02", "給食の話", "sp:0000003851_20170313_0043/6"),
                           ko("b", "03", "子育て拠点", "sp:0000003851_20170313_0043/7"),
                           ko("a", "", "国保", "sp:0000003851_20170313_0043/8"),
                           ko("b", "09", "農業委員", "sp:0000003851_20170313_0043/9")])
        kr = [dict(bunya="02", namae="給食の話", saki="b02-05"), dict(bunya="03", namae="子育て拠点", saki="hoiku73"),
              dict(bunya="", namae="国保", saki="wadai-kokuho"), dict(bunya="09", namae="農業委員", saki="")]
        out, nai = st.tsukeru(yomi, kr, JIKO, KIHON)
        got = [(r["point"], r["theme"], r["ji"], r["kouho"]) for r in out]
        self.assertEqual(got, [("b02-k1", "b02", "", ""), ("b02-k1", "b02", "議第19号", ""), ("chiiki01", "chiiki", "", ""),
                               ("b02-05", "b02", "", "給食の話"), ("hoiku73", "hoiku", "", "子育て拠点")])
        self.assertEqual(nai["kihon_nashi"], {("01", "幼児教育・保育の充実"): 1})
        self.assertEqual(nai["wadai"], {("", "国保"): 1})
        self.assertEqual(nai["nashi"], {("09", "農業委員"): 1})
        # 一致と1回だけの行。字の議案は、重なる段落の読み手を chu に書く
        rows = st.shudai_rows(out, JIKO, ["hoiku", "kaigo", "kokyo", "chiiki", "b02", "b31"])
        b02 = [(r["jiko"], r["hani"], r["yomi"], r["chu"]) for r in rows if r["jiko"] == "b02-k1"]
        self.assertEqual(b02, [("b02-k1", "sp:0000003851_20170313_0043/2", "一致", "迷いの印：読み手 b。字は議第19号の話：読み手 b"),
                               ("b02-k1", "sp:0000003851_20170313_0043/3", "1回だけ",
                                "読み手 b だけが付けた。迷いの印：読み手 b。字は議第19号の話：読み手 b")])
        self.assertTrue(all(r["n"] == "議第18号" for r in rows))
        self.assertEqual([r["theme"] for r in rows], ["hoiku", "chiiki", "b02", "b02", "b02"])
        self.assertEqual(st.ji_of_chu(b02[0][3]), ["議第19号"])
        # 資料と出来事は、段落が重なる事項の行のテーマ。重ならなければ、もう1人の読み手の行。それも無ければ入れない
        kn = [dict(question=Q, gian="議第18号", aite="提言", hani="sp:0000003851_20170313_0043/7", yomite="b", taba=0),
              dict(question=Q, gian="議第18号", aite="計画", hani="sp:0000003851_20170313_0043/3", yomite="a", taba=0),
              dict(question=Q, gian="議第18号", aite="x", hani="sp:0000003851_20170313_0043/20", yomite="a", taba=0)]
        wari, nashi = st.konkyo_wariate(dict(konkyo=kn), out)
        self.assertEqual({k: [r["aite"] for r in v] for k, v in wari.items()}, {"hoiku": ["提言"], "b02": ["計画"]})
        self.assertEqual(nashi, 1)

    def test_check_kouho(self):
        yomi = dict(kouho=[ko("a", "02", "給食の話", "sp:x/1"), ko("a", "", "国保", "sp:x/1")])
        rows = [dict(bunya="02", namae="給食の話", saki="b02-05", chu=""), dict(bunya="", namae="国保", saki="wadai-kokuho", chu=""),
                dict(bunya="02", namae="無い名前", saki="", chu=""), dict(bunya="2", namae="給食", saki="zzz", chu="")]
        bad = st.check_kouho(rows, yomi, {"b02-05"}, {"wadai-kokuho"})
        self.assertEqual(len(bad), 4)
        self.assertTrue(any("bunya が 01〜34" in b for b in bad))
        self.assertTrue(any("saki が事項の表にも" in b for b in bad))
        self.assertTrue(any("「無い名前」" in b and "読み取りの結果に無い" in b for b in bad))
        self.assertTrue(any("「給食」" in b for b in bad))


class TestZairyo(unittest.TestCase):
    """材料の記録と照合（SCHEMA.md 7.10 の「台帳が直った区切りの読み直し」。2026-11-28）。"""
    Q1, Q2 = "sq:0000003851_20170313_0005", "sq:0000003851_20170313_0043"

    def zr(self, n, q, text):
        return dict(taba=str(n), question=q, ban="4e59a70", sha256=st.sha256_of(text))

    def test_tsukau(self):
        self.assertEqual(st.tsukau([[self.Q1, self.Q2], [self.Q2]]), {self.Q1: 0, self.Q2: 1})
        with self.assertRaises(st.ShitsugiError):
            st.tsukau([[self.Q1, self.Q1]])

    def test_check_zairyo(self):
        taba = [[self.Q1, self.Q2], [self.Q2]]
        texts = {"0000003851_20170313_0005": "本文1", "0000003851_20170313_0043": "本文2（直した台帳）"}
        ok = [self.zr(0, self.Q1, "本文1"), self.zr(0, self.Q2, "本文2"), self.zr(1, self.Q2, "本文2（直した台帳）")]
        bad, tw = st.check_zairyo(taba, ok, texts)
        self.assertEqual((bad, tw), ([], [(0, self.Q2)]))
        # 使う読み取りの材料が、作り直した材料と違う（入力の台帳が変わった）
        bad, _ = st.check_zairyo(taba, ok[:2] + [self.zr(1, self.Q2, "本文2")], texts)
        self.assertEqual(len(bad), 1)
        self.assertIn("読み直しが要る", bad[0])
        # 材料の変わっていない区切りを、後の束で読み直した
        bad, _ = st.check_zairyo([[self.Q1], [self.Q1]], [self.zr(0, self.Q1, "本文1"), self.zr(1, self.Q1, "本文1")], texts)
        self.assertEqual(len(bad), 1)
        self.assertIn("2回読ませた", bad[0])
        # 記録の行が足りない、余る
        bad, _ = st.check_zairyo(taba, ok[:2] + [self.zr(2, self.Q1, "本文1")], texts)
        self.assertTrue(any("行が無い" in b for b in bad) and any("taba.json に無い" in b for b in bad))

    def test_check_musubi(self):
        qp = {"0000003851_20170313_0043": {("0000003851_20170313_0043", 2): {"議第18号"},
                                           ("0000003851_20170313_0043", 3): {"議第19号"}}}
        yomi = dict(shudai=[sh("a", "確かな学力の育成", "sp:0000003851_20170313_0043/2"),
                            sh("b", "確かな学力の育成", "sp:0000003851_20170313_0043/2-3")])
        bad = st.check_musubi(yomi, qp)
        self.assertEqual(len(bad), 1)
        self.assertIn("0000003851_20170313_0043/3", bad[0])


class TestRepo(unittest.TestCase):
    def test_repo(self):
        try:
            inp = inputs.Inputs()
        except inputs.InputError:
            raise unittest.SkipTest("lock の版の入力が無い")
        x = st.tsukuru(inp)
        self.assertEqual(len(x["qs"]), 520)
        sh_, kn = x["shudai"], x["konkyo"]
        self.assertEqual((len(sh_), sum(r["yomi"] == "一致" for r in sh_)), (5645, 3490))   # 2026-12-13：①⑱㉜の基本施策そのものの論点（7.9）に、読み手の行が付いた（310。一致 209）。前は (5335, 3281)。 読み直しの前は (5209, 3256)。読み直し（その2。2026-11-29）の前は (5128, 3216)
        self.assertEqual(len({(r["question"], r["n"]) for r in sh_}), 1012)   # 読み直しの前は 1027。読み直し（その2）の前は 1010
        self.assertEqual(len(kn), 792)   # 2026-12-13：①⑱㉜の基本施策そのものの論点に付いた質疑が取り上げた資料と出来事の行（17）。前は 775。 読み直しの前は 798。読み直し（その2）の前は 810
        self.assertEqual(sum(bool(st.ji_of_chu(r["chu"])) for r in sh_), 20)   # 2026-12-13：①⑱㉜の基本施策そのものの論点に付いた行のうち2つに、字は別の議案の話と書いた読み手がいる。前は 18。 読み直しの前は 234。読み直し（その2）の前は 16
        # 入れなかった読み手の行（2026-11-28）：中心の分野①⑱㉜の基本施策の行、分野に無い話題、入れ先なし
        self.assertEqual({k: sum(v.values()) for k, v in x["nai"].items()}, dict(kihon_nashi=0, wadai=182, nashi=149))   # 2026-12-13：①⑱㉜の基本施策そのものの論点（7.9）ができたので、基本施策の行の置き先ができた（読み手の行 441 → 0。まとめて 310 行）。前は 441。 読み直しの前は 493、200、141。読み直し（その2）の前は 450、192、141
        self.assertEqual(len(x["nai"]["nashi"]), 23)   # 読み直しの前は 14。読み直し（その2）の前は 16
        # 台帳が直った区切りの読み直し（2026-11-28）：36区切りを束72〜79で読み直し、前の束（31）のその区切りの読みは使わない
        # 読み直し（その2。2026-11-29）：87区切りを束80〜94で読み直した。前は (36, 31)
        self.assertEqual((len(x["tsukawanai"]), len({n for n, _ in x["tsukawanai"]})), (123, 60))
        # 題は、議案の番号と、議案の一覧の、その会議の題（12月の決算の議案は、番号ごとの題）
        self.assertEqual(st.dai(inp, "sq:0000003851_20170313_0043", "議第18号"), "議第18号 平成２９年度日野町一般会計予算")
        self.assertEqual(st.dai(inp, "sq:0000004466_20181213_0182", "議第91号"), "議第91号 平成３０年度日野町一般会計補正予算（第４号）")
        self.assertEqual(st.dai(inp, "sq:0000004268_8.22gijiroku_0013", "議題外"), "議題外")
        # sid が日付で始まらない区切り（71）は、会議録の索引の発言の日
        self.assertEqual(inputs.hatsugen_hi("0000005484_11gijiroku_0010"), "2020-11-27")


if __name__ == "__main__":
    unittest.main()
