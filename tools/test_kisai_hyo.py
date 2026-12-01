"""tools/kisai_hyo.py のテスト（SCHEMA.md 7.13 の「表とグラフの字の並び」。2026-12-01）。"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import inputs  # noqa: E402
import kisai as ks  # noqa: E402
import kisai_hyo as kh  # noqa: E402

# 第３期日野町子ども・子育て支援事業計画の81ページ（段落1〜20）の、もとの資料の文字の行
HOIKU113 = """（16）妊婦等包括相談支援事業
【量の見込みの考え方】
将来の０歳人口に対して、各２回の面談を基本として実施することを見込んでいます。ただ
し、３回以上の面談を希望される場合も想定した見込み数としています。
【提供体制・確保方策の考え方】
妊婦等に対し面談を行うことで、心身の状況や環境等の把握を行いつつ、必要とする方への
情報の提供や相談、その他の必要な支援を行います。
単位
2025 年
（R7）
2026 年
（R8）
2027 年
（R9）
2028 年
（R10）
2029 年
（R11）
０歳人口推計 人 121 119 116 114 112
①量の見込み
利用人数 人 121 119 116 114 112
１人当たり面談
回数
回 2.1 2.1 2.1 2.1 2.1
面談回数合計 回 254 250 244 239 235
②確保方策
子ども家庭セン
ター
回 254 250 244 239 235
上記以外 回 0 0 0 0 0
不足分（②－①） 0 0 0 0 0""".split("\n")


class TestGyo(unittest.TestCase):
    def test_shu(self):
        k = kh.gyo_shu(["０歳人口推計 人 121 119 116 114 112", "①量の見込み", "2025 年（R7）2026 年（R8）2027 年（R9）",
                        "将来の０歳人口に対して、見込んでいます。", "平成 27 年 推計値 平成 32 年 推計値 平成 37 年 推計値 備考",
                        "町では、平成27年、平成28年、平成29年に、地域の方と話し合いを重ねてきたところであり、引き続き",
                        "事業の対象の方の範囲と方法について、関係する機関との協議を進め"])
        self.assertEqual(k, [kh.HYO, kh.MIJIKAI, kh.HYO, kh.BUN, kh.HYO, kh.BUN, kh.BUN])

    def test_bun_tsuzuki(self):
        # 「。」のある行の前に折り返された短い行は、同じ文（幅の狭い所とルビ）。後ろへの続きも同じ
        k = kh.gyo_shu(["健全施設が一気に減る", "ことから、多額の", "費用が必要です。ただ", "し、平準化します", "123 456 789"])
        self.assertEqual(k, [kh.BUN, kh.BUN, kh.BUN, kh.BUN, kh.HYO])

    def test_hoiku113(self):
        # 表の部分は「単位」の行から最後の行まで。前の文と見出しは残る（数を含む文も消さない）
        self.assertEqual(kh.narabi(HOIKU113), [(7, len(HOIKU113) - 1)])
        self.assertEqual(len(kh.narabi_kazu(HOIKU113[7:])), 35)

    def test_hashi(self):
        # 最初の手がかりの行より前の見出しの行と、それより前の行は、並びに入れない（表の題を残す）
        L = ["図表 2-13 世帯数の推計", "（単位：人）", "区分", "R2 R3 R4", "A 1 2 3", "【考え方】"]
        self.assertEqual(kh.narabi(L), [(2, 4)])

    def test_sho_index(self):
        # 縦書きの章のつまみ（1字の行と1桁の数）は、並びにしない
        L = ["序", "章", "第", "１", "章", "第", "２", "章", "第", "３", "章"]
        self.assertEqual(kh.narabi(L), [])

    def test_graph(self):
        # グラフの目盛り（数だけの行）は並び
        L = ["0", "500", "1,000", "1,500", "（百万円）"]
        self.assertEqual(kh.narabi(L), [(0, 4)])

    def test_bun_nokosu(self):
        # 数を含む文は並びにしない
        L = ["利用人数は、121人から112人に減る見込みです。", "引き続き実施します。"]
        self.assertEqual(kh.narabi(L), [])

    def test_kazu(self):
        self.assertEqual([kh.kazu(v) for v in ("1,234", "△5", "12.5％", "2.10", "R7", "―")],
                         ["1234", "-5", "12.5", "2.1", None, None])


class TestMusubu(unittest.TestCase):
    def setUp(self):
        self.c = [dict(kazu={"1", "2", "3", "4"}), dict(kazu={"5", "6", "7", "8"}), dict(kazu={"9"})]

    def test_hitotsu(self):
        self.assertEqual(kh.musubu(["1", "2", "3", "4"], self.c, []), ([0], False))

    def test_futatsu(self):
        # 1つの並びに2つの表の字がまじるとき（どちらも1割以上に当たる）
        self.assertEqual(kh.musubu(["1", "5", "2", "6", "3", "7"], self.c, []), ([0, 1], False))

    def test_tarinai(self):
        # 9割に届かない並びは、表にしない
        self.assertEqual(kh.musubu(["1", "2", "3", "100"], self.c, []), ([], False))
        # 数が3つ未満の並びは、表にしない
        self.assertEqual(kh.musubu(["1", "2"], self.c, []), ([], False))

    def test_mae(self):
        # 同じ記述で前に出した表だけで9割以上なら、表を2回出さない
        self.assertEqual(kh.musubu(["1", "2", "3"], self.c, [0]), ([0], True))


class TestNyuryoku(unittest.TestCase):
    """lock の版の入力で確認する。"""

    @classmethod
    def setUpClass(cls):
        cls.inp = inputs.Inputs()
        out, _ = ks.kijutsu(cls.inp, ks.read(), ks.bunsho_hiduke(), ks.wariate_set())
        cls.by = {(x["source"], x["hani"], x["jiko"]): x for x in out}

    def test_hoiku113(self):
        # 照合の済んだ表（kodomo.json の tab ryo のブロック34）に結び付き、表組になる。前の文は残る
        x = self.by[("pt:kodomo/honpen/81", "1-20", "hoiku113")]
        b = kh.bunkatsu(self.inp, x)
        self.assertEqual([t["key"] for t in b.hyo], [("kodomo", "ryo", 34)])
        self.assertEqual(b.hyo[0]["dai"], "(16)妊婦等包括相談支援事業【新規】")
        self.assertEqual(b.hyo[0]["head"], ["項目", "単位", "R7", "R8", "R9", "R10", "R11"])
        self.assertEqual(b.hyo[0]["rows"][0], ["0歳人口推計", "人", "121", "119", "116", "114", "112"])
        self.assertEqual((b.n_hyo_narabi, b.n_link), (1, 0))
        self.assertEqual(b.paras[5], [("hyo", 0, True)])
        self.assertEqual(b.paras[0], ["（16）妊婦等包括相談支援事業"])
        self.assertTrue(all(p == [] for p in b.paras[6:]))
        self.assertEqual(kh.nokori_narabi(b), [])

    def test_link_dake(self):
        # 第２期の実績の表（照合の済んだ表が無い）。記述の全部が並びのときも、文に替えて記述は残す
        x = self.by[("pt:kodomo/honpen/25", "9", "hoiku25")]
        b = kh.bunkatsu(self.inp, x)
        self.assertEqual((b.hyo, b.n_link), ([], 1))
        self.assertEqual(b.paras, [[("link",)]])

    def test_shihyo_kawaranai(self):
        # 指標の表の記述（hyo が 1）は替えない
        x = next(x for x in self.by.values() if x["hyo"])
        self.assertIsNone(kh.bunkatsu(self.inp, x))


if __name__ == "__main__":
    unittest.main()
