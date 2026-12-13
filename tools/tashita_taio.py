"""足した論点の質問との対応の読み取り（taio/yomi-tashita/。2026-12-13。案）の、対象の一覧と、読み手に渡す材料を作る。

2026-12-13 に、計画の読み取りの続きで「論点の一覧に無い話題の候補を論点に足す」とした論点（事項の表 teigi/jiko.tsv の chu に
TASHITA_CHU の字がある行）は、質問と事項の対応（taio/shudai.tsv）が無い。この論点だけについて、すでに読んだ質問を、生成AIの
読み手2人（互いの結果を見ない別の文脈）がもう一度読み、論点を主題にしている段落を付ける（依頼者の決定 2026-12-13。全数の
付け直しは12月19日以降）。読み手の出力から taio/shudai.tsv の行を作るツールは、まだ無い（試しの読みの結果を見てから作る）。

使い方：
  python3 -B tools/tashita_taio.py --ichiran
      対象の論点の一覧（taio/yomi-tashita/taisho.tsv）が事項の表と合うかを確認し、テーマごとの候補の質問の数と、材料の字の数を出す
  python3 -B tools/tashita_taio.py --taisho
      taio/yomi-tashita/taisho.tsv を、事項の表と資料の段落と事項の対応（taio/kisai.tsv）から書く
  python3 -B tools/tashita_taio.py --zairyo <フォルダ> [--ronten <id>,<id>...] [--jogen <字の数>]
      読み手に渡す材料（束ごとの本文、論点の材料、束の並び）をフォルダに書く。--ronten を付けると、その論点のテーマの質問だけで
      束を作り、論点の材料もその論点だけにする（試しの読み）。リポジトリの中には書かない

読む質問の範囲（案1）：論点のテーマ（事項の表の theme。2つあれば両方）で、すでに読んだ質問。
  - 総合計画の分野のテーマ（b02〜b34）：taio/yomi-b<分野>/taba.json の題（質問と題の番号）。本文は題の範囲の段落（SCHEMA.md 7.10）
  - 4つのテーマ（hoiku、kaigo、kokyo、chiiki）：taio/yomi-<テーマ>/taba.json の質問。本文は議員の区切りの全部の段落
  - 議案への質疑：taio/shudai.tsv で、そのテーマの行がある質疑の区切りと議案（question が sq: の行）。本文は区切りの全部
    （tools/shitsugi.py の zairyo と同じ字）
本文は、議員の名前を伏せ（○○）、議長の発言を除く。段落の番号は SCHEMA.md §2 の数え方。
"""
import argparse
import collections
import csv
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import inputs  # noqa: E402
import jiko  # noqa: E402

DIR = os.path.join(inputs.ROOT, "taio", "yomi-tashita")
TAISHO_PATH = os.path.join(DIR, "taisho.tsv")
TAISHO_COLS = ["id", "theme", "name", "shurui", "kihon", "matome", "kisai", "shiryo"]
TASHITA_CHU = "論点の一覧に無い話題の候補を論点に足す"
SHUDAI_PATH = os.path.join(inputs.ROOT, "taio", "shudai.tsv")
KISAI_PATH = os.path.join(inputs.ROOT, "taio", "kisai.tsv")
JOGEN = 60000          # 1つの束の本文の字の上限の目安（質問1つがこれを超えるときは、その質問だけの束にする）
GIJO_OWARI = ("次に", "終わります", "休憩", "散会", "延会", "日程")   # 議員の区切りの終わりを示す議長の発言の字


def _idx(sid):
    return int(sid.rsplit("_", 1)[1])


def _head(sid):
    return sid.rsplit("_", 1)[0]


def read_tsv(path, cols=None):
    with open(path, encoding="utf-8", newline="") as f:
        return inputs.read_tsv(f.read(), os.path.relpath(path, inputs.ROOT), cols)


def tashita(jiko_rows):
    """事項の表のうち、足した論点の行（表の順）。"""
    return [r for r in jiko_rows if TASHITA_CHU in r["chu"]]


def taisho_rows(jiko_rows, kisai_rows):
    """→ taisho.tsv の行。kisai は資料の段落と事項の対応の行の数、shiryo は資料のページの ID（「,」でつなぐ。表の順）。"""
    by = collections.OrderedDict()
    for r in kisai_rows:
        by.setdefault(r["jiko"], []).append(r["shiryo"])
    out = []
    for r in tashita(jiko_rows):
        ss = by.get(r["id"], [])
        out.append(dict(id=r["id"], theme=r["theme"], name=r["name"], shurui=r["shurui"], kihon=r["kihon"],
                        matome=r["matome"], kisai=str(len(ss)), shiryo=",".join(dict.fromkeys(ss))))
    return out


