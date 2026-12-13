"""テーマの論点を、第6次日野町総合計画の分野と基本施策に置く読み取り（テーマを論点の中に解消する作り替えの段階1）の
材料と、テーマの論点と分野の対応の表（taio/ichi.tsv。SCHEMA.md 7.17）を作る。読み方の決まりは SKILL.md 4.12。

使い方：
  python3 -B tools/ichi.py --taba               材料を作り、束の並び（taio/yomi-ichi/taba.json）と材料の記録
                                                （taio/yomi-ichi/zairyo.tsv）を書く。taba.json があれば止まる
  python3 -B tools/ichi.py --naoshi <ID,ID,…> --riyu <理由>
                                                読み直しの束を、taba.json に足す（番号は最大の次。束の riyu に理由。材料の
                                                記録にも足す。SCHEMA.md 7.17）。決まり（SKILL.md 4.12）を改めて読み直す
                                                論点か、材料が変わった論点（検査の1の(2)で止まる論点）の全部
  python3 -B tools/ichi.py --shiji <フォルダ>    lock の版で材料を作り直し、taba.json と同じであることを確認してから、
                                                共通の材料、束ごとの材料、束と読み手ごとの読み手への指示の文を、フォルダに書く
  python3 -B tools/ichi.py                      読み取りの結果（taio/yomi-ichi/<読み手>-<束>.tsv）から taio/ichi.tsv を作る
  python3 -B tools/ichi.py --kensa              材料・読み取りの結果・表を検査する（違えば終了コード 1。書き換えない）

対象の論点は、事項の表（teigi/jiko.tsv）の、theme の列に4つのテーマのどれかがある行。材料は、入力の lock の版と、
このリポジトリの表から、毎回同じ決まりで作る（同じ表と入力なら、同じ字になる）。
"""
import argparse
import csv
import hashlib
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import inputs  # noqa: E402
import jiko  # noqa: E402
import keys  # noqa: E402

THEMES = ("hoiku", "kaigo", "kokyo", "chiiki")      # テーマの ID（SCHEMA.md 7.7）。事項の表の並びとは別に、材料はこの順で集める
DIR = os.path.join(inputs.ROOT, "taio", "yomi-ichi")
TABA_PATH = os.path.join(DIR, "taba.json")
ZAIRYO_PATH = os.path.join(DIR, "zairyo.tsv")
ZAIRYO_COLS = ["taba", "jiko", "sha256"]
PATH = os.path.join(inputs.ROOT, "taio", "ichi.tsv")
COLS = ["jiko", "oku", "yomi", "riyu", "chu"]
FILE_COLS = ["jiko", "oku", "mayoi", "riyu"]
YOMITE = ("a", "b")
ICCHI, IKKAI = "一致", "1回だけ"
TABA_KAZU = 8                    # 束の数（2026-11-29 の文案。423の論点で、1束は53か54）
BUNYA_MAX = 3                    # 1つの論点を置く分野の数の上限（SKILL.md 4.12 の P4）
BUNYA_SHISETSU = "㉜"             # この分野を含む論点は、上限を当てない（P5 の、複数の施設をまとめた論点。2026-11-30）
KIJUTSU_KAZU, KIJUTSU_NAGASA = 2, 80
SHITSUMON_MAX = 8                # 論点ごとに渡す質問項目の数の上限（越えた分は数だけ書く）
YOSAN_MAX = 6                    # 論点ごとに渡す予算の事業の数の上限（越えた分は数だけ書く）
RE_OKU = re.compile(r"([①-⑳㉑-㉟㊱-㊿])(\([0-9]+\))?")
RE_TABA_FILE = re.compile(r"([ab])-([0-9]+)\.tsv")
SHUTORI = re.compile(r"主な取組[:：]([^\n]*)")


class IchiError(ValueError):
    """材料、読み取りの結果、表が、決まりに合わない。"""


