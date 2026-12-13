"""論点ノートの試作のページを作るツール：作る前の検査と、止まる条件。"""
import datetime
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import build_note as bn  # noqa: E402
import inputs  # noqa: E402
import ronten  # noqa: E402
from test_shogo import FakeInputs  # noqa: E402

TODAY = datetime.date(2026, 11, 18)
Q = "0000008211_20241213_0154"
A1 = "0000008211_20241213_0156"
P = "新こども園の面積"


def fake_ronten():
    return {
        ronten.THEMES: [
            dict(theme="hoiku", kind="事柄", value=P, source="", views="", reviewer="", date="", note=""),
            dict(theme="hoiku", kind="問い", value=f"iq:{Q}",
                 source="令和6年第7回（12月）定例会会議録 2024-12-13 5番 柚木記久雄 問1「認定こども園等」",
                 views="", reviewer="", date="", note="")],
        ronten.KOTOGARA: [
            dict(point=P, source=f"sp:{A1}", source_date="2024-12-13", quote="2,800平方メートル", value="",
                 kind="いまのこと", status="confirmed"),
            dict(point=P, source="doc:koho-1/2", source_date="2025-08", quote="約3,200㎡と同程度", value="3,200",
                 kind="済んだこと", status="confirmed"),
            dict(point=P, source="doc:koho-1/2", source_date="2025-08", quote="未確認の行", value="",
                 kind="予定", status="candidate")],
        ronten.KATEI: [dict(theme="hoiku", step="1", name="基本構想の策定", **{"from": "2025-08"}, to="2025-08",
                            sources="doc:koho-1/1", quote="令和7年8月", status="confirmed")],
        ronten.TAIO: [dict(question=f"iq:{Q}", point=P, hani=f"sp:{A1}/1-2", status="confirmed"),
                      dict(question=f"iq:{Q}", point=P, hani=f"sp:{A1}/9", status="candidate")],
    }


def fake_inputs(ron=None):
    return FakeInputs(
        statements={A1: ("森弘一郎", "面積については、\n2,800平方メートルを想定しております。"), Q: ("柚木記久雄", "問い")},
        docs={"koho-1": {"id": "koho-1", "title": "基本構想", "url": "https://example.jp/k.pdf",
                         "archive_url": "https://web.archive.org/web/1id_/https://example.jp/k.pdf"}},
        doc_texts={("koho-1", "text"): "令和7年8月\f園舎は約3,200㎡と同程度"},
        ronten=ron or fake_ronten())


def teigi(setsumei="新こども園の園舎や敷地の面積"):
    return dict(theme="幼児教育・保育施設の再編", setsumei="町立の園の再編",
                topics=[(P, "menseki", "面積", setsumei)], junbi=["待機児童数"], words=["今後"], units=[])


def kinds(stop):
    return {k for k, _ in stop.problems}


class TestFake(unittest.TestCase):
    def setUp(self):
        self.kotoba = bn.read_kotoba()

    def build(self, inp, t=None):
        return bn.build(inp, t or teigi(), "hoiku", self.kotoba, TODAY)

    def test_ok(self):
        page, info = self.build(fake_inputs())
        self.assertEqual(info["counts"], [(P, 2, 1)])           # candidate の行は使わない
        self.assertEqual(info["questions"], 1)
        self.assertEqual((info["quotes"].total, info["quotes"].matched), (3, 3))
        self.assertEqual((info["paras"].total, info["paras"].matched), (2, 2))
        self.assertNotIn(bn.A, page)
        self.assertNotIn(bn.B, page)
        self.assertIn("https://web.archive.org/web/1id_/https://example.jp/k.pdf#page=2", page)
        self.assertIn(f"#sid={A1}&amp;p=2", page)
        self.assertIn("数値：3,200（資料に単位の記述なし）", page)

    def test_stop_quote_changed(self):
        ron = fake_ronten()
        ron[ronten.KOTOGARA][0]["quote"] = "2,900平方メートル"     # 1字変える
        with self.assertRaises(bn.Stop) as c:
            self.build(fake_inputs(ron))
        self.assertEqual(kinds(c.exception), {"(a) 引用がもとの資料に無い"})
        self.assertEqual(len(c.exception.problems), 1)

    def test_stop_katei_quote_changed(self):
        ron = fake_ronten()
        ron[ronten.KATEI][0]["quote"] = "令和7年9月"
        with self.assertRaises(bn.Stop) as c:
            self.build(fake_inputs(ron))
        self.assertEqual(kinds(c.exception), {"(a) 引用がもとの資料に無い"})

    def test_stop_paragraph_missing(self):
        ron = fake_ronten()
        ron[ronten.TAIO][0]["hani"] = f"sp:{A1}/2-3"
        with self.assertRaises(bn.Stop) as c:
            self.build(fake_inputs(ron))
        self.assertEqual(kinds(c.exception), {"(a) 引用がもとの資料に無い"})

    def test_stop_source_removed(self):
        for led, col in ((ronten.KOTOGARA, "source"), (ronten.KATEI, "sources"), (ronten.TAIO, "hani")):
            ron = fake_ronten()
            ron[led][0][col] = ""
            with self.assertRaises(bn.Stop, msg=led) as c:
                self.build(fake_inputs(ron))
            self.assertIn("(b) 出典の無い記述", kinds(c.exception), led)

    def test_stop_source_unknown(self):
        ron = fake_ronten()
        ron[ronten.KOTOGARA][1]["source"] = "doc:nai/2"
        with self.assertRaises(bn.Stop) as c:
            self.build(fake_inputs(ron))
        self.assertIn("(b) 出典の無い記述", kinds(c.exception))

    def test_stop_word(self):
        with self.assertRaises(bn.Stop) as c:
            self.build(fake_inputs(), teigi("新こども園の面積の記載"))
        self.assertEqual(kinds(c.exception), {"(c) 使わない言葉"})

    def test_word_in_quote_is_allowed(self):
        ron = fake_ronten()
        inp = fake_inputs(ron)
        inp._st[A1] = ("森弘一郎", "面積については、\n2,800平方メートルという値を想定しております。")
        ron[ronten.KOTOGARA][0]["quote"] = "2,800平方メートルという値"
        page, _ = self.build(inp)
        self.assertIn("という値", page)

    def test_topic_from_taio(self):
        # テーマの定義の事柄に無くても、そのテーマの問いとの確定済みの対応の記録がある名前は、論点にできる（SCHEMA.md §8）
        ron = fake_ronten()
        ron[ronten.THEMES] = [r for r in ron[ronten.THEMES] if r["kind"] != "事柄"]
        page, info = self.build(fake_inputs(ron))
        self.assertEqual(info["counts"], [(P, 2, 1)])
        # 対応の記録が案（candidate）だけなら、論点にできない
        ron[ronten.TAIO] = [dict(r, status="candidate") for r in ron[ronten.TAIO]]
        with self.assertRaises(bn.Stop) as c:
            self.build(fake_inputs(ron))
        self.assertEqual(kinds(c.exception), {"定義"})

    def test_no_junbi(self):
        # 準備中の行が無いテーマは、準備中の論点の文を出さない
        t = teigi()
        t["junbi"] = []
        page, _ = self.build(fake_inputs(), t)
        self.assertNotIn("準備中の論点", page)
        self.assertIn("準備中の論点：待機児童数", self.build(fake_inputs())[0])

    def test_topic_not_defined(self):
        t = teigi()
        t["topics"] = [("無い論点", "nai", "無い", "無い論点の説明")]
        with self.assertRaises(bn.Stop) as c:
            self.build(fake_inputs(), t)
        self.assertEqual(kinds(c.exception), {"定義"})


