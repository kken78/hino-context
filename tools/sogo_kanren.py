"""第6次日野町総合計画の分野ごとの「関連する個別計画」と「指標と目標値」の表（SCHEMA.md 7.15）。

入力の sogo6.json（tab mokuhyo）から毎回読む。表は持たない。計画の名前は、入力の計画のメタデータ（data/meta/sogo6.json の
sogo）の相手で結び、メタデータで決まらない名前の別名だけを、計画の名前の別名の表（teigi/keikaku-betsumei.tsv）に持つ（依頼者が決めた行）。

使い方：
  python3 -B tools/sogo_kanren.py           分野ごとに、計画の名前と結び付いた計画、結び付かない名前の数を出す
  python3 -B tools/sogo_kanren.py --kensa   別名の表を検査する（違えば終了コード 1）

計画の名前の結び付け（推し量らない。2026-12-12）：名前ごとに、sogo6 のメタデータの sogo の項目（分野ごとに、名前の字と並びが
intro と同じであること。違えば止まる）を使う。
(1) 相手に id があれば（ate.dan が seiki か betsumei）、その計画。
(2) 無く、系列まで決まっていれば（ate.dan が keiretsu）、入力の計画のうち keifu の series がその系列の計画の全部（計画期間の初めの年度の順）。
(3) どちらでもなければ、別名の表の namae と同じ字の行の計画（2つ以上もある）。
(4) どれでもなければ、結び付けない。
計画の id は、入力の計画（data/plans/*.json。総合計画と、名前が「_」で始まるファイル、試しの計画 zcharttest は除く）にあること。
結び付いた計画のうち、資料の一覧の表（teigi/bunsho.tsv）に、その計画の資料（pt:<計画の id>/… か plan:<計画の id>）が
あるものは、その資料の ID を持つ。計画ライブラリに無い資料も、資料の一覧の表の namae と、上と同じ正規化のあとで同じ名前なら、
その資料の ID を持つ（日野町人材育成基本方針など）。
"""
import argparse
import json
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bunya as bu  # noqa: E402
import inputs  # noqa: E402

BETSUMEI_PATH = os.path.join(inputs.ROOT, "teigi", "keikaku-betsumei.tsv")
BETSUMEI_COLS = ["namae", "plan", "riyu"]
KANREN_H = "関連する個別計画"          # 入力の intro の h の字
NOZOKU = {bu.PLAN, "zcharttest"}
META_ID, META_KEIRETSU, BETSUMEI, NASHI = "メタデータの id", "メタデータの系列", "別名の表", "無し"


class KanrenError(Exception):
    pass


def nz(s):
    return re.sub(r"\s", "", unicodedata.normalize("NFKC", s))


def read_betsumei(path=BETSUMEI_PATH):
    with open(path, encoding="utf-8") as f:
        return inputs.read_tsv(f.read(), os.path.relpath(path, inputs.ROOT), BETSUMEI_COLS)


def keikaku_namae(inp):
    """入力の計画の id → meta.name（総合計画、「_」で始まるファイル、zcharttest を除く）。"""
    out = {}
    for path in inp.files(inputs.SP, "data/plans/*.json"):
        pid = os.path.basename(path)[:-5]
        if pid.startswith("_") or pid in NOZOKU:
            continue
        out[pid] = inp.read_json(inputs.SP, path)["meta"]["name"]
    return out


def check_betsumei(rows, plans):
    """別名の表の検査 → 問題の並び。namae と plan と riyu が空でなく、plan が入力の計画にあり、(namae, plan) が重ならないこと。"""
    bad, seen = [], set()
    for i, r in enumerate(rows, 2):
        if not (r["namae"] and r["plan"] and r["riyu"]):
            bad.append(f"{i} 行目：namae、plan、riyu のどれかが空")
        elif r["plan"] not in plans:
            bad.append(f"{i} 行目：plan「{r['plan']}」が入力の計画に無い")
        elif (r["namae"], r["plan"]) in seen:
            bad.append(f"{i} 行目：namae と plan の組が重なる")
        seen.add((r["namae"], r["plan"]))
    return bad


