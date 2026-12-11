"""生成AIの読み手2人の読み（町の資料の記述の行が、そのページのどの層の表の中身か）から、記述と表の対応の表（taio/kisai-hyo.tsv）を作る
（SCHEMA.md 7.13 の「記述と表の対応の表」。2026-12-11 の依頼者の決定）。

使い方：
  python3 -B tools/kisai_hyo_taio.py <読み手 a の出力のフォルダ> <読み手 b の出力のフォルダ> [--bango 02-04] [--hiduke YYYY-MM-DD]
                                     [--zairyo <束のフォルダ>]
      2つのフォルダの taba-NN.json のうち、両方にある束（--bango があれば、その番号の束だけ。「,」と「-」でつなぐ）を読み、
      taio/kisai-hyo.tsv の、その束の記述の行を作り直す。
      ほかの記述の行（前に足した束の行）はそのまま残す。読みが前と同じ行は、読んだ日（hiduke）を変えない。
      --hiduke は、新しい行と変わった行の読んだ日（既定は今日。UTC）。
      --zairyo は、読み手に渡した束のフォルダ（既定は、出力のフォルダの2つ上の taba）。束の記述の行の字が、入力の lock の版の行の字と
      同じであることを確認する（違えば止まる）。
  表の検査は python3 -B tools/kisai_hyo.py --kensa が行う（tools/kensa.py に入っている）。

読み手の出力の形は、読み手への指示（作業の場所の shiji-yomite.md）の4節：{"taba", "kotae": [{"kid", "hyo": [{"n", "gyo", "kankei"}],
"honbun", "hyo_nai", "fumei", "omo", "kakushin", "memo"}]}。kid は「資料のページの ID|段落の範囲」。
行の作り方：記述と表の組ごとに1行。表は、どちらかの読み手が中身の行を書いたか omo とした表。どちらの読み手も表を書かず omo も無い
記述は、n を空にした1行（読んだ記録）。yomi は、2人の中身の行と omo が同じなら「一致」、違えば「分かれた」。手で行を書かない。
"""
import argparse
import datetime
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import inputs  # noqa: E402
import kisai as ks  # noqa: E402
import kisai_hyo as kh  # noqa: E402


class TaioError(Exception):
    pass


def kijutsu_set(inp):
    """出す記述のうち、層のファイルのあるページの (資料のページの ID, 段落の範囲) の集まり。"""
    rows = ks.read()
    out, _ = ks.kijutsu(inp, rows, ks.bunsho_hiduke(), ks.wariate_set())
    return {(x["source"], x["hani"]) for x in out if x.get("hyo") is None and x.get("hani")
            and kh.sou_hyo_of(inp, x["source"]) is not None}


def yomi_kensa(inp, kid, k, kset):
    """読み手1人の記述1つの答え → 問題の並び（読み手への指示の4節の形）。"""
    bad = []
    shiryo, _, hani = kid.partition("|")
    if (shiryo, hani) not in kset:
        return [f"{kid}：出す記述に無いか、層のファイルの無いページ"]
    gyo = kh.kijutsu_gyo(inp, shiryo, hani)
    nos = [no for no, _ in gyo]
    ns = {t["key"][3] for t in kh.sou_hyo_of(inp, shiryo)}
    seen = []
    for h in k.get("hyo", []):
        if h.get("n") not in ns:
            bad.append(f"{kid}：表 {h.get('n')} がページの層に無い")
        if h.get("kankei") != "naka":
            bad.append(f"{kid}：kankei が naka でない（{h.get('kankei')}）")
        if not h.get("gyo"):
            bad.append(f"{kid}：表 {h.get('n')} の gyo が空")
        seen += list(h.get("gyo", []))
    if len({h.get("n") for h in k.get("hyo", [])}) != len(k.get("hyo", [])):
        bad.append(f"{kid}：同じ表が2回ある")
    for f in ("honbun", "hyo_nai", "fumei"):
        seen += list(k.get(f, []))
    if sorted(seen) != nos:
        bad.append(f"{kid}：記述の行が1か所にだけ入っていない（多い行 {sorted(set(seen) - set(nos))}、"
                   f"重なる行 {sorted({x for x in seen if seen.count(x) > 1})}、無い行 {sorted(set(nos) - set(seen))}）")
    if k.get("omo") is not None and k.get("omo") not in ns:
        bad.append(f"{kid}：omo の表 {k.get('omo')} がページの層に無い")
    return bad


def gyo_tsukuru(kid, ka, kb, sha, hiduke):
    """2人の答え → 表の行の並び（hiduke は仮。あとで前の行と比較して決める）。"""
    shiryo, _, hani = kid.partition("|")
    ga = {h["n"]: set(h["gyo"]) for h in ka["hyo"]}
    gb = {h["n"]: set(h["gyo"]) for h in kb["hyo"]}
    ns = set(ga) | set(gb) | {o for o in (ka.get("omo"), kb.get("omo")) if o is not None}
    out = []
    for n in sorted(ns):
        r = dict(shiryo=shiryo, hani=hani, n=str(n), gyo_a=kh.gyo_ji(ga.get(n, ())), gyo_b=kh.gyo_ji(gb.get(n, ())),
                 omo_a="1" if ka.get("omo") == n else "", omo_b="1" if kb.get("omo") == n else "")
        r["yomi"] = "一致" if (r["gyo_a"], r["omo_a"]) == (r["gyo_b"], r["omo_b"]) else "分かれた"
        out.append(r)
    if not out:
        out.append(dict(shiryo=shiryo, hani=hani, n="", gyo_a="", gyo_b="", omo_a="", omo_b="", yomi="一致"))
    for r in out:
        r["hiduke"], r["sha"] = hiduke, sha
    return out


