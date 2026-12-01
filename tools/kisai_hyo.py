"""資料の段落と事項の対応の表（taio/kisai.tsv）の記述のうち、計画のページの表とグラフの字の並びを、出すときに替える
（SCHEMA.md 7.13 の「表とグラフの字の並び」。2026-12-01 の依頼者の決定）。

照合の済んだ計画の表（shiga-hino-plans の table のブロック）に結び付く並びは表組に、それ以外の並びは、もとの資料の
ページへのリンクの文にする。字の並びから行と列を組み立てることはしない。taio/kisai.tsv の行、段落の分け方と番号は変えない。

使い方：
  python3 -B tools/kisai_hyo.py --kensa   出す記述の全部で、替えたあとに残る字の行に、並びに当たる行が無いことを確認し、
                                         表組にした記述と表の数、文に替えた並びと記述の数を出す（当たる行があれば終了コード 1）
"""
import argparse
import collections
import csv
import json
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import inputs  # noqa: E402
import kisai as ks  # noqa: E402

# ---- 行の種類と並び（SCHEMA.md 7.13） ----

NUM = r"[△▲\-－]?[0-9][0-9,.]*[%％]?"
RE_NUMS = re.compile(rf"(?:(?<=\s)|^){NUM}(?:[ 　]+{NUM}){{2,}}(?=\s|$|[^\w])")
RE_TOKEN = re.compile(rf"(?<![0-9A-Za-z]){NUM}")
RE_SU = re.compile(rf"{NUM}(?:[ 　]+{NUM})*")
YEAR = r"(?:[RH][0-9]{1,2}|令和\s?[0-9元]{1,2}\s?年度?|平成\s?[0-9]{1,2}\s?年度?|20[0-9]{2}\s?年度?)"
RE_YEAR = re.compile(YEAR)
RE_YR = re.compile(rf"{YEAR}(?:\s*[（(][^）)]{{1,8}}[）)])?(?:\s*(?:[～~〜・、])?\s*{YEAR}(?:\s*[（(][^）)]{{1,8}}[）)])?){{2,}}")
JOSHI = re.compile("[のをにはがでとへもや]")
RE_TANI = re.compile(r"^(?:[（(]単位|単位\s*[:：])")
RE_ZUHYO = re.compile(r"^(?:図表|表|図)\s*[0-9]")

BUN, HYO, MIJIKAI, HOKA = "bun", "hyo", "mijikai", "hoka"
MIJIKAI_JI = 20      # 短い行の字の数
NAGAI_JI = 30        # 文の行とする長い行の字の数
WARIAI = 0.9         # 並びの数のうち、表の値にある数の割合
TASU = 0.1           # 表を足すときに、まだ当たっていない数のうち、足す表に当たる数の割合
SAISHO = 3           # 表組にする並びの数の最小


def nf(line):
    return unicodedata.normalize("NFKC", line).strip()


def _ji(s):
    return len(s.replace(" ", "").replace("　", ""))


def _shu1(line):
    s = nf(line)
    if "。" in s:
        return BUN
    nagai_bun = _ji(s) > NAGAI_JI and JOSHI.search(s)
    if RE_NUMS.search(s) or (not nagai_bun and (RE_YR.search(s) or len(RE_YEAR.findall(s)) >= 3)):
        return HYO
    if nagai_bun:
        return BUN
    return MIJIKAI if _ji(s) <= MIJIKAI_JI else HOKA


def gyo_shu(lines):
    """行の並び → 行ごとの種類（文の行、表の行、短い行、ほかの行）。「。」のある行に続く短い行は、同じ文の行にする。"""
    k = [_shu1(l) for l in lines]
    for i, l in enumerate(lines):
        if "。" not in l:
            continue
        j = i - 1
        while j >= 0 and k[j] == MIJIKAI and not ks._owari_maru(lines[j]):
            k[j] = BUN
            if ks.SHIRUSHI.match(lines[j]):
                break
            j -= 1
        if not ks._owari_maru(l):
            j = i + 1
            while j < len(lines) and k[j] == MIJIKAI:
                k[j] = BUN
                if "。" in lines[j]:
                    break
                j += 1
    return k


def su_dake(s):
    """数だけの行（2字以上）。s は nf した字。"""
    return bool(RE_SU.fullmatch(s)) and _ji(s) >= 2