def keiretsu_plans(metas, plans):
    """入力の計画のメタデータ → 系列 → [計画の id]（入力の計画にあるものだけ。計画期間の初めの年度の順、同じなら id の順）。"""
    out = {}
    for pid, m in metas.items():
        if pid not in plans:
            continue
        for k in m.get("keifu") or []:
            out.setdefault(k["series"], []).append((k.get("start_fy") or 0, pid))
    return {s: [p for _, p in sorted(set(xs))] for s, xs in out.items()}


def musubu(item, plans, betsumei, series):
    """sogo6 のメタデータの sogo の項目 → (結び方, [計画の id])。series は keiretsu_plans の結果。
    メタデータの id か系列の計画が入力の計画に無ければ KanrenError。"""
    a = item["aite"]
    ate = a.get("ate") or {}
    if a.get("id"):
        if a["id"] not in plans:
            raise KanrenError(f"メタデータの相手の id「{a['id']}」が入力の計画に無い（{item['bunya_no']} {a['yobikata']}）")
        return META_ID, [a["id"]]
    if ate.get("dan") == "keiretsu":
        ids = series.get(ate.get("series"), [])
        if not ids:
            raise KanrenError(f"メタデータの系列「{ate.get('series')}」の計画が入力の計画に無い（{item['bunya_no']} {a['yobikata']}）")
        return META_KEIRETSU, ids
    bm = [r["plan"] for r in betsumei if r["namae"] == a["yobikata"]]
    if bm:
        return BETSUMEI, bm
    return NASHI, []


def meta_sogo(inp):
    """sogo6 のメタデータの sogo → 分野の番号 → [項目]（入力の並びのまま）。"""
    m = inp.metas().get(bu.PLAN)
    if not m or not m.get("sogo"):
        raise KanrenError(f"入力の計画のメタデータ {bu.PLAN}.json に sogo が無い")
    out = {}
    for it in m["sogo"]:
        out.setdefault(it["bunya_no"], []).append(it)
    return out


def meta_de_kimaru(betsumei, sogo):
    """別名の表の行のうち、メタデータで id か系列が決まる名前の行 → [(行の番号, namae, plan)]。"""
    kimaru = {it["aite"]["yobikata"] for xs in sogo.values() for it in xs
              if it["aite"].get("id") or (it["aite"].get("ate") or {}).get("dan") == "keiretsu"}
    return [(i, r["namae"], r["plan"]) for i, r in enumerate(betsumei, 2) if r["namae"] in kimaru]


def bunsho_of_plan(pid, bunsho_ids):
    """計画の id → 資料の一覧の表にある、その計画の資料の ID の並び（表の順）。"""
    return [b for b in bunsho_ids if b == f"plan:{pid}" or b.startswith(f"pt:{pid}/")]


def raw_mokuhyo(inp):
    """sogo6.json の tab mokuhyo の blocks。数値は、入力の字のまま（JSON の数の字）にする。"""
    text = inp.read_text(inputs.SP, f"data/plans/{bu.PLAN}.json")
    p = json.loads(text, parse_float=str, parse_int=str)
    t = next((t for t in p["tabs"] if t["id"] == bu.TAB_BUNYA), None)
    if t is None:
        raise KanrenError(f"{bu.PLAN}.json に tab {bu.TAB_BUNYA} が無い")
    return t["blocks"]


def page_ids(source):
    """「honpen-03 p.5-6」→ ['pt:sogo6/honpen-03/5', 'pt:sogo6/honpen-03/6']。"""
    m = bu.RE_SOURCE.fullmatch(source or "")
    if not m:
        raise KanrenError(f"source の形が違う（{source}）")
    f, a, z = m.group(1), int(m.group(2)), int(m.group(3) or m.group(2))
    return [f"pt:{bu.PLAN}/{f}/{x}" for x in range(a, z + 1)]


