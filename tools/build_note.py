"""論点ノートの試作のページを作る。

実行：python3 -B tools/build_note.py <テーマ>   （例 hoiku → build/note/hoiku.html）
テーマの名前・論点・準備中の論点などは teigi/note-<テーマ>.tsv（試作のための仮の表。SCHEMA.md §8）から読む。
事項の表（teigi/jiko.tsv。SCHEMA.md 7.9）にそのテーマの行があるテーマは、論点の一覧を事項の表から作る（jiko_ni_suru）。
記述は hino-ronten の確定した記録（SCHEMA.md §1）から取る。

作る前の検査（1つでも当たれば、件数と該当行を示して、ページを作らずに止まる。終了コード 1）：
  (a) 引用がもとの資料に無い行（段落の ID が発言の段落を指していない行を含む）
  (b) 出典の無い記述
  (c) 画面に出る文に、docs/design.md 2節の「使わない」言葉が残っている（資料からの引用の中は除く）
  (d) lock と入力が合わない
"""
import datetime
import fnmatch
import html
import os
import re
import sys
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import inputs  # noqa: E402
import jiko  # noqa: E402
import keys  # noqa: E402
import kisai as ks  # noqa: E402
import kisai_hyo as kh  # noqa: E402
import kisai_shihyo as ksh  # noqa: E402
import ronten  # noqa: E402
import ronten_kisai as rk  # noqa: E402
import keikaku_kankei as kk  # noqa: E402
import ronten_shiryo as rs  # noqa: E402
import shitsugi as st  # noqa: E402
import shogo  # noqa: E402
import yomi as ym  # noqa: E402
import yosan as ys  # noqa: E402

TEIGI_COLUMNS = ["kind", "key", "name", "short", "setsumei"]
TEIGI_KINDS = ("テーマ", "論点", "準備中", "抜き出しの語", "抜き出さない資料の区分", "抜き出さない資料", "単位", "注")
# 4つの論点の仮の表で同じ行にする kind（SCHEMA.md §8。違えば止まる。2026-12-03）
ONAJI_KINDS = ("抜き出しの語", "抜き出さない資料の区分", "抜き出さない資料", "単位")
DESIGN_PATH = os.path.join(inputs.ROOT, "docs", "design.md")
DESIGN_SETSU = "## 2. 画面に出す言葉"   # 言葉の表を読む節の見出し
OUT_DIR = os.path.join(inputs.ROOT, "build", "note")
SITE = "日野町 論点ノート（非公式・試作）"
NOKOSU = "- 次の言葉の一部として出る場合も、残っていると見ない："   # docs/design.md 2節

# 資料からの文（引用・会議録の段落・資料の題・発言者の名前）の始めと終わりの印。言葉の検査で除き、書き出す前に消す。
A, B = "", ""


class Stop(Exception):
    """作る前の検査に当たった。problems は (区分, 該当の文) の並び。"""

    def __init__(self, problems):
        super().__init__(f"{len(problems)} 件")
        self.problems = problems


def E(s):
    return html.escape(s)


def S(s):
    """資料からの文：エスケープして印で囲む。"""
    return A + html.escape(s) + B


def kuzure_html(D, quote):
    """もとの資料の字 → (読めない字の続く所を moji-kuzure の印にした HTML, 印の数)。読める字は資料からの文（S）として出す
    （SCHEMA.md 7.13 の「読めない字」。2026-12-01）。"""
    parts, n = shogo.kuzure(quote)
    return "".join(E(D.bun("moji-kuzure")) if p is None else S(p) for p in parts), n


def kisai_bun(D, inp, x, link):
    """町の資料の記述（tools/kisai.py の kijutsu の要素）→ (資料の文の HTML（「」の中。段落ごとに改行で区切る）, 表組で出す表の並び
    （tools/kisai_hyo.py の kouho の要素）, 読めない字の印の数)。表とグラフの字の並びは、照合の済んだ表なら表の印
    （kisai-hyo-kumi-shirushi。同じ表の2回目からは -mae）、ほかは link(ページの番号) の HTML に替え、残りの字に読めない字の決まりをかける
    （SCHEMA.md 7.13 の「表とグラフの字の並び」。2026-12-01）。"""
    b = kh.bunkatsu(inp, x)
    if b is None or not b.kawatta:
        q, n = kuzure_html(D, x["quote"])
        return q, [], n
    out, n = [], 0
    for para in b.paras:
        if not para:
            continue
        h = ""
        for sg in para:
            if isinstance(sg, str):
                q, k = kuzure_html(D, sg)
                h += q
                n += k
            elif sg[0] == "hyo":
                # 同じ記述で前に出した表の、2回目からの並びは、-mae の印（docs/design.md 4節）
                dai = b.hyo[sg[1]]["dai"]
                if b.hyo[sg[1]].get("kind") == "sou" and b.hyo[sg[1]]["shurui"] == "graph":
                    # 資料の表の層のグラフ（SCHEMA.md 7.13 の「資料の表の層」。2026-12-01）
                    h += D.bun("kisai-sou-shirushi-graph", dai=S(dai)) if dai else E(D.bun("kisai-sou-shirushi-graph-nashi"))
                elif sg[2]:
                    h += D.bun("kisai-hyo-kumi-shirushi", dai=S(dai)) if dai else E(D.bun("kisai-hyo-kumi-shirushi-nashi"))
                else:
                    h += D.bun("kisai-hyo-kumi-shirushi-mae", dai=S(dai)) if dai else E(D.bun("kisai-hyo-kumi-shirushi-mae-nashi"))
            else:
                h += link(ks.page_of(x["source"]))
        out.append(h)
    return "\n".join(out), b.hyo, n


def kisai_shogo_bubun(inp, x):
    """記述 → 照合に使う部分の並び（tools/shogo.py の junban_ni_aru の形。表の印、文、読めない字の印は None）。"""
    b = kh.bunkatsu(inp, x)
    if b is None or not b.kawatta:
        return shogo.kuzure(x["quote"])[0]
    out = []
    for i, para in enumerate(b.paras):
        if i:
            out.append("\n")
        for sg in para:
            out += shogo.kuzure(sg)[0] if isinstance(sg, str) else [None]
    return out


def hyo_migi(t):
    """表 → 列ごとに、数だけの列（右寄せにする列）か。"""
    n = max([len(t["head"])] + [len(r) for r in t["rows"]])
    out = []
    for j in range(n):
        col = [r[j] for r in t["rows"] if j < len(r) and r[j] != ""]
        out.append(bool(col) and all(kh.kazu(c) is not None for c in col))
    return out


def sou_dai_gyo(D, t):
    """資料の表の層の表 → 表組の題の行の字（kisai-hyo-kumi。グラフは kisai-sou-graph）。"""
    if t["shurui"] == "graph":
        return D.bun("kisai-sou-graph", dai=S(t["dai"])) if t["dai"] else E(D.bun("kisai-sou-graph-nashi"))
    return D.bun("kisai-hyo-kumi", dai=S(t["dai"])) if t["dai"] else E(D.bun("kisai-hyo-kumi-nashi"))


def sou_shita(D, t):
    """資料の表の層の表 → 表組の下の項目の字の並び（単位、注、スケジュールの矢印と、その文、未確定の欄の文、続きの文、生成AIの読みか人の確認の文。
    docs/design.md 4節）。"""
    out = []
    if t["tani"]:
        out.append(S(t["tani"]))
    out += [S(c) for c in t["chu"]]
    # スケジュールの矢印（人が確認した読みだけ。SCHEMA.md 7.13。2026-12-11）
    ya = t.get("yajirushi") or []
    out += [D.bun("kisai-sou-yajirushi", ji=S(ji), kikan=S(kikan)) for ji, kikan in ya]
    if ya:
        out.append(E(D.bun("kisai-sou-yajirushi-chu")))
    if t["mitei"]:
        out.append(E(D.bun("kisai-sou-mitei-chu", shirushi=D.bun("kisai-sou-mitei"))))
    if t["tsuzuki"]:
        out.append(E(D.bun("kisai-sou-tsuzuki")))
    if t["tsuzuku"]:
        out.append(E(D.bun("kisai-sou-tsuzuku")))
    yomi = D.bun("kisai-sou-hito") if t["kihyo"] == "hito" else D.bun("kisai-sou-ai2")
    out.append(E(yomi + (D.bun("kisai-sou-icchi") if t["icchi"] else "")))
    return out


def sou_md(D, t, sita):
    """資料の表の層の表 → MCP の応答の行の並び（題の行、Markdown の表、下の項目）。見出しの行は kh.midashi_hitotsu で1行にする。"""
    def c(v):
        return S(v.replace("|", "\\|").replace("\n", " ")) if v else ""
    head, rows, migi = kh.midashi_hitotsu(t, D.bun("kisai-sou-mitei"))
    out = [f"{sita}- " + sou_dai_gyo(D, t)]
    out.append(f"{sita}  | " + " | ".join(c(h) for h in head) + " |")
    out.append(f"{sita}  | " + " | ".join("---:" if m else "---" for m in migi) + " |")
    for r in rows:
        out.append(f"{sita}  | " + " | ".join(c(v) for v in r) + " |")
    out += [f"{sita}  - {x}" for x in sou_shita(D, t)]
    return out


def hyo_md(D, t, sita):
    """表組で出す表 → MCP の応答の行の並び（kisai-hyo-kumi の行、Markdown の表、kisai-hyo-setsumei の項目）。sita は字下げ。
    資料の表の層の表は sou_md。"""
    if t.get("kind") == "sou":
        return sou_md(D, t, sita)

    def c(v):
        return S(v.replace("|", "\\|").replace("\n", " ")) if v else ""
    migi = hyo_migi(t)
    n = len(migi)
    head = t["head"] + [""] * (n - len(t["head"]))
    out = [f"{sita}- " + (D.bun("kisai-hyo-kumi", dai=S(t["dai"])) if t["dai"] else E(D.bun("kisai-hyo-kumi-nashi")))]
    out.append(f"{sita}  | " + " | ".join(c(h) for h in head) + " |")
    out.append(f"{sita}  | " + " | ".join("---:" if m else "---" for m in migi) + " |")
    for r in t["rows"]:
        out.append(f"{sita}  | " + " | ".join(c(v) for v in r + [""] * (n - len(r))) + " |")
    out.append(f"{sita}  - {E(D.bun('kisai-hyo-setsumei'))}")
    return out


def hyo_html(D, t):
    """表組で出す表 → HTML（試作のページ。論点ノートの画面は tools/gamen.py が応答の Markdown から作る）。"""
    if t.get("kind") == "sou":
        head, rows, _ = kh.midashi_hitotsu(t, D.bun("kisai-sou-mitei"))
        th = "".join(f"<th>{S(h)}</th>" for h in head)
        tr = "".join("<tr>" + "".join(f"<td>{S(v)}</td>" for v in r) + "</tr>" for r in rows)
        return (f"<div><b>{sou_dai_gyo(D, t)}</b><table><tr>{th}</tr>{tr}</table>"
                + "".join(f"<span class='m'>{x}</span><br>" for x in sou_shita(D, t)) + "</div>")
    migi = hyo_migi(t)
    n = len(migi)
    head = t["head"] + [""] * (n - len(t["head"]))
    th = "".join(f"<th>{S(h)}</th>" for h in head)
    tr = "".join("<tr>" + "".join(f"<td{' class=r' if m else ''}>{S(v)}</td>" for v, m in zip(r + [""] * (n - len(r)), migi))
                 + "</tr>" for r in t["rows"])
    dai = (D.bun("kisai-hyo-kumi", dai=S(t["dai"])) if t["dai"] else E(D.bun("kisai-hyo-kumi-nashi")))
    return (f"<div><b>{dai}</b><table><tr>{th}</tr>{tr}</table>"
            f"<span class='m'>{E(D.bun('kisai-hyo-setsumei'))}</span></div>")


def S_kagi(s):
    """「」の中だけを資料からの文とする（問いの題など）。題名の中に「」があるとき（例：「「こども誰でも通園制度」日野町の
    対応は」）は、外側の「」の全体を1つの資料からの文とする（「と」の数を数えて、外側の」までを取る）。"""
    s = html.escape(s)
    out, depth, start, last = [], 0, 0, 0
    for i, c in enumerate(s):
        if c == "「":
            if depth == 0:
                start = i
            depth += 1
        elif c == "」" and depth > 0:
            depth -= 1
            if depth == 0:
                out.append(s[last:start] + A + s[start:i + 1] + B)
                last = i + 1
    return "".join(out) + s[last:]


# ---- 項目の表と言葉の表 ----