def dumps(rows, cols):
    s = io.StringIO()
    s.write("\t".join(cols) + "\n")
    for r in rows:
        s.write("\t".join(r[c] for c in cols) + "\n")
    return s.getvalue()


# ---- 読む質問の範囲 ----

def theme_dai(theme):
    """テーマで読んだ一般質問 → [(question, n)]。分野のテーマは題の番号あり、4つのテーマは空。"""
    with open(os.path.join(inputs.ROOT, "taio", f"yomi-{theme}", "taba.json"), encoding="utf-8") as f:
        taba = json.load(f)
    out = []
    for t in taba:
        for x in t:
            k = (x["question"], x["n"]) if isinstance(x, dict) else (f"iq:{x}", "")
            if k not in out:
                out.append(k)
    return out


def theme_shitsugi(theme, shudai_rows):
    """taio/shudai.tsv で、そのテーマの行がある質疑の区切りと議案 → [(question, 議案)]（表の順）。"""
    return list(dict.fromkeys((r["question"], r["n"]) for r in shudai_rows
                              if r["question"].startswith("sq:") and r["theme"] == theme))


def themes_of_taisho(rows):
    return list(dict.fromkeys(t for r in rows for t in jiko.themes_of(r)))


# ---- 読む範囲を絞る（案2・案3。対応を決めるのではなく、読む質問を減らすためだけに使う） ----

ICHI_PATH = os.path.join(inputs.ROOT, "taio", "ichi.tsv")
RE_GO = re.compile(r"[一-龥々ァ-ヶー0-9A-Za-zＡ-Ｚａ-ｚ０-９]{2,}")
GO_NOZOKU = {"推進", "充実", "確保", "整備", "支援", "強化", "向上", "状況", "活用", "維持", "検討", "促進", "創出", "構築",
             "設置", "改善", "指定", "機能", "計画", "地域", "町民", "住民"}


def kihon_map(jiko_rows):
    """事項の ID → 基本施策の番号の字の集まり（事項の表の kihon。空なら taio/ichi.tsv の oku のうち、基本施策まであるもの）。"""
    ichi = collections.defaultdict(set)
    for r in read_tsv(ICHI_PATH):
        if "(" in r["oku"]:
            ichi[r["jiko"]].add(r["oku"])
    out = {}
    for r in jiko_rows:
        ks = {k for k in r["kihon"].split(",") if k}
        out[r["id"]] = ks or ichi.get(r["id"], set())
    return out


def tonari(r, jiko_rows, kmap, tashita_ids):
    """足した論点 r の、同じテーマで基本施策が重なる、いまある論点の ID の集まり（基本施策の行を含む）。"""
    ks = kmap[r["id"]]
    ths = set(jiko.themes_of(r))
    return {x["id"] for x in jiko_rows if x["id"] not in tashita_ids and ks & kmap[x["id"]]
            and ths & set(jiko.themes_of(x))}


def go_of(name):
    """論点の名前 → 語（漢字・片仮名・英数字の2字以上の続き。GO_NOZOKU を除く）。"""
    return [g for g in RE_GO.findall(name) if g not in GO_NOZOKU]


# ---- 本文 ----

