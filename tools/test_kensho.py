"""tools/kensho.py のテスト（SCHEMA.md 7.12）。"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import inputs  # noqa: E402
import kensho as ks  # noqa: E402

# 入力のまとめた見出しの注の字の型（DOCS_SCHEMA.md §13.17）。字を2つに分けて書く（tools/kensho.py の RE_MATOME と同じ）
MATOME = "原" "典では、見出し「{}」の下に、ひとまとめに書かれている"


def inp_or_none():
    try:
        return inputs.Inputs()
    except inputs.InputError:
        return None


class TestParts(unittest.TestCase):
    def test_midashi(self):
        ran = ks.read_ran()
        # 入力の note の「欄の見出しが決まりと違う」の字が、欄の表の候補にあれば、その字
        m, bad = ks.midashi(dict(note="欄の見出しが決まりと違う：「●実施できていないこと・困難なこと」。決まりの見出しが無い："
                                      "「●実施できていないこと」・「●実施が困難なこと」"), ran)
        self.assertEqual((m["dekiteinai"], m["seika"], m["konnan"], bad),
                         ("実施できていないこと・困難なこと", "実施したことの成果や効果", "実施が困難なこと", []))
        m, _ = ks.midashi(dict(note="欄の見出しが決まりと違う：「●実施していること」。決まりの見出しが無い：「●実施したことの成果や効果」"),
                          ran)
        self.assertEqual(m["seika"], "実施していること")
        self.assertEqual(ks.midashi(dict(note=""), ran)[0]["seika"], "実施したことの成果や効果")
        # note に無い欄は、候補のうちシートのページの文字にある最初のもの（令和3・4年度の報告書は「実施していること」）
        self.assertEqual(ks.midashi(dict(note=""), ran, ks.norm("●実施していること ・…"))[0]["seika"], "実施していること")
        # 令和3年度の《》≪≫ の見出しも、字を除いて候補と照合する
        m, bad = ks.midashi(dict(note="欄の見出しが決まりと違う：「《実施していること》」・「≪実施できていないこと≫」"), ran)
        self.assertEqual((m["seika"], m["dekiteinai"], bad), ("実施していること", "実施できていないこと", []))
        # 候補に無い見出しは問題
        self.assertEqual(len(ks.midashi(dict(doc="d", page="1", note="欄の見出しが決まりと違う：「●無い見出し」"), ran)[1]), 1)

    def test_tani_tsuki(self):
        self.assertEqual(ks.tani_tsuki("52", "回"), "52回")
        self.assertEqual(ks.tani_tsuki("88,000", "人"), "88,000人")
        self.assertEqual(ks.tani_tsuki("(測定しない)", "集落"), "(測定しない)")
        self.assertEqual(ks.tani_tsuki("", "回"), "")
        self.assertEqual(ks.tani_tsuki("52", ""), "52")

    def test_kenshu(self):
        sh = dict(doc=ks.DOC, page="46", tasseido="41.3%", note="")
        kp = dict(doc=ks.DOC, page="46", shihyo_n="1", shu="nendo", nendo="令和３年度", note="")
        bn = dict(doc=ks.DOC, page="46", ran="jokyo", n="1", note="")
        tn = dict(doc=ks.DOC, page="46", n="1", ji="図書館", note="")

        def au(table, row, checked="✓", reviewer="auto:pdftext", note=""):
            return dict(table=table, row=row, checked=checked, reviewer=reviewer, note=note)
        st = dict(sheet=[sh], kpi=[kp], bun=[bn], tantou=[tn],
                  audit=[au("senryaku-sheet", f"{ks.DOC}/46"),
                         au("senryaku-kpi", f"{ks.DOC}/46/1/nendo/令和３年度", "", note="要人確認:段1 nendo：合わない"),
                         au("senryaku-bun", f"{ks.DOC}/46/jokyo/1"), au("senryaku-tantou", f"{ks.DOC}/46/1", reviewer="auto:ai")])
        out, nashi, bad, hito = ks.kenshu(st)
        self.assertEqual((len(out["sheet"]), len(out["kpi"]), len(out["bun"]), len(out["tantou"]), nashi, bad, hito),
                         (1, 0, 1, 1, {(ks.DOC, "46"): {"kpi": 1}}, [], {(ks.DOC, "46"): False}))
        # 全部の行（担当部署の欄の行を含む）に人の印があれば、人の確認が済んだシート
        st2 = dict(st, audit=[dict(a, reviewer="依頼者") for a in st["audit"]])
        self.assertEqual(ks.kenshu(st2)[3], {(ks.DOC, "46"): True})
        st2["audit"][3]["reviewer"] = "auto:ai"
        self.assertEqual(ks.kenshu(st2)[3], {(ks.DOC, "46"): False})
        # 台帳に行が無ければ問題
        self.assertEqual(len(ks.kenshu(dict(st, audit=st["audit"][:1]))[2]), 3)
        # checked が空の担当部署の欄の行は、欄を残して字を出さない
        st7 = dict(st, audit=st["audit"][:3] + [au("senryaku-tantou", f"{ks.DOC}/46/1", "", note="要人確認:段1 ji：無い字")])
        out, nashi, bad, _ = ks.kenshu(st7)
        self.assertEqual((out["tantou"][0]["ji"], out["tantou"][0]["_mada"], nashi, bad),
                         ("", ["ji"], {(ks.DOC, "46"): {"kpi": 1}}, []))
        # 起票の2人の読みが違って空の欄は、空のまま出す。人が画像で決めた欄は、値を出す
        tn2 = dict(tn, ji="", note="ji は2人の読みが違う（a「Ｒ３：住民課」、b「R3：住民課」）。書いていない")
        st8 = dict(st, tantou=[tn2], audit=st["audit"][:3] + [au("senryaku-tantou", f"{ks.DOC}/46/1", "",
                                                               note="要人確認:段1 ji：空")])
        out, _, bad, _ = ks.kenshu(st8)
        self.assertEqual((out["tantou"][0]["_chigau"], out["tantou"][0]["_mada"], bad), (["ji"], [], []))
        tn3 = dict(tn2, ji="R3：住民課", note=tn2["note"] + "。人が画像で決めた：ji はページの字（2026-11-29、kken78）")
        out, _, bad, _ = ks.kenshu(dict(st, tantou=[tn3]))
        self.assertEqual((out["tantou"][0]["_chigau"], out["tantou"][0]["ji"], bad), ([], "R3：住民課", []))
        # checked が空のシートの行は、段1 で合わない列だけを空にして出す
        st3 = dict(st, audit=[au("senryaku-sheet", f"{ks.DOC}/46", "", note="要人確認:段1 tasseido：読み直せない。要人確認:H4 3点")]
                   + st["audit"][1:])
        out, _, bad, _ = ks.kenshu(st3)
        self.assertEqual((out["sheet"][0]["tasseido"], out["sheet"][0]["_mada"], bad), ("", ["tasseido"], []))
        # シートを決める列が合わないなら問題
        st3["audit"][0]["note"] = "要人確認:段1 name：違う"
        self.assertEqual(len(ks.kenshu(st3)[2]), 1)
        # 起票の2人の読みが違って空の列があるだけの行は、空のまま出す
        kp2 = dict(kp, mokuhyo="", note="mokuhyo は2人の読みが違う（a「100%」、b「100」）。書いていない")
        st4 = dict(st, kpi=[kp2], audit=[st["audit"][0], au("senryaku-kpi", f"{ks.DOC}/46/1/nendo/令和３年度", "",
                                                             note="要人確認:段1 note：2人の読みが違う"), st["audit"][2],
                                         st["audit"][3]])
        out, nashi, bad, _ = ks.kenshu(st4)
        self.assertEqual((len(out["kpi"]), out["kpi"][0]["_chigau"], nashi, bad), (1, ["mokuhyo"], {}, []))
        # 人が画像で決めた列は、空の列としない（2026-11-29）
        kp3 = dict(kp, mokuhyo="100%", jisseki="100%", note="mokuhyo は2人の読みが違う（a「100%」、b「100」）。書いていない。"
                   "jisseki は2人の読みが違う（a「100%」、b「100」）。人が画像で決めた：mokuhyo・jisseki はページの字（2026-11-29、"
                   "kken78）")
        st5 = dict(st, kpi=[kp3], audit=[st["audit"][0], au("senryaku-kpi", f"{ks.DOC}/46/1/nendo/令和３年度", reviewer="kken78"),
                                         st["audit"][2], st["audit"][3]])
        out, nashi, bad, _ = ks.kenshu(st5)
        self.assertEqual((len(out["kpi"]), out["kpi"][0]["_chigau"], nashi, bad), (1, [], {}, []))
        # 人が決めたと note にある列に値が無ければ問題。決めていない列に値があっても問題
        self.assertEqual(len(ks.kenshu(dict(st5, kpi=[dict(kp3, jisseki="")]))[2]), 1)
        self.assertEqual(len(ks.kenshu(dict(st5, kpi=[dict(kp3, note=kp3["note"].replace("mokuhyo・jisseki", "mokuhyo"))]))[2]), 1)
        # 知らない形の note は問題
        self.assertEqual(len(ks.kenshu(dict(st, bun=[dict(bn, note="新しい形の注")]))[2]), 1)
        # checked が空の行の台帳の note が、要人確認:段1 か段2 で始まらなければ問題
        st6 = dict(st, audit=[st["audit"][0], au("senryaku-kpi", f"{ks.DOC}/46/1/nendo/令和３年度", "", note="人が確認：違う"),
                              st["audit"][2], st["audit"][3]])
        self.assertEqual(len(ks.kenshu(st6)[2]), 1)
        st6["audit"][1]["note"] = "要人確認:段2"
        self.assertEqual(ks.kenshu(st6)[1:3], ({(ks.DOC, "46"): {"kpi": 1}}, []))

    def test_shiranai_note(self):
        self.assertEqual(ks.shiranai_note("senryaku-sheet", "欄の見出しが決まりと違う：「●実施していること」。決まりの見出しが無い："
                                                            "「●実施したことの成果や効果」・「●実施が困難なこと」"), "")
        self.assertEqual(ks.shiranai_note("senryaku-sheet", "同じ欄に同じ字の項目がある：kongo 4・8、kongo 5・9"), "")
        self.assertEqual(ks.shiranai_note("senryaku-kpi", "基準値の字の単位「人」が、単位の字の行に無い"), "")
        self.assertEqual(ks.shiranai_note("senryaku-bun", "項目の区切りは2人の読みで違う（a の 4、b の 3）。項目の数が多いほうを"
                                                          "書いた"), "")
        self.assertEqual(ks.shiranai_note("senryaku-bun", MATOME.format("●実施できていないこと・困難なこと")), "")
        self.assertEqual(ks.shiranai_note("senryaku-bun", "項目 は2人の読みが違う（a「x。y」、b「x」）。書いていない。人が画像で"
                                                          "決めた：line は b の読みの字（2026-11-29、kken78）"), "")
        self.assertEqual(ks.shiranai_note("senryaku-tantou", "ji は2人の読みが違う（a「Ｒ３：住民課、Ｒ４：交通環境政策課」、b「R3："
                                                             "住民課、R4：交通環境政策課」）。書いていない。人が画像で決めた：ji は"
                                                             "ページの字（2026-11-29、kken78）"), "")
        # 列 tantou のときのシートの note の形は、もう知っている形ではない（2026-11-29 の入力で無くなった）
        self.assertNotEqual(ks.shiranai_note("senryaku-sheet", "担当部署の欄が2つ以上あるかは、画像で確" "かめていない"), "")
        self.assertNotEqual(ks.shiranai_note("senryaku-tantou", "担当部署の欄の数は2人の読みが違う（a 1、b 2）"), "")
        # 表の違う形と、知らない形は残る
        self.assertNotEqual(ks.shiranai_note("senryaku-kpi", MATOME.format("●実施できていないこと・困難なこと")), "")
        self.assertEqual(ks.shiranai_note("senryaku-sheet", "指標の数は2人の読みが違う（a 2、b 3）。KPI の行は書いていない"),
                         "指標の数は2人の読みが違う（a2、b3）KPIの行は書いていない")

    def test_matome_midashi(self):
        h = "●実施できていないこと・困難なこと"
        sh = dict(doc="d", page="50", note=f"欄の見出しが決まりと違う：「{h}」")

        def b(ran, n, line, note=MATOME.format(h)):
            return dict(doc="d", page="50", ran=ran, n=str(n), line=line, note=note)
        buns = [b("dekiteinai", 1, "x"), b("dekiteinai", 2, "y"), b("konnan", 1, "x"), b("konnan", 2, "y"),
                b("jokyo", 1, "z", "")]
        self.assertEqual(ks.matome_midashi([sh], buns), ({("d", "50"): h}, []))
        # 2つの欄の項目が違う、注が欠けている、シートの note に無い見出しは問題
        self.assertEqual(len(ks.matome_midashi([sh], buns[:3] + [b("konnan", 2, "w")])[1]), 1)
        self.assertEqual(len(ks.matome_midashi([sh], buns[:3] + [b("konnan", 2, "y", "")])[1]), 1)
        self.assertEqual(len(ks.matome_midashi([dict(sh, note="")], buns)[1]), 1)
        self.assertEqual(ks.matome_midashi([sh], buns[4:]), ({}, []))

    def test_onaji_kumi(self):
        sh = dict(doc="d", page="61", note="同じ欄に同じ字の項目がある：kongo 1・3")

        def b(ran, n, line):
            return dict(doc="d", page="61", ran=ran, n=str(n), line=line)
        buns = [b("kongo", 1, "x"), b("kongo", 2, "y"), b("kongo", 3, "x"), b("jokyo", 1, "x")]
        self.assertEqual(ks.onaji_kumi([sh], buns), ({("d", "61"): {"kongo": [[1, 3]]}}, []))
        # 注と表が合わなければ問題（注の無い同じ字の項目も）
        self.assertEqual(len(ks.onaji_kumi([dict(sh, note="")], buns)[1]), 1)
        self.assertEqual(len(ks.onaji_kumi([sh], buns[:2])[1]), 1)

    def test_tantou(self):
        sheets = [dict(doc="d", page="68"), dict(doc="d", page="69")]

        def t(page, n, ji, mada=(), chigau=()):
            return dict(doc="d", page=page, n=n, ji=ji, note="", _mada=list(mada), _chigau=list(chigau))
        rows = [t("69", "2", "建設計画課"), t("68", "1", "住民課"), t("69", "1", "R3：住民課、R4：交通環境政策課")]
        out, bad = ks.tantou_ran(sheets, rows)
        self.assertEqual(([r["ji"] for r in out[("d", "69")]], bad), (["R3：住民課、R4：交通環境政策課", "建設計画課"], []))
        # 欄の行の無いシート、n が 1 から順でないシート、シートの無い欄の行は問題
        self.assertEqual(len(ks.tantou_ran(sheets, rows[:2])[1]), 1)
        self.assertEqual(len(ks.tantou_ran(sheets, rows[1:])[1]), 0)
        self.assertEqual(len(ks.tantou_ran(sheets, [rows[1], t("69", "2", "x")])[1]), 1)
        self.assertEqual(len(ks.tantou_ran(sheets, rows + [t("70", "1", "x")])[1]), 1)
        # 時期の字（全角と半角、「令和」も）
        self.assertEqual(ks.jiki_ji(out[("d", "69")]), ["R3：", "R4："])
        self.assertEqual(ks.jiki_ji([t("1", "1", "Ｒ３：住民課、令和4:交通環境政策課")]), ["Ｒ３：", "令和4:"])
        self.assertEqual(ks.jiki_ji([t("1", "1", "住民課")]), [])
        # 本編の担当課との比較：欄の字の集まりと、本編の字を「・」で分けた集まり
        self.assertEqual(ks.tantou_hikaku([t("1", "1", "学校教育課"), t("1", "2", "生涯学習課")], "生涯学習課・学校教育課"),
                         ks.HIKAKU_ONAJI)
        self.assertEqual(ks.tantou_hikaku([t("1", "1", "企画振興課")], "企画振興課・建設計画課"), ks.HIKAKU_CHIGAU)
        self.assertEqual(ks.tantou_hikaku(out[("d", "69")], "交通環境政策課・建設計画課"), ks.HIKAKU_JIKI)
        self.assertEqual(ks.tantou_hikaku([t("1", "1", "", mada=["ji"])], "x"), ks.HIKAKU_MADA)
        self.assertEqual(ks.tantou_hikaku([t("1", "1", "", chigau=["ji"])], "x"), ks.HIKAKU_MADA)
        # 欄の字に区切りの字があれば問題
        m = dict(tantou={"k": {"d": [t("1", "1", "a／b")]}})
        self.assertEqual(len(ks.kugiri_problems(m, "／")), 1)
        self.assertEqual(ks.kugiri_problems(m, "|"), [])

    def test_nikai_dan1(self):
        self.assertEqual(ks.nikai_cols("項目 は2人の読みが違う（a「x」、b「y」）"), ["line"])
        self.assertEqual(ks.nikai_cols("mokuhyo は2人の読みが違う（…）。書いていない。jisseki は2人の読みが違う（…）"),
                         ["mokuhyo", "jisseki"])
        self.assertEqual(ks.dan1_cols("要人確認:段1 note：2人の読みが違う・line：空。要人確認:H4 8点 指標"), ["note", "line"])
        self.assertEqual(ks.dan1_cols("要人確認:段1 tantou：担当部署の字が合わない（data/text に無い字：R3：住民課、R4：…）"),
                         ["tantou"])
        self.assertEqual(ks.dan1_cols(""), [])

    def test_hikaku(self):
        def r(doc, n, nendo, mo, ji, ta, chigau=()):
            return dict(doc=doc, shihyo="指標Ａ" if doc == ks.DOCS[0] else "指標A", shu="nendo", nendo=nendo, mokuhyo=mo,
                        jisseki=ji, tasseiritsu=ta, _chigau=list(chigau))
        kpi = {ks.DOCS[0]: [("1", [dict(r(ks.DOCS[0], 1, "令和３年度", "1", "1", "100.0%"), shu="kijun"),
                                   r(ks.DOCS[0], 1, "令和３年度", "1", "1", "100.0%"),
                                   r(ks.DOCS[0], 1, "令和4年度", "2", "1", "50.0%")])],
               ks.DOCS[1]: [("1", [r(ks.DOCS[1], 1, "令和 3年度", "1", "1", "100.0%"),
                                   r(ks.DOCS[1], 1, "令和４年度", "2", "2", "100.0%")])],
               ks.DOCS[2]: [("1", [r(ks.DOCS[2], 1, "令和４年度", "", "", "100%", ("mokuhyo", "jisseki"))])]}
        hk = ks.hikaku(kpi)
        self.assertEqual(len(hk), 1)                     # 指標名は §3 の正規化で同じ
        self.assertEqual(hk[0]["shihyo"], "指標Ａ")      # いちばん新しい報告書の字
        n3, n4 = hk[0]["nendo"]
        self.assertEqual((n3[0], [ds for _, ds in n3[1]]), (3, [[ks.DOCS[0], ks.DOCS[1]]]))
        self.assertEqual((n4[0], [ds for _, ds in n4[1]]), (4, [[ks.DOCS[0]], [ks.DOCS[1]], [ks.DOCS[2]]]))
        self.assertEqual(ks.chigai(hk), (1, 1))          # 2人の読みが違って空の行は数えない

    def test_hokoku_nendo(self):
        self.assertEqual(ks.hokoku_nendo("日野町くらし安心ひとづくり総合戦略（第２期）施策検証結果報告書（令和３年度）"), "令和３年度")
        self.assertIsNone(ks.hokoku_nendo("施策検証結果報告書"))

    def test_check_ran(self):
        rows = ks.read_ran()
        self.assertEqual(ks.check_ran(rows), [])
        self.assertEqual(len(ks.check_ran(rows + [dict(rows[0])])), 1)
        self.assertEqual(len(ks.check_ran([r for r in rows if r["ran"] != "kadai"])), 1)

    def test_dumps(self):
        with self.assertRaises(ks.KenshoError):
            ks.dumps([dict(torikumi="k", bunya="a\tb", shisaku="", saisho="", yomi="", chu="")])


class TestReal(unittest.TestCase):
    """lock の版の入力と、読み取りの結果から作る。"""

    @classmethod
    def setUpClass(cls):
        cls.inp = inp_or_none()
        if cls.inp is None:
            raise unittest.SkipTest("lock の版の入力が無い")
        cls.m, cls.bad = ks.matome(cls.inp)

    def test_matome(self):
        self.assertEqual(self.bad, [])
        m = self.m
        self.assertEqual(len(m["tori"]), 40)
        # 5冊とも、40の取り組みのシートが結び付く
        self.assertTrue(all(sorted(v) == sorted(ks.DOCS) for v in m["sheet"].values()))
        self.assertEqual(m["maisu"], {ks.DOCS[0]: 2, ks.DOCS[1]: 2, ks.DOCS[2]: 1, ks.DOCS[3]: 1, ks.DOCS[4]: 1})
        r7 = {k: v[ks.DOC] for k, v in m["kpi"].items()}
        self.assertEqual(sum(len(rows) for v in r7.values() for _, rows in v), 390)
        self.assertEqual(sum(len(v) for v in r7.values()), 65)
        # 2026-11-29（入力 45b7417）：依頼者の確認で、checked が空の行はシートの3行だけになった
        self.assertEqual(sum(len(rows) for v in m["kpi"].values() for x in v.values() for _, rows in x), 1859)
        self.assertEqual(sum(len(rows) for v in m["bun"].values() for _, _, rows, _ in v[ks.DOC]), 1020)
        self.assertEqual(sum(len(rows) for v in m["bun"].values() for x in v.values() for _, _, rows, _ in x), 4772)
        self.assertEqual(m["nashi_kei"], 0)
        # 2026-11-29（入力 b900906）：担当部署は欄ごとの表。checked が空の行は無い
        self.assertFalse(any(t["_mada"] for v in m["sheet"].values() for t in v.values()))
        self.assertFalse(any(r["_chigau"] for v in m["kpi"].values() for x in v.values() for _, rows in x for r in rows))
        tan = [rs for v in m["tantou"].values() for rs in v.values()]
        self.assertEqual((len(tan), sum(len(rs) for rs in tan)), (200, 282))
        self.assertEqual(sorted(len(rs) for rs in tan).count(1), 132)
        self.assertFalse(any(r["_mada"] or r["_chigau"] for rs in tan for r in rs))
        self.assertEqual([r["ji"] for r in m["tantou"]["node:senryaku2/e038"][ks.DOC]],
                         ["R3：住民課、R4：交通環境政策課", "建設計画課"])
        self.assertEqual([r["ji"] for r in m["tantou"]["node:senryaku2/e040"][ks.DOC]], ["総務課", "建設計画課", "福祉保健課", "長寿福祉課"])
        # 本編の担当課との比較：同じ 182、違う 8（どれも令和3年度の報告書）、時期の字のある欄があり比較しない 10
        hk = [(d, ks.tantou_hikaku(rs, m["sr"][k]["dept"])) for k, v in m["tantou"].items() for d, rs in v.items()]
        self.assertEqual({x: sum(h == x for _, h in hk) for x in (ks.HIKAKU_ONAJI, ks.HIKAKU_CHIGAU, ks.HIKAKU_JIKI)},
                         {ks.HIKAKU_ONAJI: 182, ks.HIKAKU_CHIGAU: 8, ks.HIKAKU_JIKI: 10})
        self.assertEqual({d for d, h in hk if h == ks.HIKAKU_CHIGAU}, {"hyoka-r3-senryaku-kensho"})
        # 人の確認：シートの全部の行（担当部署の欄の行を含む）に人の印があるシートは17（入力 6720b3c。担当部署の欄の行に
        # 列 tantou のときの人の確認が引き継がれた）。5冊とも済んでいる取り組みは e030 の1つ
        self.assertEqual(sum(x for v in m["hito"].values() for x in v.values()), 17)
        self.assertTrue(m["hito"]["node:senryaku2/e039"]["hyoka-r5-senryaku-kensho"])
        self.assertEqual([k for k, v in m["hito"].items() if all(v.get(d) for d in ks.DOCS)], ["node:senryaku2/e030"])
        self.assertEqual(sum(ks.chigai(v)[0] for v in m["hikaku"].values()), 42)
        self.assertEqual(sum(ks.chigai(v)[1] for v in m["hikaku"].values()), 18)
        # まとめた見出しの5枚：2つの欄とも決まりの字の見出しで、同じ項目を出す
        self.assertEqual(sorted((k, d) for k, v in m["matome"].items() for d in v),
                         [("node:senryaku2/e004", "hyoka-r3-senryaku-kensho"), ("node:senryaku2/e004", "hyoka-r4-senryaku-kensho"),
                          ("node:senryaku2/e004", "hyoka-r5-senryaku-kensho"), ("node:senryaku2/e010", ks.DOC),
                          ("node:senryaku2/e029", "hyoka-r3-senryaku-kensho")])
        self.assertEqual(m["matome"]["node:senryaku2/e010"][ks.DOC], "実施できていないこと・困難なこと")
        bun = {r: (mi, [x["line"] for x in rs], aru) for r, mi, rs, aru in m["bun"]["node:senryaku2/e010"][ks.DOC]}
        self.assertEqual((bun["dekiteinai"][0], bun["konnan"][0], bun["konnan"][2]), ("実施できていないこと", "実施が困難なこと", True))
        self.assertEqual(bun["dekiteinai"][1], bun["konnan"][1])
        # 同じ欄に同じ字の項目の3枚：まとめずに、どれも出す
        self.assertEqual(m["onaji"], {"node:senryaku2/e030": {"hyoka-r5-senryaku-kensho": {"kongo": [[4, 8], [5, 9], [6, 10], [7, 11]]}},
                                      "node:senryaku2/e040": {"hyoka-r6-senryaku-kensho": {"jokyo": [[3, 9]]}},
                                      "node:senryaku2/e024": {ks.DOC: {"fumaete": [[3, 5]]}}})
        bun = {r: [x["line"] for x in rs] for r, _, rs, _ in m["bun"]["node:senryaku2/e030"]["hyoka-r5-senryaku-kensho"]}
        self.assertEqual((len(bun["kongo"]), bun["kongo"][3:7]), (11, bun["kongo"][7:11]))
        self.assertEqual(sorted(m["naka"]), sorted(m["tori"]))
        t = m["tori"]["node:senryaku2/e008"]
        self.assertEqual((t["kihon_no"], t["no"], t["name"], t["tasseido"], t["kekka"], t["page"]),
                         ("1", "8", "子どもの読書活動と学習活動の支援", "41.3%", "B", "46"))
        self.assertEqual(m["sr"]["node:senryaku2/e008"]["honpen"], "pt:senryaku2/honpen/18")
        _, rows = m["kpi"]["node:senryaku2/e008"][ks.DOC][0]
        self.assertEqual((rows[0]["shu"], rows[0]["nendo"], rows[0]["jisseki"], rows[-1]["tani"]),
                         ("kijun", "基準値【R2】", "27 回", "回"))
        # 1ページの報告書のシート
        t = m["sheet"]["node:senryaku2/e008"]["hyoka-r3-senryaku-kensho"]
        self.assertEqual((t["page"], t["tasseido"], t["kekka"]), ("39", "", "B"))
        # 欄の見出しが決まりと違うシート
        bun = dict((r, mi) for r, mi, _, _ in m["bun"]["node:senryaku2/e017"][ks.DOC])
        self.assertEqual(bun["seika"], "実施していること")
        bun = dict((r, mi) for r, mi, _, _ in m["bun"]["node:senryaku2/e017"]["hyoka-r3-senryaku-kensho"])
        self.assertEqual(bun["seika"], "実施していること")
        # 報告書の字は直さない
        self.assertIn("空用地不足しのため", "".join(r["line"] for v in m["bun"].values() for x in v.values()
                                                   for _, _, rs, _ in x for r in rs))

    def test_repo(self):
        # リポジトリの表は、いまの読み取りの結果から作ったものと同じ
        rows, bad, _ = ks.tsukuru(self.inp)
        self.assertEqual(bad, [])
        self.assertEqual(ks.dumps(rows), ks.dumps(ks.read()))


if __name__ == "__main__":
    unittest.main()
