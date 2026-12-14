"""指標の表の段落の記述と、計画ライブラリの指標と表の対応（SCHEMA.md 7.22。2026-12-14 の依頼者の決定）。

生成AIの読み手2人が、指標の表の段落の記述（taio/kisai.tsv の hyo が 1 の行から作る記述）を1件ずつ読んで決めた、出す指標と表と、
段落の行の扱いから、3つの表を作る。読み方は SKILL.md 4.15。
  taio/kisai-shihyo.tsv      記述と指標（計画、tab、ブロックの番号、指標の位置）ごとの、2人の扱い
  taio/kisai-shihyo-hyo.tsv  記述と表の形のブロックごとの、2人の扱いと、表組で出す行
  taio/kisai-shihyo-gyo.tsv  記述と段落の行ごとの、2人の扱い

読みと指示は、リポジトリの中の taio/yomi-shihyo/ に置く（CLAUDE.md「進め方」）。表は、このフォルダのファイルと入力だけから作り直せる。
手で行を書かない。
  a-NN.json・b-NN.json、a2-01.json・b2-01.json   読み手 a・b の出力（束 NN。a2-01・b2-01 は束01の読み直し）
  shiji-yomite-v1.md 〜 shiji-yomite-v4.md         読み手への指示の文（1つめから4つめの直し）。yomite-prompt.txt は読み手を立てるときに渡した文
  hiduke.tsv   読み手の出力の組ごとの、束の番号、指示の文、読んだ日（列 a・b・taba・shiji・hiduke）
  kumi.tsv     記述ごとに、どの組の読みを使うかと、読み手に渡した束の字の sha（列 shiryo・hani・a・b・sha_gyo・sha_kouho）

使い方：
  python3 -B tools/kisai_shihyo.py --kensa
      読みのフォルダから作り直し、コミット済みの3つの表と同じかを確認する（tools/kensa.py に入っている）。読み手に渡した束の字が、
      入力の lock の版で作り直した束の字と違う記述があれば、その記述を示して止まる。
  python3 -B tools/kisai_shihyo.py --kaku
      読みのフォルダから作り直し、3つの表を書く。
  python3 -B tools/kisai_shihyo.py --torikomi <作業の場所> --zairyo <束のフォルダ> [--hiduke YYYY-MM-DD]
      作業の場所の読み手の出力と指示の文を読みのフォルダに写し、kumi.tsv と hiduke.tsv を書いて、3つの表を作り直す（2026-12-14 の
      読みの取り込み。どの記述にどの組の読みを使うかは KUMI_KIMARI）。
"""
import argparse
import collections
import csv
import datetime
import json
import os
import re
import shutil
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import inputs  # noqa: E402
import kisai as ks  # noqa: E402
import kisai_hyo as kh  # noqa: E402
import shihyo_taba as st  # noqa: E402

YOMI_DIR = os.path.join(inputs.ROOT, "taio", "yomi-shihyo")
PATH = dict(shihyo=os.path.join(inputs.ROOT, "taio", "kisai-shihyo.tsv"),
            hyo=os.path.join(inputs.ROOT, "taio", "kisai-shihyo-hyo.tsv"),
            gyo=os.path.join(inputs.ROOT, "taio", "kisai-shihyo-gyo.tsv"))
RETSU = dict(shihyo=["shiryo", "hani", "n", "keikaku", "tab", "block", "ichi", "atsukai_a", "atsukai_b", "yomi", "hiduke", "sha"],
             hyo=["shiryo", "hani", "n", "keikaku", "tab", "block", "atsukai_a", "atsukai_b", "yomi", "hyo_gyo", "hiduke", "sha"],
             gyo=["shiryo", "hani", "gyo", "atsukai_a", "atsukai_b", "yomi"])
KUMI_FILE, KUMI_RETSU = "kumi.tsv", ["shiryo", "hani", "a", "b", "sha_gyo", "sha_kouho"]
HIDUKE_FILE, HIDUKE_RETSU = "hiduke.tsv", ["a", "b", "taba", "shiji", "hiduke"]
SHIJI = ["shiji-yomite-v1.md", "shiji-yomite-v2.md", "shiji-yomite-v3.md", "shiji-yomite-v4.md"]
YOMI_HOKA = tuple(SHIJI) + ("yomite-prompt.txt", KUMI_FILE, HIDUKE_FILE)
RE_YOMI = re.compile(r"([ab])(2?)-([0-9]{2})\.json")

