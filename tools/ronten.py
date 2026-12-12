"""hino-ronten の題材の定義と、確定した記録の読み込み（SCHEMA.md §1）。

lock の SHA の hino-ronten から読む。records の表は、status が confirmed の行だけを返す。
計画の章立ての表は、入力の表に、このリポジトリの表（teigi/taikei.tsv）を合わせて返す（SCHEMA.md 7.9。2026-11-30）。
"""
import csv
import os

import inputs

THEMES = "ref/themes.tsv"
LINEAGE = "ref/lineage.tsv"
KOTOGARA = "records/kotogara.tsv"
KISAI = "records/kisai.tsv"
KATEI = "records/katei.tsv"
TAIO = "records/taio.tsv"
CONFIRMED = "confirmed"


def themes(inp, theme):
    """題材の定義の、その題材の行（themes.tsv には status の列が無い。依頼者が決めた行だけが入っている）。"""
    return [r for r in inp.ronten_tsv(THEMES) if r["theme"] == theme]


def lineage_plans(inp, series):
    """系列の表（ref/lineage.tsv）のうち、series が series のどれかの行の plan（空の行は除く）の集まり（SCHEMA.md §1）。"""
    return {r["plan"] for r in inp.ronten_tsv(LINEAGE) if r["series"] in series and r["plan"]}


def _confirmed(inp, path):
    return [r for r in inp.ronten_tsv(path) if r["status"] == CONFIRMED]


def kotogara(inp, points):
    """事柄の記録のうち、point が points のどれかの行。"""
    return [r for r in _confirmed(inp, KOTOGARA) if r["point"] in points]


def kisai(inp):
    """構造にしていない記載（records/kisai.tsv）のうち、確定済みの行（入力の順。SCHEMA.md 7.14）。"""
    return _confirmed(inp, KISAI)


# 過程の記録のうち、ページと MCP の応答の検査で止まるため、出さない行（SCHEMA.md §1。2026-11-27 の指示）。
# (題材, step) → 理由。理由は、行がその条件に当たることを katei_dasanai で確認する（当たらなくなったら止まる）。
KARA_NASHI = "from が空"
GIAN = "sources に議案の ID（gi:）がある"
KATEI_DASANAI = {("kaigo", "2"): KARA_NASHI, ("kaigo", "4"): KARA_NASHI, ("kaigo", "5"): KARA_NASHI,
                 ("kaigo", "6"): KARA_NASHI, ("kaigo", "8"): GIAN, ("kaigo", "9"): KARA_NASHI,
                 ("kaigo", "12"): KARA_NASHI, ("chiiki", "6"): GIAN, ("chiiki", "8"): KARA_NASHI,
                 ("chiiki", "10"): GIAN}


def _ataru(r, riyu):
    if riyu == KARA_NASHI:
        return not r["from"].strip()
    if riyu == GIAN:
        return any(s.strip().startswith("gi:") for s in r["sources"].split(","))
    return False


def katei_dasanai(inp, theme):
    """出さない過程の記録の行と理由の並び → ([(行, 理由)], 問題の並び)。
    KATEI_DASANAI にある行が無いか、理由の条件に当たらなければ、問題として返す（ページと応答を作らずに止まる）。"""
    rows = {(r["theme"], r["step"]): r for r in _confirmed(inp, KATEI)}
    out, problems = [], []
    for (th, step), riyu in KATEI_DASANAI.items():
        if th != theme:
            continue
        r = rows.get((th, step))
        if r is None or not _ataru(r, riyu):
            problems.append(f"過程の記録 {th} step {step}：出さない行としたが、確定済みの行が無いか、理由（{riyu}）に当たらない")
        else:
            out.append((r, riyu))
    return out, problems


def katei(inp, theme):
    """過程の記録のうち、その題材の行（step の順）。KATEI_DASANAI の行は除く。"""
    return sorted([r for r in _confirmed(inp, KATEI) if r["theme"] == theme
                   and (r["theme"], r["step"]) not in KATEI_DASANAI], key=lambda r: int(r["step"]))


def taio_shitsumon(inp, questions):
    """問いと事項の対応のうち、question が questions のどれかの行がある question の集まり（point は問わない）。"""
    return {r["question"] for r in _confirmed(inp, TAIO) if r["question"] in questions}


def taio_points(inp, questions):
    """問いと事項の対応のうち、question が questions のどれかの行の point の集まり。"""
    return {r["point"] for r in _confirmed(inp, TAIO) if r["question"] in questions}


def taio(inp, points, questions):
    """問いと事項の対応のうち、point が points のどれかで、question が questions のどれかの行。"""
    return [r for r in _confirmed(inp, TAIO) if r["point"] in points and r["question"] in questions]


TAIKEI = "ref/taikei.tsv"
TSUNAGARI = "records/tsunagari.tsv"
TSUNAGARI_COLUMNS = ["link", "upper", "upper_ref", "lower", "lower_ref", "source", "source_date", "quote", "status",
                     "reviewer", "date", "note"]


TAIKEI_TEIGI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "teigi", "taikei.tsv")
TAIKEI_TEIGI_COLUMNS = ["taikei", "n", "oya", "name", "source", "chu"]


