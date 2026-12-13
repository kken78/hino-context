"""記述と統計の対応（入力の hino-tokei の taio/kijutsu-tokei.tsv）を、このリポジトリの lock の版で照合し直す（SCHEMA.md 7.21）。

使い方：
  python3 -B tools/kijutsu_tokei.py --kensa
      入力の場所は tools/inputs.py と同じ（環境変数 HINO_CONTEXT_INPUTS・HINO_CONTEXT_RONTEN）。何も書き換えない。

次のどれかがあれば、件数と行を示して止まる（終了コード 1）：列名の行が SCHEMA.md 7.21 の表と違う。kijutsu の形が SCHEMA.md §2 と
違う（会議録は1つの段落 `sp:<sid>/<段落>`、計画と町の資料はページ `pt:`・`doc:`）。shu と yomi が決まった字でない。nyuryoku が
kijutsu の頭の字の入力でない。tokei が hino-tokei の teigi/torikomi.tsv の id に無い。
行ごとに、sha が lock のその入力の版と同じか、inyo が lock の版の、その段落かページの本文にあるか（SCHEMA.md §3 の正規化と照合）を
確認し、合わない行は使わない（止めずに、数と行を出す）。
使える行のうち、論点に付いた記述の行の数と論点の数を出す。論点に付いた記述は、sp の行は、質問と事項の対応（taio/shudai.tsv）の
段落の範囲に、その段落が入るもの。pt・doc の行は、資料の段落と事項の対応（taio/kisai.tsv）に、そのページの行があるもの。
この表は、画面と MCP の応答には出していない（SCHEMA.md 5.1 の「いまの状態」）。
"""
import collections
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import inputs  # noqa: E402
import keys  # noqa: E402
import kisai  # noqa: E402
import shogo  # noqa: E402
import yomi  # noqa: E402

HYO = "taio/kijutsu-tokei.tsv"
TORIKOMI = "teigi/torikomi.tsv"
COLS = ["kijutsu", "tokei", "namae", "shu", "inyo", "yomi", "nyuryoku", "sha"]
SHU = ("統計の名前", "項目の名前")
YOMI = ("一致",)
NYURYOKU = {"para": inputs.HS, "pt": inputs.SP, "doc": inputs.TD}   # kijutsu の頭の字の入力（sp の段落は para）

R_SHA = "sha が lock の版と違う"
R_NAI = "記述の段落かページが入力に無い"
R_INYO = "inyo が本文に無い"


def katachi(rows, tori_ids):
    """表の行（read_tsv の結果。列名の行は確認済み）の形の検査 → (止める理由の並び, 行の並び)。行には _n（表の行の番号）と
    _kind（keys.parse の種類）と _g（部分の組）を足す。"""
    bad, out = [], []
    for i, r in enumerate(rows, 2):
        d = dict(r, _n=i)
        try:
            kind, g = keys.parse(r["kijutsu"])
        except keys.KeyFormError:
            kind, g = None, None
        if kind not in NYURYOKU or (kind == "para" and g[2]):
            bad.append(f"{HYO} {i}行：kijutsu の形が SCHEMA.md §2 の段落かページでない（{r['kijutsu']}）")
        elif r["nyuryoku"] != NYURYOKU[kind]:
            bad.append(f"{HYO} {i}行：nyuryoku「{r['nyuryoku']}」が kijutsu の入力（{NYURYOKU[kind]}）でない")
        if r["shu"] not in SHU:
            bad.append(f"{HYO} {i}行：shu「{r['shu']}」が {'・'.join(SHU)} でない")
        if r["yomi"] not in YOMI:
            bad.append(f"{HYO} {i}行：yomi「{r['yomi']}」が {'・'.join(YOMI)} でない")
        if r["tokei"] not in tori_ids:
            bad.append(f"{HYO} {i}行：tokei「{r['tokei']}」が hino-tokei の {TORIKOMI} の id に無い")
        d["_kind"], d["_g"] = kind, g
        out.append(d)
    return bad, out


def tsukaeru(rows, lock, honbun):
    """形の検査を通った行 → (使える行の並び, [(行, 理由の並び)])。honbun は kijutsu → 照合する本文の並び（無ければ None）。"""
    ok, ng = [], []
    for d in rows:
        riyu = []
        if d["sha"] != lock[d["nyuryoku"]]["sha"]:
            riyu.append(R_SHA)
        texts = honbun(d["kijutsu"])
        q = shogo.norm(d["inyo"])
        if texts is None:
            riyu.append(R_NAI)
        elif not q or not any(q in shogo.norm(t) for t in texts):
            riyu.append(R_INYO)
        (ng.append((d, riyu)) if riyu else ok.append(d))
    return ok, ng


