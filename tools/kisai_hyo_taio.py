"""生成AIの読み手2人の読み（町の資料の記述の行が、そのページのどの層の表の中身か）から、記述と表の対応の表（taio/kisai-hyo.tsv）を作る
（SCHEMA.md 7.13 の「記述と表の対応の表」。2026-12-11 の依頼者の決定）。

読みと決まりは、リポジトリの中の taio/yomi-kisai-hyo/ に置く（CLAUDE.md「進め方」。2026-12-11）。対応の表は、このフォルダのファイルだけから
作り直せる。手で行を書かない。
  a-NN.json・b-NN.json   1回めの読み（読み手 a・b。束 NN）。形は shiji-yomite.md の4節：{"taba", "kotae": [{"kid", "hyo": [{"n", "gyo",
                         "kankei"}], "honbun", "hyo_nai", "fumei", "omo", "kakushin", "memo"}]}。kid は「資料のページの ID|段落の範囲」
  a-dN.json・b-dN.json   2回めの読み（出す表の扱い。SCHEMA.md 7.13 の (g)）。形は shiji-dasu.md：[{"kid", "hyo": [{"n", "atsukai"}],
                         "kakushin", "memo"}]
  shiji-yomite.md・shiji-dasu.md   読み手への指示の文。yomite-prompt.txt・yomite-prompt-dasu.txt は、読み手を立てるときに渡した文
  hiduke.tsv             束ごとの読んだ日（列 taba・hiduke）。行の hiduke は、1回めの束の日と、2回めの束の日（2回めの読みのある行）の遅いほう
  kimari.tsv             依頼者の決まりを適用した表（列 shiryo・hani・n・kimari・kimari_hi・chu）

使い方：
  python3 -B tools/kisai_hyo_taio.py --kensa
      読みのフォルダから作り直し、コミット済みの taio/kisai-hyo.tsv と同じかを確認する（tools/kensa.py に入っている）。
  python3 -B tools/kisai_hyo_taio.py --kaku
      読みのフォルダから作り直し、taio/kisai-hyo.tsv を書く。
  python3 -B tools/kisai_hyo_taio.py --torikomi <読み手 a の出力のフォルダ> <読み手 b の出力のフォルダ> [--dasu] [--zairyo <束のフォルダ>]
                                     [--hiduke YYYY-MM-DD]
      作業の場所に読み手が書いた taba-NN.json（--dasu のときは taba-dN.json）のうち、両方にある束を、読みのフォルダに写し、読んだ日を
      hiduke.tsv に書いて、対応の表を作り直す。1回めの読みは、写す前に形を確認し、--zairyo があれば、読み手に渡した束の記述の行が
      入力の lock の版の行と同じかも確認する（違えば止まる）。読みのフォルダに同じ束があって中身が違えば止まる（上書きしない）。
  python3 -B tools/kisai_hyo_taio.py --kimari <記述の ID> <表の番号> <扱い> <決定の日> [--chu <その表の行の形>]
      2回めの読みが分かれた表に適用する依頼者の決まりを kimari.tsv に足し、対応の表を作り直す。
  表の検査は python3 -B tools/kisai_hyo.py --kensa が行う（tools/kensa.py に入っている）。

行の作り方：記述と表の組ごとに1行。表は、どちらかの読み手が中身の行を書いたか omo とした表。どちらの読み手も表を書かず omo も無い
記述は、n を空にした1行（読んだ記録）。yomi は、2人の中身の行と omo が同じなら「一致」、違えば「分かれた」。
"""
import argparse
import datetime
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import inputs  # noqa: E402
import kisai as ks  # noqa: E402
import kisai_hyo as kh  # noqa: E402


YOMI_DIR = os.path.join(inputs.ROOT, "taio", "yomi-kisai-hyo")
RE_YOMI = re.compile(r"([ab])-([0-9]{2}|d[0-9]+)\.json")
HIDUKE_FILE, HIDUKE_RETSU = "hiduke.tsv", ["taba", "hiduke"]
KIMARI_FILE, KIMARI_RETSU = "kimari.tsv", ["shiryo", "hani", "n", "kimari", "kimari_hi", "chu"]
YOMI_HOKA = (HIDUKE_FILE, KIMARI_FILE, "shiji-yomite.md", "shiji-dasu.md", "yomite-prompt.txt", "yomite-prompt-dasu.txt")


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
        r["atsukai_a"] = r["atsukai_b"] = r["kimari"] = r["kimari_hi"] = ""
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


