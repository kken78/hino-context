"""もとの資料の文字が無い計画（sogo6、toshimaster）の、ページの画像から書き写した字（taio/yomi-kakiutsushi/）を比較し、
引用に出せる字（2人の読み手の書き写しが一致した行）を、ページごとの段落にする（SCHEMA.md 3.1・7.13 の「書き写しの段落」。
依頼者の決定 2026-12-12）。

使い方：
  python3 -B tools/kakiutsushi.py             数（ページ、行、一致、出せる段落、OCR の下書きと3字以上違う行）を出す
  python3 -B tools/kakiutsushi.py --kensa     書き写しのファイルの形、全部のページがそろっていること、OCR の下書きと違う行の
                                              一覧（ocr-chigai.tsv）が作り直した行と同じで、判定が全部の行にあることを確認する
                                              （違えば終了コード 1。書き換えない）
  python3 -B tools/kakiutsushi.py --ichiran   OCR の下書きと違う行の一覧（ocr-chigai.tsv）を作り直して書く（判定の列は、
                                              同じ行の前の判定を引き継ぐ。新しい行の判定は空）
  python3 -B tools/kakiutsushi.py --page <資料のページの ID>   そのページの行ごとの比較の結果と段落を出す

決まり（SCHEMA.md 3.1）：
  1. 引用に出す字は、読み手 a と b が別々にページの画像から書き写した字が一致した行。OCR の下書きとの一致は条件にしない。
  2. 比較の前に、空白、全角と半角（NFKC）、番号の記号（❼ と ⑦ など）、点（・・・ と ...）、ダッシュの種類をそろえる。行の区切り方が
     違うだけの所は、ページの中で字をつないで比較する。
  3. 一致しなかった行は出さない。表・グラフ・図の行は、2人の行が欄（空白で区切った字）まで同じときだけ、数値に使える印 kazu を
     付ける。読み手が値と軸の対応を決めた所（suji-nozoku.tsv のページのグラフと、読み手が「値（…の順）：」と書いた所）は、一致して
     いても kazu を付けない。
  4. OCR の下書きは、一致した行と3字以上違う所を見つけるのに使う（字は文字と数字だけを数え、記号は数えない。数え方は ocr_chigai）。
     その行は画像で確認し、判定を ocr-chigai.tsv に書く。判定が「書き写しが合う」でない行（画像で確認していない「未確認」を含む）は、
     出さない。
段落の字（SCHEMA.md 7.13 の「書き写しの段落」）：一致した行の a の字。ただし、2人の字が、番号の記号・点・ダッシュのそろえ方の違いだけで
分かれる所は、ページの画像の字に合うほうの字にする（種類ごとに画像で決めた字は kigou.tsv。画像で決まらない種類と、表に無い種類は a の字）。
"""
import argparse
import difflib
import glob
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import inputs  # noqa: E402