class TestYosanHyoji(unittest.TestCase):
    """予算の事業の表示の決まり（docs/design.md 4節の issue の13。2026-11-30）。"""

    def test_keta(self):
        # 数字だけの字に桁区切り。頭の「-」も。ほかの字は入力の字のまま
        self.assertEqual(bn.keta("121401"), "121,401")
        self.assertEqual(bn.keta("-40390"), "△40,390")      # 減額は、もとの資料の字の「△」（2026-11-30）
        self.assertEqual(bn.keta("500"), "500")
        self.assertEqual(bn.keta("1,000"), "1,000")
        self.assertEqual(bn.keta("約100"), "約100")
        self.assertEqual(bn.keta("0123"), "0123")

    def test_dan(self):
        # 「【…】」だけは小見出し、「数字.」「数字．」は見出し、①・（数字）は前に見出しがあるときだけ下げる
        lines = ["・前に見出しが無い行", "【主な事業】", "1.見出し", "①下げる", "・下げる", "（2）下げる", "【新規】字が続く行",
                 "7．全角の点", "ふつうの行"]
        self.assertEqual(bn.uchiwake_dan(lines), ["", "ko", "midashi", "sageru", "sageru", "sageru", "", "midashi", ""])
        self.assertFalse(bn.tatamu(["midashi"] * 6))
        self.assertTrue(bn.tatamu(["ko", "midashi", "sageru", "sageru", "sageru", "sageru", "sageru"]))
        self.assertFalse(bn.tatamu([""] * 7))

    def test_uchiwake_html(self):
        D = bs_design()
        uchi = [("ko", "【主な事業】", False), ("midashi", "1.見出し", False)] + [("sageru", f"①行{i}", i == 2) for i in range(5)]
        h = bn.uchiwake_html(D, uchi)
        self.assertIn(D.bun("yosan-uchiwake-zenbu", n=7), h)
        # たたんだときも、色のある行は、字下げのまま出す（2026-11-30）
        self.assertIn("<ul class='uchi mi'><li class='u-ko'>【主な事業】</li><li class='u-midashi'>1.見出し</li>"
                      "<li class='u-sageru iro'>①行2</li></ul>", h)
        self.assertEqual(h.count("class='u-sageru iro'"), 2)       # 全部の行と、たたんだときの行の両方
        self.assertIn(D.bun("yosan-iro"), h)
        # 6行までは、たたまず、色の無い内訳には色の文を出さない
        h = bn.uchiwake_html(D, uchi[:6])
        self.assertNotIn("<details", h)
        h = bn.uchiwake_html(D, [(d, t, False) for d, t, _ in uchi])
        self.assertNotIn(D.bun("yosan-iro"), h)


class TestTeigi(unittest.TestCase):
    def write(self, text):
        f = tempfile.NamedTemporaryFile("w", suffix=".tsv", delete=False, encoding="utf-8")
        f.write(text)
        f.close()
        self.addCleanup(os.unlink, f.name)
        return f.name

    def test_read(self):
        head = "kind\tkey\tname\tshort\tsetsumei\n"
        t = bn.read_teigi(self.write(head + "テーマ\thoiku\t名前\t\t説明\n論点\ta\t論点A\tA\tAの説明\n準備中\t\t次\t\t\n"
                                     "単位\tdoc:yosan-\t千円\t\t\n抜き出さない資料の区分\t\tshingi\t\t\n"), "hoiku")
        self.assertEqual(t["topics"], [("論点A", "a", "A", "Aの説明")])
        self.assertEqual(t["units"], [("doc:yosan-", "千円")])
        self.assertEqual(t["dasanai_shurui"], ["shingi"])
        for bad in (head + "論点\ta\t論点A\tA\tAの説明\n",                                  # テーマが無い
                    head + "テーマ\thoiku\t名前\t\t説明\n論点\ta\t論点A\t\tAの説明\n",        # short が空
                    head + "テーマ\thoiku\t名前\t\t説明\n論点\ta\t論点A\tA\tA\n種類\t\t\t\t\n",  # 知らない kind
                    "kind\tkey\tname\n"):                                                 # 列が違う
            with self.assertRaises(inputs.InputError):
                bn.read_teigi(self.write(bad), "hoiku")

    def test_real_table(self):
        t = bn.read_teigi(os.path.join(inputs.ROOT, "teigi", "note-hoiku.tsv"), "hoiku")
        # 資料の3つ（hoiku07、hoiku09、hoiku12）と準備中の行は、事項の表にしたので除いた（2026-11-27）
        self.assertEqual([x[1] for x in t["topics"]],
                         ["hiyo", "menseki", "yochi", "teiin"] + [f"hoiku{i:02d}" for i in range(1, 12) if i not in (7, 9)])
        self.assertEqual(t["junbi"], [])
        self.assertEqual(t["dasanai_shurui"], ["shingi", "kansa"])     # 2026-12-03 の依頼者の決定
        self.assertEqual(t["dasanai_id"], ["kessan-*-ikensho"])

    def test_onaji(self):
        """抜き出しの語、抜き出さない資料の区分、抜き出さない資料、単位は、4つの表で同じ行。違えば止まる（SCHEMA.md §8。2026-12-03）。"""
        import copy
        ts = {th: bn.read_teigi(os.path.join(inputs.ROOT, "teigi", f"note-{th}.tsv"), th)
              for th in ("hoiku", "kaigo", "kokyo", "chiiki")}
        bn.onaji_kensa(ts)
        x = copy.deepcopy(ts)
        x["kokyo"]["onaji"] = [o for o in x["kokyo"]["onaji"] if o != ("抜き出さない資料の区分", "", "kansa")]
        with self.assertRaises(inputs.InputError):
            bn.onaji_kensa(x)