def ronten_saki(shudai_rows, kisai_rows, icchi=False):
    """→ (段落 (sid, 番号) → 事項の ID の集まり, 資料のページの ID → 事項の ID の集まり)。icchi が True なら、yomi が「一致」の行だけ。"""
    para, page = collections.defaultdict(set), collections.defaultdict(set)
    for r in shudai_rows:
        if icchi and r["yomi"] != "一致":
            continue
        for sid, n in keys.paras_of(r["hani"]):
            para[(sid, n)].add(r["jiko"])
    for r in kisai_rows:
        if icchi and r["yomi"] != "一致":
            continue
        page[r["shiryo"]].add(r["jiko"])
    return para, page


def ronten_of(d, para, page):
    """使える行 → その記述が付いた論点（事項の ID）の集まり。"""
    if d["_kind"] == "para":
        return para.get((d["_g"][0], int(d["_g"][1])), set())
    return page.get(d["kijutsu"], set())


def honbun_func(inp):
    """lock の版の本文。sp の段落は、その発言の本文の段落（SCHEMA.md §2 の数え方）。pt・doc は tools/shogo.py の source_texts。"""
    def f(kijutsu):
        kind, g = keys.parse(kijutsu)
        if kind == "para":
            t = inp.statement_text(g[0])
            ps = inputs.paragraphs(t) if t is not None else []
            n = int(g[1])
            return [ps[n - 1]] if 1 <= n <= len(ps) else None
        return shogo.source_texts(inp, kijutsu)
    return f


def kensa(inp, shudai_rows, kisai_rows):
    """→ (終了コード, 出す行の並び)。"""
    lines = []
    tori = inputs.read_tsv(inp.read_bytes(inputs.TK, TORIKOMI), f"{inputs.TK} {TORIKOMI}")
    tori_ids = {r["id"] for r in tori}
    try:
        rows = inputs.read_tsv(inp.read_bytes(inputs.TK, HYO), f"{inputs.TK} {HYO}", COLS)
    except inputs.InputError as e:
        return 1, [f"止めた：{e}"]
    bad, rows = katachi(rows, tori_ids)
    if bad:
        return 1, [f"止めた：{inputs.TK} {HYO} の形が SCHEMA.md 7.21 と違う（{len(bad)} 件）"] + ["  - " + b for b in bad]
    ok, ng = tsukaeru(rows, inp.lock, honbun_func(inp))
    para, page = ronten_saki(shudai_rows, kisai_rows)
    para1, page1 = ronten_saki(shudai_rows, kisai_rows, icchi=True)
    tsuku = [d for d in ok if ronten_of(d, para, page)]
    ronten = set().union(*[ronten_of(d, para, page) for d in ok]) if ok else set()
    tsuku1 = [d for d in ok if ronten_of(d, para1, page1)]
    ronten1 = set().union(*[ronten_of(d, para1, page1) for d in ok]) if ok else set()

    lines.append(f"{inputs.TK} {HYO}（{inp.lock[inputs.TK]['sha'][:7]}）：行 {len(rows)}、使える行（sha と引用が合った行）{len(ok)}、"
                 f"使わない行 {len(ng)}")
    riyu = collections.Counter(x for _, rs in ng for x in rs)
    for x in (R_SHA, R_NAI, R_INYO):
        if riyu[x]:
            lines.append(f"- 使わない理由：{x} {riyu[x]}")
    for d, rs in ng:
        lines.append(f"  - {d['_n']}行 {d['kijutsu']}（{d['tokei']}）：{'、'.join(rs)}")
    lines.append(f"使える行のうち、論点に付いた記述の行 {len(tsuku)}、その論点 {len(ronten)}"
                 f"（対応の表の yomi が「一致」の行だけで見ると、行 {len(tsuku1)}、論点 {len(ronten1)}）")
    kinds = (("para", "会議録の段落"), ("pt", "計画のページ"), ("doc", "町の資料のページ"))
    for k, name in kinds:
        a = [d for d in rows if d["_kind"] == k]
        b = [d for d in ok if d["_kind"] == k]
        c = [d for d in tsuku if d["_kind"] == k]
        lines.append(f"- {name}：行 {len(a)}、使える行 {len(b)}、論点に付いた記述の行 {len(c)}")
    lines.append("統計の id ごと（行、使える行、論点に付いた記述の行、その論点）：")
    for t in [r["id"] for r in tori]:
        a = [d for d in rows if d["tokei"] == t]
        if not a:
            lines.append(f"- {t}：行 0")
            continue
        b = [d for d in ok if d["tokei"] == t]
        c = [d for d in tsuku if d["tokei"] == t]
        rt = set().union(*[ronten_of(d, para, page) for d in b]) if b else set()
        lines.append(f"- {t}：行 {len(a)}、使える行 {len(b)}、論点に付いた記述の行 {len(c)}、論点 {len(rt)}")
    lines.append("記述と統計の対応の表の形は SCHEMA.md 7.21 と合った（使わない行は止めずに出した）")
    return 0, lines


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv != ["--kensa"]:
        print("使い方：python3 -B tools/kijutsu_tokei.py --kensa")
        return 2
    try:
        inp = inputs.Inputs()
        code, lines = kensa(inp, yomi.read(), kisai.read())
    except inputs.InputError as e:
        print(f"止めた：{e}")
        return 1
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