DIR = os.path.join(inputs.ROOT, "taio", "yomi-kakiutsushi")
CHIGAI_PATH = os.path.join(DIR, "ocr-chigai.tsv")
NOZOKU_PATH = os.path.join(DIR, "suji-nozoku.tsv")
KEIKAKU = ("sogo6", "toshimaster")
YOMITE = ("a", "b")
KINDS = ("見出し", "本文", "箇条", "表", "図", "グラフ", "注", "欄外")
SUJI_KINDS = ("表", "グラフ", "図")
RE_KIND = re.compile(r"^【(" + "|".join(KINDS) + r")】(.*)$")
RE_FILE = re.compile(r"^(.+)-p0*([0-9]+)\.txt$")
# 読み手が書き足した説明（もとの資料の字ではない）。行の頭の説明の字は除いて比較し、説明だけの行は段落にしない
RE_CHUKI = re.compile(r"^(?:凡例|軸|左の軸|右の軸|縦軸|横軸|縦の軸|横の軸)：\s*")
RE_JUN = re.compile(r"^値（[^）]*）：$")
SHASHIN = "（写真）"
CHIGAI_MIN = 3
CHIGAI_COLS = ["keikaku", "shiryo", "gyo", "kind", "ji", "ocr", "chigai", "hantei", "memo"]
NOZOKU_COLS = ["keikaku", "shiryo", "riyu"]
KIGOU_PATH = os.path.join(DIR, "kigou.tsv")
KIGOU_COLS = ["keikaku", "shurui", "gazo", "kakunin", "memo"]
# 種類 → 画像の字の値 → その字の形か（字の並び → bool）。「決まらない」は、どの字も選ばない（a の字）
KIGOU_KATACHI = {
    "政策の番号": {"黒丸の数字": lambda s: bool(re.fullmatch(r"[❶-➓⓫-⓿]", s)),
               "白丸の数字": lambda s: bool(re.fullmatch(r"[①-⑳]", s)),
               "決まらない": lambda s: False},
    "括弧の番号": {"半角の括弧": lambda s: bool(re.fullmatch(r"\([0-9]{1,2}\)", s)),
               "括弧の数字の1字": lambda s: bool(re.fullmatch(r"[⑴-⒇]", s)),
               "決まらない": lambda s: False},
    "点": {"・・・": lambda s: bool(re.fullmatch(r"・{2,}", s)),
          "…": lambda s: bool(re.fullmatch(r"[…‥]+", s)),
          "決まらない": lambda s: False},
    "ダッシュ": {"決まらない": lambda s: False},
}
# そろえ方の違いの所を見つける字の形（番号は、括弧の番号と、丸の数字）
RE_KIGOU = re.compile(r"(?P<kakko>\([0-9]{1,2}\)|（[0-9０-９]{1,2}）|[⑴-⒇])|(?P<maru>[①-⑳❶-➓⓫-⓿])"
                      r"|(?P<ten>[・.]{2,}|[…‥]+)|(?P<dash>[‐‑‒–—―−─━－-]+)")
HANTEI_OK = "書き写しが合う"
HANTEI = (HANTEI_OK, "OCR の下書きが合う", "どちらも合わない", "未確認")

# 番号の記号（黒丸の数字など）→ 白丸の数字（NFKC で数字になる）
BANGOU = {}
for _a, _z, _to in ((0x2776, 0x277F, 0x2460), (0x2780, 0x2789, 0x2460), (0x278A, 0x2793, 0x2460),
                    (0x24EB, 0x24F4, 0x246A), (0x24F5, 0x24FE, 0x2460)):
    for _i in range(_z - _a + 1):
        BANGOU[chr(_a + _i)] = chr(_to + _i)
DASH = re.compile(r"[‐‑‒–—―−─━－-]+")
TEN = re.compile(r"[・.]{2,}")


class KakiError(Exception):
    pass


def norm(s):
    """決まりの2のそろえ方 → 比較の字。"""
    s = "".join(BANGOU.get(c, c) for c in s)
    s = unicodedata.normalize("NFKC", s)
    s = s.replace("…", "...").replace("‥", "..")
    s = TEN.sub("…", s)
    s = DASH.sub("-", s)
    return re.sub(r"\s", "", s)


def cells(s):
    """表の行の欄の並び（空白で区切る。欄ごとにそろえる）。"""
    return [norm(x) for x in re.split(r"[\s]+", s.strip()) if x.strip()]


def read_page(path):
    """書き写しの1ページ → 行の並び。行ごとに dict(gyo（ファイルの行の番号）, kind, ji（説明の字を除いた字）, n（比較の字）,
    chuki（読み手の説明だけの行か）, jun（読み手が値の順を書いたまとまりか）)。"""
    out, kind, jun = [], "", False
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")
    for g, l in enumerate(lines, 1):
        l = l.strip()
        m = RE_KIND.match(l)
        if m:
            kind, jun = m.group(1), False
            l = m.group(2).strip()
        if not l:
            continue
        chuki = False
        if RE_JUN.match(l):
            jun, chuki = True, True
        else:
            l2 = RE_CHUKI.sub("", l)
            chuki = not l2
            l = l2 or l
        out.append(dict(gyo=g, kind=kind, ji=l, n=norm(l), chuki=chuki, jun=jun))
    return out