# 扱い（SKILL.md 4.15）
DASU, ZU, DASANAI, FUMEI = "dasu", "zu", "dasanai", "fumei"
ATSUKAI = (DASU, ZU, DASANAI, FUMEI)
DERU = (DASU, ZU)                       # 2人ともこのどちらかなら出す
NOZOKU, KUZURE, NOKOSU = "nozoku", "kuzure", "nokosu"
GYO_ATSUKAI = (NOZOKU, KUZURE, NOKOSU)
ICCHI, WAKARE = "一致", "分かれた"

# 2026-12-14 の読みの組（読み手の出力の組 → 束の番号、指示の文。hiduke.tsv に写す）
KUMI_2026_12_14 = [("a-01.json", "b-01.json", "01", "shiji-yomite-v1.md"),
                   ("a2-01.json", "b2-01.json", "01", "shiji-yomite-v2.md")] + \
    [(f"a-0{i}.json", f"b-0{i}.json", f"0{i}", "shiji-yomite-v2.md") for i in range(2, 6)] + \
    [("a-06.json", "b-06.json", "06", "shiji-yomite-v3.md")] + \
    [(f"a-0{i}.json", f"b-0{i}.json", f"0{i}", "shiji-yomite-v4.md") for i in range(7, 10)]
# 作業の場所のファイルの名前 → 読みのフォルダの名前（指示の文は、直しの順に v1〜v4 の名前にする）
SHIJI_MOTO = {"shiji-yomite-v1.md": "shiji-yomite-v1.md", "shiji-yomite-v2.md": "shiji-yomite-v2.md",
              "shiji-yomite-v3.md": "shiji-yomite-v3.md", "shiji-yomite.md": "shiji-yomite-v4.md",
              "yomite-prompt.txt": "yomite-prompt.txt"}

# ページの番号だけの行（「- 4 -」の形。docs/design.md 4節の3）
RE_PAGE_NO = re.compile(r"^\s*[-－—–‐ー]\s*[0-9０-９]+\s*[-－—–‐ー]\s*$")

_CACHE = {}


class ShihyoError(Exception):
    pass


def _tsv(path, retsu):
    with open(path, encoding="utf-8", newline="") as f:
        r = csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
        if r.fieldnames != retsu:
            raise ShihyoError(f"{path} の列が {retsu} でない（{r.fieldnames}）")
        return list(r)