class Honbun:
    """一般質問の議員の区切りと題の範囲の本文、議案への質疑の区切りの本文を作る。"""

    def __init__(self, inp):
        self.inp = inp
        self.sp = inp.statements()
        self.ip = inp.ippan()
        self.order = collections.defaultdict(list)
        for s in self.sp:
            self.order[_head(s)].append(s)
        for v in self.order.values():
            v.sort(key=_idx)
        froms = collections.defaultdict(list)
        for f in self.ip:
            froms[_head(f)].append(f)
        self.next_from = {}
        for v in froms.values():
            v.sort(key=_idx)
            for a, b in zip(v, v[1:] + [None]):
                self.next_from[a] = b
        members = {r["member"] for rs in self.ip.values() for r in rs if r["member"]}
        members |= {x["name"] for x in self.sp.values()
                    if re.fullmatch(r"\d+番", x.get("role") or "") and x.get("name")}
        sei = {m[:L] for m in members for L in range(1, min(4, len(m)))}
        sei |= {x.replace("髙", "高") for x in sei}
        self.names_re = re.compile("|".join(sorted(map(re.escape, members), key=len, reverse=True)))
        self.sei_re = re.compile("(?<![一-龥々])(?:" + "|".join(sorted(map(re.escape, sei), key=len, reverse=True)) + ")"
                                 + "(?=議員|君|委員長|副委員長)")
        self._sx = None

    def mask(self, t):
        return self.sei_re.sub("○○", self.names_re.sub("○○", t))

    def kugiri(self, fr):
        """議員の区切りの発言の sid の並び（議長の発言を除く）。区切りは、from から、同じ日の次の議員の from の前まで。
        その日の最後の議員は、台帳の turns の最後の発言のあと、GIJO_OWARI の字のある議長の発言の前まで。"""
        seq = self.order[_head(fr)]
        nx = self.next_from.get(fr)
        last = max(_idx(t.split(":")[0]) for r in self.ip[fr] for t in r["turns"].split(";") if t)
        out = []
        for s in seq:
            i = _idx(s)
            if i < _idx(fr):
                continue
            if nx is not None and i >= _idx(nx):
                break
            x = self.sp[s]
            if (x.get("role") or "") == "議長":
                if nx is None and i > last and any(w in (x.get("text") or "") for w in GIJO_OWARI):
                    break
                continue
            out.append(s)
        return out

    def ippan(self, question, n):
        """一般質問の本文。n が空なら区切りの全部、n があれば題の範囲の段落だけ（ほかの段落は番号ごと出さない）。"""
        fr = question[3:]
        if fr not in self.ip:      # テーマの束の sid が台帳の from でないとき（SCHEMA.md 7.10）は、その発言を turns に含む区切り
            fr = (self.inp.ippan_turn().get(fr) or [(None, None)])[0][0]
            if fr is None:
                raise KeyError(f"一般質問の台帳に無い質問（{question}）")
        rs = self.ip[fr]
        dai = {r["n"]: r for r in rs}
        head = [f"# 一般質問 {question}（{rs[0]['date']}）" + (f" 題の番号 {n}" if n else ""),
                "質問の ID：" + question]
        if n:
            head.append(f"題：{dai[n]['title'] or '（題の字が無い）'}")
            head.append("この題の範囲の段落だけを出す（題の範囲の外の段落は出さない）。")
        else:
            head.append("題：" + "／".join(f"{r['n']} {r['title'] or '（題の字が無い）'}" for r in rs))
            head.append("この議員の区切りの全部の段落を出す。")
        turns = {t.split(":")[0] for r in rs for t in r["turns"].split(";") if t}
        out = head + [""]
        for s in self.kugiri(fr):
            x = self.sp[s]
            ps = inputs.paragraphs(x.get("text") or "")
            nums = range(1, len(ps) + 1)
            if n:
                nums = [i for i in nums if dai[n] in self.inp.ippan_ate(rs, [(s, i)])]
            if not nums:
                continue
            ro = x.get("role") or ""
            who = "議員" if s in turns or re.fullmatch(r"\d+番", ro) else ro
            out.append(f"## sp:{s}　{who}")
            out += [f"[{i}] {self.mask(ps[i - 1])}" for i in nums]
            out.append("")
        return "\n".join(out)

    def shitsugi(self, question, gian):
        """議案への質疑の本文。tools/shitsugi.py の zairyo の字のうち、頭の行と、gian（議案の番号の字）に結び付いた段落だけ。"""
        if self._sx is None:
            import shitsugi as st
            self._sx = st.zairyo(self.inp)
        texts, qpara = self._sx
        fr = question[3:]
        out, sid, head = [], None, True
        for line in texts[fr].split("\n"):
            m = re.match(r"## sp:(\S+)", line)
            if m:
                head, sid = False, m.group(1)
                hdr = line
                continue
            if head:
                out.append(line)
                continue
            m = re.match(r"\[(\d+)\]", line)
            if m and gian in qpara[fr].get((sid, int(m.group(1))), ()):
                if hdr:
                    out.append(hdr)
                    hdr = None
                out.append(line)
            elif not line and out and out[-1]:
                out.append("")
        out.insert(2, f"読む議案：{gian}（この議案に結び付いた段落だけを出す）")
        return "\n".join(out)

    def text(self, question, n):
        if question.startswith("sq:"):
            return self.shitsugi(question, n)
        return self.ippan(question, n)


# ---- 論点の材料 ----

