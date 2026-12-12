"""第6次日野町総合計画の関連する個別計画と、指標の表（tools/sogo_kanren.py。SCHEMA.md 7.15）。"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import inputs  # noqa: E402
import sogo_kanren as sk  # noqa: E402
import suji as sj  # noqa: E402

PLANS = {"kodomo": "第３期日野町子ども・子育て支援事業計画", "a3": "第3期A計画", "a4": "第4期A計画",
         "shinrin": "日野町森林整備計画"}
BETSUMEI = [dict(namae="B計画", plan="shinrin", riyu="依頼者の決定")]
SERIES = {"a": ["a3", "a4"], "kodomo": ["kodomo"]}


def item(yobikata, id_=None, ate=None):
    a = {"yobikata": yobikata}
    if id_:
        a["id"] = id_
    if ate:
        a["ate"] = ate
    return {"bunya_no": "①", "aite": a}


class TestMusubu(unittest.TestCase):
    def test_musubu(self):
        self.assertEqual(sk.musubu(item("森林", "shinrin", {"dan": "seiki"}), PLANS, [], SERIES), (sk.META_ID, ["shinrin"]))
        self.assertEqual(sk.musubu(item("A計画", ate={"dan": "keiretsu", "series": "a", "kouho": "a4"}), PLANS, [], SERIES),
                         (sk.META_KEIRETSU, ["a3", "a4"]))
        self.assertEqual(sk.musubu(item("B計画"), PLANS, BETSUMEI, SERIES), (sk.BETSUMEI, ["shinrin"]))
        self.assertEqual(sk.musubu(item("日野町森林整備計画"), PLANS, [], SERIES), (sk.NASHI, []))   # 名前の字だけでは結ばない
        # メタデータで決まる名前には、別名の表を使わない
        self.assertEqual(sk.musubu(item("B計画", "kodomo"), PLANS, BETSUMEI, SERIES), (sk.META_ID, ["kodomo"]))
        with self.assertRaises(sk.KanrenError):
            sk.musubu(item("C計画", "nai"), PLANS, [], SERIES)
        with self.assertRaises(sk.KanrenError):
            sk.musubu(item("C計画", ate={"dan": "keiretsu", "series": "nai"}), PLANS, [], SERIES)

    def test_keiretsu_plans(self):
        metas = {"a4": {"keifu": [{"series": "a", "start_fy": 2025}]}, "a3": {"keifu": [{"series": "a", "start_fy": 2020}]},
                 "x": {"keifu": [{"series": "a", "start_fy": 2010}]}}
        self.assertEqual(sk.keiretsu_plans(metas, PLANS), {"a": ["a3", "a4"]})

    def test_meta_de_kimaru(self):
        sogo = {"①": [item("B計画", "shinrin"), item("D計画")]}
        rows = BETSUMEI + [dict(namae="D計画", plan="kodomo", riyu="r")]
        self.assertEqual(sk.meta_de_kimaru(rows, sogo), [(2, "B計画", "shinrin")])

    def test_check_betsumei(self):
        self.assertEqual(sk.check_betsumei(BETSUMEI, PLANS), [])
        self.assertEqual(len(sk.check_betsumei([dict(namae="x", plan="nai", riyu="r")], PLANS)), 1)
        self.assertEqual(len(sk.check_betsumei(BETSUMEI + BETSUMEI, PLANS)), 1)


class TestReal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.inp = inputs.Inputs()
            with open(os.path.join(inputs.ROOT, "teigi", "bunsho.tsv"), encoding="utf-8") as f:
                cls.m = sk.matome(cls.inp, sj.read_bunsho(f.read())[0])
        except inputs.InputError as e:
            raise unittest.SkipTest(str(e))

    def test_kazu(self):
        kei = [k for x in self.m.values() if x["kanren"] for k in x["kanren"]["keikaku"]]
        self.assertEqual(len(self.m), 34)
        self.assertEqual(len(kei), 96)
        n = {}
        for k in kei:
            n[k["musubi"]] = n.get(k["musubi"], 0) + 1
        self.assertEqual(n, {sk.META_ID: 15, sk.META_KEIRETSU: 23, sk.BETSUMEI: 8, sk.NASHI: 50})
        self.assertEqual(sum(len(x["shihyo"]) for x in self.m.values()), 33)
        self.assertEqual([no for no, x in self.m.items() if not x["shihyo"]], ["㉜"])

    def test_jinzai(self):
        k = next(k for k in self.m["㉝"]["kanren"]["keikaku"] if k["namae"] == "日野町人材育成基本方針")
        self.assertEqual((k["musubi"], k["shiryo"]), (sk.NASHI, ["doc:jinji-ikusei-hoshin"]))
        self.assertEqual(self.m["㉝"]["kanren"]["tokoro"], ["pt:sogo6/honpen-05/24"])

    def test_toshimaster(self):
        # 2026-12-12：総合計画の字「日野町都市計画マスタープラン」は、メタデータの相手の id で toshimaster に結ぶ
        for no in ("㉔", "㉕", "㉖"):
            k = next(k for k in self.m[no]["kanren"]["keikaku"] if k["namae"] == "日野町都市計画マスタープラン")
            self.assertEqual((k["musubi"], [p for p, _, _ in k["plans"]]), (sk.META_ID, ["toshimaster"]))

    def test_suji_no_ji(self):
        # 数値は入力の字のまま（75.0 を 75 にしない）
        rows = self.m["②"]["shihyo"][0]["rows"]
        self.assertEqual(rows[0][1:], ["72.2", "75.0", "78.0"])


if __name__ == "__main__":
    unittest.main()