def read_teigi(path, theme):
    with open(path, encoding="utf-8") as f:
        rows = inputs.read_tsv(f.read(), os.path.relpath(path, inputs.ROOT), TEIGI_COLUMNS)
    errs = [f"{i} 行目：kind が {TEIGI_KINDS} のどれでもない（{r['kind']}）"
            for i, r in enumerate(rows, 2) if r["kind"] not in TEIGI_KINDS]
    t = [r for r in rows if r["kind"] == "テーマ"]
    if len(t) != 1 or t[0]["key"] != theme:
        errs.append(f"テーマの行が1行でないか、key が {theme} でない")
    tp = [r for r in rows if r["kind"] == "論点"]
    if not tp or any(not (r["key"] and r["name"] and r["short"] and r["setsumei"]) for r in tp):
        errs.append("論点の行が無いか、key・name・short・setsumei に空がある")
    if errs:
        raise inputs.InputError(f"{path}：{len(errs)} 件\n" + "\n".join(f"  - {e}" for e in errs))
    return dict(theme=t[0]["name"], setsumei=t[0]["setsumei"],
                topics=[(r["name"], r["key"], r["short"], r["setsumei"]) for r in tp],
                junbi=[r["name"] for r in rows if r["kind"] == "準備中"],
                words=[r["name"] for r in rows if r["kind"] == "抜き出しの語"],
                dasanai_shurui=[r["name"] for r in rows if r["kind"] == "抜き出さない資料の区分"],
                dasanai_id=[r["name"] for r in rows if r["kind"] == "抜き出さない資料"],
                onaji=sorted((r["kind"], r["key"], r["name"]) for r in rows if r["kind"] in ONAJI_KINDS),
                units=[(r["key"], r["name"]) for r in rows if r["kind"] == "単位"],
                chu=[dict(source=r["key"], part=r["name"], moto=r["short"], text=r["setsumei"])
                     for r in rows if r["kind"] == "注"])


def onaji_kensa(tables):
    """論点の仮の表（テーマ → read_teigi の結果）の、抜き出しの語、抜き出さない資料の区分、抜き出さない資料、単位の行が、どの表でも同じか
    （SCHEMA.md §8。2026-12-03）。違えば InputError。"""
    if not tables:
        return
    th0, t0 = next(iter(tables.items()))
    chigau = [th for th, t in tables.items() if t.get("onaji") != t0.get("onaji")]
    if chigau:
        raise inputs.InputError(f"論点の仮の表の {'、'.join(ONAJI_KINDS)} の行が、{th0} の表と違う：{'、'.join(chigau)}")


def shudai_of(theme, jiko_rows=None, shudai=None):
    """質問と事項の対応の表（taio/shudai.tsv。生成AIの2回の読み取り）のうち、事項がそのテーマの行の行。
    ほかのテーマと共通の事項（SCHEMA.md 7.9）は、どのテーマで読んだ行も入れる。
    行ごとに point（事項の name）を付ける。表が無ければ空。"""
    jiko_rows = jiko.read() if jiko_rows is None else jiko_rows
    if shudai is None:
        shudai = ym.read() if os.path.exists(ym.PATH) else []
    names = {r["id"]: r["name"] for r in jiko.of_theme(jiko_rows, theme)}
    return [dict(r, point=names[r["jiko"]]) for r in shudai if r["jiko"] in names]


def ippan_src(inp, q, paras=None):
    """テーマの定義に無い一般質問の、題の字（qhead_parts で読める形）。一般質問の台帳（hino-council-search の
    data/ippan.tsv）の、議員の名前と題名から作る。台帳に無ければ空。
    paras（出すものに付いた段落。発言の sid と段落の番号の組の集まり）を渡したときは、その段落が範囲に入る題の題名だけを
    並べる（dai_gyo）。当たる題が無ければ、全部の題名を並べる（SCHEMA.md 7.10。2026-11-28）。"""
    rs = inp.ippan().get(keys.sid_of(q), [])
    if not rs:
        return ""
    if paras:
        rs = dai_gyo(inp, q, paras) or rs
    return f"{inp.role(keys.sid_of(q)) or '0番'} {rs[0]['member']} " + "".join(f"「{r['title']}」" for r in rs)


def dai_gyo(inp, q, paras):
    """質問と、出すものに付いた段落の集まり → 台帳の題の行の並び（inputs.Inputs.ippan_dai）。議案への質疑と、台帳に無い
    質問は空。論点の応答（issue）と試作のページ、資料と出来事の応答の題（dai_of）と、分野の応答（field）の論点の添え方
    （tools/bunya.py の dai_of_question）が、この関数で題を決める（SCHEMA.md 7.10・7.11。2026-11-28）。"""
    if not q.startswith("iq:"):
        return []
    return inp.ippan_dai(keys.sid_of(q), paras)[1]


def dai_of(inp, q, qsrc, paras, nashi):
    """質問の題。一般質問の台帳にある質問は、テーマの定義にあるかどうかにかかわらず、paras の段落が範囲に入る題の題名
    （dai_gyo。当たる題が無いときの扱いは inputs.Inputs.ippan_dai）を「」で囲んで並べる。題名が空の題は nashi の文
    （docs/design.md の bunya-dai-nashi）。台帳に無い質問（議案への質疑など）は qsrc の字から（SCHEMA.md 7.10）。"""
    rs = dai_gyo(inp, q, paras)
    if rs:
        return "".join(f"「{r['title']}」" if r["title"].strip() else nashi for r in rs)
    return qhead_parts(qsrc.get(q, ""))[1]


def jiko_ni_suru(inp, teigi, theme, rows=None, shudai=None, matome=None):
    """事項の表にそのテーマの行があれば、論点の一覧を事項の表から作る（SCHEMA.md 7.9。2026-11-27 の依頼者の決定）。

    teigi["jiko"] に、事項の表の行（表の順）を入れ、行ごとに aru（確定済みの事柄の記録か、そのテーマの質問・質疑との
    確定済みの対応の記録が、name にあるか）を付ける。teigi["topics"] は aru の行だけにする（論点のページと issue を作る行）。
    short と setsumei は、仮の表の論点の行に同じ key があればその字、無ければ name。行が無いテーマは何もしない。
    合わないもの（仮の表の論点の key が事項の表に無いか name が違う、準備中の行がある）は InputError。"""
    rows = jiko.read() if rows is None else rows
    rows = jiko.of_theme(rows, theme)
    teigi["jiko"] = None
    teigi["matome"] = {}
    if not rows:
        return teigi
    by = {r["id"]: r for r in rows}
    errs = [f"論点の行 {k}（{P}）が、事項の表に無いか、name が違う"
            for P, k, _, _ in teigi["topics"] if k not in by or by[k]["name"] != P]
    if teigi["junbi"]:
        errs.append("準備中の行がある（事項の表があるテーマでは、記録の無い事項を事項の表から出す）")
    if errs:
        raise inputs.InputError(f"teigi/note-{theme}.tsv：{len(errs)} 件\n" + "\n".join(f"  - {e}" for e in errs))
    nagai = {k: (sh, se) for _, k, sh, se in teigi["topics"]}
    trows = ronten.themes(inp, theme)
    qs = {r["value"] for r in trows if r["kind"] in ("問い", "質疑")}
    names = {r["name"] for r in rows}
    aru = {r["point"] for r in ronten.kotogara(inp, names)} | (ronten.taio_points(inp, qs) & names)
    aru |= {r["about"] for r in ronten.kisai(inp)} & names      # 構造にしていない記載（SCHEMA.md 7.14。2026-11-28）
    teigi["shudai"] = shudai_of(theme, rows, shudai)    # 生成AIの2回の読み取りの行（SCHEMA.md 7.10）
    teigi["kihon"] = set()
    if jiko.is_bunya(theme):
        # 総合計画の分野のテーマ：基本施策そのものの行には、この分野のほかの論点に入らない段落だけを残す（SCHEMA.md 7.9。2026-11-28）
        teigi["kihon"] = jiko.kihon_gyo(rows, jiko.kihon_names_of(inp))
        teigi["shudai"] = kihon_nokori(teigi["shudai"], teigi["kihon"], theme)
    aru |= {r["point"] for r in teigi["shudai"]}
    teigi["kisai"] = ks.of_jiko(inp, rows)     # 生成AIが資料を2回読んで付けた記述（SCHEMA.md 7.13。2026-11-28）
    aru |= {x["point"] for x in teigi["kisai"]}
    # 生成AIが予算の資料の事業の字を2回読んで付けた事業（2026-11-28）。事項の name → 事業の並び
    yo = ys.of_jiko(inp, rows)
    teigi["yosan"] = {by[j]["name"]: xs for j, xs in yo.items()}
    aru |= set(teigi["yosan"])
    # matome は、このテーマの論点の一覧でのまとまりの名前にする（見出しごとにまとまりが違う行。SCHEMA.md 7.9。2026-11-28）
    teigi["jiko"] = [dict(r, aru=r["name"] in aru, matome=jiko.matome_of(r, theme)) for r in rows]
    teigi["matome"] = {m["matome"]: m for m in (jiko.read_matome() if matome is None else matome) if m["theme"] == theme}
    teigi["topics"] = [(r["name"], r["id"]) + nagai.get(r["id"], (r["name"], r["name"])) for r in rows if r["name"] in aru]
    return teigi


def kihon_nokori(rows, kihon, theme):
    """質問と事項の対応の表の行（point 付き）→ 基本施策そのものの行（事項の ID が kihon にある行）の段落から、同じ質問で、
    この分野（theme）で読んだ、ほかの論点の行にある段落を除いた行の並び（SCHEMA.md 7.9。2026-11-28）。段落が残らない行は除く。
    ほかの行は、そのまま。"""
    komakai = {}
    for r in rows:
        if r["theme"] == theme and r["jiko"] not in kihon:
            komakai.setdefault(r["question"], set()).update(keys.paras_of(r["hani"]))
    out = []
    for r in rows:
        if r["jiko"] in kihon:
            ps = [p for p in keys.paras_of(r["hani"]) if p not in komakai.get(r["question"], ())]
            if not ps:
                continue
            r = dict(r, hani=ym.matomeru(ps))
        out.append(r)
    return out


def jiko_matome(inp, teigi):
    """事項の表の行を、計画の章立ての要素ごとにまとめる（SCHEMA.md 7.9、docs/design.md 4節）。
    → (計画の名前（章立ての番号 0 の要素の name）, [(要素の行か None, 事項の行の並び)])。
    要素は章立ての順（n の順）。taikei が nashi の行は、最後に None のまとまりにする。
    テーマの行の taikei が全部 nashi のとき（章立てが無いテーマ。kokyo と chiiki）は、計画の名前を None にし、
    全部の行を None のまとまりにする（2026-11-28）。
    章立てが2つ以上の体系にまたがるときは InputError（計画の名前を1つに決められないため）。"""
    tk = ronten.taikei(inp)
    rows = teigi["jiko"]
    taikei = {tk[r["taikei"]]["taikei"] for r in rows if r["taikei"] != "nashi"}
    if not taikei:
        return None, [(None, rows)]
    if len(taikei) != 1 or f"tk:{next(iter(taikei))}/0" not in tk:
        raise inputs.InputError(f"事項の表の {rows[0]['theme']} の行の章立てが、1つの体系でないか、番号 0 の要素が無い（{sorted(taikei)}）")
    keikaku = tk[f"tk:{next(iter(taikei))}/0"]["name"]
    youso = sorted({r["taikei"] for r in rows if r["taikei"] != "nashi"}, key=lambda k: int(tk[k]["n"]))
    out = [(tk[k], [r for r in rows if r["taikei"] == k]) for k in youso]
    nashi = [r for r in rows if r["taikei"] == "nashi"]
    if nashi:
        out.append((None, nashi))
    return keikaku, out


def keikaku_mei_of(inp, rows, tk=None):
    """事項の行の並び → 事項の ID → 計画の名前（その論点の taikei の体系の、計画の章立ての表の番号 0 の要素の name の字）。
    taikei が nashi の論点は入れない（docs/design.md 4節の「論点の名前に添える計画の名前」。2026-11-30）。
    章立ての表に、要素か、その体系の番号 0 の要素が無ければ InputError。"""
    tk = ronten.taikei(inp) if tk is None else tk
    out = {}
    for r in rows:
        if r["taikei"] == "nashi":
            continue
        if r["taikei"] not in tk or f"tk:{tk[r['taikei']]['taikei']}/0" not in tk:
            raise inputs.InputError(f"事項の表の {r['id']} の taikei {r['taikei']} が、計画の章立ての表に無いか、番号 0 の要素が無い")
        out[r["id"]] = tk[f"tk:{tk[r['taikei']]['taikei']}/0"]["name"]
    return out


def keikaku_soe(D, kei, slug):
    """論点の名前のあとに添える計画の名前（ronten-keikaku の文。HTML）。kei は keikaku_mei_of の出力。添えない論点は空。"""
    if slug not in kei:
        return ""
    D.dasanai("事項の表 taikei")
    return D.bun("ronten-keikaku", keikaku=S(kei[slug]))


def hi_ji(D, h):
    """YYYY-MM-DD → 画面の字（docs/design.md の nengappi）。"""
    p = [int(x) for x in h.split("-")]
    return D.bun("nengappi", nen=p[0], tsuki=p[1], hi=p[2])


def ronten_kazu(D, qs):
    """論点の質問の並び（Page.ronten の qs）→ 論点の一覧に添える文（質問の数と、いちばん古い日付といちばん新しい日付。
    docs/design.md 4節。2026-11-28）。質問が無ければ ronten-kazu-nashi の文。文はエスケープしていない。"""
    ds = sorted(q["date"] for q in qs if q["date"])
    if not qs or not ds:
        return D.bun("ronten-kazu-nashi")
    a, z = hi_ji(D, ds[0]), hi_ji(D, ds[-1])
    return D.bun("ronten-kazu", n=len(qs), kikan=a if a == z else D.bun("kikan", a=a, z=z))