def nen_dake(s):
    """年だけの行（年の字のほかの字が3字以下）。s は nf した字。"""
    if not RE_YEAR.search(s):
        return False
    return len(re.sub(r"[\s（）()～~〜・、]", "", RE_YEAR.sub("", s))) <= 3


def tegakari(line, k):
    s = nf(line)
    return k == HYO or su_dake(s) or nen_dake(s) or (k == MIJIKAI and not midashi(line) and len(RE_TOKEN.findall(s)) >= 2)


def midashi(line):
    s = nf(line)
    return bool(ks.SHIRUSHI.match(line) or RE_TANI.match(s) or RE_ZUHYO.match(s))


def narabi(lines):
    """行の並び → 表とグラフの字の並び（始めの行の番号, 終わりの行の番号）の並び。終わりを含む。"""
    k = gyo_shu(lines)
    out, i = [], 0
    while i < len(lines):
        if k[i] not in (HYO, MIJIKAI):
            i += 1
            continue
        j = i
        while j + 1 < len(lines) and k[j + 1] in (HYO, MIJIKAI):
            j += 1
        blk = range(i, j + 1)
        ss = [nf(lines[x]) for x in blk]
        if any(k[x] == HYO for x in blk) or sum(map(su_dake, ss)) >= 3 or sum(map(nen_dake, ss)) >= 3:
            ev = [x for x in blk if tegakari(lines[x], k[x])]
            a, z = i, j
            for x in range(i, ev[0]):
                if midashi(lines[x]):
                    a = x + 1
            for x in range(j, ev[-1], -1):
                if midashi(lines[x]):
                    z = x - 1
            if a <= z:
                out.append((a, z))
        i = j + 1
    return out


# ---- 数 ----

RE_KAZU = re.compile(r"[△▲\-－]?[0-9][0-9,.]*")
RE_KAZU_DAKE = re.compile(r"[△▲\-－]?[0-9][0-9,.]*[%％]?")


def kazu(v):
    """字か数 → 比較に使う数の字（NFKC、桁区切りと％を除き、△▲を負の数にする）。数でなければ None。"""
    s = unicodedata.normalize("NFKC", str(v)).strip()
    if not RE_KAZU_DAKE.fullmatch(s):
        return None
    s = s.replace(",", "").replace("%", "").replace("％", "").replace("△", "-").replace("▲", "-").replace("－", "-")
    try:
        return "%g" % float(s)
    except ValueError:
        return None


def page_kazu(text):
    """ページの字 → その中の数の集まり。"""
    out = set()
    for m in RE_KAZU.finditer(unicodedata.normalize("NFKC", text)):
        n = kazu(m.group(0).rstrip(".,"))
        if n is not None:
            out.add(n)
    return out


def narabi_kazu(lines):
    """並びの行 → 並びの数の並び（数の並びの数と、数だけの行の数）。"""
    out = []
    for l in lines:
        s = nf(l)
        if RE_SU.fullmatch(s):
            out += s.split()
            continue
        for m in RE_NUMS.finditer(s):
            out += m.group(0).split()
    return [n for n in (kazu(t) for t in out) if n is not None]


# ---- 照合の済んだ計画の表 ----

_CACHE = {}


def _page_text(inp, shiryo):
    m = ks.RE_SHIRYO.match(shiryo)
    p = int(m.group(5))
    t = inp.doc_text(m.group(2), "text_raw") if m.group(2) else inp.pt_text(m.group(3), m.group(4), "text_raw")
    if t is None:
        return None
    pages = t.split("\f")
    return pages[p - 1] if 1 <= p <= len(pages) else None


def page_gyo(inp, shiryo):
    """資料のページの ID → 段落ごとの行の並び（kisai.danraku_gyo）。総合計画のページと、文字の無いページは None。"""
    k = ("gyo", id(inp), shiryo)
    if k not in _CACHE:
        m = ks.RE_SHIRYO.match(shiryo)
        t = None if not m or m.group(3) == ks.SOGO6 else _page_text(inp, shiryo)
        _CACHE[k] = ks.danraku_gyo(t) if t and t.strip() else None
    return _CACHE[k]