def sha256_of(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---- 対象の論点 ----

def taisho(rows):
    """事項の表の行 → 対象の論点（theme の列に4つのテーマのどれかがある行。表の順）。"""
    return [r for r in rows if any(t in THEMES for t in jiko.themes_of(r))]


def bunya_of_theme(kk):
    """分野のテーマの ID（b01）→ 分野の番号（①）。"""
    return {jiko.bunya_theme(x["no"]): x["no"] for h in kk["hashira"] for x in h["bunya"]}


# ---- 共通の材料 ----

def shutori(inp):
    """入力の sogo6.json の基本施策 → 字（「①(3)」）→ 主な取組の並び。"""
    import bunya as bu
    out = {}
    for t in inp.plan(bu.PLAN)["tabs"]:
        if t["id"] != bu.TAB_BUNYA:
            continue
        for b in t["blocks"]:
            if b.get("type") != "programs":
                continue
            for g in b["groups"]:
                for i in g["subgroups"][0]["items"]:
                    m = SHUTORI.search(i.get("desc", ""))
                    out[g["no"] + i["no"]] = [x.strip() for x in m.group(1).split("／")] if m else []
    return out


def kyotsu(inp, kk=None):
    """共通の材料の字（SKILL.md 4.12）。分野と基本施策と主な取組、分野ごとの関連する個別計画、テーマの定義の施策の行。"""
    import bunya as bu
    import kisai as ks
    import ronten
    import sogo_kanren as sk
    kk = bu.keikaku(inp) if kk is None else kk
    tori = shutori(inp)
    kanren = sk.matome(inp, ks.bunsho_rows())
    L = ["# 共通の材料：第6次日野町総合計画の分野と基本施策", ""]
    L.append("置く先の字は、分野の番号と基本施策の番号（例「①(3)」）か、分野の番号だけ（例「①」）。")
    L.append("")
    for h in kk["hashira"]:
        for x in h["bunya"]:
            L.append(f"## {x['no']} {x['name']}")
            ka = kanren.get(x["no"], {}).get("kanren")
            if ka:
                L.append("- 関連する個別計画：" + "／".join(k["namae"] for k in ka["keikaku"]))
            for no, name in x["shisaku"]:
                t = tori.get(x["no"] + no, [])
                L.append(f"- {x['no']}{no} {name}" + (f"（主な取組：{'／'.join(t)}）" if t else ""))
            L.append("")
    bkey = bunya_key(inp)
    L.append("## テーマの定義が挙げている分野と基本施策（テーマとしての参考。論点ごとの置く先は決めない）")
    for th in THEMES:
        ks_ = []
        for r in ronten.themes(inp, th):
            if r["kind"] != "施策":
                continue
            ks_.append(shisaku_ji(inp, r["value"], bkey))
        L.append(f"- {theme_mei(th)}：" + "、".join(ks_))
    L.append("")
    return "\n".join(L)


def bunya_key(inp):
    """入力の sogo6.json の、柱と政策の表（tab kousou）の分野の key → 分野の (番号, 名前)。"""
    import bunya as bu
    out = {}
    for t in inp.plan(bu.PLAN)["tabs"]:
        if t["id"] != bu.TAB_HASHIRA:
            continue
        for b in t["blocks"]:
            if b.get("type") != "programs":
                continue
            for g in b["groups"]:
                for sg in g.get("subgroups", []):
                    for i in sg["items"]:
                        if i.get("key"):
                            out[i["key"]] = (i["no"], i["name"])
    return out


def shisaku_ji(inp, v, bkey):
    """テーマの定義の施策の行の value（node:sogo6/<key>）→ 字（「①(3) 名前」か、分野の「① 名前」）。当たらなければ IchiError。"""
    k = v.split("/", 1)[1] if v.startswith("node:sogo6/") else None
    hit = jiko.sogo6_tori(inp, k) if k else None
    if hit:
        return f"{hit[0]} {hit[1]}"
    if k in bkey:
        return f"{bkey[k][0]} {bkey[k][1]}（分野）"
    raise IchiError(f"テーマの定義の施策の行 {v} が、入力の総合計画の分野か基本施策に無い")


def theme_mei(th):
    """テーマの ID → テーマの名前（論点の仮の表のテーマの行の name）。"""
    import build_note as bn
    return bn.read_teigi(os.path.join(inputs.ROOT, "teigi", f"note-{th}.tsv"), th)["theme"]


# ---- 論点ごとの材料 ----

def _ji(s, n):
    s = re.sub(r"\s+", " ", s or "").strip()
    return s if len(s) <= n else s[:n] + "…"


def atsumeru(inp, rows=None):
    """対象の論点の ID → 材料の中身（dict）。4つのテーマごとに、試作のページと同じ集め方（tools/build_note.py の
    jiko_ni_suru と collect）で、町の資料の記述、質問、予算の事業を集める。2つのテーマに共通の論点は、両方の分を合わせる。"""
    import bunya as bu
    import build_note as bn
    import ronten
    import shitsugi as st
    import yosan as ys
    rows = jiko.read() if rows is None else rows
    kk = bu.keikaku(inp)
    b2no = bunya_of_theme(kk)
    tk = ronten.taikei(inp)
    jbunya = {d["id"]: d["bunya"] for d in ys.jisshi_jigyo(inp)}
    out = {}
    for r in taisho(rows):
        bunya = [b2no[t] for t in jiko.themes_of(r) if jiko.is_bunya(t)]
        out[r["id"]] = dict(id=r["id"], name=r["name"], shurui=jiko.SHURUI[r["shurui"]],
                            betsumei=[x for x in r["betsumei"].split(";") if x], setsumei="",
                            themes=[t for t in jiko.themes_of(r) if t in THEMES], matome={},
                            taikei=tk[r["taikei"]]["name"] if r["taikei"] != "nashi" else "",
                            bunya=bunya, kihon=jiko.kihon_of(r), kijutsu=[], shitsumon=[], yosan=[])
    for th in THEMES:
        teigi = bn.read_teigi(os.path.join(inputs.ROOT, "teigi", f"note-{th}.tsv"), th)
        setsumei = {k: se for _, k, _, se in teigi["topics"]}
        bn.jiko_ni_suru(inp, teigi, th, rows)
        model, _, _ = bn.collect(inp, teigi, th)
        for r in teigi["jiko"]:
            x = out[r["id"]]
            if setsumei.get(r["id"]) and setsumei[r["id"]] != r["name"]:
                x["setsumei"] = setsumei[r["id"]]
            if r["matome"]:
                x["matome"][th] = r["matome"]
            P = r["name"]
            kij = [(k["source"], k["quote"]) for k in model["ko"] if k["point"] == P]
            # 書き写しの段落の記述は、材料に入れない（比較のための作業用の形でも。SCHEMA.md 7.13 の「書き写しの段落の記述を
            # 出すまでの扱い」。2026-12-13）
            kij += [(k["source"], k.get("quote", "")) for k in model["kisai"] if k["point"] == P and not k.get("kaki")]
            for src, q in kij:
                if q and (src, q) not in x["kijutsu"]:
                    x["kijutsu"].append((src, q))
            qs = {}
            for k in model["yomi"] + model["ta"]:
                if k["point"] != P:
                    continue
                d = qs.setdefault(k["question"], dict(paras=set(), n=set()))
                d["paras"].update(keys.paras_of(k["hani"]))
                if k.get("n"):
                    d["n"].add(k["n"])
            for q, d in qs.items():
                hi = keys.ymd(bn.qdate(q))
                if q.startswith("sq:"):
                    dais = [st.dai(inp, q, n) for n in sorted(d["n"])] or [bn.qhead_parts(model["qsrc"].get(q, ""))[1]]
                else:
                    gyo = bn.dai_gyo(inp, q, d["paras"])
                    dais = [f"「{g['title']}」" for g in gyo] or [bn.qhead_parts(model["qsrc"].get(q, ""))[1]]
                for dai in dais:
                    s = (bn.qdate(q), hi, "議案への質疑" if q.startswith("sq:") else "一般質問", dai)
                    if s not in x["shitsumon"]:
                        x["shitsumon"].append(s)
            for y in (teigi.get("yosan") or {}).get(P, []):
                s = (y["name"], jbunya.get(y["id"], ""))
                if s not in x["yosan"]:
                    x["yosan"].append(s)
    return out


def ronten_ji(inp, x, theme_names):
    """論点1つの材料の字。"""
    L = [f"## {x['id']} {x['name']}", f"- 種類：{x['shurui']}"]
    if x["betsumei"]:
        L.append("- 別名：" + "；".join(x["betsumei"]))
    if x["setsumei"]:
        L.append(f"- 説明：{x['setsumei']}")
    for th in x["themes"]:
        g = x["matome"].get(th)
        L.append(f"- テーマ：{theme_names[th]}" + (f"（関連する論点のグループ：{g}）" if g else ""))
    if x["taikei"]:
        L.append(f"- 計画の章立ての見出し：{x['taikei']}")
    if x["bunya"]:
        L.append("- 事項の表で付いている分野（参考）：" + "、".join(x["kihon"] or x["bunya"]))
    if x["kijutsu"]:
        L.append("- 町の資料の記述：")
        for src, q in x["kijutsu"][:KIJUTSU_KAZU]:
            try:
                mei = keys.source_name(inp, src.split("「")[0])
            except keys.KeyFormError:
                mei = src
            L.append(f"  - 「{_ji(q, KIJUTSU_NAGASA)}」（{mei}）")
    else:
        L.append("- 町の資料の記述：無い")
    sh = sorted(x["shitsumon"])
    if sh:
        L.append(f"- 取り上げた質問項目（{len(sh)}）：")
        for _, hi, shu, dai in sh[:SHITSUMON_MAX]:
            L.append(f"  - {hi}　{shu}　{dai}")
        if len(sh) > SHITSUMON_MAX:
            L.append(f"  - ほか {len(sh) - SHITSUMON_MAX}")
    else:
        L.append("- 取り上げた質問項目：無い")
    if x["yosan"]:
        L.append(f"- 予算の事業（参考。{len(x['yosan'])}）：")
        for name, bu_ in x["yosan"][:YOSAN_MAX]:
            L.append(f"  - {name}" + (f"（実施計画の事業。分野{bu_}）" if bu_ else ""))
        if len(x["yosan"]) > YOSAN_MAX:
            L.append(f"  - ほか {len(x['yosan']) - YOSAN_MAX}")
    return "\n".join(L) + "\n"


def zairyo(inp, rows=None):
    """→ (共通の材料の字, 論点の ID → 論点の材料の字, 対象の論点の ID の並び（表の順）)。"""
    rows = jiko.read() if rows is None else rows
    names = {th: theme_mei(th) for th in THEMES}
    xs = atsumeru(inp, rows)
    ids = [r["id"] for r in taisho(rows)]
    return kyotsu(inp), {i: ronten_ji(inp, xs[i], names) for i in ids}, ids


def wakeru(ids, n=TABA_KAZU):
    """論点の ID の並びを、表の順のまま、n の束に分ける（数の差は1まで）。"""
    q, r = divmod(len(ids), n)
    out, i = [], 0
    for k in range(n):
        m = q + (1 if k < r else 0)
        out.append(ids[i:i + m])
        i += m
    return out


def taba_ji(texts, jikos):
    return "".join(texts[j] + "\n" for j in jikos)


def lock_ban(inp):
    with open(os.path.join(inputs.ROOT, "inputs.lock.json"), encoding="utf-8") as f:
        lock = json.load(f)
    return {k: v["sha"][:7] for k, v in lock.items()}


# ---- 束の並びと材料の記録 ----

def read_taba(path=TABA_PATH):
    if not os.path.exists(path):
        raise IchiError(f"ファイルが無い（{os.path.relpath(path, inputs.ROOT)}）")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def read_zairyo(path=ZAIRYO_PATH):
    if not os.path.exists(path):
        raise IchiError(f"ファイルが無い（{os.path.relpath(path, inputs.ROOT)}）")
    with open(path, encoding="utf-8") as f:
        return inputs.read_tsv(f.read(), os.path.relpath(path, inputs.ROOT), ZAIRYO_COLS)


def tsukau(taba):
    """論点の ID → 使う読み取りの束の番号（同じ論点を後の束で読み直したときは、番号の大きい束）。"""
    out = {}
    for t in taba["taba"]:
        for j in t["jiko"]:
            out[j] = max(out.get(j, 0), t["n"])
    return out


def kawatta(taba, zrows, texts):
    """使う読み取りの材料の記録の sha256 が、作り直した材料と違う論点（検査の1の(2)で止まる論点）の ID の並び。"""
    use = tsukau(taba)
    out = []
    for r in zrows:
        j = r["jiko"]
        if j in texts and use.get(j) == int(r["taba"]) and sha256_of(texts[j]) != r["sha256"] and j not in out:
            out.append(j)
    return sorted(out)


def check_zairyo(taba, zrows, kyo, texts, ids, yurusu=()):
    """材料の検査（SCHEMA.md 7.17 の検査の1）→ 問題の並び。yurusu は、材料が変わった論点を読み直しの束にするとき
    （--naoshi）の、読み直す論点の ID。その論点の(2)の違いと、その論点を含む束の材料の字の違いを数えない。対象に新しく入った
    論点（どの束にも無い論点。2026-12-13）を yurusu に入れると、(5)の漏れにも数えない。"""
    bad = []
    kumi = {(str(t["n"]), j) for t in taba["taba"] for j in t["jiko"]}
    rec = {}
    for i, r in enumerate(zrows, 2):
        k = (r["taba"], r["jiko"])
        if k in rec:
            bad.append(f"zairyo.tsv {i} 行目：束と論点の組が2行ある（{k[0]} {k[1]}）")
        if not re.fullmatch(r"[0-9a-f]{64}", r["sha256"]):
            bad.append(f"zairyo.tsv {i} 行目：sha256 の形が違う")
        rec[k] = r
    bad += [f"zairyo.tsv に、束 {n} の論点 {j} の行が無い" for n, j in sorted(kumi - set(rec))]
    bad += [f"zairyo.tsv の束 {n} の論点 {j} が、taba.json に無い" for n, j in sorted(set(rec) - kumi)]
    use = tsukau(taba)
    riyu = {t["n"]: t.get("riyu", "") for t in taba["taba"]}    # 決まりを改めて読み直した束（SCHEMA.md 7.17。2026-11-30）
    for (n, j), r in sorted(rec.items()):
        if (n, j) not in kumi:
            continue
        t = texts.get(j)
        if t is None:
            bad.append(f"束 {n} の論点 {j}：いまの対象の論点に無い")
            continue
        same = sha256_of(t) == r["sha256"]
        if use[j] == int(n):
            if not same and j not in yurusu:
                bad.append(f"束 {n} の論点 {j}：読み手に渡した材料が、lock の版で作り直した材料と違う（読み直しが要る）")
        elif same and not riyu.get(use[j]):
            bad.append(f"束 {n} の論点 {j}：後の束 {use[j]} で読み直したが、材料は作り直した材料と同じ（同じ材料を2回読ませた）")
    if taba.get("kyotsu") != sha256_of(kyo):
        bad.append("共通の材料が、lock の版で作り直した共通の材料と違う（読み直しが要る）")
    aru = set(use)
    bad += [f"対象の論点 {j} が、taba.json に無い" for j in ids if j not in aru and j not in yurusu]
    bad += [f"taba.json の論点 {j} が、いまの対象の論点に無い" for j in sorted(aru - set(ids))]
    for t in taba["taba"]:
        s = sha256_of(taba_ji(texts, t["jiko"])) if all(j in texts for j in t["jiko"]) else None
        if any(j in yurusu for j in t["jiko"]):
            continue
        if use and all(use[j] == t["n"] for j in t["jiko"]) and s != t.get("sha256"):
            bad.append(f"束 {t['n']}：束の材料の字の sha256 が、作り直した束の材料と違う")
    return bad


def taba_tsukuru(kyo, texts, ids, ban):
    """→ (taba.json の中身, zairyo.tsv の行)。最初の束の並び（束 1〜TABA_KAZU）。"""
    ts = []
    for k, js in enumerate(wakeru(ids), 1):
        ts.append(dict(n=k, jiko=js, sha256=sha256_of(taba_ji(texts, js))))
    taba = dict(kyotsu=sha256_of(kyo), ban=ban, taba=ts)
    zrows = [dict(taba=str(t["n"]), jiko=j, sha256=sha256_of(texts[j])) for t in ts for j in t["jiko"]]
    return taba, zrows


def write_tsv(path, cols, rows):
    buf = io.StringIO()
    w = csv.writer(buf, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, escapechar=None)
    w.writerow(cols)
    for r in rows:
        w.writerow([r[c] for c in cols])
    with open(path, "w", encoding="utf-8") as f:
        f.write(buf.getvalue())


def naoshi_tasu(taba, zrows, texts, jikos, riyu):
    """読み直しの束を足す（SCHEMA.md 7.17。2026-11-30）。→ (taba.json の中身, zairyo.tsv の行)。読み直す論点に、材料が
    変わった論点（kawatta）があれば、材料が変わった論点の全部で、ほかの論点をまぜない。その論点の作り直した材料は、
    前のどの束の材料の記録とも違うこと。材料が変わった論点が無ければ、決まりを改めて読み直す束。前の束の行は書き換えない。"""
    if not riyu:
        raise IchiError("--riyu が空")
    aru = {j for t in taba["taba"] for j in t["jiko"]}
    shinki = {j for j in jikos if j not in aru and j in texts}    # 対象に新しく入った論点（SCHEMA.md 7.17。2026-12-13）
    nai = [j for j in jikos if j not in texts]
    if nai or not jikos or len(set(jikos)) != len(jikos):
        raise IchiError(f"読み直す論点が、対象に無いか、重なっている：{nai or jikos}")
    kw = kawatta(taba, zrows, texts)
    if set(jikos) & set(kw):
        if set(jikos) - shinki != set(kw):
            raise IchiError("材料が変わった論点を読み直すときは、材料が変わった論点の全部を入れ、ほかの論点をまぜない"
                            f"（材料が変わった論点：{','.join(kw)}。読み直す論点：{','.join(jikos)}）")
        mae = [f"{r['jiko']}（束 {r['taba']}）" for r in zrows if r["jiko"] in kw and r["sha256"] == sha256_of(texts[r["jiko"]])]
        if mae:
            raise IchiError("作り直した材料が、前の束の材料の記録と同じ（その束の読み取りが使えるかを先に決める）：" + "、".join(mae))
    n = max(t["n"] for t in taba["taba"]) + 1
    taba = dict(taba, taba=taba["taba"] + [dict(n=n, jiko=list(jikos), sha256=sha256_of(taba_ji(texts, jikos)), riyu=riyu)])
    zrows = list(zrows) + [dict(taba=str(n), jiko=j, sha256=sha256_of(texts[j])) for j in jikos]
    return taba, zrows


def write_taba(taba):
    with open(TABA_PATH, "w", encoding="utf-8") as f:
        json.dump(taba, f, ensure_ascii=False, indent=1)
        f.write("\n")


# ---- 読み手への指示の文 ----

SHIJI = """読み手への指示：テーマの論点を、第6次日野町総合計画の分野と基本施策に置く（束 {n}、読み手 {w}）

あなたは、滋賀県日野町の論点ノートの、4つのテーマ（幼保、高齢者福祉・介護、公共施設の再編、地域のあり方・自治会活動）の論点を読み、第6次日野町総合計画の基本計画の、どの分野の、どの基本施策に置くかを決める読み手です。もう1人の読み手が、同じ論点を別に読みます。互いの結果は見ません。要約、評価、推測は書きません。やりとりと報告は日本語で書きます。

この文の束の番号は {n}、読み手の名前は {w} です。この文だけで作業できるように書いています。

## 読むもの（全部読む）

1. 読み方の決まり：/home/claude/hino-context/SKILL.md の「### 4.12」の節（テーマの論点を、総合計画の分野と基本施策に置くときの決まり）。P1〜P11 に従う。4.12 のほかの節は使わない。
2. 共通の材料：{kyotsu}（分野34と基本施策の番号と名前、主な取組、関連する個別計画、テーマの定義が挙げている基本施策）。置く先の字は、この材料の番号の字だけを使う。
3. この束の論点の材料：{taba}（論点 {kazu}。論点ごとに、ID、名前、種類、別名、説明、テーマと関連する論点のグループ、計画の章立ての見出し、事項の表で付いている分野、町の資料の記述の頭、取り上げた質問項目、予算の事業）。ファイルは変えない。

材料だけで決まらないときは、材料にある質問項目や資料の名前から、/tmp/inputs/ の下の入力（会議録の索引、計画の JSON、町の資料の文字）を開いて読んでよい。ただし、第6次日野町総合計画後期基本計画（素案）（jigyo-sogo6koki-keikakuan-202611）は、置く先の根拠に使わない（SKILL.md 4.12 の P12）。

## 開かないもの

- もう1人の読み手の一時フォルダ（{dir}/tmp-{o}/）と、もう1人の読み手の書き出すファイル（{out}/{o}-{n}.tsv）。一覧も出さない。
- /home/claude/hino-context/taio/ の下の全部（ichi.tsv を含む）。{out}/ の下は、自分の書き出すファイル（{out}/{w}-{n}.tsv）のほかは開かず、一覧も出さない。
- {dir}/ の下の、この文のほかの読み手への指示の文と、ほかの束の論点の材料。/home/claude/an/ の下の全部。
- リポジトリ（/home/claude/hino-context と /tmp/inputs/ の下）は、上の「読むもの」のほかは開かず、書き出すファイルのほかは変えない。

## 書き出すもの（タブ区切り。1行めは列の名前）

保存先は {out}/{w}-{n}.tsv の1つだけ（ほかのファイルを、このフォルダに置かない）。作業用の一時ファイル（下書き、スクリプトなど）は {dir}/tmp-{w}/ に置き、ほかの場所には置かない。

1. {out}/{w}-{n}.tsv：列 jiko、oku、mayoi、riyu
   - jiko は論点の ID（材料の見出しの ID の字のまま）。
   - oku は置く先（「①(3)」か、分野だけの「①」。共通の材料の番号の字のまま。半角の括弧と数字）。1つの論点を2つ以上の分野に置くときは、分野ごとに1行（多くて3行。P5 の、複数の施設をまとめた論点は、使われる分野の全部と㉜の行）。同じ分野に2行書かない。
   - 置かない論点は、oku を空にした1行だけを書き、riyu に置かない理由を書く。
   - mayoi は、決まりを当てはめても決まらなかった行に 1、ほかは空。riyu は、mayoi が 1 の行に、何と何で迷ったかを書く（oku が空の行は、置かない理由）。ほかの行の riyu は空。
   - 束の論点の全部に、1行以上を書く。束に無い論点は書かない。文の中にタブと改行を入れない。

## 終わったら

書き出したファイルの行の数と、論点の数（{kazu} と同じか）、置かない論点の数、mayoi が 1 の行の数を報告する。作業に使ったトークンのおよその量も書く。
"""


def shiji_kaku(d, kyo, texts, taba):
    """フォルダ d に、共通の材料、束ごとの材料、束と読み手ごとの読み手への指示の文と、読み手ごとの一時フォルダを作る。読み手の
    書き出す先は taio/yomi-ichi/<読み手>-<束>.tsv（SCHEMA.md 7.17）。→ 書いたファイルの並び。"""
    os.makedirs(os.path.join(d, "zairyo"), exist_ok=True)
    for w in YOMITE:
        os.makedirs(os.path.join(d, f"tmp-{w}"), exist_ok=True)
    out = []
    kp = os.path.join(d, "zairyo", "kyotsu.md")
    with open(kp, "w", encoding="utf-8") as f:
        f.write(kyo)
    out.append(kp)
    for t in taba["taba"]:
        tp = os.path.join(d, "zairyo", f"taba-{t['n']}.md")
        with open(tp, "w", encoding="utf-8") as f:
            f.write(f"# 束 {t['n']} の論点の材料（{len(t['jiko'])}）\n\n" + taba_ji(texts, t["jiko"]))
        out.append(tp)
        for w in YOMITE:
            sp = os.path.join(d, f"shiji-{t['n']}-{w}.md")
            o = YOMITE[1 - YOMITE.index(w)]
            with open(sp, "w", encoding="utf-8") as f:
                f.write(SHIJI.format(n=t["n"], w=w, o=o, dir=d, out=DIR, kyotsu=kp, taba=tp, kazu=len(t["jiko"])))
            out.append(sp)
    return out


# ---- 読み取りの結果と表 ----

def read_yomi(d=DIR):
    """→ (読み手, 束の番号) → 行の並び。"""
    out = {}
    if not os.path.isdir(d):
        return out
    for fn in sorted(os.listdir(d)):
        m = RE_TABA_FILE.fullmatch(fn)
        if not m:
            continue
        with open(os.path.join(d, fn), encoding="utf-8") as f:
            out[(m.group(1), int(m.group(2)))] = inputs.read_tsv(f.read(), f"taio/yomi-ichi/{fn}", FILE_COLS)
    return out


def oku_bunya(oku):
    """置く先の字 → 分野の番号。形が違えば None。"""
    m = RE_OKU.fullmatch(oku)
    return m.group(1) if m else None


def check_yomi(taba, yomi, bunya_nos, kihon_names):
    """読み取りの結果の検査（SCHEMA.md 7.17 の検査の2）→ 問題の並び。"""
    bad = []
    for t in taba["taba"]:
        for w in YOMITE:
            rs = yomi.get((w, t["n"]))
            if rs is None:
                bad.append(f"読み手 {w} の束 {t['n']} の結果が無い")
                continue
            js = set(t["jiko"])
            by = {}
            for i, r in enumerate(rs, 2):
                where = f"{w}-{t['n']}.tsv {i} 行目"
                if r["jiko"] not in js:
                    bad.append(f"{where}：束に無い論点（{r['jiko']}）")
                    continue
                by.setdefault(r["jiko"], []).append(r)
                if r["oku"]:
                    b = oku_bunya(r["oku"])
                    if b is None or b not in bunya_nos or (r["oku"] != b and r["oku"] not in kihon_names):
                        bad.append(f"{where}：置く先が、入力の分野か基本施策に無い（{r['oku']}）")
                elif not r["riyu"]:
                    bad.append(f"{where}：置かない行に理由が無い（{r['jiko']}）")
                if r["mayoi"] not in ("", "1"):
                    bad.append(f"{where}：mayoi が 1 か空でない")
                if r["mayoi"] == "1" and not r["riyu"]:
                    bad.append(f"{where}：迷いの印の行に理由が無い")
            for j in t["jiko"]:
                rs_ = by.get(j)
                if not rs_:
                    bad.append(f"読み手 {w} の束 {t['n']}：論点 {j} の行が無い")
                    continue
                okus = [r["oku"] for r in rs_]
                if "" in okus and len(okus) > 1:
                    bad.append(f"読み手 {w} の束 {t['n']}：論点 {j} に、置かない行と置く行が両方ある")
                bs = [oku_bunya(o) for o in okus if o]
                if len(bs) != len(set(bs)):
                    bad.append(f"読み手 {w} の束 {t['n']}：論点 {j} に、同じ分野が2回ある")
                if len(set(bs)) > BUNYA_MAX and BUNYA_SHISETSU not in bs:
                    bad.append(f"読み手 {w} の束 {t['n']}：論点 {j} の分野が {BUNYA_MAX} を超える（{BUNYA_SHISETSU}を含まない）")
    return bad


def oku_jun(oku, bjun):
    if not oku:
        return (1, 0, 0)
    b = oku_bunya(oku)
    m = RE_OKU.fullmatch(oku)
    return (0, bjun.get(b, 99), int(m.group(2)[1:-1]) if m.group(2) else 0)


def make_rows(taba, yomi, ids, bjun):
    """読み取りの結果 → 表の行（SCHEMA.md 7.17）。ids は対象の論点の ID の並び（表の順）。"""
    use = tsukau(taba)
    out = []
    for j in ids:
        if j not in use:
            continue
        n = use[j]
        per = {w: [r for r in yomi.get((w, n), []) if r["jiko"] == j] for w in YOMITE}
        okus = {}
        for w in YOMITE:
            for r in per[w]:
                okus.setdefault(r["oku"], {})[w] = r
        gyo = []
        for oku, d in okus.items():
            ws = [w for w in YOMITE if w in d]
            mayoi = [w for w in ws if d[w]["mayoi"] == "1"]
            chu = []
            if len(ws) == 1:
                chu.append(ws[0])
            if mayoi:
                chu.append("迷い：" + ",".join(mayoi))
            riyu = "／".join(f"{w}：{d[w]['riyu']}" for w in ws) if not oku else ""
            gyo.append(dict(jiko=j, oku=oku, yomi=ICCHI if len(ws) == 2 else IKKAI, riyu=riyu, chu="；".join(chu)))
        gyo.sort(key=lambda g: (g["yomi"] != ICCHI, oku_jun(g["oku"], bjun)))
        out += gyo
    return out


def read(path=PATH):
    with open(path, encoding="utf-8") as f:
        return inputs.read_tsv(f.read(), os.path.relpath(path, inputs.ROOT), COLS)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--taba", action="store_true")
    g.add_argument("--shiji")
    g.add_argument("--kensa", action="store_true")
    g.add_argument("--naoshi")
    ap.add_argument("--riyu", default="")
    a = ap.parse_args(argv)
    import bunya as bu
    try:
        inp = inputs.Inputs()
        rows = jiko.read()
        kyo, texts, ids = zairyo(inp, rows)
        if a.taba:
            if os.path.exists(TABA_PATH):
                raise IchiError("taio/yomi-ichi/taba.json がある（読み直しの束の足し方は、まだ決めていない）")
            taba, zrows = taba_tsukuru(kyo, texts, ids, lock_ban(inp))
            os.makedirs(DIR, exist_ok=True)
            write_taba(taba)
            write_tsv(ZAIRYO_PATH, ZAIRYO_COLS, zrows)
            for t in taba["taba"]:
                print(f"束 {t['n']}：論点 {len(t['jiko'])}、材料 {len(taba_ji(texts, t['jiko']))} 字")
            print(f"共通の材料 {len(kyo)} 字。論点 {len(ids)}。taio/yomi-ichi/taba.json と zairyo.tsv を書いた")
            return 0
        taba = read_taba()
        jikos = [x for x in a.naoshi.split(",") if x] if a.naoshi is not None else []
        aru = {j for t in taba["taba"] for j in t["jiko"]}
        yurusu = set(jikos) & (set(kawatta(taba, read_zairyo(), texts)) | (set(ids) - aru))   # 材料が変わった論点と、対象に新しく入った論点（SCHEMA.md 7.17）
        bad = check_zairyo(taba, read_zairyo(), kyo, texts, ids, yurusu)
        if bad:
            raise IchiError(f"材料：{len(bad)} 件\n" + "\n".join(f"  - {m}" for m in bad))
        if a.naoshi is not None:
            taba, zrows = naoshi_tasu(taba, read_zairyo(), texts, jikos, a.riyu)
            bad = check_zairyo(taba, zrows, kyo, texts, ids)
            if bad:
                raise IchiError(f"束を足したあとの材料：{len(bad)} 件（書いていない）\n" + "\n".join(f"  - {m}" for m in bad))
            write_taba(taba)
            write_tsv(ZAIRYO_PATH, ZAIRYO_COLS, zrows)
            print(f"束 {taba['taba'][-1]['n']}（論点 {len(jikos)}）を、taio/yomi-ichi/taba.json と zairyo.tsv に足した")
            return 0
        if a.shiji:
            fs = shiji_kaku(os.path.abspath(a.shiji), kyo, texts, taba)
            print(f"{len(fs)} のファイルを書いた（{os.path.abspath(a.shiji)}）")
            return 0
        kk = bu.keikaku(inp)
        bjun = bu.bunya_jun(kk)
        kihon_names = jiko.kihon_names_of(inp)
        yomi = read_yomi()
        bad = check_yomi(taba, yomi, set(bjun), kihon_names)
        if bad:
            raise IchiError(f"読み取りの結果：{len(bad)} 件\n" + "\n".join(f"  - {m}" for m in bad))
        new = make_rows(taba, yomi, ids, bjun)
        if a.kensa:
            if not os.path.exists(PATH):
                raise IchiError("taio/ichi.tsv が無い")
            old = read()
            if old != new:
                raise IchiError(f"作り直した行（{len(new)}）が taio/ichi.tsv（{len(old)}）と違う")
            aru = set(ids)
            bad = [f"taio/ichi.tsv の論点 {r['jiko']} が、対象の論点に無い" for r in old if r["jiko"] not in aru]
            if bad:
                raise IchiError("\n".join(bad))
            n1 = sum(r["yomi"] == ICCHI for r in new)
            print(f"テーマの論点と分野の対応の表：問題なし（{len(new)} 行。一致 {n1}、1回だけ {len(new) - n1}）")
            return 0
        write_tsv(PATH, COLS, new)
        print(f"taio/ichi.tsv を書いた（{len(new)} 行）")
        return 0
    except (IchiError, inputs.InputError) as e:
        print(f"止めた：{e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