def ronten_text(inp, rows, kisai_rows, jiko_rows, theme):
    """そのテーマの足した論点の材料（名前、基本施策、グループ、計画の段落の字）と、そのテーマのいまある論点の名前の一覧。"""
    import kisai
    kihon = {}
    for r in jiko_rows:
        if theme in jiko.themes_of(r) and r["id"].split("-")[-1].startswith("k"):
            kihon[r["kihon"]] = r["name"]
    out = [f"# テーマ {theme} の、足した論点（読む論点）", ""]
    ids = []
    for r in rows:
        if theme not in jiko.themes_of(r):
            continue
        ids.append(r["id"])
        out.append(f"## {r['name']}（{r['id']}）")
        ks = [k for k in r["kihon"].split(",") if k]
        out.append("- 基本施策：" + ("、".join(f"{k} {kihon.get(k, '')}".strip() for k in ks) if ks else "（無い）"))
        out.append("- 関連する論点のグループ：" + (r["matome"] or "（入っていない）"))
        out.append("- この論点を記している計画の段落（論点を足すもとになった段落。2人の読み手の読み。字は計画の字）：")
        for k in [x for x in kisai_rows if x["jiko"] == r["id"]]:
            ps = kisai.page_danraku(inp, k["shiryo"]) or []
            for s, e in [tuple(map(int, (h.split("-") + [h])[:2])) for h in k["hani"].split(",")]:
                for i in range(s, e + 1):
                    if 1 <= i <= len(ps):
                        out.append(f"  - {k['shiryo']} [{i}]（{k['yomi']}）{ps[i - 1]}")
        out.append("")
    out += [f"# テーマ {theme} の、いまある論点の名前（付ける先ではない。重なりを見るためだけに使う）", ""]
    tashita_ids = {r["id"] for r in rows}
    for r in jiko_rows:
        if theme in jiko.themes_of(r) and r["id"] not in tashita_ids:
            out.append(f"- {r['name']}（{r['id']}）")
    return "\n".join(out) + "\n", ids


