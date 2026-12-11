"""tools/kisai_hyo.py のテスト（SCHEMA.md 7.13 の「表とグラフの字の並び」と「資料の表の層」。2026-12-01。「数だけの行の続き」。2026-12-03）。"""
import contextlib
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


class TestSou(unittest.TestCase):
    """資料の表の層の結び付け（SCHEMA.md 7.13 の「資料の表の層」）。"""

    def gyo(self, lines):
        return [kh.sou_gyo(l) for l in lines]

    def test_jun_towanai(self):
        # 欄の字の順は問わない（グラフの値が項目の名前より先に並ぶ）。8割以上が入る、いちばん短い範囲
        lines = ["前の文です。", "8.71", "8.48", "7.82", "豊郷町", "甲良町", "高島市", "（㎡/人）", "後の文です。"]
        ran = ["豊郷町", "甲良町", "高島市", "8.71", "8.48", "7.82"]
        a, z, _, _ = kh.sou_musubu(self.gyo(lines), [False] * len(lines), ran)
        self.assertEqual((a, z), (1, 6))

    def test_suji_sakai(self):
        # 数字と数字の間の区切りはまたがない（「1 1」は「11」に当たらない）。数字で始まる欄は、前が数字でない所
        g = self.gyo(["1 1 2019"])
        self.assertIsNone(kh.ran_re("11").search(g[0]))
        self.assertIsNone(kh.ran_re("19").search(g[0]))
        self.assertIsNotNone(kh.ran_re("2019").search(g[0]))

    def test_gyo_matagu(self):
        # 欄の字が2行にまたがる（「2020年度」と「（R2）」）。区切り1つをまたいでよい。またがる行はまとめて範囲に入る
        lines = ["2020年度", "（R2）", "2021年度", "（R3）", "量の 見込 62 63", "実績値 0 0", "次の表の文です。"]
        ran = ["2020年度（R2）", "2021年度（R3）", "量の見込", "62", "63", "実績値", "0", "0"]
        a, z, _, _ = kh.sou_musubu(self.gyo(lines), [False] * len(lines), ran)
        self.assertEqual((a, z), (0, 5))

    def test_tarinai(self):
        # 8割に届かなければ結び付かない
        lines = ["豊郷町", "甲良町", "ほかの字"]
        self.assertIsNone(kh.sou_musubu(self.gyo(lines), [False] * 3, ["豊郷町", "甲良町", "高島市", "8.71", "8.48"]))

    def test_tsukatta(self):
        # 前の表が使った行は、後の表に使わない
        lines = ["A B", "1 2", "A B", "3 4"]
        a, z, _, _ = kh.sou_musubu(self.gyo(lines), [True, True, False, False], ["A", "B", "3", "4"])
        self.assertEqual((a, z), (2, 3))

    def test_koyu(self):
        # 固有の欄の字（2026-12-10）：範囲に、その表の固有の欄の字が1つ以上無ければ結び付かない。同じ見出しの、となりの表の行に当たらない
        lines = ["基本方針 Ⅰ", "施策 1", "事業 【事業 5】", "スケジュール 令和6年度 令和7年度", "事業5の文です。",
                 "基本方針 Ⅰ", "施策 1", "事業 【事業 6】", "スケジュール 令和6年度 令和7年度"]
        ran = ["基本方針", "Ⅰ", "施策", "1", "事業", "【事業 6】", "スケジュール", "令和6年度", "令和7年度"]
        # 条件が無ければ、前の行（事業5）の範囲に当たる
        a, z, _, _ = kh.sou_musubu(self.gyo(lines), [False] * len(lines), ran)
        self.assertEqual((a, z), (0, 3))
        a, z, _, _ = kh.sou_musubu(self.gyo(lines), [False] * len(lines), ran, frozenset({"【事業 6】"}))
        self.assertEqual((a, z), (5, 8))
        # ほかの表と共通の見出しの字だけの行は、固有の欄の字の条件があれば、その表の欄の字だけの行にしない
        ran = sorted(ran, key=lambda c: (-len(kh.sou_ji(c)), c))   # ran_narabi と同じ、長い順
        self.assertTrue(kh.ran_dake("基本方針 Ⅰ", ran))
        self.assertFalse(kh.ran_dake("基本方針 Ⅰ", ran, frozenset({"【事業 6】"})))
        self.assertTrue(kh.ran_dake("事業 【事業 6】", ran, frozenset({"【事業 6】"})))

    def test_midashi_hitotsu(self):
        # 見出しの行が2行：列ごとに、上の行から「／」でつなぐ。結合に覆われた欄は、左上の欄の字。すぐ前と同じ字は1つ
        t = dict(masu=[["", "人口", "", "率"], ["", "男", "女", ""], ["町", "1", "2", "3%"]],
                 ketsugo=[[0, 1, 1, 2], [0, 3, 2, 1]], mg=2, mitei={(2, 2)})
        head, rows, migi = kh.midashi_hitotsu(t, "〔未確定〕")
        self.assertEqual(head, ["", "人口／男", "人口／女", "率"])
        self.assertEqual(rows, [["町", "1", "〔未確定〕", "3%"]])
        self.assertEqual(migi, [False, True, False, True])

    def test_suji(self):
        self.assertEqual(kh.suji("１,234人 2.50％"), ["1234", "2.5"])

    def test_memori(self):
        # グラフの軸の目盛りの行：数と単位だけが3つ以上、小さい順。数を含む文や、表の行は当たらない
        self.assertTrue(kh.memori("0人5,000人10,000人15,000人20,000人25,000人"))
        self.assertTrue(kh.memori("0 20 40 60 80 100"))
        self.assertFalse(kh.memori("121 119 116 114 112"))
        self.assertFalse(kh.memori("令和５年度には 3,531 人となっています。"))
        self.assertFalse(kh.memori("0 20"))

    def test_memori_hani(self):
        # 範囲のすぐ前の目盛りの行は、範囲に入れて除く（bunkatsu_sou。ここでは決まりの関数だけを確認する）
        lines = ["文です。", "0人5,000人10,000人", "A", "B", "1", "2"]
        self.assertEqual([kh.memori(l) for l in lines], [False, True, False, False, False, False])

    def test_mitei_ooi(self):
        # 見出しより下の欄の半分以上が未確定なら、表組にしない
        t = dict(masu=[["", "R1", "R2"], ["A", "", ""], ["B", "3", ""]], mg=1, mitei={(1, 1), (1, 2), (2, 2)})
        self.assertTrue(kh.mitei_ooi(t))
        t["mitei"] = {(1, 1)}
        t["masu"][1][2] = "4"
        t["masu"][2][2] = "5"
        self.assertFalse(kh.mitei_ooi(t))