def matome(inp, bunsho, betsumei=None):
    """bunsho は資料の一覧の表の行。
    → 分野の番号 → dict(kanren=dict(h, tokoro, keikaku=[dict(namae, musubi, plans=[(id, 入力の名前, [資料の ID])],
    shiryo=[資料の一覧の表の namae が同じ資料の ID])]) か None,
    shihyo=[dict(tokoro, head, rows, note)])。別名の表の問題か、入力の形が違えば KanrenError。"""
    plans = keikaku_namae(inp)
    series = keiretsu_plans(inp.metas(), plans)
    sogo = meta_sogo(inp)
    bunsho_ids = [r["bunsho"] for r in bunsho]
    betsumei = read_betsumei() if betsumei is None else betsumei
    bad = check_betsumei(betsumei, plans)
    if bad:
        raise KanrenError("計画の名前の別名の表：" + "；".join(bad))
    out = {}
    for b in raw_mokuhyo(inp):
        if b.get("type") == "programs":
            for g in b["groups"]:
                x = out.setdefault(g["no"], dict(name=g["name"], kanren=None, shihyo=[]))
                for sg in g["subgroups"]:
                    for ib in sg.get("intro", []):
                        if ib["h"] != KANREN_H:
                            continue
                        if x["kanren"] is not None:
                            raise KanrenError(f"分野 {g['no']} に「{KANREN_H}」が2つある")
                        kei = []
                        names = ib["b"].split("／")
                        items = sogo.get(g["no"], [])
                        if [it["aite"]["yobikata"] for it in items] != names:
                            raise KanrenError(f"分野 {g['no']} の「{KANREN_H}」の名前の字と並びが、メタデータの sogo と違う")
                        for nm, it in zip(names, items):
                            how, ids = musubu(it, plans, betsumei, series)
                            kei.append(dict(namae=nm, musubi=how,
                                            plans=[(k, plans[k], bunsho_of_plan(k, bunsho_ids)) for k in ids],
                                            shiryo=[r["bunsho"] for r in bunsho if nz(r["namae"]) == nz(nm)]))
                        x["kanren"] = dict(h=ib["h"], tokoro=page_ids(b["source"]), keikaku=kei)
        elif b.get("type") == "table":
            label = (b.get("fold") or {}).get("label", "")
            hit = [no for no, x in out.items() if label == f"{no} {x['name']}"]
            if len(hit) != 1:
                raise KanrenError(f"指標の表の fold の label「{label}」が、1つの分野に当たらない")
            out[hit[0]]["shihyo"].append(dict(tokoro=page_ids(b["source"]), head=b["head"], rows=b["rows"],
                                              note=b.get("note", "")))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--kensa", action="store_true")
    a = ap.parse_args(argv)
    inp = inputs.Inputs()
    import build_theme as bt
    tables, _ = bt.read_tables()
    try:
        m = matome(inp, tables["bunsho"])
    except (KanrenError, inputs.InputError) as e:
        print(f"止めた：{e}", file=sys.stderr)
        return 1
    if a.kensa:
        bm = read_betsumei()
        print(f"計画の名前の別名の表：問題なし（{len(bm)} 行）")
        for i, nm, pid in meta_de_kimaru(bm, meta_sogo(inp)):
            print(f"  {i} 行目（{nm} → {pid}）：メタデータで決まる名前の行で、使っていない")
        return 0
    n = {META_ID: 0, META_KEIRETSU: 0, BETSUMEI: 0, NASHI: 0}
    for no, x in m.items():
        for k in (x["kanren"] or {}).get("keikaku", []):
            n[k["musubi"]] += 1
            ids = "、".join(f"{pid}{'（' + '・'.join(bs) + '）' if bs else ''}" for pid, _, bs in k["plans"])
            print(f"{no}\t{k['namae']}\t{k['musubi']}\t{ids}\t{'・'.join(k['shiryo'])}")
    print(f"名前 {sum(n.values())}：" + "、".join(f"{k} {v}" for k, v in n.items())
          + f"。指標の表 {sum(len(x['shihyo']) for x in m.values())}（表の無い分野 "
          + "、".join(no for no, x in m.items() if not x["shihyo"]) + "）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
