"""引用をもとの資料と照合する（SCHEMA.md §3）。結果は、件数と、合わなかった行の一覧で返す。"""
import re
import unicodedata
from dataclasses import dataclass, field

import keys
from inputs import paragraphs

# JavaScript の \s と同じ空白（hino-ronten の正規化と同じ）
WHITESPACE = "[\t\n\v\f\r    -     　﻿]"


def norm(text, page_bango=True):
    """SCHEMA.md §3 の正規化：NFKC → 改行に続くページ番号の除去 → 「-数字-」の除去 → 空白の除去。
    page_bango が False なら、ページ番号の2つの除去をしない（資料の段落の字の照合。SCHEMA.md 7.13。2026-11-28）。"""
    text = unicodedata.normalize("NFKC", text or "")
    if page_bango:
        text = re.sub(r"\n[0-9]+-[0-9]+", "", text)
        text = re.sub(r"-[0-9]+-", "", text)
    return re.sub(WHITESPACE, "", text)


def page_of(text, page):
    if text is None:
        return None
    parts = text.split("\f")
    return parts[page - 1] if 1 <= page <= len(parts) else None


def source_texts(inp, key):
    """資料の ID → 照合する本文の並び。ID の形が違うか、入力に無ければ None。"""
    try:
        kind, g = keys.parse(key)
    except keys.KeyFormError:
        return None
    if kind == "sp":
        t = inp.statement_text(g[0])
        return None if t is None else [t]
    if kind == "doc":
        if g[0] not in inp.docs():
            return None
        out = [page_of(inp.doc_text(g[0], layer), int(g[1])) for layer in ("text", "text_raw")]
    elif kind == "ext":
        out = [r["ji"] for r in inp.gaibu() if r["id"] == g[0] and r["page"] == g[1]]
    elif kind == "pt":
        out = [page_of(inp.pt_text(g[0], g[1], layer), int(g[2])) for layer in ("text", "text_raw")]
        out.append(kaki_text(g[0], g[1], int(g[2])))
    else:
        return None
    out = [t for t in out if t is not None]
    return out or None


def kaki_text(pid, name, page):
    """もとの資料の文字が無い計画（tools/kakiutsushi.py の KEIKAKU）のページの、2人の書き写しの一致した行（段落）を改行でつないだ字。
    書き写しの計画でないか、ページが無ければ None（SCHEMA.md §3。2026-12-13）。OCR の下書きは使わない。"""
    import kakiutsushi
    if pid not in kakiutsushi.KEIKAKU:
        return None
    ps = kakiutsushi.danraku(pid, name, page)
    return None if not ps else "\n".join(ps)


@dataclass
class Result:
    total: int = 0
    matched: int = 0
    mismatched: list = field(default_factory=list)   # {"where", "source", "quote", "reason"}

    def add(self, other):
        self.total += other.total
        self.matched += other.matched
        self.mismatched += other.mismatched


def check_quotes(inp, rows, page_bango=True):
    """rows は {"where", "source", "quote"} の並び。引用が資料の本文にあるかを1件ずつ確認する。
    page_bango が False なら、正規化でページ番号の除去をしない（資料の段落の字。行をつないで作るので、行の頭の「1-2」などを
    本文の側だけで除くと合わなくなるため。SCHEMA.md 7.13。2026-11-28）。"""
    res = Result()
    for r in rows:
        res.total += 1
        texts = source_texts(inp, r["source"])
        q = norm(r["quote"], page_bango)
        if not q:
            reason = "引用が空"
        elif texts is None:
            reason = "資料が入力に無いか、照合できない資料の ID"
        elif not any(q in norm(t, page_bango) for t in texts):
            reason = "引用が資料の本文に無い"
        else:
            res.matched += 1
            continue
        res.mismatched.append(dict(r, reason=reason))
    return res


def check_paras(inp, rows):
    """rows は {"where", "hani"} の並び。段落の ID が、その発言の段落を指しているかを、段落ごとに確認する。"""
    res = Result()
    for r in rows:
        try:
            ps = keys.paras_of(r["hani"])
        except keys.KeyFormError as e:
            res.total += 1
            res.mismatched.append({"where": r["where"], "source": r["hani"], "quote": "", "reason": str(e)})
            continue
        for sid, n in ps:
            res.total += 1
            t = inp.statement_text(sid)
            if t is not None and 1 <= n <= len(paragraphs(t)):
                res.matched += 1
            else:
                res.mismatched.append({"where": r["where"], "source": keys.para(sid, n), "quote": "",
                                       "reason": "発言が無いか、その番号の段落が無い"})
    return res