class TestKazuOoi(unittest.TestCase):
    """数の多い行の続き（SCHEMA.md 7.13。検査と、層に足すページの一覧にだけ使う。2026-12-02）。"""

    # 日野町橋梁長寿命化修繕計画（第3期）11ページ（pt:kyoryo/keikaku/11）の、もとの資料の文字の行
    KYORYO11 = ["表 1-2 第 2 期長寿命化修繕計画（橋長 15m 未満、H30 年度策定）に基づいた橋梁の措置に関する補修",
                "3 0164 日枝橋 9.50 1938 鋼橋 III 1 計画 3,810 9,842 調査設計委託：R1",
                "調査設計工事",
                "4 0087 落合橋 8.00 1955 PC橋 III 2 計画 7,235 調査設計委託：R1",
                "第 2 期計画では、橋長 15m 以上の 44 橋のうち、優先順位 1 の橋梁は"]

    def test_gyo(self):
        # 名前と数が交じる表の行は数の多い行。表とグラフの字の並びの表の行（数が空白で3つ以上続く行）には当たらない
        self.assertTrue(kh.kazu_ooi(self.KYORYO11[1]))
        self.assertNotEqual(kh._shu1(self.KYORYO11[1]), kh.HYO)
        # 数を含む文の行（助詞が2字以上）と、「。」を含む行は当たらない
        self.assertFalse(kh.kazu_ooi("令和 6 年 3 月末時点においては、全 2 橋の補修対策を完了して"))
        self.assertFalse(kh.kazu_ooi(self.KYORYO11[4]))
        self.assertFalse(kh.kazu_ooi("1 0003 西の口橋 18.70 1982 PC橋。"))

    def test_tsuzuki(self):
        # 2行の数の多い行が、20字以下の行をはさんで続く。前の題と後ろの文の行は入れない
        self.assertEqual(kh.kazu_ooi_tsuzuki(self.KYORYO11), [(1, 3)])
        # 数の多い行が1行だけなら、続きにしない
        self.assertEqual(kh.kazu_ooi_tsuzuki(self.KYORYO11[:2] + self.KYORYO11[4:]), [])


class TestSudake(unittest.TestCase):
    """数だけの行の続き（SCHEMA.md 7.13。2026-12-03）。"""

    # 第2次日野町水道ビジョン42ページ（pt:suido2/honpen/42）の段落6の、もとの資料の文字の行（グラフの目盛りと年の字の一部を省いた）
    SUIDO42 = ["老朽化資産 法定耐用年数の 1.5 倍以上", "0", "500", "1,000", "2018", "（H30）", "2023", "（R5）",
               "（", "百", "万", "円", "）", "資産の健全度（管路を除く構築物及び設備）", "老朽化資産 経年化資産 健全資産",
               "0", "50", "100", "2018", "（H30）", "布", "設", "延", "長", "（", "㎞", "）", "管路の健全度",
               "健全施設（青色の棒グラフ）が一気に減", "ることから、一度に多額の更新費用が必", "要になる。"]

    def test_gyo(self):
        # 数だけ（桁区切り、小数、％）か、年の字だけの行
        for l in ["0", "1,500", "18.1％", " 40.0% ", "2018", "（H30）", "(令和 5 年度)", "令和5年度", "R40"]:
            self.assertTrue(kh.sudake_gyo(l), l)
        for l in ["", "（", "百", "20 年後に", "1.5 倍", "令和 5 年度には", "管路の健全度", "38ページ"]:
            self.assertFalse(kh.sudake_gyo(l), l)
        # グラフの字の行（「。」を含まない3字以下の行。見出しの行を除く）と、凡例の行（「。」を含まない20字以下の行）
        self.assertTrue(kh.graph_ji_gyo("（"))
        self.assertTrue(kh.graph_ji_gyo("㎞"))
        self.assertFalse(kh.graph_ji_gyo("る。"))
        self.assertFalse(kh.graph_ji_gyo("(1)"))
        self.assertTrue(kh.hanrei_gyo("老朽化資産 経年化資産 健全資産"))
        self.assertFalse(kh.hanrei_gyo("要になる。"))

    def test_tsuzuki(self):
        # 2つの続きは、あいだの単位の字の行と凡例の行と一緒に1つになり、後ろの単位の字の行（布設延長（㎞））まで入る。
        # 前の凡例の行、後ろのグラフの題の行と文の行は入れない
        self.assertEqual(kh.sudake_tsuzuki(self.SUIDO42), [(1, 26)])
        # 数だけの行が2行だけなら、続きにしない
        self.assertEqual(kh.sudake_tsuzuki(["健全度", "0", "500", "管路の健全度"]), [])
        self.assertEqual(kh.sudake_tsuzuki(["水道資産の健全度", "0", "500", "1,000", "管路の健全度"]), [(1, 3)])
        # あいだに文の行があれば、別の続き
        self.assertEqual(kh.sudake_tsuzuki(["0", "50", "100", "増えます。", "0", "50", "100"]), [(0, 2), (4, 6)])
        # 数の多い行の続きと表とグラフの字の並びは、1行に数が1つずつの形に当たらない
        self.assertEqual(kh.kazu_ooi_tsuzuki(self.SUIDO42), [])


class TestYajirushi(unittest.TestCase):
    """スケジュールの矢印（SCHEMA.md 7.13。2026-12-11）：人が確認した読み（yomite が hito）だけを、(矢印の字, 期間の字) にする。"""
    MASU = [["スケジュール", "令和６年度", "令和７年度", "令和 10 年度"], ["", "", "", ""]]
    MOJI = kh.sou_ji("スケジュール 令和６年度 令和７年度 令和 10 年度 通勤バスＷＧ（継続） 運賃体系の見直し")

    def h(self, *note):
        return dict(n=1, masu=self.MASU, note=list(note))

    def test_yomu(self):
        h = self.h(dict(shu="yajirushi", ji="矢印の字：通勤バスＷＧ（継続）（令和６年度から令和 10 年度のあたり）", yomite="a"),
                   dict(shu="yajirushi", ji="矢印の字：通勤バスＷＧ（継続）（令和６年度から令和 10 年度）", yomite="hito"),
                   dict(shu="yajirushi", ji="矢印の字：運賃体系の見直し（令和７年度）", yomite="hito"),
                   dict(shu="wakare", gyo=1, retsu=1, a="x", b="y", saiyo="x"))
        self.assertEqual(kh.yajirushi_hito(h, self.MOJI, "p"),
                         [("通勤バスＷＧ（継続）", "令和６年度から令和 10 年度"), ("運賃体系の見直し", "令和７年度")])
        self.assertEqual(kh.yajirushi_hito(self.h(), self.MOJI, "p"), [])

    def test_tomaru(self):
        for ji in ("通勤バスＷＧ（継続）（令和６年度）",                     # 「矢印の字：」が無い
                   "矢印の字：通勤バスＷＧ（継続）（令和８年度）",            # 年度の字が表の欄に無い
                   "矢印の字：通勤バスＷＧ（継続）（令和６年度から令和９年度）",
                   "矢印の字：通学バス（令和６年度）"):                       # 矢印の字がもとの資料の文字に無い
            with self.assertRaises(SystemExit, msg=ji):
                kh.yajirushi_hito(self.h(dict(shu="yajirushi", ji=ji, yomite="hito")), self.MOJI, "p")


@contextlib.contextmanager
def keisan():
    """対応の表（taio/kisai-hyo.tsv）を使わずに替える（計算の決まりを見るテスト。計算の決まりは、対応の表に記録の無い記述と、2人の読みが
    分かれた記述で使う。SCHEMA.md 7.13 の「出す表の決め方」の (d)）。2026-12-11 に、交通計画のほかの資料の記述も対応の表に入れたため。"""
    moto = kh.taio_kijutsu
    kh.taio_kijutsu = lambda path=kh.TAIO_PATH: {}
    kh._CACHE.clear()
    try:
        yield
    finally:
        kh.taio_kijutsu = moto
        kh._CACHE.clear()