def matome_moto_ji(D, inp, moto, S_=None):
    """まとまりの表の moto → (場所の文（HTML。資料からの字は印を付ける）, url)。"""
    S_ = S_ or S
    if moto.startswith("node:"):
        import bunya as bu
        x = jiko.sogo6_tori(inp, moto.split("/", 1)[1])
        name = inp.plan(bu.PLAN)["meta"]["name"]
        return D.bun("matome-moto-kihon", keikaku=S_(name), kihon=S_(x[0] + x[1])), ""
    return S_(keys.source_name(inp, moto)), keys.source_url(inp, moto)


def matome_bun(D, inp, m):
    """まとまりの表の行 m（無ければ None）→ (まとまりの見出しの下の文（HTML）, url)。docs/design.md 4節（2026-11-28。言葉は案）。"""
    D.dasanai("まとまりの表 moto、jotai")
    D.dasanai("まとまりの表 chu")
    if m is not None and m["moto"]:
        ji, url = matome_moto_ji(D, inp, m["moto"])
        if m["jotai"] == "決定":
            return D.bun("ronten-matome-setsumei-moto-kettei", moto=ji), url
        return D.bun("ronten-matome-setsumei-moto", moto=ji), url
    if m is not None and m["jotai"] == "案":
        return E(D.bun("ronten-matome-setsumei-an")), ""
    return E(D.bun("ronten-matome-setsumei")), ""


def nashi_wake(rows, matome_saki=False):
    """章立てに入らない事項の行 → [(まとまりの名前, 行の並び)]（SCHEMA.md 7.9、docs/design.md 4節。2026-11-28）。
    章立てがあるテーマ（matome_saki が偽）は、matome が空の行を先に（名前は空）、そのあとに、matome のある行を、まとまり
    ごとに、表で最初に出る順に並べる。matome が空の行が無くても、見出しのために先頭を残す。
    章立てが無いテーマ（matome_saki が真）は、まとまりを先に並べ、matome が空の行をそのあとに置く（行が無ければ置かない）。
    どちらも、matome が jiko.HOKA の行は、最後に置く。"""
    mt = jiko.matome_jun(rows)
    hoka = mt.pop(jiko.HOKA, None)
    kara = ("", [r for r in rows if not r.get("matome")])
    if matome_saki:
        out = list(mt.items()) + ([kara] if kara[1] else [])
    else:
        out = [kara] + list(mt.items())
    if hoka:
        out.append((jiko.HOKA, hoka))
    return out


def _words(cell):
    return [w.strip() for w in re.sub(r"（[^）]*）", "", cell).split("、") if w.strip()]


def read_kotoba(path=DESIGN_PATH):
    """docs/design.md 2節の言葉の表 → (使わない語, 確認する所) の並びと、使う語の集まり。"""
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()
    try:
        s = lines.index(DESIGN_SETSU)
    except ValueError:
        raise inputs.InputError(f"{path}：節の見出し（{DESIGN_SETSU}）が無い")
    e = next((j for j in range(s + 1, len(lines)) if lines[j].startswith("## ")), len(lines))
    lines = lines[s:e]
    try:
        i = lines.index("| 使わない | 使う | 確認する所 |")
    except ValueError:
        raise inputs.InputError(f"{path}：言葉の表の見出しの行が無い")
    ng, ok = [], set()
    for line in lines[i + 2:]:
        if not line.startswith("|"):
            break
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) != 3 or cells[2] not in ("文", "リンクの名前"):
            raise inputs.InputError(f"{path}：言葉の表の行の形が違う（{line}）")
        ng += [(w, cells[2]) for w in _words(cells[0])]
        ok |= set(_words(cells[1]))
    if not ng:
        raise inputs.InputError(f"{path}：言葉の表に行が無い")
    # 表の読み方の項目のうち、「次の言葉の一部として出る場合も、残っていると見ない：…」の言葉も、同じ扱いにする
    for line in lines[:i]:
        if line.startswith(NOKOSU):
            ok |= {w.strip() for w in line[len(NOKOSU):].rstrip("。").split("、") if w.strip()}
    return ng, ok


