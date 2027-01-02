"""tools/ronten_hyo.py のテスト（SCHEMA.md §9。2026-12-29）。"""
import copy
import io
import json
import os
import tempfile
import unittest

import inputs
import ronten_hyo as rh


class TestKatachi(unittest.TestCase):
    def test_lock(self):
        lock = rh.load_lock()
        self.assertEqual(sorted(lock), sorted([inputs.HS, inputs.TD, inputs.SP]))
        for kowasu in (lambda x: x.pop(inputs.TD), lambda x: x[inputs.HS].update(sha="e701914")):
            bad = copy.deepcopy(lock)
            kowasu(bad)
            with tempfile.TemporaryDirectory() as d:
                path = os.path.join(d, "lock.json")
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(bad, f)
                with self.assertRaises(inputs.InputError):
                    rh.load_lock(path)

    def test_shiryo_id(self):
        self.assertEqual(rh.shiryo_id({"shiryo_key": ["pt:youho/honpen/4"]}), (["pt:youho/honpen/4"], ""))
        self.assertIsNone(rh.shiryo_id({"shiryo_key": "pt:youho/honpen"})[0])
        self.assertIsNone(rh.shiryo_id({"shiryo_key": ["doc:a/1"], "shiryo_key_kekka": "名前で決めた"})[0])
        self.assertIsNone(rh.shiryo_id({})[0])

    def test_inyo_shu(self):
        self.assertEqual(rh.inyo_shu(["pt:sogo6/honpen/3"]), "kakiutsushi")
        self.assertEqual(rh.inyo_shu(["pt:youho/honpen/4"]), "moji")

    def test_tsv_ji(self):
        self.assertEqual(rh.tsv_ji(["a", "b"], [["x\ty", "1\n2"]], "t"), "a\tb\nx y\t1\\n2\n")
        with self.assertRaises(rh.RontenError):
            rh.tsv_ji(["a", "b"], [["x"]], "t")

    def test_modoru(self):
        self.assertEqual(rh.modoru({"b": {"a"}, "c": {"b"}}), [])
        self.assertEqual(sorted(rh.modoru({"b": {"a"}, "a": {"b"}, "c": {"a"}})), ["a", "b"])

    def test_chigai(self):
        self.assertEqual(rh.chigai({"f": "h\n1\n2\n"}, {"f": "h\n1\n2\n"}), [])
        self.assertEqual(rh.chigai({"f": "h\n1\n2\n"}, {"f": "h\n1\n3\n"}),
                         ["f：違う行 1（最初は 3 行目。コミット済み 2 行、作り直し 2 行）"])
        self.assertEqual(rh.chigai({"f": "h\n"}, {}), ["f：ファイルが無い"])