def files():
    """(計画, ファイル, ページ) → 読み手 → ファイルの場所。"""
    out = {}
    for kk in KEIKAKU:
        for y in YOMITE:
            for p in glob.glob(os.path.join(DIR, kk, y, "*.txt")):
                m = RE_FILE.match(os.path.basename(p))
                if not m:
                    raise KakiError(f"書き写しのファイルの名前の形が違う（{os.path.relpath(p, inputs.ROOT)}）")
                out.setdefault((kk, m.group(1), int(m.group(2))), {})[y] = p
    return out


def icchi(la, lb):
    """a の行の並びと b の行の並び → a の行の番号 → dict(how（「行」「つなぐ」「並びの外」）, b（同じ行の b の番号か None）)。
    一致した行だけを持つ。"""
    na, nb = [x["n"] for x in la], [x["n"] for x in lb]
    out, used = {}, set()
    sm = difflib.SequenceMatcher(None, na, nb, autojunk=False)
    rest = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                out[i1 + k] = dict(how="行", b=j1 + k)
                used.add(j1 + k)
            continue
        if i2 > i1 and j2 > j1:
            # 行の区切り方の違い：まとまりの中で字をつないで比較し、a の行の字が全部、b の字の続いた所と同じなら一致
            A, B = "".join(na[i1:i2]), "".join(nb[j1:j2])
            blocks = difflib.SequenceMatcher(None, A, B, autojunk=False).get_matching_blocks()
            pos = 0
            for i in range(i1, i2):
                s, e = pos, pos + len(na[i])
                pos = e
                if e > s and any(a <= s and e <= a + n for a, _, n in blocks):
                    out[i] = dict(how="つなぐ", b=None)
        rest += [i for i in range(i1, i2) if i not in out]
    # 並びの外：同じ字の b の行が、ページのほかの所にある（読む順の違い）
    free = {}
    for j, x in enumerate(nb):
        if j not in used:
            free.setdefault(x, []).append(j)
    for i in rest:
        if i not in out and free.get(na[i]):
            out[i] = dict(how="並びの外", b=free[na[i]].pop(0))
    return out


def _kugiri(s):
    """字 → [(種類か None, 字)]。種類は「政策の番号」「括弧の番号」「点」「ダッシュ」と、丸の数字で政策の番号でないもの「丸の数字」。"""
    out, pos = [], 0
    for m in RE_KIGOU.finditer(s):
        if m.start() > pos:
            out.append((None, s[pos:m.start()]))
        k = m.lastgroup
        if k == "maru":
            k = "政策の番号" if re.search(r"(政策|基本施策)\s*$", s[:m.start()]) else "丸の数字"
        else:
            k = {"kakko": "括弧の番号", "ten": "点", "dash": "ダッシュ"}[k]
        out.append((k, m.group()))
        pos = m.end()
    if pos < len(s):
        out.append((None, s[pos:]))
    return out


def erabu(kk, A, B, kigou=None):
    """一致した行の a の字 A と b の字 B → 段落の字と、b の字を使った所の数。2人の字が、番号の記号・点・ダッシュの所の
    そろえ方の違いだけで分かれるとき、その所は、kigou.tsv でその計画のその種類の画像の字に合うほうを使う（合うのが b だけのとき
    b の字）。ほかの字は a の字。所の数や並び、ほかの字が違えば、a の字のまま。"""
    if A == B:
        return A, 0
    kigou = _kigou() if kigou is None else kigou
    sa, sb = _kugiri(A), _kugiri(B)
    if len(sa) != len(sb):
        return A, 0
    out, n = [], 0
    for (ka, xa), (kb, xb) in zip(sa, sb):
        if (ka is None) != (kb is None) or norm(xa) != norm(xb):
            return A, 0
        g = kigou.get((kk, ka)) if ka == kb and ka else None
        f = KIGOU_KATACHI.get(ka, {}).get(g) if g else None
        if f and xa != xb and f(xb) and not f(xa):
            out.append(xb)
            n += 1
        else:
            out.append(xa)
    return "".join(out), n


def read_kigou(path=KIGOU_PATH):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return inputs.read_tsv(f.read(), os.path.relpath(path, inputs.ROOT), KIGOU_COLS)


def _kigou():
    if "kigou" not in _CACHE:
        _CACHE["kigou"] = {(r["keikaku"], r["shurui"]): r["gazo"] for r in read_kigou()}
    return _CACHE["kigou"]


