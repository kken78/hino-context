"""tools/keikaku_kankei.py と、tools/ronten_shiryo.py の narabe の検査（計画の位置づけによる並び。SCHEMA.md 7.13。2026-11-30）。"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import keikaku_kankei as kk  # noqa: E402
import ronten_shiryo as rs  # noqa: E402
import yomi as ym  # noqa: E402
from test_shogo import FakeInputs  # noqa: E402


def kankei(go, shurui, aite_id, page, inyo, muki=None, midashi=None):
    k = dict(go=go, shurui=shurui, aite=dict(yobikata=f"{aite_id}の名前", id=aite_id), shutten=dict(file="honpen.pdf", page=page),
             inyo=inyo, kihyo="ai2")
    if muki:
        k["muki"] = muki
    if midashi:
        k["midashi"] = midashi
    return k


def meta(pid, series=None, start=None, kankei_=(), keika=(), sakutei=(), mae_han=(), sogo=()):
    return dict(id=pid, files=[dict(file="honpen.pdf", yomu=True)], kankei=list(kankei_), keika=list(keika), sakutei=list(sakutei),
                sogo=list(sogo),
                keifu=[dict(series=series or pid, edition="", start_fy=start, mae_han=list(mae_han))])


class MetaInputs(FakeInputs):
    def __init__(self, metas, **kw):
        super().__init__(**kw)
        self._metas = metas


PT = {("bunka", "honpen", "text"): "\f\f\f\f\f２）上位計画\n①総合計画\n\f②教育の計画\n",
      ("bunka", "honpen", "text_raw"): None,
      ("kyo3", "honpen", "text"): "本計画は、総合計画に基づき策定します。\n"}
METAS = {
    "sogo6": meta("sogo6", sogo=[dict(bunya_no="⑥", bunya="歴史文化", aite=dict(yobikata="日野町教育の計画", ate=dict(series="kyo")),
                                     shutten=dict(file="honpen.pdf", page=5)),
                                dict(bunya_no="⑥", bunya="歴史文化", aite=dict(yobikata="日野町ふくしの計画"),
                                     shutten=dict(file="honpen.pdf", page=5))]),
    "bunka": meta("bunka", start=2025, kankei_=[
        kankei("上位", "joui", "sogo6", 6, "①総合計画", "aite", dict(page=6, inyo="２）上位計画")),
        kankei("上位", "joui", "kyo3", 7, "②教育の計画", "aite", dict(page=6, inyo="２）上位計画"))],
        keika=[dict(na="協議会", jiki="2022-08-22"), dict(na="調査", jiki="1994-03")],
        sakutei=[dict(shu="", ym="2024-12")]),
    "kyo3": meta("kyo3", series="kyo", start=2020, kankei_=[kankei("基づ", "motozuku", "sogo6", 1, "本計画は、総合計画に基づき策定します。")]),
    "kyo4": meta("kyo4", series="kyo", start=2025),
    "fuku": meta("fuku", start=2021, keika=[dict(na="会議", jiki="2019-05-01"), dict(na="会議", jiki="2020-07-16")],
                 sakutei=[dict(shu="", ym="2021-03")], mae_han=[dict(edition="1", start_fy=2020)]),
}
BUNSHO = [dict(bunsho="plan:sogo6", namae="総合計画", hiduke="2021-03"),
          dict(bunsho="plan:bunka", namae="文化の計画", hiduke="2024-12"),
          dict(bunsho="plan:kyo3", namae="第3期 教育の計画", hiduke="2020-03"),
          dict(bunsho="plan:kyo4", namae="第4期 教育の計画", hiduke="2025-04"),
          dict(bunsho="plan:fuku", namae="ふくしの計画", hiduke="2021-03")]
JIKO = [dict(id="b06-k2", theme="b06", name="歴史の論点", taikei="nashi", kihon="⑥(2)"),
        dict(id="t01", theme="t", name="章立ての論点", taikei="tk:kyo3/2", kihon=""),
        dict(id="t02", theme="t", name="分野の無い論点", taikei="nashi", kihon="")]
TAIKEI = {"tk:kyo3/0": dict(taikei="kyo3", n="0", name="第3期 教育の計画", source="pt:kyo3/honpen/1"),
          "tk:kyo3/2": dict(taikei="kyo3", n="2", name="本計画は", source="pt:kyo3/honpen/1")}
BETSUMEI = [dict(namae="日野町ふくしの計画", plan="fuku", riyu="テスト")]


def K(bk=()):
    inp = MetaInputs(METAS, pt_texts=PT, sources_index=[dict(id="bunka", file="honpen.pdf", label="本編 (PDF形式、1MB)")])
    return kk.Kankei(inp, JIKO, BUNSHO, TAIKEI, bk_rows=list(bk), betsumei_rows=BETSUMEI, ichi_rows=[])


def doc(b, hi, n=1):
    return dict(bunsho=b, items=[None] * n, hiduke=hi, shitsumon=0, sakuteichu=0, dan=4)


class D:
    @staticmethod
    def bun(key, **kw):
        return key + "|" + "|".join(f"{k}={v}" for k, v in sorted(kw.items()))


class TestShu(unittest.TestCase):
    def test_a(self):
        """(a)：記述がある単位か総合計画を上位として記し、記述があるほかの単位から上位として記されていない単位。版の違う計画は同じ系列。"""
        k = K()
        M, kimari, _ = k.shu("歴史の論点", {"bunka", "kyo"})
        self.assertEqual((M, kimari), ({"bunka"}, kk.A))
        # kyo だけなら、kyo が総合計画を上位として記しているので (a)
        self.assertEqual(k.shu("歴史の論点", {"kyo", "doc:x"})[:2], ({"kyo"}, kk.A))

    def test_shotate(self):
        """章立て：事項の表の taikei の計画が、(a) より先。記述が無ければ使わない。"""
        k = K()
        self.assertEqual(k.shu("章立ての論点", {"bunka", "kyo"})[:2], ({"kyo"}, kk.SHOTATE))
        self.assertEqual(k.shu("章立ての論点", {"bunka", "fuku"})[:2], ({"bunka"}, kk.A))

    def test_b_betsumei(self):
        """(b)：(a) で決まらないとき、分野の関連する個別計画。メタデータで決まらない名前は、別名の表の行で決める。"""
        k = K()
        M, kimari, konkyo = k.shu("歴史の論点", {"fuku", "doc:x"})
        self.assertEqual((M, kimari), ({"fuku"}, kk.B))
        self.assertEqual(konkyo[0][4]["plan"], "fuku")
        self.assertEqual(k.kanren_jun("歴史の論点", "kyo") < k.kanren_jun("歴史の論点", "fuku"), True)

    def test_kimaranai(self):
        self.assertEqual(K().shu("分野の無い論点", {"fuku", "doc:x"})[:2], (set(), None))

    def test_bk(self):
        """資料どうしの関係の表は「上位計画とし」の行だけを辺にする。向きの決まりが無い表現は止まる。"""
        r = dict(kara="doc:kousou", e="plan:fuku", hyogen="上位計画とし", inyo="", tokoro="doc:kousou/5", chu="")
        k = K([r, dict(r, hyogen="基本とした", e="doc:teigen")])
        self.assertEqual(k.shu("分野の無い論点", {"fuku", "doc:kousou", "doc:teigen"})[:2], ({"doc:kousou"}, kk.A))
        with self.assertRaises(kk.KankeiError):
            K([dict(r, hyogen="下位計画")])


class TestNarabe(unittest.TestCase):
    def test_jun(self):
        """主に扱う計画、上位として記す計画（総合計画は最後）、そのほか（日付の新しい順）。同じ系列の版は新しい順に続ける。"""
        out = [doc("doc:koho", "2026-07"), doc("plan:sogo6", "2021-03"), doc("plan:kyo3", "2020-03"), doc("plan:kyo4", "2025-04"),
               doc("plan:bunka", "2024-12"), doc("doc:ikensho", "2025-08")]
        riyu = rs.narabe(out, "歴史の論点", K())
        self.assertEqual([(d["bunsho"], d["dan"]) for d in out],
                         [("plan:bunka", 1), ("plan:kyo4", 3), ("plan:kyo3", 3), ("plan:sogo6", 3), ("doc:koho", 4), ("doc:ikensho", 4)])
        self.assertEqual((riyu["kimari"], riyu["shu"]), (kk.A, ["bunka"]))

    def test_kimaranai(self):
        out = [doc("plan:fuku", "2021-03"), doc("doc:koho", "2026-07")]
        riyu = rs.narabe(out, "分野の無い論点", K())
        self.assertEqual([d["bunsho"] for d in out], ["doc:koho", "plan:fuku"])
        self.assertIsNone(riyu["kimari"])
        self.assertEqual(kk.riyu_bun(D, K(), riyu, "分野の無い論点", out, str), ["narabi-kimaranai|"])

    def test_hiduke_nashi(self):
        """資料の日付の無い資料（hiduke が空）は、同じ順の中の最後。そのほかの資料にあれば、根拠の文の最後に hiduke-nashi-setsumei
        （docs/design.md 4節の issue の2。2026-11-30。論点「新こども園の整備費用と財源」の並び）。"""
        out = [doc("doc:pabu", "", 2), doc("doc:gaiyou", "2026-03"), doc("doc:fuhyo", ""), doc("plan:fuku", "2026-04")]
        riyu = rs.narabe(out, "分野の無い論点", K())
        self.assertEqual([d["bunsho"] for d in out], ["plan:fuku", "doc:gaiyou", "doc:pabu", "doc:fuhyo"])
        self.assertEqual(kk.riyu_bun(D, K(), riyu, "分野の無い論点", out, str), ["narabi-kimaranai|", "hiduke-nashi-setsumei|"])
        # 主に扱う計画が決まる論点でも、そのほかの資料の中の最後に置き、文を添える
        out = [doc("doc:pabu", ""), doc("plan:kyo3", "2020-03"), doc("plan:bunka", "2024-12"), doc("doc:koho", "2026-07")]
        k = K()
        riyu = rs.narabe(out, "歴史の論点", k)
        self.assertEqual([(d["bunsho"], d["dan"]) for d in out],
                         [("plan:bunka", 1), ("plan:kyo3", 3), ("doc:koho", 4), ("doc:pabu", 4)])
        self.assertEqual(kk.riyu_bun(D, k, riyu, "歴史の論点", out, lambda b: b)[-1], "hiduke-nashi-setsumei|")
        # 日付の無い資料が無ければ、文を出さない
        out = [doc("plan:fuku", "2021-03"), doc("doc:koho", "2026-07")]
        riyu = rs.narabe(out, "分野の無い論点", K())
        self.assertNotIn("hiduke-nashi-setsumei|", kk.riyu_bun(D, K(), riyu, "分野の無い論点", out, str))

    def test_sakutei_shiryo(self):
        """主に扱う計画の資料が資料どうしの関係の表で記している、計画でない資料を、その計画の次に並べる。"""
        r = dict(kara="plan:bunka", e="doc:teigen", hyogen="基本とした", inyo="", tokoro="plan:bunka/1", chu="")
        out = [doc("doc:teigen", "2024-02"), doc("plan:kyo3", "2020-03"), doc("plan:bunka", "2024-12"), doc("doc:koho", "2026-07")]
        rs.narabe(out, "歴史の論点", K([r]))
        self.assertEqual([(d["bunsho"], d["dan"]) for d in out],
                         [("plan:bunka", 1), ("doc:teigen", 2), ("plan:kyo3", 3), ("doc:koho", 4)])

    def test_riyu_joui(self):
        """上位計画を挙げた項目は「上位計画に「A」「B」を挙げています」にまとめ、見出しと引用を、もとの資料の文字と照合する。"""
        k = K()
        out = [doc("plan:bunka", "2024-12"), doc("plan:kyo3", "2020-03")]
        riyu = rs.narabe(out, "歴史の論点", k)
        bun = kk.riyu_bun(D, k, riyu, "歴史の論点", out, lambda b: b)
        self.assertEqual(bun, ["narabi-ue-joui|aite=「sogo6の名前」「kyo3の名前」|basho=6・7ページ|keikaku=plan:bunka",
                               "narabi-saki|keikaku=plan:bunka"])

    def test_riyu_shogo(self):
        """引用がもとの資料の文字に無ければ止まる。"""
        m = dict(METAS)
        m["bunka"] = dict(METAS["bunka"], kankei=[kankei("上位", "joui", "kyo3", 6, "③無い計画", "aite")])
        inp = MetaInputs(m, pt_texts=PT, sources_index=[])
        k = kk.Kankei(inp, JIKO, BUNSHO, TAIKEI, bk_rows=[], betsumei_rows=BETSUMEI, ichi_rows=[])
        out = [doc("plan:bunka", "2024-12"), doc("plan:kyo3", "2020-03")]
        riyu = rs.narabe(out, "歴史の論点", k)
        with self.assertRaises(kk.KankeiError):
            kk.riyu_bun(D, k, riyu, "歴史の論点", out, str)


class TestSakutei(unittest.TestCase):
    def test_kikan(self):
        """策定の経過の時期のいちばん早い日から、策定の年月の月末まで。すぐ前の期の計画の計画期間の始めより前の時期は使わない。"""
        k = K()
        self.assertEqual(k.sakutei_kikan("bunka"), ("1994-03", "2024-12-31"))       # 前の期の計画が無いので、全部の時期を使う
        self.assertEqual(k.sakutei_kikan("fuku"), ("2020-07-16", "2021-03-31"))     # 前の期の計画の始め 2020-04-01 より前の時期は使わない
        self.assertIsNone(k.sakutei_kikan("kyo3"))                                   # 策定の経過も策定の年月も無い
        self.assertEqual(k.mae_kaishi("kyo4"), 2020)

    def test_ate(self):
        """質問の日以前の資料が無く、策定の期間の中の質問は、その計画の資料を策定中の質問として取り上げたとする。"""
        inp = MetaInputs(METAS)
        namae = [dict(theme="t", namae="ふくしの計画", shu=ym.SHIRYO, id="plan:fuku", setsumei="", kohyo="", betsumei="", chu="")]
        a = rs.Ate(inp, BUNSHO, namae, kankei=K())
        self.assertEqual(a("t", "ふくしの計画", "iq:0000009999_20201210_0001"), ("plan:fuku", rs.SAKUTEI))
        self.assertEqual(a("t", "ふくしの計画", "iq:0000009999_20200310_0001"), (None, rs.MAE_HYO))
        self.assertEqual(a("t", "文化の計画", "iq:0000009999_20230310_0001"), ("plan:bunka", rs.SAKUTEI))
        self.assertEqual(rs.Ate(inp, BUNSHO, namae)("t", "文化の計画", "iq:0000009999_20230310_0001"), (None, rs.MAE))


class TestGenKakko(unittest.TestCase):
    def test_nozoku(self):
        """計画の JSON の、もとの資料の字の引用の印「｢」「｣」を除く（SCHEMA.md §1。2026-11-30）。"""
        import inputs
        self.assertEqual(inputs.gen_kakko_nozoku('{"a": "｢基準値+2件｣"}'.encode("utf-8")), '{"a": "基準値+2件"}'.encode("utf-8"))


if __name__ == "__main__":
    unittest.main()