class _Text(HTMLParser):
    """画面に出る文（タグを除いた字）と、リンクの文字を集める。style と script の中は除く。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.links, self._skip, self._a = [], [], 0, None

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script"):
            self._skip += 1
        elif tag == "a":
            self._a = []

    def handle_endtag(self, tag):
        if tag in ("style", "script"):
            self._skip -= 1
        elif tag == "a" and self._a is not None:
            self.links.append("".join(self._a))
            self._a = None

    def handle_data(self, data):
        if self._skip:
            return
        self.parts.append(data)
        if self._a is not None:
            self._a.append(data)


def screen_text(page):
    p = _Text()
    p.feed(page)
    return p.parts, p.links


def drop_marked(s):
    return re.sub(A + "[^" + B + "]*" + B, "\n", s)


def kotoba_problems(page, ng, ok):
    """印の付いた文（資料からの文）を除いた画面の文に、使わない語が残っていれば、語と前後の字を返す。"""
    parts, links = screen_text(page)
    targets = {"文": drop_marked("\n".join(parts)), "リンクの名前": drop_marked("\n".join(links))}
    out = []
    for w, where in ng:
        text = targets[where]
        covers = [(m.start(), m.end()) for o in ok if w in o and o != w for m in re.finditer(re.escape(o), text)]
        for m in re.finditer(re.escape(w), text):
            if any(a <= m.start() and m.end() <= b for a, b in covers):
                continue
            ctx = text[max(0, m.start() - 15):m.end() + 15].replace("\n", "／")
            out.append(("(c) 使わない言葉", f"「{w}」（{where}）：…{ctx}…"))
    return out


# ---- 記録を集める ----

def collect(inp, teigi, theme):
    """記録を集め、(a)(b) の検査を行う。返り値は (model, problems, quote_result)。
    事項の表があるテーマは、質問と事項の対応の表（taio/shudai.tsv）の行（jiko_ni_suru が teigi["shudai"] に入れたもの）も集める。"""
    trows = ronten.themes(inp, theme)
    qsrc = {r["value"]: r["source"] for r in trows if r["kind"] in ("問い", "質疑")}
    # 論点は、テーマの定義の事柄にあるか、そのテーマの質問・質疑との確定済みの対応の記録があるもの（SCHEMA.md §8。
    # 確定済みの記録があるものを出さないままにしない。2026-11-27 の依頼者の決定）
    points = {r["value"] for r in trows if r["kind"] == "事柄"} | ronten.taio_points(inp, set(qsrc))
    problems = []
    yomi = teigi.get("shudai") or [] if teigi.get("jiko") else []
    points |= {r["point"] for r in yomi}
    kisai = teigi.get("kisai") or [] if teigi.get("jiko") else []
    points |= {x["point"] for x in kisai}
    if teigi.get("jiko"):
        points |= {r["about"] for r in ronten.kisai(inp)}      # 構造にしていない記載（SCHEMA.md 7.14）
        points |= set(teigi.get("yosan") or {})                 # 生成AIが付けた、予算の資料の事業（SCHEMA.md 7.16）
    hoka_src = {}
    for r in inp.ronten_tsv(ronten.THEMES):
        if r["kind"] in ("問い", "質疑"):
            hoka_src.setdefault(r["value"], r["source"])
    for q in dict.fromkeys(r["question"] for r in yomi):
        if q not in qsrc:
            # テーマの定義に無い質問の、議員の名前と題名（題は dai_of で選ぶ）。一般質問の台帳に無い質問（ほかのテーマの定義の
            # 問いの2つめなど。総合計画の分野の論点に、テーマの論点を入れたときに出る。2026-11-28）は、ほかのテーマの定義の行から
            qsrc[q] = ippan_src(inp, q) or hoka_src.get(q, "")
    for P, *_ in teigi["topics"]:
        if P not in points:
            problems.append(("定義", f"論点「{P}」が、hino-ronten の題材 {theme} の事柄に無く、"
                                     "その題材の質問・質疑との確定済みの対応の記録も、確定済みの記載も無い"))
    names = [t[0] for t in teigi["topics"]]
    ko = ronten.kotogara(inp, set(names))
    # 構造にしていない記載（確定済み）のうち、about が論点の名前のもの。事柄の記録と同じ形で、同じ所に出す。同じ論点、資料、
    # 引用の事柄の記録があるものは除く（SCHEMA.md 7.14。2026-11-28）
    ko = ko + rk.jiko_kiroku(inp, set(names), ko)[0]
    if teigi.get("jiko"):
        problems += [("定義", m) for m in rk.iken_problems(inp, ronten.kisai(inp))]
    katei = ronten.katei(inp, theme)
    _, more = ronten.katei_dasanai(inp, theme)      # 出さない過程の記録の行が、理由の条件に当たるか（SCHEMA.md §1）
    problems += [("(b) 出典の無い記述", m) for m in more]
    ta = ronten.taio(inp, set(names), set(qsrc))

    # (a) 引用と段落
    qrows = [dict(where=f"{'構造にしていない記載' if r.get('daicho') == 'kisai' else '事柄の記録'} {r['point']} / {r['source']}",
                  source=r["source"], quote=r["quote"]) for r in ko]
    qrows += [dict(where=f"過程の記録 {theme} step {r['step']}", source=r["sources"].split(",")[0],
                   quote=r["quote"]) for r in katei]
    res = shogo.check_quotes(inp, qrows)
    kres = shogo.check_quotes(inp, [dict(where=f"資料の段落と事項の対応の表 {x['source']} {x['hani']} / {x['jiko']}",
                                         source=x["source"], quote=x["quote"]) for x in kisai], page_bango=False)
    res.total += kres.total
    res.matched += kres.matched
    res.mismatched += kres.mismatched
    # 表とグラフの字の並びと読めない字を替えたあとの字が、段落にその順にあること（SCHEMA.md 7.13 の「読めない字」と
    # 「表とグラフの字の並び」。2026-12-01）
    for x in kisai:
        if x.get("hyo"):
            # 指標の表の段落の、引用に出す行（SCHEMA.md 7.22。2026-12-14）
            d = ksh.dasu(inp, x)
            if d is None:
                continue
            res.total += 1
            if ksh.shogo_ok(inp, x, d):
                res.matched += 1
            else:
                res.mismatched.append(dict(where=f"資料の段落と事項の対応の表 {x['source']} {x['hani']} / {x['jiko']}",
                                           source=x["source"], quote="",
                                           reason="指標の表の段落の、引用に出す行の字が、段落にその順に無い"))
            continue
        res.total += 1
        a_, _, z_ = x["hani"].partition("-")
        ps = ks.page_danraku(inp, x["source"]) or []
        if shogo.junban_ni_aru(kisai_shogo_bubun(inp, x), ps[int(a_) - 1:int(z_ or a_)]):
            res.matched += 1
        else:
            res.mismatched.append(dict(where=f"資料の段落と事項の対応の表 {x['source']} {x['hani']} / {x['jiko']}",
                                       source=x["source"], quote=x["quote"],
                                       reason="表とグラフの字の並びと読めない字を替えたあとの字が、段落にその順に無い"))
    pres = shogo.check_paras(inp, [dict(where=f"問いと事項の対応 {r['question']} / {r['point']}", hani=r["hani"])
                                   for r in ta])
    pres2 = shogo.check_paras(inp, [dict(where=f"質問と事項の対応の表 {r['question']} / {r['jiko']}", hani=r["hani"])
                                    for r in yomi])
    pres.total += pres2.total
    pres.matched += pres2.matched
    pres.mismatched += pres2.mismatched
    for m in res.mismatched + pres.mismatched:
        problems.append(("(a) 引用がもとの資料に無い", f"{m['where']}：{m['reason']}（{m['source']}）"
                         + (f"「{m['quote']}」" if m["quote"] else "")))

    # (b) 出典
    def named(key):
        try:
            return keys.source_name(inp, key), keys.source_url(inp, key)
        except keys.KeyFormError:
            return "", ""

    for r in ko:
        n, u = named(r["source"]) if r["source"] else ("", "")
        if not (n and u):
            problems.append(("(b) 出典の無い記述", f"事柄の記録 {r['point']}：資料「{r['source']}」の名前か url が作れない"))
    for x in kisai:
        n, u = named(x["source"])
        # 日付は資料の一覧の表の hiduke。空の資料（chu に理由がある。SCHEMA.md 7.1）は、日付が無いことの文を出す（2026-11-28）
        if not (n and u and (x["source_date"] or x.get("bunsho") in ks.bunsho_ids())):
            problems.append(("(b) 出典の無い記述", f"資料の段落と事項の対応の表 {x['source']}：資料の名前か url か日付が作れない"))
    for r in katei:
        srcs = [s for s in r["sources"].split(",") if s]
        if not srcs or any(not named(s)[0] for s in srcs[:2]):
            problems.append(("(b) 出典の無い記述", f"過程の記録 {theme} step {r['step']}：資料が無いか、名前が作れない（{r['sources']}）"))
    for r in ta + yomi:
        # 議案への質疑の読み取りの行（n に議案の番号。SCHEMA.md 7.10）の題は、議案の番号と題（tools/shitsugi.py の dai）
        sq_dai = r["question"].startswith("sq:") and r.get("n") and st.dai(inp, r["question"], r["n"])
        if not r["hani"] or not (sq_dai or qhead_parts(qsrc.get(r["question"], ""))[1]):
            problems.append(("(b) 出典の無い記述", f"問いと事項の対応 {r['question']} / {r['point']}：範囲か問いの題が無い"))
    # 目的と手段（SCHEMA.md 7.9）：入力のつながりの記録のうち、両端が事項の表にある行。引用と出典を、ほかと同じく検査する
    moku = jiko.mokuteki_gyo(inp, jiko.read()) if teigi.get("jiko") else []
    mres = shogo.check_quotes(inp, [dict(where=f"つながりの記録 {r['upper']} → {r['lower']} / {r['source']}",
                                         source=r["source"], quote=r["quote"]) for r in moku])
    for m in mres.mismatched:
        problems.append(("(a) 引用がもとの資料に無い", f"{m['where']}：{m['reason']}（{m['source']}）「{m['quote']}」"))
    for r in moku:
        n, u = named(r["source"]) if r["source"] else ("", "")
        if not (n and u):
            problems.append(("(b) 出典の無い記述", f"つながりの記録 {r['upper']} → {r['lower']}：資料「{r['source']}」の名前か url が作れない"))
    # 抜き出さない資料の区分（SCHEMA.md §8。2026-12-03）：入力の台帳（hino-town-docs の data/sources.tsv）の category にある字か
    cats = {r["category"] for r in inp.docs().values()} if teigi.get("dasanai_shurui") else set()
    for c in teigi.get("dasanai_shurui", []):
        if c not in cats:
            problems.append(("定義", f"抜き出さない資料の区分「{c}」が、入力の台帳の category に無い"))
    # 抜き出さない資料（SCHEMA.md §8。2026-12-03）：形に当たる資料の ID が、入力の台帳に1つ以上あるか
    for c in teigi.get("dasanai_id", []):
        if not any(fnmatch.fnmatchcase(i, c) for i in inp.docs()):
            problems.append(("定義", f"抜き出さない資料「{c}」の形に当たる資料が、入力の台帳に無い"))
    # 注（SCHEMA.md §5）：付ける記述があるか、注のもとの資料があるか、「」の字が資料にあるか
    for c in teigi.get("chu", []):
        where = f"注 {c['source']}「{c['part']}」"
        if not (c["source"] and c["part"] and c["moto"] and c["text"]):
            problems.append(("定義", f"{where}：key・name・short・setsumei に空がある"))
            continue
        if not any(r["source"].split("/")[0] == c["source"].split("/")[0] and c["part"] in r["quote"] for r in ko):
            problems.append(("定義", f"{where}：注を付ける記述が見つからない"))
        n, u = named(c["moto"])
        if not (n and u):
            problems.append(("(b) 出典の無い記述", f"{where}：注のもとの資料「{c['moto']}」の名前か url が作れない"))
        frs = re.findall(r"「([^」]+)」", c["text"])
        cres = shogo.check_quotes(inp, [dict(where=where, source=c["moto"], quote=f) for f in frs])
        for m in cres.mismatched:
            problems.append(("(a) 引用がもとの資料に無い", f"{m['where']}：{m['reason']}（{m['source']}）「{m['quote']}」"))
    # SCHEMA.md 7.16 の事業：名前を検収していない事業（実施計画と附表）の名前が、もとの資料の文字と照合できなければ止める
    yosan = teigi.get("yosan") or {} if teigi.get("jiko") else {}
    for P, xs in yosan.items():
        for x in xs:
            if "name" in x["nashi"]:
                problems.append(("(a) 引用がもとの資料に無い", f"予算の事業と事項の対応の表 {x['id']} / {P}：事業の名前「{x['name']}」が、"
                                 f"もとの資料の文字に無い（{x['source']}）"))
            n, u = named(x["source"])
            if not (n and u):
                problems.append(("(b) 出典の無い記述", f"予算の事業と事項の対応の表 {x['id']}：資料「{x['source']}」の名前か url が作れない"))
    return dict(ko=ko, katei=katei, ta=ta, qsrc=qsrc, mokuteki=moku, yomi=yomi, kisai=kisai, yosan=yosan), problems, (res, pres)


# ---- ページ ----

def qhead_parts(src):
    m = re.search(r"\d+番 (\S+) (.*)$", src)
    who = m.group(1) + "議員" if m else ""
    dai = m.group(2) if m else src
    dai = re.sub(r"^問\d+", "", dai)
    dai = re.sub(r"。?テーマにかかわる部分：.*$", "", dai)
    return who, dai


# 会議録の発言者の役職の区分（hino-council-search の区分と同じ）。「数字＋番」は議員、議長を含む役職は議長
RE_GIIN = re.compile(r"[0-9０-９]+番")
GICHO = "議長"


def hatsugensha(inp, sid):
    """会議録の発言 → (giin, yakushoku, shimei)。giin は、発言者の役職が「数字＋番」か。yakushoku と shimei は、会議録の索引の
    role と name の字のまま（docs/design.md 3節。2026-11-29）。発言が索引に無いとき、役職が空か議長を含むとき（区分を決められない）、
    氏名が空のときは None。"""
    role = inp.role(sid)
    if role is None:
        return None
    name = inp.speaker(sid)
    if not role.strip() or GICHO in role or not name.strip():
        return None
    return bool(RE_GIIN.fullmatch(role.strip())), role, name


def kaigiroku_mei(D, inp, sid, hi):
    """会議録の発言 → 資料の名前（HTML。職名と氏名は資料からの文の印で囲む）。役職が「数字＋番」でない発言は kaigiroku-toben、「数字＋番」の発言は
    kaigiroku-giin の文（docs/design.md 3節の「会議録の発言者の役職が…」の2行。2026-11-29）。hi は日付の字（エスケープ済み）。
    発言者を決められなければ None。"""
    h = hatsugensha(inp, sid)
    if h is None:
        return None
    giin, yaku, name = h
    if giin:
        return D.bun("kaigiroku-giin", hi=hi, shimei=S(name))
    return D.bun("kaigiroku-toben", hi=hi, yakushoku=S(yaku), shimei=S(name))


def shitsumon_giin(inp, q):
    """質問（iq: か sq:）→ (質問した議員の氏名, 問題の文)。docs/design.md 3節の「一般質問の台帳と質疑の台帳の member」の行。
    一般質問は一般質問の台帳の member（質問の発言が区切りの最初の発言でなければ、その発言を turns に含む題の member）、議案への
    質疑は質疑の台帳の member。台帳に無い質問は、質問の最初の発言の索引の name（役職が「数字＋番」のときだけ）。取れなければ
    氏名は空。台帳の member が、その区切りの最初の発言の索引の name と、SCHEMA.md §3 の正規化をかけて違うときと、1つの質問の
    台帳の member が2つ以上あるときは、問題の文を返す（氏名は空）。"""
    sid = keys.sid_of(q)
    if q.startswith("iq:"):
        froms = [sid] if sid in inp.ippan() else list(dict.fromkeys(f for f, _ in inp.ippan_turn().get(sid, [])))
        rows = [(f, r) for f in froms for r in inp.ippan()[f]]
    else:
        rows = [(sid, r) for r in inp.shitsugi_from().get(sid, [])]
    if rows:
        names = list(dict.fromkeys(r["member"] for _, r in rows))
        if len(names) != 1:
            return "", f"{q}：台帳の member が1つでない（{'、'.join(names)}）"
        for f in dict.fromkeys(f for f, _ in rows):
            h = hatsugensha(inp, f)
            if h is None or not h[0] or shogo.norm(h[2]) != shogo.norm(names[0]):
                return "", (f"{q}：台帳の member「{names[0]}」が、区切りの最初の発言（{f}）の会議録の索引の name と合わない"
                            f"（索引：{'' if h is None else h[1] + ' ' + h[2]}）")
        return names[0], None
    h = hatsugensha(inp, sid)
    if h is not None and h[0]:
        return h[2], None
    return "", None


GIIN_NASHI = set()     # 質問した議員の氏名を取れなかった質問（build_mcp.py が数を出す。docs/design.md 3節）


def giin_of(inp, q):
    """質問 → 質問した議員の氏名（shitsumon_giin）。台帳の member が索引と合わないときは Stop。取れなければ空にして、
    GIIN_NASHI に入れる。"""
    name, mondai = shitsumon_giin(inp, q)
    if mondai:
        raise Stop([("(f) 質問した議員", mondai)])
    if not name:
        GIIN_NASHI.add(q)
    return name


def qdate(q):
    """質問の日（inputs.hatsugen_hi。sid が日付で始まらない質疑の区切りは、会議録の索引の発言の日。2026-11-28）。"""
    return inputs.hatsugen_hi(keys.sid_of(q))


def qhead(D, q, giin, dai):
    """質問の見出し（HTML）：mcp-issue-shitsumon の文と、質問した議員の氏名（shitsumon-giin の文）。氏名が空なら出さない
    （docs/design.md 4節の issue の8。MCP の応答と試作のページで同じ。2026-11-29）。"""
    shu = D.bun("mcp-issue-shitsugi") if q.startswith("sq:") else D.bun("mcp-issue-ippan")
    out = D.bun("mcp-issue-shitsumon", hi=E(keys.ymd(qdate(q))), shu=E(shu), dai=S_kagi(dai))
    return out + (f"　{D.bun('shitsumon-giin', shimei=S(giin))}" if giin else "")


def yomi_go(D, yomi):
    """段落の yomi（「一致」か「1回だけ」）→ 言葉（docs/design.md 3節）。MCP の応答（tools/build_mcp.py）も使う。"""
    if yomi == ym.ICCHI:
        return D.kotoba("質問と事項の対応の表 yomi が「一致」")
    if yomi == ym.IKKAI:
        return D.kotoba("質問と事項の対応の表 yomi が「1回だけ」")
    raise ValueError(f"yomi が違う（{yomi}）")


def shihyo_inyo(D, d, link, page):
    """指標の表の記述の出すもの（tools/kisai_shihyo.py の kimeru の結果）→ (資料の文の HTML（「」の中。段落の行ごとに改行で区切る）,
    読めない字の印の数)。引用に残す行だけを、行ごとに改行して出し、ページを示す文は記述に1回、引用の終わりに出す（docs/design.md
    4節の「計画の指標の表の段落」の2〜4。SCHEMA.md 7.22）。link(ページの番号) はページを示す文の HTML、page は記述のページ。"""
    out, n = [], 0
    for g in d["gyo"]:
        q, k = kuzure_html(D, g)
        if q:
            out.append(q)
        n += k
    return "\n".join(out + ([link(page)] if d["link"] else [])), n


def shihyo_ran(D):
    """指標の表組の欄の見出しの言葉（docs/design.md 3節）。"""
    return dict(shihyo=D.bun("kisai-shihyo-ran-shihyo"), suchi=D.bun("kisai-shihyo-ran-suchi"), jiten=D.bun("kisai-shihyo-ran-jiten"),
                base=D.bun("kisai-shihyo-ran-base"), target=D.bun("kisai-shihyo-ran-target"),
                kakunin=D.bun("kisai-shihyo-ran-kakunin"), ari=D.bun("kisai-shihyo-ran-ari"), nashi=D.bun("kisai-shihyo-ran-nashi"))


def shihyo_hyo(D, d):
    """指標の表の記述の出すもの → 指標の表組の並び。表組ごとに dict(head（見出しの並び）, migi（右寄せの並び）, rows（欄の字の並びの
    並び。字は計画のデータのまま）)。kpi_grid の表、targets の表の順。検収の台帳の確認の印の欄は、印が指標ごとに違うときだけ。"""
    R = shihyo_ran(D)
    mix = d["kakunin"] == "mix"
    out = []

    def kk(it):
        return [R["ari"] if it["kakunin"] else R["nashi"]] if mix else []
    if d["kpi"]:
        ji = any(it["asof"] for it in d["kpi"])
        head = [R["shihyo"], R["suchi"]] + ([R["jiten"]] if ji else []) + ([R["kakunin"]] if mix else [])
        migi = [False, True] + ([False] if ji else []) + ([False] if mix else [])
        rows = [[it["label"], it["value"] + it["unit"]] + ([it["asof"]] if ji else []) + kk(it) for it in d["kpi"]]
        out.append(dict(head=head, migi=migi, rows=rows))
    if d["targets"]:
        def atai(v, a, u):
            return v + u + (D.bun("kisai-shihyo-jiten", asof=a) if a else "") if v else ""
        head = [R["shihyo"], R["base"], R["target"]] + ([R["kakunin"]] if mix else [])
        rows = [[it["label"], atai(it["base"], it["base_asof"], it["unit"]), atai(it["target"], it["target_asof"], it["unit"])]
                + kk(it) for it in d["targets"]]
        out.append(dict(head=head, migi=[False] * len(head), rows=rows))
    return out


def shihyo_shita(D, d):
    """指標の表組の下に1回出す文の並び（HTML）：検収の台帳の確認の印の文、表のもとの資料の場所（リンクのページと違うときだけ）、指標の表の
    説明の文の2文目から（docs/design.md 4節の「計画の指標の表の段落」の1・5）。"""
    k = (D.bun("kisai-shihyo-kakunin-ari") if d["kakunin"] == "ari" else D.bun("kisai-shihyo-kakunin-nashi") if d["kakunin"] == "nashi"
         else D.bun("kisai-shihyo-kakunin-mazaru"))
    return ([E(k)] + [D.bun("kisai-shihyo-shutten", source=S(src)) for src in d["shutten"]]
            + [E(D.bun("kisai-shihyo-setsumei").partition("。")[2])])


def shihyo_md(D, d, sita):
    """指標の表の記述の出すもの → MCP の応答の、表組の行の並び（表の形の表組、指標の表組の順。docs/design.md 4節の6）。
    表の形のブロックの行を絞ったときは、kisai-hyo-setsumei の前に kisai-hyo-ichibu の文を出す。指標の表組は、題の行を持たず、
    Markdown の表の行から始める。"""
    def c(v):
        return S(v.replace("|", "\\|").replace("\n", " ")) if v else ""
    out = []
    for t in d["hyo"]:
        h = hyo_md(D, t, sita)
        if t.get("ichibu"):
            h.insert(len(h) - 1, f"{sita}  - {E(D.bun('kisai-hyo-ichibu'))}")
        out += h
    hs = shihyo_hyo(D, d)
    for i, t in enumerate(hs):
        out.append(f"{sita}- | " + " | ".join(E(h) for h in t["head"]) + " |")
        out.append(f"{sita}  | " + " | ".join("---:" if m else "---" for m in t["migi"]) + " |")
        for r in t["rows"]:
            out.append(f"{sita}  | " + " | ".join(c(v) for v in r) + " |")
        if i == len(hs) - 1:
            out += [f"{sita}  - {x}" for x in shihyo_shita(D, d)]
    return out


def shihyo_html(D, d):
    """指標の表の記述の出すもの → 表組の HTML（試作のページ。論点ノートの画面は tools/gamen.py が応答の Markdown から作る）。"""
    out = ""
    for t in d["hyo"]:
        h = hyo_html(D, t)
        if t.get("ichibu"):
            h = h.replace("<span class='m'>", f"<span class='m'>{E(D.bun('kisai-hyo-ichibu'))}</span><br><span class='m'>", 1)
        out += h
    hs = shihyo_hyo(D, d)
    for i, t in enumerate(hs):
        th = "".join(f"<th>{E(h)}</th>" for h in t["head"])
        tr = "".join("<tr>" + "".join(f"<td{' class=r' if m else ''}>{S(v)}</td>" for v, m in zip(r, t["migi"])) + "</tr>"
                     for r in t["rows"])
        out += f"<div><table><tr>{th}</tr>{tr}</table>"
        if i == len(hs) - 1:
            out += "".join(f"<span class='m'>{x}</span><br>" for x in shihyo_shita(D, d))
        out += "</div>"
    return out


def wariate_bun(D, docs, by):
    """町の資料の記述のうち、読む分野を作成者が決めた計画の記述があれば、その計画の名前を挙げた文（HTML の断片）。無ければ空
    （docs/design.md 4節。2026-11-28）。by は、資料の一覧の表の ID → 行。"""
    ks = list(dict.fromkeys(x["bunsho"] for x in docs if x.get("wariate")))
    if not ks:
        return ""
    return D.bun("kisai-wariate", keikaku="、".join(S(by[k]["namae"]) if k in by else E(k) for k in ks))


def kisai_go(D, yomi):
    """資料の段落と事項の対応の表の yomi → 言葉（docs/design.md 3節）。MCP の応答（tools/build_mcp.py）も使う。"""
    D.dasanai("資料の段落と事項の対応の表 chu")
    if yomi == ks.ICCHI:
        return D.kotoba("資料の段落と事項の対応の表 yomi が「一致」")
    if yomi == ks.IKKAI:
        return D.kotoba("資料の段落と事項の対応の表 yomi が「1回だけ」")
    raise ValueError(f"yomi が違う（{yomi}）")


def yosan_shurui(D, shu):
    """SCHEMA.md 7.16 の事業の種類（tools/yosan.py の SHU）→ 種類の言葉（docs/design.md 3節）。"""
    if shu == "fuhyo":
        return D.kotoba("予算の事業と事項の対応の表 jigyo が「fh:」")
    if shu == "maru":
        return D.kotoba("予算の事業と事項の対応の表 jigyo が「hj:」で、補正予算の主な内容の kind が「maru」")
    if shu == "toku":
        return D.kotoba("予算の事業と事項の対応の表 jigyo が「hj:」で、補正予算の主な内容の kind が「toku」")
    if shu == "kurikoshi":
        return D.kotoba("予算の事業と事項の対応の表 jigyo が「hz:」で、補正予算の事項の kind が「kurikoshi」")
    if shu == "saimu":
        return D.kotoba("予算の事業と事項の対応の表 jigyo が「hz:」で、補正予算の事項の kind が「saimu」")
    if shu == "chihosai":
        return D.kotoba("予算の事業と事項の対応の表 jigyo が「hz:」で、補正予算の事項の kind が「chihosai」")
    if shu == "jisshi":
        return D.kotoba("予算の事業と事項の対応の表 jigyo が「node:jisshi/」")
    raise ValueError(f"SCHEMA.md 7.16 の事業の種類が違う（{shu}）")


def yosan_yomi_go(D, yomi):
    """予算の事業と事項の対応の表の yomi → 言葉（docs/design.md 3節）。"""
    D.dasanai("予算の事業と事項の対応の表 chu")
    if yomi == ys.ICCHI:
        return D.kotoba("予算の事業と事項の対応の表 yomi が「一致」")
    if yomi == ys.IKKAI:
        return D.kotoba("予算の事業と事項の対応の表 yomi が「1回だけ」")
    raise ValueError(f"yomi が違う（{yomi}）")


RE_KETA = re.compile(r"-?[0-9]+")
RE_KO = re.compile(r"【[^【】]+】")                      # 内訳の、欄の小見出しの行（docs/design.md 4節の issue の13）
RE_MIDASHI = re.compile(r"[0-9０-９]+[.．]")             # 見出しの行
RE_SAGERU = re.compile(r"[①-⑳]|・|[（(][0-9０-９]+[）)]")  # 前に見出しの行があるとき、1段下げる行
YOSAN_TATAMU = 6                                          # 内訳の行がこの数を超え、見出しの行がある事業は、ページでたたむ


def keta(gaku):
    """額の字の桁区切りと減額の印（docs/design.md 4節の issue の13。表示だけ）：数字だけ（頭の「-」を含む）の字に、3桁ごとの「,」を
    入れ、頭の「-」は、もとの資料の字の「△」にする。ほかの字は入力の字のまま。数は変えない。"""
    if RE_KETA.fullmatch(gaku) and str(int(gaku)) == gaku:
        return f"△{-int(gaku):,}" if gaku.startswith("-") else f"{int(gaku):,}"
    return gaku


def uchiwake_dan(lines):
    """内訳の行の並び → 行ごとの字下げの印の並び（docs/design.md 4節の issue の13。表示だけ。字は変えない）。印は ko（欄の小見出し）、
    midashi（見出しの行）、sageru（1段下げる行）、空（どれにも当たらない）。"""
    out, mi = [], False
    for t in lines:
        if RE_KO.fullmatch(t):
            out.append("ko")
        elif RE_MIDASHI.match(t):
            out.append("midashi")
            mi = True
        elif mi and RE_SAGERU.match(t):
            out.append("sageru")
        else:
            out.append("")
    return out


def tatamu(dan):
    """内訳をページでたたむか（行が YOSAN_TATAMU を超え、見出しの行がある）。"""
    return len(dan) > YOSAN_TATAMU and "midashi" in dan


def uchiwake_html(D, uchi):
    """内訳の (字下げの印, 字の HTML, 色を付けるか) の並び → 内訳の欄の HTML（docs/design.md 4節の issue の13）。行が YOSAN_TATAMU を
    超え、見出しの行がある内訳は、初めは小見出しと見出しの行と色のある行だけを出し、開くと全部の行を出す（たたむ）。"""
    def ul(rows, cls):
        li = []
        for d, t, iro in rows:
            c = " ".join(([f"u-{d}"] if d else []) + (["iro"] if iro else []))
            li.append(f"<li class='{c}'>{t}</li>" if c else f"<li>{t}</li>")
        return f"<ul class='{cls}'>{''.join(li)}</ul>"
    zen = ul(uchi, "uchi")
    if tatamu([d for d, _, _ in uchi]):
        # 初めは、小見出しと見出しの行と、色のある行（字下げのまま）だけを出す（2026-11-30 の依頼者の決定）
        mi = ul([r for r in uchi if r[0] in ("ko", "midashi") or r[2]], "uchi mi")
        zen = f"<details class='uchi-z'><summary>{E(D.bun('yosan-uchiwake-zenbu', n=len(uchi)))}</summary>{zen}</details>{mi}"
    iro = f"<div class='m'>{E(D.bun('yosan-iro'))}</div>" if any(r[2] for r in uchi) else ""
    return f"<div class='m'><b>{E(D.bun('yosan-uchiwake'))}</b></div>{zen}{iro}"


def yosan_gyo(D, x):
    """SCHEMA.md 7.16 の事業1つ（tools/yosan.py の of_jiko の1つ）→ 欄ごとの HTML の dict（docs/design.md 4節の issue の13）。
    name（名前）、kubun（区分の並び）、kihon（年度、額、款の並び）、kakunin（額の検収の文。無ければ空）、tantou（担当課。無ければ空）、
    gaiyo（説明の字。無ければ空）、uchiwake（内訳の (字下げの印, 字, 色を付けるか) の並び）、nashi（照合できなかった字の文。無ければ空）、
    yomi（読みの言葉）。額と説明は入力の字のまま（額は、数字だけの字に桁区切りを付ける）。もとの資料の文字と照合できなかった説明の字は
    出さず、そのことの文を出す。"""
    sh = x["shu"]
    if sh == "fuhyo":
        kihon = [D.bun("yosan-nendo-fuhyo", nendo=S(x["nendo_ji"]))]
        shurui = E(D.kotoba("予算の事業と事項の対応の表 jigyo が「fh:」（額に添える言葉）"))
    elif sh == "jisshi":
        kihon = [D.bun("yosan-nendo-jisshi", nendo=S(x["nendo_ji"]))]
        shurui = E(D.kotoba("予算の事業と事項の対応の表 jigyo が「node:jisshi/」（額に添える言葉）"))
    else:
        kihon = [D.bun("yosan-nendo-kai", nendo=E(str(x["fy"])), kai=S(x["nendo_ji"]))]
        if sh == "kurikoshi":
            shurui = E(D.kotoba("予算の事業と事項の対応の表 jigyo が「hz:」で、補正予算の事項の kind が「kurikoshi」（額に添える言葉）"))
        elif sh == "saimu":
            shurui = E(D.kotoba("予算の事業と事項の対応の表 jigyo が「hz:」で、補正予算の事項の kind が「saimu」（額に添える言葉）"))
        elif sh == "chihosai":
            shurui = E(D.kotoba("予算の事業と事項の対応の表 jigyo が「hz:」で、補正予算の事項の kind が「chihosai」（額に添える言葉）"))
        else:
            shurui = E(D.kotoba("予算の事業と事項の対応の表 jigyo が「hj:」（額に添える言葉）"))
    if x["gaku"] == "":
        kihon.append(D.bun("yosan-gaku-nashi", shurui=shurui))
    elif sh == "jisshi":
        kihon.append(D.bun("yosan-gaku-ran", ran=S(x["label"]), gaku=S(keta(x["gaku"])), tani=S(x["tani"]), shurui=shurui))
    elif sh == "fuhyo":
        kihon.append(D.bun("yosan-gaku-yosangaku", gaku=S(keta(x["gaku"])), tani=S(x["tani"]), shurui=shurui))
    else:
        kihon.append(D.bun("yosan-gaku", gaku=S(keta(x["gaku"])), tani=S(x["tani"]), shurui=shurui))
    if x["kan"]:
        kihon.append(D.bun("yosan-kan", kan=S(x["kan"])))
    tantou = D.bun("yosan-tantou", tantou=S("、".join(x["tantou"]))) if x["tantou"] else ""
    gaiyo, uchi, nashi = "", [], False
    for i, (ran, t) in enumerate(x["setsumei"]):
        if i in x["nashi"]:
            nashi = True
        elif ran == "desc":
            gaiyo = (D.bun("yosan-gaiyo-fuhyo", ji=S(t)) if sh == "fuhyo" else
                     D.bun("yosan-gaiyo-jisshi", ji=S(t)) if sh == "jisshi" else f"「{S(t)}」")
        else:
            uchi.append((i, t))
    dan = uchiwake_dan([t for _, t in uchi])
    return dict(name=S(x["name"]), kubun=[S(k) for k in x.get("kubun_ls", [])],
                kubun_gyo=D.bun("yosan-kubun", kubun=S(x["kubun"])) if x["kubun"] else "", kihon=kihon,
                kakunin="" if x["kakunin"] else E(D.bun("yosan-kakunin-nashi")), tantou=tantou, gaiyo=gaiyo,
                uchiwake=[(d, S(t), i in x.get("iro", set())) for d, (i, t) in zip(dan, uchi)],
                nashi=E(D.bun("yosan-shogo-nashi")) if nashi else "", yomi=E(yosan_yomi_go(D, x["yomi"])))


def yosan_setsumei(D, short, R):
    """論点の、SCHEMA.md 7.16 の事業の見出しの下の文の並び（HTML。docs/design.md 4節）。"""
    out = [E(D.bun("yosan-setsumei", short=E(short))), E(D.bun("yosan-kensho"))]
    if R["yosan_kakutei"]:
        out.append(E(D.bun("yosan-kakutei", n=R["yosan_kakutei"])))
    return out


def kakunin_go(D, q):
    """質問（Page.ronten の qs の1つ）→ 人が確認した質問か、生成AIが2回読んだ質問（未確認）かの言葉。
    MCP の応答（tools/build_mcp.py）も使う。"""
    D.dasanai("質問と事項の対応の表 chu")
    return D.kotoba("質問と事項の対応の表 question") if q["mikakunin"] else D.bun("shitsumon-kakutei")


def shitsugi_ji_go(D, q):
    """議案への質疑の読み取りの質問（Page.ronten の qs の1つ）で、読み手が段落の字は別の議案の話と書いた部分があるときの文
    （docs/design.md 4節。2026-11-28）。無ければ空。MCP の応答（tools/build_mcp.py）も使う。"""
    if not q.get("ji"):
        return ""
    return D.bun("shitsugi-ji", gian=q["gian"], ji="、".join(q["ji"]))


class Page:
    def __init__(self, inp, teigi, model, D=None):
        if D is None:
            import build_suji  # docs/design.md 3節の言葉（build_suji が、このファイルを読み込むので、ここで読む）
            D = build_suji.read_design()
        self.inp, self.t, self.m, self.D = inp, teigi, model, D
        self.pat = re.compile("|".join(re.escape(w) for w in teigi["words"])) if teigi["words"] else None

    def kongo_ni_dasu(self, source):
        """記述の資料の ID → 「今後検討・決定するとされていること」に出す資料か（SCHEMA.md §8 の抜き出さない資料の区分。
        docs/design.md 4節の issue の4。2026-12-03 の依頼者の決定）。会議録は、区分が議会での答弁（発言者の役職が、議長でも
        「数字＋番」でもない）の発言だけ。町の資料は、入力の台帳の category が抜き出さない資料の区分でないもの。計画ライブラリの
        資料（pt・plan）とほかの形の ID は、前と同じに出す。町の資料のうち、資料の ID が抜き出さない資料の形に当たるものも出さない。会議録の発言者を決められなければ止まる。"""
        kind, g = keys.parse(source)
        if kind in ("sp", "para"):
            h = hatsugensha(self.inp, keys.sid_of(source))
            if h is None:
                raise Stop([("(f) 資料の名前", f"会議録の発言者を、索引の役職と氏名から決められない（{source}）")])
            return not h[0]
        if kind == "doc":
            shurui, ids = self.t.get("dasanai_shurui", []), self.t.get("dasanai_id", [])
            return not ((shurui and self.inp.docs()[g[0]]["category"] in shurui)
                        or any(fnmatch.fnmatchcase(g[0], c) for c in ids))
        return True

    def keikaku_soe(self, slug):
        """論点の名前のあとに添える計画の名前（論点のページの題。docs/design.md 4節の「論点の名前に添える計画の名前」。2026-11-30）。"""
        if not hasattr(self, "_kei"):
            self._kei = keikaku_mei_of(self.inp, self.t["jiko"]) if self.t.get("jiko") else {}
        return keikaku_soe(self.D, self._kei, slug)

    def bunsho_by(self):
        """資料の一覧の表の ID → 行。"""
        if not hasattr(self, "_bunsho_by"):
            self._bunsho_by = {r["bunsho"]: r for r in ks.bunsho_rows()}
        return self._bunsho_by

    def hiduke_ji(self, x):
        """記述の資料の日付の字。資料の一覧の表に日付が無い資料（生成AIが付けた計画の記述）は、そのことの文。"""
        return f"{keys.ymd(x['source_date'])}の資料" if x["source_date"] else E(self.D.bun("kisai-hiduke-nashi"))

    def inyo_html(self, x):
        """町の資料の記述の、資料の文の部分。指標の表の段落で、計画ライブラリの指標の表とページで結べるものは、表の字
        （docs/design.md 4節。2026-11-28）。"""
        if x.get("hyo"):
            # 指標の表の段落：読み手2人の読みで決めた引用の行と表組（SCHEMA.md 7.22。2026-12-14）。読みの無い記述は引用だけ
            d = ksh.dasu(self.inp, x)
            if d is not None:
                q, _ = self.shihyo_bun(x, d)
                return (f"「{q}」" if q else "") + shihyo_html(self.D, d)
            return f"「{kuzure_html(self.D, x['quote'])[0]}」"
        if x.get("hani"):
            # 表とグラフの字の並び（SCHEMA.md 7.13。2026-12-01）
            q, hyo, _ = self.kisai_bun(x)
            return f"「{q}」" + "".join(hyo_html(self.D, t) for t in hyo)
        return f"「{kuzure_html(self.D, x['quote'])[0]}」"

    def shihyo_bun(self, x, d):
        """指標の表の記述 → shihyo_inyo の結果（ページへのリンクの文は kisai-hyo-link-gamen の形）。"""
        D, url = self.D, self.url(x)

        def link(pg):
            return D.bun("kisai-hyo-link-gamen",
                         link=f"<a href='{E(url)}' target='_blank'>{E(D.bun('kisai-hyo-link', page=pg))}</a>")
        return shihyo_inyo(D, d, link, ks.page_of(x["source"]))

    def kisai_bun(self, x):
        """町の資料の記述 → kisai_bun の結果（ページへのリンクの文は kisai-hyo-link-gamen の形）。"""
        D, url = self.D, self.url(x)

        def link(pg):
            return D.bun("kisai-hyo-link-gamen",
                         link=f"<a href='{E(url)}' target='_blank'>{E(D.bun('kisai-hyo-link', page=pg))}</a>")
        return kisai_bun(D, self.inp, x, link)

    def shihyo_kuzure(self, x):
        """指標の表の記述の、読めない字の印の数。"""
        d = ksh.dasu(self.inp, x)
        return self.shihyo_bun(x, d)[1] if d is not None else kuzure_html(self.D, x["quote"])[1]

    def srcname(self, key):
        return keys.source_name(self.inp, key.split("「")[0])

    def srcname_html(self, key):
        """資料の ID → 資料の名前（HTML）。会議録の発言は、発言者の職名と氏名の文（kaigiroku_mei。docs/design.md 3節。
        2026-11-29）。ほかは srcname を資料からの文として出す。"""
        k = key.split("「")[0]
        if k.startswith("sp:"):
            sid = keys.sid_of(k)
            mei = kaigiroku_mei(self.D, self.inp, sid, E(keys.ymd(inputs.hatsugen_hi(sid))))
            if mei is None:
                raise Stop([("(f) 資料の名前", f"会議録の発言者を、索引の役職と氏名から決められない（{k}）")])
            return mei
        return S(self.srcname(key))

    def url(self, x):
        p = None
        if x["source"].startswith("sp:"):
            p = shogo.para_of_quote(self.inp.statement_text(keys.sid_of(x["source"])), x["quote"])
        return keys.source_url(self.inp, x["source"], p)

    def link(self, x):
        return f"<a href='{E(self.url(x))}' target='_blank'>{self.srcname_html(x['source'])}</a>"

    def atai_shu(self, x):
        """記述の値 → ("kingaku", 単位を付けた字) か ("suchi", 字) か None。MCP の応答（tools/build_mcp.py）も使う。"""
        v = x["value"]
        if not v:
            return None
        if re.fullmatch(r"[\d,]+", v):
            unit = next((u for head, u in self.t["units"] if x["source"].startswith(head)), "")
            if unit:
                return ("kingaku", v + unit)
        if re.fullmatch(r"[\d,\.]+", v):
            return ("suchi", v)
        return None

    def atai(self, x):
        a = self.atai_shu(x)
        if a is None:
            return ""
        if a[0] == "kingaku":
            return "金額：" + S(a[1])
        return "数値：" + S(a[1]) + "（資料に単位の記述なし）"

    @staticmethod
    def doko(x):
        return "議会での答弁" if x["source"].startswith("sp:") else "町の資料"

    def katei_rows(self):
        def kikan(x):
            f, t = x["from"], x["to"]
            return keys.ymd(f) + ("〜" + keys.ymd(t) if t and t != f else "") if f else ""
        return "".join(f"<tr><td class='nw'>{kikan(x)}</td><td>{E(x['name'])}</td>"
                       f"<td>{'、'.join(self.srcname_html(s) for s in x['sources'].split(',')[:2])}</td></tr>"
                       for x in sorted(self.m["katei"], key=lambda x: x.get("from") or "", reverse=True))

    def chu_list(self, sid_or_source, text):
        """その資料の、その字を含む文に付ける「作成者の注」の並び。注ごとに、文（text）、注のもとの資料の ID（moto）、
        外部の公的な資料なら確認した日（kakunin。ほかは空）。MCP の応答（tools/build_mcp.py）も使う。"""
        out = []
        for c in self.t.get("chu", []):
            if c["source"].split("/")[0] == sid_or_source.split("/")[0] and c["part"] in text:
                k = ""
                if c["moto"].startswith("ext:"):
                    k = next(r["kakunin"] for r in self.inp.gaibu() if c["moto"] == f"ext:{r['id']}/{r['page']}")
                out.append(dict(text=c["text"], moto=c["moto"], kakunin=k))
        return out

    def chu(self, sid_or_source, text):
        """その資料の、その字を含む文に付ける「作成者の注」。無ければ空。"""
        out = []
        for c in self.chu_list(sid_or_source, text):
            link = f"<a href='{E(keys.source_url(self.inp, c['moto']))}' target='_blank'>{S(keys.source_name(self.inp, c['moto']))}</a>"
            if c["kakunin"]:
                link += f"　{keys.ymd(c['kakunin'])}に確認"
            out.append(f"<div class='chu'>作成者の注：{E(c['text'])}（もとの資料：{link}）</div>")
        return "".join(out)

    def ronten(self, P):
        """論点 P の記述と質問を集める（試作のページと MCP の応答の、共通の集め方）。
        → dict(ko：記述（新しい順）, docs：町の資料の記述（新しい順）, tome：今後検討・決定するとされていること,
               jisseki：実績の記述があるか, qs：質問（日付の新しい順）。質問ごとに question、date、sitsugi（議案への質疑か）、
               giin（質問した議員の氏名。取れなければ空）、dai、paras（(sid, 段落の番号, 段落の文) の並び）,
               mokuteki：目的と手段の相手ごとに、gawa（相手の側。"upper" は目的、"lower" は手段）、name（相手の名前）、
               slug（相手の論点の ID。論点のページと issue が無い相手は空）、rows（つながりの記録の行。資料の日付の新しい順）)"""
        if not hasattr(self, "_ronten"):
            self._ronten = {}
        if P not in self._ronten:
            self._ronten[P] = self._ronten_atsume(P)
        return self._ronten[P]

    def _ronten_atsume(self, P):
        ko = sorted([x for x in self.m["ko"] if x["point"] == P], key=lambda x: x["source_date"], reverse=True)
        # 町の資料の記述：確定済みの事柄の記録と、生成AIが資料を2回読んで付けた記述（SCHEMA.md 7.13）。資料ごとにまとめ、
        # 資料の並びは、論点の質問が取り上げた資料を先に（取り上げた質問の多い順）、残りは資料の日付の新しい順。資料の中は、
        # 資料の中の場所の順（tools/ronten_shiryo.py の narabi。docs/design.md 4節の issue の2。2026-11-30）。下の qs のあとで決める
        docs0 = [x for x in ko if not x["source"].startswith("sp:")] \
            + sorted([x for x in self.m.get("kisai", []) if x["point"] == P], key=lambda x: x["jun"])
        tome = [x for x in ko if self.pat and self.pat.search(x["quote"]) and self.kongo_ni_dasu(x["source"])]
        ta = [r for r in self.m["ta"] if r["point"] == P]
        qs = []
        for r in ta:
            q = r["question"]
            giin = giin_of(self.inp, q)
            paras = [(sid, i, inputs.paragraphs(self.inp.statement_text(sid))[i - 1]) for sid, i in keys.paras_of(r["hani"])]
            dai = self.dai(q, {(sid, i) for sid, i, _ in paras})
            qs.append(dict(question=q, date=qdate(q), sitsugi=q.startswith("sq:"), giin=giin, dai=dai, paras=paras,
                           mikakunin=False, yomi={}))
        # 生成AIの2回の読み取りの行（SCHEMA.md 7.10）。質問ごとに段落をまとめ、段落ごとに一致か1回だけかを持つ。
        # 同じ質問と論点に、入力の確定済みの対応の記録があるときは、確定済みの記録だけを出す（SCHEMA.md 7.10。案）
        kakutei = {r["question"] for r in ta}
        for x in qs:
            x["kumi"] = {(x["question"], "")}
        yq, ji, kumi = {}, {}, {}
        for r in self.m.get("yomi", []):
            if r["point"] == P and r["question"] not in kakutei:
                # 議案への質疑の読み取りの行は、区切りと議案ごとに1つの質問にする（SCHEMA.md 7.10。2026-11-28）
                k = (r["question"], r["n"] if r["question"].startswith("sq:") else "")
                kumi.setdefault(k, set()).add((r["question"], r["n"]))
                for p in keys.paras_of(r["hani"]):
                    d = yq.setdefault(k, {})
                    d[p] = ym.yomi_awase(d.get(p), r["yomi"])     # 2つのテーマの読み取りの行（SCHEMA.md 7.10）
                ji.setdefault(k, []).extend(x for x in st.ji_of_chu(r.get("chu", "")) if x not in ji.get(k, []))
        for (q, n), fl in yq.items():
            paras = [(sid, i, inputs.paragraphs(self.inp.statement_text(sid))[i - 1]) for sid, i in sorted(fl)]
            dai = st.dai(self.inp, q, n) if n else self.dai(q, set(fl))
            qs.append(dict(question=q, date=qdate(q), sitsugi=q.startswith("sq:"), giin=giin_of(self.inp, q), dai=dai, paras=paras,
                           mikakunin=True, yomi=fl, gian=n, ji=ji.get((q, n), []), kumi=kumi[(q, n)]))
        qs.sort(key=lambda x: x["date"], reverse=True)
        shiryo, narabi_riyu = rs.narabi(self.inp, docs0, [x["kumi"] for x in qs], self.konkyo_rows(), self.ate, self.shiryo_hiduke,
                                        P=P, kankei=self.kankei())
        docs = [x for d in shiryo for x in d["items"]]
        slugs = {p: k for p, k, _, _ in self.t["topics"]}
        aite = {}
        for r in self.m.get("mokuteki", []):
            for mine, other in (("upper", "lower"), ("lower", "upper")):
                if r[mine] == P:
                    aite.setdefault((other, r[other]), []).append(r)
        moku = [dict(gawa=g, name=n, slug=slugs.get(n, ""),
                     rows=sorted(rs, key=lambda r: (r["source_date"], r["source"]), reverse=True))
                for (g, n), rs in aite.items()]
        # SCHEMA.md 7.16 の事業。確定済みの記録（町の資料の記述）にある事業は出さず、数だけを持つ
        yx = self.m.get("yosan", {}).get(P, [])
        ydasu = [x for x in yx if not ys.kakutei_ni_aru(x, docs)]
        return dict(ko=ko, docs=docs, shiryo=shiryo, narabi_riyu=narabi_riyu, tome=tome, jisseki=any(x["kind"] == "実績" for x in ko), qs=qs,
                    mokuteki=moku, yosan=ys.narabe(ydasu), yosan_kakutei=len(yx) - len(ydasu))

    def konkyo_rows(self):
        """質問が取り上げた資料と出来事の表（taio/konkyo.tsv）の行。model に konkyo があればそれ。"""
        if "konkyo" in self.m:
            return self.m["konkyo"]
        return rs.konkyo_rows()

    def ate(self):
        """konkyo の aite → 資料の ID（tools/ronten_shiryo.py の Ate）。入力ごとに1つ。"""
        return rs.ate_of(self.inp)

    def kankei(self):
        """計画どうしの関係（tools/keikaku_kankei.py の Kankei）。入力ごとに1つ。model に kankei があればそれ（None なら使わない）。"""
        if "kankei" in self.m:
            return self.m["kankei"]
        return kk.kankei_of(self.inp)

    def shiryo_hiduke(self, b, xs):
        """資料の ID と記述の並び → 資料の日付の字（資料の一覧の表の hiduke。表に無い資料は、記述の日付のいちばん新しいもの）。
        表にあって hiduke が空の資料（「資料に日付が書かれていない」と出す資料）は、空（日付の無い資料として、同じ順の中の最後に
        置く。記述の日付は使わない。SCHEMA.md 7.13 の「資料の並び」。2026-11-30）。"""
        by = self.bunsho_by()
        if b in by:
            return by[b]["hiduke"]
        return max((x["source_date"] for x in xs), default="")

    def dai(self, q, paras):
        """質問の題（dai_of）。paras は、出すものに付いた段落（発言の sid と段落の番号の組）の集まり。"""
        return dai_of(self.inp, q, self.m["qsrc"], paras, self.D.bun("bunya-dai-nashi"))

    def topic(self, P, slug, short, setsumei):
        inp, T, qsrc = self.inp, self.t, self.m["qsrc"]
        R = self.ronten(P)
        ko, docs = R["ko"], R["docs"]
        D = self.D

        def kijutsu(x):
            ku = "" if not (self.shihyo_kuzure(x) if x.get("hyo") else self.kisai_bun(x)[2] if x.get("hani")
                            else kuzure_html(D, x["quote"])[1]) else \
                f"<div class='m'>{E(D.bun('moji-kuzure-chu', shirushi=D.bun('moji-kuzure')))}</div>"
            # 書き写しの段落の記述（docs/design.md 4節の「書き写しの段落の記述の見分け方」。2026-12-13）
            if x.get("kaki"):
                ku += f"<div class='m'>{E(D.bun('kisai-kaki-chu'))}</div>"
            return (f"<div class='now'><div>{self.inyo_html(x)}</div>{ku}{self.iken(x)}<div class='m'>{self.hiduke_ji(x)}　"
                    f"{self.link(x)}{'　' + self.atai(x) if self.atai(x) else ''}"
                    f"{'　' + E(self.kisai_go(x['yomi'])) if x.get('yomi') else ''}</div></div>")
        # 町の資料の記述は、資料ごとに、資料の名前の見出しの下に並べる。論点の頭に、この論点の町の資料の一覧を出し、
        # 資料の名前から、その資料の記述へ移る（docs/design.md 4節の issue の2。2026-11-30）
        # 初めに開いておく資料は、先頭の資料だけ（ほかの資料は、見出しを押すと開く）
        sec1 = "".join(f"<details id='{slug}-s{i + 1}'{' open' if i == 0 else ''}><summary><b>{self.shiryo_mei_html(d['bunsho'])}</b>"
                       f"</summary>" + "".join(kijutsu(x) for x in d["items"]) + "</details>"
                       for i, d in enumerate(R["shiryo"])) \
            or "<p class='m'>町の資料の記述は、まだ整理できていません。</p>"
        if R["shiryo"]:
            sec1 = f"<p class='m'>{E(D.bun('mcp-issue-shiryo-narabi'))}</p>" + sec1
        if any(x.get("yomi") for x in docs):
            wa = wariate_bun(D, docs, self.bunsho_by())
            sec1 = f"<p class='m'>{E(D.bun('kisai-yomi-setsumei', short=short))}</p>" \
                + (f"<p class='m'>{wa}</p>" if wa else "") + sec1
        ichiran = ""
        if R["shiryo"]:
            def gyo(i, d):
                a = (f"<a href='#{slug}-s{i + 1}' onclick=\"document.getElementById('{slug}-s{i + 1}').open=true\">"
                     f"{self.shiryo_mei_html(d['bunsho'])}</a>")
                if d.get("sakuteichu"):
                    return D.bun("shiryo-ichiran-gyo-sakutei", shiryo=a, n=len(d["items"]), q=d["shitsumon"], s=d["sakuteichu"])
                return D.bun("shiryo-ichiran-gyo", shiryo=a, n=len(d["items"]), q=d["shitsumon"])
            li = "".join(f"<li>{gyo(i, d)}</li>" for i, d in enumerate(R["shiryo"]))
            # 資料が2つ以上の論点は、並びの根拠の文（docs/design.md 4節の issue の2。2026-11-30）
            riyu = ""
            if len(R["shiryo"]) >= 2 and self.kankei() is not None:
                by = self.bunsho_by()
                riyu = "".join(f"<p class='m'>{E(x)}</p>" for x in kk.riyu_bun(
                    D, self.kankei(), R["narabi_riyu"], P, R["shiryo"],
                    lambda b: by[b]["namae"] if b in by else re.sub(r"<[^>]*>", "", self.shiryo_mei_html(b))))
            ichiran = (f"<div class='nav'><b>{E(D.bun('mcp-midashi-issue-shiryo-ichiran'))}</b><ul>{li}</ul>"
                       f"<p class='m'>{E(D.bun('shiryo-ichiran-setsumei'))}</p>{riyu}</div>")
        rows2 = "".join(f"<tr><td class='nw'>{keys.ymd(x['source_date'])}</td><td class='nw'>{self.doko(x)}</td>"
                        f"<td>「{S(x['quote'])}」{self.iken(x)}{'<br><span class=m>' + self.atai(x) + '</span>' if self.atai(x) else ''}{self.chu(x['source'], x['quote'])}</td>"
                        f"<td>{self.link(x)}</td></tr>" for x in ko)
        tome = R["tome"]
        rows3 = "".join(f"<tr><td class='nw'>{keys.ymd(x['source_date'])}</td><td>「{S(x['quote'])}」</td>"
                        f"<td>{self.link(x)}</td></tr>" for x in tome)
        ta = R["qs"]
        blocks = []
        for r in ta:
            q = r["question"]
            ps = r["paras"]
            body, cur = [], None
            for sid, i, para in ps:
                if sid != cur:
                    cur = sid
                    mei = kaigiroku_mei(D, inp, sid, E(keys.ymd(inputs.hatsugen_hi(sid))))
                    if mei is None:
                        raise Stop([("(f) 資料の名前", f"会議録の発言者を、索引の役職と氏名から決められない（sp:{sid}）")])
                    body.append(f"<div class='spk'>{mei}</div>")
                yl = f"<span class='m'>（{E(self.yomi_go(r['yomi'][(sid, i)]))}）</span>" if r["mikakunin"] else ""
                body.append(f"<div class='para'>{S(para)}　<a href='{E(keys.search_url(sid, i))}' target='_blank'>会議録</a>{yl}{self.chu('sp:' + sid, para)}</div>")
            jg = f"<p class='m'>{E(shitsugi_ji_go(D, r))}</p>" if r.get("ji") else ""
            blocks.append(f"<div class='qa'><h3>{qhead(D, q, r['giin'], r['dai'])}</h3><p class='m'>{E(self.kakunin_go(r))}</p>{jg}"
                          f"<details><summary>{E(short)}に関する部分を表示（{len(ps)}か所）</summary>"
                          f"{''.join(body)}</details><p class='m'><a href='{E(keys.source_url(inp, q))}' target='_blank'>"
                          f"会議録でこの質問の全体を見る</a></p></div>")
        sib = "／".join(f"<a href='#{s}'>{E(p)}</a>" for p, s, _, _ in T["topics"] if s != slug)
        jis = ""        # 実績が無いことの文は出さない（事柄の記録の kind に「実績」が無く、いつも出てしまうため。2026-11-27）
        sec3 = (f"<h2>今後検討・決定するとされていること</h2><table><tr><th>時期</th><th>内容</th><th>もとの資料</th></tr>{rows3}</table>"
                "<p class='m'>上の表のうち、「まだ」「今後」などの語を含む記述を抜き出しています。その後の状況は、上の表で、より新しい時期の記述を確認してください。</p>") \
            if tome else ""
        th = E(T["theme"])
        sec_m = self.mokuteki_html(R["mokuteki"])
        yset = f"<p class='m'>{E(D.bun('yomi-setsumei', short=short))}</p>" if any(x["mikakunin"] for x in ta) else ""
        keisai = (E(D.bun("keisai-yomi", short=short)) if any(x["mikakunin"] for x in ta)
                  else f"掲載しているのは、内容を確認できた質問です。ほかの質問でも、{E(short)}が取り上げられている場合があります。")
        h = f"""<section id='{slug}' class='page'>