def _tsv(path, retsu):
    """タブ区切りの表（引用符なし）→ 行の並び。列が retsu でなければ止まる。"""
    import csv
    with open(path, encoding="utf-8", newline="") as f:
        r = csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
        if r.fieldnames != retsu:
            raise TaioError(f"{path} の列が {retsu} でない（{r.fieldnames}）")
        return list(r)


def yomi_files(d=YOMI_DIR):
    """読みのフォルダのファイル → (1回めの束の番号の並び, 2回めの束の番号の並び)。読み手 a・b の両方がそろっていない束と、
    決まった名前に当たらないファイルがあれば止まる（読みをリポジトリの外に置いたままにしないため。CLAUDE.md「進め方」）。"""
    if not os.path.isdir(d):
        raise TaioError(f"読みのフォルダ {d} が無い")
    ichi, ni, bad = {}, {}, []
    for name in sorted(os.listdir(d)):
        m = RE_YOMI.fullmatch(name)
        if m:
            (ni if m.group(2).startswith("d") else ichi).setdefault(m.group(2), set()).add(m.group(1))
        elif name not in YOMI_HOKA:
            bad.append(name)
    for t, ws in list(ichi.items()) + list(ni.items()):
        if ws != {"a", "b"}:
            bad.append(f"束 {t} の読み手 {'・'.join(sorted({'a', 'b'} - ws))} の出力が無い")
    if bad:
        raise TaioError(f"読みのフォルダ {d}：決まった名前でないファイルか、そろっていない束 {len(bad)} 件：{'、'.join(bad)}")
    return sorted(ichi), sorted(ni, key=lambda t: int(t[1:]))


def hiduke_read(d=YOMI_DIR):
    """読んだ日の表（hiduke.tsv。束の番号 → 読んだ日）。"""
    out = {}
    for r in _tsv(os.path.join(d, HIDUKE_FILE), HIDUKE_RETSU):
        if not re.fullmatch(r"20[0-9]{2}-[01][0-9]-[0-3][0-9]", r["hiduke"]) or r["taba"] in out:
            raise TaioError(f"{HIDUKE_FILE}：束 {r['taba']} の日 {r['hiduke']} の形が違うか、同じ束が2回ある")
        out[r["taba"]] = r["hiduke"]
    return out


def kimari_read(d=YOMI_DIR):
    """依頼者の決まりを適用した表の一覧（kimari.tsv）。"""
    rs = _tsv(os.path.join(d, KIMARI_FILE), KIMARI_RETSU)
    for r in rs:
        if r["kimari"] not in kh.TAIO_ATSUKAI or not re.fullmatch(r"20[0-9]{2}-[01][0-9]-[0-3][0-9]", r["kimari_hi"]):
            raise TaioError(f"{KIMARI_FILE}：{r['shiryo']}|{r['hani']} の表 {r['n']} の扱い {r['kimari']} か日 {r['kimari_hi']} の形が違う")
    return rs


def ichi_yomi(inp, pairs, kset, taba_dir=None):
    """1回めの読み。pairs は (束の番号, a の答え, b の答え, 読んだ日) の並び → 表の行の並び（並べる前）。
    taba_dir があれば、読み手に渡した束の記述の並びと行が、答えと、入力の lock の版の行と同じかも確認する。"""
    bad, rows, kids = [], [], set()
    for t, a, b, hiduke in pairs:
        ka, kb = {k["kid"]: k for k in a["kotae"]}, {k["kid"]: k for k in b["kotae"]}
        if list(ka) != list(kb) or len(ka) != len(a["kotae"]) or len(kb) != len(b["kotae"]):
            bad.append(f"束 {t}：2人の kotae の記述の並びが違うか、同じ記述が2回ある")
            continue
        tf = os.path.join(taba_dir, f"taba-{t}.json") if taba_dir else None
        taba = {k["kid"]: k for k in json.load(open(tf, encoding="utf-8"))["kijutsu"]} if tf and os.path.exists(tf) else None
        if taba is not None and list(taba) != list(ka):
            bad.append(f"束 {t}：束の記述の並びと、答えの記述の並びが違う")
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
    return rows


