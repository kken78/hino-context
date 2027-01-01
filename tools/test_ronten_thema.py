"""tools/ronten_thema.py のテスト（SCHEMA.md 9.17。2027-01-01）。"""
import copy
import io
import unittest

import inputs
import ronten_hyo as rh
import ronten_thema as rt


class TestKatachi(unittest.TestCase):
    def test_id(self):
        self.assertTrue(rt.katachi("見出し", "m00001"))
        self.assertFalse(rt.katachi("見出し", "m000001"))
        self.assertFalse(rt.katachi("項目", "t000001"))

    def test_ki(self):
        # 年度は4月から。年度の中を分ける出来事がある年度だけを、その月の前と後に分ける
        self.assertEqual(rt.nendo_no_ki("2021-03-12", "2024-07-11"), "令和2年度")
        self.assertEqual(rt.nendo_no_ki("2024-06-14", "2024-07-11"), "令和6年度（6月まで）")
        self.assertEqual(rt.nendo_no_ki("2024-09-13", "2024-07-11"), "令和6年度（7月から）")
        self.assertEqual(rt.nendo_no_ki("2025-03-12", "2024-07-11"), "令和6年度（7月から）")
        self.assertEqual(rt.nendo_no_ki("2024-06-14", ""), "令和6年度")

    def test_daicho(self):
        rows = [dict(zip(rt.COLUMNS_ID, r)) for r in (("見出し", "M01", "m00001", ""), ("見出し", "M02", "m00002", ""))]
        d = rt.Daicho(rows)
        self.assertEqual([d.hiku("見出し", "M01"), d.hiku("見出し", "M03"), d.hiku("対", "a#1")], ["m00001", "m00003", "t000001"])
        self.assertEqual(d.narabi()[1], ["見出し", "M02", "m00002", rh.HAZUSHITA])        # 無くなった物は、印を付けて残す
        with self.assertRaises(rt.ThemaError):
            d.hiku("見出し", "M01")
        with self.assertRaises(rt.ThemaError):
            rt.Daicho(rows + rows[:1])
        with self.assertRaises(rt.ThemaError):
            rt.Daicho([dict(rows[0], id="j000001")])


class TestRepo(unittest.TestCase):
    """コミット済みの表が通ることと、字を変えた表が、当たる検査で止まること。"""

    @classmethod
    def setUpClass(cls):
        cls.moto, cls.nyu = rt.Moto(), rt.Nyuryoku()
        cls.aru = rh.yomu([*rt.COLUMNS, rt.ID_THEMA])

    def ng(self, files, moto=None):
        return {n for n, _, bad in rt.kensa_zenbu(files, moto or self.moto, self.nyu) if bad}

    def naosu(self, f, erabu, **ran):
        """表 f の、erabu に当たる最初の行の列を変えた表を検査する。→ 止まった検査の番号の集まり。"""
        rows = inputs.read_tsv(self.aru[f], f)
        r = next(r for r in rows if erabu(r))
        r.update(ran)
        return self.ng(dict(self.aru, **{f: rh.tsv_ji(rt.COLUMNS[f], [[r[c] for c in rt.COLUMNS[f]] for r in rows], f)}))

    def test_repo(self):
        out = io.StringIO()
        self.assertEqual(rt.kensa(self.moto, self.nyu, out), 0, out.getvalue())
        self.assertIn("検査 17（表の形 4 と、決まりの 13）は全部通った", out.getvalue())

    def test_tomaru(self):
        def toben(r):
            return r["shu"] == "答弁"
        tsui = inputs.read_tsv(self.aru[rt.TS], rt.TS)
        hoka = next(r["moto"] for r in tsui if r["moto"] and r["shitsumon"] != tsui[0]["shitsumon"])
        giin = next(iter(self.nyu.ippan.values()))["member"]
        for ban, f, erabu, ran in (
                (0, rt.KO, toben, {"ki": "中"}),
                (1, rt.KO, toben, {"ronten": "r99999"}),
                (1, rt.DE, lambda r: True, {"moto": "doc:nai"}),
                (2, rt.TS, lambda r: r["moto"], {"moto": hoka}),
                (2, rt.TS, lambda r: rt.KOTAENAOSHI in r["chu"], {"chu": ""}),
                (3, rt.KO, toben, {"tsui": "t999999"}),
                (4, rt.KO, toben, {"tsui": ",".join(r["id"] for r in tsui[:40] if r["moto"])}),
                (5, rt.KO, lambda r: r["ki"] == "あと", {"ki": "前"}),
                (6, rt.KO, toben, {"bun_jotai": ""}),
                (6, rt.ZE, toben, {"bun": "町の考えが問われた"}),
                (7, rt.SH, lambda r: r["ireta"] == rt.IRETA, {"ireta": rt.IRENAI, "riyu": "テスト"}),
                (8, rt.TS, lambda r: True, {"chu": giin}),
                (9, rt.DT, lambda r: True, {"midashi": "m99999"}),
                (10, rt.ZE, toben, {"ki": "令和元年度"}),
                (11, rt.TO, lambda r: True, {"moto": hoka}),
                (12, rt.TS, lambda r: True, {"n": "99"})):
            with self.subTest(ban=ban, ran=ran):
                self.assertIn(ban, self.naosu(f, erabu, **ran))

    def test_kasanaru(self):
        m = copy.copy(self.moto)
        m.hyo = dict(m.hyo, **{"taio/ronten-keika.tsv": m.hyo["taio/ronten-keika.tsv"] + [{"id": "m00001"}]})
        self.assertEqual(self.ng(self.aru, m), {13})

    def test_tasu(self):
        # 表のもとの途中に見出しを足しても、ほかの ID は変わらず、足した見出しに続きの番号が付く
        m = copy.copy(self.moto)
        m.midashi = m.midashi[:3] + [dict(m.midashi[0], bango="X01", name="テストの見出し")] + m.midashi[3:]
        ato = inputs.read_tsv(rt.Tsukuru(m, self.nyu).files()[rt.MI], rt.MI)
        mae = inputs.read_tsv(self.aru[rt.MI], rt.MI)
        self.assertEqual([r for r in ato if r["name"] != "テストの見出し"], mae)
        self.assertEqual(ato[3]["id"], f"m{len(mae) + 1:05d}")

    def test_tomaru_moto(self):
        m = copy.copy(self.moto)
        m.bunya_taio = []
        with self.assertRaises(rt.ThemaError):
            rt.Tsukuru(m, self.nyu)
        m = copy.copy(self.moto)
        m.komoku = [dict(m.komoku[0], tsui="nai#1")]
        with self.assertRaises(rt.ThemaError):
            rt.Tsukuru(m, self.nyu)


if __name__ == "__main__":
    unittest.main()