class TestRepo(unittest.TestCase):
    """コミット済みの表が通ることと、字を変えた表が、当たる検査で止まること。"""

    @classmethod
    def setUpClass(cls):
        cls.moto, cls.nyu = rh.Moto(), rh.Nyuryoku()
        cls.aru = rh.yomu([*rh.COLUMNS, *rh.COLUMNS_MOTO])

    def tomaru(self, f, a, b):
        files = dict(self.aru)
        self.assertIn(a, files[f])
        files[f] = files[f].replace(a, b, 1)
        ck = rh.kensa_zenbu(files, self.moto, self.nyu)
        return [n for n, (_, bad) in enumerate(ck, 1) if bad]

    def test_repo(self):
        out = io.StringIO()
        self.assertEqual(rh.kensa(self.moto, self.nyu, out), 0, out.getvalue())
        self.assertIn("検査 52 は全部通った", out.getvalue())

    def test_tomaru(self):
        keika = self.aru["taio/ronten-keika.tsv"].split("\n")[1].split("\t")
        inyo = keika[rh.COLUMNS["taio/ronten-keika.tsv"].index("inyo")]
        self.assertIn(29, self.tomaru("taio/ronten-keika.tsv", "\t" + inyo + "\t", "\t" + inyo + "ほげ\t"))
        self.assertIn(23, self.tomaru("taio/ronten-keika.tsv", "\t" + keika[5] + "\t", "\t" + keika[5] + "/9999\t"))
        self.assertEqual([2], [n for n in self.tomaru("teigi/ronten.tsv", "\nr00002\t", "\nr2\t") if n == 2])
        self.assertIn(11, self.tomaru("teigi/ronten-mae.tsv", "\nkaigo21\t", "\nkaigo01\t"))
        self.assertIn(39, self.tomaru(rh.ID_KEIKA, "\nk000002\t", "\nk000001\t"))
        self.assertIn(41, self.tomaru(rh.ID_RONTEN, "\tr00001\t", "\tr09999\t"))
        self.assertEqual([42], self.tomaru(rh.ID_RONTEN, "\t\n", "\tx\n"))
        kara = "\n" + self.aru[rh.ID_KEIKA].split("\n")[1]
        self.assertIn(40, self.tomaru(rh.ID_KEIKA, kara, kara * 2))
        self.assertEqual([32], [n for n in self.tomaru("taio/ronten-yosan.tsv", "\nfh:", "\nxx:") if n == 32])

    def test_tomaru_thema(self):
        # テーマの論点の行だけは、説明の文のもとが空で、位置づけが無い。ほかのページの行のもとを空にするか、テーマの行にもとか位置づけを書くと止まる
        PG, NK = "teigi/ronten-page.tsv", "teigi/ronten-naka.tsv"
        gyo = self.aru[PG].rstrip("\n").split("\n")
        c = rh.COLUMNS[PG].index("setsumei_moto")
        tema = gyo[-1].split("\t")
        self.assertEqual((tema[0], tema[1], tema[c]), ("r03027", "kadai-hoshin", ""))
        mae = gyo[1].split("\t")
        self.assertIn(18, self.tomaru(PG, gyo[1], "\t".join(mae[:c] + [""] + mae[c + 1:])))
        self.assertEqual([16], self.tomaru(PG, gyo[-1], "\t".join(tema[:c] + [mae[c].split(";")[0]] + tema[c + 1:])))
        self.assertEqual([46], self.tomaru(PG, gyo[-1], gyo[-1].replace("\tkadai-hoshin\t", "\tjigyo\t")))
        self.assertIn(19, self.tomaru("taio/ronten-ichi.tsv", "\nr", "\nr03027\t①\t1人\t\t\nr"))
        self.assertEqual([46], self.tomaru(NK, "\nr03027\tr03031\t1人\t", ""))


class TestMae(unittest.TestCase):
    """前の ID と移った先の表は、同じ mae と saki の組を2行持たないこと（SCHEMA.md 9.5。2026-12-31）。"""

    F = "teigi/ronten-mae.tsv"

    @classmethod
    def setUpClass(cls):
        cls.moto, cls.nyu = rh.Moto(), rh.Nyuryoku()

    def gyo(self, moto):
        return inputs.read_tsv(rh.Tsukuru(moto, self.nyu).files()[self.F], self.F)

    def test_kumi(self):
        rows = self.gyo(self.moto)
        self.assertEqual(len(rows), 1475)
        self.assertEqual(len({(r["mae"], r["saki"]) for r in rows}), 1475)
        self.assertEqual(len({r["mae"] for r in rows}), 1071)

    def test_kikai(self):
        # 案の表（mae-an.tsv）に無く、行き先の表だけにある組は、「機械」の行になる。ほかの行は変わらない
        n = next(n for n, r in enumerate(self.moto.mae) if r["wake"] == "計画の記述")
        m = copy.copy(self.moto)
        m.mae = self.moto.mae[:n] + self.moto.mae[n + 1:]
        mae, ato = self.gyo(self.moto), self.gyo(m)
        kieta = [r for r in mae if r not in ato]
        self.assertEqual([(r["mae"], r["yomi"]) for r in kieta], [(self.moto.mae[n]["mae"], "1人")])
        self.assertEqual([r for r in ato if r not in mae], [dict(kieta[0], yomi="機械", chu="")])
        self.assertEqual(len(ato), len(mae))

    def test_tomaru(self):
        # 読みの状態だけが違う行を足しても、同じ行を足しても、検査で止まる
        aru = rh.yomu([*rh.COLUMNS, *rh.COLUMNS_MOTO])
        gyo = next(g for g in aru[self.F].split("\n") if "\t計画の記述\t1人\t" in g)
        for tasu in (gyo.replace("\t1人\t", "\t機械\t"), gyo):
            files = dict(aru, **{self.F: aru[self.F] + tasu + "\n"})
            self.assertEqual([45], [n for n, (_, bad) in enumerate(rh.kensa_zenbu(files, self.moto, self.nyu), 1) if bad])


