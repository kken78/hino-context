"""tools/kisai.py のテスト（SCHEMA.md 7.13）。"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import inputs  # noqa: E402
import jiko  # noqa: E402
import kisai as ks  # noqa: E402

P = "doc:jinji-ikusei-hoshin/3"


def gyo(yomite, point, hani, mayoi="", kouho="", shiryo=P, hyo="", theme="b33"):
    return dict(shiryo=shiryo, hani=hani, point=point, kouho=kouho, mayoi=mayoi, riyu="", yomite=yomite, gyo=2, hyo=hyo,
                theme=theme, ki=0)


def taba1(shiryo=P, danraku=8, hyo=0, theme="b33"):
    """束1つの並び（tools/kisai.py の read_taba の形）。"""
    return [dict(theme=theme, ki="t", pages=[dict(shiryo=shiryo, danraku=danraku, sha256="", hyo=hyo)],
                 files={}, keikaku=False)]


class TestDanraku(unittest.TestCase):
    def test_kugiri(self):
        # 印刷のページ番号を除く。見出しの行は1つの段落。括弧の中の「。」では区切らない。行は空白を入れずにつなぐ
        page = ("1\nⅠ．人材育成基本方針について\n１．背景\n本町では、\n平成１１年に方針（以\n下、\n「基本方針」という。\n"
                "）を策定し、取り組んできました。\nしかし、環境は大きく変化して\nいます。\n")
        self.assertEqual(ks.danraku(page), [
            "Ⅰ．人材育成基本方針について", "１．背景",
            "本町では、平成１１年に方針（以下、「基本方針」という。）を策定し、取り組んできました。",
            "しかし、環境は大きく変化しています。"])

    def test_midashi_kakko(self):
        # 始まりの印で始まり、括弧が2行にまたがる見出しは、括弧が閉じるまで1つの段落
        page = "○プロ意識を持った職員\n《町民に信頼される実務\n能力を持った職員》\n高度化する課題に対応します。\n"
        self.assertEqual(ks.danraku(page), ["○プロ意識を持った職員", "《町民に信頼される実務能力を持った職員》",
                                            "高度化する課題に対応します。"])

    def test_sogo6(self):
        plan = dict(tabs=[dict(blocks=[
            dict(type="programs", source="honpen-05 p.24", groups=[dict(subgroups=[dict(
                items=[dict(no="(1)", name="適切な行政運営", desc="文1。\n主な取組:a／b")],
                intro=[dict(h="関連する個別計画", b="日野町人材育成基本方針")])])]),
            dict(type="table", source="honpen-05 p.24"),
            dict(type="narrative", source="honpen-05 p.2-3", text="使わない")])])
        self.assertEqual(ks.sogo6_danraku(plan, "honpen-05", 24),
                         ["(1) 適切な行政運営", "文1。", "主な取組:a／b", "関連する個別計画", "日野町人材育成基本方針"])


class TestParts(unittest.TestCase):
    def test_hani(self):
        self.assertEqual(ks.bangou("3-5,8"), [3, 4, 5, 8])
        self.assertEqual(ks.matomeru({8, 3, 4, 5}), "3-5,8")
        self.assertEqual(ks.hanchi("3-5,8"), [(3, 5), (8, 8)])
        with self.assertRaises(ks.KisaiError):
            ks.bangou("5-3")
        with self.assertRaises(ks.KisaiError):
            ks.bangou("3 - 5")

    def test_bunsho_of(self):
        ids = {"pt:kaigo9/honpen", "plan:koutsu"}
        self.assertEqual(ks.bunsho_of("doc:jinji-ikusei-hoshin/14", ids), "doc:jinji-ikusei-hoshin")
        self.assertEqual(ks.bunsho_of("pt:sogo6/honpen-05/24", ids), "plan:sogo6")
        self.assertEqual(ks.bunsho_of("pt:kaigo9/honpen/40", ids), "pt:kaigo9/honpen")
        # 資料の一覧の表に、ファイルの行が無く計画の行がある計画は、計画の行（SCHEMA.md 7.1。2026-11-28）
        self.assertEqual(ks.bunsho_of("pt:koutsu/honpen/46", ids), "plan:koutsu")
        self.assertEqual(ks.bunsho_of("pt:bunkazai/hino-bunkazaikeikaku_ppt/3", ids), "pt:bunkazai/hino-bunkazaikeikaku_ppt")
        self.assertIsNone(ks.bunsho_of("doc:x", ids))

    def test_theme(self):
        # 計画の読み取りの分野の番号と、読んだテーマ（4つのテーマの中心の分野は、テーマ）
        self.assertEqual([ks.theme_of_bunya(b) for b in ("01", "18", "25", "30", "32", "33")],
                         ["hoiku", "kaigo", "b25", "chiiki", "kokyo", "b33"])
        self.assertEqual([ks.bunya_of_theme(t) for t in ("hoiku", "b09", "b25", "kokyo", "b33")], ["①", "⑨", "㉕", "㉜", "㉝"])

    def test_wariate(self):
        taba = [dict(theme="b20", ki="20-1", pages=[dict(shiryo="pt:kankyo/honpen/3"), dict(shiryo="pt:bunbetsu/honpen/2")],
                     files={}, keikaku=True)]
        rows = [dict(plan="kankyo", bunya="⑳", riyu="作業者の案")]
        # bunbetsu は関連する個別計画に結び付いているので、割り当ての表に無くてよい
        self.assertEqual(ks.check_wariate(rows, taba, {"⑳": {"bunbetsu"}}), [])
        # 割り当ての表にも関連する個別計画にも無い計画、読んでいない組、関連する個別計画にある組は、止まる
        self.assertEqual(len(ks.check_wariate([], taba, {})), 2)
        self.assertEqual(len(ks.check_wariate(rows + [dict(plan="midori", bunya="⑳", riyu="x")], taba, {"⑳": {"bunbetsu"}})), 1)
        self.assertEqual(len(ks.check_wariate(rows, taba, {"⑳": {"bunbetsu", "kankyo"}})), 1)
        # 総合計画を分野のテーマで読んだ組は、割り当ての表に要らない（2026-12-13）
        t2 = [dict(theme="kokyo", ki="32-6", pages=[dict(shiryo="pt:sogo6/honpen-05/22")], files={}, keikaku=True)]
        self.assertEqual(ks.check_wariate([], t2, {}), [])
        # 準備の表で読む組（まだ取り込んでいない組）の行は、読んだ束が無くてもよい（2026-12-13）
        yh = [dict(plan="youho", bunya="①", riyu="依頼者の決定")]
        self.assertEqual(len(ks.check_wariate(rows + yh, taba, {"⑳": {"bunbetsu"}})), 1)
        self.assertEqual(ks.check_wariate(rows + yh, taba, {"⑳": {"bunbetsu"}}, {("youho", "①")}), [])
        self.assertEqual(len(ks.check_wariate(rows + yh, taba, {"⑳": {"bunbetsu"}}, {("youho", "②")})), 1)

    def test_kakunin(self):
        # 総合計画の段落は、字を確認した記録が無い間は出さない
        self.assertTrue(ks.kakunin_ari("doc:jinji-ikusei-hoshin/14"))
        self.assertFalse(ks.kakunin_ari("pt:sogo6/honpen-05/24"))
        self.assertTrue(ks.kakunin_ari("pt:youho/honpen/3"))
        # 書き写しの段落のページは、見分けの文を添えて出す（SCHEMA.md 7.13。依頼者の決定 2026-12-13）
        self.assertTrue(ks.KAKI_DASU)
        self.assertTrue(ks.kaki_page("pt:sogo6/honpen-03/8"))
        self.assertTrue(ks.kaki_page("pt:toshimaster/honpen-02/3"))
        self.assertFalse(ks.kaki_page("pt:sogo6/honpen-05/24"))   # 行政運営の読み取りで sogo6.json の字の段落を読んだページ
        self.assertFalse(ks.kaki_page("pt:youho/honpen/3"))
        self.assertTrue(ks.kakunin_ari("pt:sogo6/honpen-03/8"))
        self.assertTrue(ks.kakunin_ari("pt:toshimaster/honpen-02/3"))

    def test_make_rows(self):
        jiko_rows = [dict(id="b33-07", theme="b33", name="職員研修とOJT"), dict(id="b33-09", theme="b33", name="人事評価")]
        taba = taba1()
        yomi = [gyo("a", "職員研修とOJT", "3-5"), gyo("b", "職員研修とOJT", "4-6", mayoi="1"),
                gyo("a", "人事評価", "2"), gyo("b", "", "1", kouho="候補")]
        rows = ks.make_rows(yomi, taba, jiko_rows, ["doc:jinji-ikusei-hoshin"])
        self.assertEqual([(r["jiko"], r["hani"], r["yomi"], r["chu"]) for r in rows], [
            ("b33-07", "4-5", "一致", "迷いの印：読み手 b"),
            ("b33-07", "3", "1回だけ", "読み手 a だけが付けた。迷いの印：読み手 b"),
            ("b33-07", "6", "1回だけ", "読み手 b だけが付けた。迷いの印：読み手 b"),
            ("b33-09", "2", "1回だけ", "読み手 a だけが付けた")])
        self.assertEqual(ks.kouho(yomi), {("b33", "候補"): [("b", P, "1", "", "")]})

    def test_kasanari(self):
        # 同じ読み手・ページ・論点の行が2つ以上あるときは、段落の番号を合わせた1行と同じ（SCHEMA.md 7.13。2026-12-13）
        jiko_rows = [dict(id="b33-07", theme="b33", name="職員研修とOJT")]
        taba = taba1()
        wakete = [gyo("a", "職員研修とOJT", "3"), gyo("a", "職員研修とOJT", "5", mayoi="1"), gyo("b", "職員研修とOJT", "3-5")]
        hitotsu = [gyo("a", "職員研修とOJT", "3,5", mayoi="1"), gyo("b", "職員研修とOJT", "3-5")]
        self.assertEqual(ks.check_yomi(wakete, taba, {"職員研修とOJT"}), [])
        self.assertEqual(ks.make_rows(wakete, taba, jiko_rows, []), ks.make_rows(hitotsu, taba, jiko_rows, []))

    def test_hyo(self):
        # 指標の表の段落：その段落を付けた読み手の行が、どれも hyo が 1 の段落だけを、hyo が 1 の行に分ける（SCHEMA.md 7.13）
        jiko_rows = [dict(id="b25-04", theme="b25", name="公共交通の利用者数の目標")]
        Q = "pt:koutsu/honpen/46"
        yomi = [gyo("a", "公共交通の利用者数の目標", "2-5", shiryo=Q, hyo="1", theme="b25"),
                gyo("b", "公共交通の利用者数の目標", "1-3", shiryo=Q, theme="b25")]
        rows = ks.make_rows(yomi, taba1(Q, 40, 2, "b25"), jiko_rows, [])
        self.assertEqual(len(rows), 3)
        d = {(r["hani"], r["yomi"]): r["hyo"] for r in rows}
        self.assertEqual(d[("2-3", "一致")], "")          # 読み手 b が表でない行で付けた
        self.assertEqual(d[("4-5", "1回だけ")], "1")      # 読み手 a の表の行だけ
        self.assertEqual(d[("1", "1回だけ")], "")

    def test_kouho(self):
        # 候補の段落は、資料の段落の候補の名前と扱いの対応の表の入れる先の事項の段落として、point の行と合わせる（SCHEMA.md 7.13）
        jiko_rows = [dict(id="b33-07", theme="b33", name="職員研修とOJT"), dict(id="b33-72", theme="b33", name="対話の場の設定")]
        taba = taba1()
        kr = [dict(theme="b33", namae="対話の場の設定", atsukai="事項に入れる", saki="b33-72", chu=""),
              dict(theme="b33", namae="対話の場", atsukai="事項に入れる", saki="b33-72", chu="")]
        yomi = [gyo("a", "", "3-4", kouho="対話の場の設定", mayoi="1"), gyo("b", "", "4", kouho="対話の場"),
                gyo("b", "職員研修とOJT", "1")]
        self.assertEqual(ks.check_kouho(kr, yomi, {"b33-07", "b33-72"}), [])
        rows = ks.make_rows(yomi, taba, jiko_rows, ["doc:jinji-ikusei-hoshin"], kr)
        self.assertEqual([(r["jiko"], r["hani"], r["yomi"], r["chu"]) for r in rows], [
            ("b33-07", "1", "1回だけ", "読み手 b だけが付けた"),
            ("b33-72", "4", "一致", "候補の名前から入れた段落がある：読み手 a、b"),
            ("b33-72", "3", "1回だけ", "読み手 a だけが付けた。候補の名前から入れた段落がある：読み手 a")])
        # 表に無い候補の名前、読み取りの結果に無い名前、事項の表に無い入れる先は、止まる
        bad = ks.check_kouho(kr[:1] + [dict(theme="b33", namae="無い名前", atsukai="事項に入れる", saki="b33-99", chu="")],
                             yomi, {"b33-07", "b33-72"})
        self.assertEqual(len(bad), 3)

    def test_kouho_jiko_nashi(self):
        # 「事項にしない」の候補の段落は、どの事項の段落にもしない。saki は空（SCHEMA.md 7.13。2026-12-13）
        jiko_rows = [dict(id="b33-07", theme="b33", name="職員研修とOJT")]
        kr = [dict(theme="b33", namae="進行管理", atsukai="事項にしない", saki="", chu="")]
        yomi = [gyo("a", "", "3-4", kouho="進行管理"), gyo("b", "職員研修とOJT", "3")]
        self.assertEqual(ks.check_kouho(kr, yomi, {"b33-07"}), [])
        rows = ks.make_rows(yomi, taba1(), jiko_rows, ["doc:jinji-ikusei-hoshin"], kr)
        self.assertEqual([(r["jiko"], r["hani"], r["yomi"]) for r in rows], [("b33-07", "3", "1回だけ")])
        bad = ks.check_kouho([dict(kr[0], saki="b33-07")], yomi, {"b33-07"})
        self.assertEqual(len(bad), 1)
        bad = ks.check_kouho([dict(kr[0], atsukai="出さない")], yomi, {"b33-07"})
        self.assertEqual(len(bad), 1)

    def test_check_yomi(self):
        taba = taba1()
        bad = ks.check_yomi([gyo("a", "職員研修とOJT", "3-9"), gyo("a", "無い論点", "1"),
                             gyo("a", "職員研修とOJT", "1", kouho="候補"), gyo("b", "x", "1", shiryo="doc:y/1")],
                            taba, {"職員研修とOJT"})
        self.assertEqual(len(bad), 4)


class TestReal(unittest.TestCase):
    """リポジトリの表と、lock の版の入力で確認する。"""

    def test_taba_to_hyo(self):
        inp = inputs.Inputs()
        taba = ks.read_taba()
        self.assertEqual(ks.check_taba(inp, taba), [])
        jiko_rows = jiko.read()
        themes = {t["theme"] for t in taba}
        names = {th: {r["name"] for r in jiko.of_theme(jiko_rows, th)} for th in themes}
        yomi = ks.read_yomi(taba)
        self.assertEqual(ks.check_yomi(yomi, taba, names), [])
        brows = ks.bunsho_rows()
        bunsho = [r["bunsho"] for r in brows]
        kr = ks.read_kouho()
        self.assertEqual(ks.check_kouho(kr, yomi, {th: {r["id"] for r in jiko.of_theme(jiko_rows, th)} for th in themes}), [])
        self.assertEqual(ks.check_wariate(ks.read_wariate(), taba, ks.kanren_plans(inp, brows), ks.junbi_kumi()), [])
        rows = ks.make_rows(yomi, taba, jiko_rows, bunsho, kr)
        with open(ks.PATH, encoding="utf-8") as f:
            self.assertEqual(ks.dumps(rows), f.read())
        # 出す記述の字は、もとの資料の文字と照合して合う（§3。ページ番号の除去はしない）。行政運営の読み取りで sogo6.json の
        # 字の段落を読んだ総合計画のページの行は出さない。書き写しの段落で読んだページの行は、印 kaki を付けて出す（2026-12-13）
        out, dasanai = ks.kijutsu(inp, rows, ks.bunsho_hiduke(), ks.wariate_set())
        self.assertEqual(dasanai, sum(r["shiryo"] in ks.kyu_pages() for r in rows))
        self.assertTrue(any(ks.kaki_page(x["source"]) for x in out))
        self.assertTrue(all(x["kaki"] == ks.kaki_page(x["source"]) for x in out))
        import shogo
        res = shogo.check_quotes(inp, [dict(where="", source=x["source"], quote=x["quote"]) for x in out], page_bango=False)
        self.assertEqual(res.mismatched, [])
        # 2026-12-13 の数（2026-11-28 は 5176。計画の読み取りの続きの40束を取り込んだ。書き写しの段落の行 1125 を含む）
        self.assertEqual((len(rows), sum(r["hyo"] == "1" for r in rows)), (6483, 146))

    def test_kaki_shogo(self):
        # 書き写しの一致した行は、引用の照合の相手になる（SCHEMA.md §3。2026-12-13）。OCR の下書きにだけある字は合わない
        import shogo
        inp = inputs.Inputs()
        ok = shogo.check_quotes(inp, [dict(where="", source="pt:sogo6/honpen-03/8", quote="●読書活動の推進"),
                                      dict(where="", source="pt:toshimaster/honpen-02/3",
                                           quote="本計画の目標年次は、令和4年度から令和13年度までの10か年の計画とします。")],
                                page_bango=False)
        self.assertEqual((ok.matched, ok.mismatched), (2, []))
        ng = shogo.check_quotes(inp, [dict(where="", source="pt:sogo6/honpen-03/8", quote="無い字の並びです")], page_bango=False)
        self.assertEqual(len(ng.mismatched), 1)
        self.assertIsNone(shogo.kaki_text("youho", "honpen", 3))
        self.assertIsNone(shogo.kaki_text("sogo6", "honpen-03", 999))

    def test_kaki_kara(self):
        # 書き写しの一致した行が無いページは段落の無いページ（空）、書き写しの無いページは None（2026-12-13）
        inp = inputs.Inputs()
        self.assertEqual(ks.page_danraku(inp, "pt:toshimaster/honpen-01/3"), [])
        self.assertIsNone(ks.page_danraku(inp, "pt:toshimaster/honpen-01/999"))

    def test_kuzure(self):
        # 日野町健康づくり・食育計画（第4期）概要版の8ページ（SCHEMA.md 7.13 の「読めない字」。2026-12-01）。段落1の頭の
        # 制御文字3つは除き、段落10の中の読めない字の続く所は1つの印にする。読める字と段落の数は変わらない
        import shogo
        inp = inputs.Inputs()
        ps = ks.page_danraku(inp, "pt:kenko-shokuiku4/gaiyo/8")
        self.assertEqual(len(ps), 10)
        q = "\n".join(ps)
        self.assertEqual(len(shogo.YOMENAI.findall(q)), 68)
        parts, n = shogo.kuzure(q)
        self.assertEqual(n, 1)
        ji = shogo.kuzure_ji(parts, "＊")
        self.assertEqual(shogo.yomenai(ji), [])
        self.assertTrue(ji.startswith("住民のみなさんに各世代での"))
        self.assertIn("乳 16.6％＊令和３（2021）年３月発行", ji)
        self.assertEqual(len(ji.split("\n")), 10)
        self.assertTrue(shogo.junban_ni_aru(parts, ps))

    def test_shihyo(self):
        # 地域公共交通計画の46ページ（印刷の42ページ）の指標の表。数値は JSON の数の字のまま
        inp = inputs.Inputs()
        hs = ks.shihyo_of(inp, "pt:koutsu/honpen/46")
        self.assertEqual([h["type"] for h in hs], ["kpi_grid", "targets"])
        kpi = {it["label"]: it for it in hs[0]["items"]}
        self.assertEqual(kpi["地域公共交通空白地率"]["value"], "3.0")
        self.assertTrue(kpi["地域公共交通空白地率"]["kakunin"])
        t = hs[1]["items"][0]
        self.assertEqual((t["label"], t["base"], t["target"], t["unit"]), ("近江鉄道線日野駅の利用者数", "312948", "328000", "人/年"))
        self.assertEqual(ks.shihyo_of(inp, "pt:koutsu/honpen/45"), [])
        self.assertEqual(ks.shihyo_of(inp, "doc:jinji-ikusei-hoshin/3"), [])


if __name__ == "__main__":
    unittest.main()