def read_nozoku(path=NOZOKU_PATH):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return inputs.read_tsv(f.read(), os.path.relpath(path, inputs.ROOT), NOZOKU_COLS)


def read_chigai(path=CHIGAI_PATH):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return inputs.read_tsv(f.read(), os.path.relpath(path, inputs.ROOT), CHIGAI_COLS)


def shiryo_id(kk, f, p):
    return f"pt:{kk}/{f}/{p}"


_CACHE = {}


def page_gyo(kk, f, p):
    """ページの a の行の並び（一致したかと、kazu の印を付けたもの）。ページが無ければ None。"""
    k = ("gyo", kk, f, p)
    if k in _CACHE:
        return _CACHE[k]
    fs = _files().get((kk, f, p))
    if not fs or set(fs) != set(YOMITE):
        _CACHE[k] = None
        return None
    la, lb = read_page(fs["a"]), read_page(fs["b"])
    m = icchi(la, lb)
    nozoku = {r["shiryo"] for r in _nozoku()}
    for i, x in enumerate(la):
        y = m.get(i)
        x["icchi"] = y is not None
        x["how"] = y["how"] if y else ""
        x["kazu"] = bool(y and x["kind"] in SUJI_KINDS and y["b"] is not None and not x["jun"] and not lb[y["b"]]["jun"]
                         and not (x["kind"] == "グラフ" and shiryo_id(kk, f, p) in nozoku)
                         and cells(x["ji"]) == cells(lb[y["b"]]["ji"]))
        x["ji_dasu"], x["b_ji"] = (erabu(kk, x["ji"], lb[y["b"]]["ji"]) if y and y["b"] is not None else (x["ji"], 0))
        x["dasu"] = x["icchi"] and not x["chuki"] and x["ji"] != SHASHIN and not (
            x["kind"] == "欄外" and re.fullmatch(r"[0-9]+", x["n"]))
    _CACHE[k] = la
    return la


def _files():
    if "files" not in _CACHE:
        _CACHE["files"] = files()
    return _CACHE["files"]


def _nozoku():
    if "nozoku" not in _CACHE:
        _CACHE["nozoku"] = read_nozoku()
    return _CACHE["nozoku"]


def _hantei():
    if "hantei" not in _CACHE:
        _CACHE["hantei"] = {(r["shiryo"], r["gyo"]): r["hantei"] for r in read_chigai()}
    return _CACHE["hantei"]


def paragraphs(kk, f, p):
    """ページの段落（引用に出せる字）の並び。段落ごとに dict(gyo, kind, ji, kazu)。ページが無ければ None。
    一致した行のうち、読み手の説明だけの行、（写真）、欄外の数だけの行（印刷のページ番号）を除き、OCR の下書きと違う行の一覧で
    判定が「書き写しが合う」でない行（判定が空の行を含む）を除く。ji は段落の字（erabu。番号の記号・点・ダッシュの所は、kigou.tsv の
    画像の字に合うほう）、b_ji は b の字を使った所の数。"""
    la = page_gyo(kk, f, p)
    if la is None:
        return None
    ht = _hantei()
    sid = shiryo_id(kk, f, p)
    out = []
    for x in la:
        if not x["dasu"]:
            continue
        h = ht.get((sid, str(x["gyo"])))
        if h is not None and h != HANTEI_OK:
            continue
        if h is None and (sid, str(x["gyo"])) in _chigai_keys():
            continue
        out.append(dict(gyo=x["gyo"], kind=x["kind"], ji=x["ji_dasu"], kazu=x["kazu"], b_ji=x["b_ji"]))
    return out


def _chigai_keys():
    if "ckeys" not in _CACHE:
        _CACHE["ckeys"] = {(r["shiryo"], r["gyo"]) for r in read_chigai()}
    return _CACHE["ckeys"]


def danraku(kk, f, p):
    """ページの段落の字の並び（tools/kisai.py の段落の字と同じ形）。ページが無ければ None。"""
    ps = paragraphs(kk, f, p)
    return None if ps is None else [x["ji"] for x in ps]


# ---- OCR の下書きとの違い ----