def _kaku_tsv(path, retsu, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("\t".join(retsu) + "\n")
        for r in rows:
            f.write("\t".join(r[c] for c in retsu) + "\n")


def kumi_kimari(ids_by_file):
    """読みの組ごとの記述の ID の集まり（ファイルの名前 → 集まり）→ 記述の ID → 使う組 (a, b)（SCHEMA.md 7.22。2026-12-14）。
    表の候補のある記述は束07〜09、残りは束06 にあれば束06、無ければ束01〜05（束01 は a2-01・b2-01）。使わない読みは a-01・b-01 と、
    読み直しで置き換わった束01〜06 の件。"""
    out = {}
    for t in ("07", "08", "09"):
        for i in ids_by_file[f"a-{t}.json"]:
            if i in out:
                raise ShihyoError(f"{i}：束07〜09 の2つにある")
            out[i] = (f"a-{t}.json", f"b-{t}.json")
    for i in ids_by_file["a-06.json"]:
        out.setdefault(i, ("a-06.json", "b-06.json"))
    mae = set()
    for a, b in [("a2-01.json", "b2-01.json")] + [(f"a-0{t}.json", f"b-0{t}.json") for t in range(2, 6)]:
        for i in ids_by_file[a]:
            if i in mae:
                raise ShihyoError(f"{i}：束01〜05 の2つにある")
            mae.add(i)
            out.setdefault(i, (a, b))
    return out


def narabi_key(shiryo, hani):
    m = ks.RE_SHIRYO.match(shiryo)
    ns = ks.bangou(hani)
    return (m.group(1), m.group(3) or "", m.group(4) or "", int(m.group(5)), ns[0], hani)


# ---- 出すものを決める（SCHEMA.md 7.22。画面と MCP の応答で同じ） ----

def nf(t):
    """字 → NFKC にし、数字の桁区切りの「,」を除いた字。"""
    return re.sub(r"(?<=\d),(?=\d{3})", "", unicodedata.normalize("NFKC", t or ""))


def nums(t):
    """字 → 数値の字の集まり（nf のあと。1けたの数も含む）。指標と表の重なりの判定に使う。"""
    return set(re.findall(r"\d+(?:\.\d+)?", nf(t)))


def suji2(t):
    """字 → 数値の字の集まり（nf のあと。数字が2つ以上のものだけ）。表の行を結ぶときに使う。"""
    return {x for x in re.findall(r"\d+(?:\.\d+)?", nf(t)) if len(re.sub(r"\D", "", x)) >= 2}


def gyo_awase(a, b):
    """2人の行の扱い → 行の扱い。同じならその扱い、分かれたら、nokosu を含む組は nokosu、ほかの組は kuzure（SCHEMA.md 7.22）。"""
    if a == b:
        return a
    return NOKOSU if NOKOSU in (a, b) else KUZURE


def deru(a, b):
    return a in DERU and b in DERU


def hyo_musubu(rows, nozoku_gyo):
    """表の形のブロックの行の並び、nozoku の段落の行の字の並び → 出す行の番号（1から）の並び（SCHEMA.md 7.22 の「表の行」）。
    行の名前（1列め。NFKC にして空白を除き、2字以上）が nozoku の行の字にあるか、ほかの欄の数値の字（数字が2つ以上）が
    nozoku の行の数値の字にある行を結ぶ。結べた行が無いときは、全部の行。"""
    text = re.sub(r"\s", "", nf("".join(nozoku_gyo)))
    ns = suji2(" ".join(nozoku_gyo))
    keep = []
    for i, r in enumerate(rows, 1):
        name = re.sub(r"\s", "", nf(r[0] if r else ""))
        if (len(name) >= 2 and name in text) or any(x in ns for c in r[1:] for x in suji2(c)):
            keep.append(i)
    return keep or list(range(1, len(rows) + 1))


def sou_onaji(inp, shiryo, key):
    """表の形のブロックの key → そのページの資料の表の層の表のうち、同じ表を指すもの（tools/kisai_hyo.py の awase）と、
    層の表で出せるか。層のファイルが無いか、同じ表を指す層の表が無ければ (None, None)。"""
    tables = kh.sou_hyo_of(inp, shiryo)
    if not tables:
        return None, None
    for t in tables:
        onaji, icchi = kh.awase(inp, shiryo, t, tables)
        if any(tuple(b["key"]) == tuple(key) for b in onaji):
            return t, bool(icchi) and kh.dasu_sou(t) and not kh.mitei_ooi(t)
    return None, None


def kimeru(inp, shiryo, gyo, kouho, hyo_kouho, at_shihyo, at_hyo, at_gyo):
    """記述の材料と2人の扱い → 出すもの（SCHEMA.md 7.22、docs/design.md 4節）。
    gyo は段落の行の字、kouho は shihyo_taba.shihyo_kouho の並び、hyo_kouho は shihyo_taba.hyo_kouho の並び、
    at_shihyo・at_hyo は候補の番号 → (a, b)、at_gyo は行ごとの (a, b)。
    → dict(gyo（引用に出す行の字）, link（ページを示す文を出すか）, hyo（出す表の並び。表の形のブロックは kouho の形に ichibu を
    足したもの、資料の表の層の表は kind が sou のもの）, hyo_gyo（候補の表の番号 → 表組で出す行の字）, kpi, targets（出す指標）,
    kakunin（ari・nashi・mix）, shutten（表のもとの資料の場所の並び）, kasanari（表と重なるので出さない指標の名前）)"""
    atsu = [gyo_awase(a, b) for a, b in at_gyo]
    noz = [g for g, x in zip(gyo, atsu) if x == NOZOKU]
    idx = [i for i, (g, x) in enumerate(zip(gyo, atsu)) if x == NOKOSU and not RE_PAGE_NO.match(g)]
    out_gyo = [gyo[i] for i in idx]
    link = KUZURE in atsu
    ok = {tuple(x["key"]): x for x in kh.kouho(inp, shiryo)}
    hyo, hyo_gyo, cells, sou_deta = [], {}, set(), set()
    for h in hyo_kouho:
        k = (h["key"]["keikaku"], h["key"]["tab"], h["key"]["block"])
        hyo_gyo[h["n"]] = ""
        if not deru(*at_hyo[h["n"]]) or not h["daseru"]:
            continue
        if k not in ok:
            raise ShihyoError(f"{shiryo}：表 {h['n']} が kisai_hyo.kouho に無い")
        t, dasenu = sou_onaji(inp, shiryo, k)
        if t is not None:
            # 資料の表の層のファイルがあるページ：層の表を先に出す（SCHEMA.md 7.13。同じ表を指すブロックは使わない）
            hyo_gyo[h["n"]] = f"sou:{t['key'][3]}" if dasenu else f"link:{t['key'][3]}"
            if not dasenu:
                link = True
                continue
            if t["key"] in sou_deta:
                continue
            sou_deta.add(t["key"])
            hyo.append(dict(t, kind="sou", icchi=True))
            mg = max(0, min(t["mg"], len(t["masu"])))
            cells |= {n for r in t["masu"][mg:] for c in r for n in nums(c)}
            continue
        ns = hyo_musubu(ok[k]["rows"], noz)
        rows = [ok[k]["rows"][i - 1] for i in ns]
        hyo_gyo[h["n"]] = kh.gyo_ji(ns)
        hyo.append(dict(ok[k], rows=rows, ichibu=len(rows) < len(ok[k]["rows"]), zen=len(ok[k]["rows"])))
        cells |= {n for r in rows for c in r for n in nums(c)}
    kpi, tg, kasanari, srcs = [], [], [], []
    for r in kouho:
        if not deru(*at_shihyo[r["n"]]):
            continue
        it = r["_it"][0]
        vs = [it["value"]] if r["shurui"] == "kpi_grid" else [it["base"], it["target"]]
        vs = [nf(v) for v in vs if v]
        if hyo and vs and all(v in cells for v in vs):
            kasanari.append(it["label"])
            continue
        row = dict(it, kakunin=all(x["kakunin"] for x in r["_it"]))
        (kpi if r["shurui"] == "kpi_grid" else tg).append(row)
        srcs += [s for s in r["_src"] if s not in srcs]
    kk = {x["kakunin"] for x in kpi + tg}
    kakunin = "mix" if len(kk) == 2 else "ari" if True in kk else "nashi"
    pid, file, pg = ks.plan_of(shiryo), shiryo.split("/")[1], ks.page_of(shiryo)
    onaji = len(srcs) == 1 and ks.pdf_pages(inp.plan(pid), file, srcs[0]) == {pg}
    return dict(gyo=out_gyo, gyo_idx=idx, link=link, hyo=hyo, hyo_gyo=hyo_gyo, kpi=kpi, targets=tg, kakunin=kakunin,
                shutten=[] if onaji or not (kpi or tg) else srcs, kasanari=kasanari)


# ---- 読みから表を作る ----

def yomi_files(d=YOMI_DIR):
    """読みのフォルダ → 読み手の出力の名前の並び。決まった名前でないファイルと、a・b がそろっていない組があれば止まる。"""
    if not os.path.isdir(d):
        raise ShihyoError(f"読みのフォルダ {d} が無い")
    names, bad = [], []
    for name in sorted(os.listdir(d)):
        if RE_YOMI.fullmatch(name):
            names.append(name)
        elif name not in YOMI_HOKA:
            bad.append(name)
    for n in names:
        m = RE_YOMI.fullmatch(n)
        aite = f"{'b' if m.group(1) == 'a' else 'a'}{m.group(2)}-{m.group(3)}.json"
        if aite not in names:
            bad.append(f"{n} の相手 {aite} が無い")
    for n in YOMI_HOKA:
        if not os.path.exists(os.path.join(d, n)):
            bad.append(f"{n} が無い")
    if bad:
        raise ShihyoError(f"読みのフォルダ {d}：{len(bad)} 件：{'、'.join(bad)}")
    return names


def kumi_read(d=YOMI_DIR):
    return _tsv(os.path.join(d, KUMI_FILE), KUMI_RETSU)


def hiduke_read(d=YOMI_DIR):
    rs = _tsv(os.path.join(d, HIDUKE_FILE), HIDUKE_RETSU)
    for r in rs:
        if not re.fullmatch(r"20[0-9]{2}-[01][0-9]-[0-3][0-9]", r["hiduke"]) or r["shiji"] not in SHIJI:
            raise ShihyoError(f"{HIDUKE_FILE}：{r['a']} の日 {r['hiduke']} か指示の文 {r['shiji']} の形が違う")
    return rs


def yomi_kensa(kid, w, y, t):
    """読み手1人の記述1つの出力 → 問題の並び。候補の指標・表と段落の行の全部に、決まった扱いがちょうど1つあること。"""
    bad = []
    for k, vals in (("shihyo", ATSUKAI), ("hyo", ATSUKAI), ("gyo", GYO_ATSUKAI)):
        ns = [x.get("n") for x in y.get(k, [])]
        if ns != [x["n"] for x in t.get(k, [])]:
            bad.append(f"{kid}：読み手 {w} の {k} の番号の並びが、束と違う")
        if any(x.get("atsukai") not in vals for x in y.get(k, [])):
            bad.append(f"{kid}：読み手 {w} の {k} の扱いが {vals} のどれかでない")
    return bad


def tsukuri_naoshi(inp, d=YOMI_DIR, out=sys.stdout):
    """読みのフォルダから3つの表の行を作り直す（書かない）。→ (dict(shihyo, hyo, gyo の行の並び), 束の字が変わった記述の並び)"""
    names = yomi_files(d)
    hi = {(r["a"], r["b"]): r for r in hiduke_read(d)}
    kumi = kumi_read(d)
    used = {(r["a"], r["b"]) for r in kumi}
    pairs = {(n, "b" + n[1:]) for n in names if n.startswith("a")}
    if set(hi) != pairs:
        raise ShihyoError(f"{HIDUKE_FILE} の組と、読み手の出力の組が違う（{sorted(set(hi) ^ pairs)}）")
    if not used <= pairs:
        raise ShihyoError(f"{KUMI_FILE} に、読み手の出力の無い組がある（{sorted(used - pairs)}）")
    yomi = {}
    for n in names:
        yomi[n] = {x["kijutsu"]: x for x in json.load(open(os.path.join(d, n), encoding="utf-8"))}
    jk = st.jiko_of(st.kijutsu_hyo(inp))
    kij = {(s, h) for s, h in jk}
    rows = dict(shihyo=[], hyo=[], gyo=[])
    bad, kawatta, seen = [], [], set()
    for r in sorted(kumi, key=lambda r: narabi_key(r["shiryo"], r["hani"])):
        s, h = r["shiryo"], r["hani"]
        kid = f"{s}#{h}"
        if (s, h) in seen:
            bad.append(f"{kid}：{KUMI_FILE} に2回ある")
            continue
        seen.add((s, h))
        if (s, h) not in kij:
            bad.append(f"{kid}：指標の表の記述に無い")
            continue
        t = st.taba1(inp, s, h, jk[(s, h)])
        if st.taba_sha(t) != (r["sha_gyo"], r["sha_kouho"]):
            kawatta.append(kid)
            continue
        ya, yb = yomi[r["a"]].get(kid), yomi[r["b"]].get(kid)
        if ya is None or yb is None:
            bad.append(f"{kid}：{r['a']} か {r['b']} に読みが無い")
            continue
        e = yomi_kensa(kid, "a", ya, t) + yomi_kensa(kid, "b", yb, t)
        if e:
            bad += e
            continue
        hiduke = hi[(r["a"], r["b"])]["hiduke"]
        kouho = st.shihyo_kouho(ks.shihyo_of(inp, s))
        hk = st.hyo_kouho(inp, s)
        at_s = {x["n"]: (x["atsukai"], z["atsukai"]) for x, z in zip(ya["shihyo"], yb["shihyo"])}
        at_h = {x["n"]: (x["atsukai"], z["atsukai"]) for x, z in zip(ya.get("hyo", []), yb.get("hyo", []))}
        at_g = [(x["atsukai"], z["atsukai"]) for x, z in zip(ya["gyo"], yb["gyo"])]
        k = kimeru(inp, s, [g["ji"] for g in t["gyo"]], kouho, hk, at_s, at_h, at_g)
        for c in kouho:
            a, b = at_s[c["n"]]
            for key, j in c["_moto"]:
                rows["shihyo"].append(dict(shiryo=s, hani=h, n=str(c["n"]), keikaku=key[0], tab=key[1], block=str(key[2]),
                                           ichi=str(j), atsukai_a=a, atsukai_b=b, yomi=ICCHI if a == b else WAKARE,
                                           hiduke=hiduke, sha=r["sha_gyo"]))
        for c in hk:
            a, b = at_h[c["n"]]
            rows["hyo"].append(dict(shiryo=s, hani=h, n=str(c["n"]), keikaku=c["key"]["keikaku"], tab=c["key"]["tab"],
                                    block=str(c["key"]["block"]), atsukai_a=a, atsukai_b=b, yomi=ICCHI if a == b else WAKARE,
                                    hyo_gyo=k["hyo_gyo"][c["n"]], hiduke=hiduke, sha=r["sha_gyo"]))
        for g, (a, b) in zip(t["gyo"], at_g):
            rows["gyo"].append(dict(shiryo=s, hani=h, gyo=str(g["n"]), atsukai_a=a, atsukai_b=b,
                                    yomi=ICCHI if a == b else WAKARE))
    nai = sorted(f"{s}#{h}" for s, h in kij if (s, h) not in seen)
    if nai:
        bad.append(f"読みの無い指標の表の記述 {len(nai)}：{'、'.join(nai[:10])}")
    if bad:
        raise ShihyoError(f"読み：{len(bad)} 件\n" + "\n".join(f"  - {m}" for m in bad[:30]))
    print(f"記述 {len(seen)}（束の字が入力の lock の版と違う記述 {len(kawatta)}）、指標の行 {len(rows['shihyo'])}"
          f"（一致 {sum(r['yomi'] == ICCHI for r in rows['shihyo'])}）、表の行 {len(rows['hyo'])}"
          f"（一致 {sum(r['yomi'] == ICCHI for r in rows['hyo'])}）、段落の行 {len(rows['gyo'])}"
          f"（一致 {sum(r['yomi'] == ICCHI for r in rows['gyo'])}）", file=out)
    return rows, kawatta


def kaku(rows):
    for k in PATH:
        _kaku_tsv(PATH[k], RETSU[k], rows[k])


def kensa(inp, d=YOMI_DIR, out=sys.stdout):
    """作り直した行が、コミット済みの3つの表と同じか。束の字が変わった記述が無いか。→ 終了コード"""
    rows, kawatta = tsukuri_naoshi(inp, d, out=out)
    rc = 0
    if kawatta:
        print(f"止めた：読み手に渡した束の字（段落の行か候補）が、入力の lock の版で作り直した束の字と違う記述 {len(kawatta)}"
              "（読み直すまでは、引用だけを出す）", file=out)
        for k in kawatta[:20]:
            print(f"  - {k}", file=out)
        rc = 1
    for k in PATH:
        mae = _tsv(PATH[k], RETSU[k]) if os.path.exists(PATH[k]) else []
        name = os.path.relpath(PATH[k], inputs.ROOT)
        if mae == rows[k]:
            print(f"{name} と同じ（{len(mae)} 行）", file=out)
            continue
        rc = 1
        chigau = [i for i, (a, b) in enumerate(zip(mae, rows[k])) if a != b]
        print(f"止めた：{name} と、読みから作り直した行が違う（表 {len(mae)} 行、作り直した行 {len(rows[k])} 行、"
              f"中身の違う行 {len(chigau)}）", file=out)
        for i in chigau[:20]:
            diff = [c for c in RETSU[k] if mae[i][c] != rows[k][i][c]]
            print(f"  - {rows[k][i]['shiryo']}#{rows[k][i]['hani']} の行 {i + 1}：{'、'.join(diff)}", file=out)
    return rc


def torikomi(inp, src, taba_dir, hiduke, d=YOMI_DIR):
    """作業の場所（src）の読み手の出力と指示の文を、読みのフォルダに写し、kumi.tsv と hiduke.tsv を書いて、3つの表を作り直す。
    読み手に渡した束（taba_dir の taba-NN.json）の字の sha を kumi.tsv に書く。読みのフォルダに同じ名前のファイルがあって中身が
    違えば止まる（読みを上書きしない）。"""
    if not re.fullmatch(r"20[0-9]{2}-[01][0-9]-[0-3][0-9]", hiduke):
        raise ShihyoError(f"日 {hiduke} の形が違う")
    files = {}
    for a, b, _, _ in KUMI_2026_12_14:
        files[a], files[b] = a, b
    files.update(SHIJI_MOTO)
    for f, g in files.items():
        if not os.path.exists(os.path.join(src, f)):
            raise ShihyoError(f"{os.path.join(src, f)} が無い")
        p = os.path.join(d, g)
        if os.path.exists(p) and open(p, "rb").read() != open(os.path.join(src, f), "rb").read():
            raise ShihyoError(f"{p} がすでにあり、中身が違う（読みを上書きしない）")
    ids = {}
    taba = {}
    for a, b, tn, _ in KUMI_2026_12_14:
        ya = json.load(open(os.path.join(src, a), encoding="utf-8"))
        yb = json.load(open(os.path.join(src, b), encoding="utf-8"))
        tt = json.load(open(os.path.join(taba_dir, f"taba-{tn}.json"), encoding="utf-8"))
        if [x["kijutsu"] for x in ya] != [x["kijutsu"]["id"] for x in tt] or [x["kijutsu"] for x in yb] != [x["kijutsu"]["id"] for x in tt]:
            raise ShihyoError(f"{a}・{b}：記述の並びが、束 taba-{tn}.json と違う")
        ids[a] = [x["kijutsu"] for x in ya]
        for x in tt:
            taba[(a, x["kijutsu"]["id"])] = x
    km = kumi_kimari(ids)
    os.makedirs(d, exist_ok=True)
    for f, g in files.items():
        shutil.copyfile(os.path.join(src, f), os.path.join(d, g))
    _kaku_tsv(os.path.join(d, HIDUKE_FILE), HIDUKE_RETSU,
              [dict(a=a, b=b, taba=tn, shiji=sj, hiduke=hiduke) for a, b, tn, sj in KUMI_2026_12_14])
    kumi = []
    for kid, (a, b) in km.items():
        s, _, h = kid.partition("#")
        sg, sk = st.taba_sha(taba[(a, kid)])
        kumi.append(dict(shiryo=s, hani=h, a=a, b=b, sha_gyo=sg, sha_kouho=sk))
    kumi.sort(key=lambda r: narabi_key(r["shiryo"], r["hani"]))
    _kaku_tsv(os.path.join(d, KUMI_FILE), KUMI_RETSU, kumi)
    print(f"写したファイル {len(files)}、記述 {len(kumi)}（"
          + "、".join(f"{a} {n}" for a, n in collections.Counter(r["a"] for r in kumi).items()) + "）")
    rows, kawatta = tsukuri_naoshi(inp, d)
    if kawatta:
        print(f"注意：束の字が入力の lock の版と違う記述 {len(kawatta)}：{'、'.join(kawatta)}")
    kaku(rows)
    return 0


# ---- 出すとき（tools/build_mcp.py、tools/build_note.py、tools/gamen.py） ----

def _hyo_cache():
    if "taio" not in _CACHE:
        if not all(os.path.exists(p) for p in PATH.values()):
            _CACHE["taio"] = None
        else:
            by = {}
            for k in PATH:
                for r in _tsv(PATH[k], RETSU[k]):
                    by.setdefault((r["shiryo"], r["hani"]), dict(shihyo=[], hyo=[], gyo=[]))[k].append(r)
            km = {(r["shiryo"], r["hani"]): r for r in kumi_read()} if os.path.exists(os.path.join(YOMI_DIR, KUMI_FILE)) else {}
            _CACHE["taio"] = (by, km)
    return _CACHE["taio"]


def dasu(inp, x):
    """指標の表の記述（tools/kisai.py の kijutsu の要素で hyo が空でないもの）→ kimeru の結果。対応の表に記録が無い記述と、
    読み手に渡した束の字が入力の版で変わった記述は None（引用だけを出す。SCHEMA.md 7.22）。"""
    k = ("dasu", id(inp), x["source"], x["hani"])
    if k in _CACHE:
        return _CACHE[k]
    c = _hyo_cache()
    r = None
    if c is not None and (x["source"], x["hani"]) in c[0] and (x["source"], x["hani"]) in c[1]:
        by, km = c[0][(x["source"], x["hani"])], c[1][(x["source"], x["hani"])]
        t = st.taba1(inp, x["source"], x["hani"], [])
        if st.taba_sha(t) == (km["sha_gyo"], km["sha_kouho"]):
            kouho = st.shihyo_kouho(ks.shihyo_of(inp, x["source"]))
            hk = st.hyo_kouho(inp, x["source"])
            at_s = {int(q["n"]): (q["atsukai_a"], q["atsukai_b"]) for q in by["shihyo"]}
            at_h = {int(q["n"]): (q["atsukai_a"], q["atsukai_b"]) for q in by["hyo"]}
            at_g = [(q["atsukai_a"], q["atsukai_b"]) for q in by["gyo"]]
            if len(at_g) == len(t["gyo"]) and set(at_s) == {c_["n"] for c_ in kouho} and set(at_h) == {h["n"] for h in hk}:
                r = kimeru(inp, x["source"], [g["ji"] for g in t["gyo"]], kouho, hk, at_s, at_h, at_g)
    _CACHE[k] = r
    return r


def shogo_ok(inp, x, d):
    """引用に出す行の字（読めない字の印で分けた部分）が、記述の段落の字に、段落ごとに、その順にあるか（SCHEMA.md 7.13 の照合と
    同じ。tools/build_note.py の検査が使う）。"""
    import shogo
    gp = st.page_gyo(inp, x["source"])
    ns = ks.bangou(x["hani"])
    para_of = [p for p in range(len(ns)) for _ in gp[ns[p] - 1]]
    ps = ks.page_danraku(inp, x["source"]) or []
    parts = []
    for p in range(len(ns)):
        if p:
            parts.append("\n")
        for i in d["gyo_idx"]:
            if para_of[i] == p:
                parts += [None] + shogo.kuzure(d["gyo"][d["gyo_idx"].index(i)])[0]
    return shogo.junban_ni_aru(parts, [ps[n - 1] for n in ns])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--kensa", action="store_true")
    ap.add_argument("--kaku", action="store_true")
    ap.add_argument("--torikomi")
    ap.add_argument("--zairyo")
    ap.add_argument("--hiduke", default=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d"))
    a = ap.parse_args(argv)
    try:
        if a.kensa:
            return kensa(inputs.Inputs())
        if a.kaku:
            rows, kawatta = tsukuri_naoshi(inputs.Inputs())
            kaku(rows)
            return 1 if kawatta else 0
        if a.torikomi:
            if not a.zairyo:
                raise ShihyoError("--torikomi には --zairyo（読み手に渡した束のフォルダ）が要る")
            return torikomi(inputs.Inputs(), a.torikomi, a.zairyo, a.hiduke)
    except ShihyoError as e:
        print(f"止めた：{e}")
        return 1
    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
