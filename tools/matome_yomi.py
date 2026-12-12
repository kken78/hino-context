"""足した論点のグループの読み取り（SKILL.md 4.13。SCHEMA.md 7.9。2026-12-13）から、事項の表（teigi/jiko.tsv）の matome を決める。

使い方：
  python3 -B tools/matome_yomi.py --kensa   読みの形と、決めた置き方が事項の表の matome と同じことを確認する（違えば終了コード 1）
  python3 -B tools/matome_yomi.py --kaku    決めた置き方を、事項の表の matome に書く

置き方：taio/yomi-matome/atsukai.tsv（読みと違う置き方にした行）に行があればその group、無ければ、読み手 a と b が同じグループを
選んだ行はそのグループ、ほかは「そのほか」（matome は空）。計画の章立てに入る論点（taikei が nashi でない行）は「そのほか」。
"""
import argparse
import csv
import io
import os
import sys

import inputs
import jiko

DIR = os.path.join(inputs.ROOT, "taio", "yomi-matome")
SONOHOKA = "そのほか"
YOMITE = ("a", "b")
TAISHO_COLS = ["id", "theme", "name"]
YOMI_COLS = ["id", "theme", "group", "mayoi", "riyu"]
ATSUKAI_COLS = ["id", "theme", "group", "kimari", "riyu"]


def read(name, cols, d=DIR):
    path = os.path.join(d, name)
    with open(path, encoding="utf-8") as f:
        return inputs.read_tsv(f.read(), os.path.relpath(path, inputs.ROOT), cols)


def kimeru(taisho, yomi, atsukai):
    """→ ((id, theme) → 置くグループ。「そのほか」は空), 問題の並び)。yomi は読み手 → 行の並び。"""
    bad = []
    keys = [(r["id"], r["theme"]) for r in taisho]
    if len(set(keys)) != len(keys):
        bad.append("taisho.tsv に同じ id と theme の行が2つある")
    ks = set(keys)
    got = {}
    for y in YOMITE:
        d = {}
        for r in yomi[y]:
            k = (r["id"], r["theme"])
            if k in d:
                bad.append(f"{y}.tsv：{k[0]} {k[1]} の行が2つある")
            d[k] = r
        if set(d) != ks:
            bad.append(f"{y}.tsv の行が taisho.tsv と同じでない（無い {len(ks - set(d))}、多い {len(set(d) - ks)}）")
        got[y] = d
    over = {}
    for r in atsukai:
        k = (r["id"], r["theme"])
        if k not in ks:
            bad.append(f"atsukai.tsv：{k[0]} {k[1]} が taisho.tsv に無い")
        if not r["kimari"].strip() or not r["riyu"].strip():
            bad.append(f"atsukai.tsv：{k[0]} {k[1]} の kimari か riyu が空")
        over[k] = r["group"]
    out = {}
    for k in keys:
        if k in over:
            g = over[k]
        else:
            a, b = (got[y].get(k, {}).get("group") for y in YOMITE)
            g = a if a == b else SONOHOKA
        out[k] = "" if g == SONOHOKA else g
    return out, bad


def check_group(yomi, atsukai, mrows):
    """group が、そのテーマのまとまりの表の名前か「そのほか」であること。→ 問題の並び。"""
    names = {(m["theme"], m["matome"]) for m in mrows}
    bad = []
    for name, rs in list(yomi.items()) + [("atsukai", atsukai)]:
        for r in rs:
            if r["group"] != SONOHOKA and (r["theme"], r["group"]) not in names:
                bad.append(f"{name}：{r['id']} {r['theme']} の group「{r['group']}」が、まとまりの表のそのテーマの名前に無い")
    return bad


def matome_ji(r, theme, g):
    """事項の行の matome の字を、テーマ theme のまとまりを g にした字にする（SCHEMA.md 7.9 の matome の形）。"""
    ths = jiko.themes_of(r)
    plain, per = jiko.matome_bunkai(r["matome"])
    if plain is not None:
        per = {t: plain for t in jiko.ichiran_themes(r)} if plain else {}
    per = {t: v for t, v in per.items() if t != theme}
    if g:
        per[theme] = g
    lt = jiko.ichiran_themes(r)
    if all(t in per for t in lt) and len(set(per[t] for t in lt)) == 1 and set(per) <= set(lt):
        return per[lt[0]]
    return ";".join(f"{t}={per[t]}" for t in ths if t in per)


def main(argv=None):
    p = argparse.ArgumentParser(description="グループの読み取りから事項の表の matome を決める")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--kensa", action="store_true")
    g.add_argument("--kaku", action="store_true")
    a = p.parse_args(sys.argv[1:] if argv is None else argv)
    try:
        taisho = read("taisho.tsv", TAISHO_COLS)
        yomi = {y: read(f"{y}.tsv", YOMI_COLS) for y in YOMITE}
        atsukai = read("atsukai.tsv", ATSUKAI_COLS)
        rows = jiko.read()
        mrows = jiko.read_matome()
    except (inputs.InputError, OSError, ValueError) as e:
        print(f"止めた：読みの結果か表を読めない\n{e}", file=sys.stderr)
        return 1
    kime, bad = kimeru(taisho, yomi, atsukai)
    bad += check_group(yomi, atsukai, mrows)
    byid = {r["id"]: r for r in rows}
    bad += [f"{i}：事項の表に無いか、theme に {t} が無い" for i, t in kime if i not in byid or t not in jiko.themes_of(byid[i])]
    if bad:
        print(f"止めた：合わないものがある（{len(bad)} 件）", file=sys.stderr)
        print("\n".join("  - " + b for b in bad), file=sys.stderr)
        return 1
    # 計画の章立てに入る論点（taikei が nashi でない行）は、グループに入れない（matome は taikei が nashi の行だけ。SCHEMA.md 7.9。2026-12-13）
    shou = [k for k, v in kime.items() if v and byid[k[0]]["taikei"] != "nashi"]
    for k in shou:
        kime[k] = ""
    if a.kaku:
        for (i, t), gname in kime.items():
            byid[i]["matome"] = matome_ji(byid[i], t, gname)
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=jiko.COLS, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
        with open(jiko.PATH, "w", encoding="utf-8") as f:
            f.write(buf.getvalue())
    chigau = [f"{i} {t}：事項の表「{jiko.matome_of(byid[i], t)}」、読みから決めた置き方「{gname}」" for (i, t), gname in kime.items()
              if jiko.matome_of(byid[i], t) != gname]
    n_g = sum(1 for v in kime.values() if v)
    print(f"グループの読み取り：行 {len(kime)}（グループに入れる {n_g}、そのほか {len(kime) - n_g}。読みと違う置き方 {len(atsukai)}。"
          f"章立てに入るので、選んだグループに入れない {len(shou)}）")
    if chigau:
        print(f"止めた：事項の表の matome が、読みから決めた置き方と違う（{len(chigau)} 件。python3 -B tools/matome_yomi.py --kaku）",
              file=sys.stderr)
        print("\n".join("  - " + c for c in chigau[:50]), file=sys.stderr)
        return 1
    print("事項の表の matome は、読みから決めた置き方と同じ")
    return 0


if __name__ == "__main__":
    sys.exit(main())