def audit_block(inp, pid):
    """計画の検収の台帳 → (tab, block_no) → checked の並び。"""
    k = ("audit", id(inp), pid)
    if k not in _CACHE:
        out = collections.defaultdict(list)
        path = f"data/audit_log/{pid}.tsv"
        if path in inp.files(inputs.SP, "data/audit_log/*.tsv"):
            text = "\n".join(l for l in inp.read_text(inputs.SP, path).split("\n") if not l.startswith("#"))
            for r in csv.DictReader(text.splitlines(), delimiter="\t", quoting=csv.QUOTE_NONE):
                out[(r["tab"], r["block_no"])].append(r["checked"])
        _CACHE[k] = out
    return _CACHE[k]


def cell(c):
    """表のセル → 字（{v, cls} は v。数は JSON の数の字のまま）。"""
    v = c.get("v", "") if isinstance(c, dict) else c
    return "" if v is None else str(v)


def dai_of(b):
    """ブロック → 表の題（title、無ければ fold の label。どちらも無ければ空）。"""
    if b.get("title"):
        return b["title"]
    f = b.get("fold")
    if isinstance(f, dict):
        return f.get("label") or ""
    return f or ""


def kouho(inp, shiryo):
    """計画のページの ID → そのページの、表組にしてよい表（SCHEMA.md 7.13 の条件の1〜3）の並び（計画の JSON の順）。
    表ごとに dict(key（計画、tab、ブロックの番号）, dai, head, rows（字の並びの並び）, kazu（数の値の集まり）)。"""
    k = ("kouho", id(inp), shiryo)
    if k in _CACHE:
        return _CACHE[k]
    out = []
    m = ks.RE_SHIRYO.match(shiryo)
    if m and m.group(3) and m.group(3) != ks.SOGO6:
        pid, file, pg = m.group(3), m.group(4), int(m.group(5))
        path = f"data/plans/{pid}.json"
        text = _page_text(inp, shiryo)
        if path in inp.files(inputs.SP, "data/plans/*.json") and text:
            plan = json.loads(inp.read_text(inputs.SP, path), parse_float=str, parse_int=str)
            au = audit_block(inp, pid)
            pk = page_kazu(text)
            for t in plan["tabs"]:
                for i, b in enumerate(t["blocks"]):
                    if b.get("type") != "table" or ks.pdf_pages(inp.plan(pid), file, b.get("source")) != {pg}:
                        continue
                    ch = au.get((t["id"], str(i)), [])
                    if not ch or not all(ch):
                        continue
                    rows = [[cell(c) for c in r] for r in b.get("rows", [])]
                    vals = {n for r in rows for n in (kazu(c) for c in r) if n is not None}
                    if not vals or not vals <= pk:
                        continue
                    out.append(dict(key=(pid, t["id"], i), dai=dai_of(b), head=[cell(c) for c in b.get("head", [])],
                                    rows=rows, kazu=vals))
    _CACHE[k] = out
    return out


def musubu(tk, cands, mae):
    """並びの数 tk → 結び付く表の並び（cands の中の番号）。結び付かなければ空。mae は、同じ記述の前の並びで出した表の番号。
    → (番号の並び, 前に出した表だけか)"""
    if len(tk) < SAISHO:
        return [], False
    n = len(tk)

    def ataru(idx):
        return sum(1 for t in tk if any(t in cands[i]["kazu"] for i in idx))
    if mae and ataru(mae) >= WARIAI * n:
        return [i for i in mae if ataru([i])], True
    best = max(range(len(cands)), key=lambda i: (ataru([i]), -i), default=None)
    if best is None:
        return [], False
    sel = [best]
    while ataru(sel) < WARIAI * n:
        nokori = [t for t in tk if not any(t in cands[i]["kazu"] for i in sel)]
        add = [(sum(1 for t in nokori if t in cands[i]["kazu"]), -i) for i in range(len(cands)) if i not in sel]
        if not add:
            break
        c, mi = max(add)
        if c < TASU * len(nokori) or c == 0:
            break
        sel.append(-mi)
    if ataru(sel) < WARIAI * n:
        return [], False
    return sorted(sel), False


class Bunkatsu:
    """記述1つを替えた形。paras は、記述の段落ごとの部分の並び。部分は、字（str）、("hyo", 表の番号, 初めてか)、("link",)。
    hyo は、出す表の並び（kouho の要素。初めて出す順）。nokori は、替えずに残った行の続く所ごとの、行の並び。"""

    def __init__(self, paras, hyo, n_link, n_hyo_narabi, nokori, kawatta):
        self.paras, self.hyo, self.n_link, self.n_hyo_narabi, self.nokori = paras, hyo, n_link, n_hyo_narabi, nokori
        self.kawatta = kawatta