def _kyori(P, T):
    """P と、T の中の続いた字のうち、いちばん近いものとの編集距離 → (距離, T の始め, T の終わり)。"""
    if not P:
        return 0, 0, 0
    prev = [0] * (len(T) + 1)
    start = list(range(len(T) + 1))
    for i, c in enumerate(P, 1):
        cur = [i] + [0] * len(T)
        cst = [0] * (len(T) + 1)
        for j, d in enumerate(T, 1):
            a = prev[j - 1] + (c != d)
            b = prev[j] + 1
            e = cur[j - 1] + 1
            if a <= b and a <= e:
                cur[j], cst[j] = a, start[j - 1]
            elif b <= e:
                cur[j], cst[j] = b, start[j]
            else:
                cur[j], cst[j] = e, cst[j - 1]
        prev, start = cur, cst
    j = min(range(len(T) + 1), key=lambda j: (prev[j], j))
    return prev[j], start[j], j


def ocr_kyori(P, T, sm=None):
    """行の比較の字 P と、OCR の下書きのページの比較の字 T → (距離, T の中の近い所)。P と同じ字の続きが T にあれば 0。
    無ければ、P と T の一致する所の大きい順に3つまで、その前後の窓で編集距離を求め、いちばん小さいもの。"""
    if not P or P in T:
        return 0, P
    if sm is None:
        sm = difflib.SequenceMatcher(None, autojunk=False)
        sm.set_seq2(T)
    sm.set_seq1(P)
    blocks = sorted((b for b in sm.get_matching_blocks() if b.size), key=lambda b: -b.size)[:3]
    best = (len(P), "")
    for b in blocks:
        s = max(0, b.b - b.a - 8)
        e = min(len(T), b.b + (len(P) - b.a) + 8)
        d, x, y = _kyori(P, T[s:e])
        if d < best[0]:
            best = (d, T[s:e][x:y])
    return best


NGRAM = 3


def _moji(c):
    """数える字か（文字と数字。記号と空白は数えない）。"""
    return unicodedata.category(c)[0] in "LN"


def ocr_chigai(ji, T, grams=None):
    """行の字 ji（そろえる前の字）のうち、OCR の下書きのページの比較の字 T に無い字の数（文字と数字だけを数え、記号は数えない）。
    行を空白で欄に分け、欄ごとに比較の字にして、欄が T にあれば 0。無ければ、欄の字は、その字を含む3字の続きのどれかが T の
    どこかにあれば T にあるとみる（OCR の下書きの読む順や、表の欄の並びの違いを数えないため。読み違いの1字は、ふつう1と数える）。
    3字より短い欄で T に無いものは、欄の字の数。"""
    if grams is None:
        grams = {T[i:i + NGRAM] for i in range(len(T) - NGRAM + 1)}
    n = 0
    for c in cells(ji):
        if not c or c in T:
            continue
        if len(c) < NGRAM:
            n += sum(_moji(x) for x in c)
            continue
        ok = [False] * len(c)
        for i in range(len(c) - NGRAM + 1):
            if c[i:i + NGRAM] in grams:
                for k in range(i, i + NGRAM):
                    ok[k] = True
        n += sum(1 for x, o in zip(c, ok) if not o and _moji(x))
    return n


def ocr_pages(inp, kk, f):
    t = inp.pt_text(kk, f, "ocr")
    if t is None:
        raise KakiError(f"OCR の下書き {kk}/{f} が入力に無い")
    ps = t.split("\f")
    if ps and not ps[-1].strip():
        ps = ps[:-1]
    return ps


def chigai_rows(inp):
    """一致した行のうち、OCR の下書きのそのページの字と3字以上違う行（段落にする行だけ）の並び。判定と memo は空。"""
    out = []
    fs = files()
    for (kk, f, p) in sorted(fs, key=lambda k: (KEIKAKU.index(k[0]), k[1], k[2])):
        la = page_gyo(kk, f, p)
        if la is None:
            continue
        T = norm(ocr_pages(inp, kk, f)[p - 1])
        grams = {T[i:i + NGRAM] for i in range(len(T) - NGRAM + 1)}
        sm = None
        for x in la:
            if not x["dasu"]:
                continue
            d = ocr_chigai(x["ji"], T, grams)
            if d >= CHIGAI_MIN:
                if sm is None:
                    sm = difflib.SequenceMatcher(None, autojunk=False)
                    sm.set_seq2(T)
                o = ocr_kyori(x["n"], T, sm)[1]
                out.append(dict(keikaku=kk, shiryo=shiryo_id(kk, f, p), gyo=str(x["gyo"]), kind=x["kind"],
                                ji=x["ji"].replace("\t", " | "), ocr=o, chigai=str(d), hantei="", memo=""))
    return out


