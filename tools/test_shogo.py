"""正規化・段落の数え方・引用の照合（SCHEMA.md §2・§3）。"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import inputs  # noqa: E402
import shogo  # noqa: E402

SID = "0000008211_20241213_0156"


class FakeInputs:
    """テスト用の入力。Inputs と同じ名前の読み口だけを持つ。"""

    def __init__(self, statements=None, docs=None, doc_texts=None, plans=None, sources_index=None, pt_texts=None,
                 ronten=None):
        self._st = statements or {}          # sid → (name, text)
        self._docs = docs or {}              # id → sources.tsv の行
        self._doc_texts = doc_texts or {}    # (id, layer) → 本文
        self._plans = plans or {}            # id → 計画の json
        self._si = sources_index or []
        self._pt = pt_texts or {}            # (id, name, layer) → 本文
        self._ronten = ronten or {}          # path → 行の並び
        self._cache = {}

    def statement_text(self, sid):
        return self._st[sid][1] if sid in self._st else None

    def speaker(self, sid):
        return self._st.get(sid, ("", ""))[0]

    def role(self, sid):
        """発言者の役職。テスト用の入力は、_roles（あれば）に無い発言を「町長」とする。発言が無ければ None。"""
        return getattr(self, "_roles", {}).get(sid, "町長") if sid in self._st else None

    def shitsugi_from(self):
        """議案への質疑の台帳。テスト用の入力には無い。"""
        return {}

    def docs(self):
        return self._docs

    def doc_text(self, did, layer):
        return self._doc_texts.get((did, layer))

    def plan(self, pid):
        return self._plans.get(pid)

    def sources_index(self):
        return self._si

    def metas(self):
        """計画のメタデータ。テスト用の入力には無い（計画どうしの関係が無いので、論点の町の資料は資料の日付の新しい順）。"""
        return getattr(self, "_metas", {})

    def pt_text(self, pid, name, layer):
        return self._pt.get((pid, name, layer))

    def ronten_tsv(self, path):
        return [dict(r) for r in self._ronten.get(path, [])]

    def ippan(self):
        """一般質問の台帳。テスト用の入力には無い。"""
        return {}

    ippan_turn = inputs.Inputs.ippan_turn
    ippan_dai = inputs.Inputs.ippan_dai
    ippan_ate = staticmethod(inputs.Inputs.ippan_ate)


def sample():
    return FakeInputs(
        statements={SID: ("森弘一郎", "　答弁の始め。\n\n2,800平方メートルを想定しております。\n　 \n終わり。")},
        docs={"koho-1": {"id": "koho-1", "title": "広報", "url": "https://example.jp/k.pdf", "archive_url": ""}},
        doc_texts={("koho-1", "text"): "1ページ目\f用地は 図書館の\n東側", ("koho-1", "text_raw"): "x\fy"},
        plans={"youho": {"meta": {"name": "再編整備計画"}}},
        sources_index=[{"id": "youho", "file": "honpen.pdf", "url": "https://example.jp/p.pdf"}],
        pt_texts={("youho", "honpen", "text_raw"): "a\f本計画の計画期間は、令和6年から"})


class TestNorm(unittest.TestCase):
    def test_rules(self):
        self.assertEqual(shogo.norm("ＡＢＣ　１２３"), "ABC123")          # NFKC と全角の空白
        self.assertEqual(shogo.norm("前\n12-3後"), "前後")                  # 改行に続くページ番号
        self.assertEqual(shogo.norm("前-12-後"), "前後")                    # 「-数字-」
        self.assertEqual(shogo.norm(" a\tb\nc　d﻿"), "abcd")


class TestParagraphs(unittest.TestCase):
    def test_count(self):
        self.assertEqual(inputs.paragraphs("一\n\n二\n　 \n三"), ["一", "二", "三"])
        self.assertEqual(inputs.paragraphs("改行の無い本文"), ["改行の無い本文"])
        self.assertEqual(inputs.paragraphs(""), [])
        self.assertEqual(inputs.paragraphs("\n一\n"), ["一"])


class TestQuotes(unittest.TestCase):
    def test_match_and_mismatch(self):
        inp = sample()
        rows = [dict(where="1", source=f"sp:{SID}", quote="2,800平方メートル"),
                dict(where="2", source=f"sp:{SID}", quote="2,900平方メートル"),       # 1字違い
                dict(where="3", source="doc:koho-1/2", quote="用地は図書館の東側"),   # 空白・改行をまたぐ
                dict(where="4", source="doc:koho-1/3", quote="用地"),                # ページが無い
                dict(where="5", source="pt:youho/honpen/2", quote="計画期間は、令和6年"),  # text_raw だけにある
                dict(where="6", source="", quote="何か"),                            # 資料が無い
                dict(where="7", source=f"sp:{SID}", quote="")]
        res = shogo.check_quotes(inp, rows)
        self.assertEqual((res.total, res.matched), (7, 3))
        self.assertEqual([m["where"] for m in res.mismatched], ["2", "4", "6", "7"])
        self.assertEqual(res.mismatched[0]["reason"], "引用が資料の本文に無い")

    def test_paras(self):
        inp = sample()
        res = shogo.check_paras(inp, [dict(where="a", hani=f"sp:{SID}/1-3"), dict(where="b", hani=f"sp:{SID}/4"),
                                      dict(where="c", hani="sp:0000000000_20240101_0001/1"),
                                      dict(where="d", hani=f"sp:{SID}")])
        self.assertEqual((res.total, res.matched), (6, 3))
        self.assertEqual([m["where"] for m in res.mismatched], ["b", "c", "d"])

    def test_para_of_quote(self):
        t = sample().statement_text(SID)
        self.assertEqual(shogo.para_of_quote(t, "2,800平方メートル"), 2)
        self.assertIsNone(shogo.para_of_quote(t, "答弁の始め。2,800"))   # 段落をまたぐ
        self.assertIsNone(shogo.para_of_quote(t, "無い字"))
        self.assertIsNone(shogo.para_of_quote("あい\nあい", "あい"))       # 2か所



class TestKuzure(unittest.TestCase):
    """読めない字（SCHEMA.md 7.13 の「読めない字」。2026-12-01）。"""

    def test_shirushi(self):
        # 読めない字が続く所（間の空白を含む）は、1つの印にする。読める字は変えない
        t = "乳 16.6％\x03\x03\u09a9\u202bق\u202c\x14 ْ\u0eea\x03令和３年"
        parts, n = shogo.kuzure(t)
        self.assertEqual(parts, ["乳 16.6％", None, "令和３年"])
        self.assertEqual(n, 1)
        self.assertEqual(shogo.kuzure_ji(parts, "〔印〕"), "乳 16.6％〔印〕令和３年")

    def test_seigyo_dake(self):
        # 段落の頭か終わりの、制御文字だけの並びは、印にせずに除く。段落の途中の制御文字は印にする
        self.assertEqual(shogo.kuzure("\x03\x02\x02住民のみなさん"), (["住民のみなさん"], 0))
        self.assertEqual(shogo.kuzure("住民\x03 "), (["住民 "], 0))
        self.assertEqual(shogo.kuzure("住民\x03の"), (["住民", None, "の"], 1))
        # 頭にあっても、制御文字のほかの読めない字を伴えば印にする
        self.assertEqual(shogo.kuzure("\x03\u0627住民"), ([None, "住民"], 1))

    def test_danraku(self):
        # 段落（改行）をまたいで1つにしない。改行は字に残る
        parts, n = shogo.kuzure("あ\u0627\nい\x03\x03\nう")
        self.assertEqual(shogo.kuzure_ji(parts, "＊"), "あ＊\nい\nう")
        self.assertEqual(n, 1)

    def test_kawaranai(self):
        t = "ふつうの字です。\n（令和２年度）50.8％ 55.0％以上"
        self.assertEqual(shogo.kuzure(t), ([t], 0))
        self.assertEqual(shogo.yomenai(t), [])

    def test_junban(self):
        paras = ["\x03\x02\x02住民のみなさん", "乳 16.6％\x03\u0627 \x03令和３年"]
        parts, _ = shogo.kuzure("\n".join(paras))
        self.assertTrue(shogo.junban_ni_aru(parts, paras))
        # 順が違う、字が違う、段落の数が違うときは、合わない
        self.assertFalse(shogo.junban_ni_aru(["住民のみなさん\n令和３年", None, "乳 16.6％"], paras))
        self.assertFalse(shogo.junban_ni_aru(["住民の皆さん\n乳 16.6％", None, "令和３年"], paras))
        self.assertFalse(shogo.junban_ni_aru(parts, paras[:1]))

    def test_hani(self):
        # 範囲の字（制御文字、U+0590〜1CFF、書字方向の制御、私用領域、U+FFFD）。改行、復帰、タブは除く
        for c in ("\x00", "\x1f", "\x7f", "\x9f", "\u0590", "\u1cff", "\u202a", "\u202e", "\u2066", "\u2069",
                  "\ue000", "\uf8ff", "\U000f0000", "\ufffd"):
            self.assertTrue(shogo.YOMENAI.fullmatch(c), repr(c))
        for c in ("\n", "\r", "\t", "\u00a0", "\u3000", "あ", "Ａ", "①", "\u2028", "\u1d00"):
            self.assertFalse(shogo.YOMENAI.fullmatch(c), repr(c))


if __name__ == "__main__":
    unittest.main()
