"""資料の段落と事項の対応の表（taio/kisai.tsv）の記述のうち、計画のページの表とグラフの字の並びを、出すときに替える
（SCHEMA.md 7.13 の「表とグラフの字の並び」。2026-12-01 の依頼者の決定）。

照合の済んだ計画の表（shiga-hino-plans の table のブロック）に結び付く並びは表組に、それ以外の並びは、もとの資料の
ページへのリンクの文にする。替えたあとに残る行の、数だけの行の続き（グラフの目盛りと年の字が1行に1つずつ取り出された所。
2026-12-03）も、並びと同じに扱う。字の並びから行と列を組み立てることはしない。taio/kisai.tsv の行、段落の分け方と番号は変えない。

使い方：
  python3 -B tools/kisai_hyo.py --kensa   出す記述の全部で、替えたあとに残る字の行に、並びに当たる行と、出した層の表の欄の字だけの行と、
                                         数の多い行の続きと数だけの行の続き（層で読んで表もグラフも図も無かったページを除く）が無いことを確認し、
                                         表組にした記述と表の数、文に替えた並びと記述の数、層の表の数を出す（当たる行があれば終了コード 1）
  --awanai <TSV>                         計画の JSON の表と数が合わずに文にした層の表の一覧を書く（リポジトリの外に）
  --kouho <TSV>                          数の多い行の続きか数だけの行の続きが残るページの一覧を書く（リポジトリの外に。層のファイルが無いページは、
                                         入力の data/hyo/pages.tsv に足す候補。SCHEMA.md 7.13）

記述のページに、入力の資料の表の層（shiga-hino-plans data/hyo/）のファイルがあるときは、層の表を使う（SCHEMA.md 7.13 の「資料の表の層」）。
記述と表の対応の表（taio/kisai-hyo.tsv。生成AIの読み手2人の読み。tools/kisai_hyo_taio.py が作る）に、2人の読みが一致した記録のある記述は、
出す表と表の範囲を、計算ではなく対応の表で決める（SCHEMA.md 7.13 の「記述と表の対応の表」。2026-12-11）。--kensa は対応の表も検査する。
"""
import argparse
import bisect
import collections
import csv
import decimal
import hashlib
import json
import math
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


# ---- 数の多い行の続き（検査と、層に足すページの一覧にだけ使う。SCHEMA.md 7.13。2026-12-02） ----

OOI_KAZU = 3      # 数の多い行の数の数の最小
OOI_JOSHI = 1     # 数の多い行の助詞の字の数の最大
OOI_TSUZUKU = 2   # 続きにする数の多い行の数の最小


def kazu_ooi(line):
    """数の多い行か（「。」を含まず、数が3つ以上あり、助詞の字が1字以下）。"""
    s = nf(line)
    return "。" not in s and len(RE_TOKEN.findall(s)) >= OOI_KAZU and len(JOSHI.findall(s)) <= OOI_JOSHI


def kazu_ooi_tsuzuki(lines):
    """行の並び → 数の多い行の続き（始めの行の番号, 終わりの行の番号）の並び。終わりを含む。
    あいだに「。」を含まない20字以下の行をはさんでもよい。続きの端は数の多い行。"""
    out, a, z, n = [], None, None, 0
    for i, l in enumerate(list(lines) + [None]):
        if l is not None and kazu_ooi(l):
            if a is None:
                a = i
            z, n = i, n + 1
            continue
        if l is not None and a is not None and "。" not in nf(l) and _ji(nf(l)) <= MIJIKAI_JI:
            continue
        if a is not None and n >= OOI_TSUZUKU:
            out.append((a, z))
        a, z, n = None, None, 0
    return out


# ---- 数だけの行の続き（出すときと検査に使う。SCHEMA.md 7.13。2026-12-03） ----

SD_TSUZUKU = 3      # 続きにする数だけの行の数の最小
SD_GRAPH_JI = 3     # グラフの字の行（単位の字が1字ずつ取り出された行）の、空白を除いた字の数の最大
RE_SD_KAZU = re.compile(r"[0-9][0-9,.]*[%％]?(?:\s+[0-9][0-9,.]*[%％]?)*")   # 桁区切り、小数、％を含む数だけ


def sudake_gyo(line):
    """数だけの行か（NFKC にして前後の空白を除いた字が、数だけか、年の字だけ。例「1,500」「2018」「（H30）」「令和5年度」）。"""
    s = nf(line)
    if not s:
        return False
    if RE_SD_KAZU.fullmatch(s):
        return True
    # 年の字だけ：年の字（RE_YEAR）が1つ以上あり、ほかに括弧と空白と年の字の区切りの字のほかの字が無い
    return bool(RE_YEAR.search(s)) and re.sub(r"[\s()（）～~〜・、]", "", RE_YEAR.sub("", s)) == ""


def graph_ji_gyo(line):
    """続きのすぐ前と後ろに入れるグラフの字の行（単位の字が1字ずつ取り出された行。「。」を含まない3字以下の行。見出しの行を除く）。"""
    s = nf(line)
    return "。" not in s and _ji(s) <= SD_GRAPH_JI and not midashi(line)


def hanrei_gyo(line):
    """続きと続きのあいだに入れる凡例の行（「。」を含まない20字以下の行。見出しの行を除く）。"""
    s = nf(line)
    return "。" not in s and _ji(s) <= MIJIKAI_JI and not midashi(line)


def sudake_tsuzuki(lines):
    """行の並び → 数だけの行の続き（始めの行の番号, 終わりの行の番号）の並び。終わりを含む。
    数だけの行が SD_TSUZUKU 行以上続く所に、すぐ前と後ろのグラフの字の行を入れ、あいだがグラフの字の行と凡例の行だけの続きどうしを
    1つにする（SCHEMA.md 7.13）。"""
    n = len(lines)
    sd = [sudake_gyo(l) for l in lines]
    runs, i = [], 0
    while i < n:
        if not sd[i]:
            i += 1
            continue
        j = i
        while j + 1 < n and sd[j + 1]:
            j += 1
        if j - i + 1 >= SD_TSUZUKU:
            runs.append([i, j])
        i = j + 1
    for r in runs:
        while r[0] > 0 and graph_ji_gyo(lines[r[0] - 1]):
            r[0] -= 1
        while r[1] + 1 < n and graph_ji_gyo(lines[r[1] + 1]):
            r[1] += 1
    out = []
    for r in runs:
        if out and (r[0] <= out[-1][1] + 1 or all(hanrei_gyo(lines[k]) for k in range(out[-1][1] + 1, r[0]))):
            out[-1][1] = max(out[-1][1], r[1])
            continue
        out.append(list(r))
    return [tuple(r) for r in out]


def dewanai_ni_ataru(dw, shiryo, line):
    """表ではない行の表 dw（dewanai()）の行のうち、資料のページが shiryo で、line の字で始まる所に当たる行の並び。"""
    return [d for d in dw if d[0] == shiryo and sou_ji(line).startswith(d[1])]


def sudake_nokori(shiryo, lines, nokori_idx):
    """替えたあとに残る行（行の番号の並び nokori_idx。あいだの行を替えたために離れていても、つないで見る）の、数だけの行の続き →
    続きごとの行の番号の並び。表ではない行の表に当たる所は、字のまま残すので除く（SCHEMA.md 7.13）。"""
    ls = [lines[i] for i in nokori_idx]
    out = []
    for a, z in sudake_tsuzuki(ls):
        if dewanai_ni_ataru(dewanai_cache(), shiryo, ls[a]):
            continue
        out.append([nokori_idx[k] for k in range(a, z + 1)])
    return out


def dewanai():
    """表ではない行の表 teigi/hyo-dewanai.tsv（SCHEMA.md 7.13。2026-12-02）→ [(shiryo, gyo), ...]。"""
    path = os.path.join(inputs.ROOT, "teigi", "hyo-dewanai.tsv")
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    for r in rows:
        if not (r.get("shiryo") and r.get("gyo") and r.get("riyu") and r.get("kimeta")):
            raise SystemExit(f"止めた：teigi/hyo-dewanai.tsv に空の欄がある行：{r}")
    return [(r["shiryo"], sou_ji(r["gyo"])) for r in rows]


def dewanai_cache():
    if "dewanai" not in _CACHE:
        _CACHE["dewanai"] = dewanai()
    return _CACHE["dewanai"]


def sou_kara(inp, shiryo):
    """記述のページに層のファイルがあり、表もグラフも図も無い（読んで何も無かった）か。"""
    return sou_hyo_of(inp, shiryo) == []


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
    kd = kaki_dan(shiryo)
    if kd is not None:
        return "\n".join(kd)
    m = ks.RE_SHIRYO.match(shiryo)
    p = int(m.group(5))
    t = inp.doc_text(m.group(2), "text_raw") if m.group(2) else inp.pt_text(m.group(3), m.group(4), "text_raw")
    if t is None:
        return None
    pages = t.split("\f")
    return pages[p - 1] if 1 <= p <= len(pages) else None


def kaki_dan(shiryo):
    """書き写しの段落のページ → 段落の並び（1段落を1行とする。SCHEMA.md 7.13 の「書き写しの段落の記述の出し方」の表とグラフの字の
    並び）。ほかのページと、記述を出さないとき（tools/kisai.py の KAKI_DASU が偽）は None。"""
    if not (ks.KAKI_DASU and ks.kaki_page(shiryo)):
        return None
    import kakiutsushi
    m = ks.RE_SHIRYO.match(shiryo)
    return kakiutsushi.danraku(m.group(3), m.group(4), int(m.group(5))) or None


KAKI_NARABI = ("表", "グラフ")   # 並びにする、読み手の部分の印（SCHEMA.md 7.13 の「書き写しの段落の記述の出し方」）
KAKI_TAB = "mokuhyo"            # 結ぶ先の、総合計画の計画の JSON の tab（同じ所）
RE_KAKI_RAN = re.compile(r"(?:[RH][0-9]{1,2}\s*:\s*)?([△▲\-－]?[0-9][0-9,]*(?:\.[0-9]+)?)[^0-9]{0,6}")


def kaki_shu(shiryo):
    """書き写しの段落のページ → 段落ごとの読み手の部分の印（kakiutsushi.paragraphs の kind）の並び。ほかは None。"""
    if kaki_dan(shiryo) is None:
        return None
    import kakiutsushi
    m = ks.RE_SHIRYO.match(shiryo)
    return [x["kind"] for x in kakiutsushi.paragraphs(m.group(3), m.group(4), int(m.group(5)))]


def kaki_kazu(lines):
    """書き写しの並びの段落 → 並びの数の並び（SCHEMA.md 7.13 の「書き写しの段落の記述の出し方」の並びの数）。段落をタブで欄に
    分け、最初の欄が数字だけなら行の頭の番号として除き、残りの欄のうち、数の欄（頭の年の字と「:」を除いて、数で始まり、そのあとが
    数字を含まない6字以内の字だけの欄）の数。"""
    out = []
    for l in lines:
        c = unicodedata.normalize("NFKC", l).split("\t")
        if len(c) > 1 and re.fullmatch(r"[0-9]+", c[0].strip()):
            c = c[1:]
        for x in c:
            m = RE_KAKI_RAN.fullmatch(x.strip())
            if m:
                n = kazu(m.group(1).rstrip(".,"))
                if n is not None:
                    out.append(n)
    return out


def page_gyo(inp, shiryo):
    """資料のページの ID → 段落ごとの行の並び（kisai.danraku_gyo）。総合計画のページと、文字の無いページは None。
    書き写しの段落の記述を出すときの書き写しの段落のページは、段落1つを1行とした並び（kaki_dan）。"""
    k = ("gyo", id(inp), shiryo)
    if k not in _CACHE:
        kd = kaki_dan(shiryo)
        if kd is not None:
            _CACHE[k] = [[d] for d in kd]
            return _CACHE[k]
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
    kaki = kaki_dan(shiryo) is not None
    # 書き写しの段落のページは、総合計画の tab mokuhyo の表だけに結ぶ（都市計画マスタープランは結ぶ先を持たない。SCHEMA.md 7.13）
    if m and m.group(3) and (m.group(3) == ks.SOGO6 if kaki else m.group(3) != ks.SOGO6):
        pid, file, pg = m.group(3), m.group(4), int(m.group(5))
        path = f"data/plans/{pid}.json"
        text = _page_text(inp, shiryo)
        if path in inp.files(inputs.SP, "data/plans/*.json") and text:
            plan = json.loads(inp.read_text(inputs.SP, path), parse_float=str, parse_int=str)
            au = audit_block(inp, pid)
            pk = page_kazu(text)
            for t in plan["tabs"]:
                if kaki and t["id"] != KAKI_TAB:
                    continue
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