def dasu_yomi(rows, pairs):
    """2回めの読み（SCHEMA.md 7.13 の (g)。出す表の扱い）。pairs は (束の番号, a の答え, b の答え, 読んだ日) の並び。
    答えは [{kid, hyo: [{n, atsukai}], kakushin, memo}]。rows の atsukai_a・atsukai_b を書き、hiduke を読んだ日の遅いほうにする。
    答えの表の並びが、その記述の中身の行のある表と同じでないか、記述が2回めの読みの対象でないか、扱いの字が違えば止まる。
    → (記述の数, 2人の扱いが一致した記述の数, 表の (a, b) の並び)"""
    kj = {}
    for r in rows:
        kj.setdefault(f"{r['shiryo']}|{r['hani']}", []).append(r)
    bad, yomi, hi = [], {}, {}
    for t, a, b, hiduke in pairs:
        ka, kb = {k["kid"]: k for k in a}, {k["kid"]: k for k in b}
        if set(ka) != set(kb):
            bad.append(f"束 {t}：2人の答えの記述が違う")
            continue
        for kid in ka:
            if kid in yomi:
                bad.append(f"{kid}：2つの束にある")
                continue
            if kid not in kj or not kh.taisho_ka(kj[kid]):
                bad.append(f"{kid}：対応の表に無いか、2回めの読みの対象でない")
                continue
            naka = sorted(int(r["n"]) for r in kj[kid] if r["n"] and (r["gyo_a"] or r["gyo_b"]))
            ya = {}
            for w, k in (("a", ka[kid]), ("b", kb[kid])):
                hs = k.get("hyo") or []
                ns = [h.get("n") for h in hs]
                if sorted(ns) != naka or len(set(ns)) != len(ns):
                    bad.append(f"{kid}：読み手 {w} の表 {ns} が、中身の行のある表 {naka} と同じでない")
                if any(h.get("atsukai") not in kh.TAIO_ATSUKAI for h in hs):
                    bad.append(f"{kid}：読み手 {w} の atsukai が {kh.TAIO_ATSUKAI} のどれかでない")
                ya[w] = {h.get("n"): h.get("atsukai") for h in hs}
            yomi[kid], hi[kid] = ya, hiduke
    nai = [kid for kid, v in kj.items() if kh.taisho_ka(v) and kid not in yomi]
    if nai:
        bad.append(f"2回めの読みの対象で、読みの無い記述 {len(nai)}：{'、'.join(nai[:10])}")
    if bad:
        raise TaioError(f"2回めの読みの出力：{len(bad)} 件\n" + "\n".join(f"  - {m}" for m in bad[:30]))
    for kid, ya in yomi.items():
        for r in kj[kid]:
            if r["n"] and (r["gyo_a"] or r["gyo_b"]):
                r["atsukai_a"], r["atsukai_b"] = ya["a"][int(r["n"])], ya["b"][int(r["n"])]
                r["hiduke"] = max(r["hiduke"], hi[kid])
    hyo = [(ya["a"][n], ya["b"][n]) for ya in yomi.values() for n in ya["a"]]
    return len(yomi), sum(1 for ya in yomi.values() if ya["a"] == ya["b"]), hyo


def kimari_tekiyo(rows, kimari):
    """依頼者の決まりを、2回めの読みが分かれた表に適用する（SCHEMA.md 7.13 の (g) の「依頼者の決まりの適用」）。
    表が無いか、2回めの読みが分かれた表でないか、同じ表が2回あれば止まる。"""
    key = {(r["shiryo"], r["hani"], r["n"]): r for r in rows}
    bad, seen = [], set()
    for k in kimari:
        kk = (k["shiryo"], k["hani"], k["n"])
        r = key.get(kk)
        if kk in seen:
            bad.append(f"{k['shiryo']}|{k['hani']} の表 {k['n']}：{KIMARI_FILE} に2回ある")
        elif r is None:
            bad.append(f"{k['shiryo']}|{k['hani']} の表 {k['n']}：対応の表に無い")
        elif not r["atsukai_a"] or r["atsukai_a"] == r["atsukai_b"]:
            bad.append(f"{k['shiryo']}|{k['hani']} の表 {k['n']}：2回めの読みが分かれた表でない（{r['atsukai_a']}・{r['atsukai_b']}）")
        else:
            r["kimari"], r["kimari_hi"] = k["kimari"], k["kimari_hi"]
        seen.add(kk)
    if bad:
        raise TaioError(f"{KIMARI_FILE}：{len(bad)} 件\n" + "\n".join(f"  - {m}" for m in bad))