def para_of_quote(text, quote):
    """引用が発言のどの段落にあるか。1つの段落の中に1か所だけあれば、その番号。ほかは None。"""
    q = norm(quote)
    hits = [i for i, p in enumerate(paragraphs(text), 1) if q and q in norm(p)]
    return hits[0] if len(hits) == 1 and norm(text).count(q) == 1 else None


# ---- 読めない字（SCHEMA.md 7.13 の「読めない字」。2026-12-01） ----
# もとの資料から取り出した文字のうち、PDF のフォントの対応が取れずに別の文字として取り出された字。範囲はこの1か所に持つ。
YOMENAI_HANI = (
    "\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f",   # 制御文字（改行、復帰、タブを除く）
    "֐-᳿",                           # ヘブライ文字、アラビア文字、インドの文字などの範囲
    "‪-‮⁦-⁩",              # 書字方向の制御の文字
    "-\U000f0000-\U0010ffff",      # 私用領域の文字
    "�",                                  # 置き換えの文字
)
YOMENAI = re.compile("[" + "".join(YOMENAI_HANI) + "]")
SEIGYO = re.compile("[" + YOMENAI_HANI[0] + "]")
_KUUHAKU = " \t　"
_TSUZUKU = re.compile("[" + "".join(YOMENAI_HANI) + "](?:[" + _KUUHAKU + "]*[" + "".join(YOMENAI_HANI) + "])*")


def yomenai(text):
    """字の中の読めない字 → [(文字の番号 U+XXXX, 前後の字)]。"""
    return [(f"U+{ord(m.group(0)):04X}", text[max(0, m.start() - 15):m.end() + 15].replace("\n", " "))
            for m in YOMENAI.finditer(text or "")]


def kuzure(text):
    """もとの資料から取り出した字 → (部分の並び, 印の数)。部分は、読める字の str と、印の位置の None。
    段落（改行で区切る）ごとに、読めない字が続く所（読めない字と、その間の空白）を1つの印にする。段落の頭か終わりにある、
    制御文字と空白だけの並びは、印にせずに除く。読める字は変えない（改行も、そのまま str の部分に残す）。"""
    out, n = [], 0
    for i, para in enumerate(text.split("\n")):
        if i:
            out.append("\n")
        p = 0
        for m in _TSUZUKU.finditer(para):
            s = m.group(0)
            hashi = not para[:m.start()].strip(_KUUHAKU) or not para[m.end():].strip(_KUUHAKU)
            out.append(para[p:m.start()])
            if not (hashi and all(SEIGYO.match(c) or c in _KUUHAKU for c in s)):
                out.append(None)
                n += 1
            p = m.end()
        out.append(para[p:])
    # 隣どうしの str をつなぎ、空の str を除く
    parts = []
    for x in out:
        if x is not None and parts and parts[-1] is not None:
            parts[-1] += x
        else:
            parts.append(x)
    return [x for x in parts if x != ""], n


def kuzure_ji(parts, shirushi):
    """kuzure の部分の並び → 印を shirushi にした字。"""
    return "".join(shirushi if x is None else x for x in parts)


def junban_ni_aru(parts, paras):
    """kuzure の部分の並びが、段落の字の並び paras（記述の段落と同じ数）に、段落ごとに、その順にあるか（SCHEMA.md 7.13 の
    照合）。部分は §3 の正規化（ページ番号の除去はしない）をかけて探す。印の前後で段落が分かれることは無い。"""
    gyo = [[]]
    for x in parts:
        if x is None:
            gyo[-1].append(None)
            continue
        for j, s in enumerate(x.split("\n")):
            if j:
                gyo.append([])
            gyo[-1].append(s)
    if len(gyo) != len(paras):
        return False
    for g, para in zip(gyo, paras):
        t, p = norm(para, False), 0
        for s in g:
            if s is None:
                continue
            q = norm(s, False)
            k = t.find(q, p)
            if k < 0:
                return False
            p = k + len(q)
    return True
