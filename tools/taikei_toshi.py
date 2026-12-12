"""都市計画マスタープランの章立てに入れる論点を決め、teigi/taikei.tsv の toshimaster の行と、事項の表の taikei を書く
（SCHEMA.md 7.9 の「このリポジトリの計画の章立ての表」の都市計画マスタープラン。依頼者の決定 2026-12-13）。

使い方：
  python3 -B tools/taikei_toshi.py --kensa   作り直した行が teigi/taikei.tsv と事項の表と同じことを確認する（違えば終了コード 1）
  python3 -B tools/taikei_toshi.py --kaku    teigi/taikei.tsv の toshimaster の行と、事項の表の taikei・matome を書く

見出しは、2人の書き写しの一致した行のうち【見出し】の行（tools/kakiutsushi.py）。論点ごとの見出しと入り方の一覧を
build/taikei/toshimaster.tsv に書く。
"""
import argparse
import collections
import csv
import io
import os
import re
import sys

import inputs
import jiko
import kakiutsushi
import kisai as ks

PLAN = "toshimaster"
TK_PATH = os.path.join(inputs.ROOT, "teigi", "taikei.tsv")
TK_COLS = ["taikei", "n", "oya", "name", "source", "chu"]
OUT = os.path.join(inputs.ROOT, "build", "taikei", "toshimaster.tsv")
KOUHO_HEAD = "2026-12-13、新しい論点"
CHU = "2026-12-13、依頼者の決定（都市計画マスタープランの章立てに、見出しの下の段落から足した論点まで入れる）。見出しの字は、2人の書き写しの一致した行の【見出し】の行から、tools/taikei_toshi.py が写した"
CHU0 = "2026-12-13、依頼者の決定（同上）。名前は、入力の計画の JSON の meta の name"
LEVEL = [(re.compile(r"^第[０-９0-9]+章"), 1), (re.compile(r"^[0-9]+\."), 2), (re.compile(r"^\([0-9]+\)"), 3),
         (re.compile(r"^[0-9]+）"), 4), (re.compile(r"^[①-⑳]"), 5), (re.compile(r"^【.*】$"), 6)]
BANGOU = re.compile(r"^(第[０-９0-9]+章|[0-9]+\.|\([0-9]+\)|[0-9]+）|[①-⑳])\s*")


def level(t):
    return next((lv for r, lv in LEVEL if r.match(t)), None)


def sugata(t):
    """見出しの字から番号と【】を除いた字（論点の名前と比較する）。"""
    return BANGOU.sub("", t).strip().strip("【】").strip()


def pages():
    """書き写しのある都市計画マスタープランのページ（ファイル, ページ）の並び（ファイルとページの順）。"""
    d = os.path.join(kakiutsushi.DIR, PLAN, "a")
    out = []
    for fn in os.listdir(d):
        m = kakiutsushi.RE_FILE.match(fn)
        if m:
            out.append((m.group(1), int(m.group(2))))
    return sorted(set(out))


def midashi_list():
    """見出しの並び。(ファイル, ページ, 段落の番号, 字, 上下の段)。段落の番号は tools/kisai.py の段落の番号と同じ。"""
    out = []
    for f, p in pages():
        ps = kakiutsushi.paragraphs(PLAN, f, p) or []
        for i, x in enumerate(ps, 1):
            if x["kind"] == "見出し" and level(x["ji"]):
                out.append((f, p, i, x["ji"], level(x["ji"])))
    return out


def ue(H, h):
    """見出し h とその上の見出しの並び（上から）。"""
    i = H.index(h)
    out, lv = [h], h[4]
    for j in range(i - 1, -1, -1):
        if H[j][4] < lv:
            out.insert(0, H[j])
            lv = H[j][4]
            if lv == 1:
                break
    return out


def taisho(jrows):
    """入れる論点の ID の並び（事項の表の順）。"""
    kr = ks.read_kouho()
    taba = ks.read_taba()
    yomi = ks.read_yomi(taba)
    toshi = {(r.get("theme", ks.THEME), r["kouho"].strip()) for r in yomi
             if r["kouho"].strip() and r["shiryo"].startswith(f"pt:{PLAN}/")}
    ids = {r["saki"] for r in kr if r["atsukai"] == ks.JIKO_NI and r["chu"].startswith(KOUHO_HEAD)
           and (r["theme"], r["namae"]) in toshi}
    return [r["id"] for r in jrows if r["id"] in ids]


