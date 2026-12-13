"""tools/kijutsu_tokei.py（記述と統計の対応の照合し直し。SCHEMA.md 7.21）のテスト。"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import inputs  # noqa: E402
import kijutsu_tokei as kt  # noqa: E402

SID = "0000009022_20260601_0003"
SHA = {inputs.HS: "a" * 40, inputs.SP: "b" * 40, inputs.TD: "c" * 40}
LOCK = {k: {"sha": v, "files": []} for k, v in SHA.items()}
TORI = {"kokusei", "noka"}


def gyo(kijutsu, nyuryoku, tokei="kokusei", shu="統計の名前", yomi="一致", inyo="国勢調査の人口", sha=None):
    return dict(kijutsu=kijutsu, tokei=tokei, namae="国勢調査", shu=shu, inyo=inyo, yomi=yomi, nyuryoku=nyuryoku,
                sha=SHA[nyuryoku] if sha is None else sha)


HONBUN = {f"sp:{SID}/3": ["令和7年 国勢調査の人口 速報値"], "pt:kodomo/honpen/5": ["国勢調査の\n人口です"],
          "doc:tokei-r6-sugata/2": ["別の字"]}


class TestKatachi(unittest.TestCase):
    def test_ok(self):
        bad, rows = kt.katachi([gyo(f"sp:{SID}/3", inputs.HS), gyo("pt:kodomo/honpen/5", inputs.SP),
                                gyo("doc:tokei-r6-sugata/2", inputs.TD, shu="項目の名前")], TORI)
        self.assertEqual(bad, [])
        self.assertEqual([d["_kind"] for d in rows], ["para", "pt", "doc"])
        self.assertEqual([d["_n"] for d in rows], [2, 3, 4])

    def test_stops(self):
        bad, _ = kt.katachi([gyo(f"sp:{SID}", inputs.HS),                 # 発言の ID で、段落でない
                             gyo(f"sp:{SID}/3-4", inputs.HS),             # 段落の範囲
                             gyo("plan:kodomo", inputs.SP),               # ページでない
                             gyo("pt:kodomo/honpen/5", inputs.TD),        # 入力が違う
                             gyo(f"sp:{SID}/3", inputs.HS, shu="名前"),
                             gyo(f"sp:{SID}/3", inputs.HS, yomi="不一致"),
                             gyo(f"sp:{SID}/3", inputs.HS, tokei="kome")], TORI)
        self.assertEqual(len(bad), 7)
        self.assertIn("2行：kijutsu の形", bad[0])
        self.assertIn("3行：kijutsu の形", bad[1])
        self.assertIn("4行：kijutsu の形", bad[2])
        self.assertIn("5行：nyuryoku「hino-town-docs」", bad[3])
        self.assertIn("6行：shu「名前」", bad[4])
        self.assertIn("7行：yomi「不一致」", bad[5])
        self.assertIn("8行：tokei「kome」", bad[6])


class TestTsukaeru(unittest.TestCase):
    def test_tsukaeru(self):
        _, rows = kt.katachi([gyo(f"sp:{SID}/3", inputs.HS),
                              gyo("pt:kodomo/honpen/5", inputs.SP),                    # 空白を除くと合う
                              gyo("doc:tokei-r6-sugata/2", inputs.TD),                 # 本文に無い
                              gyo(f"sp:{SID}/9", inputs.HS),                           # 段落が無い
                              gyo(f"sp:{SID}/3", inputs.HS, sha="d" * 40)], TORI)      # 版が違う
        ok, ng = kt.tsukaeru(rows, LOCK, HONBUN.get)
        self.assertEqual([d["_n"] for d in ok], [2, 3])
        self.assertEqual([(d["_n"], r) for d, r in ng], [(4, [kt.R_INYO]), (5, [kt.R_NAI]), (6, [kt.R_SHA])])


class TestRonten(unittest.TestCase):
    def test_ronten(self):
        shudai = [dict(hani=f"sp:{SID}/2-4,sp:{SID}/7", jiko="x1", yomi="一致"),
                  dict(hani=f"sp:{SID}/3", jiko="x2", yomi="1回だけ")]
        kisai = [dict(shiryo="pt:kodomo/honpen/5", jiko="y1", yomi="1回だけ"),
                 dict(shiryo="pt:kodomo/honpen/6", jiko="y2", yomi="一致")]
        _, rows = kt.katachi([gyo(f"sp:{SID}/3", inputs.HS), gyo(f"sp:{SID}/5", inputs.HS),
                              gyo("pt:kodomo/honpen/5", inputs.SP), gyo("doc:tokei-r6-sugata/2", inputs.TD)], TORI)
        para, page = kt.ronten_saki(shudai, kisai)
        self.assertEqual([kt.ronten_of(d, para, page) for d in rows], [{"x1", "x2"}, set(), {"y1"}, set()])
        para, page = kt.ronten_saki(shudai, kisai, icchi=True)
        self.assertEqual([kt.ronten_of(d, para, page) for d in rows], [{"x1"}, set(), set(), set()])


class TestRepo(unittest.TestCase):
    def test_repo(self):
        self.assertEqual(kt.main(["--kensa"]), 0)

    def test_tsukaikata(self):
        self.assertEqual(kt.main([]), 2)


if __name__ == "__main__":
    unittest.main()