# ---- 資料の表の層（SCHEMA.md 7.13 の「資料の表の層」。2026-12-01 の依頼者の決定） ----

SOU_WARIAI = 0.8         # 範囲に入っていなければならない、表の欄（空の欄を除く）の割合
SOU_HOKA = 2             # 範囲の前と後ろの行を範囲に入れるときの、表の欄の字のほかの字の数の上限
KIHYO_DASU = ("ai2", "hito")
SEP, ATE, TSUKAU = "\x00", "\x01", "\x02"
RE_SUJI = re.compile(r"[0-9]+(?:\.[0-9]+)?")
RE_KETA = re.compile(r"[0-9.,]")


def sou_ji(s):
    """照合の字（NFKC、空白を除く。SCHEMA.md §3 の正規化）。"""
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s or ""))


def sou_gyo(line):
    """もとの資料の文字の行 → 照合の行（NFKC、空白の続く所を1つの区切りに）。"""
    return re.sub(r"\s+", SEP, unicodedata.normalize("NFKC", line)).strip(SEP)


_RE_RAN = {}


def ran_re(c):
    """欄の字 → 照合の行の中で探す正規表現（字と字の間に区切りが1つあってもよい。数字と数字の間は除く。数字で始まる欄・終わる欄は、
    前と後ろが数字・小数点・桁区切りでないこと）。"""
    if c not in _RE_RAN:
        j = sou_ji(c)
        body = re.escape(j[0])
        for a, b in zip(j, j[1:]):
            body += ("" if RE_KETA.match(a) and RE_KETA.match(b) else SEP + "?") + re.escape(b)
        if j[0].isdigit():
            body = r"(?<![0-9.,])" + body
        if j[-1].isdigit():
            body += r"(?![0-9.,]*[0-9])"
        _RE_RAN[c] = re.compile(body)
    return _RE_RAN[c]


def suji(v):
    """字 → 中の数の並び（NFKC、桁区切りを除いた整数か小数。Decimal で表記をそろえる）。"""
    out = []
    for m in RE_SUJI.finditer(unicodedata.normalize("NFKC", str(v)).replace(",", "")):
        d = decimal.Decimal(m.group(0)).normalize()
        out.append(format(d, "f"))
    return out


def _ate(gyo, tsukatta, ran):
    """照合の行の並び gyo、使った行の印 tsukatta、欄の字 ran → (欄の字の見つかった所の並び〔(始めの行, 終わりの行, 欄の字)〕,
    見つかった所を印に替えた字, 行ごとの字の始まりの位置)。長い欄の字から順に探し、見つかった所は、ほかの欄に使わない。"""
    text, starts = "", []
    for i, g in enumerate(gyo):
        starts.append(len(text))
        text += (TSUKAU * len(g) if tsukatta[i] else g) + SEP
    ate = []      # (始めの行, 終わりの行, 欄の字)
    for c in sorted(collections.Counter(ran), key=lambda c: (-len(sou_ji(c)), c)):
        def kae(m, c=c):
            ate.append((bisect.bisect_right(starts, m.start()) - 1, bisect.bisect_right(starts, m.end() - 1) - 1, c))
            return ATE * len(m.group(0))
        text = ran_re(c).sub(kae, text)
    return ate, text, starts


def sou_musubu(gyo, tsukatta, ran, koyu=None):
    """照合の行の並び gyo、前の表が使った行の印 tsukatta、表の欄の字（空の欄を除く）ran → (始めの行, 終わりの行, 範囲の中で欄の字の
    見つかった行の集まり, 行ごとの欄の字のほかの字の数) か None（SCHEMA.md 7.13 の「資料の表の層」の結び付け）。
    koyu（その表の固有の欄の字の集まり。koyu_ran）が空でなければ、範囲に固有の欄の字が1つ以上見つかることも条件にする
    （同じページの、見出しの字が同じ形の、となりの表の行に結び付けないため。2026-12-10）。"""
    if not ran:
        return None
    hitsuyo = math.ceil(SOU_WARIAI * len(ran))
    hoshii = collections.Counter(ran)
    ate, text, starts = _ate(gyo, tsukatta, ran)
    best = None
    for a in range(len(gyo)):
        if tsukatta[a]:
            continue
        for z in range(a, len(gyo)):
            if tsukatta[z]:
                break
            if best is not None and z - a >= best[1] - best[0]:
                break
            n = collections.Counter(c for la, lz, c in ate if la >= a and lz <= z)
            if sum(min(n[c], hoshii[c]) for c in hoshii) >= hitsuyo and (not koyu or any(n[c] for c in koyu)):
                best = (a, z)
                break
    if best is None:
        return None
    hoka = [sum(1 for ch in text[starts[i]:starts[i] + len(g)] if ch not in (ATE, SEP)) for i, g in enumerate(gyo)]
    ari = {i for la, lz, _ in ate for i in range(la, lz + 1)}

    def kazu_in(a, z):
        n = collections.Counter(c for la, lz, c in ate if la >= a and lz <= z)
        return sum(min(n[c], hoshii[c]) for c in hoshii)
    # 範囲の前と後ろの行は、その行で、まだ範囲に無い欄の字が増え、ほかの字が SOU_HOKA までのときだけ範囲に入れる
    # （同じ見出しの字を持つ、すぐ隣の表の行を取り込まないため）
    # 欄の字が2行にまたがる所（「2020年度」と「（R2）」など）は、またがる行をまとめて入れる
    def ireru(i, j):
        return all(not tsukatta[k] and hoka[k] <= SOU_HOKA for k in range(i, j + 1))
    a, z = best
    while True:
        na = min((la for la, lz, _ in ate if lz == a - 1), default=None)
        if na is None or not ireru(na, a - 1) or kazu_in(na, z) <= kazu_in(a, z):
            break
        a = na
    while True:
        nz = max((lz for la, lz, _ in ate if la == z + 1), default=None)
        if nz is None or not ireru(z + 1, nz) or kazu_in(a, nz) <= kazu_in(a, z):
            break
        z = nz
    return a, z, ari, hoka


def koyu_ran(inp, shiryo, t):
    """層の表 t の固有の欄の字の集まり（SCHEMA.md 7.13 の「同じページに層の表が2つ以上あるとき」。2026-12-10）。
    そのページに層の表（種類と kihyo を問わない）が2つ以上あるときだけ求め、1つのときは None。
    固有の欄の字は、t の欄の字（空を除き、重ねない）のうち、ページの全部の行（照合の行を区切りでつないだもの）で ran_re が見つかる数が
    1以上で、t の欄の中のその字の数以下のもの（ほかの表の見出しや、ページの文に同じ字が無いもの）。"""
    tables = sou_hyo_of(inp, shiryo)
    if not tables or len(tables) < 2:
        return None
    k = ("koyu", id(inp), shiryo, t["key"])
    if k not in _CACHE:
        text = SEP.join(sou_gyo(l) for g in (page_gyo(inp, shiryo) or []) for l in g)
        n = collections.Counter(c for r in t["masu"] for c in r if sou_ji(c))
        _CACHE[k] = frozenset(c for c, m in n.items() if 1 <= len(ran_re(c).findall(text)) <= m)
    return _CACHE[k]


# ---- 記述と表の対応の表 taio/kisai-hyo.tsv（SCHEMA.md 7.13 の「記述と表の対応の表」。2026-12-11 の依頼者の決定） ----

TAIO_PATH = os.path.join(os.path.dirname(HERE), "taio", "kisai-hyo.tsv")
TAIO_RETSU = ["shiryo", "hani", "n", "gyo_a", "gyo_b", "omo_a", "omo_b", "yomi", "atsukai_a", "atsukai_b", "kimari", "kimari_hi", "hiduke", "sha"]
TAIO_ATSUKAI = ("dasu", "hashi", "nokosu")   # 2回めの読み（SCHEMA.md 7.13 の (g)。2026-12-11）
TAIO_YOMI = ("一致", "分かれた")
_TAIO = {}


def gyo_ji(ns):
    """ページの行の番号の集まり → 表の字（番号の順。続いた番号は「a-z」、離れた番号は「,」でつなぐ。空は空の字）。"""
    out, ns = [], sorted(ns)
    i = 0
    while i < len(ns):
        j = i
        while j + 1 < len(ns) and ns[j + 1] == ns[j] + 1:
            j += 1
        out.append(str(ns[i]) if i == j else f"{ns[i]}-{ns[j]}")
        i = j + 1
    return ",".join(out)


def gyo_kazu(s):
    """表の字 → ページの行の番号の集まり（gyo_ji の逆）。形が違えば ValueError。"""
    out = set()
    for p in (s.split(",") if s else []):
        a, _, z = p.partition("-")
        a, z = int(a), int(z or a)
        if not 1 <= a <= z:
            raise ValueError(s)
        out.update(range(a, z + 1))
    if s and gyo_ji(out) != s:
        raise ValueError(s)
    return out


def kijutsu_gyo(inp, shiryo, hani):
    """資料のページの ID と段落の範囲 → 記述の行の (ページの行の番号〔1から〕, 行の字) の並び。ページの文字が無ければ None。
    ページの行の番号は、page_gyo の段落の行を、ページの頭から順に数えたもの（読み手に渡した材料の番号と同じ）。"""
    pg = page_gyo(inp, shiryo)
    if pg is None:
        return None
    a_, _, z_ = hani.partition("-")
    a, z = int(a_), int(z_ or a_)
    if not 1 <= a <= z <= len(pg):
        return None
    no = sum(len(g) for g in pg[:a - 1])
    out = []
    for g in pg[a - 1:z]:
        for l in g:
            no += 1
            out.append((no, l))
    return out


def kijutsu_sha(gyo):
    """kijutsu_gyo の並び → 行の番号と字の sha256 の頭16字（入力の版が変わって行の番号がずれたことを見つけるため）。"""
    return hashlib.sha256("\n".join(f"{no}\t{l}" for no, l in gyo).encode("utf-8")).hexdigest()[:16]


def taio_read(path=TAIO_PATH):
    """対応の表の行の並び（ファイルが無ければ空）。形の検査は taio_kensa。"""
    if path not in _TAIO:
        if not os.path.exists(path):
            _TAIO[path] = []
        else:
            with open(path, encoding="utf-8", newline="") as f:
                r = csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
                if r.fieldnames != TAIO_RETSU:
                    raise SystemExit(f"止めた：{path} の列が {TAIO_RETSU} でない（{r.fieldnames}）")
                _TAIO[path] = list(r)
    return _TAIO[path]


def taio_kijutsu(path=TAIO_PATH):
    """対応の表 → (資料のページの ID, 段落の範囲) → dict(yomi（記述の全部の行が一致なら「一致」、ほかは「分かれた」）,
    hyo（表の番号 → 2人の読みの中身の行の集まり。一致の記述だけ）, omo（2人とも omo とした表の番号の集まり）, gyo（行の並び）,
    taisho（2回めの読みの対象か。taisho_ka）, atsukai（表の番号 → (a の扱い, b の扱い)。読みのある行だけ）,
    yomi2（2回めの読み：None〔読みが無い〕、「一致」、「分かれた」）)。"""
    k = ("taio", path)
    if k not in _TAIO:
        out = {}
        for r in taio_read(path):
            d = out.setdefault((r["shiryo"], r["hani"]), dict(yomi="一致", hyo={}, omo=set(), gyo=[], atsukai={}, kimari={}))
            d["gyo"].append(r)
            if r["yomi"] != "一致":
                d["yomi"] = "分かれた"
            if r["n"]:
                d["hyo"][int(r["n"])] = gyo_kazu(r["gyo_a"])
                if r["omo_a"] and r["omo_b"]:
                    d["omo"].add(int(r["n"]))
                if r["atsukai_a"] or r["atsukai_b"]:
                    d["atsukai"][int(r["n"])] = (r["atsukai_a"], r["atsukai_b"])
                    if r["kimari"]:
                        d["kimari"][int(r["n"])] = r["kimari"]
        for d in out.values():
            d["taisho"] = taisho_ka(d["gyo"])
            # 2回めの読みの扱い：2人が一致した扱いか、分かれた表に依頼者の決まりを適用した扱い（SCHEMA.md 7.13 の (g)）
            d["kettei"] = {n: (d["kimari"][n] if a != b and n in d["kimari"] else a if a == b else None) for n, (a, b) in d["atsukai"].items()}
            d["yomi2"] = (None if not d["atsukai"] else "一致" if all(a == b for a, b in d["atsukai"].values())
                          else "決まりを適用" if all(v is not None for v in d["kettei"].values()) else "分かれた")
            if d["yomi"] != "一致":
                d["hyo"], d["omo"] = {}, set()
        _TAIO[k] = out
    return _TAIO[k]