def taba_wake(items, size, jogen):
    """[(question, n)] を、字の数の合計が jogen を超えないように束に分ける（並びはそのまま）。"""
    out, cur, c = [], [], 0
    for k in items:
        if cur and c + size[k] > jogen:
            out.append(cur)
            cur, c = [], 0
        cur.append(k)
        c += size[k]
    if cur:
        out.append(cur)
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description="足した論点の質問との対応の読み取りの、対象の一覧と材料を作る")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--ichiran", action="store_true")
    g.add_argument("--taisho", action="store_true")
    g.add_argument("--zairyo")
    p.add_argument("--ronten")
    p.add_argument("--jogen", type=int, default=JOGEN)
    p.add_argument("--shibori", choices=["go3"], help="go3：読む論点の名前の3字以上の語（go_of）を本文に含む組だけを読む（案3。試しの読み用）")
    a = p.parse_args(sys.argv[1:] if argv is None else argv)
    jiko_rows = jiko.read()
    kisai_rows = read_tsv(KISAI_PATH)
    want = taisho_rows(jiko_rows, kisai_rows)
    if a.taisho:
        os.makedirs(DIR, exist_ok=True)
        with open(TAISHO_PATH, "w", encoding="utf-8") as f:
            f.write(dumps(want, TAISHO_COLS))
        print(f"{os.path.relpath(TAISHO_PATH, inputs.ROOT)}（{len(want)} 行）")
        return 0
    have = read_tsv(TAISHO_PATH, TAISHO_COLS)
    if have != want:
        print("止めた：taio/yomi-tashita/taisho.tsv が事項の表と資料の段落の対応から作った行と違う。--taisho で作り直す",
              file=sys.stderr)
        return 1
    rows = have
    if a.ronten:
        ids = a.ronten.split(",")
        bad = [i for i in ids if i not in {r["id"] for r in rows}]
        if bad:
            print(f"止めた：足した論点に無い ID（{'、'.join(bad)}）", file=sys.stderr)
            return 1
        rows = [r for r in rows if r["id"] in ids]
    inp = inputs.Inputs()
    shudai_rows = read_tsv(SHUDAI_PATH)
    hb = Honbun(inp)
    ths = themes_of_taisho(rows)
    size, items = {}, {}
    for th in ths:
        its = theme_dai(th) + theme_shitsugi(th, shudai_rows)
        items[th] = its
        for k in its:
            if k not in size:
                size[k] = len(hb.text(*k))
    if a.ichiran:
        kmap = kihon_map(jiko_rows)
        tids = {r["id"] for r in have}
        by_q = collections.defaultdict(set)
        for r in shudai_rows:
            by_q[(r["question"], r["n"], r["theme"])].add(r["jiko"])
        hon = {k: hb.text(*k) for k in size}
        print("論点ごとの候補（案1：テーマの全部、案2：基本施策が重なる論点に付いた質問、案3：名前の語を含む質問、案2か3）")
        print("id\ttheme\t語\t案1\t案2\t案3\t案2か3")
        u2, u3, u23 = collections.defaultdict(set), collections.defaultdict(set), collections.defaultdict(set)
        for r in rows:
            tn = tonari(r, jiko_rows, kmap, tids)
            go = go_of(r["name"])
            c1 = c2 = c3 = c23 = 0
            for th in jiko.themes_of(r):
                for k in items[th]:
                    x2 = bool(by_q[(k[0], k[1], th)] & tn)
                    x3 = any(g in hon[k] for g in go)
                    c1 += 1
                    c2 += x2
                    c3 += x3
                    c23 += x2 or x3
                    if x2:
                        u2[th].add(k)
                    if x3:
                        u3[th].add(k)
                    if x2 or x3:
                        u23[th].add(k)
            print(f"{r['id']}\t{r['theme']}\t{'・'.join(go)}\t{c1}\t{c2}\t{c3}\t{c23}")
        print("テーマごとの、読む組（質問と題・議案）の数と本文の字（束はテーマごとに作るので、テーマの中の論点で重ならない）")
        print("theme\t案1\t案1の字\t案2\t案2の字\t案3\t案3の字\t案2か3\t案2か3の字")
        tt = [0] * 8
        for th in ths:
            v = [len(items[th]), sum(size[k] for k in items[th]), len(u2[th]), sum(size[k] for k in u2[th]),
                 len(u3[th]), sum(size[k] for k in u3[th]), len(u23[th]), sum(size[k] for k in u23[th])]
            tt = [x + y for x, y in zip(tt, v)]
            print(th + "\t" + "\t".join(map(str, v)))
        print("計\t" + "\t".join(map(str, tt)))
        c = collections.Counter(t for r in rows for t in jiko.themes_of(r))
        tot_q, tot_c = 0, 0
        print("theme\t論点\t一般質問\t議案への質疑\t一般質問の字\t質疑の字")
        for th in ths:
            ip = [k for k in items[th] if k[0].startswith("iq:")]
            sx = [k for k in items[th] if k[0].startswith("sq:")]
            ci = sum(size[k] for k in ip)
            cs = sum(size[k] for k in sx)
            tot_q += len(items[th])
            tot_c += ci + cs
            print(f"{th}\t{c[th]}\t{len(ip)}\t{len(sx)}\t{ci}\t{cs}")
        print(f"計\t{len(rows)}\t\t\t{tot_c}（質問と題・議案の組 {tot_q}）")
        return 0
    if a.shibori == "go3":
        for th in ths:
            go = [g for r in rows if th in jiko.themes_of(r) for g in go_of(r["name"]) if len(g) >= 3]
            items[th] = [k for k in items[th] if any(g in hb.text(*k) for g in go)]
    d = os.path.abspath(a.zairyo)
    if os.path.commonpath([d, inputs.ROOT]) == inputs.ROOT:
        print("止めた：材料はリポジトリの外に書く", file=sys.stderr)
        return 1
    os.makedirs(os.path.join(d, "honbun"), exist_ok=True)
    taba = []
    for th in ths:
        txt, ids = ronten_text(inp, rows, kisai_rows, jiko_rows, th)
        with open(os.path.join(d, f"ronten-{th}.md"), "w", encoding="utf-8") as f:
            f.write(txt)
        for t in taba_wake(items[th], size, a.jogen):
            no = len(taba)
            body = []
            for q, n in t:
                body.append(hb.text(q, n))
            with open(os.path.join(d, "honbun", f"taba-{no}.md"), "w", encoding="utf-8") as f:
                f.write(f"<!-- 束 {no}：テーマ {th}。論点の材料は ronten-{th}.md -->\n\n" + "\n\n".join(body) + "\n")
            taba.append(dict(taba=no, theme=th, ronten=ids, dai=[dict(question=q, n=n) for q, n in t],
                             ji=sum(size[k] for k in t)))
    with open(os.path.join(d, "taba.json"), "w", encoding="utf-8") as f:
        json.dump(taba, f, ensure_ascii=False, indent=1)
    for y in ("a", "b"):
        os.makedirs(os.path.join(d, "out", y), exist_ok=True)
    print(f"束 {len(taba)}、質問と題・議案の組 {sum(len(t['dai']) for t in taba)}、本文の字 {sum(t['ji'] for t in taba)}（{d}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