class TestDaicho(unittest.TestCase):
    """表のもとの写しに足す・外すを行っても、ほかの ID が変わらず、番号を使い回さないこと。"""

    @classmethod
    def setUpClass(cls):
        cls.moto, cls.nyu = rh.Moto(), rh.Nyuryoku()
        cls.mae = cls.ids(rh.Tsukuru(cls.moto, cls.nyu).files())

    @staticmethod
    def ids(files):
        """→ {台帳: {キー: (ID, 外した印)}}"""
        return {f: {rh.daicho_key(f, r): (r["id"], r["hazushita"]) for r in inputs.read_tsv(files[f], f)}
                for f in (rh.ID_RONTEN, rh.ID_KEIKA)}

    def tsukuru(self, naosu, daicho=None):
        """表のもとの写しを naosu(page) で直して作る。→ (作ったファイルの字, 台帳, 次に渡す台帳の行)"""
        m = copy.copy(self.moto)
        m.page = dict(m.page, J003=copy.deepcopy(m.page["J003"]))
        naosu(m.page["J003"])
        m.daicho = daicho or m.daicho
        files = rh.Tsukuru(m, self.nyu).files()
        return files, self.ids(files), {f: inputs.read_tsv(files[f], f) for f in (rh.ID_RONTEN, rh.ID_KEIKA)}

    def tashita(self, ato, f, mae=None):
        """前からある物の ID と印が1つも変わっていないことを確認し、足した物を返す。"""
        mae = mae or self.mae
        self.assertEqual({k: ato[f][k] for k in mae[f]}, mae[f])
        return [v for k, v in ato[f].items() if k not in mae[f]]

    @staticmethod
    def tasu_gyo(page, inyo_nashi="テストで足した行"):
        """ページの途中に、質問と答弁の番号が無い行を1つ足す。"""
        moto = next(x for x in page["keika"] if not x.get("gyo") and x["shurui"] not in rh.SHITSUMON)
        page["keika"].insert(1, dict(moto, inyo="", naiyo=inyo_nashi))

    def test_gyo_tasu(self):
        files, ato, _ = self.tsukuru(self.tasu_gyo)
        self.assertEqual(self.tashita(ato, rh.ID_RONTEN), [])
        tsugi = f"k{len(self.mae[rh.ID_KEIKA]) + 1:06d}"
        self.assertEqual(self.tashita(ato, rh.ID_KEIKA), [(tsugi, "")])
        aru = rh.yomu(["taio/ronten-keika.tsv"])["taio/ronten-keika.tsv"].split("\n")
        tsukutta = files["taio/ronten-keika.tsv"].split("\n")
        self.assertEqual([x for x in tsukutta if not x.startswith(tsugi)], aru)

    def test_ronten_tasu(self):
        def tasu(page):
            page["kotogara"].insert(1, {"id": "T99", "namae": "テストの論点", "shurui": "torikumi", "shurui_jotai": "一致"})
        _, ato, _ = self.tsukuru(tasu)
        tsugi = 1 + max(rh.bango(rh.ID_RONTEN, i) or 0 for i, _ in self.mae[rh.ID_RONTEN].values())
        self.assertEqual(self.tashita(ato, rh.ID_RONTEN), [(f"r{tsugi:05d}", "")])
        self.assertEqual(self.tashita(ato, rh.ID_KEIKA), [])

    def test_gyo_nozoku(self):
        # 足した行（最後の番号）を除き、そのあと別の行を足す。除いた番号は使い回さず、同じ行が戻れば前の ID を使う
        n = len(self.mae[rh.ID_KEIKA])
        _, tasu, d1 = self.tsukuru(self.tasu_gyo)
        _, nozoku, d2 = self.tsukuru(lambda page: page["keika"].pop(0), d1)
        key, = set(tasu[rh.ID_KEIKA]) - set(self.mae[rh.ID_KEIKA])
        kieta = [k for k, v in nozoku[rh.ID_KEIKA].items() if v[1] == rh.HAZUSHITA]
        self.assertEqual(len(kieta), 2)
        self.assertEqual(nozoku[rh.ID_KEIKA][key], (f"k{n + 1:06d}", rh.HAZUSHITA))
        self.assertEqual({k: v[0] for k, v in nozoku[rh.ID_KEIKA].items()}, {k: v[0] for k, v in tasu[rh.ID_KEIKA].items()})
        _, betsu, _ = self.tsukuru(lambda page: self.tasu_gyo(page, "別の行"), d2)
        self.assertEqual([v for k, v in betsu[rh.ID_KEIKA].items() if k not in tasu[rh.ID_KEIKA]], [(f"k{n + 2:06d}", "")])
        self.assertEqual(betsu[rh.ID_KEIKA][key], (f"k{n + 1:06d}", rh.HAZUSHITA))
        _, modoru, _ = self.tsukuru(self.tasu_gyo, d2)
        self.assertEqual(modoru, tasu)

    def test_hajimete(self):
        # 台帳が無いときは、表のもとの並びの順に番号を付ける。いまの台帳と同じになる
        _, ato, _ = self.tsukuru(lambda page: None, {rh.ID_RONTEN: [], rh.ID_KEIKA: []})
        self.assertEqual(ato, self.mae)

    def test_tomaru(self):
        d = {f: [dict(r) for r in rows] for f, rows in self.moto.daicho.items()}
        d[rh.ID_RONTEN][0]["id"] = "r99999"          # 旧版の ID の論点の台帳の ID を変える
        with self.assertRaises(rh.RontenError):
            self.tsukuru(lambda page: None, d)
        d = dict(self.moto.daicho)
        d[rh.ID_KEIKA] = d[rh.ID_KEIKA] + d[rh.ID_KEIKA][:1]
        with self.assertRaises(rh.RontenError):
            self.tsukuru(lambda page: None, d)