def taisho_ka(rs):
    """記述の対応の表の行の並び → 2回めの読み（SCHEMA.md 7.13 の (g)）の対象か：2人のどちらかが中身の行を書いた表が2つ以上あるか、
    1つで、2人ともその表を omo としていない。"""
    g = [r for r in rs if r["n"] and (r["gyo_a"] or r["gyo_b"])]
    return len(g) >= 2 or (len(g) == 1 and not (g[0]["omo_a"] and g[0]["omo_b"]))


def dasu_hyo(d):
    """対応の表の記述の記録 → (出す表の番号の集まり, 端の表〔2人とも hashi〕の番号の集まり)、または計算で出すときは None
    （SCHEMA.md 7.13 の (g)）。1回めの読みが分かれた記述、2回めの読みの対象で読みが無いか分かれた記述は None。対象でない記述は、
    2人とも omo とした表を出す。"""
    if d["yomi"] != "一致":
        return None
    if not d["taisho"]:
        return set(d["omo"]), set()
    if d["yomi2"] not in ("一致", "決まりを適用"):
        return None
    return ({n for n, v in d["kettei"].items() if v == "dasu"}, {n for n, v in d["kettei"].items() if v == "hashi"})


KIGO = re.compile(r"[■□●○◆◇※・【】『』「」（）()〔〕［］\[\]<>＜＞\s:：、，,。．.%％\-－ー―〜~～／/|★☆＊*]")


def oou_ji(tabs):
    """表組で出す層の表の並び → 表に出る字（欄の字、題〔無ければ上の見出し〕、単位、注、出す矢印の字）を、記号を除いてつないだもの。"""
    parts = []
    for t in tabs:
        parts += [c for r in t["masu"] for c in r] + [t["dai"] or t.get("ue_no_midashi") or "", t["tani"]] + list(t["chu"])
        parts += [a for a, _ in t.get("yajirushi", [])]
    return KIGO.sub("", nf("".join(parts)))


def oou(line, zen):
    """行の字が、表に出る字（oou_ji）にあるか（SCHEMA.md 7.13 の (f) の A の (i)）：行を空白、コロン、読点で分け、記号を除いた字の
    どれもが zen の中にある。記号だけの行は真。"""
    toks = [KIGO.sub("", t) for t in re.split(r"[\s:：、]+", nf(line))]
    return all(t in zen for t in toks if t)

def _page_ji(inp, pid, name, page, layer):
    t = inp.pt_text(pid, name, layer)
    if t is None:
        return ""
    pages = t.split("\f")
    return pages[page - 1] if 1 <= page <= len(pages) else ""


def sou_hyo_of(inp, shiryo):
    """資料のページの ID → そのページの資料の表の層の表の並び（層の n の順）。層にファイルが無ければ None。
    表ごとに dict(key（計画、ファイル名、ページ、n）, shurui, kihyo, dai（題。無ければすぐ上の見出し）, tani, chu, masu, ketsugo（無ければ []）,
    mg（見出しの行の数）, mr（見出しの列の数）, mitei（読みを確定できなかった欄の (行, 列) の集まり）, tsuzuku, tsuzuki, gazo（画像のパス。無ければ空）,
    page, suji（欄の中の数の集まり）, yajirushi（人が確認したスケジュールの矢印の (矢印の字, 期間の字) の並び。yajirushi_hito））。出す前に、欄の字・題・単位・注が、そのページのもとの資料の文字にあることを確認し、無ければ止まる。"""
    k = ("sou", id(inp), shiryo)
    if k in _CACHE:
        return _CACHE[k]
    m = ks.RE_SHIRYO.match(shiryo)
    out = None
    if m and m.group(3):
        pid, name, page = m.group(3), m.group(4), int(m.group(5))
        path = f"data/hyo/{pid}/{name}-p{page}.json"
        if path in inp.files(inputs.SP, "data/hyo/*/*.json"):
            d = json.loads(inp.read_text(inputs.SP, path))
            gazo = inp.files(inputs.SP, "data/hyo_gazo/*/*.png")
            moji = sou_ji(_page_ji(inp, pid, name, page, "text")) + "\n" + sou_ji(_page_ji(inp, pid, name, page, "text_raw"))
            out = []
            for h in d["hyo"]:
                mitei = {(n["gyo"], n["retsu"]) for n in h.get("note", [])
                         if (n["shu"] == "wakare" and not n.get("saiyo")) or n["shu"] == "moji_nashi"}
                masu = h.get("masu") or []
                nai = [v for v in [h.get("dai", ""), h.get("ue_no_midashi", ""), h.get("tani", "")] + list(h.get("chu", []))
                       + [c for r in masu for c in r] if sou_ji(v) and sou_ji(v) not in moji]
                if nai:
                    raise SystemExit(f"止めた：資料の表の層の字が、もとの資料の文字に無い（{path} の表 {h['n']}：{nai[:3]}）")
                yajirushi = yajirushi_hito(h, moji, path)
                g = f"data/hyo_gazo/{pid}/{name}-p{page}-{h['n']}.png"
                mg = h.get("midashi_gyo")
                out.append(dict(key=(pid, name, page, h["n"]), shurui=h["shurui"], kihyo=h["kihyo"],
                                dai=h.get("dai") or h.get("ue_no_midashi") or "", tani=h.get("tani", ""), chu=list(h.get("chu", [])),
                                masu=masu, ketsugo=h.get("ketsugo") or [], mg=1 if mg is None else mg,
                                mr=h.get("midashi_retsu") or 0, mitei=mitei, tsuzuku=bool(h.get("tsuzuku")),
                                tsuzuki=bool(h.get("tsuzuki")), gazo=g if g in gazo else "", page=page, yajirushi=yajirushi,
                                suji={n for r in masu for c in r for n in suji(c)},
                                # 範囲の前と後ろの行を入れるときだけに使う数：欄の数に、読みが分かれた欄の2人の読みと、取り出した文字に
                                # 無かった欄の読みの数を足したもの（SCHEMA.md 7.13。2026-12-02）
                                suji_hani={n for r in masu for c in r for n in suji(c)}
                                | {n for x in h.get("note", []) if "gyo" in x for f in ("a", "b", "ji") for n in suji(x.get(f) or "")}))
    _CACHE[k] = out
    return out


RE_YAJIRUSHI = re.compile(r"矢印の字：(.+)（([^（）]+?)）")
RE_KIKAN = re.compile(r"(.+?)から(.+)")


def yajirushi_hito(h, moji, path):
    """層の表 h → 人が確認したスケジュールの矢印の読み（note の yajirushi のうち yomite が hito のもの）の (矢印の字, 期間の字) の並び
    （note の並びのまま。SCHEMA.md 7.13 の「スケジュールの矢印」。2026-12-11）。ji の形が違うか、期間の年度の字がその表の欄の字に無いか、
    矢印の字がそのページのもとの資料の文字 moji（sou_ji にした text と text_raw）に無ければ止まる。読み手 a・b の読みは使わない。"""
    ran = {sou_ji(c) for r in (h.get("masu") or []) for c in r if sou_ji(c)}
    out = []
    for n in h.get("note", []):
        if n.get("shu") != "yajirushi" or n.get("yomite") != "hito":
            continue
        m = RE_YAJIRUSHI.fullmatch(n.get("ji", ""))
        if not m:
            raise SystemExit(f"止めた：スケジュールの矢印の読みの形が違う（{path} の表 {h['n']}：{n.get('ji')!r}）")
        ji, kikan = m.group(1), m.group(2)
        k = RE_KIKAN.fullmatch(kikan)
        nendo = [k.group(1), k.group(2)] if k else [kikan]
        nai = [y for y in nendo if sou_ji(y) not in ran]
        if nai:
            raise SystemExit(f"止めた：スケジュールの矢印の年度の字が、表の欄の字に無い（{path} の表 {h['n']}：{nai}）")
        if sou_ji(ji) not in moji:
            raise SystemExit(f"止めた：スケジュールの矢印の字が、もとの資料の文字に無い（{path} の表 {h['n']}：{ji!r}）")
        out.append((ji, kikan))
    return out


RE_MEMORI = re.compile(r"([0-9][0-9,.]*)([^\s0-9]{0,3})")


def memori(line):
    """グラフの軸の目盛りの行か（数と単位〔数字のあとの字が3字まで〕だけが3つ以上、小さい順に続き、「。」を含まない。例「0人5,000人10,000人」）。"""
    s = unicodedata.normalize("NFKC", line).strip()
    if not s or "。" in s or not re.fullmatch(r"(?:[0-9][0-9,.]*[^\s0-9]{0,3}\s*)+", s):
        return False
    ns = []
    for m in RE_MEMORI.finditer(s):
        try:
            ns.append(float(m.group(1).replace(",", "").rstrip(".")))
        except ValueError:
            return False
    return len(ns) >= 3 and all(a < b for a, b in zip(ns, ns[1:]))


def mitei_ooi(t):
    """見出しより下の欄（空でない欄と、読みを確定できなかった欄）の半分以上が、読みを確定できなかった欄か。"""
    mg = max(0, min(t["mg"], len(t["masu"])))
    hon = [(r, c) for r in range(mg, len(t["masu"])) for c in range(len(t["masu"][r]))
           if t["masu"][r][c] != "" or (r, c) in t["mitei"]]
    return bool(hon) and 2 * sum(1 for rc in hon if rc in t["mitei"]) >= len(hon)


def dasu_sou(t):
    """層の表のうち、表組にしてよいもの（kihyo が ai2 か hito で、欄を持つ）。"""
    return t["kihyo"] in KIHYO_DASU and bool(t["masu"]) and any(sou_ji(c) for r in t["masu"] for c in r)


HANI_JI_SAISHO = 4   # 題・単位・注の字の行として範囲に入れる行の、空白を除いた字の数の最小（SCHEMA.md 7.13。2026-12-02）


def hani_ni_ireru(line, t, kazu=True):
    """範囲の前と後ろの行を、表 t の範囲に入れるか（SCHEMA.md 7.13 の「範囲の前と後ろの、表の数の行と、題・単位・注の字の行」）。
    (1) 数が1つ以上あり、すべて t の欄の中の数にあり、「。」と「、」を含まず、助詞の字が1字以下の行（文の切れ端を表に入れないため）。(2) 空白を除いた字が4字以上で、t の題・すぐ上の見出し・単位・注の
    どれかの字の中にある行。"""
    s = nf(line)
    ns = suji(s)
    if kazu and ns and "。" not in s and "、" not in s and len(JOSHI.findall(s)) <= OOI_JOSHI and all(n in t.get("suji_hani", t["suji"]) for n in ns):
        return True
    j = sou_ji(line)
    return len(j) >= HANI_JI_SAISHO and any(j in sou_ji(v) for v in [t["dai"], t["tani"]] + t["chu"] if sou_ji(v))


KAKERU_HOKA = 3   # 範囲を広げるときにはさんでよい、kakeru_gyo に当たらない「。」の無い行の数の上限（2026-12-02）


def kakeru_gyo(line):
    """範囲の前と後ろの行を入れるとき、あいだにはさんでよい行（「。」と「、」を含まず、助詞の字が1字以下の、20字以下の行）。"""
    s = nf(line)
    return "。" not in s and "、" not in s and len(JOSHI.findall(s)) <= OOI_JOSHI and _ji(s) <= MIJIKAI_JI


def dasanai_hyo(t):
    """層の表かグラフで、表組で出すものに当たらないもの（SCHEMA.md 7.13 の「表組にしない表のあるページ」）。"""
    return t["shurui"] in ("hyo", "graph") and not dasu_sou(t)


def kazu_nashi(t):
    """数の無い表（欄に数字が1つも無い）。"""
    return not any(re.search(r"[0-9]", unicodedata.normalize("NFKC", c)) for r in t["masu"] for c in r)


def kumi_suji(b):
    """計画の JSON の表（kouho の要素）→ 中の数の集まり（head と rows）。"""
    return {n for c in b["head"] + [c for r in b["rows"] for c in r] for n in suji(c)}


