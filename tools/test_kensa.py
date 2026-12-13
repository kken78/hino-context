"""まとめて行う検査（tools/kensa.py）が、失敗した所で止まって終了コード 1 を返すこと。"""
import io
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import kensa  # noqa: E402

OK = [sys.executable, "-c", "print('ok')"]
NG = [sys.executable, "-c", "import sys; print('ng'); sys.exit(3)"]


class TestKensa(unittest.TestCase):
    def test_all_ok(self):
        out = io.StringIO()
        self.assertEqual(kensa.run([("a", OK), ("b", OK)], out=out), 0)
        self.assertIn("検査は全部通った", out.getvalue())

    def test_stops_at_failure(self):
        out = io.StringIO()
        self.assertEqual(kensa.run([("a", OK), ("b", NG), ("c", OK)], out=out), 1)
        text = out.getvalue()
        self.assertIn("止めた：b が失敗した（終了コード 3）", text)
        self.assertNotIn("通った：c", text)
        self.assertNotIn("検査は全部通った", text)

    def test_steps(self):
        # 43の検査が、決まった順に入っている（2026-12-14 に足した論点の読み取りの検査を足した。2026-12-13 に、都市計画マスタープランの章立てとグループの読み取りの検査と、総合計画の分野の目標の字の検査と、数値にかかわる列の表の検査と、記述と統計の対応の照合し直しを足した）。テストの中からは、全部の検査を動かさない（テストが自分を呼ぶため）
        self.assertEqual([n for n, _ in kensa.STEPS],
                         ["書き方の検査", "全部のテスト", "表の検査", "事項の表の検査", "見出しごとの論点の数（止めない）",
                          "質問と事項の対応の表の検査", "質問が取り上げた資料と出来事の表の検査", "一般質問の題と分野の対応の表の検査",
                          "施策検証結果報告書の記述の表の検査", "資料の段落と事項の対応の表の検査",
                          "読めない字のあるページの数（止めない）", "書き写しの検査", "計画の読み取りの続きの準備の表の検査", "表とグラフの字の並びの検査", "記述と表の対応の表の検査", "予算の事業と事項の対応の表の検査", "テーマの論点と分野の対応の表の検査",
                          "都市計画マスタープランの章立てに入れる論点の検査", "足した論点のグループの読み取りの検査", "足した論点の読み取りの検査",
                          "計画の案の表と、後期基本計画（素案）の分野のページの検査", "総合計画の分野の目標の字とページの検査",
                          "設計の物と関係に当たる表の検査", "数値にかかわる列の表の検査", "記述と統計の対応の照合し直し",
                          "物の種類をまたいで ID が重ならないことの検査", "試作のページの作成（幼保）",
                          "試作のページの作成（高齢者福祉・介護）", "試作のページの作成（公共施設の再編）",
                          "試作のページの作成（地域のあり方・自治会活動）", "分野の試作のページの作成", "論点ノートの画面の作成", "質問項目のページの例の作成",
                          "論点ノートの画面の検査", "公開した論点の ID のページがあること", "数値のページの作成",
                          "資料の表のページの作成（再編整備計画の表4）",
                          "資料の表のページの作成（子ども・子育て支援事業計画の表4）",
                          "資料の表のページの作成（再編整備計画 令和7年3月の版の表6）",
                          "資料の表のページの作成（懇話会の提言の表4）",
                          "資料の表のページの作成（基本構想の表4）",
                          "資料の表のページの作成（子ども・子育て支援事業計画の表37）",
                          "テーマのページの作成（幼保）", "MCP の応答の作成と比較"])


    def test_hayai(self):
        # --hayai は、画面と試作のページの作成と検査（試作のページの作成から、資料の表とテーマのページの作成まで）だけを除く
        names = [n for n, _ in kensa.hayai_steps()]
        self.assertEqual(len(names), 27)   # 2026-12-14 に1つ、2026-12-13 に5つ足した。前は 21
        self.assertEqual(names[-1], "MCP の応答の作成と比較")
        self.assertNotIn("論点ノートの画面の作成", names)
        self.assertIn("記述と表の対応の表の検査", names)

if __name__ == "__main__":
    unittest.main()