def taikei_teigi(path=TAIKEI_TEIGI):
    """このリポジトリの計画の章立ての表（teigi/taikei.tsv。SCHEMA.md 7.9。2026-11-30）の行。ファイルが無ければ、行は無い。"""
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8", newline="") as fh:
        rd = csv.DictReader(fh, delimiter="\t")
        if rd.fieldnames != TAIKEI_TEIGI_COLUMNS:
            raise inputs.InputError(f"teigi/taikei.tsv の列が違う（{rd.fieldnames}）")
        return list(rd)


def taikei(inp, teigi_rows=None):
    """計画の章立ての表 → 要素の ID（tk:<体系>/<番号>）→ 行。入力の表（hino-ronten ref/taikei.tsv。status の列が無い）に、
    このリポジトリの表（teigi/taikei.tsv。入力の表に無い体系だけ。SCHEMA.md 7.9。2026-11-30）を合わせる。
    同じ体系が両方にあるか、要素が重なれば InputError。"""
    out = {f"tk:{r['taikei']}/{r['n']}": r for r in inp.ronten_tsv(TAIKEI)}
    nyu = {r["taikei"] for r in out.values()}
    for r in taikei_teigi() if teigi_rows is None else teigi_rows:
        k = f"tk:{r['taikei']}/{r['n']}"
        if r["taikei"] in nyu:
            raise inputs.InputError(f"teigi/taikei.tsv の体系 {r['taikei']} が、入力の章立ての表にもある")
        if k in out:
            raise inputs.InputError(f"teigi/taikei.tsv の要素 {k} が重なっている")
        out[k] = r
    return out


def kaki_keikaku():
    """もとの資料の文字が無く、2人の書き写しの一致した行を段落にする計画（tools/kakiutsushi.py の KEIKAKU）。"""
    import kakiutsushi
    return set(kakiutsushi.KEIKAKU)


def _kaki(shogo, source):
    """pt:<計画>/<ファイル>/<ページ> → そのページの2人の書き写しの一致した行（tools/shogo.py の kaki_text）。"""
    pid, name, page = source.split(":", 1)[1].split("/")
    return shogo.kaki_text(pid, name, int(page))


def taikei_kensa(inp, rows):
    """このリポジトリの章立ての表の行 → 合わない行の説明の並び（SCHEMA.md 7.9。2026-11-30）。
    体系ごとに番号 0 の要素があること、n が数字で、oya が同じ体系の小さい番号の要素であること、source が計画の資料のページ
    （pt:<計画>/<ファイル>/<ページ>）で、name の字が、そのページのもとの資料の文字（data/text と data/text_raw の両方）に、
    §3 の正規化（ページ番号の除去をしない）のあとで、あること。"""
    import re
    import shogo
    bad = []
    by = {}
    for r in rows:
        by.setdefault(r["taikei"], {})[r["n"]] = r
    for sys_, d in by.items():
        if "0" not in d:
            bad.append(f"teigi/taikei.tsv の体系 {sys_} に、番号 0 の要素が無い")
        for n, r in d.items():
            g = f"tk:{sys_}/{n}"
            if not n.isdigit():
                bad.append(f"{g}：n が数字でない")
                continue
            if r["oya"] and not (r["oya"] in d and r["oya"].isdigit() and int(r["oya"]) < int(n)):
                bad.append(f"{g}：oya が、同じ体系の、自分より小さい番号の要素でない（{r['oya']}）")
            if not re.match(r"pt:[a-z0-9][a-z0-9-]*/[A-Za-z0-9_.-]+/[0-9]+$", r["source"]):
                bad.append(f"{g}：source が計画の資料のページの形でない（{r['source']}）")
                continue
            pid = r["source"].split(":", 1)[1].split("/", 1)[0]
            if pid in kaki_keikaku():
                # もとの資料の文字が無い計画（2026-12-13）：見出しの字は2人の書き写しの一致した行で、番号 0 の名前は計画の JSON の meta の name で照合する
                if n == "0":
                    plan = inp.plan(pid)
                    if not plan or plan.get("meta", {}).get("name") != r["name"]:
                        bad.append(f"{g}：番号 0 の name が、入力の計画の JSON の meta の name と違う（{r['name']}）")
                else:
                    t = _kaki(shogo, r["source"])
                    if t is None or shogo.norm(r["name"], page_bango=False) not in shogo.norm(t, page_bango=False):
                        bad.append(f"{g}：name の字が、source の2人の書き写しの一致した行に無い（{r['name']}）")
                if not r["chu"]:
                    bad.append(f"{g}：chu が空")
                continue
            src = shogo.source_texts(inp, r["source"])
            if not src or len(src) < 2 or any(t is None for t in src):
                bad.append(f"{g}：source のもとの資料の文字が、入力に無い（{r['source']}）")
                continue
            if not all(shogo.norm(r["name"], page_bango=False) in shogo.norm(t, page_bango=False) for t in src):
                bad.append(f"{g}：name の字が、source のもとの資料の文字に無い（{r['name']}）")
            if not r["chu"]:
                bad.append(f"{g}：chu が空")
    return bad


def tsunagari(inp, link):
    """つながりの記録のうち、確定済みで、link が link の行。"""
    return [r for r in _confirmed(inp, TSUNAGARI) if r["link"] == link]