def awase(inp, shiryo, t, tables):
    """層の表 t と、同じページの計画の JSON の照合済みの表との関係 → (同じ表を指すブロックの並び, 一致するか)。
    ブロックの数の半分以上が t の欄の数にあれば同じ表を指す。一致は、同じ表を指すブロックの全部で、数がどれも、ページの層の表の欄の数にあること。"""
    zen = set().union(*[x["suji"] for x in tables if x["masu"]]) if tables else set()
    onaji = []
    for b in kouho(inp, shiryo):
        bn = kumi_suji(b)
        if bn and len(bn & t["suji"]) * 2 >= len(bn):
            onaji.append((b, bn <= zen))
    return [b for b, _ in onaji], all(ok for _, ok in onaji)


def midashi_hitotsu(t, mitei_ji=""):
    """層の表 → (Markdown の見出しの並び, 行の並び, 右寄せの並び)。見出しの行が2行以上なら、列ごとに上の行から、その欄の字（結合に覆われた
    欄は結合の左上の欄の字）を、空の字とすぐ前と同じ字を除いて「／」でつなぐ。読みを確定できなかった欄は mitei_ji。"""
    masu = t["masu"]
    n = len(masu[0])
    mg = max(0, min(t["mg"], len(masu)))
    ue = {}
    for r0, c0, nr, nc in t["ketsugo"]:
        for r in range(r0, r0 + nr):
            for c in range(c0, c0 + nc):
                ue[(r, c)] = (r0, c0)

    def ji(r, c):
        return mitei_ji if (r, c) in t["mitei"] else masu[r][c]
    head = []
    for c in range(n):
        parts = []
        for r in range(mg):
            r0, c0 = ue.get((r, c), (r, c))
            v = ji(r0, c0)
            if v and (not parts or parts[-1] != v):
                parts.append(v)
        head.append("／".join(parts))
    rows = [[ji(r, c) for c in range(n)] for r in range(mg, len(masu))]
    migi = []
    for c in range(n):
        col = [masu[r][c] for r in range(mg, len(masu)) if masu[r][c] != "" and (r, c) not in t["mitei"]]
        migi.append(bool(col) and all(kazu(v) is not None for v in col))
    return head, rows, migi


def bun_ran(t):
    """層の表 → 文の欄（「。」のある欄）の字（照合の字）の並び（対応の表で決めた記述で、欄の文の一部の行を字のまま残すため。
    SCHEMA.md 7.13 の「出す表の決め方」の (c)。2026-12-11）。"""
    return [sou_ji(c) for r in t["masu"] for c in r if "。" in nf(c)]


def gazo_jouhou(t):
    return dict(path=t["gazo"], shurui=t["shurui"], dai=t["dai"], page=t["page"], key=t["key"])


class Bunkatsu:
    """記述1つを替えた形。paras は、記述の段落ごとの部分の並び。部分は、字（str）、("hyo", 表の番号, 初めてか)、("link", 画像の並び)。
    hyo は、出す表の並び（初めて出す順）。計画の JSON の表は kouho の要素、資料の表の層の表は sou_hyo_of の要素に kind="sou" と
    icchi（照合済みのデータとも一致したか）を足したもの。nokori は、替えずに残った行の続く所ごとの、行の並び。
    sou は、層のファイルがあるページか。awanai は、計画の JSON の表と数が合わずに文にした層の表の並び（(表, ブロックの並び)）。
    sou_ran は、層の表を出した範囲ごとの (表, 範囲の行の並び)、link_ran は、層のあるページで文にした字の並びの行の並び（検査と報告）。
    mitei_ooi は、未確定の欄が多いので文にした層の表の並び、memori は、範囲に入れたグラフの軸の目盛りの行の数。"""

    def __init__(self, paras, hyo, n_link, n_hyo_narabi, nokori, kawatta, sou=False, awanai=(), sou_ran=(), link_ran=(),
                 mitei_ooi=(), memori=0):
        self.paras, self.hyo, self.n_link, self.n_hyo_narabi, self.nokori = paras, hyo, n_link, n_hyo_narabi, nokori
        self.kawatta, self.sou, self.awanai, self.sou_ran = kawatta, sou, list(awanai), list(sou_ran)
        self.link_ran, self.mitei_ooi, self.memori = list(link_ran), list(mitei_ooi), memori
        self.hani, self.dasanai, self.hani_gyo, self.page, self.ran_idx = 0, 0, [], 0, {}   # 範囲の前と後ろに入れた行の数、表組にしない表のあるページで文にした数の多い行の続きの数
        self.link_matometa = 0   # 続いたので1つにした、もとの資料のページへの文の数（link_matome。2026-12-03）
        self.sudake = 0   # 並びと同じに扱った、数だけの行の続きの数（SCHEMA.md 7.13。2026-12-03）
        self.kaki_kekka = []   # 書き写しの並びごとの、計画の JSON の表に結べたか（SCHEMA.md 7.13 の「書き写しの段落の記述の出し方」）
        self.koyu = {}    # 層の表の key → 固有の欄の字の集まりか None（koyu_ran。検査で ran_dake を同じ条件で見るため。2026-12-10）
        self.taio = None  # 対応の表の記録：None（記録が無い）、「一致」、「分かれた」（taio_kijutsu。2026-12-11）
        self.dasu = None  # 対応の表で決めた、出す表の番号の集まり（一致の記述だけ。dasu_hyo）
        self.taio_link = []   # 対応の表で出す表のうち、表組にしてよい表でないので文にした表
        self.bun_nokosu = []  # 対応の表で決めた記述で、字のまま残した欄の文の一部の行（検査で、数の多い行の続きとして見ない）
        self.maji = []        # 対応の表で決めた記述で、どの表の中身ともされず、表の欄の字だけでできていたので除いた行
        self.modoshi = []     # 対応の表で決めた記述で、表組の表に字が無いので引用に残した行（(f) の A）
        self.taio_keisan = False   # 対応の表の出す表が表組にできないので、計算で出した記述か（(f) の D）
        self.yomi2 = None          # 2回めの読み（(g)）：対象でなければ None、「一致」、「分かれた」、読みが無ければ None
        self.gyo_nokoru, self.gyo_ii, self.gyo_iii, self.lines = set(), set(), set(), []


def link_matome(paras):
    """段落ごとの部分の並び → もとの資料のページへの文（("link", 画像の並び)）が、あいだに字も表も置かずに続く所を、1つにした並び
    （SCHEMA.md 7.13 の「もとの資料のページを示す文が続く所」。2026-12-03）。段落の区切りをまたいでも続くとみる（応答と画面では、
    あいだに改行だけが入るため）。まとめた文の画像の並びは、続いた文の画像を順につないだもの（同じ表の画像は1回）。
    空の字の部分は、字とみない（そのまま残す）。段落の数は変えない（あとの段落が空になることがある）。"""
    out = [[] for _ in paras]
    mae = None   # 直前の、字も表も置かずに続いている文の (段落の番号, 部分の番号)
    for pi, p in enumerate(paras):
        for g in p:
            if isinstance(g, str):
                if g != "":
                    mae = None
                out[pi].append(g)
            elif g[0] == "link":
                if mae is not None:
                    a, b = mae
                    gz = out[a][b][1] + tuple(gg for gg in g[1] if gg["key"] not in {h["key"] for h in out[a][b][1]})
                    out[a][b] = ("link", gz)
                    continue
                out[pi].append(g)
                mae = (pi, len(out[pi]) - 1)
            else:
                mae = None
                out[pi].append(g)
    return out


def link_tsuzuki(paras):
    """段落ごとの部分の並び → link_matome でまとめられる文の数（まとめる前の文の数 − まとめたあとの文の数。検査と報告）。"""
    n = lambda ps: sum(1 for p in ps for g in p if isinstance(g, tuple) and g[0] == "link")
    return n(paras) - n(link_matome(paras))


def bunkatsu(inp, x):
    """記述（tools/kisai.py の kijutsu の要素）→ Bunkatsu。指標の表の記述と、総合計画と、文字の無いページは None。
    もとの資料のページへの文が続く所は、1つにする（link_matome。替えた並びの数 n_link は変えない）。"""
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
    tables = sou_hyo_of(inp, x["source"])
    if tables is None:
        r = bunkatsu_keikaku(inp, x, gyo, flat, lines, tables)
    else:
        offset = sum(len(g) for g in pg[:int(a_) - 1])
        d = taio_kijutsu().get((x["source"], x["hani"]))
        dh = dasu_hyo(d) if d else None
        dasu, hashi = dh if dh else (None, set())
        keisan, kinshi = False, frozenset()
        if dasu is not None:
            byn = {t["key"][3]: t for t in tables}
            # 出す表に表組にできない表があれば、対応の表を使わず計算で出す。2人とも1回めの読みでこの記述に行が無いとした表
            # （対応の表に行の無い表）は、計算で結び付けない（SCHEMA.md 7.13 の (f) の D）
            if any(not dasu_sou(byn[n]) or mitei_ooi(byn[n]) or (lambda o: bool(o[0]) and not o[1])(awase(inp, x["source"], byn[n], tables))
                   for n in dasu):
                dasu, keisan = None, True
                kinshi = frozenset(set(byn) - {int(r["n"]) for r in d["gyo"] if r["n"]})
        r = bunkatsu_sou(inp, x, gyo, flat, lines, tables, page_ran=lambda: sou_page_ran(inp, x, pg, tables), offset=offset,
                         taio=None if dasu is None else (d, dasu, hashi), kinshi=kinshi)
        r.taio, r.dasu, r.taio_keisan = (d["yomi"] if d else None), dasu, keisan
        r.yomi2 = d["yomi2"] if d and d["taisho"] else None
    r.link_matometa = link_tsuzuki(r.paras)
    r.paras = link_matome(r.paras)
    _CACHE[k] = r
    return r


PAGE_RAN_SAISHO = 2   # ページの全部の行で決めた範囲を使うときの、記述の行のうち表の欄の字を含む行の数の最小（見出しの行1つだけで表を出さない）


def sou_page_ran(inp, x, pg, tables):
    """記述のページの全部の行で決めた、層の表の範囲（表の key → ページの行の番号の集まり）（SCHEMA.md 7.13 の「記述が表の一部だけを
    含むとき」。2026-12-02）。"""
    k = ("pr", id(inp), x["source"])
    if k not in _CACHE:
        flat = [(pi, l) for pi, g in enumerate(pg) for l in g]
        r = bunkatsu_sou(inp, dict(x, hani=f"1-{len(pg)}"), pg, flat, [l for _, l in flat], tables)
        _CACHE[k] = r.ran_idx
    return _CACHE[k]


def _kumitate(gyo, flat, kind, skip, nokosu=()):
    """行の並びと、行の番号 → 部分の並び（kind）、除く行（skip）から、段落ごとの部分の並びと、残った行の続く所を作る。
    nokosu は、除く行のうち、字のまま残す行（表の範囲の中の文の行）。"""
    paras = [[] for _ in gyo]
    nokori, cur = [], []
    kireta = False   # 前の行を除いたか（除いた行の前と後ろの字は、別の部分にする。もとの資料の字にその順にあることを照合するため）
    for li, (pi, l) in enumerate(flat):
        if li in kind:
            paras[pi].extend(kind[li])
        if li in skip and li not in nokosu:
            if cur:
                nokori.append(cur)
                cur = []
            kireta = True
            continue
        cur.append(l)
        if paras[pi] and isinstance(paras[pi][-1], str) and not kireta:
            paras[pi][-1] += l
        else:
            paras[pi].append(l)
        kireta = False
    if cur:
        nokori.append(cur)
    if len(flat) in kind and paras:   # 記述の終わりに置く部分（対応の表で、行の無い表を出すとき。2026-12-11）
        paras[-1].extend(kind[len(flat)])
    return paras, nokori