class TestKeikakuSoe(unittest.TestCase):
    """論点の名前に添える計画の名前（docs/design.md 4節の「論点の名前に添える計画の名前」。2026-11-30）。"""

    def test_keikaku_mei_of(self):
        tk = {"tk:p/0": dict(taikei="p", n="0", name="日野町Ｐ計画"), "tk:p/3": dict(taikei="p", n="3", name="（３）本計画の見直し"),
              "tk:q/1": dict(taikei="q", n="1", name="第１章")}
        rows = [dict(id="a", taikei="tk:p/3"), dict(id="b", taikei="nashi")]
        self.assertEqual(bn.keikaku_mei_of(None, rows, tk), {"a": "日野町Ｐ計画"})
        # 章立ての表に無い要素と、番号 0 の要素の無い体系は止まる
        for bad in ("tk:p/9", "tk:q/1"):
            with self.assertRaises(inputs.InputError):
                bn.keikaku_mei_of(None, [dict(id="c", taikei=bad)], tk)

    def test_keikaku_soe(self):
        D = bs_design()
        self.assertEqual(bn.keikaku_soe(D, {"a": "日野町Ｐ計画"}, "a"), D.bun("ronten-keikaku", keikaku=bn.S("日野町Ｐ計画")))
        self.assertEqual(bn.keikaku_soe(D, {"a": "日野町Ｐ計画"}, "b"), "")
        self.assertEqual(bn.keikaku_soe(D, {"a": "日野町Ｐ計画"}, "a").replace(bn.A, "").replace(bn.B, ""), "（日野町Ｐ計画）")


def git(cwd, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.jp", "-c", "commit.gpgsign=false",
                    *args], cwd=cwd, check=True, capture_output=True)


