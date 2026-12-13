"""tools/ronten_shiryo.py の検査（論点の町の資料の一覧と、記述の並び。SCHEMA.md 7.13。2026-11-30）。並びの決まりの検査は test_keikaku_kankei.py。"""
import collections
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import ronten_shiryo as rs  # noqa: E402
import yomi as ym  # noqa: E402
from test_shogo import FakeInputs  # noqa: E402

BUNSHO = [dict(bunsho="plan:a", namae="第3期 日野町テスト計画", hiduke="2020-03"),
          dict(bunsho="plan:b", namae="第4期 日野町テスト計画", hiduke="2025-04"),
          dict(bunsho="pt:c/honpen", namae="日野町シーの計画", hiduke="2024-12"),
          dict(bunsho="pt:c/honpen-202503", namae="日野町シーの計画", hiduke="2022-03")]
NAMAE = [dict(theme="t", namae="懇話会", shu=ym.DEKIGOTO, id="t-e01", setsumei="", kohyo="", betsumei="", chu=""),
         dict(theme="t", namae="日野町ディーの計画", shu=ym.SHIRYO, id="plan:a", setsumei="", kohyo="", betsumei="", chu=""),
         dict(theme="t", namae="第４期日野町テスト計画", shu=ym.SHIRYO, id="", setsumei="", kohyo="", betsumei="", chu="")]


def ate():
    inp = FakeInputs(docs={"x-shiryo": dict(title="町のエックス資料", date="2023-05")})
    return rs.Ate(inp, BUNSHO, NAMAE)


class TestAte(unittest.TestCase):
    def setUp(self):
        self.a = ate()
        self.q_ato = "iq:0000009999_20260310_0001"     # 2026年3月10日の質問
        self.q_mae = "iq:0000009999_20230310_0001"     # 2023年3月10日の質問

    def test_id(self):
        self.assertEqual(self.a("t", "plan:b", self.q_ato), ("plan:b", rs.ID))

    def test_namae_seiki(self):
        """名前の表に id が無い資料の名前は、§3 の正規化をかけて資料の一覧の名前と同じなら、その資料の ID（全角の数字と空白の違い）。"""
        self.assertEqual(self.a("t", "第４期日野町テスト計画", self.q_ato), ("plan:b", rs.NAMAE))

    def test_hi(self):
        """質問の日以前の日付の資料が無ければ対応づけない。版が2つあれば、質問の日以前の日付の資料のうち、いちばん新しい版。"""
        self.assertEqual(self.a("t", "第4期 日野町テスト計画", self.q_mae), (None, rs.MAE))
        self.assertEqual(self.a("t", "日野町シーの計画", self.q_mae), ("pt:c/honpen-202503", rs.NAMAE))
        self.assertEqual(self.a("t", "日野町シーの計画", self.q_ato), ("pt:c/honpen", rs.NAMAE))

    def test_doc(self):
        self.assertEqual(self.a("t", "町のエックス資料", self.q_ato), ("doc:x-shiryo", rs.NAMAE))

    def test_ataranai(self):
        """出来事、名前の表に id があるのに名前のままの行、似ているだけの名前は当てない。"""
        self.assertEqual(self.a("t", "懇話会", self.q_ato), (None, rs.DEKIGOTO))
        self.assertEqual(self.a("t", "日野町ディーの計画", self.q_ato), (None, rs.MAE_HYO))
        self.assertEqual(self.a("t", "日野町テスト計画", self.q_ato), (None, rs.NASHI))
        self.assertEqual(self.a("t", "第4期の計画", self.q_ato), (None, rs.NASHI))