def bunkatsu_keikaku(inp, x, gyo, flat, lines, _tables):
    """層のファイルの無いページ：照合の済んだ計画の表か、もとの資料のページへの文（SCHEMA.md 7.13 の「表とグラフの字の並び」）。
    書き写しの段落のページは、読み手の【表】【グラフ】の段落の続きを並びにし、残りの行に、いつもの並びの決まりを用いる（SCHEMA.md 7.13 の
    「書き写しの段落の記述の出し方」）。"""
    shu = kaki_shu(x["source"])
    kaki_ns = []
    if shu is not None:
        a0 = int(x["hani"].partition("-")[0])
        cur = []
        for i in range(len(lines)):
            if shu[a0 - 1 + i] in KAKI_NARABI:
                cur.append(i)
            elif cur:
                kaki_ns.append(cur)
                cur = []
        if cur:
            kaki_ns.append(cur)
    kaki_i = {i for g in kaki_ns for i in g}
    ns = []
    for a, z in narabi(lines):
        cur = []
        for i in range(a, z + 1):
            if i in kaki_i:
                if cur:
                    ns.append((cur[0], cur[-1]))
                cur = []
            else:
                cur.append(i)
        if cur:
            ns.append((cur[0], cur[-1]))
    cands = kouho(inp, x["source"])
    kind = {}   # 並びの始めの行 → 部分の並び
    skip = set()
    shown = []
    n = dict(link=0, hyo=0)
    kaki_kekka = []   # 書き写しの並びごとの、結べたか（検査の報告）

    def dasu(gi, kk=False):
        """並び（行の番号の並び gi）を、照合の済んだ計画の表か、もとの資料のページへの文にする。kk は書き写しの並び。"""
        a = gi[0]
        skip.update(gi)
        tk = kaki_kazu([lines[i] for i in gi]) if kk else narabi_kazu([lines[i] for i in gi])
        idx, mae = musubu(tk, cands, shown)
        if kk:
            kaki_kekka.append(bool(idx))
        if idx:
            segs = []
            for i in idx:
                segs.append(("hyo", i, i not in shown))
                if i not in shown:
                    shown.append(i)
            kind[a] = segs
            n["hyo"] += 1
        else:
            kind[a] = [("link", ())]
            n["link"] += 1
    for gi, kk in sorted([(g, True) for g in kaki_ns] + [(list(range(a, z + 1)), False) for a, z in ns]):
        dasu(gi, kk)
    # 替えたあとに残る行の、数だけの行の続きも、並びと同じに扱う（SCHEMA.md 7.13。2026-12-03）
    sd = sudake_nokori(x["source"], lines, [i for i in range(len(lines)) if i not in skip])
    for gi in sd:
        dasu(gi)
    paras, nokori = _kumitate(gyo, flat, kind, skip)
    r = Bunkatsu(paras, [cands[i] for i in shown], n["link"], n["hyo"], nokori, bool(ns) or bool(sd) or bool(kaki_ns))
    r.sudake = len(sd)
    r.kaki_kekka = kaki_kekka
    # 表の番号を、出す表の並び（hyo）の番号に替える
    pos = {i: j for j, i in enumerate(shown)}
    r.paras = [[(s[0], pos[s[1]], s[2]) if isinstance(s, tuple) and s[0] == "hyo" else s for s in p] for p in paras]
    return r


