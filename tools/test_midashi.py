"""tools/midashi.py のテスト。"""
import unittest

import inputs
import jiko
import midashi


class MidashiTest(unittest.TestCase):
    def test_repo(self):
        # 12 は、検査で止める上限ではなく、超えた見出しを一覧に出す目安（依頼者の決定 2026-12-13。SCHEMA.md 7.9）
        zen, ooi = midashi.kazoeru(inputs.Inputs())
        self.assertEqual(jiko.MIDASHI_JOGEN, 12)
        self.assertTrue(all(k > jiko.MIDASHI_JOGEN for _, k in ooi))
        self.assertEqual(zen, 520)   # 2026-12-13 の論点の追加と、計画の見出しを分けて数えること。前は 501   # 公共施設の2つの論点（kokyo61・kokyo71）に総合管理計画の章立てを入れ、章立ての見出し2を足した（2026-11-30 その3）。前は 499   # 公共施設の14の論点に総合管理計画の章立てを入れ、章立ての見出し14を足した（2026-11-30 その2）。前は 485   # 公共施設の5つの論点に総合管理計画の章立てを入れ、章立ての見出し5を足した（2026-11-30）。前は 480   # 議案への質疑の読み取りの論点とまとまりを足した（2026-11-28）。前は 460   # 2026-11-28 に資料の段落の候補のまとまり3を足した（379）。計画の読み取りの候補のまとまりを足した


if __name__ == "__main__":
    unittest.main()