def kimeru(H, jrows, krows):
    """→ (論点の ID → (見出し, 入り方), 決まらない論点の ID の並び)。"""
    pos = {(f"pt:{PLAN}/{f}/{p}"): (k, f, p) for k, (f, p) in enumerate(pages())}
    hk = [(pos[f"pt:{PLAN}/{f}/{p}"][0], i, h) for h in H for f, p, i in [h[:3]]]
    by = {r["id"]: r for r in jrows}
    out, nai = {}, []
    for jid in taisho(jrows):
        name = by[jid]["name"]
        same = [h for h in H if sugata(h[3]) == name]
        if same:
            out[jid] = (same[0], "名前が見出しの字と同じ")
            continue
        c = collections.Counter()
        n = 0
        for r in krows:
            if r["jiko"] != jid or r["shiryo"] not in pos:
                continue
            k = pos[r["shiryo"]][0]
            for i in ks.bangou(r["hani"]):
                n += 1
                h = None
                for kk, ii, hh in hk:
                    if (kk, ii) <= (k, i):
                        h = hh
                    else:
                        break
                if h:
                    c[h] += 1
        if not c:
            nai.append(jid)
            continue
        h = max(c, key=lambda x: (c[x], -H.index(x)))
        out[jid] = (h, f"見出しの下の段落から（段落 {c[h]}/{n}）")
    return out, nai


def tsukuru(inp):
    """→ (teigi/taikei.tsv の toshimaster の行, 論点の ID → taikei の ID, 一覧の行, 決まらない論点)。"""
    H = midashi_list()
    jrows = jiko.read()
    kime, nai = kimeru(H, jrows, ks.read())
    els = []
    for h, _ in kime.values():
        for a in ue(H, h):
            if a not in els:
                els.append(a)
    els.sort(key=H.index)
    num = {h: i for i, h in enumerate(els, 1)}
    plan = inp.plan(PLAN)
    rows = [dict(taikei=PLAN, n="0", oya="", name=plan["meta"]["name"], source=f"pt:{PLAN}/{pages()[0][0]}/{pages()[0][1]}", chu=CHU0)]
    for h in els:
        par = [a for a in ue(H, h) if a != h]
        rows.append(dict(taikei=PLAN, n=str(num[h]), oya=str(num[par[-1]]) if par else "0", name=h[3],
                         source=f"pt:{PLAN}/{h[0]}/{h[1]}", chu=CHU))
    tk = {j: f"tk:{PLAN}/{num[h]}" for j, (h, _) in kime.items()}
    by = {r["id"]: r for r in jrows}
    ichiran = [dict(id=j, name=by[j]["name"], midashi=h[3], page=f"pt:{PLAN}/{h[0]}/{h[1]}", irikata=w) for j, (h, w) in kime.items()]
    ichiran += [dict(id=j, name=by[j]["name"], midashi="", page="", irikata="決まらない") for j in nai]
    return rows, tk, ichiran, nai


def tsv(cols, rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, delimiter="\t", lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def main(argv=None):
    p = argparse.ArgumentParser(description="都市計画マスタープランの章立てに入れる論点を決める")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--kensa", action="store_true")
    g.add_argument("--kaku", action="store_true")
    a = p.parse_args(sys.argv[1:] if argv is None else argv)
    try:
        inp = inputs.Inputs()
        rows, tk, ichiran, nai = tsukuru(inp)
        with open(TK_PATH, encoding="utf-8") as f:
            cur = list(csv.DictReader(f, delimiter="\t"))
        jrows = jiko.read()
    except (inputs.InputError, ks.KisaiError, OSError, ValueError) as e:
        print(f"止めた：表か入力を読めない\n{e}", file=sys.stderr)
        return 1
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(tsv(["id", "name", "midashi", "page", "irikata"], ichiran))
    hoka = [r for r in cur if r["taikei"] != PLAN]
    n_same = sum(1 for x in ichiran if x["irikata"] == "名前が見出しの字と同じ")
    print(f"都市計画マスタープランの章立て：要素 {len(rows)}、入れる論点 {len(tk)}（名前が見出しの字と同じ {n_same}、"
          f"見出しの下の段落から {len(tk) - n_same}）、決まらない論点 {len(nai)}。一覧は build/taikei/toshimaster.tsv")
    want_tk = tsv(TK_COLS, hoka + rows)
    old = {r["id"]: r["taikei"] for r in jrows if r["taikei"].startswith(f"tk:{PLAN}/")}
    if a.kaku:
        with open(TK_PATH, "w", encoding="utf-8") as f:
            f.write(want_tk)
        for r in jrows:
            if r["id"] in tk:
                r["taikei"] = tk[r["id"]]
                r["matome"] = ""
            elif r["id"] in old:
                r["taikei"] = "nashi"
        with open(jiko.PATH, "w", encoding="utf-8") as f:
            f.write(tsv(jiko.COLS, jrows))
        return 0
    bad = []
    if tsv(TK_COLS, cur) != want_tk:
        bad.append("teigi/taikei.tsv の toshimaster の行が、作り直した行と違う")
    bad += [f"{r['id']}：taikei が {r['taikei']}、作り直した値は {tk.get(r['id'], 'nashi')}" for r in jrows
            if (r["id"] in tk and r["taikei"] != tk[r["id"]]) or (r["id"] not in tk and r["id"] in old)]
    if bad:
        print(f"止めた：合わないものがある（{len(bad)} 件。python3 -B tools/taikei_toshi.py --kaku）", file=sys.stderr)
        print("\n".join("  - " + b for b in bad[:50]), file=sys.stderr)
        return 1
    print("teigi/taikei.tsv と事項の表の taikei は、作り直した行と同じ")
    return 0


if __name__ == "__main__":
    sys.exit(main())