def bunkatsu_sou(inp, x, gyo, flat, lines, tables, page_ran=None, offset=0, taio=None, kinshi=frozenset()):
    """層のファイルのあるページ（SCHEMA.md 7.13 の「資料の表の層」）：層の表に結び付いた範囲は、層の表の表組か（計画の JSON の表と数が
    合わないか、未確定の欄が多ければ）もとの資料のページへの文。残りの字の並びは、照合の済んだ計画の表か、もとの資料のページへの文。
    taio（(対応の表の記録, 出す表の番号の集まり)。2人の読みが一致した記述だけ）があれば、表の範囲は計算で決めず、2人の読みの行で決める
    （SCHEMA.md 7.13 の「記述と表の対応の表」。2026-12-11）。"""
    sg = [sou_gyo(l) for l in lines]
    tsukatta = [False] * len(lines)
    kind, skip, nokosu = {}, set(), set()
    hyo, awanai, sou_ran, deta_gazo, link_ran, ooi = [], [], [], set(), [], []
    n_link = n_hyo = n_memori = n_hani = n_dasanai = n_page = 0
    hani_gyo = []
    mochi = [None] * len(lines)   # 行 → その行を範囲に入れた層の表の、sou_ran の番号
    hani = []                     # sou_ran の番号 → [始めの行, 終わりの行]
    deta_sou = []
    taio_link = []                # 対応の表で出す表のうち、表組にしてよい表でないので、もとの資料のページへの文にした表

    def kimeru(t, m, idx=None, bun_nokosu=frozenset()):
        """表 t を、結び付けた範囲 m（sou_musubu の形）で出す形にする。idx（行の番号の並び）があれば、範囲は idx の行だけ
        （対応の表の2人の読みの行。グラフの軸の目盛りの行を足さない）。bun_nokosu は、範囲の中で字のまま残す、欄の文の一部の行。"""
        nonlocal n_link, n_hyo, n_memori
        a, z, ari, _ = m
        # 範囲のすぐ前と後ろの、グラフの軸の目盛りの行も範囲に入れる
        while idx is None and a > 0 and not tsukatta[a - 1] and memori(lines[a - 1]):
            a -= 1
            n_memori += 1
        while idx is None and z + 1 < len(lines) and not tsukatta[z + 1] and memori(lines[z + 1]):
            z += 1
            n_memori += 1
        k = len(sou_ran)
        for i in (range(a, z + 1) if idx is None else idx):
            if mochi[i] is not None:
                continue   # ページの全部の行で決めた範囲（あとで見る）のあいだにある、ほかの表の範囲の行は、その表のまま（2026-12-10）
            tsukatta[i] = True
            mochi[i] = k
            skip.add(i)
            if (i not in ari and _shu1(lines[i]) == BUN and not kazu_ooi(lines[i])) or i in bun_nokosu:
                nokosu.add(i)
        hani.append([a, z])
        sou_ran.append((t, [lines[i] for i in (range(a, z + 1) if idx is None else idx) if mochi[i] == k and i not in nokosu]))
        onaji, icchi = awase(inp, x["source"], t, tables)
        if (onaji and not icchi) or mitei_ooi(t):
            if mitei_ooi(t):
                ooi.append(t)
            else:
                awanai.append((t, onaji))
            g = (gazo_jouhou(t),) if t["gazo"] else ()
            deta_gazo.update(gg["key"] for gg in g)
            kind[a] = [("link", g)]
            n_link += 1
            return
        hyo.append(dict(t, kind="sou", icchi=bool(onaji)))
        deta_sou.append(t)
        deta_gazo.add(t["key"])
        kind[a] = [("hyo", len(hyo) - 1, True)]
        n_hyo += 1
    def kimeru_taio(taio):
        """対応の表で2人の読みが一致した記述（SCHEMA.md 7.13 の「出す表の決め方」）：出す表（dasu）は、2人の読みの中身の行を範囲にして、
        上の kimeru で出す（範囲の中の文の行のうち、欄の字が欄ごと見つからない行は、字のまま残す）。出さない表の中身の行は、引用から
        除き、表も文も置かない。中身の行の無い出す表（本文の文が指す表）は、記述の終わりに出す。表組にしてよい表（dasu_sou）で
        なければ、範囲をもとの資料のページへの文にする。表の並びは、中身の行の始めの順。"""
        d, dasu, hashi = taio
        byn = {t["key"][3]: t for t in tables}
        idxs = {n: sorted(no - offset - 1 for no in g) for n, g in d["hyo"].items()}
        for n in sorted(set(idxs) | dasu, key=lambda n: (idxs[n][0] if idxs.get(n) else len(lines), n)):
            idx = idxs.get(n) or []
            if n not in dasu:
                # 出さない表の行は、端の行だけの表（となりの表）の行だけを除く（(f) の A の (ii)）。ほかは字のまま残す
                if n in hashi:
                    for i in idx:
                        tsukatta[i] = True
                        skip.add(i)
                        nozoku_ii.add(i)
                continue
            t = byn[n]   # 表組にしてよい表（表組にできない表があれば、bunkatsu が計算で出す。(f) の D）
            if not idx:
                hyo.append(dict(t, kind="sou", icchi=bool(awase(inp, x["source"], t, tables)[0])))
                deta_sou.append(t)
                deta_gazo.add(t["key"])
                kind.setdefault(len(lines), []).append(("hyo", len(hyo) - 1, True))
                sou_ran.append((t, []))
                hani.append([len(lines), len(lines)])
                continue
            ari, bun_zen = set(), set()
            br = bun_ran(t)
            for la, lz, c in _ate(sg, [i not in set(idx) for i in range(len(lines))],
                                  [c for r in t["masu"] for c in r if sou_ji(c)])[0]:
                ari.update(range(la, lz + 1))
                if sou_ji(c) in br:
                    bun_zen.update(range(la, lz + 1))
            # 欄の文（「。」のある欄）の一部だけが記述にある行は、字のまま残す（欄の文の全部が記述にある行は、表の字として除く）。
            # 欄の文の一部だけが記述にある行とは、ページの全部の行で、その欄の文が見つかった所に入り、その所が記述の行の外にも
            # かかる行（2026-12-11。縦書きの1字ずつの行のように、欄の文がページの行で見つからない行と、欄の文の字の中にあるだけの
            # 行〔「①」が NFKC で「1」になる番号の欄の「1」の行など〕は、残さない）
            bun_nokosu = {i for i in idx if i not in bun_zen and sou_ji(lines[i]) and i + offset in bun_page(t)}
            bun_nokosu_zen.update(bun_nokosu)
            kimeru(t, (idx[0], idx[-1], ari, None), idx=idx, bun_nokosu=bun_nokosu)

    def bun_page(t):
        """表 t → ページの行の番号（0から）のうち、欄の文（「。」のある欄）が見つかった所の行で、その所が記述の行の外にもかかるもの。"""
        k = ("bp", id(inp), x["source"], t["key"], offset, len(lines))
        if k not in _CACHE:
            pgl = [l for g in (page_gyo(inp, x["source"]) or []) for l in g]
            psg = [sou_gyo(l) for l in pgl]
            out = set()
            for la, lz, _c in _ate(psg, [False] * len(psg), [c for r in t["masu"] for c in r if "。" in nf(c)])[0]:
                if la < offset or lz > offset + len(lines) - 1:
                    out.update(range(la, lz + 1))
            _CACHE[k] = out
        return _CACHE[k]

    bun_nokosu_zen = set()   # 対応の表で決めた記述で、字のまま残した欄の文の一部の行（検査で、数の多い行の続きとして見ない）
    maji = []                # 対応の表で決めた記述で、どの表の中身ともされず、2人が中身の行を書いた表の欄の字だけでできた行
    nozoku_ii = set()        # 端の行だけの表（となりの表）の行として除いた行（(f) の A の (ii)）
    modoshi = []             # 表組の表に字が無いので、引用に残した行（(f) の A）
    if taio is not None:
        kimeru_taio(taio)
        # 2人がどの表の中身ともしなかった行（本文、材料に無い表の字、決められない行）のうち、数の多い行（kazu_ooi）で、2人が中身の行を
        # 書いた表（出さない表を含む）の欄の字を合わせたものだけでできた行（ran_dake。2つの表の行の字が1行に交じる行など）は、表の字として
        # 引用から除く
        # （SCHEMA.md 7.13 の「出す表の決め方」の (b)。2026-12-11。例：日野町橋梁長寿命化修繕計画96ページの 32〜35 の行）
        byn = {t["key"][3]: t for t in tables}
        ran_zen = sorted({c for n in taio[0]["hyo"] for r in byn[n]["masu"] for c in r if sou_ji(c)},
                         key=lambda c: (-len(sou_ji(c)), c))
        for i in range(len(lines)):
            if not tsukatta[i] and ran_zen and kazu_ooi(lines[i]) and ran_dake(lines[i], ran_zen, bun=True):
                tsukatta[i] = True
                skip.add(i)
                maji.append(i)
        # 字が消えないこと（(f) の A）：除いた行のうち、表組で出した表に字が無い行は、字のまま引用に残す（残した行には、下の字の並びの
        # 決まりをかける。(iii)）
        zen = oou_ji(deta_sou)
        for i in range(len(lines)):
            if i in skip and i not in nokosu and i not in nozoku_ii and not oou(lines[i], zen):
                tsukatta[i], mochi[i] = False, None
                skip.discard(i)
                modoshi.append(lines[i])
        maji = [lines[i] for i in maji if i in skip]
    skip_taio = set(skip)
    # 記述の行で結び付く表を、どの表もまず決め、結び付かなかった表だけを、ページの全部の行で決めた範囲で見る（2026-12-10。
    # ページの範囲で先に表を決めると、記述の行にある、あとの表の行を、前の表が使ってしまうため）
    nokori_t = []
    for t in (tables if taio is None else []):
        if not dasu_sou(t) or t["key"][3] in kinshi:
            continue
        m = sou_musubu(sg, tsukatta, [c for r in t["masu"] for c in r if sou_ji(c)], koyu_ran(inp, x["source"], t))
        if m is None:
            nokori_t.append(t)
            continue
        kimeru(t, m)
    for t in (nokori_t if page_ran is not None else []):
        # 記述が表の一部だけを含むとき：ページの全部の行で決めた範囲のうち、記述の行に入る所（2026-12-02）
        idx = sorted(i - offset for i in page_ran().get(t["key"], ()) if 0 <= i - offset < len(lines) and not tsukatta[i - offset])
        ran = ran_narabi(t)
        if sum(1 for i in idx if any(ran_re(c).search(sg[i]) for c in ran)) >= PAGE_RAN_SAISHO:
            n_page += 1
            kimeru(t, (idx[0], idx[-1], set(idx), None))
    # 範囲の外にある、出した範囲の表の欄の字だけでできた行（グラフの凡例や、離れた所に出る見出しの行）も、その表の字として除く
    # （どの表の範囲も決めたあとに行う。同じ見出しの字を持つ、後の表の範囲を狭めないため）。対応の表で決めた記述では行わない
    # （どの行がどの表の中身かは、2人の読みで決まっているため。下の範囲の前と後ろの行も同じ）
    for k, (t, rl) in enumerate(sou_ran if taio is None else []):
        ran = ran_narabi(t)
        koyu = koyu_ran(inp, x["source"], t)
        for i in range(len(lines)):
            if not tsukatta[i] and ran_dake(lines[i], ran, koyu):
                tsukatta[i] = True
                mochi[i] = k
                skip.add(i)
                rl.append(lines[i])
    # 範囲のすぐ前と後ろの、数がすべてその表の欄にある行と、題・単位・注の字の行も範囲に入れる（2026-12-02。どの表の範囲も
    # 決めたあとに行う。後の表の範囲を狭めないため）。同じ表の字として除いた行（上の ran_dake）は、またいでよい
    # 表組にしない表のあるページでは、数の行を範囲に入れない（その表の行を、ほかの表の字として除かないため。2026-12-02）
    kazu_ok = not any(dasanai_hyo(t) for t in tables)

    def kakeru(i, d, t, k):
        """範囲の外の行 i から向き d に見て、範囲に入れる行のいちばん遠い行の番号か None。あいだに、まだ使っていない kakeru_gyo の行
        （表の欄の字が折り返したもの）、「。」の無いほかの行 KAKERU_HOKA まで、同じ表の字として除いた行をはさんでもよい（2026-12-02）。"""
        j, hoka_n = i, 0
        while 0 <= j < len(lines) and (mochi[j] == k or not tsukatta[j]) and not (mochi[j] is None and hani_ni_ireru(lines[j], t, kazu_ok)):
            if mochi[j] == k or kakeru_gyo(lines[j]):
                pass
            elif "。" not in nf(lines[j]) and hoka_n < KAKERU_HOKA:
                hoka_n += 1      # 表の備考の欄の字が折り返した行（「調査設計 ※H27では橋面のみ対策」など）
            else:
                break
            j += d
        if 0 <= j < len(lines) and not tsukatta[j] and hani_ni_ireru(lines[j], t, kazu_ok):
            return j
        return None
    for k, (t, rl) in enumerate(sou_ran if taio is None else []):
        a, z = hani[k]
        while True:
            i = a - 1
            while i >= 0 and mochi[i] == k:
                i -= 1
            i = kakeru(i, -1, t, k)
            if i is None:
                break
            for j in range(i, a):
                if mochi[j] is None:
                    tsukatta[j], mochi[j] = True, k
                    skip.add(j)
                    rl.append(lines[j])
                    n_hani += 1
                    hani_gyo.append(lines[j])
            if a in kind:
                kind[i] = kind.pop(a)
            a = i
        while True:
            i = z + 1
            while i < len(lines) and mochi[i] == k:
                i += 1
            i = kakeru(i, 1, t, k)
            if i is None:
                break
            for j in range(z + 1, i + 1):
                if mochi[j] is None:
                    tsukatta[j], mochi[j] = True, k
                    skip.add(j)
                    rl.append(lines[j])
                    n_hani += 1
                    hani_gyo.append(lines[j])
            z = i
        hani[k] = [a, z]
    # 残りの行の、表とグラフの字の並び（範囲ごとに分けて判定する）。照合の済んだ計画の表（前の決まり）に結び付けば、その表組。
    # 層の表として出した表と同じ表を指すブロックは使わない（同じ表を2回出さないため）
    cands = [b for b in kouho(inp, x["source"])
             if not any(len(kumi_suji(b) & t["suji"]) * 2 >= len(kumi_suji(b)) for t in deta_sou if kumi_suji(b))]
    shown = {}   # cands の番号 → hyo の番号

    def dasu(gi, i):
        """並び（行の番号の並び gi）を、照合の済んだ計画の表か、もとの資料のページへの文にする。i は、画像を探す前の行の始まりの番号。
        → 表組にしたか"""
        a = gi[0]
        skip.update(gi)
        idx, _ = musubu(narabi_kazu([lines[k] for k in gi]), cands, list(shown))
        if idx:
            segs = []
            for ci in idx:
                if ci not in shown:
                    hyo.append(cands[ci])
                    shown[ci] = len(hyo) - 1
                    segs.append(("hyo", shown[ci], True))
                else:
                    segs.append(("hyo", shown[ci], False))
            kind[a] = kind.get(a, []) + segs
            return True
        # 表組にしなかった表の画像：題か、すぐ上の見出しの字が、並びの前の3行までにある表
        mae = sou_ji("".join(lines[max(i, a - 3):a]))
        g = tuple(gazo_jouhou(t) for t in tables if t["gazo"] and t["key"] not in deta_gazo and sou_ji(t["dai"])
                  and sou_ji(t["dai"]) in mae)
        deta_gazo.update(gg["key"] for gg in g)
        kind[a] = kind.get(a, []) + [("link", g)]
        link_ran.append([lines[k] for k in gi])
        return False
    i = 0
    while i < len(lines):
        if tsukatta[i]:
            i += 1
            continue
        j = i
        while j + 1 < len(lines) and not tsukatta[j + 1]:
            j += 1
        for a, z in narabi(lines[i:j + 1]):
            if dasu(list(range(a + i, z + i + 1)), i):
                n_hyo += 1
            else:
                n_link += 1
        i = j + 1
    # 表組にしない表のあるページ：残りの行の、数の多い行の続きも、もとの資料のページへの文にする（2026-12-02）
    dasanai = [t for t in tables if dasanai_hyo(t)]
    if taio is not None:
        # 対応の表で決めた記述：引用に残る行（あいだの除いた行をまたいでつなぐ。検査と同じ）の数の多い行の続きを、もとの資料のページへの
        # 文にする（SCHEMA.md 7.13 の (f) の A の (iii)。表組の表に字の無い表の行〔未確定の欄のある行など〕を、字のまま残したため。
        # 2026-12-11）。表ではない行の表に当たる所は、字のまま残す
        rest = [k for k in range(len(lines)) if (k not in skip or k in nokosu) and k not in bun_nokosu_zen]
        for a, z in kazu_ooi_tsuzuki([lines[k] for k in rest]):
            if dewanai_ni_ataru(dewanai_cache(), x["source"], lines[rest[a]]):
                continue
            gi = rest[a:z + 1]
            skip.update(gi)
            nokosu.difference_update(gi)
            kind[gi[0]] = kind.get(gi[0], []) + [("link", ())]
            link_ran.append([lines[k] for k in gi])
            n_link += 1
    if dasanai:
        i = 0
        while i < len(lines):
            if tsukatta[i] or i in skip:
                i += 1
                continue
            j = i
            while j + 1 < len(lines) and not tsukatta[j + 1] and j + 1 not in skip:
                j += 1
            for a, z in kazu_ooi_tsuzuki(lines[i:j + 1]):
                a, z = a + i, z + i
                skip.update(range(a, z + 1))
                g = tuple(gazo_jouhou(t) for t in dasanai[:1] if t["gazo"] and t["key"] not in deta_gazo)
                deta_gazo.update(gg["key"] for gg in g)
                kind[a] = kind.get(a, []) + [("link", g)]
                link_ran.append(lines[a:z + 1])
                n_link += 1
                n_dasanai += 1
            i = j + 1
    # 替えたあとに残る行の、数だけの行の続きも、並びと同じに扱う（SCHEMA.md 7.13。2026-12-03）。層の表の範囲に入った行は、
    # その表の範囲のまま（上で除いてある）
    sd = sudake_nokori(x["source"], lines, [k for k in range(len(lines)) if k not in skip or k in nokosu])
    for gi in sd:
        i = gi[0]
        while i > 0 and (i - 1 not in skip or i - 1 in nokosu):   # 画像を探す前の行は、続きのすぐ前の、残る行の続く所の中
            i -= 1
        if dasu(gi, i):
            n_hyo += 1
        else:
            n_link += 1
    paras, nokori = _kumitate(gyo, flat, kind, skip, nokosu)
    # 出す表の並び（hyo）を、記述の中で印の出る順にする（応答では、表組を印の順に並べるため）
    jun = [g[1] for p in paras for g in p if isinstance(g, tuple) and g[0] == "hyo" and g[2]]
    pos = {i: j for j, i in enumerate(jun)}
    paras = [[("hyo", pos[g[1]], g[2]) if isinstance(g, tuple) and g[0] == "hyo" else g for g in p] for p in paras]
    hyo = [hyo[i] for i in jun]
    r = Bunkatsu(paras, hyo, n_link, n_hyo, nokori, bool(kind), sou=True, awanai=awanai, sou_ran=sou_ran, link_ran=link_ran,
                 mitei_ooi=ooi, memori=n_memori)
    r.hani, r.dasanai, r.hani_gyo, r.page, r.sudake = n_hani, n_dasanai, hani_gyo, n_page, len(sd)
    r.ran_idx = {t["key"]: {i for i, mk in enumerate(mochi) if mk == k and i not in nokosu} for k, (t, _) in enumerate(sou_ran)}
    r.koyu = {t["key"]: koyu_ran(inp, x["source"], t) for t, _ in sou_ran}
    r.taio_link = taio_link
    r.bun_nokosu = [lines[i] for i in sorted(bun_nokosu_zen)]
    r.maji = maji
    r.modoshi = modoshi
    # 行ごとの扱い（検査。(f) の E）：引用に残る行、(ii) の行、(iii) の行（対応の表で決めたあとに、字の並びの決まりで替えた行）
    r.gyo_nokoru = {i for i in range(len(lines)) if i not in skip or i in nokosu}
    r.gyo_ii = set(nozoku_ii)
    r.gyo_iii = set(skip) - skip_taio
    r.lines = lines
    return r


def deta_hyo(b):
    """Bunkatsu → 出した層の表の番号の集まり（表組にした表と、合わないか未確定の欄が多いか表組にしてよい表でないので、もとの資料の
    ページへの文にした表。対応の表の検査で、出す表と比較する）。"""
    return ({t["key"][3] for t in b.hyo if t.get("kind") == "sou"} | {t["key"][3] for t, _ in b.awanai}
            | {t["key"][3] for t in b.mitei_ooi} | {t["key"][3] for t in b.taio_link})


def nokori_kensa(b):
    """Bunkatsu → 検査で見る、残った行の続く所の並び。対応の表で決めた記述で、字のまま残した欄の文の一部の行（bun_nokosu）は除き、
    そこで続きを切る（表の欄の文を、決まりで残した行のため。SCHEMA.md 7.13 の「出す表の決め方」の (c)。2026-12-11）。"""
    bn = set(b.bun_nokosu)
    out = []
    for ls in b.nokori:
        cur = []
        for l in ls:
            if l in bn:
                if cur:
                    out.append(cur)
                cur = []
            else:
                cur.append(l)
        if cur:
            out.append(cur)
    return out


def nokori_narabi(b):
    """Bunkatsu → 残った行の中の、並びに当たる行の並び（検査。無いはず）。"""
    return [lines[a:z + 1] for lines in nokori_kensa(b) for a, z in narabi(lines)]


def ran_narabi(t):
    """層の表 → 欄の字（空を除き、重ねず、長い順）。"""
    return sorted({c for r in t["masu"] for c in r if sou_ji(c)}, key=lambda c: (-len(sou_ji(c)), c))