class TestLock(unittest.TestCase):
    """(d) lock と入力が合わない。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = self.tmp.name
        self.shas = {}
        for repo in inputs.REPOS:
            d = os.path.join(root, "ronten" if repo == inputs.RT else os.path.join("in", repo))
            os.makedirs(d)
            git(d, "init", "-q")
            with open(os.path.join(d, "a.txt"), "w") as f:
                f.write(repo)
            git(d, "add", "a.txt")
            git(d, "commit", "-q", "-m", "x")
            self.shas[repo] = subprocess.run(["git", "rev-parse", "HEAD"], cwd=d, capture_output=True,
                                             text=True).stdout.strip()
        self.env = mock.patch.dict(os.environ, {"HINO_CONTEXT_INPUTS": os.path.join(root, "in"),
                                                "HINO_CONTEXT_RONTEN": os.path.join(root, "ronten")})
        self.env.start()
        self.addCleanup(self.env.stop)

    def lock(self, **sha):
        return {r: {"sha": sha.get(r.replace("-", "_"), self.shas[r]), "files": ["a.txt"]} for r in inputs.REPOS}

    def test_match(self):
        inputs.check_heads(self.lock())
        self.assertEqual(inputs.Inputs(self.lock()).read_text(inputs.HS, "a.txt"), inputs.HS)

    def test_mismatch(self):
        with self.assertRaises(inputs.InputError) as c:
            inputs.Inputs(self.lock(hino_town_docs="0" * 40))
        self.assertIn("hino-town-docs", str(c.exception))
        self.assertIn("1 件", str(c.exception))

    def test_not_git_or_missing(self):
        d = os.path.join(self.tmp.name, "in", inputs.CD)
        subprocess.run(["rm", "-rf", os.path.join(d, ".git")], check=True)
        os.rename(os.path.join(self.tmp.name, "in", inputs.SP), os.path.join(self.tmp.name, "in", "x"))
        with self.assertRaises(inputs.InputError) as c:
            inputs.check_heads(self.lock())
        self.assertIn("2 件", str(c.exception))

    def test_lock_form(self):
        p = os.path.join(self.tmp.name, "lock.json")
        bad = self.lock()
        del bad[inputs.RT]
        with open(p, "w") as f:
            json.dump(bad, f)
        with self.assertRaises(inputs.InputError):
            inputs.load_lock(p)

    def test_path_outside_files(self):
        with self.assertRaises(inputs.InputError):
            inputs.Inputs(self.lock()).read_bytes(inputs.HS, "b.txt")

    def test_main_stops_without_writing(self):
        out = os.path.join(bn.OUT_DIR, "hoiku.html")
        before = os.path.getmtime(out) if os.path.exists(out) else None
        with mock.patch("sys.stderr"):
            self.assertEqual(bn.main(["hoiku"]), 1)     # 本物の lock と、この一時の入力は合わない
        self.assertEqual(os.path.getmtime(out) if os.path.exists(out) else None, before)


def bs_design():
    import build_suji
    return build_suji.read_design()


def real_inputs():
    try:
        return inputs.Inputs()
    except inputs.InputError:
        return None


class Wrap:
    """本物の入力の、hino-ronten の表だけを差し替える。"""

    def __init__(self, inp, change):
        self._inp, self._change = inp, change

    def __getattr__(self, name):
        return getattr(self._inp, name)

    def ronten_tsv(self, path):
        rows = [dict(r) for r in self._inp.ronten_tsv(path)]
        return self._change(path, rows) or rows


class TestReal(unittest.TestCase):
    """lock の版の入力で、試作のページ（hoiku）を作る。入力が lock と合わなければ飛ばす。"""

    @classmethod
    def setUpClass(cls):
        cls.inp = real_inputs()
        if cls.inp is None:
            raise unittest.SkipTest("lock の版の入力が無い")
        cls.teigi = bn.jiko_ni_suru(cls.inp, bn.read_teigi(os.path.join(inputs.ROOT, "teigi", "note-hoiku.tsv"), "hoiku"),
                                    "hoiku")
        # 生成AIの2回の読み取りの行（taio/shudai.tsv）を入れない形（確定済みの記録だけ。2026-11-27 までの形）
        cls.teigi0 = bn.jiko_ni_suru(cls.inp, bn.read_teigi(os.path.join(inputs.ROOT, "teigi", "note-hoiku.tsv"), "hoiku"),
                                     "hoiku", shudai=[])
        cls.kotoba = bn.read_kotoba()

    def build(self, inp, t=None):
        return bn.build(inp, t or self.teigi, "hoiku", self.kotoba, TODAY)

    def test_counts(self):
        _, info = self.build(self.inp, self.teigi0)
        # 計画の読み取り（SCHEMA.md 7.13。2026-11-28）で、町の資料の記述だけがある論点 96 が加わった（記録の数と質問は 0）
        self.assertEqual([(n, k) for _, n, k in info["counts"]][:13],
                         [(15, 5), (9, 4), (17, 4), (6, 3), (2, 0), (3, 0), (14, 0), (2, 0),
                          (25, 1), (42, 1), (0, 4), (21, 1), (2, 3)])
        self.assertEqual(len(info["counts"]), 128)       # 2026-12-13：書き写しの段落の記述を出して4増えた（その前は 124）。幼保の論点13（再編整備計画と総合計画の候補9、①の基本施策そのもの4）を足した。確定済みの記録だけの形で、ページのある論点は9増えた。前は 115。 予算の資料の事業だけがある論点 6 が加わった（2026-11-28）
        # 構造にしていない記載（SCHEMA.md 7.14。2026-11-28）を読む前は [(13, 5), (9, 4), (8, 4), (6, 3), (2, 0), (3, 0),
        # (12, 0), (2, 0), (0, 1), (0, 1), (0, 4), (0, 1), (0, 3)]
        self.assertEqual(info["questions"], 7)
        self.assertEqual(info["quotes"].mismatched, [])
        self.assertEqual(info["paras"].mismatched, [])

    def test_yosan(self):
        """予算の資料の事業（SCHEMA.md 7.16。2026-11-28）：hiyo の論点のページに、町の資料の記述のあとに出す。確定済みの記録にある
        実施計画 e008 と令和8年度の附表 b010 は出さず、その数の文を出す。種類ごとの見出しの下に、補正予算の主な内容の2つ。"""
        page, _ = self.build(self.inp)
        sec = page[page.index("<section id='hiyo'"):]
        sec = sec[:sec.index("</section>")]
        D = bn.Page(self.inp, self.teigi, {"qsrc": {}}).D
        h = sec[sec.index(f"<h2>{D.bun('mcp-midashi-issue-yosan')}</h2>"):sec.index("<h2>これまでの説明と答弁")]
        self.assertIn(D.bun("yosan-kakutei", n=2), h)
        self.assertIn(f"<h3>{bn.yosan_shurui(D, 'maru')}</h3>", h)
        # 額は桁区切りを付けて出す（表示だけ。2026-11-30）
        self.assertEqual(h.count("19,000千円"), 1)
        self.assertEqual(h.count("36,000千円"), 1)
        self.assertNotIn("3,000,000", h)
        self.assertNotIn("19000", h)
        self.assertLess(sec.index("町の資料の記述"), sec.index(D.bun("mcp-midashi-issue-yosan")))

    def test_ippan_dai(self):
        """テーマの定義に無い質問の題は、付いた段落の発言を turns か、題の発言の範囲に含む問いの題名だけ（2026-11-28）。"""
        q = "iq:0000006505_20220311_0295"
        zen = bn.qhead_parts(bn.ippan_src(self.inp, q))[1]
        self.assertEqual(zen.count("「"), 4)
        self.assertEqual(bn.qhead_parts(bn.ippan_src(self.inp, q, {"0000006505_20220311_0341"}))[1], "「幼児教育・保育のあり方」")
        # 2つの問いの turns にある発言（前の問いの最後と、次の問いの最初）は、両方の題名
        self.assertEqual(bn.qhead_parts(bn.ippan_src(self.inp, q, {"0000006505_20220311_0337"}))[1],
                         "「わたむき自動車プロジェクト」「幼児教育・保育のあり方」")
        # 答弁の発言は、題の発言の範囲で結び付ける（2026-11-28 の修正）
        self.assertEqual(bn.qhead_parts(bn.ippan_src(self.inp, q, {"0000006505_20220311_0339"}))[1], "「幼児教育・保育のあり方」")
        page, _ = self.build(self.inp)
        self.assertRegex(page, "2017年9月14日　一般質問　「待機児童問題」　[^　<]+議員</h3>")   # 質問した議員の段落がある論点。議員の氏名は見出しの最後（2026-11-29）

    def test_counts_yomi(self):
        """生成AIの2回の読み取りの行を入れると、50の論点の全部にページができ、質問は48（確定済み7と、読んだ41）。
        2026-11-28 に、候補から2つの事項（子育て施策の情報発信、園児の制服・帽子の統一）を足して50。
        2回めの読み取り（2026-11-28。35問）のあとは57の論点で、質問は66（確定済み7と、読んだ76のうち論点に付いた63から、
        確定済みの質問の4を除いた数）。"""
        _, info = self.build(self.inp)
        # 計画の読み取りの候補を論点に入れたあと（2026-11-28）は 126
        self.assertEqual(len(info["counts"]), 163)     # 2026-12-13：書き写しの段落の記述を出して2増えた（その前は 161）。幼保の論点13（再編整備計画と総合計画の候補9、①の基本施策そのもの4）を足した。ページのある論点は11増えた。前は 150。 議案への質疑の読み取りの候補から24を足した（2026-11-28）
        # 総合計画の分野の読み取り（2026-11-28）で、新こども園の整備費用と財源（hiyo）に、分野の読み取りの質問が3件加わった
        # （前は (13, 9)）
        # 構造にしていない記載（SCHEMA.md 7.14。2026-11-28）で、記述が (13, 12) → (15, 12)、(8, 9) → (17, 9)
        # 議案への質疑の読み取り（2026-11-28）で、質問が (12, 6, 9, 8) → (16, 6, 13, 9)
        self.assertEqual([(n, k) for _, n, k in info["counts"][:4]], [(15, 15), (9, 6), (17, 13), (6, 9)])   # 台帳が直った区切りの読み直しの前は (15, 16)
        # 分野の読み取りの質問が、幼保の論点（分野の読み取りの候補を入れた論点）に7件加わった（前は 66。2026-11-28）
        self.assertEqual(info["questions"], 173)     # 2026-12-13：hoiku159〜162 に付いた議案への質疑の行による（この4論点だけに付いた区切りは7）。前は 168。 議案への質疑の読み取り（2026-11-28。区切りと議案ごとに数える）の前は 73。台帳が直った区切りの読み直しの前は 169。読み直し（その2。2026-11-29）の前は 170
        self.assertEqual(info["paras"].mismatched, [])

    def test_kihon_nokori(self):
        """基本施策そのものの行には、同じ質問で、その分野で読んだ、ほかの論点の行にある段落を除いた段落だけを残す
        （SCHEMA.md 7.9。2026-11-28）。段落が残らない行は除く。ほかのテーマで読んだ行の段落は、除かない。"""
        S = "0000000001_20250310_0002"
        g = lambda j, h, th="b25", q="iq:0000000001_20250310_0001": dict(question=q, n="1", theme=th, jiko=j, hani=h,  # noqa: E731
                                                                         yomi="一致", chu="", point=j)
        rows = [g("k", f"sp:{S}/1-4"), g("x", f"sp:{S}/2-3"), g("k", f"sp:{S}/5"), g("y", f"sp:{S}/5"),
                g("z", f"sp:{S}/4", th="kokyo")]
        out = bn.kihon_nokori(rows, {"k"}, "b25")
        self.assertEqual([(r["jiko"], r["hani"]) for r in out],
                         [("k", f"sp:{S}/1,sp:{S}/4"), ("x", f"sp:{S}/2-3"), ("y", f"sp:{S}/5"), ("z", f"sp:{S}/4")])

    def test_kakutei_yusen(self):
        """同じ質問と論点に、入力の確定済みの対応の記録と、読み取りの行があるときは、確定済みの記録だけを出す
        （SCHEMA.md 7.10。2026-11-28。2回めの読み取りで、確定済みの記録がある質問も読んだため）。"""
        q = "iq:0000008397_20250310_0285"
        self.assertTrue(any(r["question"] == q and r["point"] == "新こども園の面積" for r in self.teigi["shudai"]))
        model, problems, _ = bn.collect(self.inp, self.teigi, "hoiku")
        self.assertEqual(problems, [])
        pg = bn.Page(self.inp, self.teigi, model)
        qs = [x for x in pg.ronten("新こども園の面積")["qs"] if x["question"] == q]
        self.assertEqual([x["mikakunin"] for x in qs], [False])
        ta = [r for r in model["ta"] if r["question"] == q and r["point"] == "新こども園の面積"]
        self.assertEqual(len(qs[0]["paras"]), sum(len(bn.keys.paras_of(r["hani"])) for r in ta))
        # 確定済みの記録が無い論点（既存の園の今後）には、読み取りの質問として出る
        qs = [x for x in pg.ronten("既存の園の今後")["qs"] if x["question"] == q]
        self.assertEqual([x["mikakunin"] for x in qs], [True])

    def test_s_kagi(self):
        """題名の中に「」がある題は、外側の「」の全体を資料からの文とする（2026-11-28）。"""
        a, b = bn.A, bn.B
        self.assertEqual(bn.S_kagi("「「こども誰でも通園制度」日野町の対応は」"), a + "「「こども誰でも通園制度」日野町の対応は」" + b)
        self.assertEqual(bn.S_kagi("問1「x」。「y」"), "問1" + a + "「x」" + b + "。" + a + "「y」" + b)
        self.assertEqual(bn.kotoba_problems("<p>" + bn.S_kagi("「「x」日野町の対応は」") + "</p>", [("対応", "文")], []), [])

    def test_yomi_shirushi(self):
        """読み取りの質問には、未確認の印と、段落ごとに一致か1回だけかを出す。確定済みの質問には、人が確認した印。"""
        D = bs_design()
        page, _ = self.build(self.inp)
        sec = page[page.index("<section id='teiin'"):]
        sec = sec[:sec.index("</section>")]
        # 2回めの読み取り（2026-11-28）で、2025年9月12日の質問が足された。確定済みの3件の質問にも読み取りの行があるが、
        # 確定済みの記録だけを出す（SCHEMA.md 7.10）
        # 議案への質疑の読み取り（2026-11-28）で、2024年3月7日の議第29号の質疑が足された
        self.assertEqual(sec.count(f"<p class='m'>{D.kotoba('質問と事項の対応の表 question')}</p>"), 6)
        self.assertEqual(sec.count(f"<p class='m'>{D.bun('shitsumon-kakutei')}</p>"), 3)
        n1 = sec.count(f"（{D.kotoba('質問と事項の対応の表 yomi が「一致」')}）")
        n2 = sec.count(f"（{D.kotoba('質問と事項の対応の表 yomi が「1回だけ」')}）")
        self.assertEqual(n1 + n2, 3 + 3 + 10 + 7 + 2 + 2)
        self.assertRegex(sec, "2024年3月7日　議案への質疑　議第29号 令和６年度日野町一般会計予算　[^　<]+議員</h3>")
        self.assertIn(D.bun("keisai-yomi", short="定員"), sec)
        self.assertIn(D.bun("yomi-setsumei", short="定員"), sec)
        # 一般質問の題は、付いた段落が範囲に入る台帳の題名だけ（段落の単位。SCHEMA.md 7.10。2026-11-28）。
        # 2017年9月14日の質問は、前は、次の題の start の発言の全体が前の題にも入って「松尾公園テニスコート」も出ていた
        self.assertNotIn("「松尾公園テニスコート」「待機児童問題」", page)
        self.assertIn("2017年9月14日　一般質問　「待機児童問題」　", page)

    def test_jiko(self):
        """事項の表から作る論点の一覧（SCHEMA.md 7.9）：記録のある13の論点にページを作り、記録の無い24は、一覧に名前と
        種類と、まだ入れていないことの文を出す。資料の3つ（提言、計画（案）、基本構想）は論点にしない。
        生成AIの2回の読み取りの行を入れると、全部に記録がある（2026-11-28。候補から11を足して48。さらに2を足して50。
        2回めの読み取りの候補から7を足して57）。"""
        # 計画の読み取りの候補を論点に入れたあと（2026-11-28）は 126。生成AIの2回の読み取りの行を入れない形でも、計画の記述が
        # ある論点は記録がある（13 → 109）。予算の資料の事業（SCHEMA.md 7.16。2026-11-28）が付いた論点も記録がある（109 → 115）
        # 議案への質疑の読み取りの候補から24を足して 150（2026-11-28）
        self.assertEqual(sum(r["aru"] for r in self.teigi["jiko"]), 163)   # 2026-12-13：書き写しの段落の記述を出して2増えた（その前は 161）。幼保の論点13（再編整備計画と総合計画の候補9、①の基本施策そのもの4）を足した。前は 150
        T = self.teigi0
        self.assertEqual(len(T["jiko"]), 163)   # 2026-12-13：幼保の論点13（再編整備計画と総合計画の候補9、①の基本施策そのもの4）を足した。前は 150
        self.assertEqual(sum(r["aru"] for r in T["jiko"]), 128)   # 2026-12-13：書き写しの段落の記述を出して4増えた（その前は 124）。幼保の論点13（再編整備計画と総合計画の候補9、①の基本施策そのもの4）を足した。前は 115
        for P in ("子育て環境の未来に向けての提言", "日野町幼児教育保育施設再編整備計画（案）", "日野町認定こども園整備基本構想"):
            self.assertNotIn(P, [x[0] for x in T["topics"]])
        page, _ = self.build(self.inp, T)
        top = page[page.index("<section id='top'"):page.index("</section>")]
        # 議案への質疑の読み取りの候補から足した24は、読み取りの行を入れない形では、まだ入れていない（2026-11-28）
        self.assertEqual(top.count(bs_design().bun("ronten-mada") + "</td>"), 35)   # 2026-12-13：書き写しの段落の記述を出して、ページのあるものが 128 になった（その前は 39）。論点 163 のうち、確定済みの記録だけの形でページのあるもの 124（前は 150 のうち 115）。前は 35。 2026-11-28 の計画の読み取りの前は 44。予算の資料の事業を入れる前は 17
        self.assertIn("<th colspan='4'>日野町幼児教育保育施設再編整備計画の章立てに該当しない論点</th>", top)
        # 資料の外のまとまり（事項の表の matome）は、章立てに入らない論点の中で、まとまりの名前の見出しと、誰が決めたかの文を
        # 付けてまとめる（2026-11-28）。依頼者が決めたまとまり（園の安全。地域と子育ては 2026-11-29 に確認のページで決めた）は、
        # 決定の文
        D = bs_design()
        m = top.index("<tr><th colspan='4'>園の安全</th></tr>"
                      f"<tr><td colspan='4' class='m'>{D.bun('ronten-matome-setsumei')}</td></tr>")
        a = top.index("<tr><th colspan='4'>地域と子育て</th></tr>"
                      f"<tr><td colspan='4' class='m'>{D.bun('ronten-matome-setsumei')}</td></tr>")
        self.assertLess(top.index("章立てに該当しない論点</th>"), a)
        self.assertLess(a, m)
        for P in ("園の施設の修繕と安全対策", "園での感染症対策", "園児の安全対策"):
            self.assertIn(P, top[m:])      # 計画の読み取り（2026-11-28）で記述が付き、論点の名前はリンクになった
        self.assertIn(f"<p class='m'>{D.bun('ronten-kazu-setsumei')}</p>", top)
        # 「ほかの分野にかかわる話題」のまとまりは、最後に置く（2026-11-28）
        h = top.index(f"<tr><th colspan='4'>{bn.jiko.HOKA}</th></tr>")
        # 計画の読み取り（2026-11-28）で記述が付いた論点の名前は、リンクになっている
        self.assertGreater(h, top.index("園児の安全対策"))
        self.assertGreater(top.index("子育て施策の情報発信", h), h)
        self.assertGreater(top.index("<td>園児の制服・帽子の統一</td>"), m)
        self.assertLess(top.index("３ 計画の期間"), top.index("７ 日野町の幼児教育・保育をめぐる課題"))
        # 目的と手段（両端が事項の表にある、入力の確定済みの組）
        sec = page[page.index("<section id='hoiku10'"):]
        sec = sec[:sec.index("</section>")]
        self.assertIn("<h2>目的と手段</h2>", sec)
        self.assertEqual(sec.count("<td>手段：<a href='#hoiku08'>幼保連携型認定こども園の新設</a></td>"), 3)
        self.assertEqual(sec.count("<td>手段：<a href='#hoiku11'>幼児教育保育施設の再編整備</a></td>"), 1)
        sec = page[page.index("<section id='hoiku08'"):]
        self.assertIn("<td>目的：<a href='#hoiku10'>適正な集団規模の確保</a></td>", sec[:sec.index("</section>")])
        sec = page[page.index("<section id='hiyo'"):]
        self.assertNotIn("目的と手段", sec[:sec.index("</section>")])

    def test_matome_saki(self):
        """章立てが無いテーマ（chiiki）は、まとまりを先に、まとまりの無い論点をそのあとに、「ほかの分野にかかわる話題」を
        最後に並べる。共通の事項は、両方のテーマに出る（2026-11-28）。公共施設の再編（kokyo）は、2026-11-30 に5つの論点に
        公共施設等総合管理計画の章立てを入れたので、章立ての見出しのあとに、章立てに該当しない論点のまとまりを並べる（SCHEMA.md 7.9）。
        同じ日のその2で kokyo09 を章立てに入れ、「公民館の施設と利用」の最初の行が kokyo13 になったので、「公民館の制度と運営」が先になった。"""
        D = bs_design()
        tops = {}
        for th in ("kokyo", "chiiki"):
            T = bn.jiko_ni_suru(self.inp, bn.read_teigi(os.path.join(inputs.ROOT, "teigi", f"note-{th}.tsv"), th), th)
            page, _ = bn.build(self.inp, T, th, self.kotoba, TODAY)
            tops[th] = page[page.index("<section id='top'"):page.index("</section>")]
        self.assertIn(f"<p class='m'>{D.bun('ronten-matome-jiko-setsumei')}</p>", tops["chiiki"])
        self.assertNotIn("章立てに該当しない論点", tops["chiiki"])
        self.assertNotIn(f"<p class='m'>{D.bun('ronten-matome-jiko-setsumei')}</p>", tops["kokyo"])
        self.assertIn("日野町公共施設等総合管理計画の章立てに該当しない論点", tops["kokyo"])
        k = tops["kokyo"]
        self.assertLess(k.index("基本方針 3 施設維持管理費や更新(建替え)費用の財源確保"), k.index("<tr><th colspan='4'>総合管理計画と基本方針</th></tr>"))
        heads = ["総合管理計画と基本方針", "老朽化と更新費用", "公民館の制度と運営", "公民館の施設と利用", "学校の施設",
                 "跡地と使わなくなった施設", "公園の施設"]
        idx = [k.index(f"<tr><th colspan='4'>{x}</th></tr>") for x in heads]
        self.assertEqual(idx, sorted(idx))
        self.assertNotIn(D.bun("ronten-matome-nashi"), k)        # 2026-11-28 の案で、全部の論点がまとまりに入った
        # 名前が計画の見出しの字のまとまりは、資料とページと、もとの資料へのリンクを出す
        self.assertIn(D.bun("ronten-matome-setsumei-moto-kettei", moto="日野町公共施設等総合管理計画（改定） 38ページ"), k)   # 2026-11-29 に決定
        c = tops["chiiki"]
        i1, i2, i3 = (c.index(f"<tr><th colspan='4'>{x}</th></tr>")
                      for x in ("公民館", "協働のまちづくり", bn.jiko.HOKA))
        self.assertLess(i1, i2)
        self.assertLess(i2, i3)
        for slug in ("kokyo10", "kokyo11", "kokyo35"):
            self.assertIn(f"#{slug}'", k)
            self.assertIn(f"#{slug}'", c)
        self.assertGreater(c.index("#chiiki30'"), i3)

    def test_kongo(self):
        """「今後検討・決定するとされていること」は、会議録は議会での答弁だけ、町の資料は抜き出さない資料の区分（shingi、kansa）で
        ないものだけ（docs/design.md 4節の issue の4。2026-12-03 の依頼者の決定）。除いた記述も、これまでの説明と答弁には残る。"""
        import copy
        model, _, _ = bn.collect(self.inp, self.teigi, "hoiku")
        pg = bn.Page(self.inp, self.teigi, model)
        docs = self.inp.docs()
        P = "地域で育てる"
        R = pg.ronten(P)
        shingi = [x for x in R["ko"] if x["source"].startswith("doc:shingi-")]
        self.assertTrue(shingi)
        self.assertTrue(any(pg.pat.search(x["quote"]) for x in shingi))       # 語は含む
        self.assertFalse([x for x in R["tome"] if x["source"].startswith("doc:shingi-")])
        self.assertEqual([x["source"] for x in R["tome"]], ["doc:jigyo-shinkodomoen-pabu/4"])
        for P in {x["point"] for x in model["ko"]}:
            for x in pg.ronten(P)["tome"]:
                k, g = bn.keys.parse(x["source"])
                if k == "sp":
                    self.assertFalse(bn.hatsugensha(self.inp, g[0])[0], x["source"])
                elif k == "doc":
                    self.assertNotIn(docs[g[0]]["category"], ("shingi", "kansa"), x["source"])
                    self.assertFalse(g[0].endswith("-ikensho"), x["source"])
        # 議員の発言（委員長の報告）は、語を含んでいても抜き出さない
        self.assertFalse(pg.kongo_ni_dasu("sp:0000008582_20250926_0009"))
        self.assertTrue(pg.kongo_ni_dasu("sp:0000008211_20241213_0099"))
        self.assertFalse(pg.kongo_ni_dasu("doc:kansa-r6-04/1"))
        self.assertTrue(pg.kongo_ni_dasu("doc:jigyo-shinkodomoen-pabu/3"))
        self.assertTrue(pg.kongo_ni_dasu("pt:kaigo9/honpen/35"))
        # 決算審査意見書（抜き出さない資料の形 kessan-*-ikensho）は出さない。同じ category の kessan でも、形に当たらない資料は出す
        self.assertFalse(pg.kongo_ni_dasu("doc:kessan-r6-ikensho/19"))
        gaiyou = sorted(i for i, r in docs.items() if r["category"] == "kessan" and not i.endswith("-ikensho"))
        self.assertTrue(gaiyou)
        self.assertTrue(pg.kongo_ni_dasu(f"doc:{gaiyou[0]}/1"))
        # 台帳の category に無い字は止まる
        t = copy.deepcopy(self.teigi)
        t["dasanai_shurui"] = ["nai-shurui"]
        _, problems, _ = bn.collect(self.inp, t, "hoiku")
        self.assertIn(("定義", "抜き出さない資料の区分「nai-shurui」が、入力の台帳の category に無い"), problems)
        t = copy.deepcopy(self.teigi)
        t["dasanai_id"] = ["nai-*-ikensho"]
        _, problems, _ = bn.collect(self.inp, t, "hoiku")
        self.assertIn(("定義", "抜き出さない資料「nai-*-ikensho」の形に当たる資料が、入力の台帳に無い"), problems)

    def test_jiko_stop(self):
        # 仮の表の論点の key が事項の表に無いか、name が違う。準備中の行がある。どちらも止まる
        import copy
        t = bn.read_teigi(os.path.join(inputs.ROOT, "teigi", "note-hoiku.tsv"), "hoiku")
        for f in (lambda t: t["topics"].append(("無い論点", "nai", "無い", "無い")),
                  lambda t: t["topics"].__setitem__(0, ("違う名前",) + t["topics"][0][1:]),
                  lambda t: t["junbi"].append("準備中の論点")):
            x = copy.deepcopy(t)
            f(x)
            with self.assertRaises(inputs.InputError):
                bn.jiko_ni_suru(self.inp, x, "hoiku")
        # 事項の表に行が無いテーマは、そのまま
        x = copy.deepcopy(t)
        self.assertIsNone(bn.jiko_ni_suru(self.inp, x, "kaigo", rows=[])["jiko"])
        self.assertEqual(x["topics"], t["topics"])

    def first_point_row(self, path, rows, col, f):
        r = next(r for r in rows if r["status"] == "confirmed" and r.get("point") == "新こども園の面積")
        r[col] = f(r[col])
        return rows

    def test_stop_quote_one_char(self):
        def change(path, rows):
            if path == ronten.KOTOGARA:
                return self.first_point_row(path, rows, "quote", lambda q: q[:-1] + ("あ" if q[-1] != "あ" else "い"))
        with self.assertRaises(bn.Stop) as c:
            self.build(Wrap(self.inp, change))
        self.assertEqual([k for k, _ in c.exception.problems], ["(a) 引用がもとの資料に無い"])

    def test_stop_source_removed(self):
        def change(path, rows):
            if path == ronten.KOTOGARA:
                return self.first_point_row(path, rows, "source", lambda s: "")
        with self.assertRaises(bn.Stop) as c:
            self.build(Wrap(self.inp, change))
        self.assertIn("(b) 出典の無い記述", kinds(c.exception))

    def test_chu(self):
        page, _ = self.build(self.inp, self.teigi0)
        self.assertEqual(page.count("<div class='chu'>作成者の注："), 9)   # 注6行。説明の移り変わりの表と、質問の該当の部分に出る
        self.assertIn("作成者が補った説明", page)

    def test_chu_gaibu(self):
        page, _ = self.build(self.inp, self.teigi0)
        self.assertEqual(page.count("総務省自治財政局財務調査課「地方公共団体における公共施設等の適正な管理の推進について」"), 1)
        self.assertIn("2026年11月18日に確認", page)

    def test_stop_chu_gaibu_fragment(self):
        t = dict(self.teigi)
        ext = next(c for c in self.teigi["chu"] if c["moto"].startswith("ext:"))
        t["chu"] = [dict(ext, text="総務省の資料では「表に無い字」とされています。")]
        with self.assertRaises(bn.Stop) as c:
            self.build(self.inp, t)
        self.assertIn("(a) 引用がもとの資料に無い", kinds(c.exception))

    def with_chu(self, **kw):
        t = dict(self.teigi)
        t["chu"] = [dict(self.teigi["chu"][0], **kw)]
        return t

    def test_stop_chu_target_missing(self):
        with self.assertRaises(bn.Stop) as c:
            self.build(self.inp, self.with_chu(part="どの記述にも無い字"))
        self.assertIn("定義", kinds(c.exception))

    def test_stop_chu_fragment_not_in_source(self):
        with self.assertRaises(bn.Stop) as c:
            self.build(self.inp, self.with_chu(text="表では「この字は資料に無い」とあります。"))
        self.assertIn("(a) 引用がもとの資料に無い", kinds(c.exception))

    def test_stop_chu_source_unknown(self):
        with self.assertRaises(bn.Stop) as c:
            self.build(self.inp, self.with_chu(moto="doc:sonzai-shinai/1"))
        self.assertTrue({"(a) 引用がもとの資料に無い", "(b) 出典の無い記述"} & set(kinds(c.exception)))

    def test_stop_word(self):
        t = dict(self.teigi)
        t["topics"] = [(P_, s, sh, se + "の記載" if s == "menseki" else se) for P_, s, sh, se in t["topics"]]
        with self.assertRaises(bn.Stop) as c:
            self.build(self.inp, t)
        self.assertEqual(kinds(c.exception), {"(c) 使わない言葉"})


if __name__ == "__main__":
    unittest.main()


class FakeGiin(FakeInputs):
    """発言者の役職と、一般質問と質疑の台帳を持つ、テスト用の入力。"""

    def __init__(self, roles, ippan=None, shitsugi=None, **kw):
        super().__init__(**kw)
        self._roles, self._ippan, self._shitsugi = roles, ippan or {}, shitsugi or {}

    def ippan(self):
        return self._ippan

    def shitsugi_from(self):
        return self._shitsugi


class TestHatsugensha(unittest.TestCase):
    """会議録の発言者の職名と氏名、質問した議員の氏名（docs/design.md 3節・4節の issue の8。2026-11-29）。"""
    Q, A, T, G = "0000000001_20250310_0001", "0000000001_20250310_0002", "0000000001_20250310_0003", "0000000001_20250310_0004"

    def inp(self, **kw):
        st = {self.Q: ("谷成\uf9dc", "問います。"), self.A: ("森弘一郎", "答えます。"), self.T: ("谷成\uf9dc", "再び問います。"),
              self.G: ("川田三郎", "休憩します。")}
        roles = {self.Q: "5番", self.A: "子ども支援課長", self.T: "5番", self.G: "議長"}
        return FakeGiin(roles, statements=st, **kw)

    def test_kaigiroku_mei(self):
        D = bn_design()
        inp = self.inp()
        # 職名と氏名は、索引の字のまま（互換用の漢字も変えない）
        self.assertEqual(bn.kaigiroku_mei(D, inp, self.A, "2025年3月10日"),
                         D.bun("kaigiroku-toben", hi="2025年3月10日", yakushoku=bn.S("子ども支援課長"), shimei=bn.S("森弘一郎")))
        self.assertEqual(bn.kaigiroku_mei(D, inp, self.Q, "2025年3月10日"),
                         D.bun("kaigiroku-giin", hi="2025年3月10日", shimei=bn.S("谷成\uf9dc")))
        self.assertIsNone(bn.kaigiroku_mei(D, inp, self.G, "x"))                 # 議長は区分を決められない
        self.assertIsNone(bn.kaigiroku_mei(D, inp, "0000000001_20250310_0009", "x"))   # 索引に無い発言

    def test_shitsumon_giin(self):
        ip = {self.Q: [dict(member="谷成隆", n="1", turns=f"{self.Q}:q;{self.T}:rq")]}
        # 台帳の字（U+9686）と索引の字（U+F9DC）は、正規化をかけて同じなので、台帳の字を出す
        inp = self.inp(ippan=ip)
        self.assertEqual(bn.shitsumon_giin(inp, "iq:" + self.Q), ("谷成隆", None))
        # 区切りの最初の発言でない質問は、その発言を turns に含む題の member
        self.assertEqual(bn.shitsumon_giin(inp, "iq:" + self.T), ("谷成隆", None))
        # 台帳に無い質問は、索引の name（役職が「数字＋番」のときだけ）
        self.assertEqual(bn.shitsumon_giin(self.inp(), "iq:" + self.Q), ("谷成\uf9dc", None))
        self.assertEqual(bn.shitsumon_giin(self.inp(), "iq:" + self.A), ("", None))
        # 質疑の台帳の member
        inp = self.inp(shitsugi={self.Q: [dict(member="谷成隆", bill="議第1号"), dict(member="谷成隆", bill="議第2号")]})
        self.assertEqual(bn.shitsumon_giin(inp, "sq:" + self.Q), ("谷成隆", None))
        # 台帳の member が索引の name と合わないときは、問題の文を返し、氏名を出さない
        inp = self.inp(shitsugi={self.Q: [dict(member="山田太郎", bill="議第1号")]})
        name, mondai = bn.shitsumon_giin(inp, "sq:" + self.Q)
        self.assertEqual(name, "")
        self.assertIn("索引の name と合わない", mondai)
        with self.assertRaises(bn.Stop):
            bn.giin_of(inp, "sq:" + self.Q)

    def test_qhead(self):
        D = bn_design()
        h = bn.qhead(D, "iq:" + self.Q, "谷成隆", "「題」")
        self.assertEqual(bn.drop_marked(h), "2025年3月10日　一般質問　\n　\n議員")
        self.assertEqual(h.replace(bn.A, "").replace(bn.B, ""), "2025年3月10日　一般質問　「題」　谷成隆議員")
        self.assertEqual(bn.qhead(D, "sq:" + self.Q, "", "議第1号 題").replace(bn.A, "").replace(bn.B, ""),
                         "2025年3月10日　議案への質疑　議第1号 題")


def bn_design():
    import build_suji as bs
    return bs.read_design()