<p class='lead'><a href='#top'>{SITE}</a> ＞ <a href='#top'>{th}</a> ＞ {E(P)}</p>
<h1>{E(P)}{self.keikaku_soe(slug)}</h1>
<p class='lead'>「{th}」のうち、{E(setsumei)}について、町の資料と議会の会議録の記述を集めたページです。意見や評価は加えていません。各項目のリンクから、もとの資料を確認できます。</p>
<div class='nav'><b>同じテーマのほかのページ</b>：{sib}　<a href='#top'>テーマのページへ戻る</a></div>
{ichiran}
<h2>{E(D.bun('mcp-midashi-issue-shiryo'))}</h2>{sec1}
{self.yosan_html(R, short)}
<h2>これまでの説明と答弁（新しい順）</h2>
<table><tr><th>時期</th><th>区分</th><th>内容</th><th>もとの資料</th></tr>{rows2}</table>{jis}
{sec3}{sec_m}
<h2>議会での質問と答弁（{len(ta)}件）</h2>
<p class='m'>一つの質問では、複数の話題が取り上げられます。ここでは、{E(short)}に関する部分だけを抜き出しています。質問の全体は、会議録で確認できます。</p>{yset}{''.join(blocks)}
<p class='m'>{keisai}</p>
</section>"""
        return h, len(ko), len(ta), [(r["question"], {(sid, i) for sid, i, _ in r["paras"]}) for r in ta]

    def shiryo_mei_html(self, b):
        """資料の ID → 資料の名前（HTML）。MCP の応答と同じ字（tools/build_theme.py の Namae.bunsho。資料の一覧の表にある資料は、
        名前と、括弧に版の表記と資料の日付）。"""
        if not hasattr(self, "_namae"):
            import build_theme  # build_theme が、このファイルを読み込むので、ここで読む
            self._namae = build_theme.Namae(self.D, self.inp, self.bunsho_by())
        mei = self._namae.bunsho(b)
        if self._namae.problems:
            raise Stop(self._namae.problems)
        return mei

    def yosan_html(self, R, short):
        """SCHEMA.md 7.16 の事業の節（docs/design.md 4節）。出す事業が無ければ空（確定済みの記録にある事業だけのときは、
        見出しと、そのことの文）。"""
        D = self.D
        if not R["yosan"] and not R["yosan_kakutei"]:
            return ""
        h = [f"<h2>{E(D.bun('mcp-midashi-issue-yosan'))}</h2>"] + [f"<p class='m'>{t}</p>" for t in yosan_setsumei(D, short, R)]
        for shu, xs in R["yosan"]:
            h.append(f"<h3>{E(yosan_shurui(D, shu))}</h3>")
            for x in xs:
                g = yosan_gyo(D, x)
                link = f"<a href='{E(keys.source_url(self.inp, x['source']))}' target='_blank'>{self.srcname_html(x['source'])}</a>"
                fuda = "".join(f"<span class='fuda'>{k}</span>" for k in g["kubun"])
                d = [f"<div class='now'><div><b>{g['name']}</b>{fuda}</div>", f"<div class='m'>{'　'.join(g['kihon'])}</div>"]
                d += [f"<div class='m'>{t}</div>" for t in (g["kakunin"], g["tantou"]) if t]
                if g["gaiyo"]:
                    d.append(f"<div>{g['gaiyo']}</div>")
                if g["uchiwake"]:
                    d.append(uchiwake_html(D, g["uchiwake"]))
                d += [f"<div class='m'>{t}</div>" for t in (g["nashi"], g["yomi"], link) if t]
                h.append("".join(d) + "</div>")
        return "".join(h)

    def yomi_go(self, yomi):
        return yomi_go(self.D, yomi)

    def iken(self, x):
        """意見募集の結果の、提出された意見の行の印（SCHEMA.md 7.14。docs/design.md 4節）。ほかの行は空。"""
        return f"<div class='m'>{self.D.bun('kiroku-iken', midashi=S(x['iken']))}</div>" if x.get("iken") else ""

    def kisai_go(self, yomi):
        return kisai_go(self.D, yomi)

    def kakunin_go(self, q):
        return kakunin_go(self.D, q)

    def mokuteki_html(self, moku):
        """目的と手段（docs/design.md 4節）。相手が無ければ空。言葉は docs/design.md 3節から引く。"""
        if not moku:
            return ""
        D = self.D
        rows = []
        for a in moku:
            yaku = D.kotoba("つながりの記録 upper") if a["gawa"] == "upper" else D.kotoba("つながりの記録 lower")
            name = f"<a href='#{a['slug']}'>{E(a['name'])}</a>" if a["slug"] else E(a["name"])
            for r in a["rows"]:
                rows.append(f"<tr><td>{E(yaku)}：{name}</td><td>「{S(r['quote'])}」</td>"
                            f"<td>{self.link(r)}</td></tr>")
        return (f"<h2>{E(D.kotoba('つながりの記録 link が「目的と手段」'))}</h2>"
                f"<p class='m'>{E(D.bun('mokuteki-setsumei'))}</p><table><tr><th>{E(D.bun('mokuteki-aite'))}</th><th>{E(D.kotoba('つながりの記録 quote'))}</th>"
                f"<th>{E(D.kotoba('つながりの記録 source'))}</th></tr>{''.join(rows)}</table>")

    def ichiran_html(self, rows):
        """論点の一覧の表の行（HTML）。事項の表があるテーマは、計画の章立ての要素ごとにまとめ、種類を出す。"""
        T, D = self.t, self.D
        if not T.get("jiko"):
            return "".join(rows[s] for _, s, _, _ in T["topics"]), ""
        keikaku, matome = jiko_matome(self.inp, T)
        out = []
        D.dasanai("事項の表 matome")
        for youso, rs0 in matome:
            if keikaku is not None:
                mi = S(youso["name"]) if youso else E(D.bun("ronten-nashi", keikaku=keikaku))
                out.append(f"<tr><th colspan='4'>{mi}</th></tr>")
            for mt, rs in ([("", rs0)] if youso else nashi_wake(rs0, keikaku is None)):
                if mt:
                    bun, url = matome_bun(D, self.inp, T["matome"].get(mt))
                    link = f"　<a href='{E(url)}' target='_blank'>{E(D.bun('matome-moto-link'))}</a>" if url else ""
                    out.append(f"<tr><th colspan='4'>{E(mt)}</th></tr>"
                               f"<tr><td colspan='4' class='m'>{bun}{link}</td></tr>")
                elif keikaku is None:
                    out.append(f"<tr><th colspan='4'>{E(D.bun('ronten-matome-nashi'))}</th></tr>")
                for r in rs:
                    shu = E({"kadai": D.kotoba("事項の表 shurui が「kadai」"), "torikumi": D.kotoba("事項の表 shurui が「torikumi」"),
                             "atai": D.kotoba("事項の表 shurui が「atai」")}[r["shurui"]])
                    if r["aru"]:
                        out.append(rows[r["id"]].replace("</td>", f"</td><td>{shu}</td>", 1))
                    else:
                        out.append(f"<tr><td>{E(r['name'])}</td><td>{shu}</td><td colspan='2'>{E(D.bun('ronten-mada'))}</td></tr>")
        kazu = f"<p class='m'>{E(D.bun('ronten-kazu-setsumei'))}</p>"
        if keikaku is None:
            return "".join(out), f"<p class='m'>{E(D.bun('ronten-matome-jiko-setsumei'))}</p>" + kazu
        return "".join(out), f"<p class='m'>{E(D.bun('ronten-jiko-setsumei', keikaku=keikaku))}</p>" + kazu

    def render(self, today):
        T, qsrc = self.t, self.m["qsrc"]
        th = E(T["theme"])
        pages, rows, qmap, qsids, counts = [], {}, {}, {}, []
        for P, slug, short, setsumei in T["topics"]:
            h, nk, nt, qs = self.topic(P, slug, short, setsumei)
            pages.append(h)
            counts.append((P, nk, nt))
            kazu = ronten_kazu(self.D, self.ronten(P)["qs"])
            rows[slug] = (f"<tr><td><a href='#{slug}'>{E(P)}</a></td><td>{nk}件</td>"
                          f"<td>{E(kazu)}</td></tr>")
            for q, sids in qs:
                qmap.setdefault(q, []).append((P, slug))
                qsids.setdefault(q, set()).update(sids)
        # 題は、その質問が付いた論点の全部の段落で選ぶ（docs/design.md 4節。2026-11-28）
        qrows = "".join(f"<tr><td>{qhead(self.D, q, giin_of(self.inp, q), self.dai(q, qsids[q]))}</td><td>{'、'.join(f'<a href=#{s}>{E(p)}</a>' for p, s in ps)}</td>"
                        f"<td><a href='{E(keys.source_url(self.inp, q))}' target='_blank'>会議録</a></td></tr>"
                        for q, ps in sorted(qmap.items(), key=lambda kv: qdate(kv[0]), reverse=True))
        ichiran, ichiran_setsumei = self.ichiran_html(rows)
        shu_th = f"<th>{E(self.D.kotoba('事項の表 shurui'))}</th>" if T.get("jiko") else ""
        top = f"""<section id='top' class='page'>
