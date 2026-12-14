"""MCP の応答を作るツール（tools/build_mcp.py）。

JSON の形（ツール6つ、引数の説明）、論点（issue）が試作のページと同じ集め方の結果から作られていること、応答に資料の名前と URL が付くこと、項目が案であることの表示、上限と続き、
該当する組が無いときの文、使わない言葉で止まること、会議録の発言者の職名と氏名と、質問した議員の氏名が、入力の索引の字と合うこと。
"""
import copy
import json
import os
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import build_bunya as bb  # noqa: E402
import build_mcp as bm  # noqa: E402
import build_note as bn  # noqa: E402
import build_suji as bs  # noqa: E402
import build_theme as bt  # noqa: E402
import inputs  # noqa: E402
import jiko  # noqa: E402
import keys  # noqa: E402
import ronten  # noqa: E402
import shogo  # noqa: E402

D = bs.read_design()


def inp_or_none():
    try:
        return inputs.Inputs()
    except (inputs.InputError, OSError):
        return None


class TestParts(unittest.TestCase):
    def test_an(self):
        # 名前がまだ案の論点には、名前のすぐあとに「（案）」を付け、決定の論点には付けない（docs/design.md 3節。2026-11-29）。
        # 2026-12-14 から事項の表に案の論点は無いが、今後また入ることがあるので、付け方を作った行で確認する
        t = type("T", (), {"D": D})()
        self.assertEqual(bm.Tsukuru.an(t, {"jotai": "案"}), D.kotoba("事項の表 jotai が「案」"))
        self.assertEqual(bm.Tsukuru.an(t, {"jotai": "決定"}), "")

    def test_an_setsumei(self):
        # 「（案）」の説明の文は、事項の表かまとまりの表に案の行があるときだけ出す（docs/design.md 3節。2026-12-14）。作った行で確認する
        kettei, an = {"jotai": "決定"}, {"jotai": "案"}
        self.assertFalse(jiko.an_ga_aru([kettei], [kettei]))
        self.assertTrue(jiko.an_ga_aru([an, kettei], [kettei]))
        self.assertTrue(jiko.an_ga_aru([kettei], [kettei, an]))
        bun = D.bun("mcp-ronten-setsumei-bunya-an")
        kei = "第6次日野町総合計画"
        self.assertNotIn(bun, bb.setsumei_bunya(D, kei, aru=False))
        self.assertIn("作成者が決めたものです。" + bun + "基本施策の名前の論点には", bb.setsumei_bunya(D, kei, aru=True))
        self.assertEqual(bb.setsumei_bunya(D, kei, aru=False), D.bun("mcp-ronten-setsumei-bunya", keikaku=kei, an=""))

    def test_kagi(self):
        self.assertEqual(bm.kagi([]), "")
        self.assertEqual(bm.kagi([("item", "taiki"), ("document", ""), ("page", None)]), "item=taiki")
        self.assertEqual(bm.kagi([("item", "taiki"), ("document", "pt:youho/honpen"), ("page", "2")]),
                         "item=taiki&document=pt:youho/honpen&page=2")

    def test_kakunin_kiroku(self):
        chu = "抽出した文字の並びが崩れている。生成AIが画像を2回読んで一致（2026-11-23）。人が PDF で確認（2026-13-01）"
        self.assertEqual(bm.kakunin_kiroku(chu), ["生成AIが画像を2回読んで一致（2026-11-23）"])      # 日付の形が違う記録は出さない
        self.assertEqual(bm.kakunin_kiroku("対応づけの根拠：…"), [])

    def test_owari(self):
        self.assertEqual(bm.owari(bn.S("a&b") + "<b>c</b>&amp;"), "a&bc&")

    def test_pages_koeru(self):
        # 1つの項目だけで上限を超えるときは、その項目を分けずに、その項目だけの応答にする（docs/mcp.md 2.1。2026-12-02）
        items = ["- 項目0：" + "あ" * 900, "- 項目1：" + "あ" * (bm.JOGEN + 500), "- 項目2：" + "あ" * 900]
        pages = [bm.owari(p) for p in bm.Outou("題", ["- 項目の欄"], [(["## 見出し"], items)]).pages(D)]
        self.assertEqual(len(pages), 3)
        self.assertEqual([p.count("- 項目") - p.count("- 項目の欄") for p in pages], [1, 1, 1])
        self.assertGreater(len(pages[1]), bm.JOGEN)
        self.assertIn("- 項目1：", pages[1])

    def test_pages(self):
        # 上限を超える組は、項目の途中で分けず、続きの文を付けて分ける
        items = [f"- 項目{i}：" + "あ" * 900 for i in range(20)]
        o = bm.Outou("題", ["- 項目の欄"], [(["## 見出し"], items)])
        pages = o.pages(D)
        self.assertGreater(len(pages), 2)
        for i, p in enumerate(pages, 1):
            t = bm.owari(p)
            self.assertLessEqual(len(t), bm.JOGEN)
            self.assertTrue(t.startswith(D.bun("mcp-atama") + "\n# 題\n" + D.bun("mcp-tsuzuki-dai", n=i, m=len(pages))))
            self.assertIn("## 見出し", t)                                         # ブロックの頭は、分けた先にも出す
            if i < len(pages):
                self.assertTrue(t.endswith(D.bun("mcp-tsuzuki", n=i + 1)))
            else:
                self.assertNotIn(D.bun("mcp-tsuzuki", n=i + 1), t)
        alltext = "".join(bm.owari(p) for p in pages)
        self.assertEqual([alltext.count(f"- 項目{i}：") for i in range(20)], [1] * 20)
        self.assertIn("- 項目の欄", bm.owari(pages[0]))
        self.assertNotIn("- 項目の欄", bm.owari(pages[1]))
        # 上限に収まる組は1つで、続きの文を付けない
        one = bm.Outou("題", [], [(["## 見出し"], ["- 1"])]).pages(D)
        self.assertEqual(len(one), 1)
        self.assertNotIn(D.bun("mcp-tsuzuki-dai", n=1, m=1), bm.owari(one[0]))

    def test_pages_setsu_tsuzuki(self):
        """節が応答をまたいで続くとき、続きの応答は節の見出しから始まる。節の途中の `### ` の見出しや項目から始まるときは、
        節の見出しの続きの見出しを置く（docs/design.md 4節の MCP の応答。2026-11-30。論点 kaigo01 の予算の事業）。"""
        yosan = f"## {D.bun('mcp-midashi-issue-yosan')}"
        items = [f"- 項目{i}：" + "あ" * 900 for i in range(8)]
        o = bm.Outou("題", [], [(["## はじめ"], ["- 1"]), ([yosan, "説明"] + ["### 種類1"], items[:4]), (["### 種類2"], items[4:]),
                                ([], ["- 見出しの無いブロック：" + "い" * 3000])])
        pages = [bm.owari(p) for p in o.pages(D)]
        self.assertGreaterEqual(len(pages), 3)
        for p in pages[1:]:
            self.assertTrue(p.split("\n")[4].startswith("## "), p[:200])
        self.assertTrue(any(f"\n## {D.bun('mcp-midashi-issue-yosan-tsuzuki')}\n### 種類2" in p for p in pages))
        alltext = "".join(pages)
        self.assertEqual([alltext.count(f"- 項目{i}：") for i in range(8)], [1] * 8)
        # ほかの節は mcp-midashi-tsuzuki
        o = bm.Outou("題", [], [(["## 論点の一覧"], ["- a"]), (["### グループ"], ["- " + "う" * 5000]), (["#### 小見出し"], ["- " + "え" * 3000])])
        pages = [bm.owari(p) for p in o.pages(D)]
        self.assertIn(f"\n## {D.bun('mcp-midashi-tsuzuki', midashi='論点の一覧')}\n#### 小見出し", pages[-1])
        self.assertEqual(bm.setsu_nashi(pages, {"x": {f"page={i}": i - 1 for i in range(1, len(pages) + 1)}}), [])
        self.assertEqual(len(bm.setsu_nashi([pages[0], pages[-1].replace(f"## {D.bun('mcp-midashi-tsuzuki', midashi='論点の一覧')}\n", "")],
                                            {"x": {"a": 0, "b": 1}})), 1)

    def test_mada_problems(self):
        # 質問との対応の読み取りがまだの論点の issue の範囲の文（docs/design.md 4節の issue の5。2026-12-14）
        mada = D.bun("mcp-issue-hani-mada")
        hani = D.bun("mcp-issue-hani-toi", n=3, kikan="2020年1月")
        bun = ["a\n" + mada, "b\n" + hani, "c\n" + mada + "\n" + hani, "d\n" + mada]
        outou = {"issue": {"issue=x": 0, "issue=x&page=1": 0, "issue=y": 1, "issue=z": 2}}
        self.assertEqual(bm.mada_problems(D, bun, outou, {"x", "z"})[1:], [])
        self.assertEqual(len(bm.mada_problems(D, bun, outou, {"x", "z"})), 1)       # 表の論点にほかの範囲の文がある（z）
        self.assertEqual(len(bm.mada_problems(D, bun, outou, {"x"})), 1)            # 表に無い論点に mada の文がある（z）
        self.assertEqual(len(bm.mada_problems(D, bun, outou, {"x", "y", "z"})), 3)  # y は mada の文が無く、ほかの範囲の文がある。z はほかの範囲の文がある
        self.assertEqual(len(bm.mada_problems(D, bun, {"issue": {"issue=w": 3}}, set())), 1)   # 表に無い論点に mada の文がある
        self.assertEqual(bm.mada_problems(D, bun, {"issue": {"issue=x": 0, "issue=y": 1}}, {"x"}), [])
        self.assertEqual(len(bm.mada_problems(D, bun, {"issue": {"issue=x": 0}}, {"x", "q"})), 1)   # 表の論点に issue が無い

    def test_read_skill(self):
        s = bm.read_skill()
        self.assertTrue(all(x.startswith("- ") for x in s.split("\n")))
        self.assertIn("theme", s)