def ran_dake(l, ran, koyu=None, bun=False):
    """行が、表の欄の字だけでできているか（欄の字が2つ以上見つかり、ほかの字が SOU_HOKA まで。文の行を除く）。
    koyu（固有の欄の字の集まり。koyu_ran）が空でなければ、見つかった欄の字に固有の欄の字が1つ以上あることも条件にする（2026-12-10）。
    bun が真なら、文の行も見る（数の多い行〔kazu_ooi〕に限って呼ぶ。助詞の字を含む欄の字〔「西の口橋」など〕で、長い表の行が文の行に
    分けられるため。2026-12-11）。"""
    if not bun and _shu1(l) == BUN:
        return False
    g, n, ko = sou_gyo(l), 0, False
    for c in ran:
        g, k = ran_re(c).subn(ATE, g)
        n += k
        ko = ko or bool(k and koyu and c in koyu)
    return n >= 2 and sum(1 for ch in g if ch not in (ATE, SEP)) <= SOU_HOKA and (not koyu or ko)


def nokori_sou(b):
    """Bunkatsu → 残った行のうち、出した範囲の層の表の欄の字だけでできた行（ran_dake。固有の欄の字の条件は bunkatsu_sou と同じ）の
    並び（検査。無いはず）。"""
    out = []
    for t, _ in b.sou_ran:
        ran = ran_narabi(t)
        out += [l for ls in nokori_kensa(b) for l in ls if ran_dake(l, ran, b.koyu.get(t["key"]))]
    return out


def taio_kensa(inp, out, path=TAIO_PATH):
    """対応の表の検査（SCHEMA.md 7.13 の「記述と表の対応の表」）→ 問題の並び。out は出す記述の並び（tools/kisai.py の kijutsu）。
    形（列、yomi と読みの対、hiduke、n と gyo の字、記述ごとの行）、記述が出す記述にあり層のファイルのあるページであること、表がページの
    層にあること、行の番号が記述の行にあること、sha が入力の lock の版の記述の行と同じであること。"""
    bad = []
    kset = {(x["source"], x["hani"]) for x in out if x.get("hyo") is None and x.get("hani")}
    kj = collections.defaultdict(list)
    for i, r in enumerate(taio_read(path), 2):
        kj[(r["shiryo"], r["hani"])].append((i, r))
    for (shiryo, hani), rs in kj.items():
        mae = f"taio/kisai-hyo.tsv の {rs[0][0]} 行（{shiryo}|{hani}）"
        if (shiryo, hani) not in kset:
            bad.append(f"{mae}：出す記述に無い")
            continue
        tables = sou_hyo_of(inp, shiryo)
        if tables is None:
            bad.append(f"{mae}：ページの層のファイルが無い")
            continue
        gyo = kijutsu_gyo(inp, shiryo, hani)
        nos = {no for no, _ in gyo}
        ns = {t["key"][3] for t in tables}
        if [r["n"] for _, r in rs] != sorted({r["n"] for _, r in rs}, key=lambda n: int(n or 0)):
            bad.append(f"{mae}：表の番号が重なるか、番号の順でない")
        for i, r in rs:
            mae = f"taio/kisai-hyo.tsv の {i} 行（{shiryo}|{hani}）"
            if r["sha"] != kijutsu_sha(gyo):
                bad.append(f"{mae}：sha が入力の lock の版の記述の行と違う")
            if not re.fullmatch(r"20[0-9]{2}-[01][0-9]-[0-3][0-9]", r["hiduke"]):
                bad.append(f"{mae}：hiduke の形が違う")
            if r["yomi"] not in TAIO_YOMI:
                bad.append(f"{mae}：yomi が {TAIO_YOMI} のどれでもない")
            if any(r[f] not in ("", "1") for f in ("omo_a", "omo_b")):
                bad.append(f"{mae}：omo_a か omo_b が空か 1 でない")
            if r["n"] == "":
                if len(rs) != 1 or any(r[f] for f in ("gyo_a", "gyo_b", "omo_a", "omo_b")) or r["yomi"] != "一致":
                    bad.append(f"{mae}：n が空の行（どの表の行も無い記述）は、記述の1行だけで、gyo と omo が空、yomi が一致")
                continue
            if not r["n"].isdigit() or int(r["n"]) not in ns:
                bad.append(f"{mae}：表 {r['n']} がページの層に無い")
            try:
                g = gyo_kazu(r["gyo_a"]) | gyo_kazu(r["gyo_b"])
            except ValueError:
                bad.append(f"{mae}：gyo_a か gyo_b の形が違う")
                continue
            if g - nos:
                bad.append(f"{mae}：記述の行に無い行の番号（{sorted(g - nos)[:5]}）")
            if not (r["gyo_a"] or r["gyo_b"] or r["omo_a"] or r["omo_b"]):
                bad.append(f"{mae}：表の行に、中身の行も omo も無い")
            if r["yomi"] != ("一致" if (r["gyo_a"], r["omo_a"]) == (r["gyo_b"], r["omo_b"]) else "分かれた"):
                bad.append(f"{mae}：yomi が2人の中身の行と omo に合わない")
        # 2回めの読み（SCHEMA.md 7.13 の (g)）：2つとも空か、2つとも扱いの字。対象の記述は、中身の行のある表の全部に読みがあり、
        # 対象でない記述と、中身の行の無い表には読みが無い
        mae = f"taio/kisai-hyo.tsv（{shiryo}|{hani}）"
        for _, r in rs:
            if (r["atsukai_a"] == "") != (r["atsukai_b"] == "") or any(r[f] not in ("",) + TAIO_ATSUKAI for f in ("atsukai_a", "atsukai_b")):
                bad.append(f"{mae}：表 {r['n']} の atsukai_a・atsukai_b が、2つとも空か、2つとも {TAIO_ATSUKAI} のどれかでない")
            if (r["kimari"] == "") != (r["kimari_hi"] == "") or r["kimari"] not in ("",) + TAIO_ATSUKAI or \
                    (r["kimari_hi"] and not re.fullmatch(r"20[0-9]{2}-[01][0-9]-[0-3][0-9]", r["kimari_hi"])):
                bad.append(f"{mae}：表 {r['n']} の kimari・kimari_hi が、2つとも空か、扱いの字と日でない")
            if r["kimari"] and (not r["atsukai_a"] or r["atsukai_a"] == r["atsukai_b"]):
                bad.append(f"{mae}：表 {r['n']} に kimari があるが、2回めの読みが分かれた表でない")
        tai = taisho_ka([r for _, r in rs])
        for _, r in rs:
            naka = bool(r["n"] and (r["gyo_a"] or r["gyo_b"]))
            if r["atsukai_a"] and not (tai and naka):
                bad.append(f"{mae}：表 {r['n']} に2回めの読みがあるが、2回めの読みの対象でない（対象でない記述か、中身の行の無い表）")
            if tai and naka and not r["atsukai_a"]:
                bad.append(f"{mae}：2回めの読みの対象の記述で、表 {r['n']} に2回めの読みが無い")
        for f in ("omo_a", "omo_b"):
            if sum(1 for _, r in rs if r[f]) > 1:
                bad.append(f"taio/kisai-hyo.tsv（{shiryo}|{hani}）：{f} が2行以上")
        for f in ("gyo_a", "gyo_b"):
            seen = [x for _, r in rs if r["n"] for x in (gyo_kazu(r[f]) if re.fullmatch(r"[0-9,\-]*", r[f]) else ())]
            if len(seen) != len(set(seen)):
                bad.append(f"taio/kisai-hyo.tsv（{shiryo}|{hani}）：{f} の同じ行が2つの表にある")
    return bad