class TestNaoshi(unittest.TestCase):
    """数値の項目の名前の直しの表（SCHEMA.md 9.10。2026-12-30）。"""

    @classmethod
    def setUpClass(cls):
        cls.moto, cls.nyu = rh.Moto(), rh.Nyuryoku()

    @staticmethod
    def gyo(ronten, mae, atai, komoku):
        return dict(zip(rh.COLUMNS_NAOSHI, (ronten, mae, atai, komoku)))

    def moto_ni(self, naoshi):
        m = copy.copy(self.moto)
        m.naoshi = naoshi
        return m

    def test_jisho(self):
        a, b = self.gyo("r1", "前", "", "後"), self.gyo("r1", "前", "3人", "後の人数")
        jisho = rh.naoshi_jisho([a, b])
        self.assertEqual(jisho, {("r1", "前", ""): "後", ("r1", "前", "3人"): "後の人数"})
        self.assertEqual(rh.naoshi_key(jisho, "r1", "前", "3人"), ("r1", "前", "3人"))
        self.assertEqual(rh.naoshi_key(jisho, "r1", "前", "4人"), ("r1", "前", ""))
        self.assertIsNone(rh.naoshi_key(jisho, "r2", "前", "3人"))
        self.assertIsNone(rh.naoshi_key({("r1", "前", "3人"): "後"}, "r1", "前", "4人"))
        for bad in ([a, dict(a, komoku="別")], [dict(a, komoku=" ")], [dict(a, komoku="前")]):
            with self.assertRaises(rh.RontenError):
                rh.naoshi_jisho(bad)

    def test_ateru(self):
        # 直しの表を当てない表との違いは、数値の表の komoku の欄だけで、値も同じ直しは、その値の行だけに当たる
        mae, ato = (rh.Tsukuru(m, self.nyu).files() for m in (self.moto_ni([]), self.moto))
        f = "taio/ronten-suji.tsv"
        self.assertEqual([k for k in mae if mae[k] != ato[k]], [f])
        jisho, kazu = rh.naoshi_jisho(self.moto.naoshi), {True: 0, False: 0}
        x, y = (inputs.read_tsv(t[f], f) for t in (mae, ato))
        self.assertEqual(len(x), len(y))
        for a, b in zip(x, y):
            self.assertEqual(dict(a, komoku=""), dict(b, komoku=""))
            key = rh.naoshi_key(jisho, a["ronten"], a["komoku"], a["atai"])
            self.assertEqual(b["komoku"], jisho[key] if key else a["komoku"])
            if key:
                kazu[bool(key[2])] += 1
        self.assertEqual(kazu, {True: 8, False: 3413})          # 中身が同じになって、1つにまとめた行を除いた数

    def test_tomaru(self):
        # 当たる数値の行が無い直しがあれば、作るときも、検査でも止まる
        m = self.moto_ni(self.moto.naoshi + [self.gyo("r00001", "無い名前", "", "直した名前")])
        with self.assertRaises(rh.RontenError):
            rh.Tsukuru(m, self.nyu)
        aru = rh.yomu([*rh.COLUMNS, *rh.COLUMNS_MOTO])
        self.assertEqual([43], [n for n, (_, bad) in enumerate(rh.kensa_zenbu(aru, m, self.nyu), 1) if bad])

    def test_tomaru_komoku(self):
        # 直していない名前、直した名前のどちらを変えても、検査で止まる
        f = "taio/ronten-suji.tsv"
        aru = rh.yomu([*rh.COLUMNS, *rh.COLUMNS_MOTO])
        gyo = aru[f].split("\n")
        naoshita = {(r["ronten"], r["komoku"]) for r in self.moto.naoshi}
        ari = [tuple(g.split("\t")[c] for c in (0, 2)) in naoshita for g in gyo[1:-1]]
        for n in (1 + ari.index(True), 1 + ari.index(False)):
            r = gyo[n].split("\t")
            r[2] += "ほげ"
            files = dict(aru, **{f: "\n".join(gyo[:n] + ["\t".join(r)] + gyo[n + 1:])})
            self.assertEqual([44], [n for n, (_, bad) in enumerate(rh.kensa_zenbu(files, self.moto, self.nyu), 1) if bad])