def dumps(rows, cols):
    out = ["\t".join(cols)]
    for r in rows:
        if any("\t" in r[c] or "\n" in r[c] for c in cols):
            raise KakiError(f"{r['shiryo']} {r.get('gyo', '')} 行目：字にタブか改行がある")
        out.append("\t".join(r[c] for c in cols))
    return "\n".join(out) + "\n"


def kazu(inp=None):
    """計画ごとの数の行。"""
    out = []
    fs = files()
    for kk in KEIKAKU:
        ks_ = [k for k in fs if k[0] == kk]
        n = dict(page=len(ks_), gyo=0, icchi=0, dasu=0, danraku=0, kazu=0, suji_gyo=0)
        by = {}
        for k in ks_:
            la = page_gyo(*k)
            ps = paragraphs(*k)
            n["gyo"] += len(la)
            n["icchi"] += sum(x["icchi"] for x in la)
            n["danraku"] += len(ps)
            n["kazu"] += sum(x["kazu"] for x in ps)
            n["b_ji"] = n.get("b_ji", 0) + sum(x["b_ji"] > 0 for x in ps)
            n["suji_gyo"] += sum(x["kind"] in SUJI_KINDS for x in la)
            for x in la:
                b = by.setdefault(x["kind"] or "印なし", [0, 0])
                b[0] += 1
                b[1] += x["icchi"]
        n["shurui"] = by
        out.append((kk, n))
    return out