def kensa(inp, awanai_path=None, kouho_path=None):
    """出す記述の全部を替えて、残った行に並びが無いことを確認する。→ (数の dict, 当たった行の並び)"""
    rows = ks.read()
    out, _ = ks.kijutsu(inp, rows, ks.bunsho_hiduke(), ks.wariate_set())
    c = collections.Counter()
    bad, aw = [], []
    bad += [("taio/kisai-hyo.tsv", "", "", m) for m in taio_kensa(inp, out)]
    taio_mita = set()
    wakareta, wakareta2 = [], []
    sou_deta, sou_gazo = set(), set()
    ooi = {}   # 数の多い行の続きが残るページ → dict(sou, kijutsu, gyo, saisho)
    sd_pages = {}   # 数だけの行の続きが残るページ → 同じ形（gyo は数だけの行の数）
    dw, tsukatta_dw = dewanai(), set()
    kaki_mita, kaki_page = set(), collections.defaultdict(list)   # 書き写しの並びの結び付き（記述の範囲ごとに1回数える）
    for x in out:
        c["記述"] += 1
        b = bunkatsu(inp, x)
        if b is None:
            continue
        if b.kaki_kekka and (x["source"], x["hani"]) not in kaki_mita:
            kaki_mita.add((x["source"], x["hani"]))
            kaki_page[x["source"]] += b.kaki_kekka
        if not sou_kara(inp, x["source"]):
            ooi_ari = sd_ari = False
            # 残った行の続く所をつないで見る（あいだの行を除いて替えたために、字の並びの行が離れて残る所も見つけるため）
            for ls in [[l for ls_ in nokori_kensa(b) for l in ls_]]:
                for a, z in kazu_ooi_tsuzuki(ls):
                    hit = [d for d in dw if d[0] == x["source"] and sou_ji(ls[a]).startswith(d[1])]
                    if hit:
                        tsukatta_dw.update(hit)
                        c["表ではない行の表で通した所（数の多い行の続き）"] += 1
                        continue
                    gyo = [l for l in ls[a:z + 1] if kazu_ooi(l)]
                    ooi_ari = True
                    p = ooi.setdefault(x["source"], dict(sou=sou_hyo_of(inp, x["source"]) is not None, kijutsu=set(),
                                                          gyo=0, saisho=nf(gyo[0])))
                    p["kijutsu"].add((x["hani"], x["jiko"]))
                    p["gyo"] += len(gyo)
                    bad.append((x["source"], x["hani"], x["jiko"], "数の多い行の続き：" + " / ".join(nf(l) for l in gyo[:2])[:100]))
                # 数だけの行の続き（SCHEMA.md 7.13。2026-12-03）：数の多い行の続きと同じ扱い
                for a, z in sudake_tsuzuki(ls):
                    hit = dewanai_ni_ataru(dw, x["source"], ls[a])
                    if hit:
                        tsukatta_dw.update(hit)
                        c["表ではない行の表で通した所（数だけの行の続き）"] += 1
                        continue
                    gyo = [l for l in ls[a:z + 1] if sudake_gyo(l)]
                    sd_ari = True
                    p = sd_pages.setdefault(x["source"], dict(sou=sou_hyo_of(inp, x["source"]) is not None, kijutsu=set(),
                                                              gyo=0, saisho=nf(gyo[0])))
                    p["kijutsu"].add((x["hani"], x["jiko"]))
                    p["gyo"] += len(gyo)
                    bad.append((x["source"], x["hani"], x["jiko"], "数だけの行の続き：" + " / ".join(nf(l) for l in gyo[:6])[:100]))
            c["数の多い行の続きが残る記述"] += ooi_ari
            c["数だけの行の続きが残る記述"] += sd_ari
        if b.taio is not None and (x["source"], x["hani"]) not in taio_mita:
            taio_mita.add((x["source"], x["hani"]))
            c["対応の表のある記述（重ねずに）"] += 1
            if b.yomi2 == "一致":
                c["2回めの読みで2人の扱いが一致した記述（重ねずに）"] += 1
            elif b.yomi2 == "決まりを適用":
                c["2回めの読みが分かれた表に依頼者の決まりを適用した記述（重ねずに）"] += 1
            elif b.yomi2 == "分かれた":
                c["2回めの読みで2人の扱いが分かれた記述（重ねずに。いまの計算で出す）"] += 1
                wakareta2.append(f"{x['source']}|{x['hani']}")
            if b.taio == "一致":
                c["対応の表で2人の読みが一致した記述（重ねずに）"] += 1
            if b.taio == "一致" and b.taio_keisan:
                c["対応の表の出す表が表組にできないので、計算で出した記述（重ねずに）"] += 1
            elif b.taio == "一致" and b.dasu is not None:
                c["対応の表で決めた記述で、表組の表に字が無いので引用に残した行"] += len(b.modoshi)
                c["対応の表で決めた記述で、端の行だけの表の行として除いた行"] += len(b.gyo_ii)
                # 字が消えないこと（SCHEMA.md 7.13 の (f) の E）：除いた行は、表組で出した表に字があるか、(ii) か (iii) の行
                zen = oou_ji([t for t in b.hyo if t.get("kind") == "sou"])
                for i, l in enumerate(b.lines):
                    if i in b.gyo_nokoru or i in b.gyo_ii or i in b.gyo_iii or oou(l, zen):
                        continue
                    bad.append((x["source"], x["hani"], x["jiko"], "字が消える行（引用にも、出した表にも無い）：" + l[:100]))
                c["対応の表で決めた記述で、字のまま残した欄の文の一部の行"] += len(b.bun_nokosu)
                c["対応の表で決めた記述で、表の欄の字だけでできていたので除いた行"] += len(b.maji)
                # 表ではない行の表の行が、2人の読みで表の中身とされた行（字のまま残らないので、数の多い行の続きに当たらない）
                dk = taio_kijutsu().get((x["source"], x["hani"]))
                ji = dict(kijutsu_gyo(inp, x["source"], x["hani"]))
                naka = [ji[no] for g in dk["hyo"].values() for no in g]
                for dd in dw:
                    if dd[0] == x["source"] and dd not in tsukatta_dw and any(sou_ji(l).startswith(dd[1]) for l in naka):
                        tsukatta_dw.add(dd)
                        c["表ではない行の表の行のうち、対応の表で表の中身とされた行"] += 1
                if deta_hyo(b) != b.dasu:
                    bad.append((x["source"], x["hani"], x["jiko"], f"対応の表の出す表 {sorted(b.dasu)} と、出した表 {sorted(deta_hyo(b))} が違う"))
            elif b.taio != "一致":
                wakareta.append(f"{x['source']}|{x['hani']}")
        if not b.kawatta:
            continue
        c["替えた記述"] += 1
        if b.hyo:
            c["表組にした記述"] += 1
            c["出した表"] += len(b.hyo)
            c["表組にした並び"] += b.n_hyo_narabi
        if b.n_link:
            c["文に替えた記述"] += 1
            c["文に替えた並び"] += b.n_link
        if b.link_matometa:
            c["もとの資料のページへの文が続いたので1つにした記述"] += 1
            c["もとの資料のページへの文が続いたので減らした文"] += b.link_matometa
        sh = [t for t in b.hyo if t.get("kind") == "sou"]
        if sh:
            c["層の表を表組にした記述"] += 1
        for t in sh:
            c["層の表を表組にした表"] += 1
            c["層の表：" + ("グラフ" if t["shurui"] == "graph" else "数の無い表" if kazu_nashi(t) else "表")] += 1
            c["層の表：" + t["kihyo"]] += 1
            if t["icchi"]:
                c["層の表：照合済みのデータとも一致"] += 1
            if t["mitei"]:
                c["層の表：未確定の欄のある表"] += 1
            if t["tsuzuku"] or t["tsuzuki"]:
                c["層の表：続きの表"] += 1
            sou_deta.add(t["key"])
        c["層の表：未確定の欄が多くて文にした表"] += len(b.mitei_ooi)
        c["層の表の範囲に入れた軸の目盛りの行"] += b.memori
        c["層の表の範囲に入れた前と後ろの行（数と、題・単位・注の字）"] += b.hani
        c["表組にしない表のあるページで文にした数の多い行の続き"] += b.dasanai
        c["並びと同じに扱った数だけの行の続き"] += b.sudake
        c["数だけの行の続きを替えた記述"] += bool(b.sudake)
        c["ページの全部の行で決めた範囲を使った表（記述が表の一部だけを含む）"] += b.page
        if b.sou and any(t.get("kind") != "sou" for t in b.hyo):
            c["層のあるページで照合済みの表に戻した記述"] += 1
            c["層のあるページで照合済みの表に戻した表"] += sum(1 for t in b.hyo if t.get("kind") != "sou")
        for t, bl in b.awanai:
            c["層の表：合わなくて文にした表"] += 1
            aw.append((x["source"], x["hani"], x["jiko"], f"{t['key'][1]}-p{t['key'][2]}#{t['key'][3]}", t["dai"],
                       " ".join(f"{k[0]}/{k[1]}#{k[2]}" for k in (q["key"] for q in bl)),
                       " ".join(sorted(set().union(*[kumi_suji(q) for q in bl]) - set().union(
                           *[y["suji"] for y in sou_hyo_of(inp, x["source"]) if y["masu"]])))[:200]))
        if b.sou:
            c["層のあるページの記述"] += 1
            c["層のあるページで文にした並び"] += len(b.link_ran)
        for p in b.paras:
            for g in p:
                if isinstance(g, tuple) and g[0] == "link":
                    sou_gazo.update(gg["key"] for gg in g[1])
        sou_gazo.update(t["key"] for t in sh if t["gazo"])
        for ls in nokori_narabi(b):
            bad.append((x["source"], x["hani"], x["jiko"], " / ".join(ls)[:120]))
        for l in nokori_sou(b):
            bad.append((x["source"], x["hani"], x["jiko"], "層の表の欄の字だけの行：" + l[:100]))
    for d in dw:
        if d not in tsukatta_dw:
            bad.append((d[0], "", "", "表ではない行の表の行が、どの数の多い行の続きにも当たらない：" + d[1][:60]))
    c["表ではない行の表の行"] = len(dw)
    c["数の多い行の続きが残るページ（層のファイルが無い）"] = sum(1 for p in ooi.values() if not p["sou"])
    c["数の多い行の続きが残るページ（層のファイルがある）"] = sum(1 for p in ooi.values() if p["sou"])
    c["数だけの行の続きが残るページ（層のファイルが無い）"] = sum(1 for p in sd_pages.values() if not p["sou"])
    c["数だけの行の続きが残るページ（層のファイルがある）"] = sum(1 for p in sd_pages.values() if p["sou"])
    if kouho_path:
        # 列 shu は、数の多い行の続き（ooi）か、数だけの行の続き（sudake）か。gyo は、それぞれの行の数
        with open(kouho_path, "w", encoding="utf-8") as f:
            f.write("sou\tsource\tkijutsu\tgyo\tsaisho\tshu\n")
            for shu, d in (("ooi", ooi), ("sudake", sd_pages)):
                for src, p in sorted(d.items(), key=lambda kv: (kv[1]["sou"], kv[0])):
                    f.write("\t".join(["aru" if p["sou"] else "nai", src, str(len(p["kijutsu"])), str(p["gyo"]),
                                       p["saisho"].replace("\t", " ")[:200], shu]) + "\n")
    c["対応の表で2人の読みが分かれた記述（重ねずに。いまの計算で出す）"] = len(wakareta)
    c["分かれた記述の一覧"] = "、".join(wakareta) or "無し"
    c["2回めの読みで分かれた記述の一覧"] = "、".join(wakareta2) or "無し"
    c["層の表：表組にした表（重ねずに）"] = len(sou_deta)
    # 書き写しの段落の記述の並び（SCHEMA.md 7.13 の「書き写しの段落の記述の出し方」）
    c["書き写しの並び：計画の JSON の表に結べた並び（記述の範囲ごと）"] = sum(sum(v) for v in kaki_page.values())
    c["書き写しの並び：結べずにもとの資料のページへの文にした並び（記述の範囲ごと）"] = sum(len(v) - sum(v) for v in kaki_page.values())
    yoi = sorted(k for k, v in kaki_page.items() if any(v))
    warui = sorted(k for k, v in kaki_page.items() if not all(v))
    c["書き写しの並び：結べた並びのあるページ"] = f"{len(yoi)}（{'、'.join(yoi) or '無し'}）"
    c["書き写しの並び：結べなかった並びのあるページ"] = f"{len(warui)}（{'、'.join(warui) or '無し'}）"
    c["層の表：画像を添えた表（重ねずに）"] = len(sou_gazo)
    if awanai_path:
        with open(awanai_path, "w", encoding="utf-8") as f:
            f.write("source\thani\tjiko\thyo\tdai\tblock\tsou_ni_nai_suji\n")
            for r in aw:
                f.write("\t".join(v.replace("\t", " ").replace("\n", " ") for v in r) + "\n")
    return c, bad


KENSA_KOMOKU = ("記述", "書き写しの並び：計画の JSON の表に結べた並び（記述の範囲ごと）",
                "書き写しの並び：結べずにもとの資料のページへの文にした並び（記述の範囲ごと）", "書き写しの並び：結べた並びのあるページ",
                "書き写しの並び：結べなかった並びのあるページ", "対応の表のある記述（重ねずに）", "対応の表で2人の読みが一致した記述（重ねずに）",
                "対応の表で2人の読みが分かれた記述（重ねずに。いまの計算で出す）", "分かれた記述の一覧", "替えた記述", "表組にした記述", "出した表", "表組にした並び", "文に替えた記述", "文に替えた並び",
                "もとの資料のページへの文が続いたので1つにした記述", "もとの資料のページへの文が続いたので減らした文",
                "層のあるページの記述", "層の表を表組にした記述", "層の表を表組にした表", "層の表：表組にした表（重ねずに）",
                "層の表：表", "層の表：グラフ", "層の表：数の無い表", "層の表：ai2", "層の表：hito", "層の表：照合済みのデータとも一致",
                "層の表：未確定の欄のある表", "層の表：続きの表", "層の表：合わなくて文にした表", "層の表：未確定の欄が多くて文にした表",
                "層の表の範囲に入れた軸の目盛りの行", "層のあるページで照合済みの表に戻した記述", "層のあるページで照合済みの表に戻した表",
                "層のあるページで文にした並び",
                "層の表：画像を添えた表（重ねずに）", "層の表の範囲に入れた前と後ろの行（数と、題・単位・注の字）",
                "表組にしない表のあるページで文にした数の多い行の続き",
                "ページの全部の行で決めた範囲を使った表（記述が表の一部だけを含む）", "表ではない行の表の行",
                "表ではない行の表の行のうち、対応の表で表の中身とされた行",
                "対応の表で決めた記述で、字のまま残した欄の文の一部の行",
                "対応の表で決めた記述で、表の欄の字だけでできていたので除いた行",
                "対応の表の出す表が表組にできないので、計算で出した記述（重ねずに）",
                "2回めの読みで2人の扱いが一致した記述（重ねずに）",
                "2回めの読みが分かれた表に依頼者の決まりを適用した記述（重ねずに）",
                "2回めの読みで2人の扱いが分かれた記述（重ねずに。いまの計算で出す）", "2回めの読みで分かれた記述の一覧",
                "対応の表で決めた記述で、表組の表に字が無いので引用に残した行",
                "対応の表で決めた記述で、端の行だけの表の行として除いた行",
                "表ではない行の表で通した所（数の多い行の続き）", "数の多い行の続きが残る記述",
                "数の多い行の続きが残るページ（層のファイルが無い）", "数の多い行の続きが残るページ（層のファイルがある）",
                "並びと同じに扱った数だけの行の続き", "数だけの行の続きを替えた記述",
                "表ではない行の表で通した所（数だけの行の続き）", "数だけの行の続きが残る記述",
                "数だけの行の続きが残るページ（層のファイルが無い）", "数だけの行の続きが残るページ（層のファイルがある）")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--kensa", action="store_true")
    ap.add_argument("--awanai", metavar="TSV", help="計画の JSON の表と数が合わずに文にした層の表の一覧を書く場所（リポジトリの外）")
    ap.add_argument("--kouho", metavar="TSV", help="数の多い行の続きか数だけの行の続きが残るページの一覧を書く場所（リポジトリの外。SCHEMA.md 7.13）")
    a = ap.parse_args(argv)
    if not a.kensa:
        ap.print_help()
        return 2
    c, bad = kensa(inputs.Inputs(), a.awanai, a.kouho)
    for k in KENSA_KOMOKU:
        print(f"{k}：{c[k]}")
    if bad:
        print(f"止めた：替えたあとに残る字の行に、表とグラフの字の並び、層の表の欄の字だけの行、数の多い行の続き、数だけの行の続きのどれかがある（{len(bad)}）")
        for r in bad[:20]:
            print("  " + "　".join(r))
        return 1
    print("替えたあとに残る字の行に、表とグラフの字の並びと、出した層の表の欄の字だけの行と、数の多い行の続きと、数だけの行の続きは無い")
    return 0


if __name__ == "__main__":
    sys.exit(main())