class TestShogo(unittest.TestCase):
    """数値と引用の、もとの資料との照合と、読み直して照合した直しの表（SCHEMA.md 9.10。2027-01-02）。"""

    @classmethod
    def setUpClass(cls):
        cls.moto, cls.nyu = rh.Moto(), rh.Nyuryoku()
        cls.hon = rh.Honbun(cls.nyu)
        cls.aru = rh.yomu([*rh.COLUMNS, *rh.COLUMNS_MOTO])
        cls.suji = inputs.read_tsv(cls.aru["taio/ronten-suji.tsv"], "suji")

    def tomaru(self, f, a, b):
        self.assertIn(a, self.aru[f])
        files = dict(self.aru, **{f: self.aru[f].replace(a, b, 1)})
        return [n for n, (_, bad) in enumerate(rh.kensa_zenbu(files, self.moto, self.nyu), 1) if bad]

    def test_suji_ji(self):
        # 続いた数字を1つの数とする。3 は 307 に当たらない。本文では、空白で区切った表の欄の数も引く
        self.assertEqual(rh.suji_ji("２，１９４人分"), {"2194"})
        self.assertEqual(rh.suji_ji("307号沿いに開店"), {"307"})
        self.assertEqual(rh.suji_ji("6,863万9,000円"), {"6863", "9000"})
        self.assertEqual(rh.suji_ji("か所 0 1", True), {"01", "0", "1"})

    def test_aru(self):
        m, t = "sp:0000005598_20201214_0077/2", "地方自治法第163条の規定により４年となっております。"
        self.assertTrue(self.hon.aru(t, m))
        self.assertTrue(self.hon.aru("地方自治法第163条の規定により…令和６年９月30日までの４年が任期となっております。", m))
        self.assertFalse(self.hon.aru("令和６年９月30日までの４年が任期となっております。…地方自治法第163条の規定により", m))      # 並びの順が違う
        self.assertFalse(self.hon.aru("地方自治法第163条の規定により\\n令和６年９月30日までの４年が任期となっております。", m))      # 省略の印が無い
        self.assertIsNone(self.hon.aru("字", "fh:nai/e001"))

    def test_naoshi(self):
        # 扱いと直す欄が合わない直し、行を決める字が重なる直し、当たる行が無い直しは止まる
        a = self.moto.suji_naoshi[0]
        for bad in ([a, a], [dict(a, atsukai="ほか")], [dict(a, atsukai="出さない")], [dict(a, moto="")]):
            with self.assertRaises(rh.RontenError):
                rh.suji_naoshi_jisho(bad)
        b = self.moto.inyo_naoshi[0]
        for bad in ([b, b], [dict(b, hyo="yoin")], [dict(b, inyo="")]):
            with self.assertRaises(rh.RontenError):
                rh.inyo_naoshi_jisho(bad)
        for na, rows in (("suji_naoshi", [dict(a, atai_mae="無い値")]), ("inyo_naoshi", [dict(b, inyo_mae="違う字")])):
            m = copy.copy(self.moto)
            setattr(m, na, getattr(m, na)[1:] + rows)
            with self.assertRaises(rh.RontenError):
                rh.Tsukuru(m, self.nyu)

    def test_kazu(self):
        r = [x for x in self.suji if x["dasanai"]]
        self.assertEqual((len(self.suji), len(r)), (8357, 21))
        self.assertEqual({x["dasanai"] for x in r}, set(rh.DASANAI))
        # 資料のページをもとの場所に直した行は、もとの資料との関係の列も、資料の行の形になる
        n = {x["moto"] for x in self.moto.suji_naoshi if x["atsukai"] == "資料"}
        self.assertEqual({(x["genten_kankei"], x["genten"] == x["moto"], x["ato"]) for x in self.suji if x["moto"] in n and x["inyo"]}, {(rh.KONO_SHIRYO, True, "")})

    def test_tomaru(self):
        f = "taio/ronten-suji.tsv"
        gyo = self.aru[f].split("\n")
        x = next(g for g in gyo[1:] if "\t約2,260万円\t" in g)
        self.assertIn(47, self.tomaru(f, x, x.replace("\t約2,260万円\t", "\t約260万円\t")))
        self.assertIn(50, self.tomaru(f, x, x + "\n" + x))
        y = next(g for g in gyo[1:] if f"\t{rh.ONAJI_ATAI}\t" in g)
        self.assertEqual([51], self.tomaru(f, y, y.replace(f"\t{rh.ONAJI_ATAI}\t", "\tほか\t")))
        k = "taio/ronten-kisai.tsv"
        z = next(i for i in self.moto.inyo_naoshi if i["hyo"] == "kisai" and "…" in i["inyo"])
        self.assertEqual([48], self.tomaru(k, z["inyo"], z["inyo"].replace("…", "", 1)))
        self.assertIn(49, self.tomaru(k, z["inyo"], "〔表。この記述の下に表で示します〕" + z["inyo"]))
        # まだ直していない行の一覧に、いまは合う行があると止まる
        m = copy.copy(self.moto)
        m.nokori = m.nokori + [dict(hyo="kisai", ronten="r00001", moto="pt:a/b/1", ji="字", riyu="")]
        self.assertEqual([48], [n for n, (_, bad) in enumerate(rh.kensa_zenbu(self.aru, m, self.nyu), 1) if bad])


if __name__ == "__main__":
    unittest.main()