def kensa(inp):
    """問題の並び。"""
    bad = []
    fs = files()
    for kk in KEIKAKU:
        for f in sorted({k[1] for k in fs if k[0] == kk}):
            n = len(ocr_pages(inp, kk, f))
            for p in range(1, n + 1):
                y = fs.get((kk, f, p), {})
                if set(y) != set(YOMITE):
                    bad.append(f"{kk}/{f} の {p} ページ：読み手 {'・'.join(sorted(set(YOMITE) - set(y)))} の書き写しが無い")
            extra = [k for k in fs if k[0] == kk and k[1] == f and k[2] > n]
            bad += [f"{kk}/{f} の {k[2]} ページ：OCR の下書きに無いページ" for k in extra]
    for k, y in fs.items():
        for yy, path in y.items():
            with open(path, encoding="utf-8") as fh:
                t = fh.read()
            first = next((l.strip() for l in t.split("\n") if l.strip()), "")
            if first and not RE_KIND.match(first):
                bad.append(f"{os.path.relpath(path, inputs.ROOT)}：最初の行が部分の印（【見出し】など）でない（空のページは除く）")
    for r in read_nozoku():
        m = re.fullmatch(r"pt:([^/]+)/([^/]+)/([0-9]+)", r["shiryo"])
        if not m or (m.group(1), m.group(2), int(m.group(3))) not in fs or not r["riyu"]:
            bad.append(f"suji-nozoku.tsv：ページが書き写しに無いか、riyu が空（{r['shiryo']}）")
    seen = set()
    for i, r in enumerate(read_kigou(), 2):
        k = (r["keikaku"], r["shurui"])
        if r["keikaku"] not in KEIKAKU or r["shurui"] not in KIGOU_KATACHI or r["gazo"] not in KIGOU_KATACHI[r["shurui"]]:
            bad.append(f"kigou.tsv {i} 行目：keikaku、shurui（{'・'.join(KIGOU_KATACHI)}）か gazo の値が違う")
        if k in seen:
            bad.append(f"kigou.tsv {i} 行目：計画と種類の組が重なっている")
        seen.add(k)
        ps = r["kakunin"].split()
        for s_ in ps:
            m = re.fullmatch(r"pt:([^/]+)/([^/]+)/([0-9]+)", s_)
            if not m or (m.group(1), m.group(2), int(m.group(3))) not in fs or m.group(1) != r["keikaku"]:
                bad.append(f"kigou.tsv {i} 行目：確認したページ {s_} が、その計画の書き写しに無い")
        if not ps:
            bad.append(f"kigou.tsv {i} 行目：確認したページ（kakunin）が空")
    old = read_chigai()
    new = chigai_rows(inp)
    key = lambda r: [r[c] for c in CHIGAI_COLS if c not in ("hantei", "memo")]  # noqa: E731
    if [key(r) for r in old] != [key(r) for r in new]:
        d = [f"{i}: {key(o)} → {key(n_)}" for i, (o, n_) in enumerate(zip(old, new), 2) if key(o) != key(n_)][:10]
        bad.append(f"ocr-chigai.tsv が、作り直した行と違う（前 {len(old)} 行、作り直し {len(new)} 行。"
                   f"python3 -B tools/kakiutsushi.py --ichiran で作り直し、判定を書く）" + "".join("\n    " + x for x in d))
    for i, r in enumerate(old, 2):
        if r["hantei"] not in HANTEI:
            bad.append(f"ocr-chigai.tsv {i} 行目：hantei が {HANTEI} のどれでもない（{r['hantei']}）")
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--kensa", action="store_true")
    g.add_argument("--ichiran", action="store_true")
    g.add_argument("--page")
    a = ap.parse_args(argv)
    try:
        inp = inputs.Inputs()
        if a.page:
            m = re.fullmatch(r"pt:([^/]+)/([^/]+)/([0-9]+)", a.page)
            la = page_gyo(m.group(1), m.group(2), int(m.group(3))) if m else None
            if la is None:
                print(f"止めた：書き写しに無いページ（{a.page}）", file=sys.stderr)
                return 1
            for x in la:
                print(f"{x['gyo']}\t{x['kind']}\t{'一致' if x['icchi'] else '不一致'}{('・' + x['how']) if x['how'] else ''}"
                      f"\t{'段落' if x['dasu'] else ''}\t{'kazu' if x['kazu'] else ''}\t{x['ji'][:80]}")
            return 0
        if a.ichiran:
            old = {(r["shiryo"], r["gyo"], r["ji"]): r for r in read_chigai()}
            rows = chigai_rows(inp)
            for r in rows:
                o = old.get((r["shiryo"], r["gyo"], r["ji"]))
                if o:
                    r["hantei"], r["memo"] = o["hantei"], o["memo"]
            with open(CHIGAI_PATH, "w", encoding="utf-8") as f:
                f.write(dumps(rows, CHIGAI_COLS))
            print(f"書いた：{os.path.relpath(CHIGAI_PATH, inputs.ROOT)}（{len(rows)} 行。判定が空 "
                  f"{sum(not r['hantei'] for r in rows)}）")
            return 0
        if a.kensa:
            bad = kensa(inp)
            if bad:
                print(f"止めた：合わないものがある（{len(bad)} 件）", file=sys.stderr)
                print("\n".join("  - " + b for b in bad[:100]), file=sys.stderr)
                return 1
        cr = read_chigai()
        for kk, n in kazu(inp):
            c = [r for r in cr if r["keikaku"] == kk]
            hs = {h: sum(r["hantei"] == h for r in c) for h in HANTEI}
            print(f"{kk}：ページ {n['page']}、行（読み手 a）{n['gyo']}、一致 {n['icchi']}、出せる段落 {n['danraku']}"
                  f"（数値に使える印 {n['kazu']}。記号の所に b の字を使った段落 {n.get('b_ji', 0)}）、OCR の下書きと3字以上違う行 {len(c)}"
                  f"（{'、'.join(f'{h} {v}' for h, v in hs.items())}）")
            print("  種類ごとの行と一致：" + "、".join(f"{k} {v[1]}/{v[0]}" for k, v in
                                               sorted(n["shurui"].items(), key=lambda x: -x[1][0])))
        if a.kensa:
            print("書き写しの検査は全部通った")
    except (inputs.InputError, KakiError) as e:
        print(f"止めた：{e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