def tsukuri_naoshi(inp, d=YOMI_DIR, out=sys.stdout):
    """リポジトリの中の読み（taio/yomi-kisai-hyo/）から、対応の表の行を全部作り直す（書かない）。→ 行の並び"""
    ichi, ni = yomi_files(d)
    hi = hiduke_read(d)
    nai = [t for t in ichi + ni if t not in hi]
    amari = [t for t in hi if t not in ichi + ni]
    if nai or amari:
        raise TaioError(f"{HIDUKE_FILE}：読んだ日の無い束 {nai}、読みの無い束 {amari}")
    pairs = [(t, load(os.path.join(d, f"a-{t}.json")), load(os.path.join(d, f"b-{t}.json")), hi[t]) for t in ichi]
    rows = sorted(ichi_yomi(inp, pairs, kijutsu_set(inp)), key=narabi_key)
    dpairs = [(t, json.load(open(os.path.join(d, f"a-{t}.json"), encoding="utf-8")),
               json.load(open(os.path.join(d, f"b-{t}.json"), encoding="utf-8")), hi[t]) for t in ni]
    n_d, n_d_icchi, hyo = dasu_yomi(rows, dpairs)
    kimari = kimari_read(d)
    kimari_tekiyo(rows, kimari)
    kj = {}
    for r in rows:
        kj.setdefault((r["shiryo"], r["hani"]), []).append(r)
    print(f"1回めの読み：束 {len(ichi)}、記述 {len(kj)}（2人の読みが一致 "
          f"{sum(1 for v in kj.values() if all(r['yomi'] == '一致' for r in v))}、分かれた "
          f"{sum(1 for v in kj.values() if any(r['yomi'] != '一致' for r in v))}。どの表の行も無い記述 "
          f"{sum(1 for v in kj.values() if v[0]['n'] == '')}）、表の行 {len(rows)}", file=out)
    print(f"2回めの読み：束 {len(ni)}、記述 {n_d}（2人の扱いが一致 {n_d_icchi}、分かれた {n_d - n_d_icchi}）、"
          f"表 {len(hyo)}（一致 {sum(1 for a, b in hyo if a == b)}）", file=out)
    print(f"依頼者の決まりを適用した表：{len(kimari)}", file=out)
    return rows


def kaku(rows, path=None):
    path = path or kh.TAIO_PATH
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("\t".join(kh.TAIO_RETSU) + "\n")
        for r in rows:
            f.write("\t".join(r[c] for c in kh.TAIO_RETSU) + "\n")


def kensa(inp, d=YOMI_DIR, path=None, out=sys.stdout):
    """作り直した行が、コミット済みの対応の表（taio/kisai-hyo.tsv）と同じか。→ 終了コード"""
    rows = tsukuri_naoshi(inp, d, out=out)
    mae = kh.taio_read(path or kh.TAIO_PATH)
    if mae == rows:
        print(f"{os.path.relpath(path or kh.TAIO_PATH, inputs.ROOT)} と同じ（{len(rows)} 行）", file=out)
        return 0
    ki = {(r["shiryo"], r["hani"], r["n"]): r for r in mae}
    ra = {(r["shiryo"], r["hani"], r["n"]): r for r in rows}
    chigau = [k for k in ra if k in ki and ra[k] != ki[k]]
    print(f"止めた：{os.path.relpath(path or kh.TAIO_PATH, inputs.ROOT)} と、読みから作り直した行が違う（表にだけある行 "
          f"{len(set(ki) - set(ra))}、作り直した行にだけある行 {len(set(ra) - set(ki))}、中身の違う行 {len(chigau)}、"
          f"並びの違い {'あり' if [k for k in ra if k in ki] != [k for k in ki if k in ra] else 'なし'}）", file=out)
    for k in (sorted(set(ki) - set(ra)) + sorted(set(ra) - set(ki)) + chigau)[:20]:
        a, b = ki.get(k), ra.get(k)
        diff = [c for c in kh.TAIO_RETSU if (a or {}).get(c) != (b or {}).get(c)]
        print(f"  - {k[0]}|{k[1]} の表 {k[2] or '（無し）'}：{'、'.join(diff)}", file=out)
    return 1