def bunkatsu(inp, x):
    """記述（tools/kisai.py の kijutsu の要素）→ Bunkatsu。指標の表の記述と、総合計画と、文字の無いページは None。"""
    if x.get("hyo") is not None or not x.get("hani"):
        return None
    k = ("bk", id(inp), x["source"], x["hani"])
    if k in _CACHE:
        return _CACHE[k]
    pg = page_gyo(inp, x["source"])
    if pg is None:
        _CACHE[k] = None
        return None
    a_, _, z_ = x["hani"].partition("-")
    gyo = pg[int(a_) - 1:int(z_ or a_)]
    flat = [(pi, l) for pi, g in enumerate(gyo) for l in g]
    lines = [l for _, l in flat]
    ns = narabi(lines)
    cands = kouho(inp, x["source"])
    kind = {}   # 並びの始めの行 → 部分の並び
    skip = set()
    shown = []
    n_link = n_hyo = 0
    for a, z in ns:
        skip.update(range(a, z + 1))
        idx, mae = musubu(narabi_kazu(lines[a:z + 1]), cands, shown)
        if idx:
            segs = []
            for i in idx:
                segs.append(("hyo", i, i not in shown))
                if i not in shown:
                    shown.append(i)
            kind[a] = segs
            n_hyo += 1
        else:
            kind[a] = [("link",)]
            n_link += 1
    paras = [[] for _ in gyo]
    nokori, cur = [], []
    for li, (pi, l) in enumerate(flat):
        if li in kind:
            paras[pi].extend(kind[li])
        if li in skip:
            if cur:
                nokori.append(cur)
                cur = []
            continue
        cur.append(l)
        if paras[pi] and isinstance(paras[pi][-1], str):
            paras[pi][-1] += l
        else:
            paras[pi].append(l)
    if cur:
        nokori.append(cur)
    r = Bunkatsu(paras, [cands[i] for i in shown], n_link, n_hyo, nokori, bool(ns))
    # 表の番号を、出す表の並び（hyo）の番号に替える
    pos = {i: j for j, i in enumerate(shown)}
    r.paras = [[(s[0], pos[s[1]], s[2]) if isinstance(s, tuple) and s[0] == "hyo" else s for s in p] for p in paras]
    _CACHE[k] = r
    return r


def nokori_narabi(b):
    """Bunkatsu → 残った行の中の、並びに当たる行の並び（検査。無いはず）。"""
    return [lines[a:z + 1] for lines in b.nokori for a, z in narabi(lines)]


def kensa(inp):
    """出す記述の全部を替えて、残った行に並びが無いことを確認する。→ (数の dict, 当たった行の並び)"""
    rows = ks.read()
    out, _ = ks.kijutsu(inp, rows, ks.bunsho_hiduke(), ks.wariate_set())
    c = collections.Counter()
    bad = []
    for x in out:
        c["記述"] += 1
        b = bunkatsu(inp, x)
        if b is None or not b.kawatta:
            continue
        c["替えた記述"] += 1
        if b.hyo:
            c["表組にした記述"] += 1
            c["出した表"] += len(b.hyo)
            c["表組にした並び"] += b.n_hyo_narabi
        if b.n_link:
            c["文に替えた記述"] += 1
            c["文に替えた並び"] += b.n_link
        for ls in nokori_narabi(b):
            bad.append((x["source"], x["hani"], x["jiko"], " / ".join(ls)[:120]))
    return c, bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--kensa", action="store_true")
    a = ap.parse_args(argv)
    if not a.kensa:
        ap.print_help()
        return 2
    c, bad = kensa(inputs.Inputs())
    for k in ("記述", "替えた記述", "表組にした記述", "出した表", "表組にした並び", "文に替えた記述", "文に替えた並び"):
        print(f"{k}：{c[k]}")
    if bad:
        print(f"止めた：替えたあとに残る字の行に、表とグラフの字の並びに当たる行がある（{len(bad)}）")
        for r in bad[:20]:
            print("  " + "　".join(r))
        return 1
    print("替えたあとに残る字の行に、表とグラフの字の並びに当たる行は無い")
    return 0


if __name__ == "__main__":
    sys.exit(main())