class TestNyuryoku(unittest.TestCase):
    """lock の版の入力で確認する。"""

    @classmethod
    def setUpClass(cls):
        cls.inp = inputs.Inputs()
        out, _ = ks.kijutsu(cls.inp, ks.read(), ks.bunsho_hiduke(), ks.wariate_set())
        cls.by = {(x["source"], x["hani"], x["jiko"]): x for x in out}

    def test_hani_ni_ireru(self):
        # 範囲の前と後ろの行（SCHEMA.md 7.13。2026-12-02）：数がすべて表の欄の中の数にある行と、題・単位・注の字の行は入れる。
        # 文の切れ端と、表に無い数を含む行は入れない
        t = dict(suji={"0", "0.2", "51.7"}, dai="主な容器の量の見込み", tani="", chu=["※小数点第2位以下は四捨五入"])
        self.assertTrue(kh.hani_ni_ireru("0.2t 0t 0.2t 0t", t))
        self.assertTrue(kh.hani_ni_ireru("※小数点第2位以下は", t))
        self.assertFalse(kh.hani_ni_ireru("0.3t 0t", t))
        self.assertFalse(kh.hani_ni_ireru("令和 0 年度には、0.2 トンの見込みであり", t))

    def test_dasanai_tokutei7(self):
        # 表組にしない表のあるページ（特定事業主行動計画7ページ。育児休業の取得期間分布状況などの2つの表は、読み手の1人だけが表として
        # 起こしたので yojin で、欄を持たない）：数の多い行の続きは、もとの資料のページへの文になり、残らない
        tabs = kh.sou_hyo_of(self.inp, "pt:tokutei-jigyo/honpen/7")
        self.assertTrue(any(kh.dasanai_hyo(t) for t in tabs))
        x = [v for k, v in self.by.items() if k[0] == "pt:tokutei-jigyo/honpen/7" and k[1] == "4-10"][0]
        with keisan():
            b = kh.bunkatsu(self.inp, x)
        self.assertGreater(b.dasanai, 0)
        self.assertEqual([r for ls in b.nokori for r in kh.kazu_ooi_tsuzuki(ls)], [])

    def test_kyoryo11_hani(self):
        # 範囲の前と後ろの行（SCHEMA.md 7.13）：橋梁長寿命化修繕計画11ページの表 1-2（92行の表の続き）は、架設年の欄が取り出した文字で
        # 別の行に分かれていても、表の終わりの行まで範囲に入り、数の多い行の続きが残らない
        x = [v for k, v in self.by.items() if k[0] == "pt:kyoryo/keikaku/11" and k[1] == "1-53"][0]
        b = kh.bunkatsu(self.inp, x)
        self.assertEqual(len(b.hyo), 1)
        self.assertEqual([r for ls in b.nokori for r in kh.kazu_ooi_tsuzuki(ls)], [])
        self.assertFalse(kh.kakeru_gyo("また、"))
        self.assertTrue(kh.kakeru_gyo("(推定) 調査設計"))

    def test_page_ran(self):
        # 記述が表の一部だけを含むとき（SCHEMA.md 7.13。2026-12-02）：子ども・子育て支援事業計画72ページの記述 38-48 は、
        # 記述の行だけでは表に結び付かず、ページの全部の行で決めた範囲で、表組になる
        x = [v for k, v in self.by.items() if k[0] == "pt:kodomo/honpen/72" and k[1] == "38-48"][0]
        with keisan():
            b = kh.bunkatsu(self.inp, x)
        self.assertEqual(b.page, 1)
        self.assertEqual(len(b.hyo), 1)
        self.assertEqual([r for ls in b.nokori for r in kh.kazu_ooi_tsuzuki(ls)], [])

    def test_dewanai(self):
        # 表ではない行の表（teigi/hyo-dewanai.tsv）：どの行も、資料のページの ID と字があり、字は照合の字（空白を除く）で持つ
        dw = kh.dewanai()
        self.assertGreater(len(dw), 0)
        for shiryo, gyo in dw:
            self.assertTrue(shiryo.startswith("pt:"))
            self.assertEqual(gyo, kh.sou_ji(gyo))

    def test_sou_kara(self):
        # 層で読んで表もグラフも図も無かったページ（森林整備計画11ページ）は、数の多い行の続きの検査で通す。
        # 表のあるページ（橋梁長寿命化修繕計画11ページ）と、層のファイルが無いページは通さない
        self.assertTrue(kh.sou_kara(self.inp, "pt:shinrin/honpen/11"))
        self.assertFalse(kh.sou_kara(self.inp, "pt:kyoryo/keikaku/11"))
        self.assertFalse(kh.sou_kara(self.inp, "pt:bosai/honpen-01/118"))

    def test_hoiku113(self):
        # 資料の表の層のファイルのあるページ（SCHEMA.md 7.13 の「資料の表の層」）：層の表1に結び付き、表組になる。
        # 照合の済んだ計画の表（kodomo.json の tab ryo のブロック34）と数が合うので、icchi。前の文は残る
        x = self.by[("pt:kodomo/honpen/81", "1-20", "hoiku113")]
        b = kh.bunkatsu(self.inp, x)
        self.assertTrue(b.sou)
        self.assertEqual([t["key"] for t in b.hyo], [("kodomo", "honpen", 81, 1)])
        t = b.hyo[0]
        self.assertEqual((t["kind"], t["kihyo"], t["shurui"], t["icchi"]), ("sou", "ai2", "hyo", True))
        self.assertEqual(t["dai"], "（16）妊婦等包括相談支援事業")
        self.assertEqual(t["gazo"], "data/hyo_gazo/kodomo/honpen-p81-1.png")
        head, rows, migi = kh.midashi_hitotsu(t, "〔未確定〕")
        self.assertEqual(head, ["", "", "単位", "2025 年（R7）", "2026 年（R8）", "2027 年（R9）", "2028 年（R10）", "2029 年（R11）"])
        self.assertEqual(rows[0], ["０歳人口推計", "", "人", "121", "119", "116", "114", "112"])
        self.assertEqual(migi, [False, False, False, True, True, True, True, True])
        self.assertEqual((b.n_hyo_narabi, b.n_link, b.awanai), (1, 0, []))
        self.assertEqual(b.paras[5], [("hyo", 0, True)])
        self.assertEqual(b.paras[0], ["（16）妊婦等包括相談支援事業"])
        self.assertTrue(all(p == [] for p in b.paras[6:]))
        self.assertEqual(kh.nokori_narabi(b), [])
        self.assertEqual(kh.nokori_sou(b), [])

    def test_hoiku25_jun(self):
        # 層の表の順（n）と、取り出した文字の中の表の順が違うページ。5つの表が、どれも結び付き、出す表の並びは文字の順（応答の表組の順）
        x = self.by[("pt:kodomo/honpen/25", "9", "hoiku25")]
        b = kh.bunkatsu(self.inp, x)
        self.assertEqual(b.n_link, 0)
        self.assertEqual([g[1] for p in b.paras for g in p], [0, 1, 2, 3, 4])
        self.assertEqual([t["key"][3] for t in b.hyo], [1, 2, 5, 3, 4])

    def test_awanai(self):
        # 層の表と、照合の済んだ計画の表の数が合わない（計画の表の「1」が層の表に無い）。表組にせず、文にして画像を添える
        x = self.by[("pt:chiiki-fukushi4/honpen/12", "1-6", "kaigo49")]
        b = kh.bunkatsu(self.inp, x)
        self.assertEqual([t["key"][3] for t, _ in b.awanai], [2])
        self.assertNotIn(("chiiki-fukushi4", "honpen", 12, 2), [t["key"] for t in b.hyo])
        links = [g for p in b.paras for g in p if isinstance(g, tuple) and g[0] == "link"]
        self.assertIn("data/hyo_gazo/chiiki-fukushi4/honpen-p12-2.png", [z["path"] for g in links for z in g[1]])

    def test_mitei_ooi_bun(self):
        # 本体の欄の半分以上が未確定のグラフ（kodomo 10ページ）は表組にせず、文にして画像を添える
        x = self.by[("pt:kodomo/honpen/10", "3-6", "hoiku13")]
        b = kh.bunkatsu(self.inp, x)
        self.assertEqual([t["key"] for t in b.mitei_ooi], [("kodomo", "honpen", 10, 1)])
        self.assertNotIn(("kodomo", "honpen", 10, 1), [t["key"] for t in b.hyo])
        links = [g for p in b.paras for g in p if isinstance(g, tuple) and g[0] == "link"]
        self.assertIn("data/hyo_gazo/kodomo/honpen-p10-1.png", [z["path"] for g in links for z in g[1]])

    def test_keikaku_modosu(self):
        # 層のあるページで、層の表に結び付かない並びが照合の済んだ計画の表に結び付けば、その表組（優先の順の2つめ）。
        # 子ども・子育て支援事業計画75ページの記述 18-19 は、2026-12-02 から、ページの全部の行で決めた層の表の範囲に入り、層の表になる
        x = self.by[("pt:shogai-fukushi7/honpen/14", "1", "b19-61")]
        with keisan():
            b = kh.bunkatsu(self.inp, x)
        self.assertTrue(b.sou)
        self.assertEqual([t["key"] for t in b.hyo], [("shogai-fukushi7", "chiiki", 37)])
        self.assertIsNone(b.hyo[0].get("kind"))
        # 対応の表では、2人とも表1（要人確認で欄を持たない）を omo としたので、表組にできない表を出すことになり、対応の表を使わず
        # 計算のまま出す。照合の済んだ計画の表が、前と同じに出る（SCHEMA.md 7.13 の (f) の D。2026-12-11）
        b = kh.bunkatsu(self.inp, x)
        self.assertEqual((b.taio, b.dasu, b.taio_keisan), ("一致", None, True))
        self.assertEqual([t["key"] for t in b.hyo], [("shogai-fukushi7", "chiiki", 37)])
        x = self.by[("pt:kodomo/honpen/75", "18-19", "b03-01")]
        with keisan():
            b = kh.bunkatsu(self.inp, x)
        self.assertEqual([t["key"] for t in b.hyo], [("kodomo", "honpen", 75, 1)])
        self.assertEqual(b.page, 1)

    def test_link_dake(self):
        # 層のファイルの無いページ（第6次日野町総合計画を除く計画のページ）は、前の決まりのまま。並びが照合の済んだ表に結び付かなければ文
        found = None
        for x in self.by.values():
            b = kh.bunkatsu(self.inp, x)
            if b is not None and not b.sou and b.kawatta and not b.hyo:
                found = b
                break
        self.assertIsNotNone(found)
        self.assertTrue(all(g == ("link", ()) for p in found.paras for g in p if isinstance(g, tuple)))

    def kijutsu_ji(self, b):
        """Bunkatsu → (字をつないだもの, 出す表の key の並び, もとの資料のページへの文の数)。"""
        ji = "".join(g for p in b.paras for g in p if isinstance(g, str))
        hyo = [b.hyo[g[1]]["key"] for p in b.paras for g in p if isinstance(g, tuple) and g[0] == "hyo"]
        return ji, hyo, sum(1 for p in b.paras for g in p if isinstance(g, tuple) and g[0] == "link")

    def test_koutsu40(self):
        # 同じページに層の表が2つ以上あるとき（SCHEMA.md 7.13。2026-12-10）：日野町地域公共交通計画40ページは、欄の見出しが同じ形の表が
        # 3つ。記述の範囲 6-8（論点 b25-18。【事業 5】日野町営バスの運賃体系の見直しの事業内容）に、表3（【事業 6】通学定期券の購入補助の
        # 調査・研究）を付けない。表3の事業内容を含む記述（範囲 12-15）には、表3が付く。
        # 入力 4121cad（2026-12-11）で表1・2が人の確認（kihyo が hito）で欄を持つようになり、計算では範囲 6-8 に表1（【事業 4】）が付く
        # （記述の頭の、表1の実施主体の行が、表1の固有の欄の字のため）。2026-12-11 から、範囲 6-8 は対応の表で表2を出す（TestTaio）
        src = "pt:koutsu/honpen/40"
        t3 = [t for t in kh.sou_hyo_of(self.inp, src) if t["key"][3] == 3][0]
        self.assertEqual(kh.koyu_ran(self.inp, src, t3),
                         frozenset({"【事業 6】通学定期券の購入補助の調査・研究",
                                    "・公共交通を利用した通学の促進や進学後も定住を図ることを目的とした、通学定期券の購入に対する補助支援制度の導入について調査・研究する。"}))
        b = kh.bunkatsu(self.inp, self.by[(src, "6-8", "b25-18")])
        ji, hyo, n_link = self.kijutsu_ji(b)
        self.assertNotIn(t3["key"], hyo)
        self.assertIn("・日野町営バスなど地域公共交通ネットワークの再編にあわせて、対キロ区間制から均一制への運賃体系の見直しを行う。", ji)
        b = kh.bunkatsu(self.inp, self.by[(src, "12-15", "b25-44")])
        self.assertEqual(self.kijutsu_ji(b)[1], [t3["key"]])

    def test_koutsu39(self):
        # 日野町地域公共交通計画39ページの記述の範囲 9-13（論点 b25-24。チョイソコひのの本格運行への移行）に、表3（【事業 3】通学バスの
        # 持続可能な運行方法の検討・実施）を付けない。入力 4121cad（2026-12-11）で、表2（【事業 2】。人の確認）が付く
        src = "pt:koutsu/honpen/39"
        b = kh.bunkatsu(self.inp, self.by[(src, "9-13", "b25-24")])
        ji, hyo, n_link = self.kijutsu_ji(b)
        self.assertEqual((hyo, n_link), ([("koutsu", "honpen", 39, 2)], 0))
        self.assertIn("・令和５年度からＡＩオンデマンド交通の実証実験運行を行っている日野町営バス南比線・中山線沿線地域については、本格運行へ移行する。", ji)
        t2 = [t for t in kh.sou_hyo_of(self.inp, src) if t["key"][3] == 2][0]
        self.assertEqual(t2["kihyo"], "hito")

    def test_koutsu_yajirushi(self):
        # スケジュールの矢印（SCHEMA.md 7.13。2026-12-11）：日野町地域公共交通計画39〜45ページの工程の表19表に、人が確認した矢印が39。
        # kihyo が ai2 の表（40ページの表3）にもある。表の下の項目では、注のあと、未確定の欄の文と読みの文の前に出す
        import build_note as bn
        import build_suji
        src = "pt:koutsu/honpen/40"
        t = {t["key"][3]: t for t in kh.sou_hyo_of(self.inp, src)}
        self.assertEqual(t[1]["yajirushi"], [("通勤バスＷＧ（継続）", "令和６年度から令和 10 年度"),
                                             ("滋賀県等の取り組み、事業者のカーボンニュートラル推進の取り組みとの連携", "令和７年度から令和 10 年度")])
        self.assertEqual((t[3]["kihyo"], t[3]["yajirushi"]), ("ai2", [("補助支援制度導入の調査・研究", "令和６年度から令和 10 年度")]))
        n = [len(u["yajirushi"]) for p in range(39, 46) for u in kh.sou_hyo_of(self.inp, f"pt:koutsu/honpen/{p}") if u["yajirushi"]]
        self.assertEqual((len(n), sum(n)), (19, 39))
        D = build_suji.read_design()
        sita = [x.replace(bn.A, "").replace(bn.B, "") for x in bn.sou_shita(D, dict(t[1], icchi=False))]
        self.assertEqual(sita, ["スケジュールの矢印：通勤バスＷＧ（継続）（令和６年度から令和 10 年度）",
                                "スケジュールの矢印：滋賀県等の取り組み、事業者のカーボンニュートラル推進の取り組みとの連携（令和７年度から令和 10 年度）",
                                D.bun("kisai-sou-yajirushi-chu"), D.bun("kisai-sou-hito")])
        # 矢印の無い表には、矢印の文を出さない
        t0 = next(u for u in kh.sou_hyo_of(self.inp, "pt:suido2/honpen/42") if u["masu"])
        self.assertNotIn(D.bun("kisai-sou-yajirushi-chu"), bn.sou_shita(D, dict(t0, icchi=False)))

    def test_bosai31(self):
        # 記述の行で結び付ける表を先に決める（SCHEMA.md 7.13。2026-12-10）：日野町地域防災計画 第１編31ページの記述の範囲 15-22 は、
        # 南海トラフ巨大地震の表3の行。ページの全部の行で決めた頓宮断層の表2の範囲が、この行を使っていた
        b = kh.bunkatsu(self.inp, self.by[("pt:bosai/honpen-01/31", "15-22", "b23-04")])
        self.assertEqual(self.kijutsu_ji(b)[1], [("bosai", "honpen-01", 31, 3)])

    @keisan()
    def test_suido42(self):
        # 数だけの行の続き（SCHEMA.md 7.13。2026-12-03）：第2次日野町水道ビジョン42ページのグラフ2つは、層にあるが、グラフの中に数が
        # 無いので欄を持たない（shiga-hino-plans 4d7a3c3 で層に足した）。グラフの目盛りと年の字は、もとの資料のページへの文になり、
        # 凡例の表は表組になる。「。」のある文の行は残る
        src = "pt:suido2/honpen/42"
        sou = kh.sou_hyo_of(self.inp, src)
        self.assertEqual([(t["shurui"], bool(t["masu"])) for t in sou], [("graph", False), ("graph", False), ("hyo", True)])
        xs = [self.by[(src, h, j)] for h, j in (("6", "b27-03"), ("1-7", "b27-37"), ("1-12", "kokyo43"), ("1-12", "kokyo99"))]
        # 段落6（グラフ）を含まない記述は替わらない
        for k, v in self.by.items():
            if k[0] == src and v not in xs:
                self.assertEqual(kh.bunkatsu(self.inp, v).sudake, 0, k)
        for x in xs:
            b = kh.bunkatsu(self.inp, x)
            # 2つのグラフのあいだの凡例の行「老朽化資産 経年化資産 健全資産」は、表3（凡例の表）と共通の字だけの行（ページに2回ある）
            # なので、表3の字として除かず、凡例の行として、2つのグラフの字の並びが1つの並びになる（SCHEMA.md 7.13 の「同じページに
            # 層の表が2つ以上あるとき」。2026-12-10。前は並びが2つで、文を1つにまとめていた）
            self.assertEqual((b.sudake, b.n_link, len(b.hyo)), (1, 1, 1))
            self.assertTrue(b.kawatta)
            nokori = [l for ls in b.nokori for l in ls]
            self.assertEqual(kh.sudake_tsuzuki(nokori), [])
            self.assertNotIn("2018", nokori)
            self.assertNotIn("資産の健全度（管路を除く構築物及び設備）", nokori)
            # もとの資料のページへの文は1つ（前と同じ）
            self.assertEqual(sum(1 for p in b.paras for g in p if g == ("link", ())), 1)
            self.assertEqual(b.link_matometa, 0)
            self.assertEqual(b.paras[[i for i, p in enumerate(b.paras) if p and p[0] == ("hyo", 0, True)][0]][:3],
                             [("hyo", 0, True), ("link", ()), "管路の健全度老朽化管路 経年化管路 健全管路健全施設（青色の棒グラフ）が"
                              "一気に減ることから、一度に多額の更新費用が必要になる。"])
        x = self.by[(src, "1-12", "kokyo43")]
        b = kh.bunkatsu(self.inp, x)
        ji = "".join(g for p in b.paras for g in p if isinstance(g, str))
        self.assertIn("健全施設（青色の棒グラフ）が一気に減ることから、一度に多額の更新費用が必要になる。", ji)
        self.assertIn("経年化資産（黄色の棒グラフ）が増える割合を平均的に分けていく必要がある。", ji)
        self.assertIn("現状の水道施設をそのまま維持した場合の老朽化の進行は、以下のとおりです。", ji)
        # 範囲の外の見出しの行は残る
        self.assertEqual(b.paras[1], ["(1) 水道施設の健全度"])

    @keisan()
    def test_sudake_kensa_tomaru(self):
        # 検査（SCHEMA.md 7.13）：数だけの行の続きを替えなければ、検査は、そのページの4つの記述で止める
        src = "pt:suido2/honpen/42"
        moto_kijutsu, moto_nokori = kh.ks.kijutsu, kh.sudake_nokori
        try:
            kh.ks.kijutsu = lambda *a, **k: ([x for x in moto_kijutsu(*a, **k)[0] if x["source"] == src], None)
            kh.sudake_nokori = lambda *a, **k: []
            kh._CACHE.clear()
            c, bad = kh.kensa(self.inp)
        finally:
            kh.ks.kijutsu, kh.sudake_nokori = moto_kijutsu, moto_nokori
            kh._CACHE.clear()
        sd = [r for r in bad if r[3].startswith("数だけの行の続き：")]
        self.assertEqual(sorted(r[2] for r in sd if r[0] == src), ["b27-03", "b27-37", "kokyo43", "kokyo99"])
        self.assertEqual(c["数だけの行の続きが残る記述"], 4)
        self.assertEqual(c["数だけの行の続きが残るページ（層のファイルがある）"], 1)
        self.assertTrue(any(r[3].startswith("数だけの行の続き：0 / 50") for r in sd), sd[0][3])

    def test_link_matome(self):
        # もとの資料のページを示す文が続く所（SCHEMA.md 7.13。2026-12-03）：あいだに字も表も置かずに続く文は1つにする。
        # 段落の区切りをまたいでも続くとみる。あいだに字か表がある所は、まとめない
        g1, g2 = dict(key=("a", 1)), dict(key=("a", 2))
        L = lambda *g: ("link", tuple(g))
        self.assertEqual(kh.link_matome([[L(), L()]]), [[L()]])
        self.assertEqual(kh.link_matome([["字", L(g1)], [L(g2), "字"]]), [["字", L(g1, g2)], ["字"]])
        self.assertEqual(kh.link_matome([[L(g1), L(g1)]]), [[L(g1)]])
        self.assertEqual(kh.link_matome([[L(), "字", L()]]), [[L(), "字", L()]])
        self.assertEqual(kh.link_matome([[L(), ("hyo", 0, True), L()]]), [[L(), ("hyo", 0, True), L()]])
        self.assertEqual(kh.link_matome([[L()], ["字"], [L()]]), [[L()], ["字"], [L()]])
        self.assertEqual(kh.link_matome([[L(), "", L()]]), [[L(), ""]])
        self.assertEqual(kh.link_tsuzuki([[L(), L()], [L()], ["字", L()]]), 2)

    def test_shihyo_kawaranai(self):
        # 指標の表の記述（hyo が 1）は替えない
        x = next(x for x in self.by.values() if x["hyo"])
        self.assertIsNone(kh.bunkatsu(self.inp, x))