def torikomi(inp, dir_a, dir_b, hiduke, dasu=False, taba_dir=None, d=YOMI_DIR):
    """リポジトリの外の作業の場所に書いた読み手の出力（taba-NN.json か taba-dN.json）を、読みのフォルダに写し、読んだ日を
    hiduke.tsv に書いて、対応の表を作り直す。写す前に、1回めの読みは形と、読み手に渡した束（taba_dir）の行を確認する。
    同じ名前のファイルが読みのフォルダにあって中身が違えば、止まる（読みを上書きしない）。"""
    import shutil
    if not re.fullmatch(r"20[0-9]{2}-[01][0-9]-[0-3][0-9]", hiduke):
        raise TaioError(f"日 {hiduke} の形が違う")
    pat = "taba-d*.json" if dasu else "taba-[0-9]*.json"
    names = sorted(os.path.basename(f)[5:-5] for f in glob.glob(os.path.join(dir_a, pat)))
    names = [t for t in names if os.path.exists(os.path.join(dir_b, f"taba-{t}.json"))]
    if not names:
        raise TaioError(f"{dir_a} と {dir_b} の両方にある束が無い")
    if not dasu:
        ichi_yomi(inp, [(t, load(os.path.join(dir_a, f"taba-{t}.json")), load(os.path.join(dir_b, f"taba-{t}.json")), hiduke)
                        for t in names], kijutsu_set(inp), taba_dir)
    hi = hiduke_read(d) if os.path.exists(os.path.join(d, HIDUKE_FILE)) else {}
    for t in names:
        for w, src in (("a", dir_a), ("b", dir_b)):
            f, g = os.path.join(src, f"taba-{t}.json"), os.path.join(d, f"{w}-{t}.json")
            if os.path.exists(g) and open(f, "rb").read() != open(g, "rb").read():
                raise TaioError(f"{g} がすでにあり、中身が違う（読みを上書きしない。束の番号を変えて読み直す）")
    os.makedirs(d, exist_ok=True)
    for t in names:
        for w, src in (("a", dir_a), ("b", dir_b)):
            shutil.copyfile(os.path.join(src, f"taba-{t}.json"), os.path.join(d, f"{w}-{t}.json"))
        hi.setdefault(t, hiduke)
    with open(os.path.join(d, HIDUKE_FILE), "w", encoding="utf-8", newline="") as f:
        f.write("\t".join(HIDUKE_RETSU) + "\n")
        for t in sorted(hi, key=lambda x: (x.startswith("d"), int(x.lstrip("d")))):
            f.write(f"{t}\t{hi[t]}\n")
    print(f"写した束 {len(names)}（{'、'.join(names)}）")
    kaku(tsukuri_naoshi(inp, d))
    return 0


def kimari_tsuika(inp, kid, n, atsukai, hi, chu, d=YOMI_DIR):
    """依頼者の決まりを適用する表を kimari.tsv に足し、対応の表を作り直す。適用できない表なら、何も書かずに止まる。"""
    shiryo, _, hani = kid.partition("|")
    kimari = kimari_read(d)
    kimari.append(dict(shiryo=shiryo, hani=hani, n=str(n), kimari=atsukai, kimari_hi=hi, chu=chu))
    path = os.path.join(d, KIMARI_FILE)
    mae = open(path, encoding="utf-8").read()
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("\t".join(KIMARI_RETSU) + "\n")
        for k in kimari:
            f.write("\t".join(k[c] for c in KIMARI_RETSU) + "\n")
    try:
        rows = tsukuri_naoshi(inp, d)
    except TaioError:
        with open(path, "w", encoding="utf-8", newline="") as f:   # 適用できなければ、kimari.tsv をもとに戻す
            f.write(mae)
        raise
    kaku(rows)
    print(f"{kid} の表 {n}：依頼者の決まりの扱い {atsukai}（{hi}）を {KIMARI_FILE} に足し、対応の表を作り直した")
    return 0


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--kensa", action="store_true", help="読みのフォルダから作り直し、コミット済みの対応の表と同じかを確認する")
    ap.add_argument("--kaku", action="store_true", help="読みのフォルダから作り直し、対応の表を書く")
    ap.add_argument("--torikomi", nargs=2, metavar=("DIR_A", "DIR_B"), help="作業の場所の読み手の出力を、読みのフォルダに写す")
    ap.add_argument("--dasu", action="store_true", help="--torikomi で、2回めの読み（taba-dN.json）を写す")
    ap.add_argument("--zairyo", help="--torikomi で、読み手に渡した束のフォルダ（1回めの読み。束の行を入力と照合する）")
    ap.add_argument("--hiduke", default=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d"))
    ap.add_argument("--kimari", nargs=4, metavar=("KID", "N", "ATSUKAI", "HI"), help="依頼者の決まりを適用する表を足す")
    ap.add_argument("--chu", default="", help="--kimari で、kimari.tsv の chu に書く字（その表の行がどの形か）")
    a = ap.parse_args(argv)
    try:
        if a.kensa:
            return kensa(inputs.Inputs())
        if a.kaku:
            kaku(tsukuri_naoshi(inputs.Inputs()))
            return 0
        if a.torikomi:
            return torikomi(inputs.Inputs(), a.torikomi[0], a.torikomi[1], a.hiduke, a.dasu, a.zairyo)
        if a.kimari:
            return kimari_tsuika(inputs.Inputs(), *a.kimari, a.chu)
    except TaioError as e:
        print(f"止めた：{e}")
        return 1
    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
