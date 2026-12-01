"""論点のページの「議会での質問と答弁」と、質問項目のページの「議会での答弁」で、先に表示する文を、掲載している部分（会議録の
引用）から選ぶ（docs/design.md 4節の「先に表示する文」。2026-11-30 の依頼者の決定）。

文の形（文末・文頭・番号）と数は、表 docs/gamen-yoten.tsv から読む。このファイルには、文の形を書かない。
文は会議録のまま（字を直さない、言い換えない）。文の途中では切らない。前後や間を省いた所は「…」で示す。
"""
import csv
import os
import re
import unicodedata

import gamen
from gamen import E

TSV = os.path.join(gamen.REPO, "docs", "gamen-yoten.tsv")
COLUMNS = ["id", "shu", "katachi", "setsumei", "rei"]


class Katachi:
    """docs/gamen-yoten.tsv → 文の形（正規表現）、答えの向きの文末の語、除く語、数。"""

    def __init__(self, path=TSV):
        with open(path, encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
        if not rows or list(rows[0].keys()) != COLUMNS:
            raise SystemExit(f"止めた：{path} の列が {COLUMNS} でない")
        self.rows = rows
        self.re, self.kijun, muki, self.stop = {}, {}, [], set()
        for r in rows:
            if r["shu"] == "kijun":
                self.kijun[r["id"]] = int(r["katachi"])
            elif r["shu"].startswith("katachi-"):
                if r["id"] in self.re:
                    raise SystemExit(f"止めた：{path} の形の id が2行：{r['id']}")
                self.re[r["id"]] = re.compile(r["katachi"])
            elif r["shu"] == "muki":
                muki.append(r["katachi"])
            elif r["shu"] == "stop":
                self.stop.add(r["katachi"])
            else:
                raise SystemExit(f"止めた：{path} の知らない shu：{r['shu']}")
        self.re["muki"] = re.compile("(" + "|".join(sorted({re.escape(k) for k in muki}, key=len, reverse=True))
                                     + r")[^。]{0,12}。?$")

    def mondai(self):
        """例（rei）が、その形に当たらない行。"""
        return [f"{r['id']}：例が形に当たらない：{r['rei']}" for r in self.rows
                if r["rei"] and r["shu"].startswith("katachi-") and not self.re[r["id"]].search(r["rei"])]


_K = None


def kt():
    global _K
    if _K is None:
        _K = Katachi()
    return _K


def _variants():
    """会議録の検索と同じ異体字の表（入力の hino-council-search の dict/variants.json）。"""
    if not hasattr(_variants, "v"):
        import inputs
        _variants.v = inputs.Inputs().read_json(inputs.HS, "dict/variants.json")
    return _variants.v


def nz(s):
    """会議録の検索と同じ正規化（異体字の表 → NFKC → 小文字 → 空白を除く）。字ごとに行い、もとの字の位置を返す。"""
    v = _variants()
    out, pos = [], []
    for i, c in enumerate(s):
        m = unicodedata.normalize("NFKC", v.get(c, c)).lower()
        if m.strip() == "":
            continue
        for x in m:
            out.append(x)
            pos.append(i)
    return "".join(out), pos


# ---- 文に分ける ----

OPEN, CLOSE = "「『（(【", "」』）)】"


def bunkatsu(t):
    """部分の字 → 文の並び（字はそのまま。つなげると、もとの字に戻る）。かっこの中では区切らない。"""
    out, cur, depth = [], "", 0
    for c in t:
        cur += c
        if c in OPEN:
            depth += 1
        elif c in CLOSE:
            depth = max(0, depth - 1)
        elif c in "。？！?!" and depth == 0:
            out.append(cur)
            cur = ""
    if cur.strip():
        out.append(cur)
    elif cur and out:
        out[-1] += cur
    return out


# ---- 質問1つの部分を、発言ごと・やりとりごとに読む ----

# 発言の ID は英字を含むことがある（0000004568_gijiroku_0062 など）。ID の全体で同じ発言かを見分ける（docs/design.md 4節）
SID = re.compile(r"#sid=([0-9A-Za-z_]+)(?:&p=(\d+))?")


class Bubun:
    def __init__(self, it, KJ):
        self.it = it
        t = it.text
        self.text = t[1:-1] if gamen.is_quote(t) else t
        self.kind = KJ.kind(it)
        if self.kind is None:
            raise SystemExit(f"止めた：会議録の行の無い部分：{t[:40]}")
        self.spk = [k.text for k in it.kids if KJ.toben.match(k.text) or KJ.giin.match(k.text)][0]
        url = [k.text for k in it.kids if SID.search(k.text)]
        if len(url) != 1:
            raise SystemExit(f"止めた：会議録の発言へのリンクが1つでない：{t[:40]}")
        m = SID.search(url[0])
        self.sid, self.p = m.group(1), m.group(2)
        self.url = gamen.URL.search(url[0]).group(0)
        self.marks = [k.text for k in it.kids if k.text in KJ.F.words]
        self.bun = bunkatsu(self.text)


class Hatsugen:
    """同じ発言（sid）の、続いて掲載している部分。文の番号は、発言の中で通しの番号（0から）。
    発言者の行は、部分の番号の字（docs/design.md の danraku の文）を除いたもの。"""

    def __init__(self, parts, danraku_re):
        self.parts = parts
        self.danraku_re = danraku_re
        self.kind = parts[0].kind
        self.sid = parts[0].sid
        self.spk = danraku_re.sub("", parts[0].spk)
        self.bun = []  # (部分の番号, 部分の中の文の番号, 字)
        for i, b in enumerate(parts):
            for j, s in enumerate(b.bun):
                self.bun.append((i, j, s))


def hatsugen_list(items, KJ):
    rx = re.compile("　" + gamen.tmpl_re(KJ.D.teikei["danraku"]) + "$")
    out = []
    for it in items:
        b = Bubun(it, KJ)
        if out and out[-1].sid == b.sid:
            out[-1].parts.append(b)
            out[-1].__init__(out[-1].parts, rx)
        else:
            out.append(Hatsugen([b], rx))
    return out


def yaritori(hs):
    """発言の並び → やりとりの並び（[質問の発言…], [答弁の発言…]）。質問のあとに答弁が続く所で区切る。"""
    out = []
    for h in hs:
        if not out or (h.kind == "toi" and out[-1][1]):
            out.append(([], []))
        (out[-1][0] if h.kind == "toi" else out[-1][1]).append(h)
    return out


# ---- 論点の言葉 ----

def vocab(D):
    """論点ノートの名前の言葉（事項の表の名前・別名、グループの表の名前）と、それが出る名前の数。"""
    if not hasattr(vocab, "v"):
        import collections
        import jiko
        R = kt().re
        v = collections.Counter()
        names = [n for r in D.jiko.values() for n in [r["name"]] + r["betsumei"].split(";") if n]
        names += [r["matome"] for r in jiko.read_matome()]
        for n in names:
            for w in set(R["kotoba"].findall(n)):
                if len(w) >= 2:
                    v[w] += 1
        vocab.v = v
    return vocab.v


def kotoba_of(D, names, sub=True):
    """名前の並び → 言葉（正規化した字）。
    1. 名前の中の、漢字・カタカナ・英数（と「こども」）の2字以上のつながり（stop の語を除く）。
    2. 1 の言葉が4字以上の漢字・カタカナなら、その中にある、論点ノートの名前の言葉（vocab。漢字・カタカナの2字以上で、
       名前に出る数が sub-max 以下のもの）も言葉にする。2 は論点の名前・別名・グループの名前だけ（sub=True）。"""
    K = kt()
    R, STOP, SUB_MAX = K.re, K.stop, K.kijun["sub-max"]
    out = set()
    V = vocab(D)
    for n in names:
        for w in R["kotoba"].findall(n):
            if w in STOP or len(w) < 2:
                continue
            out.add(nz(w)[0])
            if sub and len(w) >= 4 and R["kanji"].match(w):
                for i in range(len(w)):
                    for j in range(i + 2, len(w) + 1):
                        x = w[i:j]
                        if x != w and x in V and V[x] <= SUB_MAX and x not in STOP and R["kanji"].match(x):
                            out.add(nz(x)[0])
    return out


def hits(s, words):
    """文の字の中の、言葉の位置 [(始め, 終わり)]（もとの字の位置）。"""
    t, pos = nz(s)
    out = []
    for w in words:
        k = t.find(w)
        while k >= 0:
            out.append((pos[k], pos[k + len(w) - 1] + 1))
            k = t.find(w, k + 1)
    out.sort()
    merged = []
    for a, b in out:
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
        else:
            merged.append((a, b))
    return merged


# ---- 文の形 ----

def bun_kata(h):
    """発言の文ごとの形 → [{'nozoku', 'tou', 'matome', 'yobo', 'muki', 'bango', 'kazu'}]。"""
    K = kt()
    R, N = K.re, K.kijun["iinaoshi-nagasa"]
    out = []
    for _, _, s in h.bun:
        s = s.strip()
        f = {"bango": bool(R["bango"].search(s)), "kazu": bool(R["kazu-bun"].search(s))}
        if h.kind == "kotae":
            nagai = len(s) > K.kijun["iinaoshi-nagai"]
            ii = bool(R["iinaoshi"].search(s))
            if ii and R["iinaoshi-tada"].search(s) and not R["iinaoshi-toi"].search(s) and len(s) > N:
                ii = False
            if nagai:
                ii = False   # 問いを言い直す形でも、iinaoshi-nagai を超える文は答えの中身を含む文として除かない
            f["nozoku"] = bool(R["uke"].search(s) or (R["uke-sai"].search(s) and not nagai) or R["aisatsu"].search(s) or ii
                               or R["iinaoshi2"].search(s)
                               or (f["bango"] and len(s) <= N and R["iinaoshi-tokoro"].search(s))
                               or len(s) <= 4
                               or (s.startswith("ただいま") and not R["muki"].search(s) and not f["kazu"]
                                   and len(s) <= K.kijun["tadaima-nagasa"]))
            f["tou"] = f["matome"] = f["yobo"] = False
            f["muki"] = bool(R["muki"].search(s)) and not f["nozoku"]
        else:
            f["nozoku"] = bool(R["maeoki"].search(s) or R["aisatsu"].search(s) or len(s) <= 4)
            f["tou"] = bool(R["tou"].search(s)) and not f["nozoku"]
            # まとめて問う文：指示語で問う60字以下の文か、問う言い方の前が8字以下の20字以下の文
            f["matome"] = f["tou"] and ((bool(R["matome"].search(s)) and len(s) <= 60)
                                        or (len(s) <= 20 and R["tou"].search(s).start() <= 8))
            f["yobo"] = (not f["tou"]) and bool(R["yobo"].search(s)) and not f["nozoku"]
            f["muki"] = False
        out.append(f)
    return out


def uke_dake(h):
    """掲載している部分の文が、どれも選ばない文に当たる発言か（docs/design.md 4節の「受けの文だけの発言」）。"""
    return all(f["nozoku"] for f in bun_kata(h))


def mieru(hs):
    """同じやりとりの同じ側の発言の並び → 先に表示する発言の並び。受けの文だけの発言は、ほかに選べる文のある発言があれば
    先に表示しない（docs/design.md 4節の「受けの文だけの発言」）。→ (表示する発言, 表示しない発言)"""
    ari = [h for h in hs if not uke_dake(h)]
    if not ari:
        return list(hs), []
    return ari, [h for h in hs if uke_dake(h)]


def keisai_basho(D):
    """発言の部分が、どの論点のページの「議会での質問と答弁」に掲載されているか（docs/design.md 4節の「受けの文だけの発言の続きの場所」）。
    MCP の応答の issue の「議会での質問と答弁」の節の、会議録の発言へのリンク（#sid=…&p=…）から読む。
    → (発言の ID → {部分の番号: {論点の ID}}, 論点の ID → 論点の名前〔論点のページの題と同じ字〕)。D に覚えておく。"""
    if hasattr(D, "_keisai_basho"):
        return D._keisai_basho
    import collections
    import gamen_ronten
    N = gamen_ronten.section_names(D)
    O = D.d["outou"]["issue"]
    kagi = gamen.Kesu(D).kagi
    idx = collections.defaultdict(lambda: collections.defaultdict(set))
    names = {}
    for iid in D.jiko:
        if f"issue={iid}" not in O and f"issue={iid}&page=1" not in O:
            continue
        title, _, secs, _ = gamen.read_issue(D, iid)
        names[iid] = kagi.sub("", title)
        s = secs.get(N["gikai"])
        if s is None:
            continue
        for k, g in s.groups.items():
            if not k:
                continue
            for it in g.items:
                u = [c.text for c in it.kids if SID.search(c.text)]
                if len(u) != 1:
                    raise SystemExit(f"止めた：会議録の発言へのリンクが1つでない（{iid}）：{it.text[:40]}")
                m = SID.search(u[0])
                idx[m.group(1)][m.group(2)].add(iid)
    D._keisai_basho = (idx, names)
    return D._keisai_basho


def bubun_no(p):
    """部分の番号（&p= の字。無いときは発言が1つの部分だけのもの）→ 並べるための数。"""
    return int(p) if p else 0


def kugiri(kata):
    """番号のある問い・答え（文頭の「１点目」「まず」「次に」など）で区切った、文の番号の範囲 [(始め, 終わり)]。"""
    st = sorted(set([0] + [i for i, f in enumerate(kata) if f["bango"] and i > 0]))
    return [(a, (st[k + 1] if k + 1 < len(st) else len(kata))) for k, a in enumerate(st)]


def omomi(D, w):
    """言葉（正規化した字）の重み。その言葉が名前か別名に出る論点の数（df）が少ないほど強い：1 / √max(df, 1)。
    df が jaku-df 以下の言葉を強い言葉とする。"""
    if not hasattr(omomi, "names"):
        omomi.names = ["\n".join(nz(n)[0] for n in [r["name"]] + r["betsumei"].split(";") if n) for r in D.jiko.values()]
        omomi.c = {}
    if w not in omomi.c:
        df = sum(1 for n in omomi.names if w in n)
        omomi.c[w] = (1 / max(df, 1) ** 0.5, df <= kt().kijun["jaku-df"])
    return omomi.c[w]


def tensu(D, s, words):
    """文の字に出る言葉の重みの和と、強い言葉が出るか。"""
    t = nz(s)[0]
    ws = [omomi(D, w) for w in words if w in t]
    return sum(x for x, _ in ws), any(k for _, k in ws)


def erabu_toi(h, words, max_bun):
    """質問：区切りごとに1文（言葉の出る問う文、無ければ区切りの最後の問う文。まとめて問う文より、前の具体的な問う文）。
    問う文が無い区切りは、求める・要望する文。2巡めで、区切りの中のほかの問う文、言葉の数の多い文。"""
    n = len(h.bun)
    kata = bun_kata(h)
    nhit = [len(hits(s, words)) for _, _, s in h.bun]
    ok = [i for i in range(n) if not kata[i]["nozoku"]] or list(range(n))
    hit = [i for i in ok if nhit[i]]
    kg = kugiri(kata)
    why, order = {}, []

    def add(i, w):
        if i not in why:
            why[i] = w
            order.append(i)

    reps, rest = [], []
    for a, b in kg:
        t = [i for i in ok if a <= i < b and kata[i]["tou"]]
        if [i for i in t if not kata[i]["matome"]]:
            t = [i for i in t if not kata[i]["matome"]]
        if not t:
            t = [i for i in ok if a <= i < b and kata[i]["yobo"]]
        if not t:
            continue
        th = [i for i in t if nhit[i]]
        r = max(th, key=lambda i: (nhit[i], i)) if th else t[-1]
        reps.append((r, bool(th)))
        rest += [i for i in t if i != r]
    for i, hh in sorted(reps, key=lambda x: (not x[1], x[0])):
        add(i, "tou" if kata[i]["tou"] else "yobo")
    for i in sorted(rest, key=lambda i: (not nhit[i], i)):
        add(i, "tou" if kata[i]["tou"] else "yobo")
    for i in sorted(hit, key=lambda i: (-nhit[i], i)):
        add(i, "kotoba")
    if not why:
        f = [i for i in ok if kata[i]["tou"]] or [i for i in ok if kata[i]["yobo"]]
        for i in f:
            add(i, "kata")
        if not why:
            add(ok[0], "hajime")
    sel = order[:max_bun]
    return sorted(sel), {i: why[i] for i in sel}


def erabu(D, h, words, hissu=None):
    """発言 → (選んだ文の番号の並び〔0 から〕, 理由 {番号: 理由}。理由の並びは選んだ順)。
    答弁は次のとおり（docs/design.md 4節の「先に表示する文」）。
      範囲：番号のある区切りが2つ以上あり、言葉が出る区切りが一部だけなら、その区切りから。強い言葉が出る区切りがあれば、
        強い言葉が出る区切りだけから。
      (i) muki：答えの向きを述べる文のうち言葉が出るもの。重みの和の大きいもの、同じなら後ろのもの。
          無ければ muki-ato（言葉の文のすぐ後の答えの向きの文）。
      (ii) kazu：数字と言葉が同じ文にある文。重みの和の大きいもの、同じなら前のもの。(i) の文が数字と言葉の文なら足さない。
      そのあと、選んでいない区切りの1つめの候補、残りの候補（答えの向き → 数字 → 言葉の重み）の順で、max-bun まで。
    hissu（リスト）を渡すと、(i)(ii) で選んだ文の数（字の数で削らない文の数）を足す。質問は 1。"""
    K = kt()
    max_bun = K.kijun["max-bun"]
    if h.kind == "toi":
        if hissu is not None:
            hissu.append(1)
        return erabu_toi(h, words, max_bun)
    n = len(h.bun)
    kata = bun_kata(h)
    sc = [tensu(D, s, words) for _, _, s in h.bun]
    ok = [i for i in range(n) if not kata[i]["nozoku"]] or list(range(n))
    kg = kugiri(kata)
    han = set(ok)
    hit = [i for i in ok if sc[i][0] > 0]
    if len(kg) >= 2:
        use = [(a, b) for a, b in kg if any(sc[i][1] for i in range(a, b) if i in han)]
        if not use:
            use = [(a, b) for a, b in kg if any(sc[i][0] > 0 for i in range(a, b) if i in han)]
        if use and len(use) < len(kg):
            han = {i for a, b in use for i in range(a, b)} & set(ok)
            kg = use
    hit = [i for i in hit if i in han]
    why, order = {}, []
    muki_ato_min = K.kijun["muki-ato-min"]

    def add(i, w):
        if i not in why and i in han and len(order) < max_bun:
            why[i] = w
            order.append(i)

    def muki_ato(a, b):
        out = []
        for i in [x for x in hit if a <= x < b]:
            for j in (i + 1, i + 2):
                if j < b and j in han and kata[j]["muki"] and sc[j][0] == 0 and len(h.bun[j][2].strip()) >= muki_ato_min:
                    out.append(j)
                    break
        return out

    m = [i for i in hit if kata[i]["muki"]]
    if m:
        add(max(m, key=lambda i: (sc[i][0], i)), "muki")
    else:
        ma = muki_ato(0, n)
        if ma:
            add(ma[-1], "muki-ato")
    if not any(kata[i]["kazu"] and sc[i][0] > 0 for i in order):
        k = [i for i in hit if kata[i]["kazu"] and i not in why]
        if k:
            add(max(k, key=lambda i: (sc[i][0], -i)), "kazu")
    if hissu is not None:
        hissu.append(max(1, len(order)))

    def cands(a, b):
        hh = [i for i in hit if a <= i < b]
        c = [(i, "muki") for i in sorted([i for i in hh if kata[i]["muki"]], key=lambda i: (-sc[i][0], -i))]
        c += [(j, "muki-ato") for j in muki_ato(a, b)]
        c += [(i, "kazu") for i in hh if kata[i]["kazu"]]
        c += [(i, "kotoba") for i in sorted(hh, key=lambda i: (-sc[i][0], i))]
        return c
    cs = [cands(a, b) for a, b in kg]
    for (a, b), c in zip(kg, cs):
        if c and not any(a <= i < b for i in order):
            add(*c[0])
    for c in cs:
        for i, w in c:
            add(i, w)
    if not why:
        for i in reversed([i for i in ok if kata[i]["muki"]]):
            add(i, "kata")
        if not why:
            add(ok[0], "hajime")
    return sorted(order), {i: why[i] for i in order}


def shogo(h, sel):
    """選んだ文が、原文（部分の字）にそのままあるか。"""
    for i in sel:
        pi, _, s = h.bun[i]
        if s not in h.parts[pi].text:
            return False
    return True


def jisu(hs_sel):
    return sum(len(h.bun[i][2]) for h, sel in hs_sel for i in sel)


def kezuru(hs_sel, limit, keep=None):
    """1つの側（質問か答弁）の [(発言, 選んだ番号)] を、字の数の目安（limit）までにする。
    各発言の初めの keep[k] 個の文（無ければ1つ）は残し、それより後を、字が目安を超える分だけ後ろから外す。"""
    total = jisu(hs_sel)
    out = [(h, list(sel)) for h, sel in hs_sel]
    keep = keep or [1] * len(out)
    while total > limit:
        cand = [(k, sel) for k, (h, sel) in enumerate(out) if len(sel) > keep[k]]
        if not cand:
            break
        k, sel = cand[-1]
        i = sel.pop()
        total -= len(out[k][0].bun[i][2])
    return out


# ---- HTML ----

def mark_words(s, words):
    if not words:
        return E(s)
    out, p = "", 0
    for a, b in hits(s, words):
        out += E(s[p:a]) + f'<b class="ln-yh">{E(s[a:b])}</b>'
        p = b
    return out + E(s[p:])


def yoten_text_html(h, sel, words):
    """選んだ文を、もとの順に並べる。前後や間を省いた所は「…」。"""
    if not sel:
        return ""
    out = ""
    prev = None
    for i in sel:
        s = h.bun[i][2].strip()
        if (prev is None and i > 0) or (prev is not None and i != prev + 1):
            out += "…"
        out += mark_words(s, words)
        prev = i
    if sel[-1] < len(h.bun) - 1:
        out += "…"
    return out


def full_part_html(KJ, it, sel_in_part):
    """部分1つの、いままでの形（KJ.html）。先に表示した文には印（ln-ys）を付ける。字は同じ。"""
    h = KJ.html(it)
    if not sel_in_part:
        return h
    t = it.text[1:-1] if gamen.is_quote(it.text) else it.text
    q = E(t).replace("\n", "<br>")
    if q not in h:
        raise SystemExit(f"止めた：部分の字が、いままでの形の中に見つからない：{t[:30]}")
    nq = ""
    for j, s in enumerate(bunkatsu(t)):
        es = E(s).replace("\n", "<br>")
        nq += f'<span class="ln-ys">{es}</span>' if j in sel_in_part else es
    return h.replace(q, nq, 1)


class Hyoji:
    """1つの論点のページ（か、質問項目のページの論点1つ）で、先に表示する文を表示する。
    kiroku に (発言, 選んだ番号, 表示した番号) を残す（検査と、文の数の集計に使う）。"""

    def __init__(self, D, iid, KJ, soto=False, files=None):
        """soto が真のときは、「掲載している部分をすべて表示」の中身を、ページに書かず self.soto に順に残す
        （論点のページ。tools/build_gamen.py が論点ごとの別のファイルに書き、押したときに読む。docs/design.md 4節の
        「論点ノートの画面」の「ページの大きさ」）。偽のときは、ページの中に書く（質問項目のページ。1つのファイルで開くため）。
        files は、同じフォルダに作る論点のページ（論点の ID → ファイルの名前）。受けの文だけの発言に添える、ほかの部分を掲載している
        論点（docs/design.md 4節の「受けの文だけの発言の続きの場所」）は、ここにある論点だけを並べる。"""
        self.D, self.iid, self.KJ = D, iid, KJ
        self.K = D.K
        row_names, groups = ronten_names(D, iid)
        self.base = kotoba_of(D, row_names + groups)
        self.kiroku = []
        self.zen = []   # すべての発言の (発言, 選んだ番号, 表示した番号)。検査と集計に使う
        self.kakushi = []   # 受けの文だけで、先に表示しなかった発言（集計に使う）
        self.hissu = {}
        self.soto = [] if soto else None
        self.files = files or {}
        self.hoka_soeta = []    # 続きの場所を添えた発言 (発言の ID, [論点の ID])
        self.hoka_nashi = []    # 受けの文だけで表示したが、ほかの部分がどの論点のページにも無い発言 (発言の ID, 部分の番号, 全部の部分の番号)
        self.card_hoka = {}     # このカードで添えた文（(発言の ID, 最初の部分の番号) → HTML）。「すべて表示」でも同じ文を添える

    def hoka(self, h):
        """受けの文だけの発言の、ほかの部分を掲載している論点（部分の番号の小さい順。同じなら論点の ID の順）→ [論点の ID]。"""
        idx, _ = keisai_basho(self.D)
        own = {b.p for b in h.parts}
        saisho = {}
        for p, iids in idx.get(h.sid, {}).items():
            if p in own:
                continue
            for i in iids:
                if i != self.iid and i in self.files:
                    saisho[i] = min(saisho.get(i, bubun_no(p)), bubun_no(p))
        return sorted(saisho, key=lambda i: (saisho[i], i))

    def hoka_html(self, h):
        """受けの文だけの発言に添える文（gamen-yo-hoka）。添えないときは空。"""
        if not uke_dake(h):
            return ""
        key = (h.sid, h.parts[0].p)
        if key in self.card_hoka:
            return self.card_hoka[key]
        ids = self.hoka(h)
        if not ids:
            idx, _ = keisai_basho(self.D)
            self.hoka_nashi.append((h.sid, [b.p for b in h.parts], sorted(idx.get(h.sid, {}), key=bubun_no)))
            self.card_hoka[key] = ""
            return ""
        _, names = keisai_basho(self.D)
        K = self.K
        mae, ato = K.bun("gamen-yo-hoka-mei", name="\0").split("\0")
        nm = "".join(f'{E(mae)}<a href="{E(self.files[i])}"><span class="namae">{E(names[i])}</span></a>{E(ato)}' for i in ids)
        b0, b1 = K.bun("gamen-yo-hoka", names="\0").split("\0")
        out = f'<p class="ln-ynote ln-yhoka">{E(b0)}{nm}{E(b1)}</p>'
        self.hoka_soeta.append((h.sid, ids))
        self.card_hoka[key] = out
        return out

    def turn(self, h, sel, words, hizuke=False):
        """発言1つの表示。hizuke=True は、会議録の行の日付を残す（質問項目のページ）。"""
        K = self.K
        role = K.bun("gamen-role-kotae") if h.kind == "kotae" else K.bun("gamen-role-toi")
        kaigi = self.D.teikei["kaigiroku-toben"].split("{hi}")[0]
        spk = h.spk if hizuke else re.sub("^" + re.escape(kaigi) + "[^　]+　", "", h.spk)
        used_parts = sorted({h.bun[i][0] for i in sel})
        marks = []
        for pi in used_parts:
            for m in h.parts[pi].marks:
                if m not in marks:
                    marks.append(m)
        url = h.parts[used_parts[0]].url if used_parts else h.parts[0].url
        link = K.bun("gamen-yo-link")
        src = "".join(self.KJ.F.mark(m) for m in marks) + f"<span>{gamen.a_ext(url, E(link))}</span>"
        return (f'<div class="ln-turn {h.kind} ln-yo"><p class="spk"><span class="role">{E(role)}</span>'
                f'<span class="namae">{E(spk)}</span></p><p class="ln-yq"><span class="inyo">{yoten_text_html(h, sel, words)}</span></p>'
                f'<p class="ln-src">{src}</p>{self.hoka_html(h)}</div>')

    def erabu(self, h, words):
        k = []
        sel = list(erabu(self.D, h, words, hissu=k)[1])  # 選んだ順。字の数で削るときは、後に選んだ文から外す
        self.hissu[id(h)] = k[0]
        return sel

    def yaritori_html(self, toi, kotae, words, sels):
        """やりとり1つ。質問の側と答弁の側の字の数をそろえる：両方があるときは、どちらの側も、
        少ない側の字の数の2倍（min-ji より少なければ min-ji）と max-ji の小さいほうまで（kezuru）。"""
        K = kt()
        MAX_JI, MIN_JI = K.kijun["max-ji"], K.kijun["min-ji"]
        out = ""
        sides = []
        for side in (toi, kotae):
            mi, ka = mieru(side)
            self.kakushi += ka
            sides.append([(h, sels[id(h)]) for h in mi])
        keeps = [[self.hissu.get(id(h), 1) for h, _ in x] for x in sides]
        limit = MAX_JI
        if all(sides):
            limit = min(MAX_JI, max(MIN_JI, 2 * min(jisu(kezuru(x, MAX_JI, kp)) for x, kp in zip(sides, keeps))))
        for hs, kp in zip(sides, keeps):
            for h, sel in kezuru(hs, limit, kp):
                sel = sorted(sel)
                self.kiroku.append((h, sels[id(h)], sel))
                self.zen.append((h, sels[id(h)], sel))
                out += self.turn(h, sel, words)
        return f'<div class="ln-yt">{out}</div>'

    def card_body(self, items, title):
        """質問項目1つの部分（応答の続きの項目）→ 本文の HTML（先に表示する文、再質問と答弁、すべて表示）。"""
        K = self.K
        self.kiroku = []
        self.card_hoka = {}
        words = self.base | kotoba_of(self.D, [title], sub=False)
        hs = hatsugen_list(items, self.KJ)
        sels = {id(h): self.erabu(h, words) for h in hs}
        yt = yaritori(hs)
        out = ""
        has_toi = any(h.kind == "toi" for h in hs)
        has_kotae = any(h.kind == "kotae" for h in hs)
        if not has_toi:
            out += f'<p class="ln-ynote">{E(K.bun("gamen-yo-kotae-dake"))}</p>'
        elif not has_kotae:
            out += f'<p class="ln-ynote">{E(K.bun("gamen-yo-toi-dake"))}</p>'
        out += self.yaritori_html(*yt[0], words, sels)
        if len(yt) > 1:
            sai = K.bun("gamen-yo-sai", n=len(yt) - 1)
            out += (f'<details class="ln-more ln-ysai"><summary>{E(sai)}</summary>'
                    + "".join(self.yaritori_html(t, k, words, sels) for t, k in yt[1:]) + "</details>")
        # 答弁の部分だけを掲載している質問項目は、答弁の文にする（docs/design.md 3節の gamen-yo-zenbun-toben）
        zen = K.bun("gamen-yo-zenbun-toben", n=len(items)) if not has_toi else K.bun("gamen-yo-zenbun", n=len(items))
        out += self.zenbun(items, zen)
        return out

    def zenbun(self, items, summary):
        """掲載している部分をすべて表示（いままでの形。表示した文に色）。印刷では開かない（gamen.py の SCRIPT と CSS）。"""
        K = self.K
        disp = {}
        for h, sel0, sel in self.kiroku:
            for i in sel:
                pi, j, _ = h.bun[i]
                disp.setdefault(id(h.parts[pi].it), set()).add(j)
        # 受けの文だけの発言に添えた文は、同じ発言の最後の部分のあとにも添える
        soe = {}
        for h in hatsugen_list(items, self.KJ):
            x = self.card_hoka.get((h.sid, h.parts[0].p), "")
            if x:
                soe[id(h.parts[-1].it)] = x
        full = "".join(full_part_html(self.KJ, it, disp.get(id(it), set())) + soe.get(id(it), "") for it in items)
        setsumei = K.bun("gamen-yo-zenbun-setsumei")
        if self.soto is not None:
            # 中身は別のファイル（番号は、この論点の中の順）。押したときに、gamen.py の SCRIPT が読んで ln-zenin に入れる
            self.soto.append(full)
            return (f'<details class="ln-more ln-yzen" data-zen="{len(self.soto) - 1}"><summary>{E(summary)}</summary>'
                    f'<p class="ln-ynote">{E(setsumei)}</p><div class="ln-zenin"></div></details>')
        return (f'<details class="ln-more ln-yzen"><summary>{E(summary)}</summary>'
                f'<p class="ln-ynote">{E(setsumei)}</p>{full}</details>')

    def toben_body(self, items, title):
        """質問項目のページの「議会での答弁」の、質問1つ分（答弁の部分だけ）→ HTML。"""
        K = self.K
        MAX_JI = kt().kijun["max-ji"]
        words = self.base | (kotoba_of(self.D, [title], sub=False) if title else set())
        hs = hatsugen_list(items, self.KJ)
        self.kiroku = []
        self.card_hoka = {}
        out = ""
        hs, ka = mieru(hs)
        self.kakushi += ka
        for h in hs:
            sel = self.erabu(h, words)
            for h2, s2 in kezuru([(h, sel)], MAX_JI, [self.hissu.get(id(h), 1)]):
                s2 = sorted(s2)
                self.kiroku.append((h2, sel, s2))
                self.zen.append((h2, sel, s2))
                out += self.turn(h2, s2, words, hizuke=True)
        zen = K.bun("gamen-yo-zenbun-toben", n=len(items))
        return f'<div class="ln-ytb">{out}{self.zenbun(items, zen)}</div>'


def ronten_names(D, iid):
    """論点の名前・別名と、論点が分類されているグループの名前。"""
    row = D.jiko_row(iid)
    names = [row["name"]] + [x for x in row["betsumei"].split(";") if x]
    I = gamen.ichi(D)
    gs = sorted({I.groups[p["gid"]][0] for p in I.of(iid) if p["gid"] and p["gid"] in I.groups})
    return names, gs