<p class='lead'>{SITE} ＞ {th}</p>
<h1>{th}</h1>
<p class='lead'>{E(T['setsumei'])}について、町の資料と議会の会議録の記述を、論点ごとに整理しています。意見や評価は加えていません。</p>
<h2>論点ごとのページ</h2>{ichiran_setsumei}
<table><tr><th>論点</th>{shu_th}<th>町の資料・答弁の記述</th><th>議会での質問</th></tr>{ichiran}</table>
{"<p class='m'>準備中の論点：" + E('／'.join(T['junbi'])) + "　ほか</p>" if T['junbi'] else ""}
<h2>これまでの経過（新しい順）</h2>
<table><tr><th>時期</th><th>内容</th><th>もとの資料</th></tr>{self.katei_rows()}</table>
<h2>議会での質問から見る（{len(qmap)}件）</h2>
<p class='m'>一つの質問が、複数の論点にまたがることがあります。質問ごとに、関係する論点のページを示します。</p>
<table><tr><th>質問</th><th>関係する論点</th><th>全体</th></tr>{qrows}</table>
<p class='m'>{E(self.D.bun("keisai-yomi-theme")) if self.m.get("yomi") else "掲載しているのは、内容を確認できた質問です。このテーマに関する質問は、ほかにもあります。"}</p>
</section>"""
        page = f"""<!DOCTYPE html><html lang='ja'><head><meta charset='utf-8'><title>{th}｜{SITE}</title><style>