class TestTaio(unittest.TestCase):
    """記述と表の対応の表（taio/kisai-hyo.tsv。SCHEMA.md 7.13 の「記述と表の対応の表」。2026-12-11）。"""

    @classmethod
    def setUpClass(cls):
        cls.inp = inputs.Inputs()
        cls.out, _ = ks.kijutsu(cls.inp, ks.read(), ks.bunsho_hiduke(), ks.wariate_set())

    def b(self, src, hani):
        return kh.bunkatsu(self.inp, dict(source=src, hani=hani))

    def ji(self, b):
        return "".join(g for p in b.paras for g in p if isinstance(g, str))

    def hyo(self, b):
        return [b.hyo[g[1]]["key"][3] for p in b.paras for g in p if isinstance(g, tuple) and g[0] == "hyo"]

    def test_gyo_ji(self):
        self.assertEqual(kh.gyo_ji({5, 3, 4, 9, 11, 10}), "3-5,9-11")
        self.assertEqual(kh.gyo_ji(set()), "")
        self.assertEqual(kh.gyo_kazu("3-5,9"), {3, 4, 5, 9})
        for bad in ("5-3", "3,4", "0", "a"):
            with self.assertRaises(ValueError):
                kh.gyo_kazu(bad)

    def test_koutsu40_6_8(self):
        # 日野町地域公共交通計画40ページの記述の範囲 6-8（論点 b25-18。【事業 5】日野町営バスの運賃体系の見直し）：2人とも omo を表2とした。
        # 表2（【事業 5】）だけを出し、記述の頭の、表1（【事業 4】）の実施主体・スケジュール・年度の行は、引用から除く。事業内容の文は字のまま残す
        src = "pt:koutsu/honpen/40"
        b = self.b(src, "6-8")
        self.assertEqual((b.taio, b.dasu, self.hyo(b)), ("一致", {2}, [2]))
        ji = self.ji(b)
        self.assertNotIn("日野町商工会", ji)
        self.assertNotIn("スケジュール", ji)
        self.assertIn("・日野町営バスなど地域公共交通ネットワークの再編にあわせて、対キロ区間制から均一制への運賃体系の見直しを行う。", ji)
        # 矢印は、出した表2のものだけ
        self.assertEqual([a for a, _ in b.hyo[0]["yajirushi"]], ["運賃体系の見直し・実現可能な施策の実施", "運賃支払い方法の利便性向上"])
        # 2回めの読み（SCHEMA.md 7.13 の (g)）：2人とも表1を hashi、表2を dasu とした。表1の行（15〜17）は (ii) で引用から除く
        d = kh.taio_kijutsu()[(src, "6-8")]
        self.assertEqual((d["taisho"], d["atsukai"]), (True, {1: ("hashi", "hashi"), 2: ("dasu", "dasu")}))
        self.assertEqual(len(b.gyo_ii), 3)

    def test_koutsu41_7_9(self):
        # 41ページの記述の範囲 7-9（論点 b25-74）：頭の 17〜21 の行は表2（【事業 8】）の事業内容の文と実施主体など、終わりの 22〜25 の行は
        # 表3（【事業 9】）の基本方針から事業内容の見出し。2回めの読みで表3が dasu と hashi に分かれ、依頼者の決まり（2026-12-11。となりの表の
        # 見出しの行だけの表は出さない）で hashi にした（SCHEMA.md 7.13 の (g)）。表2だけを出し、表3の行は引用から除く
        b = self.b("pt:koutsu/honpen/41", "7-9")
        d = kh.taio_kijutsu()[("pt:koutsu/honpen/41", "7-9")]
        self.assertEqual((d["atsukai"], d["kimari"]), ({2: ("dasu", "dasu"), 3: ("dasu", "hashi")}, {3: "hashi"}))
        self.assertEqual((b.taio, b.yomi2, b.dasu, self.hyo(b), len(b.gyo_ii)), ("一致", "決まりを適用", {2}, [2], 4))

    def test_koutsu45_1_7(self):
        # 45ページの記述の範囲 1-7（論点 b25-62）：記述の終わりの 14〜17 の行（表2の基本方針から事業内容の見出し）の表2を、2回めの読みで
        # 1人は dasu、1人は hashi とした。依頼者の決まり（2026-12-11）で hashi にし、表1だけを出す。表2の行（【事業 19】の見出し）は除く
        src = "pt:koutsu/honpen/45"
        b = self.b(src, "1-7")
        self.assertEqual(kh.taio_kijutsu()[(src, "1-7")]["atsukai"], {1: ("dasu", "dasu"), 2: ("dasu", "hashi")})
        self.assertEqual((b.yomi2, b.dasu, self.hyo(b)), ("決まりを適用", {1}, [1]))
        self.assertNotIn("一般タクシーの常駐台数維持の支援", self.ji(b))

    def test_kimari(self):
        # 依頼者の決まりの適用（SCHEMA.md 7.13 の (g)。2026-12-11）：42ページ 1-9（【事業 10】）の表2（【事業 11】の見出しの行）は出さない。
        # 適用は6件だけで、交通計画のほかの分かれた記述（特定事業主行動計画7ページ 4-10 など）は計算のまま
        b = self.b("pt:koutsu/honpen/42", "1-9")
        self.assertEqual((b.yomi2, b.dasu, self.hyo(b)), ("決まりを適用", {1}, [1]))
        self.assertNotIn("【事業 11】", self.ji(b))
        rs = [r for r in kh.taio_read() if r["kimari"]]
        self.assertEqual(sorted((r["shiryo"], r["hani"], r["n"], r["kimari"], r["kimari_hi"]) for r in rs), sorted([
            ("pt:koutsu/honpen/16", "5-17", "3", "hashi", "2026-12-11"), ("pt:koutsu/honpen/18", "6-9", "1", "hashi", "2026-12-11"),
            ("pt:koutsu/honpen/41", "1-4", "2", "hashi", "2026-12-11"), ("pt:koutsu/honpen/41", "7-9", "3", "hashi", "2026-12-11"),
            ("pt:koutsu/honpen/42", "1-9", "2", "hashi", "2026-12-11"), ("pt:koutsu/honpen/45", "1-7", "2", "hashi", "2026-12-11")]))
        self.assertEqual(self.b("pt:tokutei-jigyo/honpen/7", "4-10").yomi2, "分かれた")
        # 2回めの読みが一致した表に kimari を書くと、検査が止まる
        import tempfile
        r0 = next(r for r in kh.taio_read() if (r["shiryo"], r["hani"], r["n"]) == ("pt:koutsu/honpen/42", "1-9", "1"))
        with tempfile.TemporaryDirectory() as dd:
            path = os.path.join(dd, "t.tsv")
            with open(path, "w", encoding="utf-8") as f:
                f.write("\t".join(kh.TAIO_RETSU) + "\n")
                for r in kh.taio_read():
                    if (r["shiryo"], r["hani"]) == ("pt:koutsu/honpen/42", "1-9"):
                        f.write("\t".join((dict(r, kimari="hashi", kimari_hi="2026-12-11") if r is r0 else r)[c] for c in kh.TAIO_RETSU) + "\n")
            self.assertTrue(any("分かれた表でない" in m for m in kh.taio_kensa(self.inp, self.out, path)))

    def test_hyo_nashi(self):
        # 表が1つも当たらない記述（39ページの範囲 1-2。2人とも本文だけ）：n が空の1行を持ち、表を出さず、字はそのまま
        src = "pt:koutsu/honpen/39"
        rs = [r for r in kh.taio_read() if (r["shiryo"], r["hani"]) == (src, "1-2")]
        self.assertEqual([(r["n"], r["yomi"]) for r in rs], [("", "一致")])
        b = self.b(src, "1-2")
        self.assertEqual((b.taio, b.dasu, b.hyo, b.kawatta), ("一致", set(), [], False))
        self.assertEqual(self.ji(b), "".join(l for _, l in kh.kijutsu_gyo(self.inp, src, "1-2")))

    def test_wakareta(self):
        # 2人の読みが分かれた記述（19ページの範囲 5-12。omo が表3と null）は、計算のまま出す
        b = self.b("pt:koutsu/honpen/19", "5-12")
        self.assertEqual((b.taio, b.dasu), ("分かれた", None))

    def test_kensa(self):
        # いまの表は検査を通る。形の違う行、記述の行に無い番号、sha の違い、層に無い表は止まる
        self.assertEqual(kh.taio_kensa(self.inp, self.out), [])
        import tempfile
        rs = kh.taio_read()
        r0 = next(r for r in rs if (r["shiryo"], r["hani"], r["n"]) == ("pt:koutsu/honpen/40", "6-8", "2"))
        for kae, kotoba in ((dict(gyo_a="18-23,999", gyo_b="18-23,999"), "記述の行に無い"), (dict(sha="0" * 16), "sha"),
                            (dict(n="9"), "層に無い"), (dict(yomi="分かれた"), "yomi が2人"), (dict(hiduke="12/11"), "hiduke")):
            with tempfile.TemporaryDirectory() as d:
                path = os.path.join(d, "t.tsv")
                with open(path, "w", encoding="utf-8") as f:
                    f.write("\t".join(kh.TAIO_RETSU) + "\n")
                    f.write("\t".join(dict(r0, **kae)[c] for c in kh.TAIO_RETSU) + "\n")
                bad = kh.taio_kensa(self.inp, self.out, path)
                self.assertTrue(any(kotoba in m for m in bad), (kae, bad))

    def test_kyoryo96_maji(self):
        # 数の表（日野町橋梁長寿命化修繕計画96ページの記述の範囲 1-51。表 2-45 と、凡例の表）：2人とも omo を表1とし、32〜35 の行（表1の行と
        # 凡例の表の行の字が1行に交じる）を決められない行とした。凡例の表（表2）は、本体の欄の字の半分以上が記述にあるので出す
        # （(f) の B）。交じる行は、表の欄の字だけでできた数の多い行で、出した表1・表2に字があるので、引用から除く（(b)、(f) の A の (i)）
        src = "pt:kyoryo/keikaku/96"
        b = self.b(src, "1-51")
        self.assertEqual((b.taio, b.dasu, self.hyo(b)), ("一致", {1, 2}, [1, 2]))
        self.assertEqual(b.modoshi, [])
        self.assertEqual(len(b.maji), 4)
        self.assertNotIn("西の口橋", self.ji(b))
        self.assertIn("本計画における対策優先順位", self.ji(b))
        # 本文の行は、欄の字でできていても、数の多い行でなければ除かない（第2期 日野町いのちと生活を守るネットワーク計画50ページの「第 1 期計画期間中、」）
        b = self.b("pt:inochi2/honpen/50", "5-9")
        self.assertEqual(b.maji, [])
        self.assertIn("第 1 期計画期間中、", self.ji(b))

    def test_kenko49_bun_nokosu(self):
        # 文の欄の表（日野町健康づくり・食育計画（第4期）49ページ。ライフステージ別の現状の表の、1つの欄の文が3つの記述にまたがる）：
        # 記述の範囲 1-6 にある欄の文の一部の行は、字のまま残して表を出す（(c)）。残した行は、数の多い行の続きとして検査しない
        src = "pt:kenko-shokuiku4/honpen/49"
        # 2回めの読みの対象でない（2人とも omo を表2とし、行のある表は表2だけ）ので、表2を出す（SCHEMA.md 7.13 の (g)）
        b = self.b(src, "1-6")
        self.assertEqual((b.taio, b.dasu, self.hyo(b), b.yomi2), ("一致", {2}, [2], None))
        self.assertIn("10、20 歳代：34.0％、30 歳代：23.0％", b.bun_nokosu)
        self.assertIn("10、20 歳代：34.0％、30 歳代：23.0％", self.ji(b))
        self.assertEqual([ls for ls in kh.nokori_kensa(b) for a, z in kh.kazu_ooi_tsuzuki(ls)], [])
        self.assertTrue(any(kh.kazu_ooi_tsuzuki(ls) for ls in b.nokori))

    def test_jyutaku36_bangou(self):
        # 番号の欄のある表（日野町町営住宅長寿命化計画36ページの記述の範囲 1-15）：番号の欄の「1」「2」「4」「5」の行は、「①コンクリート擁壁…」
        # の欄の文が NFKC で「1コンクリート…」になって、その字の中にあるが、欄の文の一部の行ではないので、字のまま残さない
        b = self.b("pt:jyutaku-choju/honpen/36", "1-15")
        self.assertEqual((b.taio, b.dasu, self.hyo(b)), ("一致", {1}, [1]))
        self.assertEqual(b.bun_nokosu, [])
        self.assertNotIn("1245", self.ji(b))

    def test_bunkazai09_tategaki(self):
        # 縦書きの1字ずつの行のある表（日野町文化財保存活用地域計画 第9章5ページの記述の範囲 3-41）：欄の文がページの行で見つからない
        # 1字の行（「・」「行」「政」など）は、字のまま残さない
        b = self.b("pt:bunkazai/honpen-09/5", "3-41")
        self.assertEqual((b.taio, b.dasu, self.hyo(b)), ("一致", {1}, [1]))
        self.assertEqual((b.bun_nokosu, self.ji(b)), ([], ""))

    def test_midori51_link(self):
        # 欄を持たない表（日野町緑の基本計画51ページの表22。要人確認）：記述の範囲 6-9 は、2人とも omo を表22とし、中身の行は無い（本文が
        # 「以下のとおりです」と指す）。記述の終わりに、もとの資料のページへの文を置き、表の画像を添える
        # 表22は表組にできない表なので、この記述は対応の表を使わず、計算のまま出す（SCHEMA.md 7.13 の (f) の D。main と同じ）
        src = "pt:midori/honpen/51"
        b = self.b(src, "6-9")
        self.assertEqual((b.taio, b.dasu, b.taio_keisan, self.hyo(b)), ("一致", None, True, []))
        # 記述の範囲 2-13 は、2回めの読みで2人とも表21・表22を dasu とした。表22は表組にできないので、計算のまま出す（(f) の D）
        b = self.b(src, "2-13")
        self.assertEqual((b.dasu, b.taio_keisan, self.hyo(b)), (None, True, [1]))

    def test_shogai15_graph(self):
        # グラフ（第3期日野町障がい者計画15ページの記述の範囲 1-9。障害者手帳所持者数の推移）：2人とも omo をグラフ1とし、値と軸の目盛りと凡例の行を
        # グラフ1の中身とした。グラフを値の表として出し、軸の目盛りの行は引用から除く
        b = self.b("pt:shogai-keikaku/honpen/15", "1-9")
        self.assertEqual((b.taio, b.dasu, self.hyo(b)), ("一致", {1}, [1]))
        self.assertNotIn("1,400", self.ji(b))
        self.assertIn("障害者手帳所持者数の推移についてみると", self.ji(b))

    def test_dewanai_taio(self):
        # 表ではない行の表の行（日野町高齢者福祉計画・介護保険事業計画（第9期）63ページの「・第1段階:0.455⇒0.285に軽減」）は、2人が表2の注の行としたので、
        # 字のまま残らない。検査は、この行を当たったとみる（検査の全体は tools/kensa.py で通す）
        b = self.b("pt:kaigo9/honpen/63", "53-57")
        self.assertEqual((b.taio, b.dasu), ("一致", {2}))
        self.assertNotIn("0.455⇒0.285", self.ji(b))

    def test_A_mojinokosu(self):
        # 字が消えないこと（(f) の A）：日野町橋梁長寿命化修繕計画（第3期）10ページの記述 1-61 は、表の「注）」の行と、未確定の欄
        # （「その他」など）のある表の行が、層の表に字が無い。注の行は字のまま残し、表の行の続きは、もとの資料のページへの文にする（(iii)）
        b = self.b("pt:kyoryo/keikaku/10", "1-61")
        self.assertEqual(b.taio, "一致")
        self.assertIn("対策事業の対象 29 橋について、", b.modoshi)
        self.assertIn("対策事業の対象 29 橋について、", self.ji(b))
        self.assertTrue(any(isinstance(g, tuple) and g[0] == "link" for p in b.paras for g in p))

    def test_D_kinshi(self):
        # D（(f) の D）：第7期日野町障がい福祉計画・第3期日野町障がい児福祉計画13ページの記述 6-7 は、2人とも omo を表3（要人確認）とした。
        # 表組にできないので計算で出すが、2人とも行が無いとした表2は結び付けない（main の取り違えが戻らない）。照合済みの計画の表は出る
        b = self.b("pt:shogai-fukushi7/honpen/13", "6-7")
        self.assertEqual((b.taio, b.dasu, b.taio_keisan), ("一致", None, True))
        self.assertNotIn(2, [t["key"][3] for t in b.hyo if t.get("kind") == "sou"])
        self.assertTrue(any(t.get("kind") != "sou" for t in b.hyo))
        # 日野町地域福祉計画（第4期）13ページの記述 1-13：2回めの読みで2人とも表1・表2を dasu。表1が計画の JSON の表と合わないので計算
        src = "pt:chiiki-fukushi4/honpen/13"
        self.assertEqual(kh.taio_kijutsu()[(src, "1-13")]["atsukai"], {1: ("dasu", "dasu"), 2: ("dasu", "dasu")})
        self.assertTrue(self.b(src, "1-13").taio_keisan)

    def test_nikaime_kensa(self):
        # 2回めの読みの検査：対象でない記述に読みがあるか、対象の記述で読みが欠けるか、扱いの字が違えば止まる
        import tempfile
        rs = kh.taio_read()
        r_t = next(r for r in rs if (r["shiryo"], r["hani"], r["n"]) == ("pt:koutsu/honpen/40", "6-8", "1"))
        r_n = next(r for r in rs if (r["shiryo"], r["hani"]) == ("pt:kenko-shokuiku4/honpen/49", "1-6") and r["n"] == "2")
        for r0, kae, kotoba in ((r_t, dict(atsukai_a="", atsukai_b=""), "2回めの読みが無い"), (r_n, dict(atsukai_a="dasu", atsukai_b="dasu"), "対象でない"),
                                (r_t, dict(atsukai_a="dasu", atsukai_b="x"), "atsukai_a・atsukai_b")):
            with tempfile.TemporaryDirectory() as dd:
                path = os.path.join(dd, "t.tsv")
                with open(path, "w", encoding="utf-8") as f:
                    f.write("\t".join(kh.TAIO_RETSU) + "\n")
                    for r in rs:
                        if (r["shiryo"], r["hani"]) == (r0["shiryo"], r0["hani"]):
                            f.write("\t".join((dict(r, **kae) if r is r0 else r)[c] for c in kh.TAIO_RETSU) + "\n")
                bad = kh.taio_kensa(self.inp, self.out, path)
                self.assertTrue(any(kotoba in m for m in bad), (kae, bad))

    def test_E_kensa(self):
        # 検査（(f) の E）：出した表に字の無い行を、引用から除いた形を作ると止まる
        b = self.b("pt:kyoryo/keikaku/10", "1-61")
        zen = kh.oou_ji([t for t in b.hyo if t.get("kind") == "sou"])
        self.assertFalse(kh.oou("対策事業の対象 29 橋について、", zen))
        self.assertTrue(kh.oou("」", zen))
        i = b.lines.index("対策事業の対象 29 橋について、")
        self.assertIn(i, b.gyo_nokoru)

    def test_gyo_tsukuru(self):
        # 読み手の答えから行を作る：表ごとに1行。片方だけが書いた表も行にし、分かれたとする。どの表も無い記述は n が空の1行
        import kisai_hyo_taio as kt
        ka = dict(hyo=[dict(n=1, gyo=[15, 16, 17]), dict(n=2, gyo=[18, 19])], omo=2)
        kb = dict(hyo=[dict(n=1, gyo=[15, 16, 17]), dict(n=2, gyo=[18, 19, 20])], omo=2)
        rs = kt.gyo_tsukuru("pt:x/y/1|6-8", ka, kb, "s", "2026-12-11")
        self.assertEqual([(r["n"], r["gyo_a"], r["gyo_b"], r["omo_a"], r["omo_b"], r["yomi"]) for r in rs],
                         [("1", "15-17", "15-17", "", "", "一致"), ("2", "18-19", "18-20", "1", "1", "分かれた")])
        rs = kt.gyo_tsukuru("pt:x/y/1|1", dict(hyo=[], omo=None), dict(hyo=[], omo=None), "s", "2026-12-11")
        self.assertEqual([(r["n"], r["yomi"]) for r in rs], [("", "一致")])

    def test_yomi_kensa(self):
        # 対応の表は、リポジトリの中の読み（taio/yomi-kisai-hyo/）から作り直したものと同じ。読みのフォルダに、決まった名前でない
        # ファイルか、読み手の片方の出力しか無い束があれば止まる。作り直した行と表が違えば終了コード 1（2026-12-11）
        import io
        import shutil
        import tempfile
        import kisai_hyo_taio as kt
        out = io.StringIO()
        self.assertEqual(kt.kensa(self.inp, out=out), 0, out.getvalue())
        with tempfile.TemporaryDirectory() as t:
            d = os.path.join(t, "yomi")
            shutil.copytree(kt.YOMI_DIR, d)
            open(os.path.join(d, "memo.txt"), "w").close()
            with self.assertRaises(kt.TaioError):
                kt.yomi_files(d)
            os.remove(os.path.join(d, "memo.txt"))
            os.remove(os.path.join(d, "b-03.json"))
            with self.assertRaises(kt.TaioError):
                kt.yomi_files(d)
            shutil.copyfile(os.path.join(kt.YOMI_DIR, "b-03.json"), os.path.join(d, "b-03.json"))
            path = os.path.join(t, "kisai-hyo.tsv")
            rs = kh.taio_read()
            rs[0] = dict(rs[0], hiduke="2026-12-10")
            kt.kaku(rs, path)
            out = io.StringIO()
            self.assertEqual(kt.kensa(self.inp, d, path, out=out), 1)
            self.assertIn("中身の違う行 1", out.getvalue())

    def test_kimari_tekiyo(self):
        # 依頼者の決まりは、2回めの読みが分かれた表にだけ適用できる。2人の扱いが同じ表と、対応の表に無い表は止まる
        import kisai_hyo_taio as kt
        rs = kh.taio_read()
        onaji = next(r for r in rs if r["atsukai_a"] and r["atsukai_a"] == r["atsukai_b"])
        for k in (dict(shiryo=onaji["shiryo"], hani=onaji["hani"], n=onaji["n"], kimari="hashi", kimari_hi="2026-12-11", chu=""),
                  dict(shiryo="pt:x/y/1", hani="1", n="1", kimari="hashi", kimari_hi="2026-12-11", chu="")):
            with self.assertRaises(kt.TaioError):
                kt.kimari_tekiyo([dict(r) for r in rs], [k])


if __name__ == "__main__":
    unittest.main()
