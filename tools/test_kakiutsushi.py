"""書き写しの比較と段落（tools/kakiutsushi.py。SCHEMA.md 3.1・7.13 の「書き写しの段落」）。"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import kakiutsushi as K  # noqa: E402


def gyo(*xs):
    return [dict(n=K.norm(x)) for x in xs]


class TestNorm(unittest.TestCase):
    def test_soroe(self):
        # 決まりの2：空白、全角と半角、番号の記号、点、ダッシュの種類をそろえる
        self.assertEqual(K.norm("政策❽　居心地"), K.norm("政策⑧ 居心地"))
        self.assertEqual(K.norm("ＡＢＣ１２"), K.norm("ABC12"))
        self.assertEqual(K.norm("…道路"), K.norm("・・・道路"))
        self.assertEqual(K.norm("…道路"), K.norm("...道路"))
        self.assertEqual(K.norm("A―B"), K.norm("A—B"))
        self.assertEqual(K.norm("A―B"), K.norm("A-B"))
        self.assertNotEqual(K.norm("低未利用"), K.norm("低末利用"))
        self.assertNotEqual(K.norm("“日野”"), K.norm('"日野"'))   # 引用符は決まりに無いので、そろえない

    def test_cells(self):
        self.assertEqual(K.cells("滋賀県\t38.2\t38.2"), ["滋賀県", "38.2", "38.2"])
        self.assertNotEqual(K.cells("滋賀県\t38.2 38.2"), K.cells("滋賀県\t38.238.2"))


class TestIcchi(unittest.TestCase):
    def test_gyo(self):
        m = K.icchi(gyo("あいう", "かきく", "さしす"), gyo("あいう", "かきけ", "さしす"))
        self.assertEqual(sorted(m), [0, 2])
        self.assertEqual(m[0]["how"], "行")

    def test_tsunagu(self):
        # 行の区切り方が違うだけの所は、字をつないで比較する
        m = K.icchi(gyo("あいうえお", "かきく"), gyo("あいう", "えおかきく"))
        self.assertEqual(sorted(m), [0, 1])
        self.assertEqual(m[0]["how"], "つなぐ")

    def test_narabi(self):
        # 読む順の違い：同じ字の行がページのほかの所にあれば一致
        m = K.icchi(gyo("あ", "いいい", "ううう"), gyo("ううう", "あ", "いいい"))
        self.assertEqual(sorted(m), [0, 1, 2])

    def test_kakeru(self):
        m = K.icchi(gyo("あいうえお"), gyo("あいうえ"))
        self.assertEqual(m, {})


class TestReadPage(unittest.TestCase):
    def test_chuki(self):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
            f.write("【グラフ】\n凡例：…日野町\n値（左から、A・B の順）：\n0.17\t4\n【欄外】\n88\n")
        try:
            ls = K.read_page(f.name)
        finally:
            os.unlink(f.name)
        self.assertEqual([x["ji"] for x in ls], ["…日野町", "値（左から、A・B の順）：", "0.17\t4", "88"])
        self.assertEqual([x["chuki"] for x in ls], [False, True, False, False])
        self.assertEqual([x["jun"] for x in ls], [False, True, True, False])
        self.assertEqual(ls[0]["kind"], "グラフ")


class TestOcr(unittest.TestCase):
    def test_chigai(self):
        T = K.norm("本町の小売販売額は、平成11年の17,394百万円を境に")
        self.assertEqual(K.ocr_chigai("本町の小売販売額は", T), 0)
        self.assertEqual(K.ocr_chigai("17,394\t本町の小売", T), 0)     # 欄ごとに探す
        self.assertEqual(K.ocr_chigai("本町の大売販売額は", T), 1)       # 1字の読み違い
        self.assertEqual(K.ocr_chigai("●本町の小売販売額は", T), 0)     # 記号は数えない
        self.assertGreaterEqual(K.ocr_chigai("日野椀・合薬を携えて", K.norm("日野柳・台業を携えて")), 2)


class TestErabu(unittest.TestCase):
    KIGOU = {("sogo6", "政策の番号"): "黒丸の数字", ("sogo6", "点"): "・・・", ("sogo6", "ダッシュ"): "決まらない",
             ("toshimaster", "括弧の番号"): "半角の括弧"}

    def test_seisaku(self):
        # 政策の番号は画像の字（黒丸の数字）のほう。ほかの字（空白）は a の字
        self.assertEqual(K.erabu("sogo6", "政策⑦　災害", "政策❼\t災害", self.KIGOU), ("政策❼　災害", 1))
        self.assertEqual(K.erabu("sogo6", "政策❼　災害", "政策⑦　災害", self.KIGOU), ("政策❼　災害", 0))

    def test_seisaku_igai(self):
        # 政策の番号でない丸の数字は、表に無い種類なので a の字
        self.assertEqual(K.erabu("sogo6", "①\t派遣型研修", "❶\t派遣型研修", self.KIGOU), ("①\t派遣型研修", 0))

    def test_ten_dash(self):
        self.assertEqual(K.erabu("sogo6", "※ごみ…家庭", "※ごみ・・・家庭", self.KIGOU), ("※ごみ・・・家庭", 1))
        self.assertEqual(K.erabu("sogo6", "―　平均", "――　平均", self.KIGOU), ("―　平均", 0))

    def test_kakko(self):
        self.assertEqual(K.erabu("toshimaster", "⑴ 策定", "(1) 策定", self.KIGOU), ("(1) 策定", 1))
        self.assertEqual(K.erabu("sogo6", "⑴ 策定", "(1) 策定", self.KIGOU), ("⑴ 策定", 0))

    def test_hoka_no_chigai(self):
        # 記号のほかの字が違えば a の字のまま
        self.assertEqual(K.erabu("sogo6", "政策⑦ 災害", "政策❼ 火災", self.KIGOU), ("政策⑦ 災害", 0))


class TestReal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not K._files():
            raise unittest.SkipTest("書き写しが無い")

    def test_kazu(self):
        # 2026-12-12 の数（SCHEMA.md 7.13）
        n = {kk: (x["page"], x["gyo"], x["icchi"], x["danraku"]) for kk, x in K.kazu()}
        self.assertEqual(n, {"sogo6": (155, 4334, 4095, 3133), "toshimaster": (117, 2953, 2892, 1884)})

    def test_radar(self):
        # レーダー図のページのグラフの行には、数値に使える印を付けない
        ps = K.paragraphs("sogo6", "honpen-04", 17)
        self.assertTrue(ps)
        self.assertFalse(any(x["kazu"] for x in ps if x["kind"] == "グラフ"))

    def test_kigou_jitsubutsu(self):
        # 2026-12-12：総合計画の政策の番号の13段落は、画像の字（黒丸の数字）
        ps = K.paragraphs("sogo6", "honpen-05", 1)
        self.assertIn("政策❼　災害や危機への備えの強化", [x["ji"] for x in ps])
        n = {kk: x["b_ji"] for kk, x in K.kazu()}
        self.assertEqual(n, {"sogo6": 13, "toshimaster": 0})

    def test_chigai_dasanai(self):
        # OCR の下書きと違う行の一覧で、判定が「書き写しが合う」でない行は段落にしない
        rows = K.read_chigai()
        for r in rows[:200]:
            kk, f, p = r["shiryo"][3:].split("/")
            gs = {str(x["gyo"]) for x in K.paragraphs(kk, f, int(p))}
            self.assertEqual(r["gyo"] in gs, r["hantei"] == K.HANTEI_OK, r)


if __name__ == "__main__":
    unittest.main()