def load(path):
    d = json.load(open(path, encoding="utf-8"))
    if not isinstance(d, dict) or "kotae" not in d:
        raise TaioError(f"{path}：形が違う（kotae が無い）")
    return d


def narabi_key(r):
    m = ks.RE_SHIRYO.match(r["shiryo"])
    a, _, z = r["hani"].partition("-")
    return (m.group(1) if m else r["shiryo"], int(m.group(5)) if m else 0, int(a), int(z or a),
            int(r["n"]) if r["n"] else 0)


def tsukuru(inp, dir_a, dir_b, hiduke, taba_dir, bango=None):
    kset = kijutsu_set(inp)
    bad, rows, kids, n_taba = [], [], set(), 0
    for fa in sorted(glob.glob(os.path.join(dir_a, "taba-*.json"))):
        if bango is not None and os.path.basename(fa)[5:-5] not in bango:
            continue
        fb = os.path.join(dir_b, os.path.basename(fa))
        if not os.path.exists(fb):
            print(f"読み手 b の {os.path.basename(fa)} が無いので、読まない")
            continue
        n_taba += 1
        a, b = load(fa), load(fb)
        ka, kb = {k["kid"]: k for k in a["kotae"]}, {k["kid"]: k for k in b["kotae"]}
        if list(ka) != list(kb) or len(ka) != len(a["kotae"]) or len(kb) != len(b["kotae"]):
            bad.append(f"{os.path.basename(fa)}：2人の kotae の記述の並びが違うか、同じ記述が2回ある")
            continue
        tf = os.path.join(taba_dir, os.path.basename(fa)) if taba_dir else None
        taba = {k["kid"]: k for k in json.load(open(tf, encoding="utf-8"))["kijutsu"]} if tf and os.path.exists(tf) else None
        if taba is not None and list(taba) != list(ka):
            bad.append(f"{os.path.basename(fa)}：束の記述の並びと、答えの記述の並びが違う")
            continue
        for kid in ka:
            if kid in kids:
                bad.append(f"{kid}：2つの束にある")
                continue
            kids.add(kid)
            e = yomi_kensa(inp, kid, ka[kid], kset) + yomi_kensa(inp, kid, kb[kid], kset)
            if e:
                bad += e
                continue
            shiryo, _, hani = kid.partition("|")
            gyo = kh.kijutsu_gyo(inp, shiryo, hani)
            if taba is not None and [tuple(g) for g in taba[kid]["gyo"]] != gyo:
                bad.append(f"{kid}：束の記述の行と、入力の lock の版の行が違う")
                continue
            rows += gyo_tsukuru(kid, ka[kid], kb[kid], kh.kijutsu_sha(gyo), hiduke)
    if bad:
        raise TaioError(f"読み手の出力：{len(bad)} 件\n" + "\n".join(f"  - {m}" for m in bad[:30]))
    mae = kh.taio_read()
    mae_key = {(r["shiryo"], r["hani"], r["n"]): r for r in mae}
    for r in rows:
        m = mae_key.get((r["shiryo"], r["hani"], r["n"]))
        if m and all(m[c] == r[c] for c in kh.TAIO_RETSU if c != "hiduke"):
            r["hiduke"] = m["hiduke"]
    nokosu = [r for r in mae if f"{r['shiryo']}|{r['hani']}" not in kids]
    zen = sorted(nokosu + rows, key=narabi_key)
    with open(kh.TAIO_PATH, "w", encoding="utf-8", newline="") as f:
        f.write("\t".join(kh.TAIO_RETSU) + "\n")
        for r in zen:
            f.write("\t".join(r[c] for c in kh.TAIO_RETSU) + "\n")
    kawatta = sum(1 for r in rows if r["hiduke"] == hiduke and not (
        (r["shiryo"], r["hani"], r["n"]) in mae_key and mae_key[(r["shiryo"], r["hani"], r["n"])]["hiduke"] == hiduke))
    kj = {}
    for r in zen:
        kj.setdefault((r["shiryo"], r["hani"]), []).append(r)
    print(f"読んだ束 {n_taba}、記述 {len(kids)}（表の行 {len(rows)}。新しい行か変わった行 {kawatta}）")
    print(f"表の全体：行 {len(zen)}、記述 {len(kj)}（2人の読みが一致 {sum(1 for v in kj.values() if all(r['yomi'] == '一致' for r in v))}、"
          f"分かれた {sum(1 for v in kj.values() if any(r['yomi'] != '一致' for r in v))}。どの表の行も無い記述 "
          f"{sum(1 for v in kj.values() if v[0]['n'] == '')}）")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dir_a")
    ap.add_argument("dir_b")
    ap.add_argument("--hiduke", default=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d"))
    ap.add_argument("--zairyo")
    ap.add_argument("--bango")
    a = ap.parse_args(argv)
    bango = None
    if a.bango:
        bango = set()
        for p in a.bango.split(","):
            x, _, y = p.partition("-")
            bango.update(f"{i:02d}" for i in range(int(x), int(y or x) + 1))
    taba = a.zairyo or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(a.dir_a))), "taba")
    try:
        return tsukuru(inputs.Inputs(), a.dir_a, a.dir_b, a.hiduke, taba if os.path.isdir(taba) else None, bango)
    except TaioError as e:
        print(f"止めた：{e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