body{{font-family:sans-serif;max-width:920px;margin:1em auto;padding:0 1em;line-height:1.7;color:#222}}
h1{{font-size:1.3em;margin-bottom:.2em}} h2{{font-size:1.05em;border-top:2px solid #555;padding-top:.5em;margin-top:1.8em}} h3{{font-size:1em;margin:.2em 0}}
.lead,.m{{font-size:.88em;color:#555}} .now{{border-left:4px solid #2a6fb0;padding:.3em .7em;margin:.6em 0;background:#f4f8fc}}
table{{border-collapse:collapse;width:100%;font-size:.9em}} td,th{{border:1px solid #bbb;padding:.35em .5em;vertical-align:top;text-align:left}} th{{background:#eee}} .nw{{white-space:nowrap}}
.qa{{border:1px solid #bbb;border-radius:4px;padding:.5em .8em;margin:.7em 0}} .spk{{font-weight:bold;font-size:.9em;margin-top:.6em}} .para{{font-size:.92em;margin:.3em 0;padding-left:.6em;border-left:3px solid #ccc}}
.chu{{font-size:.88em;margin:.3em 0;padding:.3em .6em;border:1px dashed #888;background:#fffbe8}} .nav{{font-size:.85em;border:1px solid #ccc;padding:.4em .8em;margin:.6em 0}} .note{{font-size:.85em;background:#f6f6f6;border:1px solid #ccc;padding:.5em .8em;margin-top:2em}}
.page{{display:none}} .page.on{{display:block}}
.fuda{{display:inline-block;border:1px solid #2a6fb0;border-radius:3px;padding:0 .4em;margin-left:.5em;font-size:.85em}} .uchi{{list-style:none;padding-left:0;margin:.2em 0}} .uchi li{{margin:.1em 0}} .uchi .u-ko{{font-weight:bold}} .uchi .u-sageru{{padding-left:1.5em}} .uchi .iro{{background:#fff3c4}} details.uchi-z summary{{cursor:pointer;font-size:.88em;color:#2a6fb0}} details.uchi-z[open]+.mi{{display:none}}
</style></head><body>
{top}{''.join(pages)}
<div class='note'><b>このページについて</b><br>町と町議会が公開している資料（会議録、計画、当初予算の概要、広報ひの など）をもとに作成しています。掲載している文は資料からの引用で、要約や言い換えは行っていません。「作成者の注」とある所だけは、引用した文だけでは数の意味を読み違えるおそれがあるため、作成者が補った説明です。正確な内容は、もとの資料で確認してください。個人による試作であり、日野町および日野町議会の公式のものではありません。（{today.year}年{today.month}月{today.day}日作成）</div>
<script>
function show(){{var id=(location.hash||'#top').slice(1);var ps=document.querySelectorAll('.page');var hit=false;ps.forEach(function(p){{var on=p.id===id;p.classList.toggle('on',on);if(on)hit=true;}});if(!hit)document.getElementById('top').classList.add('on');window.scrollTo(0,0);}}
window.addEventListener('hashchange',show);show();
</script></body></html>"""
        return page, counts, len(qmap)


def build(inp, teigi, theme, kotoba, today):
    """検査を通ればページ（印を消した HTML）と件数を返す。当たれば Stop。"""
    model, problems, (res, pres) = collect(inp, teigi, theme)
    if problems:
        raise Stop(problems)
    page, counts, nq = Page(inp, teigi, model).render(today)
    problems = kotoba_problems(page, *kotoba)
    if problems:
        raise Stop(problems)
    return page.replace(A, "").replace(B, ""), dict(counts=counts, questions=nq, quotes=res, paras=pres)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1 or not re.fullmatch(r"[a-z0-9-]+", argv[0]):
        print("使い方：python3 -B tools/build_note.py <テーマ>", file=sys.stderr)
        return 2
    theme = argv[0]
    try:
        inp = inputs.Inputs()                                   # (d) lock と入力
        teigi = read_teigi(os.path.join(inputs.ROOT, "teigi", f"note-{theme}.tsv"), theme)
        jiko_ni_suru(inp, teigi, theme)
        page, info = build(inp, teigi, theme, read_kotoba(), datetime.date.today())
    except inputs.InputError as e:
        print(f"止めた：(d) lock と入力、または項目の表\n{e}", file=sys.stderr)
        return 1
    except Stop as e:
        print(f"止めた：{len(e.problems)} 件。ページは作っていない。", file=sys.stderr)
        for kind, msg in e.problems:
            print(f"  - {kind}：{msg}", file=sys.stderr)
        return 1
    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, f"{theme}.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(page)
    q, p = info["quotes"], info["paras"]
    print(f"{os.path.relpath(out, inputs.ROOT)}（{os.path.getsize(out)} バイト）")
    print(f"引用の照合：対象 {q.total}、合った {q.matched}、合わなかった {len(q.mismatched)}")
    print(f"段落の確認：対象 {p.total}、合った {p.matched}、合わなかった {len(p.mismatched)}")
    for P, nk, nt in info["counts"]:
        print(f"  {P}：記述 {nk} 件、議会での質問 {nt} 件")
    print(f"議会での質問から見る：{info['questions']} 件")
    return 0


if __name__ == "__main__":
    sys.exit(main())