class TestReal(unittest.TestCase):
    """lock の版の入力と teigi/ の表から作る。"""

    @classmethod
    def setUpClass(cls):
        cls.inp = inp_or_none()
        if cls.inp is None:
            raise unittest.SkipTest("lock の版の入力が無い")
        cls.tables, cls.read_problems = bt.read_tables()
        cls.data, cls.info = bm.build(cls.inp, cls.tables, bn.read_kotoba(), cls.read_problems, D)

    def bun(self, tool, k):
        return self.data["bun"][self.data["outou"][tool][k]]

    def test_keikaku_soe(self):
        """計画の章立てに該当する論点の名前に、計画の名前を添える（docs/design.md 4節。2026-11-30）。theme の論点の一覧では添えない。"""
        self.assertEqual(self.bun("issue", "issue=kokyo71").split("\n")[1],
                         "# 本計画のフォローアップ（日野町公共施設等総合管理計画）（issue：kokyo71）")
        self.assertIn("# 新こども園の開園時期（日野町幼児教育保育施設再編整備計画）（issue：hoiku03）\n", self.bun("issue", "issue=hoiku03"))
        self.assertIn("# 協働のまちづくりの推進（issue：chiiki01）\n", self.bun("issue", "issue=chiiki01"))
        o = self.data["outou"]
        t = "\n".join(self.data["bun"][i] for k, i in o["theme"].items() if k.startswith("theme=kokyo"))
        self.assertIn("- 本計画のフォローアップ（issue：kokyo71）　", t)
        self.assertNotIn("（日野町公共施設等総合管理計画）（issue：", t)
        # 保健・福祉施設（kokyo80）は、P5 の改定（2026-11-30）で、高齢者福祉の分野（⑱）の論点の一覧にも出る
        f = "\n".join(self.data["bun"][i] for k, i in o["field"].items() if k == "field=⑱" or k.startswith("field=⑱&"))
        self.assertIn("- 保健・福祉施設（日野町公共施設等総合管理計画）（issue：kokyo80）　種類：取り組み　", f)

    def test_yosan_ran(self):
        """予算の事業の欄の順（docs/design.md 4節の issue の13。2026-11-30）：名前、区分、年度、額、款、担当課、事業概要、内訳（入れ子と字下げ）、
        読みの言葉、もとの資料。額は桁区切り。款と担当課は入力の字。"""
        t = self.bun("issue", "issue=b25-01")
        a = t.index("- デジタル田園都市国家構想交付金事業\n")
        it = t[a:t.index("\n- ", a + 1)]
        sentou = [x[4:].split("：")[0] for x in it.split("\n")[1:] if x.startswith("  - ")]
        self.assertEqual(sentou, ["区分", "年度", "予算額（当初予算の附表）", "款", "担当課", "事業概要", "内訳",
                                  "生成AIの判断", "もとの資料"])
        self.assertIn("  - 予算額（当初予算の附表）：109,912千円\n  - 款：総務費\n"
                      "  - 担当課：企画振興課、税務課、交通環境政策課、農林課、商工観光課、生涯学習課\n", it)
        self.assertIn("  - 内訳\n    - 【主な事業】\n    - 1.「DX」と", it)
        self.assertIn("\n      - ①わたむき自動車プロジェクト関連", it)
        self.assertIn("\n      - ・古地図の電子化", it)
        self.assertNotIn("内訳：", t)
        # 補正予算の減額は、もとの資料の字の「△」で出す（2026-11-30）
        self.assertIn("  - 額（補正予算の概要）：△40,390千円\n", self.bun("issue", "issue=b27-21&page=1"))
        self.assertEqual([v for v in self.data["bun"] if re.search(r"額（[^）]*）：-[0-9]", v)], [])

    def review_pages(self, k):
        """review の応答の全部（1回めから順に）。"""
        o = self.data["outou"]["review"]
        n = sum(1 for x in o if x.startswith(f"review={k}&page="))
        return [self.data["bun"][o[f"review={k}&page={i}"]] for i in range(1, n + 1)] or [self.data["bun"][o[f"review={k}"]]]

    def test_shape(self):
        d = self.data
        self.assertEqual((d["name"], d["version"]), ("hino-context", bm.VERSION))
        self.assertEqual([t["name"] for t in d["tools"]],
                         ["theme", "issue", "item", "facility", "document", "event", "field", "review"])
        # field と review は 2026-11-28 に追加
        want = {"theme": ["theme", "page"], "issue": ["issue", "page"], "item": ["item", "document", "breakdown", "page"],
                "facility": ["facility", "page"],
                "document": ["document", "table", "page"], "event": ["event", "page"], "field": ["field", "page"],
                "review": ["review", "page"]}
        for t in d["tools"]:
            self.assertTrue(t["description"])
            self.assertEqual([a["name"] for a in t["args"]], want[t["name"]])
            for a in t["args"]:
                self.assertTrue(a["description"], (t["name"], a["name"]))
                self.assertIn(a["type"], ("string", "integer"))
                self.assertIsInstance(a["required"], bool)
                self.assertIsInstance(a["erabu"], list)
        self.assertEqual({t["name"]: [a["name"] for a in t["args"] if a["required"]] for t in d["tools"]},
                         {"theme": [], "issue": ["issue"], "item": ["item"], "facility": ["facility"],
                          "document": ["document"], "event": ["event"], "field": [], "review": ["review"]})
        self.assertIn("taiki（待機児童数）", d["tools"][2]["args"][0]["description"])
        self.assertIn("teiin（新こども園の定員）", d["tools"][1]["args"][0]["description"])
        self.assertNotIn("最初に", d["tools"][0]["description"])            # 2026-11-27 の修正
        self.assertIn("ツールの引数の説明か、theme の応答", d["tools"][0]["description"])
        self.assertEqual(d["tools"][2]["args"][2]["type"], "integer")
        self.assertEqual(set(d["nai"]), {"theme", "issue", "item", "facility", "document", "event", "field", "review"})
        self.assertEqual(d["instructions"], bm.read_skill() + "\n- " + D.bun("mcp-hani-nai") + "\n- "
                         + D.bun("mcp-hani-bunya", keikaku="第6次日野町総合計画"))
        n = len(d["bun"])
        self.assertTrue(all(0 <= i < n for v in d["outou"].values() for i in v.values()))
        self.assertEqual(set(range(n)), {i for v in d["outou"].values() for i in v.values()})
        # 組：テーマの一覧と4つのテーマ、論点85（幼保48、介護23、公共施設9、地域5）、項目27、施設13、資料22と表17、出来事3
        o = d["outou"]
        self.assertIn("", o["theme"])
        self.assertEqual(sorted(k for k in o["theme"] if re.fullmatch(r"theme=[a-z]+", k)),
                         ["theme=chiiki", "theme=hoiku", "theme=kaigo", "theme=kokyo"])
        issue = [k for k in o["issue"] if "page" not in k and ":" not in k and not re.fullmatch(r"issue=b[0-9]{2}-.+", k)]
        # 幼保57、介護47、公共施設56、地域のあり方41（共通の事項4は、公共施設で作る。2回めの読み取りのあと。2026-11-28）。
        # 介護の2（課題2 地域包括ケアシステムの明確化、日常生活圏域の設定）は、構造にしていない記載（SCHEMA.md 7.14）でできた
        self.assertEqual(len(issue), 438)   # 2026-12-13：書き写しの段落の記述を出して、4つのテーマのページのある論点が増えた（hoiku154、hoiku156、kaigo89、kokyo135、kokyo136、chiiki51。SCHEMA.md 7.13）。その前は 432。4つのテーマのページのある論点が15増えた（幼保11、介護2、公共施設1、地域のあり方1）。地域のあり方の1は b11-16 で、issue は前から b11 にあるので、増えた issue は14。前は 418   # 議案への質疑の読み取りの論点を入れたあと（2026-11-28）。前は 357、その前は 201。読み直し（その2。2026-11-29）の前は 419（介護保険特別会計への繰出金 kaigo75 の行が無くなった）
        # まとまりの ID（見出しの ID とまとまりの名前を「:」でつないだ字。2026-11-28）も issue で引く
        self.assertEqual(sum(1 for k in o["issue"] if "page" not in k and ":" in k), 367)   # 議案への質疑の論点のまとまり 20 を足した（2026-11-28）。前は 347   # 2026-11-28 に資料の段落の候補のまとまり3を足した（268）。計画の読み取りの候補のまとまり 77 を足した
        self.assertIn("b33-k1:職員の育成と人事評価", d["tools"][1]["args"][0]["erabu"])
        # 総合計画の分野の論点（2026-11-28）は 1176。ID は b と分野の番号で始まる
        self.assertEqual(sum(1 for k in o["issue"] if "page" not in k and ":" not in k and re.fullmatch(r"issue=b[0-9]{2}-.+", k)),
                         2170)   # 2026-12-13：書き写しの段落の記述を出して68増えた（その前は 2102）。読み直し（その2。2026-11-29）の前は 2103（セルフメディケーション税制 b34-93 の行が無くなった）。議案への質疑の読み取りの論点と行を入れて 1868 → 2103（2026-11-28）。2026-11-28 に資料の段落の候補から18の論点の issue ができた（広域行政と行政評価は、出す記述が無い）。
        # 計画の読み取りの候補から足した論点などで 1194 → 1868（2026-11-28）
        ev = sorted(k for k in o["event"] if "page" not in k and not re.fullmatch(r"event=b[0-9]{2}-.+", k))
        self.assertEqual(len(ev), 49)    # 2026-12-13：kaigo90〜92 に付いた議案への質疑の行から、出来事 kaigo-e04（知事要望）が加わった。前は 48。 議案への質疑の読み取りの出来事を足した（2026-11-28）。前は 33。台帳が直った区切りの読み直しの前は 51。読み直し（その2。2026-11-29）の前は 49
        self.assertEqual(sum(1 for k in o["event"] if "page" not in k and re.fullmatch(r"event=b[0-9]{2}-.+", k)), 397)   # 前は 295。台帳が直った区切りの読み直しの前は 416。読み直し（その2。2026-11-29）の前は 410
        # 引数の説明に並べるのは、テーマの論点と出来事だけ。選べる値（erabu）には、分野の論点と出来事も入る
        self.assertNotIn("b25-23", d["tools"][1]["args"][0]["description"])
        self.assertIn("b25-23", d["tools"][1]["args"][0]["erabu"])
        self.assertEqual([k for k in ev if not k.startswith(("event=kokyo-", "event=chiiki-"))],
                         ["event=hoiku-daredemo-tsuen-kaigi", "event=hoiku-e01", "event=hoiku-e02", "event=hoiku-e03",
                          "event=hoiku-e04", "event=hoiku-genba-bukai", "event=hoiku-kousou-sakutei-iinkai",
                          "event=hoiku-sekkei-proposal", "event=kaigo-choisoko-wg",
                          "event=kaigo-dai10ki-sakutei", "event=kaigo-dai8ki-sakutei", "event=kaigo-e02",
                          "event=kaigo-e03", "event=kaigo-e04", "event=kaigo-pabukome",      # 2026-12-13：kaigo-e04（知事要望）が kaigo90〜92 に付いた質疑の行で戻った。台帳が直った区切りの読み直しの前は kaigo-e04 があった。読み直し（その2。2026-11-29）の前は kaigo-e01 があった
                          "event=kaigo-setsumeikai", "event=kaigo-unei-kyogikai",
                          "event=konwakai", "event=pabukome", "event=setsumeikai"])
        for k in ("issue=hiyo", "issue=menseki", "issue=teiin", "issue=yochi", "issue=kaigo23", "issue=chiiki05"):
            self.assertIn(k, issue)
        self.assertEqual(sum(1 for k in o["item"] if re.fullmatch(r"item=[a-z0-9-]+", k)), 27)
        self.assertEqual(sum(1 for k in o["facility"] if "page" not in k), 13)
        # 2026-11-28 に2つと、施策検証結果報告書（令和7年度）と、「いま、私たちができること 2025」と、日野町人材育成基本方針を足した
        # 計画の読み取り（2026-11-28）で、読んだ計画の資料 33 を足した。施策検証の令和3〜6年度（2026-11-28）で、
        # 施策検証結果報告書（令和３年度）を足した。計画の読み取りの続き（2026-12-13）で、plan:toshimaster を足した
        self.assertEqual(sum(1 for k in o["document"] if re.fullmatch(r"document=[^&]+", k)), 66)
        self.assertEqual(sum(1 for k in o["document"] if re.fullmatch(r"document=[^&]+&table=[0-9]+", k)), 17)
        # 続きの1は、続きを付けない組と同じ
        for v in o.values():
            for k, i in v.items():
                if "page" not in k:
                    self.assertEqual(v[bm.kagi([(x.split("=", 1)[0], x.split("=", 1)[1]) for x in k.split("&") if x]
                                               + [("page", "1")])], i)

    def test_moto(self):
        # 数値と引用に、資料の名前、ページ、URL が付く
        t = self.bun("item", "item=taiki&document=pt:youho/honpen")
        self.assertIn("### 日野町幼児教育保育施設再編整備計画（令和８年６月一部改正、2026年6月）　11ページ", t)
        self.assertIn(D.kotoba("資料の一覧の表 namae と、shiryo のページ") + "：https://www.town.shiga-hino.lg.jp/cmsfiles/"
                      "contents/0000008/8225/syuusei.pdf#page=11", t)
        self.assertIn("- 令和7年4月：3（" + D.kotoba("時点の関係 mae") + "）", t)
        t = self.bun("item", "item=taiki&document=doc:jigyo-shinkodomoen-kousou")
        self.assertIn("生成AIが画像を2回読んで一致（2026-11-23）", t)
        self.assertNotIn("対応づけ", self.bun("item", "item=nozoku"))      # chu の作業の注は出さない
        t = self.bun("item", "item=kaien")
        self.assertIn("会議録 2025年9月11日　子ども支援課長　森弘一郎の答弁", t)        # 職名と氏名は索引の字（2026-11-29）
        self.assertIn("https://kken78.github.io/hino-council-search/#sid=", t)
        t = self.bun("item", "item=juto")                                    # 外部の公的な資料
        self.assertIn("総務省自治財政局財務調査課「", t)

    def test_an(self):
        # 項目が案なら、案であることを示す
        for t in self.tables["suji"]:
            text = self.bun("item", f"item={t['id']}")
            self.assertEqual(D.kotoba("項目の表 kettei が「案」") in text, t["kettei"] == "案", t["id"])

    def test_keika_kaisei(self):
        """経過：資料の一覧の表にある資料には ID を付ける（13行のうち9行）。13行めの下に、改正前の資料と、違う数値を出す。"""
        o = self.data["outou"]["theme"]
        t = "\n".join(self.data["bun"][o[k]] for k in sorted(o) if k.startswith("theme=hoiku&page="))
        s = t.index(f"## {D.bun('midashi-keika')}")
        keika = t[s:t.index("\n## ", s + 1)]
        rows = re.split(r"\n(?=- )", keika)[1:]
        self.assertEqual(len(rows), 13)
        self.assertEqual(sum("（document：" in r for r in rows), 9)
        mae = D.kotoba("資料どうしの関係の表 hyogen が「一部改正」の行の e")
        self.assertEqual([i for i, r in enumerate(rows, 1) if f"  - {mae}：" in r], [13])
        want = "\n".join([
            "  - もとの資料：日野町幼児教育保育施設再編整備計画（令和８年６月一部改正、2026年6月）（document：pt:youho/honpen）"
            "　1ページ　https://www.town.shiga-hino.lg.jp/cmsfiles/contents/0000008/8225/syuusei.pdf#page=1",
            f"  - {mae}：日野町幼児教育保育施設再編整備計画（2025年3月）（document：pt:youho/honpen-202503）",
            "  - " + D.kotoba("資料どうしの関係の表 kara、e の資料の、同じ項目の、改正前と改正後の組み合わせで、atai が違うもの") + D.bun("mcp-kaisei-hani"),
            "    - 新こども園の開園の時期（item：kaien）　保育所あおぞら園・日野幼稚園・必佐幼稚園・桜谷こども園第１園舎："
            "改正前「令和10年度」（34ページ）、改正後「令和11年度」（34ページ）",
            "    - 再編整備スケジュール（item：seibi-sukejuru）　西大路幼稚園：改正前「令和６年度に地区説明会・保護者説明会を実施し、"
            "入園者数や地域事情等を考慮しながら令和９年度にかけて子育て支援施設・学童保育所の拠点としての整備を検討し、"
            "令和1０年度での開設を目指します。」（34ページ）、改正後「令和６年度に地区説明会・保護者説明会を実施し、"
            "入園者数や地域事情等を考慮しながら令和８年度に子育て支援施設・学童保育所の拠点として移行します。」（34ページ）"])
        self.assertIn(want + "\n", rows[12] + "\n")
        # 段落の文が違う5つ（34ページの段落の見出しを添える）。桜谷こども園第２園舎は同じなので出ない
        for n in ("保育所こばと園", "保育所あおぞら園鎌掛分園", "南比都佐幼稚園",
                  "保育所あおぞら園・日野幼稚園・必佐幼稚園・桜谷こども園第１園舎"):
            self.assertIn(f"    - 再編整備スケジュール（item：seibi-sukejuru）　{n}：改正前「", rows[12])
        self.assertEqual(rows[12].count("    - 再編整備スケジュール（item：seibi-sukejuru）"), 5)
        self.assertNotIn("　桜谷こども園第２園舎：", rows[12])
        want = "\n".join([
            "    - 待機児童数（item：taiki）：改正後に、令和7年4月の数値が加わっている（11ページ）",
            "    - 待機児童数から除かれる者の小計（item：nozoku）：改正後に、令和7年4月の数値が加わっている（11ページ）"])
        self.assertIn(want + "\n", rows[12] + "\n")
        # 会議録には ID を付けない
        self.assertNotIn("（document：sp:", keika)
        self.assertEqual((self.info["kaisei_shinai"], self.info["kaisei_hoka"]), (0, 1))

    def test_jogen(self):
        # 上限を超えてよいのは、項目1つだけの応答（docs/mcp.md 2.1。2026-12-02）。いまは、論点 kokyo43 の、橋梁長寿命化修繕計画の
        # 表 1-1〜1-3（92行×21列）を含む記述の応答だけ
        koeru = [b for b in self.data["bun"] if len(b) > bm.JOGEN]
        self.assertTrue(all(b.count("\n- 「") == 1 and "（issue：kokyo43）" in b for b in koeru))
        self.assertLessEqual(len(koeru), 4)
        o = self.data["outou"]["item"]
        n = max(int(k.rsplit("=", 1)[1]) for k in o if k.startswith("item=taiki&page="))
        self.assertGreater(n, 1)
        for i in range(1, n):
            self.assertTrue(self.bun("item", f"item=taiki&page={i}").endswith(D.bun("mcp-tsuzuki", n=i + 1)))
        self.assertNotIn(D.bun("mcp-tsuzuki", n=n + 1), self.bun("item", f"item=taiki&page={n}"))
        self.assertNotIn(f"item=taiki&page={n + 1}", o)
        # 年齢別の内訳は、資料の中で内訳ごとにまとめる
        t = "".join(self.data["bun"][o[k]] for k in o if k.startswith("item=fusoku&breakdown=1&page="))
        midashi = f"- {D.kotoba('数値と内容の表 kubun')}：2号認定（3〜5歳・保育）"
        self.assertEqual(t.count(midashi), 1)

    def test_nai(self):
        o = self.data["outou"]
        for k in ("item=taikii", "item=taiki&page=99", "item=taiki&document=doc:koho-no771-08"):
            self.assertNotIn(k, o["item"])
        self.assertNotIn("facility=nishioji", o["facility"])
        self.assertEqual(self.data["nai"]["item"], D.bun("mcp-nai", tool="item") + D.bun("mcp-hani-nai"))
        # 表の形で出せない表は、定型文
        self.assertIn(D.bun("mcp-hyo-dasenai"), self.bun("document", "document=doc:shingi-youho-teigen&table=16"))

    def test_giin(self):
        # 会議録の行は、発言者の職名と氏名を、会議録の索引の role と name の字のまま出す（docs/design.md 3節。2026-11-29）。
        # 応答の全部の、段落ごとの会議録の行（URL の sid と段落）を、索引から作った字と照合する
        st = self.inp.statements()
        pat = re.compile(r"  - (会議録 [^\n]*?)　" + re.escape(D.bun("danraku", n=0)).replace("0", r"(\d+)")
                         + r"\n(?:  - [^\n]*\n)*?  - [^\n]*#sid=([^&\s]+)&p=(\d+)")
        n, kinds = 0, set()
        for t in self.data["bun"]:
            for m in pat.finditer(t):
                mei, p, sid, p2 = m.groups()
                self.assertEqual(p, p2)
                e = st[sid]
                hi = bs.hi_str(D, inputs.hatsugen_hi(sid))
                if re.fullmatch(r"[0-9０-９]+番", e["role"].strip()):
                    self.assertEqual(mei, D.bun("kaigiroku-giin", hi=hi, shimei=e["name"]))
                    kinds.add("giin")
                else:
                    self.assertEqual(mei, D.bun("kaigiroku-toben", hi=hi, yakushoku=e["role"], shimei=e["name"]))
                    kinds.add("toben")
                n += 1
        self.assertGreater(n, 40000)
        self.assertEqual(kinds, {"giin", "toben"})
        # 議員の席の番号（「3番」など）は出さない
        alltext = re.sub(r"「[^\n]*」", "", "\n".join(self.data["bun"]))
        self.assertNotRegex(alltext, r"会議録 [^\n]*　[0-9０-９]+番　")

    def test_shitsumon_giin(self):
        # 質問の見出しの最後に、質問した議員の氏名を出す。台帳の member（無ければ索引の name）で、質問の最初の発言の
        # 索引の name と、正規化をかけて同じ（docs/design.md 4節の issue の8。2026-11-29）
        import shogo
        st = self.inp.statements()
        pat = re.compile(r"### (\d{4}年\d{1,2}月\d{1,2}日　(?:一般質問|議案への質疑)　[^\n]*?)　([^　\n]+)議員　[^\n]*\n"
                         r"(?:[^\n]*\n)*?" + re.escape(D.bun("mcp-issue-zentai")) + r"：[^\n]*#sid=([^&\s]+)")
        n = 0
        for t in self.data["bun"]:
            for m in pat.finditer(t):
                _, name, sid = m.groups()
                self.assertEqual(shogo.norm(name), shogo.norm(st[sid]["name"]), (name, sid))
                n += 1
        self.assertGreater(n, 1000)
        self.assertEqual(self.info["giin_nashi"], [])
        # 議員の名前で絞り込む引数は無い
        self.assertEqual({tool["name"]: [x["name"] for x in tool["args"]] for tool in self.data["tools"]},
                         {"theme": ["theme", "page"], "issue": ["issue", "page"],
                          "item": ["item", "document", "breakdown", "page"], "facility": ["facility", "page"],
                          "document": ["document", "table", "page"], "event": ["event", "page"], "field": ["field", "page"],
                          "review": ["review", "page"]})

    def test_shisetsu(self):
        t = self.bun("facility", "facility=fa:nishioji-yo")
        self.assertIn("# 西大路幼稚園（facility：fa:nishioji-yo）", t)
        self.assertEqual(t.count("〇町立幼児教育保育施設の再編整備について"), 2)
        self.assertIn("定員（item：shisetsu-teiin）：90", t)
        self.assertNotIn("延床面積（item：", t)                               # 資料の表での記述に出した欄は除く

    def test_shisetsu_danraku(self):
        """再編整備計画 34ページの段落（施設の名前を見出しにした段落。SCHEMA.md 7.2）の文は、施設の記録に同じページの同じ文が
        ある9つの園では、「この施設についての数値と内容」に重ねて出さない。施設の記録に無い新こども園には、2つの資料の2行ずつを出す。"""
        o = self.data["outou"]["facility"]
        suji_midashi = f"## {D.bun('mcp-midashi-shisetsu-suji')}"
        for k in ("fa:nishioji-yo", "fa:kobato", "fa:kaneka", "fa:minamihizusa-yo", "fa:aozora", "fa:hino-yo",
                  "fa:hisa-yo", "fa:sakuradani-1", "fa:sakuradani-2", "fa:shin-kodomoen"):
            with self.subTest(k=k):
                t = "\n".join(self.data["bun"][o[x]] for x in sorted(o)
                              if re.fullmatch(rf"facility={re.escape(k)}&page=[0-9]+", x))
                part = t[t.index(suji_midashi):]
                n = 2 if k == "fa:shin-kodomoen" else 0
                self.assertEqual(part.count("- 再編整備スケジュール（item：seibi-sukejuru）："), n)
                self.assertEqual(part.count("- 新こども園の開園の時期（item：kaien）："), n)
                if n == 0:                                                  # 同じ文は、施設の記録の所に出ている
                    self.assertIn("34ページ", t[:t.index(suji_midashi)])

    def test_kaien_danraku(self):
        # 開園の時期の、再編整備計画の2行は、34ページの段落の見出しを指す
        t = self.bun("item", "item=kaien")
        ichi = (f"  - {D.kotoba('資料の中の場所（bubun・retsu から親をたどった並び）')}：「第３章 日野町幼児教育保育施設の再編整備計画」"
                " ＞ 「４ 再編整備スケジュール」 ＞ 「保育所あおぞら園・日野幼稚園・必佐幼稚園・桜谷こども園第１園舎」")
        self.assertEqual(t.count(ichi + "\n"), 2)

    def test_uchiwake(self):
        # breakdown を付けない組は内訳の無い数値だけ、breakdown=1 は内訳のある数値だけ
        o = self.data["outou"]["item"]
        base = "".join(self.data["bun"][o[k]] for k in o if re.fullmatch(r"item=taiki&page=[0-9]+", k))
        uchi = "".join(self.data["bun"][o[k]] for k in o if re.fullmatch(r"item=taiki&breakdown=1&page=[0-9]+", k))
        kubun = f"- {D.kotoba('数値と内容の表 kubun')}："
        self.assertNotIn(kubun, base)
        self.assertIn(kubun + "うち0歳児", uchi)
        self.assertIn(D.bun("mcp-uchiwake"), base)
        self.assertNotIn(D.bun("mcp-uchiwake"), uchi)
        self.assertIn(D.bun("mcp-uchiwake-dake"), uchi)
        self.assertEqual(sum(1 for k in o if re.fullmatch(r"item=taiki&page=[0-9]+", k)), 3)
        # 内訳のある数値が無い項目には、uchiwake の組を作らない。どれも内訳の項目は、内訳の無い数値が無いことを示す
        self.assertNotIn("item=kaien&breakdown=1", o)
        self.assertNotIn(D.bun("mcp-uchiwake"), self.bun("item", "item=kaien"))
        self.assertIn(D.bun("mcp-uchiwake-nomi"), self.bun("item", "item=fusoku"))
        self.assertIn("item=taiki&document=pt:kodomo/honpen&breakdown=1", o)
        self.assertNotIn("item=taiki&document=plan:sogo6&breakdown=1", o)

    def test_naiyo(self):
        # 単位の無い項目（開園の時期）は「内容」、単位のある項目（待機児童数）は「数値」と出す（docs/design.md 3節）
        for k, atai, toki in (("item=kaien", "数値と内容の表 atai（項目の表 tani が空）", "項目の表 toki（項目の表 tani が空）"),
                              ("item=taiki", "数値と内容の表 atai", "項目の表 toki")):
            with self.subTest(k=k):
                t = self.bun("item", k)
                self.assertIn(f"## {D.bun('mcp-midashi-suji', nakami=D.kotoba(atai))}", t)
                self.assertIn(f"- {D.kotoba(toki)}：", t)

    def test_kakunin_ji(self):
        # 確認の記録は、読む人に通じる字で出す（SCHEMA.md §6.3・§7.2。2026-11-27）
        zenbu = json.dumps(self.data, ensure_ascii=False)
        for ji in ("人が PDF で確認（", "生成AIが画像を2回読んで一致（", "人が確認（", "生成AIが2回読んで一致（"):
            self.assertIn(ji, zenbu)

    def test_chigau(self):
        # 資料の間で一致しない時期は、数値のページと同じ判定で出す（待機児童数の2018年4月）
        t = self.bun("item", "item=taiki")
        midashi = f"## {D.bun('chigau')}"
        self.assertEqual(t.count(midashi), 1)
        part = t[t.index(midashi):t.index(f"## {D.bun('mcp-midashi-suji', nakami=D.kotoba('数値と内容の表 atai'))}")]
        self.assertIn("- 2018年4月：1（", part)
        self.assertIn("なし（会議録 2019年6月14日　町長　藤澤直広の答弁）", part)
        self.assertEqual(part.count("\n- "), 1)
        self.assertIn(D.bun("chigau-setsumei"), part)
        for k, i in self.data["outou"]["item"].items():
            if not k.startswith("item=taiki"):
                self.assertNotIn(midashi, self.data["bun"][i], k)

    def test_hiduke(self):
        # 年度だけが分かる資料は年度を出し、資料に日付の記述が無い資料は最後に並べて、そのことを書く
        t = self.bun("facility", "facility=fa:nishioji-yo")
        self.assertIn("指定避難所・指定緊急避難場所一覧（2018年度）", t)
        self.assertIn(D.bun("hiduke-nendo-setsumei"), t)
        t = self.bun("item", "item=kaien")
        self.assertIn(D.bun("hiduke-nashi-setsumei"), t)
        self.assertGreater(t.index("パブリックコメントの実施結果"), t.index("会議録 2025年9月26日"))
        self.assertNotIn(D.bun("hiduke-nashi-setsumei"), self.bun("item", "item=juto"))   # 外部の資料には出さない

    def test_irete_inai(self):
        nai = D.bun("mcp-irete-inai")
        t = self.bun("document", "document=plan:sogo6")
        self.assertIn(f"- {D.kotoba('資料の一覧の表 konkyo')}：{nai}", t)
        self.assertIn(f"## {D.bun('mcp-midashi-hyo-ichiran')}\n{nai}", t)
        t = self.bun("document", "document=pt:youho/honpen-202503")
        self.assertIn(f"## {D.kotoba('資料どうしの関係の表 e')}\n", t)
        t = self.bun("document", "document=doc:yosan-r7-hosei-12")
        self.assertIn(D.bun("mcp-konkyo-nashi", hani=D.kotoba("資料の一覧の表 chu（「根拠：」の記述の「見つからない（…）」の括弧の中の字）")
                                                + "：全ページを「基づ」「法」の字で探し、1ページを読んだ"), t)
        self.assertEqual(bm.konkyo_hani("根拠：記載は見つからない（1ページ（表）を見た）。日付：…"), "1ページ（表）を見た")
        self.assertEqual(bm.konkyo_hani("根拠：もとの資料から取り出した文字が入力に無いので探していない"), "")

    def test_hani(self):
        self.assertIn(D.bun("mcp-shisetsu-teigi", theme="hoiku"), self.bun("facility", "facility=fa:shin-kodomoen"))

    def test_shurui(self):
        # 資料の種類は、内部の値ではなく、docs/design.md の言葉で出す
        self.assertIn(f"- {D.kotoba('資料の一覧の表 shurui')}：{D.kotoba('資料の一覧の表 shurui が「keikaku」')}",
                      self.bun("document", "document=pt:youho/honpen"))
        self.assertIn(f"- {D.kotoba('資料の一覧の表 shurui')}：{D.kotoba('資料の一覧の表 shurui が「koho」')}",
                      self.bun("document", "document=doc:koho-no771-08"))
        for k, i in self.data["outou"]["document"].items():
            self.assertIsNone(re.search(r"資料の種類：[a-z]", self.data["bun"][i]), k)
        tables = copy.deepcopy(self.tables)
        tables["bunsho"][0]["shurui"] = "bosai"
        with self.assertRaises(bm.Stop) as c:
            bm.build(self.inp, tables, bn.read_kotoba(), self.read_problems, D)
        self.assertTrue(any("bosai" in m for _, m in c.exception.problems))

    def test_kuzure(self):
        # 取り出した文字が崩れている数値は、資料の該当部分を出さず、定型文と確認の記録を出す
        t = self.bun("item", "item=taiki&document=doc:hyoka-r4-senryaku-kensho")
        self.assertEqual(t.count(D.bun("inyo-kuzure")), 6)
        self.assertNotIn("「基準値【R1】", t)
        self.assertIn("生成AIが画像を2回読んで一致（2026-11-23）", t)
        self.assertNotIn(D.bun("inyo-kuzure"), self.bun("item", "item=taiki&document=pt:youho/honpen"))

    def test_shiryo_hani(self):
        t = self.bun("document", "document=doc:koho-no771-08")
        lines = t.split("\n")
        self.assertEqual(lines[2], D.bun("mcp-shiryo-hani"))                # 名前のすぐあと
        self.assertEqual(lines[3], D.bun("mcp-shiryo-kazu", hyo=3, atai=10, teigi=1, kara=0, e=0, q=0, kiroku=0))
        self.assertIn(D.bun("mcp-hani"), self.bun("theme", ""))
        self.assertNotIn(D.bun("mcp-hani-nai"), self.bun("theme", ""))

    def test_stop_word(self):
        # 応答の文に、使わない言葉が残っていれば止まる
        tables = copy.deepcopy(self.tables)
        next(t for t in tables["suji"] if t["id"] == "taiki")["chui"] = "この事項の注意"
        with self.assertRaises(bm.Stop) as c:
            bm.build(self.inp, tables, bn.read_kotoba(), self.read_problems, D)
        self.assertEqual({k for k, _ in c.exception.problems}, {"(b) 使わない言葉"})
        self.assertTrue(any("「事項」" in m for _, m in c.exception.problems))

    def test_stop_design(self):
        d = copy.deepcopy(D)
        del d.h2["mcp-atama"]
        with self.assertRaises(bm.Stop) as c:
            bm.build(self.inp, self.tables, bn.read_kotoba(), self.read_problems, d)
        self.assertEqual({k for k, _ in c.exception.problems}, {"(e) デザインシステムとの対応"})

    # ---- 論点（issue） ----

    def test_kiroku(self):
        """hino-ronten の構造にしていない記載（SCHEMA.md 7.14。2026-11-28）：資料と出来事に当たる行を document と event に出す。"""
        t = self.bun("event", "event=kaigo-dai10ki-sakutei")
        self.assertIn("## " + D.bun("mcp-midashi-event-kiroku"), t)
        self.assertIn("「人口構成、社会情勢など、さまざまな変化に柔軟に対応するため、３年ごとに見直しを行っています。」", t)
        self.assertLess(t.index(D.bun("mcp-midashi-event-kiroku")), t.index("## " + D.bun("mcp-midashi-event-konkyo", n=4)))
        t = "\n".join(self.data["bun"][i] for k, i in sorted(self.data["outou"]["document"].items())
                      if k.startswith("document=doc:jigyo-shinkodomoen-kousou&page="))
        self.assertIn("この資料について記している記述 13 件", t)
        self.assertIn("## " + D.bun("mcp-midashi-shiryo-kiroku"), t)
        # 版ごとの行：行の資料の版だけに出す
        self.assertIn("この資料について記している記述 1 件", self.bun("document", "document=pt:youho/honpen"))
        # 名前の表の betsumei（2026-11-28）で、計画（案）と提言に出す。提言は、行の日付で中間報告と最終報告に分ける
        self.assertIn("この資料について記している記述 1 件",
                      self.bun("document", "document=doc:jigyo-youhosaihen-keikakuan-202411"))
        self.assertIn("この資料について記している記述 8 件", self.bun("document", "document=doc:shingi-youho-teigen"))
        self.assertIn("この資料について記している記述 21 件", self.bun("document", "document=doc:shingi-youho-chukan-r4"))
        # 意見募集の結果の、提出された意見の行には、資料の欄の見出しの字を添える
        t = "\n".join(self.issue_pages("hoiku06"))
        self.assertGreater(t.count(D.bun("kiroku-iken", midashi="意見の内容")), 0)
        i = t.index("「日野町における幼児教育保育環境は、豊かな自然、多様な住民")
        self.assertIn("  - " + D.bun("kiroku-iken", midashi="意見の内容"), t[i:i + 200])
        i = t.index("「町では、これまでも豊かな自然環境や多様な住民の方々との交流")
        self.assertNotIn(D.bun("kiroku-iken", midashi="意見の内容"), t[i:i + 300].split("\n- ")[0])
        # field：関連する個別計画と、指標と目標値（SCHEMA.md 7.15）
        t = self.bun("field", "field=㉝")
        self.assertIn("- 日野町人材育成基本方針\n  - " + D.bun("kanren-shiryo", shiryo="日野町人材育成基本方針（2021年4月）"
                                                                    "（document：doc:jinji-ikusei-hoshin）"), t)
        self.assertIn("- 派遣型研修 参加率(%)：基準値(R2見込み)：45　目標値(R7)：48　目標値(R12)：50", t)
        self.assertNotIn("## " + D.bun("bunya-midashi-shihyo"), "\n".join(
            self.data["bun"][i] for k, i in self.data["outou"]["field"].items() if k.startswith("field=㉜")))
        # 事項に当たる行で、論点の issue ができた（介護の日常生活圏域の設定）
        self.assertIn("「日常生活圏域は、地域の特性に応じたサービス提供", self.bun("issue", "issue=kaigo31"))

    def issue_pages(self, slug):
        o = self.data["outou"]["issue"]
        n = sum(1 for k in o if k.startswith(f"issue={slug}&page="))
        return [self.data["bun"][o[f"issue={slug}&page={i}"]] for i in range(1, n + 1)]

    def test_matome(self):
        """まとまり（SCHEMA.md 7.9、docs/design.md 4節。2026-11-28）：issue にまとまりの ID を付けると、まとまりの論点の全部と、
        取り上げた質問の一覧を返す。論点の issue には、質問の一覧のあとに、同じまとまりの論点と、同じ題で取り上げられた論点を出す。"""
        mid = "b33-k1:職員の育成と人事評価"
        t = "\n".join(self.issue_pages(mid))
        self.assertIn(f"# 職員の育成と人事評価（issue：{mid}）", t)
        self.assertIn(D.bun("ronten-matome-setsumei"), t)           # 2026-11-29 に確認のページで決めたまとまり
        ronten = [x for x in t.split("\n") if x.startswith("## ") and x != "## " + D.bun("mcp-midashi-matome-tsunagari")]
        self.assertEqual([re.sub("（issue：.*", "", x[3:]) for x in ronten],
                         # 2026-12-14 に、職員のメンタルヘルス（b33-10）の名前を決定にしたので「（案）」を付けない（付け方は TestParts.test_an）
                         ["職員研修とOJT", "メンター制度", "人事評価", "職員のメンタルヘルス", "職場の風土づくり", "職員のやりがい",
                          "職員の知識と経験の組織での共有", "職員の配置と異動",
                          # 資料の段落の候補から足した論点（SCHEMA.md 7.9・7.13。2026-11-28）
                          "「業務目標」の取組", "管理監督者のマネジメント能力", "能力開発と連携した人事", "派遣研修および人事交流の推進"])
        self.assertIn("- 2017年12月13日　一般質問　「人材育成の方針」　山田人志議員　" + D.bun("mcp-matome-bubun", n=13), t)
        # field ㉝ の論点の一覧に、まとまりの ID がある
        f = "\n".join(self.data["bun"][i] for k, i in sorted(self.data["outou"]["field"].items()) if k.startswith("field=㉝&page="))
        self.assertIn(f"#### 職員の育成と人事評価（issue：{mid}）", f)
        # 論点の issue：質問の一覧のあとに、同じまとまりの論点と、同じ題で取り上げられた論点（ほかのテーマの論点も含む）。
        # b33-07 は、町の資料の記述（SCHEMA.md 7.13）が多く、1回めの応答の中身が2つの応答に分かれるので、続きもつないで見る
        i = "\n".join(self.issue_pages("b33-07"))
        a, b, c = (i.index("## " + x) for x in (D.bun("mcp-midashi-issue-gikai", n=7), D.bun("mcp-midashi-issue-matome"),
                                                D.bun("mcp-midashi-issue-issho")))
        self.assertTrue(a < b < c, (a, b, c))
        self.assertIn("- メンター制度（issue：b33-08）\n", i)
        self.assertIn("- 適切な行政運営（issue：b33-k1）　" + D.bun("mcp-issue-issho-kazu", n=6), i)
        self.assertIn("（テーマ：公共施設の再編）", i)
        # 2つの分野の一覧で違うまとまりに入る論点は、両方のまとまりを出す
        i = self.issue_pages("b29-14")[0]
        self.assertIn("（issue：b29-k2:行政手続とキャッシュレス決済）", i)
        self.assertIn("（issue：b33-k1:窓口）", i)
        # 確定済みの記録だけの論点にも、同じまとまりの論点を出す
        self.assertIn("## " + D.bun("mcp-midashi-issue-matome"), "\n".join(self.issue_pages("hoiku33")))

    def test_kisai(self):
        """生成AIが資料を2回読んで付けた記述（SCHEMA.md 7.13、docs/design.md 4節。2026-11-28）：町の資料の記述に、説明の文を1回と、
        記述ごとに読みの言葉を出す。第6次日野町総合計画の段落は、字を確認した記録が無い間は出さない。"""
        i = "\n".join(self.issue_pages("b33-09"))
        s = self.setsu(i, "## " + D.bun("mcp-midashi-issue-shiryo"))
        self.assertEqual(s.count(D.bun("kisai-yomi-setsumei", short="人事評価")), 1)
        self.assertIn("「〇人事評価制度に基づく人事\n  人事評価制度を通じて", s)
        self.assertIn("  - " + D.kotoba("資料の段落と事項の対応の表 yomi が「一致」"), s)
        self.assertIn("  - " + D.kotoba("資料の段落と事項の対応の表 yomi が「1回だけ」"), s)
        self.assertIn("日野町人材育成基本方針（2021年4月）　18ページ", s)
        # 基本施策の行（b33-k1）の記述は、総合計画の段落だけなので、出ない
        k = self.setsu("\n".join(self.issue_pages("b33-k1")), "## " + D.bun("mcp-midashi-issue-shiryo"))
        self.assertIn(D.bun("mcp-issue-shiryo-nashi"), k)
        self.assertNotIn("主な取組", k)

    def test_matome_tsunagari(self):
        """まとまりどうしのつながり（SCHEMA.md 7.10、docs/design.md 4節。2026-11-28）：まとまりの応答の最後に、同じ題で取り上げられた
        論点が入っている、ほかのまとまりを、題の数の多い順に出す。theme と field のまとまりの見出しに3つまで添える。論点の issue の
        同じ題の論点に、まとまりの名前と ID を添える。"""
        mid = "b33-k1:職員の育成と人事評価"
        t = "\n".join(self.issue_pages(mid))
        s = self.setsu(t, "## " + D.bun("mcp-midashi-matome-tsunagari"))
        self.assertIn(D.bun("mcp-matome-tsunagari-setsumei"), s)
        ls = [x for x in s.split("\n") if x.startswith("- ")]
        hataraki = "- " + D.bun("mcp-matome-mei", matome="働き方（issue：b33-k1:働き方）")
        saiyo = "- " + D.bun("mcp-matome-mei", matome="職員数と採用（issue：b33-k1:職員数と採用）")
        self.assertTrue(ls[0].startswith(hataraki), ls[0])
        self.assertTrue(ls[0].endswith(D.bun("mcp-issue-issho-kazu", n=4)), ls[0])
        self.assertTrue(any(x.startswith(saiyo) and x.endswith(D.bun("mcp-issue-issho-kazu", n=3)) for x in ls))
        self.assertFalse(any(mid + "）" in x for x in ls))                  # 自分のまとまりは出さない
        self.assertTrue(any("（issue：chiiki:" in x for x in ls))           # ほかのテーマのまとまりも出す
        kazu = [int(re.search(r"(\d+)件$", x).group(1)) for x in ls]
        self.assertEqual(kazu, sorted(kazu, reverse=True))
        # field ㉝ の、まとまりの見出しの下
        f = "\n".join(self.data["bun"][i] for k, i in sorted(self.data["outou"]["field"].items()) if k.startswith("field=㉝&page="))
        self.assertIn(D.bun("ronten-matome-tsunagari", matome="職員数と採用（issue：b33-k1:職員数と採用）、"
                            "業務改善とデジタル化（issue：b33-k1:業務改善とデジタル化）、職員の育成と人事評価（issue：b33-k1:職員の育成と人事評価）"), f)
        # 論点の issue の、同じ題で取り上げられた論点（b33-07 は、続きもつないで見る。test_matome）
        i = "\n".join(self.issue_pages("b33-07"))
        self.assertIn("- 職員の時間外勤務（issue：b33-01）　" + D.bun("mcp-issue-issho-kazu", n=2) + "　"
                      + D.bun("mcp-matome-mei", matome="働き方（issue：b33-k1:働き方）"), i)

    def test_issho_of(self):
        """同じ質問の同じ題で一緒に取り上げられた論点の数（題の数の多い順。同じ数は事項の表の順）。"""
        class Inp:
            def ippan_dai(self, sid, paras):
                return sid, [dict(n="1")] if ("0000000001_20250310_0002", 1) in paras else [dict(n="2")]
        Q = "iq:0000000001_20250310_0001"
        rows = [dict(question=Q, n="", jiko="a", hani="sp:0000000001_20250310_0002/1"),
                dict(question=Q, n="", jiko="b", hani="sp:0000000001_20250310_0002/1-2"),
                dict(question=Q, n="", jiko="c", hani="sp:0000000001_20250310_0002/3"),
                dict(question=Q, n="2", jiko="a", hani="sp:0000000001_20250310_0002/3"),
                dict(question="sq:0000000001_20250305_0001", n="", jiko="d", hani="sp:0000000001_20250305_0001/1")]
        j = [dict(id=x) for x in "abcd"]
        self.assertEqual(bm.issho_of(Inp(), rows, j), {"a": [("b", 1), ("c", 1)],
                                                       "b": [("a", 1)], "c": [("a", 1)]})

    def test_tsunagari_of(self):
        """まとまりどうしのつながり：同じ題の数（題ごとに1つ）。まとまりに入っていない論点は論点として。基本施策の行は数えない。"""
        dai = {("x", "1"): {"a", "c"}, ("x", "2"): {"a", "c", "e"}, ("x", "3"): {"b", "d", "k"}, ("x", "4"): {"a", "b"},
               ("x", "5"): {"k", "c"}}
        matome = {"M1": dict(rows=[dict(id="a"), dict(id="b")]), "M2": dict(rows=[dict(id="c")]),
                  "M3": dict(rows=[dict(id="c"), dict(id="e")])}
        j = [dict(id=x) for x in "abcdek"]
        self.assertEqual(bm.tsunagari_of(dai, matome, {"k"}, j)["M1"],
                         [("matome", "M2", 2), ("matome", "M3", 2), ("ronten", "d", 1)])
        self.assertEqual(bm.tsunagari_of(dai, matome, {"k"}, j)["M3"], [("matome", "M1", 2)])

    @staticmethod
    def setsu(t, midashi):
        """応答の文の、見出しの行から次の見出しの前まで。"""
        s = t.index(midashi + "\n")
        e = t.find("\n## ", s + 1)
        return t[s:e if e >= 0 else len(t)]

    def test_ronten_ichiran(self):
        # テーマの応答の論点の一覧（事項の表があるテーマ）：計画の章立ての要素ごとに、章立ての順にまとめ、種類を出す。
        # 記録のある論点は名前と ID、記録の無い論点は、ID を付けずに、まだ入れていないことの文（2026-11-27）
        T = bm.read_notes(self.inp)["hoiku"]
        self.assertEqual((len(T["topics"]), len(T["junbi"]), len(T["jiko"])), (163, 0, 163))   # 2026-12-13：書き写しの段落の記述を出して、2つ増えた（hoiku154、hoiku156）。その前は 161。幼保の論点13を足した（再編整備計画と総合計画の候補9、基本施策そのもの4）。ページのあるもの 161。前は (150, 0, 150)   # 議案への質疑の論点24を足した。計画の読み取りの前は 57（2026-11-28）
        t = "\n".join(self.data["bun"][i] for k, i in sorted(self.data["outou"]["theme"].items())
                      if k.startswith("theme=hoiku&page="))
        # 続きの応答の頭の、節の見出しの続きの見出し（docs/design.md 4節の MCP の応答。2026-11-30）は、つなぐときに除く
        tsuzuki = f"\n## {D.bun('mcp-midashi-tsuzuki', midashi=D.bun('mcp-midashi-ronten'))}\n"
        self.assertEqual(t.count(tsuzuki), 2)
        t = t.replace(tsuzuki, "\n")
        s = t.index(f"## {D.bun('mcp-midashi-ronten')}\n")
        part = t[s:t.index("\n## ", s + 1)]
        keikaku = "日野町幼児教育保育施設再編整備計画"
        self.assertIn(D.bun("mcp-ronten-setsumei-jiko", keikaku=keikaku), part)
        mi = [x[4:] for x in part.split("\n") if x.startswith("### ")]
        # 2026-12-13：再編整備計画の章（第１章・第２章）の要素に入る論点（hoiku150、hoiku157 など）を足したので、章の見出しが先に出る。
        # 前は ["３ 計画の期間", "７ 日野町の幼児教育・保育をめぐる課題"] と 9
        self.assertEqual(mi[:4], ["第１章 計画策定にあたって", "３ 計画の期間", "第２章 日野町の幼稚園・保育所をめぐる状況",
                                  "７ 日野町の幼児教育・保育をめぐる課題"])
        self.assertEqual(mi[-1], D.bun("ronten-nashi", keikaku=keikaku))
        self.assertEqual(len(mi), 12)
        self.assertIn(D.bun("ronten-kazu-setsumei"), part)
        gyo = [x for x in part.split("\n") if x.startswith("- ")]
        self.assertEqual(len(gyo), 163)     # 2026-12-13：幼保の論点13を足した。前は 150。 議案への質疑の論点24を足したあと（2026-11-28）。前は 126、その前は 57
        # 生成AIの2回の読み取りの行を入れたので、全部に ID がある（2026-11-28。候補から足した11と2と、2回めの読み取りの候補から
        # 足した7と、計画の読み取りの候補から足した69を含む）
        # 2026-12-13：足した13のうち、記録のあるもの11に ID がある（前は 150 の全部）
        self.assertEqual(sum("（issue：" in x for x in gyo), 163)   # 2026-12-13：書き写しの段落の記述を出して2増えた（その前は 161）
        for i in range(37, 57):
            self.assertIn(f"issue=hoiku{i}", self.data["outou"]["issue"])
        # 章立てに入らない論点のうち、資料の外のまとまりがあるものは、まとまりの名前の見出しにまとめる（2026-11-28）
        nashi = part[part.index("### " + D.bun("ronten-nashi", keikaku=keikaku)):]
        # 依頼者が決めたまとまり（園の安全。地域と子育ては 2026-11-29 に確認のページで決めた）は、決定の文。まとまりの名前の
        # あとに、まとまりの ID を付ける（2026-11-28）
        self.assertIn("\n#### 園の安全（issue：hoiku:園の安全）\n" + D.bun("ronten-matome-setsumei") + "\n", nashi)
        self.assertIn("\n#### 地域と子育て（issue：hoiku:地域と子育て）\n" + D.bun("ronten-matome-setsumei") + "\n", nashi)
        anzen = nashi[nashi.index("#### 園の安全"):nashi.index("#### 保育士の勤務と配置")]
        self.assertEqual([re.sub("　質問 .*", "", x) for x in anzen.split("\n") if x.startswith("- ")],
                         ["- 園の施設の修繕と安全対策（issue：hoiku33）　種類：取り組み",
                          "- 園での感染症対策（issue：hoiku34）　種類：取り組み",
                          "- 園児の安全対策（issue：hoiku42）　種類：取り組み"])
        # 「ほかの分野にかかわる話題」のまとまりは、最後に置く（2026-11-28）
        hoka = nashi[nashi.index(f"#### {bn.jiko.HOKA}"):]
        self.assertNotIn("\n#### ", hoka)
        self.assertIn(f"#### {bn.jiko.HOKA}（issue：hoiku:{bn.jiko.HOKA}）\n" + D.bun("ronten-matome-setsumei") + "\n"
                      + D.bun("ronten-matome-tsunagari", matome="地域と子育て（issue：hoiku:地域と子育て）、"
                              "子育て支援（issue：hoiku:子育て支援）、集落の維持（issue：chiiki:集落の維持）")
                      + "\n- 子育て施策の情報発信（issue：hoiku48）　種類：取り組み　質問 ", hoka)
        self.assertTrue(any(x.startswith("- 給食のアレルギー対応（issue：hoiku40）　種類：取り組み　質問 ") for x in gyo))
        # 2026-12-13：足した論点のうち、記述が総合計画の書き写しの段落だけの2つ（hoiku154 子育て支援施設等利用率、hoiku156 災害時の保育サービスの維持）は、
        # 書き写しの記述を出す（SCHEMA.md 7.13。依頼者の決定 2026-12-13）ので、まだ掲載していないの文にならない。前は 2
        self.assertEqual(sum(x.endswith(f"（{D.bun('ronten-mada')}）") for x in gyo), 0)
        self.assertTrue(any(x.startswith("- 新こども園の定員（issue：teiin）　種類：数・時期・場所・費用") for x in gyo))
        # 論点ごとに、質問の数と、いちばん古い日といちばん新しい日を添える（2026-11-28）
        self.assertTrue(all(re.search("　質問 [0-9]+件（[0-9]+年[0-9]+月[0-9]+日(〜[0-9]+年[0-9]+月[0-9]+日)?）$", x)
                            or x.endswith("　" + D.bun("ronten-kazu-nashi")) or x.endswith(f"（{D.bun('ronten-mada')}）") for x in gyo),
                        [x for x in gyo if "　質問 " not in x])   # まだ掲載していない2つ（上）は、質問の数を出さない
        # 議会での質問が無く、町の資料の記述だけがある論点は、質問の数を0と出す
        self.assertIn("- 認定こども園3園への再編整備の時期（issue：hoiku04）　種類：数・時期・場所・費用　" + D.bun("ronten-kazu-nashi"), gyo)
        for P in ("子育て環境の未来に向けての提言", "日野町幼児教育保育施設再編整備計画（案）", "日野町認定こども園整備基本構想",
                  "小規模保育施設の整備"):
            self.assertFalse(any(P in x for x in gyo), P)
        for slug in ("hoiku07", "hoiku09", "hoiku12"):
            self.assertNotIn(f"issue={slug}", self.data["outou"]["issue"])

    def test_mokuteki(self):
        # 論点の応答の「目的と手段」：両端が事項の表にある、入力の確定済みの組だけ。相手の名前と ID、資料の文、もとの資料
        t = "\n".join(self.issue_pages("hoiku10"))
        part = self.setsu(t, "## 目的と手段")
        self.assertIn(D.bun("mokuteki-setsumei"), part)
        self.assertEqual([x for x in part.split("\n") if x.startswith("- ")],
                         ["- 手段：幼保連携型認定こども園の新設（日野町幼児教育保育施設再編整備計画）（issue：hoiku08）",
                          "- 手段：幼児教育保育施設の再編整備（日野町幼児教育保育施設再編整備計画）（issue：hoiku11）"])
        self.assertEqual(part.count("  - 資料の文：「"), 4)
        self.assertIn("    - もとの資料：日野町認定こども園整備基本構想（2025年8月）　5ページ　https://", part)
        self.assertIn("- 目的：適正な集団規模の確保（日野町幼児教育保育施設再編整備計画）（issue：hoiku10）", "\n".join(self.issue_pages("hoiku08")))
        self.assertNotIn("## 目的と手段", "\n".join(self.issue_pages("hiyo")))
        # 両端の片方が事項の表に無い組（「より良い幼児教育保育環境を…」→ 再編整備）は出さない
        self.assertNotIn("より良い幼児教育保育環境", self.setsu("\n".join(self.issue_pages("hoiku11")), "## 目的と手段"))

    def test_konkyo(self):
        # 質問が取り上げた資料（taio/konkyo.tsv）：資料の応答に、issue と同じ形で質問の一覧と、続きで段落を出す
        o = self.data["outou"]["document"]
        # 構造にしていない記載（SCHEMA.md 7.14）を出すようになり、質問の一覧が2つめの応答に移った（2026-11-28）
        n = sum(1 for k in o if k.startswith("document=doc:shingi-youho-teigen&page="))
        t = "\n".join(self.data["bun"][o[f"document=doc:shingi-youho-teigen&page={i}"]] for i in range(1, n + 1))
        # 提言（2024年2月）より前の質問は、提言に結び付けない（SCHEMA.md 7.10。2026-11-28）
        # 議案への質疑の読み取り（2026-11-28）で、2024年3月7日の議第29号の質疑が加わった（12件から13件）
        part = self.setsu(t, "## " + D.bun("mcp-midashi-konkyo", n=13))
        # 題は、テーマの定義にある質問も、一般質問の台帳の題（SCHEMA.md 7.10。2026-11-28）
        # 2025年3月10日の質問には、入力の確定済みの行と、2回めの読み取り（2026-11-28）の行がある。確定済みの行だけを出す
        self.assertIn("- 2025年3月10日　一般質問　「幼児教育保育施設再編整備計画（案）について」　松田洋子議員\n  - "
                      + D.bun("shitsumon-kakutei") + "\n  - この資料に関する部分（8か所）（page：5）", part)
        self.assertEqual(part.count("  - " + D.kotoba("質問と事項の対応の表 question") + "\n"), 12)   # 読み取りの質問
        self.assertRegex(part, "- 2024年3月7日　議案への質疑　議第29号 令和６年度日野町一般会計予算　[^　\n]+議員\n  - "
                         + re.escape(D.kotoba("質問と事項の対応の表 question")))
        self.assertNotIn("2023年", part)
        self.assertIn(D.bun("keisai-yomi", short="この資料"), part)
        rest = self.data["bun"][o["document=doc:shingi-youho-teigen&page=5"]]
        self.assertEqual(rest.count("\n- 「"), 8)
        self.assertIn(D.bun("danraku", n=7), rest)
        self.assertNotIn(D.kotoba("質問と事項の対応の表 yomi が「一致」"), rest)      # 確定済みの質問の段落には付けない
        self.assertNotIn(D.kotoba("質問と事項の対応の表 yomi が「1回だけ」"), rest)
        rest = self.data["bun"][o["document=doc:shingi-youho-teigen&page=3"]]
        self.assertEqual(rest.count("\n- 「"), rest.count(D.kotoba("質問と事項の対応の表 yomi が「一致」"))
                         + rest.count(D.kotoba("質問と事項の対応の表 yomi が「1回だけ」")))
        self.assertIn("この資料を取り上げている、議会での質問 13 件", t)
        # 計画は、質問の日より前か同じ日付の資料に結び付く。令和８年６月一部改正より前の質問しか無いので、改正後の資料には出ない
        self.assertIn("document=pt:youho/honpen-202503&page=2", o)
        self.assertNotIn("document=pt:youho/honpen&page=2", o)
        self.assertIn("document=doc:jigyo-shinkodomoen-kousou&page=2", o)
        self.assertNotIn("document=doc:koho-no771-08&page=2", o)
        self.assertNotIn(D.bun("mcp-midashi-konkyo", n=1), self.bun("document", "document=doc:koho-no771-08"))
        # テーマの資料の一覧で、取り上げた質問がある資料が分かる
        t = "\n".join(self.data["bun"][i] for k, i in self.data["outou"]["theme"].items() if k.startswith("theme=hoiku&page="))
        ari = [x for x in t.split("\n") if x.endswith(D.bun("mcp-shiryo-konkyo-ari"))]
        self.assertEqual(len(ari), 5)
        self.assertTrue(ari[0].startswith("- 子育て環境の未来に向けての提言（最終報告）"))

    def test_themes4(self):
        """4つのテーマとも、theme と issue で、確定済みの記録を返す（2026-11-27）。"""
        ichiran = self.bun("theme", "")
        for th, name in (("hoiku", "幼児教育・保育施設の再編"), ("chiiki", "地域のあり方・自治会活動"),
                         ("kaigo", "高齢者福祉・介護"), ("kokyo", "公共施設の再編")):
            self.assertIn("- " + D.bun("mcp-kagi", name=name, hikisu="theme", ji=th), ichiran)
        notes = bm.read_notes(self.inp)
        self.assertEqual(list(notes), ["chiiki", "hoiku", "kaigo", "kokyo"])          # テーマの定義の順
        self.assertEqual({th: len(T["topics"]) for th, T in notes.items()},
                         dict(hoiku=163, kaigo=87, kokyo=140, chiiki=57))   # 2026-12-13：書き写しの段落の記述を出して増えた（その前は 161、86、138、56）。ページのある論点。前は 150、84、137、55        # 議案への質疑の論点を入れたあと（2026-11-28）。前は 126、68、122、48、その前は 57、47、56、45。読み直し（その2。2026-11-29）の前は kaigo 85
        self.assertEqual({th: len(T["junbi"]) for th, T in notes.items()}, dict(hoiku=0, kaigo=0, kokyo=0, chiiki=0))
        slugs = [slug for T in notes.values() for _, slug, _, _ in T["topics"]]
        # ID がテーマをまたいで重なるのは、公共施設の再編と地域のあり方に共通の事項の4つだけ（2026-11-28。kokyo38 は2回めの
        # 読み取りのあとに共通にした）
        self.assertEqual(sorted({x for x in slugs if slugs.count(x) > 1}), ["kokyo10", "kokyo11", "kokyo35", "kokyo38"])
        o = self.data["outou"]
        for th, T in notes.items():
            t = "\n".join(self.data["bun"][o["theme"][k]] for k in sorted(o["theme"]) if k.startswith(f"theme={th}&page="))
            part = self.setsu(t, f"## {D.bun('mcp-midashi-ronten')}")
            if not T["jiko"]:                                                           # 事項の表が無いテーマ
                self.assertEqual([x for x in part.split("\n") if x.startswith("- ")],
                                 ["- " + D.bun("mcp-kagi", name=P, hikisu="issue", ji=slug) for P, slug, _, _ in T["topics"]]
                                 + ["- " + D.bun("mcp-junbi", name=x) for x in T["junbi"]])
            for _, slug, _, _ in T["topics"]:
                self.assertIn(f"issue={slug}", o["issue"])
            if th != "hoiku":                                                           # テーマの表に行が無いテーマ
                self.assertNotIn(f"## {D.kotoba('テーマの表 shu が「説明の文」')}\n", t)
                self.assertNotIn(f"## {D.kotoba('テーマの表 shu が「施設の表」')}\n", t)
                self.assertNotIn("（準備中）", t)
        # 経過の行の数（出さない過程の記録を除く）
        for th, n in (("kaigo", 5), ("chiiki", 7), ("kokyo", 0), ("hoiku", 13)):
            t = "\n".join(self.data["bun"][o["theme"][k]] for k in sorted(o["theme"]) if k.startswith(f"theme={th}&page="))
            if n:
                self.assertEqual(self.setsu(t, f"## {D.bun('midashi-keika')}").count("\n- "), n)
            else:
                self.assertNotIn(f"## {D.bun('midashi-keika')}\n", t)
        # facility で返す内容が無い施設（kokyo と chiiki の公民館など）は、施設の一覧にも、facility の組にも入れない
        for th in ("kokyo", "chiiki"):
            self.assertNotIn(f"## {D.bun('mcp-midashi-shisetsu')}\n", self.bun("theme", f"theme={th}"))
        self.assertNotIn("facility=fa:hino-km", o["facility"])

    def test_katei_dasanai(self):
        # 検査で止まる過程の記録は、出さない。出さない行は、理由に当たることを確認している
        out = {th: ronten.katei_dasanai(self.inp, th) for th in ("hoiku", "kaigo", "kokyo", "chiiki")}
        self.assertEqual({th: [] for th in out}, {th: p for th, (_, p) in out.items()})
        self.assertEqual({th: len(x) for th, (x, _) in out.items()}, dict(hoiku=0, kaigo=7, kokyo=0, chiiki=3))
        for th in out:
            steps = {r["step"] for r, _ in out[th][0]}
            self.assertFalse(steps & {r["step"] for r in ronten.katei(self.inp, th)})

    def test_issue_teiin(self):
        """論点「新こども園の定員」：町の資料の記述1、説明と答弁6（うち1つに作成者の注）、今後検討・決定するとされていること1、
        質問8件（確定済み3件は20、7、5か所。読み取りの5件は3、3、10、7、2か所）。質問ごとの部分は、一覧に示した番号の続きから始まる。
        2025年9月12日の質問は、ほかの論点に確定済みの記録があり、この論点には読み取りの行だけがあるので、読み取りの質問として出る
        （2026-11-28）。確定済みの3件にも読み取りの行があるが、確定済みの記録だけを出す（SCHEMA.md 7.10）。"""
        pages = self.issue_pages("teiin")
        t = pages[0]
        n = {}
        for k in ("mcp-midashi-issue-shiryo", "mcp-midashi-issue-setsumei", "mcp-midashi-issue-kongo"):
            n[k] = self.setsu(t, f"## {D.bun(k)}").count("\n- 「")
        self.assertEqual(list(n.values()), [1, 6, 1])
        setsumei = self.setsu(t, f"## {D.bun('mcp-midashi-issue-setsumei')}")
        self.assertEqual(setsumei.count("  - " + D.bun("mcp-issue-chu", chu="")), 1)
        # 議案への質疑の読み取り（2026-11-28）で、2024年3月7日の議第29号の質疑が加わった
        gikai = self.setsu(t, f"## {D.bun('mcp-midashi-issue-gikai', n=9)}")
        self.assertEqual(re.findall(r"に関する部分（(\d+)か所）", gikai), ["3", "20", "3", "7", "5", "10", "7", "2", "2"])
        self.assertNotIn("\n- 「", gikai)                                   # 1回めには、段落の文を出さない
        heads = re.findall(r"\n- (.+)\n  - .+\n  - .+（page：(\d+)）", gikai)
        self.assertEqual(len(heads), 9)
        self.assertEqual([D.bun("shitsumon-kakutei") in x for x in re.findall(r"\n- .+\n  - (.+)\n", gikai)],
                         [False, True, False, True, True, False, False, False, False])
        self.assertEqual(heads[-1][0], "2024年3月7日　議案への質疑　議第29号 令和６年度日野町一般会計予算　後藤勇樹議員")   # 議員の氏名は 2026-11-29
        hi = [tuple(int(x) for x in re.match(r"(\d+)年(\d+)月(\d+)日", h).groups()) for h, _ in heads]
        self.assertEqual(hi, sorted(hi, reverse=True))                          # 日付の新しい順
        for (h, p), k in zip(heads, (3, 20, 3, 7, 5, 10, 7, 2, 2)):
            body = pages[int(p) - 1]
            self.assertIn(f"\n### {h}　", body)
            alltext = "\n".join(x for x in pages[int(p) - 1:] if f"\n### {h}　" in x)
            self.assertEqual(alltext.count("\n- 「"), k)
        self.assertTrue(all(len(x) <= bm.JOGEN for x in pages))
        self.assertTrue(t.endswith(D.bun("mcp-tsuzuki", n=2)))

    def test_issue_hani(self):
        """論点の応答に、扱っている質問の範囲を、数と時期で書く（データから数える）。"""
        for slug in ("hiyo", "menseki", "yochi", "teiin"):
            t = "\n".join(self.issue_pages(slug))
            self.assertIn(D.bun("mcp-issue-hani", theme="幼児教育・保育施設の再編", toi=16, shitsugi=3, toi_zumi=4, kikan="2025年3月〜2025年12月",
                                shitsugi_zumi=3), t)
            # 残りの12問は生成AIが2回読んだので、「まだ読んでいません」は出ない（2026-11-28）
            self.assertNotIn("まだ読んでいません", t)
            # 2回めの読み取り（2026-11-28）の35問を含む。13問は、当たる論点が無かった
            self.assertIn(D.bun("mcp-issue-hani-yomi", n=76, kikan="2017年3月〜2026年6月", soto=60, toi=16), t)
            self.assertIn(D.bun("mcp-issue-hani-yomi-nashi", n=13), t)
            self.assertNotIn(D.bun("mcp-issue-hani-shitsugi", n=0), t)
        # ほかのテーマも、テーマごとの数で出す
        for slug, kazu, toi, shitsugi in (
                ("kaigo01", dict(theme="高齢者福祉・介護", toi=11, shitsugi=11, toi_zumi=6, kikan="2024年3月〜2025年12月", shitsugi_zumi=5),
                 None, dict(n=6)),
                ("kokyo01", dict(theme="公共施設の再編", toi=22, shitsugi=18, toi_zumi=5, kikan="2021年6月〜2024年9月", shitsugi_zumi=2),
                 None, dict(n=16)),
                ("chiiki01", dict(theme="地域のあり方・自治会活動", toi=22, shitsugi=10, toi_zumi=1, kikan="2021年6月", shitsugi_zumi=1),
                 None, dict(n=9))):
            with self.subTest(slug=slug):
                t = "\n".join(self.issue_pages(slug))
                self.assertIn(D.bun("mcp-issue-hani", **kazu), t)
                # テーマの定義の質疑は、議案への質疑の読み取り（2026-11-28）で全部読んだので、「残りの質疑」は出さない
                self.assertNotIn(D.bun("mcp-issue-hani-shitsugi", **shitsugi), t)
                self.assertIn(D.bun("mcp-issue-hani-shitsugi-yomi", n=520, kikan="2017年3月〜2026年7月"), t)
                if toi:
                    self.assertIn(D.bun("mcp-issue-hani-toi", **toi), t)
                elif slug == "kaigo01":                 # 介護は、未読の一般質問を全部読んだ（2026-11-28）
                    self.assertNotIn("残りの一般質問", t)
        # 介護は、テーマの定義の未読の5問と、題名に語がある17問を読み、2回めの読み取りで11問を読んだ。2026年3月10日の質問は、
        # 当たる論点が無かった（2026-11-28）
        t = "\n".join(self.issue_pages("kaigo01"))
        self.assertIn(D.bun("mcp-issue-hani-yomi", n=33, kikan="2017年3月〜2026年3月", soto=23, toi=11), t)
        self.assertIn(D.bun("mcp-issue-hani-yomi-nashi", n=1), t)
        self.assertNotIn(D.bun("mcp-issue-hani-yomi-nashi", n=0), "\n".join(self.issue_pages("hiyo")))

    def test_kokyo_chiiki(self):
        """公共施設の再編と地域のあり方（2026-11-28）：論点の一覧は、作成者が決めたまとまりごと。共通の事項の issue は1つで、
        どちらのテーマで読んだ質問も並べる。範囲の文は、読んだ質問の数（定義の問いは、台帳の turns で照合する）。
        公共施設の再編は、2026-11-30 に5つの論点に公共施設等総合管理計画の章立てを入れたので、章立ての見出しごとの論点のあとに、
        章立てに該当しない論点を、まとまりごとに並べる（SCHEMA.md 7.9）。"""
        t = self.bun("theme", "theme=kokyo")
        part = self.setsu(t, f"## {D.bun('mcp-midashi-ronten')}")
        self.assertNotIn(D.bun("mcp-ronten-setsumei-matome"), part)
        self.assertIn(D.bun("mcp-ronten-setsumei-jiko", keikaku="日野町公共施設等総合管理計画"), part)
        self.assertEqual([x[4:] for x in part.split("\n") if x.startswith("### ")],
                         ["１－１ 計画策定の背景と目的", "② 維持管理運営費", "③ 有形固定資産減価償却率", "３－２ インフラ資産の現況",
                          "４－１ 本町が抱える公共施設等に関する課題", "４－２ 公共施設等の管理における全体の基本方針",
                          "基本方針 1 施設の長寿命化", "基本方針 2 施設保有量の適正化",
                          "基本方針 3 施設維持管理費や更新(建替え)費用の財源確保",
                          "④耐震化の実施方針", "⑥ユニバーサルデザイン化の推進方針", "（３）本計画のフォローアップ",
                          "②総合的かつ計画的な管理を実現するための体制の構築方針", "①集会施設", "②資料館",
                          "（４）産業系施設", "（６）子育て支援施設", "（７）保健・福祉施設", "②障害福祉施設", "②消防施設",
                          "③その他施設",
                          D.bun("ronten-nashi", keikaku="日野町公共施設等総合管理計画")])   # 2026-11-30 その2 で14、その3 で2の論点を足した
        self.assertIn("### 基本方針 1 施設の長寿命化\n- 基本方針1 施設の長寿命化（issue：kokyo03）", part)
        # まとまりは、表で最初に出る順（2026-11-28 の案で、前のまとまりを分けた。まとまりに入れていない論点は無い）
        # 2026-11-30 その2 で章立ての見出しが増え、最初のページに入るまとまりは6つになった
        self.assertEqual([re.sub("（issue：.*", "", x[5:]) for x in part.split("\n") if x.startswith("#### ")][:7],
                         ["総合管理計画と基本方針", "老朽化と更新費用", "公民館の制度と運営", "公民館の施設と利用", "学校の施設",
                          "跡地と使わなくなった施設"])
        # 2026-12-13：公共施設の再編の論点3（kokyo135〜137）を足したので、「跡地と使わなくなった施設」は2ページめの最初になった。
        # 同じ日に、足した論点の名前を決定にして「（案）」の字が無くなったので、1ページめの終わりに戻った
        t2 = self.bun("theme", "theme=kokyo&page=2")
        self.assertEqual([re.sub("（issue：.*", "", x[5:]) for x in t2.split("\n") if x.startswith("#### ")][:1], ["公園の施設"])
        self.assertNotIn(D.bun("ronten-matome-nashi"), part)
        self.assertIn("#### 学校の施設（issue：kokyo:学校の施設）\n" + D.bun("ronten-matome-setsumei") + "\n", part)
        # 2026-12-13：足した論点のうち、記述が総合計画の書き写しの段落だけの2つ（公共施設の有効利用、公共施設のあり方の検討）は、
        # 書き写しの記述を出す（SCHEMA.md 7.13。依頼者の決定 2026-12-13）ので、まだ掲載していないの文にならない。前は 2
        self.assertEqual(part.count(f"（{D.bun('ronten-mada')}）"), 0)   # 計画の読み取りで、記録の無い論点4にも記述が付いた（2026-11-28）
        # 共通の事項は、テーマごとに違うまとまりに入る（事項の表の matome の「<テーマ>=<名前>」の形）
        c = self.setsu(self.bun("theme", "theme=chiiki"), f"## {D.bun('mcp-midashi-ronten')}")
        self.assertIn(D.bun("mcp-ronten-setsumei-matome"), c)
        mi = [re.sub("（issue：.*", "", x[4:]) for x in c.split("\n") if x.startswith("### ")]
        # 2026-12-13：b11-16（ソーシャルインパクトボンド）のテーマに chiiki を足したが、chiiki のグループは読み取っていない
        # （グループの読み取りは足した論点だけ。SKILL.md 4.13）ので、グループのあとに「グループに分類していない論点」の見出しが出て
        # （docs/design.md 4節の並べ方）、「ほかの分野にかかわる話題」は2ページめに移った。前は ("公民館", HOKA)。
        # どのグループに入れるかは依頼者の判断を待つ
        self.assertEqual((mi[0], mi[-1]), ("公民館", D.bun("ronten-matome-nashi")))
        self.assertIn("kokyo10", self.setsu(c, "### 公民館（issue：chiiki:公民館）"))
        self.assertIn("kokyo10", self.setsu(part, "#### 公民館の制度と運営（issue：kokyo:公民館の制度と運営）"))
        for slug in ("kokyo10", "kokyo11", "kokyo35"):
            self.assertIn(f"（issue：{slug}）", part)
            self.assertIn(f"（issue：{slug}）", c)
        # 地域のあり方でだけ読んだ質問（2021年3月12日「地域コミュニティーの再編」）も、共通の事項の issue に出る
        i = "\n".join(self.issue_pages("kokyo10"))
        self.assertIn("2021年3月12日　一般質問　「地域福祉活動」「地域コミュニティーの再編」", i)
        self.assertIn("「公共施設の再編」のうち", i)
        for slug, n, kikan, soto, shitsugi in (("kokyo01", 49, "2017年3月〜2026年6月", 33, 16),
                                               ("chiiki01", 42, "2017年12月〜2026年6月", 21, 9)):
            t = "\n".join(self.issue_pages(slug))
            self.assertIn(D.bun("mcp-issue-hani-yomi", n=n, kikan=kikan, soto=soto, toi=22), t)
            self.assertNotIn("残りの一般質問", t)
            self.assertNotIn(D.bun("mcp-issue-hani-shitsugi", n=shitsugi), t)   # 質疑は全部読んだ（2026-11-28）
        # 資料の一覧の表に足した2つの資料（2026-11-28）
        self.assertIn(D.kotoba("資料の一覧の表 shurui が「chiiki」"), self.bun("document", "document=doc:chiiki-jichikai-chosa"))
        self.assertIn("document=pt:kokyo-kanri/honpen&page=2", self.data["outou"]["document"])

    def test_issue_hani_dake(self):
        """記録がある問いか質疑が0のテーマでも、範囲の文が文として読める（docs/design.md 4節）。"""
        class Inp:
            def __init__(self, taio):
                self.t = {ronten.THEMES: [dict(theme="x", kind="問い", value="iq:0000000001_20250310_0001"),
                                          dict(theme="x", kind="問い", value="iq:0000000001_20240910_0001"),
                                          dict(theme="x", kind="質疑", value="sq:0000000001_20250305_0001")],
                          ronten.TAIO: [dict(question=q, point="P", status="confirmed") for q in taio]}

            def ronten_tsv(self, path):
                return self.t[path]

        class Tk:
            pass
        tk = Tk()
        tk.D = D
        tk.yomi_q = {}
        tk.note = {"x": ({"theme": "テーマの名前"}, None)}
        tk.inp = Inp(["sq:0000000001_20250305_0001"])
        self.assertEqual([bm.owari(x) for x in bm.Tsukuru.issue_hani(tk, "x")],
                         [D.bun("mcp-issue-hani-shitsugi-dake", theme="テーマの名前", toi=2, shitsugi=1, shitsugi_zumi=1),
                          D.bun("mcp-issue-hani-toi", n=2, kikan="2024年9月〜2025年3月")])
        tk.inp = Inp(["iq:0000000001_20250310_0001"])
        self.assertEqual([bm.owari(x) for x in bm.Tsukuru.issue_hani(tk, "x")],
                         [D.bun("mcp-issue-hani-toi-dake", theme="テーマの名前", toi=2, shitsugi=1, toi_zumi=1, kikan="2025年3月"),
                          D.bun("mcp-issue-hani-toi", n=1, kikan="2024年9月"),
                          D.bun("mcp-issue-hani-shitsugi", n=1)])
        tk.inp = Inp([])
        self.assertEqual(bm.Tsukuru.issue_hani(tk, "x"), [])

    def test_issue_onaji(self):
        """試作のページと同じ集め方（build_note の collect と Page.ronten）の結果から作られている：記述の数、質問の数、
        段落の数、引用の字。4つの論点の合計で、質問と答弁は16件、関する部分は96か所。"""
        import datetime
        T = bm.read_notes(self.inp)["hoiku"]
        model, problems, _ = bn.collect(self.inp, T, "hoiku")
        self.assertEqual(problems, [])
        pg = bn.Page(self.inp, T, model)
        page, counts, _ = pg.render(datetime.date(2026, 11, 27))
        nq = nb = 0
        for (P, slug, short, _), (P2, nk, nt) in zip(T["topics"][:4], counts[:4]):     # 前からある4つの論点
            with self.subTest(slug=slug):
                R = pg.ronten(P)
                pages = self.issue_pages(slug)
                # 質問ごとの部分は、新しい応答から始まる。質問の見出しは「### <日付>」（予算の事業の種類の見出しも「### 」なので、
                # 日付で見分ける。2026-11-28）
                q3 = re.compile(r"\n### [0-9]{4}年")
                k = next(i for i, x in enumerate(pages) if q3.search(x))
                first, rest = "\n".join(pages[:k]), "\n".join(pages[k:])
                self.assertFalse(any(q3.search(x) for x in pages[:k]))
                self.assertTrue(all(q3.search(x) for x in pages[k:]))
                setsumei = self.setsu(first, f"## {D.bun('mcp-midashi-issue-setsumei')}")
                self.assertEqual(setsumei.count("\n- 「"), nk)
                for x in R["ko"]:
                    self.assertIn(f"\n- 「{x['quote']}」\n", setsumei)
                gikai = self.setsu(first, f"## {D.bun('mcp-midashi-issue-gikai', n=nt)}")
                self.assertEqual([int(x) for x in re.findall(r"に関する部分（(\d+)か所）", gikai)],
                                 [len(q["paras"]) for q in R["qs"]])
                for q in R["qs"]:
                    for sid, i, para in q["paras"]:
                        self.assertIn(f"- 「{para}」\n", rest)
                        self.assertIn(keys.search_url(sid, i), rest)
                self.assertEqual(rest.count("\n- 「"), sum(len(q["paras"]) for q in R["qs"]))
                nq += nt
                nb += sum(len(q["paras"]) for q in R["qs"])
        # 4つの論点の合計（確定済みの記録だけのときは、質問16件、関する部分96か所。2026-11-28 に読み取りの行を入れた。
        # 2回めの読み取りの前は、30件、188か所）
        # 総合計画の分野の読み取り（2026-11-28）で、新こども園の整備費用と財源（hiyo）に、分野の読み取りの質問が3件（14か所）加わった
        # 議案への質疑の読み取り（2026-11-28）で、質問9件、関する部分42か所が加わった
        self.assertEqual((nq, nb), (43, 259))   # 台帳が直った区切りの読み直しの前は (44, 263)。読み直し（その2。2026-11-29）の前は (43, 262)
        # 試作のページは、幼保の57の論点の全部（2026-11-28 に候補から11を足した。37の論点のときは 2052。さらに2を足す前の
        # 48の論点のときは 2189。2回めの読み取りの前の50の論点のときは 2196。総合計画の分野の読み取りの前は 2576。分野の読み取りの
        # 候補を入れた幼保の論点に、分野の読み取りの部分が加わった）（確定済みの記録だけのときは、13の論点で121か所）
        # 議案への質疑の読み取り（2026-11-28）の前は 2615
        self.assertEqual(sum(int(x) for x in re.findall(r"に関する部分を表示（(\d+)か所）", page)), 3841)   # 2026-12-13：①の基本施策そのものの論点 hoiku159〜162 に議案への質疑の行が付き、再編整備計画の記述を足した。前は 3318   # 台帳が直った区切りの読み直しの前は 3344。読み直し（その2。2026-11-29）の前は 3346

    def test_issue_namae(self):
        # 発言者の職名と氏名を出す。区分は発言者の役職から決める（委員長の報告は議員の発言。2026-11-29）
        sids = set()
        for th, T in bm.read_notes(self.inp).items():                                   # 4つのテーマの全部
            model, _, _ = bn.collect(self.inp, T, th)
            sids |= {keys.sid_of(x["source"]) for x in model["ko"] if x["source"].startswith("sp:")}
            sids |= {sid for r in model["ta"] + model["yomi"] for sid, _ in keys.paras_of(r["hani"])}
        names = {self.inp.speaker(s) for s in sids}
        self.assertGreaterEqual(len(names), 4)
        o = self.data["outou"]["issue"]
        alltext = "\n".join(self.data["bun"][i] for i in set(o.values()))
        # 引用（「- 「」で始まる行。会議録の段落と資料の文）の中に、発言者の名前が原文のまま出ることはある（2026-11-28。
        # 公共施設の答弁者の名前が、介護の質問の段落の原文にある）。引用の外に出ないことを確認する
        soto = "\n".join(x for x in alltext.split("\n") if not x.startswith("- 「"))
        for nm in names:
            self.assertIn(nm, soto)
        self.assertNotIn("議員）", alltext)
        t = self.bun("issue", "issue=yochi&page=2")    # 構造にしていない記載（SCHEMA.md 7.14）で、1回めの応答が長くなった
        i = t.index("「園舎、園庭、駐車場を含め、8,000平米から１万平米程度を想定しているとの答弁でした。」")
        self.assertIn("  - " + D.bun("mcp-issue-jiki-kubun", jiki="2025年3月24日", kubun="議会での議員の発言"), t[i:i + 200])
        self.assertNotIn("（議会での答弁）", alltext)
        self.assertNotIn("（議会での議員の発言）", alltext)

    def test_kisai_tsuzuki(self):
        """町の資料の記述が多い論点（1回めの応答に入りきらないもの）は、資料ごとに最初の3つまでを1回めに出し、残りは続きで
        返す（docs/design.md 4節。2026-11-28）。行政運営の「職員研修とOJT」で確認する。"""
        pages = self.issue_pages("b33-07")
        first = pages[0]
        # 記述ごとの「もとの資料」の行で数える（資料の名前は、この論点の町の資料の一覧と、資料ごとの見出しにも出る。2026-11-30）
        jinji = "  - もとの資料：日野町人材育成基本方針（2021年4月）"
        self.assertEqual(first.count(jinji), bm.SHIRYO_SAISHO)
        self.assertEqual(first.count("### 日野町人材育成基本方針（2021年4月）（document：doc:jinji-ikusei-hoshin）"), 1)
        m = re.search(re.escape(D.bun("mcp-issue-shiryo-tsuzuki", n=13, m=bm.SHIRYO_SAISHO)) + "（page：([0-9]+)）", first)
        self.assertIsNotNone(m)
        nokori = pages[int(m.group(1)) - 1]
        self.assertIn("## " + D.bun("mcp-midashi-issue-shiryo-tsuzuki"), nokori)
        self.assertEqual(nokori.count(jinji), 13)
        self.assertIn("\n### 日野町人材育成基本方針（2021年4月）（document：doc:jinji-ikusei-hoshin）\n", nokori)
        self.assertIn("## " + D.bun("mcp-midashi-issue-gikai", n=7), "\n".join(pages))    # 議案への質疑の読み取りで1件加わった（2026-11-28）

    def test_shiryo_narabi(self):
        """論点の町の資料の一覧と、資料ごとの記述（docs/design.md 4節の issue の2。2026-11-30）。歴史遺産の保存・継承・活用の
        推進（b06-k2）は、上位計画に第3期の教育振興基本計画を挙げている日野町文化財保存活用地域計画が先頭（計画の位置づけによる
        並び。SCHEMA.md 7.13）。並びの根拠の文と、策定中の質問の数を出す。一覧の記述の数は、資料の段落と事項の対応の表の、その資料の
        範囲の数と同じ。"""
        first = self.issue_pages("b06-k2")[0]
        a = first.index("## " + D.bun("mcp-midashi-issue-shiryo-ichiran"))
        z = first.index("## " + D.bun("mcp-midashi-issue-shiryo") + "\n")
        gyo = [x for x in first[a:z].split("\n") if x.startswith("- ")]
        bunkazai = "日野町文化財保存活用地域計画（2024年12月）（document：plan:bunkazai）"
        self.assertEqual(gyo[0], "- " + D.bun("shiryo-ichiran-gyo-sakutei", shiryo=bunkazai, n=9, q=8, s=5))
        self.assertIn(D.bun("narabi-ue-joui", keikaku="日野町文化財保存活用地域計画", aite="「第６次日野町総合計画」「第３期 日野町教育振興基本計画」",
                            basho="「序章 はじめに」6・7ページ"), first[a:z])
        self.assertIn(D.bun("narabi-saki", keikaku="日野町文化財保存活用地域計画"), first[a:z])
        self.assertEqual([g.split("（document：")[1].split("）")[0] for g in gyo], ["plan:bunkazai", "plan:kyoiku4", "plan:kyoiku3", "plan:sogo6"])   # 2026-12-13：総合計画の書き写しの段落の記述を出した
        # 記述の数は、taio/kisai.tsv の b06-k2 の行の範囲（「,」で区切った続いた段落）の数
        import kisai as ks
        kazu = {}
        for r in ks.read():
            if r["jiko"] == "b06-k2":
                b = ks.bunsho_of(r["shiryo"])
                kazu[b] = kazu.get(b, 0) + len(ks.hanchi(r["hani"]))
        for g in gyo:
            b = g.split("（document：")[1].split("）")[0]
            self.assertIn(f"記述 {kazu[b]}件", g)
        midashi = [x for x in first[z:].split("\n") if x.startswith("### ")]
        self.assertEqual(midashi[0], "### " + bunkazai)

    def test_kisai_shihyo(self):
        """指標の表の段落の記述（SCHEMA.md 7.22、docs/design.md 4節の「計画の指標の表の段落」。2026-12-14）：読み手2人の読みで決めた
        引用の行と、指標の表組。町営住宅入居率（kokyo85）の、町営住宅長寿命化計画22ページで確認する。"""
        t = "\n".join(self.issue_pages("kokyo85"))
        R = [D.bun(k) for k in ("kisai-shihyo-ran-shihyo", "kisai-shihyo-ran-base", "kisai-shihyo-ran-target")]
        self.assertIn("  - | " + " | ".join(R) + " |\n    | --- | --- | --- |\n"
                      "    | 町営住宅入居率(第6次日野町総合計画の指標) | 88%（R1） | 95%（R12） |\n"
                      "    - " + D.bun("kisai-shihyo-kakunin-nashi") + "\n"
                      "    - " + D.bun("kisai-shihyo-setsumei").partition("。")[2], t)
        self.assertIn("  住宅関連の\n  指標」", t)
        # 前の形の文（説明の1文目と、指標ごとの文）は出さない
        self.assertNotIn(D.bun("kisai-shihyo-setsumei").partition("。")[0] + "。", t)
        # 通学路の安全点検（b22-01）の通学路等交通安全プログラム4ページ：読み手2人とも指標を出さないとした記述は、引用だけ
        u = "\n".join(self.issue_pages("b22-01"))
        self.assertIn("「平成２６年１１月１日作成\n  【日野小学校区】 令和６年１２月修正", u)
        self.assertNotIn("要対策箇所（5つの小学校区の合計）", u)

    def test_kisai_shihyo_ichibu(self):
        """表の形のブロックの行を絞った表は、kisai-hyo-setsumei の前に kisai-hyo-ichibu の文（地域公共交通計画46ページの運行経費の記述。b25-06）。"""
        t = "\n".join(self.issue_pages("b25-06"))
        i = t.find("②行政負担額（日八線・町営バス・ＡＩ・デマンドタクシー）")
        self.assertGreater(i, 0)
        self.assertIn("  - " + D.bun("kisai-hyo-ichibu") + "\n  - " + D.bun("kisai-hyo-setsumei"), t.replace("    - ", "  - "))
        self.assertNotIn("①日野町営バス利用者数 |", t[i - 400:i + 400])

    def test_yomi(self):
        """生成AIの2回の読み取りの行（SCHEMA.md 7.10）：質問ごとに未確認の印、段落ごとに一致か1回だけか（2026-11-28）。"""
        pages = self.issue_pages("hoiku17")
        # 計画の読み取り（2026-11-28）で町の資料の記述が増え、質問の一覧は2つめの応答から始まる
        k = next(i for i, p in enumerate(pages) if D.bun("yomi-setsumei", short="保育士等の不足") in p)
        first = pages[k]
        mi = D.kotoba("質問と事項の対応の表 question")
        self.assertIn(D.bun("yomi-setsumei", short="保育士等の不足"), first)
        self.assertEqual(first.count(f"  - {mi}\n"), 27)                    # 議案への質疑の読み取りの前は26、2回めの読み取りの前は24。台帳が直った区切りの読み直しの前は29。質問の見出しに議員の氏名を足す前（2026-11-29）は28
        # テーマの定義に無い質問の題は、論点に付いた段落の発言を含む問いの題名だけ（SCHEMA.md 7.10。2026-11-28）
        # 議案への質疑の読み取り（2026-11-28）で質問が増え、質問の一覧は次の応答に続く
        q3 = re.compile(r"\n### [0-9]{4}年")
        ichiran = "\n".join(p for p in pages[k:] if not q3.search(p))
        self.assertIn("- 2017年9月14日　一般質問　「待機児童問題」　池元法子議員\n  - " + mi, ichiran)
        self.assertNotIn("松尾公園テニスコート", ichiran)
        rest = "\n".join(p for p in pages[k + 1:] if q3.search(p))
        n = rest.count("\n- 「")
        ichi = rest.count("  - " + D.kotoba("質問と事項の対応の表 yomi が「一致」") + "\n")
        ikkai = rest.count("  - " + D.kotoba("質問と事項の対応の表 yomi が「1回だけ」") + "\n")
        self.assertEqual(ichi + ikkai, n)
        self.assertGreater(ichi, 0)
        self.assertGreater(ikkai, 0)

    def test_event(self):
        """出来事（懇話会、パブリックコメント、説明会）：theme に数と ID、event で質問と段落（2026-11-28）。"""
        t = "\n".join(self.data["bun"][i] for k, i in sorted(self.data["outou"]["theme"].items())
                      if k.startswith("theme=hoiku&page="))
        part = self.setsu(t, "## " + D.kotoba("資料と出来事の名前の表 shu が「出来事」"))
        self.assertEqual([x for x in part.split("\n") if x.startswith("- ")],
                         ["- 懇話会（日野町幼児教育保育の在り方検討懇話会）（event：konwakai）　" + D.bun("mcp-dekigoto-kazu", n=23),
                          "- パブリックコメント（event：pabukome）　" + D.bun("mcp-dekigoto-kazu", n=9),
                          "- 説明会（住民や保護者への説明会、行政懇談会）（event：setsumeikai）　" + D.bun("mcp-dekigoto-kazu", n=9),
                          # 2回めの読み取りで足した出来事（2026-11-28）。名前の表の順
                          "- こども誰でも通園制度に伴う会議（event：hoiku-daredemo-tsuen-kaigi）　" + D.bun("mcp-dekigoto-kazu", n=1),
                          "- 保育現場の部会（event：hoiku-genba-bukai）　" + D.bun("mcp-dekigoto-kazu", n=1),
                          "- 基本構想の策定委員会（event：hoiku-kousou-sakutei-iinkai）　" + D.bun("mcp-dekigoto-kazu", n=3),
                          "- 設計委託業務の公募型プロポーザル（event：hoiku-sekkei-proposal）　" + D.bun("mcp-dekigoto-kazu", n=1),
                          # 議案への質疑の読み取りで足した出来事（2026-11-28。ID は作業者の案）
                          "- 行政懇談会（event：hoiku-e01）　" + D.bun("mcp-dekigoto-kazu", n=1),
                          "- 在り方検討委員会の準備会（event：hoiku-e02）　" + D.bun("mcp-dekigoto-kazu", n=1),
                          "- 公民館のワークショップ（event：hoiku-e03）　" + D.bun("mcp-dekigoto-kazu", n=3),    # 台帳が直った区切りの読み直しの前は 2
                          "- 日野町少子化対策・子ども未来戦略会議（event：hoiku-e04）　" + D.bun("mcp-dekigoto-kazu", n=2)])
        # 公共施設の再編と地域のあり方の出来事（2026-11-28）。行政懇談会と意見交換会は、テーマごとに ID が違う
        for th, n in (("kokyo", 17), ("chiiki", 12)):        # 議案への質疑の読み取りの前は 12、8（2026-11-28）。台帳が直った区切りの読み直しの前は 18、12。読み直し（その2。2026-11-29）の前は 18、11
            # 2回めの読み取りのあと、地域のあり方の出来事は、theme の続き（page=2）に入る（2026-11-28）
            t = "\n".join(self.data["bun"][i] for k, i in sorted(self.data["outou"]["theme"].items())
                          if k.startswith(f"theme={th}&page="))
            part = self.setsu(t, "## " + D.kotoba("資料と出来事の名前の表 shu が「出来事」"))
            gyo = [x for x in part.split("\n") if x.startswith("- ")]
            self.assertEqual(len(gyo), n)
            self.assertTrue(all(f"（event：{th}-" in x for x in gyo))
        self.assertIn("- 行政懇談会（event：chiiki-gyosei-kondankai）　" + D.bun("mcp-dekigoto-kazu", n=12),
                      self.bun("theme", "theme=chiiki&page=2"))
        # 介護の出来事（2026-11-28）。同じ名前の出来事（パブリックコメント）も、テーマごとに ID が違い、数はそのテーマの質問だけ
        t = "\n".join(self.data["bun"][i] for k, i in sorted(self.data["outou"]["theme"].items())
                      if k.startswith("theme=kaigo&page="))
        part = self.setsu(t, "## " + D.kotoba("資料と出来事の名前の表 shu が「出来事」"))
        self.assertEqual([x for x in part.split("\n") if x.startswith("- ")],
                         ["- 第10期の計画の策定（event：kaigo-dai10ki-sakutei）　" + D.bun("mcp-dekigoto-kazu", n=4),
                          "- 第8期の計画の策定（event：kaigo-dai8ki-sakutei）　" + D.bun("mcp-dekigoto-kazu", n=1),
                          "- 介護保険運営協議会（event：kaigo-unei-kyogikai）　" + D.bun("mcp-dekigoto-kazu", n=5),
                          "- 住民説明会（event：kaigo-setsumeikai）　" + D.bun("mcp-dekigoto-kazu", n=3),
                          "- パブリックコメント（event：kaigo-pabukome）　" + D.bun("mcp-dekigoto-kazu", n=2),
                          "- チョイソコのワーキンググループ（event：kaigo-choisoko-wg）　" + D.bun("mcp-dekigoto-kazu", n=1),
                          "- 第9期の計画の策定（event：kaigo-e02）　" + D.bun("mcp-dekigoto-kazu", n=1),
                          "- 令和6年4月の介護報酬改定（event：kaigo-e03）　" + D.bun("mcp-dekigoto-kazu", n=1),
                          "- 知事要望（event：kaigo-e04）　" + D.bun("mcp-dekigoto-kazu", n=1)])
        # 2026-12-13：⑱の基本施策そのものの論点（kaigo90〜kaigo92）に議案への質疑の行が付き、その質疑が取り上げた出来事の行が増えた
        # （介護保険運営協議会 4→5、住民説明会 2→3、パブリックコメント 1→2、知事要望 0→1）
        # 知事要望（kaigo-e04）は、台帳が直った区切りの読み直しで、介護の行が無くなった（読み直しの前は1件）
        # 地域医療・介護・福祉検討推進会議（kaigo-e01）は、読み直し（その2。2026-11-29）で、介護の行が無くなった（前は1件）
        # 第10期の計画の策定は、入力の確定済みの記録（3件。人が内容を確認した質問）と、読み取り（1件）
        e = self.bun("event", "event=kaigo-dai10ki-sakutei")
        self.assertIn("\n## " + D.bun("mcp-midashi-event-konkyo", n=4) + "\n", e)
        self.assertEqual(e.count("\n  - " + D.bun("shitsumon-kakutei") + "\n"), 3)
        self.assertEqual(e.count("\n  - " + D.kotoba("質問と事項の対応の表 question") + "\n"), 1)
        e = self.bun("event", "event=konwakai")
        self.assertIn("\n## " + D.bun("mcp-midashi-event-konkyo", n=23) + "\n", e)
        self.assertIn(D.bun("mcp-issue-gikai-setsumei", short="この出来事"), e)
        self.assertNotIn("event=keikaku-an", self.data["outou"]["event"])
        # 計画（案）と、名前の表に無い名前（子ども・子育て会議など）の行は、どの応答にも出さない
        self.assertNotIn("子ども・子育て会議（event", "\n".join(self.data["bun"]))

    def test_issue_chu_gaibu(self):
        # 外部の公的な資料を、もとの資料にした注は、確認した日を出す
        t = "\n".join(self.issue_pages("hiyo"))
        self.assertIn(D.bun("mcp-issue-kakunin-bi", hi="2026年11月18日"), t)
        self.assertIn("総務省自治財政局財務調査課「", t)

    def test_field(self):
        """一般質問の題と、総合計画の分野（SCHEMA.md 7.11。2026-11-28）。"""
        o = self.data["outou"]["field"]
        # 引数なし、分野34、分野に無い話題17
        self.assertEqual(len([k for k in o if "page" not in k]), 1 + 34 + 17)
        t = self.bun("field", "")
        self.assertIn("## 柱1 未来を担うひとづくり\n- ①子ども・子育て（field：①）　" + D.bun("bunya-kazu", n=103), t)
        self.assertIn("## " + D.kotoba("質問の題と分野の対応の表 wadai") + "\n", t)
        self.assertIn("- 国民健康保険と医療保険制度（field：wadai-kokuho）　" + D.bun("bunya-kazu", n=20), t)
        # 分野：基本施策は入力の字のまま。題ごとに、質問した議員の氏名、読みの言葉、会議録の URL（議員の氏名は 2026-11-29）
        t = "\n".join(self.data["bun"][i] for k, i in sorted(o.items()) if k.startswith("field=①&page="))
        self.assertIn("## 基本施策\n" + D.bun("sogo-gazou", keikaku="第6次日野町総合計画")
                      + "\n- (1)出産前から育児への切れ目のない支援の推進\n", t)
        self.assertIn("\n## " + D.bun("bunya-midashi-dai", n=103) + "\n", t)
        self.assertEqual(t.count("\n  - " + D.bun("bunya-link") + "："), 103)
        self.assertIn("（issue：", t)
        self.assertEqual(len(re.findall(r"^- \d{4}年\d{1,2}月\d{1,2}日　[^\n]*　[^　\n]+議員$", t, re.M)), 103)
        # 中心の分野の言葉は、分野の題にだけ付ける。話題の題には付けない
        self.assertIn(D.kotoba("質問の題と分野の対応の表 chushin が「一致」"), t)
        w = self.bun("field", "field=wadai-kokuho")
        self.assertNotIn(D.kotoba("質問の題と分野の対応の表 chushin が空"), w)
        # theme（引数なし）に、分野ごとの一覧があることの文
        self.assertIn(D.bun("mcp-hani-bunya", keikaku="第6次日野町総合計画"), self.bun("theme", ""))

    def test_field_ronten(self):
        """総合計画の分野の論点（SCHEMA.md 7.9・7.10。2026-11-28）。field に分野の番号を付けた応答の論点の一覧と、issue。"""
        o = self.data["outou"]
        kei = "第6次日野町総合計画"
        t = "\n".join(self.data["bun"][i] for k, i in sorted(o["field"].items()) if k.startswith("field=㉕&page="))
        a, b, c = t.index("## 基本施策"), t.index("## " + D.bun("mcp-midashi-ronten")), t.index("## " + D.bun("kensho-midashi"))
        self.assertTrue(a < b < c < t.index("## " + D.bun("bunya-midashi-dai", n=0)[:-4]))
        self.assertIn(D.bun("mcp-ronten-setsumei-bunya", keikaku=kei, an="") + "\n" + D.bun("ronten-ichi-setsumei") + "\n"
                      + D.bun("ronten-kazu-setsumei")
                      + "\n### (1)利用しやすい公共交通の充実\n"
                      "- 利用しやすい公共交通の充実（issue：b25-k1）　" + D.bun("ronten-kihon-jishin") + "　質問 ", t)
        # まとまりの名前が計画の見出しの字のものは、その資料とページを示す（2026-11-28）
        self.assertIn("#### 運賃体系の再編（issue：b25-k1:運賃体系の再編）\n"
                      + D.bun("ronten-matome-setsumei-moto-kettei", moto="日野町地域公共交通計画 38ページ") + "\n", t)
        # 2026-11-29 に確認のページで決めたまとまりは決定の文。原案なしで案のまま残したまとまり（㉙のオープンデータ）も、
        # 2026-12-14 に決定にしたので、決定の文。事項の表にもまとまりの表にも案の行が無いので、「（案）」の文は出さない
        self.assertIn("#### チョイソコひのの運行（issue：b25-k1:チョイソコひのの運行）\n" + D.bun("ronten-matome-setsumei") + "\n", t)
        t29 = "\n".join(self.data["bun"][i] for k, i in self.data["outou"]["field"].items() if k.startswith("field=㉙&page="))
        self.assertIn("#### オープンデータ（issue：b29-k2:オープンデータ）\n" + D.bun("ronten-matome-setsumei") + "\n", t29)
        self.assertNotIn(D.bun("mcp-ronten-setsumei-bunya-an"), t + t29)
        self.assertIn("- チョイソコひのの導入（issue：b25-23）　種類：取り組み　質問 ", t)
        self.assertIn("## " + D.kotoba("資料と出来事の名前の表 shu が「出来事」"), t)
        self.assertIn("（event：b25-e", t)
        # テーマの中心の分野（①）は、テーマの論点と分野の対応の表（SCHEMA.md 7.17）で、テーマの論点を基本施策ごとに並べ、
        # 読みの言葉を添える。題の一覧の題に付いたテーマの論点をテーマごとに並べる形（mcp-ronten-bunya-yomanai）は使わない（2026-11-29）
        t = "\n".join(self.data["bun"][i] for k, i in sorted(o["field"].items()) if k.startswith("field=①&page="))
        self.assertNotIn(D.bun("mcp-ronten-bunya-yomanai"), t)
        self.assertNotIn("\n### 幼児教育・保育施設の再編\n", t)
        self.assertIn("## " + D.bun("mcp-midashi-ronten") + "\n" + D.bun("mcp-ronten-bunya-ichi") + "\n"
                      + D.bun("mcp-ronten-bunya-ichi-nokori", n=23) + "\n" + D.bun("ronten-kazu-setsumei")
                      + "\n### (1)出産前から育児への切れ目のない支援の推進\n", t)
        # 2026-12-13：グループに入れていない論点（基本施策そのものの論点 hoiku159 と、再編整備計画から足した hoiku155）が、グループの前に並ぶ
        self.assertIn("\n### (1)出産前から育児への切れ目のない支援の推進\n- 子育て環境の未来を支える体制づくり（日野町幼児教育保育施設再編整備計画）（issue：hoiku155）"
                      "　種類：取り組み　質問 0件" + "　（" + D.kotoba("テーマの論点と分野の対応の表 yomi が「1回だけ」") + "）\n"
                      "- 出産前から育児への切れ目のない支援の推進（issue：hoiku159）　種類：取り組み　質問 16件（2017年3月13日〜2026年3月5日）"
                      + "　（" + D.kotoba("テーマの論点と分野の対応の表 yomi が「一致」") + "）\n\n#### 子育て支援（issue：hoiku:子育て支援）\n", t)
        itchi = "　（" + D.kotoba("テーマの論点と分野の対応の表 yomi が「一致」") + "）"
        ikkai = "　（" + D.kotoba("テーマの論点と分野の対応の表 yomi が「1回だけ」") + "）"
        self.assertIn("- 子どもの医療費助成（issue：hoiku126）　種類：取り組み　質問 9件（2017年3月13日〜2023年12月13日）" + itchi + "\n", t)
        self.assertIn("- 子育て短期支援事業（issue：hoiku72）　種類：取り組み　質問 0件" + ikkai + "\n", t)
        for no in ("(1)", "(2)", "(3)", "(4)"):
            self.assertIn("\n### " + no, t)
        # 分野だけ（「①」）に置いた論点は、基本施策の下に分けていない論点の見出しの下
        self.assertIn("\n### " + D.bun("ronten-kihon-nashi", keikaku=kei) + "\n", t)
        # 関連する個別計画の章の論点（2026-11-30）：章立てで論点が分かる計画（第9期の介護の計画）を、論点がいちばん多い⑱でない
        # ⑯に出す。⑱（その分野自身）と、章立てで論点が分からない計画だけの①③には出さない
        def zenbu(f):
            return "\n".join(self.data["bun"][i] for k, i in sorted(o["field"].items()) if k.startswith(f"field={f}&page="))
        midashi_k = "## " + D.bun("kanren-ronten-midashi") + "\n"
        self.assertIn(midashi_k + D.bun("kanren-ronten-setsumei", keikaku=kei) + "\n- 日野町高齢者福祉・介護保険事業計画：この計画の章の論点（43件）を、"
                      + D.bun("annai-kono-bunya", n=10), zenbu("⑯"))
        self.assertIn("⑱高齢者福祉（field：⑱）に38件", zenbu("⑯"))
        for f in ("①", "③", "⑱", "㉜"):
            self.assertNotIn(midashi_k, zenbu(f), f)
        # ほかの分野にも論点があるグループと計画の章立て（2026-11-30）：㉜から、再編整備計画の章立ての論点が①にあることが分かる
        t32 = zenbu("㉜")
        self.assertIn("### " + D.bun("annai-midashi") + "\n" + D.bun("annai-setsumei") + "\n- ", t32)
        self.assertIn("- 「日野町幼児教育保育施設再編整備計画」の章立てに該当する論点は、" + D.bun("annai-kono-bunya", n=10)
                      + "、①子ども・子育て（field：①）に28件（うち、生成AIの判断が2回のうち1回のもの2件）", t32)   # 2026-12-13：再編整備計画から足した論点などで①が増えた。前は 21件
        self.assertIn("- グループ「園の運営と保護者（issue：hoiku:園の運営と保護者）」の論点は、" + D.bun("annai-kono-bunya", n=1)
                      + "、①子ども・子育て（field：①）に9件あります。", t32)
        # ⑯には介護の計画の章立ての行を出さない（関連する個別計画の章の論点に出したため）
        self.assertNotIn("「日野町高齢者福祉計画・介護保険事業計画（第９期）」の章立て", zenbu("⑯"))
        self.assertIn("「日野町高齢者福祉計画・介護保険事業計画（第９期）」の章立て", zenbu("⑱"))
        # 読んだ分野（㉖）は、分野の論点のあとに、置いたテーマの論点を、読みの言葉を添えて並べ、説明の文を足す
        t = "\n".join(self.data["bun"][i] for k, i in sorted(o["field"].items()) if k.startswith("field=㉖&page="))
        self.assertIn(D.bun("mcp-ronten-setsumei-bunya", keikaku=kei, an="") + "\n" + D.bun("ronten-ichi-setsumei") + "\n"
                      + D.bun("ronten-kazu-setsumei") + "\n", t)
        self.assertIn(itchi, t)
        # 基本施策の論点：ほかの論点に入らない部分だけを出すことの文。範囲の文は、読んだ題の数
        k1 = self.bun("issue", "issue=b25-k1")
        self.assertIn(D.bun("mcp-issue-kihon", keikaku=kei), k1)
        self.assertIn("「㉕公共交通」のうち、利用しやすい公共交通の充実について", k1)
        t = "\n".join(self.data["bun"][i] for k, i in sorted(o["issue"].items()) if k.startswith("issue=b25-23&page="))
        self.assertNotIn(D.bun("mcp-issue-kihon", keikaku=kei), t)
        self.assertIn("2回とも「㉕公共交通」を主な分野とした質問項目が46あります（2017年3月〜2026年3月）", t)
        self.assertIn(D.kotoba("質問と事項の対応の表 question"), t)
        # テーマの論点に、分野の読み取りの質問が入ったときの文
        t = "\n".join(self.data["bun"][i] for k, i in sorted(o["issue"].items()) if k.startswith("issue=kokyo32&page="))
        self.assertIn(D.bun("mcp-issue-hani-bunya-hoka", keikaku=kei), t)
        # theme の応答には、分野のテーマを並べない
        self.assertNotIn("（theme：b", self.bun("theme", ""))

    def test_kensho(self):
        """総合戦略の施策検証結果報告書の記述（SCHEMA.md 7.12。2026-11-28）。field の町の検証と、review。"""
        o = self.data["outou"]
        self.assertEqual(len([k for k in o["review"] if "page" not in k]), 40)
        e008 = "取り組み8 子どもの読書活動と学習活動の支援（review：node:senryaku2/e008）"
        # 分野⑤：基本施策のあと、題の一覧の前に、町の検証。2人が最初に書いた分野には中身を出す
        t = "\n".join(self.data["bun"][i] for k, i in sorted(o["field"].items()) if k.startswith("field=⑤&page="))
        a, b, c = t.index("## 基本施策"), t.index("## " + D.bun("kensho-midashi")), t.index("## " + D.bun("bunya-midashi-dai", n=0)[:-4])
        self.assertTrue(a < b < c)
        self.assertIn("### " + e008 + "\n- " + D.bun("kensho-tantou", tantou="図書館"), t)
        self.assertIn("- 検証結果：B（46〜47ページ）", t)
        self.assertIn("- KPIの達成度【KPIが複数の場合は、平均点】：41.3%（46〜47ページ）", t)
        self.assertIn("(2)子どもの読書活動の推進（" + D.kotoba("施策検証の取り組みと分野の対応の表 yomi が「一致」") + "）", t)
        self.assertIn("https://www.town.shiga-hino.lg.jp/cmsfiles/contents/0000004/4666/70.pdf#page=46", t)
        self.assertNotIn(D.bun("kensho-hoka"), t)
        # 分野②：2つめの組として結び付いた取り組みは、名前と ID と読みの言葉だけ
        t = "\n".join(self.data["bun"][i] for k, i in sorted(o["field"].items()) if k.startswith("field=②&page="))
        hoka = t[t.index("### " + D.bun("kensho-hoka")):t.index("## " + D.bun("bunya-midashi-dai", n=0)[:-4])]
        self.assertIn("- " + e008 + "　かかわる基本施策：(3)豊かな心の育成（", hoka)
        self.assertNotIn("### " + e008, t)
        # 取り組みが結び付いていない基本施策の文
        t = "\n".join(self.data["bun"][i] for k, i in sorted(o["field"].items()) if k.startswith("field=①&page="))
        self.assertIn("- " + D.bun("kensho-nai", shisaku="(2)子どもが安心して生活できる仕組みづくり"), t)
        # 話題の応答には出さない
        self.assertNotIn(D.bun("kensho-midashi"), self.bun("field", "field=wadai-kokuho"))
        # 前の年度の報告書の検証結果を、年度ごとに添える（2026-11-28。案）
        t = "\n".join(self.data["bun"][i] for k, i in sorted(o["field"].items()) if k.startswith("field=⑤&page="))
        self.assertIn("- 検証結果：B（46〜47ページ）\n- " + D.bun("kensho-mae", midashi="検証結果") + "\n  - 報告書（令和６年度）：B（46〜47ページ）"
                      "\n  - 報告書（令和５年度）：", t)
        self.assertIn("\n  - 報告書（令和３年度）：", t)
        # review：報告書ごと（新しい年度から）。KPI は報告書の表のまま、文の欄は全部、検証結果の意味は報告書の字
        pages = self.review_pages("node:senryaku2/e008")
        r = "\n".join(pages)
        self.assertTrue(r.split("\n")[1] == "# " + e008)
        hon = [r.index(f"## 日野町くらし安心ひとづくり総合戦略（第２期）施策検証結果報告書（令和{n}年度）") for n in "７６５４３"]
        self.assertEqual(hon, sorted(hon))
        h = r.index("## " + D.bun("kensho-hikaku-midashi"))
        self.assertTrue(hon[0] < h < hon[1])
        # 1回めの応答に、いちばん新しい報告書。前の年度の報告書と、年度ごとの並びは、新しい応答から始める
        self.assertIn("（令和７年度）（2026年10月）", pages[0])
        for x in ("## " + D.bun("kensho-hikaku-midashi"), "施策検証結果報告書（令和６年度）（2025年10月）（document",
                  "施策検証結果報告書（令和３年度）（2022年11月）（document"):
            # 応答の頭の3行（試作の文、題、何回めか）と空の行のすぐあとに、見出しがある
            self.assertTrue(any(p.split("\n")[4].startswith("## ") and x in p.split("\n")[4] for p in pages), x)
        r7 = r[hon[0]:h]
        self.assertIn("- 令和7年度　目標 52回　実績 30回　達成率 57.7%", r7)          # 入力の tani を付ける
        self.assertIn("- 基準値【R2】：3.7 回", r7)
        self.assertIn("### 内部検証（町が書いたもの）\n#### 取り組み状況（46〜47ページ）\n", r7)
        self.assertIn(D.bun("kensho-hito"), r7)          # 入力の検収の台帳に人の印が無い
        self.assertIn("#### 実施が困難なこと（46〜47ページ）\n- 「特にありません。」", r7)
        self.assertIn("  - 「Ｂ 実施できている １８点 ～ １３点」（8ページ）", r)
        self.assertEqual(r.count("\n#### コメント（46〜47ページ）\n"), 2)                 # 令和7年度と6年度
        self.assertEqual(sum(1 for x in r7.split("\n") if x.startswith("- 「")), 10 + 6 + 12 + 1 + 1 + 5 + 3 + 7)
        # 1ページの報告書は、ページを1つだけ添える。令和3年度の報告書には、KPIの達成度の欄が無い
        r3 = r[hon[4]:]
        self.assertIn("- 検証結果：", r3)
        self.assertIn("（39ページ）", r3)
        self.assertNotIn("39〜40ページ", r3)
        self.assertNotIn("KPIの達成度【KPIが複数の場合は、平均点】：", r3)
        # 目標値の行
        self.assertIn("- 目標値【R7】：52 回", r[hon[1]:hon[2]])
        # 指標ごとの年度ごとの並び：同じ字はまとめ、違う字は報告書ごとに分ける。計算しない
        hk = r[h:hon[1]]
        self.assertIn("  - 目標 37　実績 28　達成率 74.3%（報告書（令和７年度）の46ページ、報告書（令和４年度）の39ページ）\n"
                      "  - 目標 37　実績 28　達成率 75.7%（報告書（令和５年度）の39ページ）", hk)
        self.assertIn("  - 目標 8.7　実績 0.7　達成率 8.0%（報告書（令和５年度）の39ページ）", hk)
        # 入力の検収で確認が済んでいなかったシートの列（令和6年度の報告書の KPIの達成度）は、依頼者の確認で出すようになった
        # （2026-11-29 の入力の変更）
        r6 = r[hon[1]:hon[2]]
        self.assertIn("- KPIの達成度【KPIが複数の場合は、平均点】：40.3%（46〜47ページ）", r6)
        # 起票の2回の読みが違って空にした欄に、人が画像で決めた値は、ふつうに出す（令和6年度の報告書の母子手帳交付時の面談
        # 実施率。2026-11-29 の入力の変更）。2回の読みが違って空のままの欄は、2026-11-29 は無い
        r = "\n".join(self.review_pages("node:senryaku2/e001"))
        nikai = D.kotoba("施策検証シートの KPI の表 note、施策検証シートの項目の表 note に「2人の読みが違う」とある列")
        self.assertIn("- 令和5年度　目標 100%　実績 100%　達成率 100%", r)
        self.assertFalse(any(nikai in self.data["bun"][i] for i in o["review"].values()))
        # 入力の検収で確認が済んでいなかった KPI の行（令和3年度の報告書の34ページ）は、依頼者の確認で出すようになった。
        # 出さない行の数の文は、2026-11-29 は無い
        r = "\n".join(self.review_pages("node:senryaku2/e003"))
        self.assertIn("#### 指標名：コミュニティ・スクールの実施校数（34ページ）\n- 基準値【R1・2】：0 校\n"
                      "- 令和3年度　目標 2校　実績 0校　達成率 0.0%", r)
        for x in ("kensho-nashi-kpi", "kensho-nashi-bun"):
            head = D.bun(x, midashi="", n=0).split("0")[-1]
            self.assertFalse(any(head in self.data["bun"][i] for i in o["review"].values()), x)
        # 段1 で合わない列を出さないシートは、2026-11-29（入力 b900906）は無い（担当部署の欄の確認が済んだ）
        mada = D.kotoba("施策検証シートの検収の台帳 note の段1 で合わない列")
        self.assertEqual(sum("\n".join(self.review_pages(x.split("=", 1)[1])).count(mada) for x in o["review"] if "page" not in x), 0)
        # 目標2・実績1で達成率100.0% の行も、字のまま（2026-11-28 の依頼者の決定）
        r = "\n".join(self.review_pages("node:senryaku2/e017"))
        self.assertIn("目標 2　実績 1　達成率 100.0%", r)
        # まとめた見出しのシートは、2つの欄に同じ項目を出し、もとの資料ではひとまとめに書かれていることの文を添える
        # （2026-11-29 の依頼者の決定）
        r = "\n".join(self.review_pages("node:senryaku2/e010"))
        r7 = r[:r.index("## " + D.bun("kensho-hikaku-midashi"))]
        mt = D.bun("kensho-matome", midashi="実施できていないこと・困難なこと")
        koumoku = "\n- 「文化財情報発信サイトの構築を開始しましたが、"
        self.assertIn("#### 実施できていないこと（50〜51ページ）\n" + mt + koumoku, r7)
        self.assertIn("#### 実施が困難なこと（50〜51ページ）\n" + mt + koumoku, r7)
        self.assertNotIn("実施できていないこと・困難なこと（50", r7)
        self.assertNotIn(D.bun("kensho-midashi-nai"), r7)
        alls = "\n".join(self.data["bun"][i] for k, i in o["review"].items() if "page" in k or k + "&page=1" not in o["review"])
        self.assertEqual(alls.count("ひとまとめに書かれています"), 10)          # 5枚の2つの欄
        # 同じ欄に同じ字の項目は、もとの資料のとおり、どれも出し、その文を添える（2026-11-29）
        r = "\n".join(self.review_pages("node:senryaku2/e024"))
        oj = D.bun("kensho-onaji", kumi="3つめ・5つめ")
        b = r[r.index("#### 基本目標、基本的方向を踏まえて（78〜79ページ）\n" + oj):]
        b = b[:b.index("\n\n")].split("\n")[2:]
        self.assertEqual((len(b), b[2], len(set(b))), (7, b[4], 6))
        r = "\n".join(self.review_pages("node:senryaku2/e030"))
        self.assertIn(D.bun("kensho-onaji", kumi="4つめ・8つめ、5つめ・9つめ、6つめ・10つめ、7つめ・11つめ"), r)
        # 人の確認の文は、担当部署の欄の行を含めて、シートの全部の行に人の印があるシートにだけ出さない。2026-11-29
        # （入力 6720b3c）は17のシートで、e030 は5冊とも済んでいる
        self.assertNotIn(D.bun("kensho-hito"), r)
        r = self.review_pages("node:senryaku2/e039")
        r5 = [p for p in r if "施策検証結果報告書（令和５年度）（" in p and "## 日野町" in p]
        self.assertTrue(r5)
        b = r5[0][r5[0].index("施策検証結果報告書（令和５年度）（"):]
        self.assertNotIn(D.bun("kensho-hito"), b[:b.index("\n- ")])
        self.assertEqual("\n".join(r).count(D.bun("kensho-hito")), 3)
        # 令和3・4年度の報告書の④の1つめの見出しは「実施していること」
        r = "\n".join(self.review_pages("node:senryaku2/e010"))
        self.assertIn("#### 実施していること（41ページ）\n", r)
        # 見出しの字がシートに無い欄（令和6年度の報告書の88ページ）
        r = "\n".join(self.review_pages("node:senryaku2/e029"))
        self.assertIn("#### 基本目標、基本的方向を踏まえて（88〜89ページ）\n" + D.bun("kensho-midashi-nai"), r)
        # 担当部署は、欄ごとに分けて、区切りの言葉でつなぐ（2026-11-29 の依頼者の決定）。時期の字のある欄があるシートは、
        # 本編の字と比較せずに、本編の字を添える
        kugiri = D.kotoba("施策検証シートの担当部署の欄の表 n")
        r = "\n".join(self.review_pages("node:senryaku2/e038"))
        self.assertIn("- " + D.bun("kensho-tantou-ran", kugiri=kugiri, tantou="R3：住民課、R4：交通環境政策課" + kugiri + "建設計画課")
                      + "\n  - " + D.bun("kensho-tantou-honpen-jiki", tantou="交通環境政策課・建設計画課", jiki="R3：」「R4："), r)
        # 令和4〜7年度の4冊は時期の字のある欄があるので比較せず、令和3年度の報告書（住民課と建設計画課の2つの欄）は本編と違う
        self.assertEqual(r.count(D.bun("kensho-tantou-honpen-jiki", tantou="交通環境政策課・建設計画課", jiki="R3：」「R4：")), 4)
        self.assertEqual(r.count(D.bun("kensho-tantou-honpen", tantou="交通環境政策課・建設計画課") + "\n"), 1)
        r = "\n".join(self.review_pages("node:senryaku2/e037"))
        self.assertIn("- " + D.bun("kensho-tantou", tantou="R3：住民課、R4：交通環境政策課") + "\n  - "
                      + D.bun("kensho-tantou-honpen-jiki", tantou="交通環境政策課", jiki="R3：」「R4："), r)
        # 令和3年度の報告書の5つの欄は、本編の担当課と違うので、本編の字を添える
        self.assertIn("- " + D.bun("kensho-tantou-ran", kugiri=kugiri, tantou=kugiri.join(
            ["住民課", "農林課", "企画振興課", "総務課", "学校教育課"])) + "\n  - "
            + D.bun("kensho-tantou-honpen", tantou="交通環境政策課"), r)
        # 欄の順が本編の字の課の順と違っても、課の集まりが同じなら、本編の字を添えない
        r = "\n".join(self.review_pages("node:senryaku2/e003"))
        self.assertIn("- " + D.bun("kensho-tantou-ran", kugiri=kugiri, tantou="生涯学習課" + kugiri + "学校教育課"), r)
        self.assertNotIn(D.bun("kensho-tantou-honpen", tantou="生涯学習課・学校教育課"), r)
        alls = "\n".join(self.data["bun"][i] for i in o["review"].values())
        self.assertNotIn("（施策検証シート）：R3：住民課、R4：交通環境政策課・", alls)
        r = "\n".join(self.review_pages("node:senryaku2/e009"))
        self.assertIn("取り組みの方向（施策検証シート）「子育てにやさしい風土づくり」\n  - "
                      + D.bun("kensho-houkou-honpen", houkou="生涯にわたる学びと活躍の推進"), r)
        r = "\n".join(self.review_pages("node:senryaku2/e008"))
        self.assertNotIn(D.bun("kensho-tantou-honpen", tantou="図書館"), r)

    def test_kuzure(self):
        """読めない字（SCHEMA.md 7.13 の「読めない字」。2026-12-01）：応答のどの文にも無く、b17-k1 の概要版の8ページの記述は、
        続く所を印にし、補足の文を1回添える。段落1の頭の制御文字だけの並びは除く。"""
        self.assertEqual([i for i, x in enumerate(self.data["bun"]) if shogo.yomenai(x)], [])
        shirushi = D.bun("moji-kuzure")
        t = "\n".join(self.data["bun"][i] for k, i in self.data["outou"]["issue"].items()
                      if re.match(r"issue=b17-k1(&|$)", k))
        self.assertEqual(t.count(shirushi), 2)       # 印1つと、補足の文の中の1つ
        self.assertEqual(t.count(D.bun("moji-kuzure-chu", shirushi=shirushi)), 1)
        self.assertIn("- 「住民のみなさんに各世代での健康づくり", t)
        # 2026-12-02 から、8ページの「主な指標」の表は資料の表の層の表組で出し、印は表のあとの奥付の頭に残る
        self.assertIn("〔表「主な指標」。この記述の下に表で示します〕\n  " + shirushi + "令和３（2021）年３月発行", t)
        allt = "\n".join(self.data["bun"])
        self.assertEqual(allt.count(D.bun("moji-kuzure-chu", shirushi=shirushi)), 1)

    def test_repo_json(self):
        # リポジトリの JSON は、いまの表から作ったものと同じ（違えば、作り直していない）
        path = bm.OUT_PATH
        if not os.path.exists(path):
            self.skipTest("mcp/data/outou.json.gz がまだ無い")
        self.assertTrue(path.endswith(".gz"))
        self.assertEqual(bm.yomu(path), bm.dumps(self.data))

    def test_asshuku(self):
        # 圧縮は、同じ字なら同じバイト（gzip の頭の時刻 0、ファイルの名前なし）。展開すると元の字に戻る
        s = '{"bun": ["応答の文"]}\n'
        b = bm.asshuku(s)
        self.assertEqual(b, bm.asshuku(s))
        self.assertEqual(b[4:8], b"\x00\x00\x00\x00")   # 頭の時刻
        self.assertEqual(b[3] & 0x08, 0)                    # ファイルの名前が無い
        with tempfile.TemporaryDirectory() as d:
            gz, js = os.path.join(d, "o.json.gz"), os.path.join(d, "o.json")
            self.assertEqual(bm.kaku(gz, s), len(b))
            bm.kaku(js, s)
            with open(gz, "rb") as f:
                self.assertEqual(f.read(), b)
            self.assertEqual(bm.yomu(gz), s)
            self.assertEqual(bm.yomu(js), s)


if __name__ == "__main__":
    unittest.main()