class TestNarabi(unittest.TestCase):
    def kijutsu(self, b, page, n, hi):
        kind = b.split(":")[0]
        src = f"{b}/{page}" if kind != "plan" else f"pt:{b[5:]}/honpen/{page}"
        return dict(source=src, bunsho=b, jun=(b, page, n), quote=f"{b}{page}-{n}", source_date=hi)

    def test_narabi(self):
        """計画どうしの関係を渡さないときは、資料の日付の新しい順（取り上げた質問の数では並べない。2026-11-30）。資料の中はページと段落の順。"""
        docs = [self.kijutsu("plan:b", 22, 1, "2025-04"), self.kijutsu("plan:b", 6, 8, "2025-04"),
                self.kijutsu("plan:a", 31, 6, "2020-03"),
                self.kijutsu("pt:c/honpen", 6, 21, "2024-12"), self.kijutsu("pt:c/honpen", 3, 6, "2024-12")]
        konkyo = [dict(question="iq:0000009999_20260310_0001", n="", theme="t", aite="日野町シーの計画", hani="", yomi="一致", chu=""),
                  dict(question="iq:0000009999_20260310_0001", n="3", theme="t", aite="plan:a", hani="", yomi="一致", chu="")]
        qkeys = [{("iq:0000009999_20260310_0001", "")}]
        out, riyu = rs.narabi(FakeInputs(), docs, qkeys, konkyo, ate(), lambda b, xs: xs[0]["source_date"], fj={})
        self.assertEqual([(d["bunsho"], d["shitsumon"]) for d in out], [("plan:b", 0), ("pt:c/honpen", 1), ("plan:a", 0)])
        self.assertIsNone(riyu["kimari"])
        self.assertEqual([x["quote"] for x in out[1]["items"]], ["pt:c/honpen3-6", "pt:c/honpen6-21"])
        self.assertEqual([x["quote"] for x in out[0]["items"]], ["plan:b6-8", "plan:b22-1"])
        # 質問の n が違う行（ほかの質問項目の行）は数えない
        self.assertEqual(out[2]["shitsumon"], 0)


class TestReal(unittest.TestCase):
    """lock の版の入力と表から作る。"""

    @classmethod
    def setUpClass(cls):
        import build_mcp as bm
        import build_note as bn
        from test_build_mcp import inp_or_none
        cls.inp = inp_or_none()
        if cls.inp is None:
            raise unittest.SkipTest("lock の版の入力が無い")
        cls.pages = {}
        bnotes = bm.read_bunya_notes(cls.inp)
        notes = bm.read_notes(cls.inp)
        for th in ("b06", "hoiku", "kaigo"):
            T = bnotes.get(th) or notes[th]
            model, _, _ = bn.collect(cls.inp, T, th)
            cls.pages[th] = (T, bn.Page(cls.inp, T, model))

    def test_b06_k2(self):
        """依頼者の指摘（2026-11-30）の論点。日野町文化財保存活用地域計画が先頭。"""
        T, pg = self.pages["b06"]
        R = pg.ronten("歴史遺産の保存・継承・活用の推進")
        self.assertEqual([d["bunsho"] for d in R["shiryo"]], ["plan:bunkazai", "plan:kyoiku4", "plan:kyoiku3", "plan:sogo6"])   # 2026-12-13：総合計画の書き写しの段落の記述を出した
        self.assertGreater(R["shiryo"][0]["shitsumon"], 0)
        # 計画の関係で決まる（日野町文化財保存活用地域計画が、上位計画に第3期の教育振興基本計画を挙げている）。策定中の質問を数える
        self.assertEqual((R["narabi_riyu"]["kimari"], R["narabi_riyu"]["shu"]), ("計画の関係", ["bunkazai"]))
        self.assertGreater(R["shiryo"][0]["sakuteichu"], 0)
        self.assertEqual([d["dan"] for d in R["shiryo"]], [1, 3, 3, 3])

    def test_shotate(self):
        """章立てから取った論点は、その計画が先頭（取りまとめ役の決定の5。2026-11-30）。"""
        for th, P, saki in (("hoiku", "新こども園の開園時期", "pt:youho/honpen"), ("kaigo", "介護予防の取り組み", "pt:kaigo9/honpen")):
            T, pg = self.pages[th]
            R = pg.ronten(P)
            self.assertEqual(R["shiryo"][0]["bunsho"], saki, P)
            self.assertEqual(R["narabi_riyu"]["kimari"], "章立て", P)

    def test_onaji_atsumari(self):
        """記述の集まり（資料のページと引用）は、並べ方を変える前と同じ。並びだけが変わる。"""
        for th, (T, pg) in self.pages.items():
            for P, *_ in T["topics"]:
                R = pg.ronten(P)
                mae = [x for x in R["ko"] if not x["source"].startswith("sp:")] \
                    + [x for x in pg.m.get("kisai", []) if x["point"] == P]
                kagi = collections.Counter((x["source"], x["quote"]) for x in mae)
                self.assertEqual(collections.Counter((x["source"], x["quote"]) for x in R["docs"]), kagi, P)
                self.assertEqual(sum(len(d["items"]) for d in R["shiryo"]), len(R["docs"]))


if __name__ == "__main__":
    unittest.main()
