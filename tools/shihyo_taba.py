"""計画の指標の表の段落の記述を、生成AIの読み手2人が読むための束を作る（SCHEMA.md 7.22、SKILL.md 4.15。2026-12-14）。

束の1件は、記述（taio/kisai.tsv の hyo が 1 の行から tools/kisai.py の kijutsu で作る記述のうち、そのページを出典とする計画の
指標があるもの）1つで、次を持つ。読み手への指示は taio/yomi-shihyo/shiji-yomite-v4.md。
  kijutsu   id（資料のページの ID と段落の範囲を「#」でつないだもの）、shiryo、hani、jiko（その記述を使う論点の ID の並び）
  gyo       段落の行（番号つき。tools/kisai.py の danraku_gyo で分けた、行をつなぐ前の行）
  shihyo    そのページを出典とする、計画のデータの指標の候補（名前・数値・単位・時点が全部同じ指標は1つ）
  hyo       そのページを出典とする、計画のデータの表の形のブロックの候補（daseru は SCHEMA.md 7.13 の「表組で出すもの」の
            条件1〜3 に当たるか）

束は入力から作り直せるので、リポジトリには置かない（CLAUDE.md「進め方」）。読み手に渡した束の字が、入力の lock の版で作り直した
字と同じかは、tools/kisai_shihyo.py が sha で確認する。

使い方（入力の場所は環境変数 HINO_CONTEXT_INPUTS、HINO_CONTEXT_RONTEN で指定する）：
  python3 -B tools/shihyo_taba.py <資料のページの ID>#<範囲> [...] [-o 出力.json]   束（JSON の配列）を作る
  python3 -B tools/shihyo_taba.py --zenbu <フォルダ>                                指標の表の記述の全部で、件ごとに束を書く
  python3 -B tools/shihyo_taba.py --hyo-taba <フォルダ> [--hajime 7]               表の候補のある件だけを3つに分けて
                                                                                     taba-07〜09.json に書く
2026-12-14 の読みでは、束01〜06 は表の候補（hyo）を持たない形で作った（4つめの直しの前）。表の候補の無い件は、どちらの形でも
hyo が空なので、作り直した束と字が同じになる。
"""
import argparse
import collections
import hashlib
import json
import os
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import inputs  # noqa: E402
import kisai as ks  # noqa: E402
import kisai_hyo as kh  # noqa: E402  計画の JSON の table のブロックを表組にする条件（SCHEMA.md 7.13 の「表組で出すもの」の1〜3）

# 束の指標の候補の、数値の欄の名前（読み手への指示の1節。束の字。画面の言葉ではない）
ATAI_NA = dict(suchi="数値", base="基準の数値", target="目標の数値")


class TabaError(ValueError):
    pass


def page_gyo(inp, shiryo):
    """資料のページの ID → 段落ごとの行の並び（tools/kisai.py の page_danraku と同じ文字から、danraku_gyo で分ける）。"""
    m = ks.RE_SHIRYO.match(shiryo)
    if not m:
        raise TabaError(f"資料のページの ID の形が違う（{shiryo}）")
    if not m.group(2) and m.group(3) in ks.KAKI_KEIKAKU:
        raise TabaError(f"書き写しの計画のページで、行をつなぐ前の行が無い（{shiryo}）")
    p = int(m.group(5))
    t = inp.doc_text(m.group(2), "text_raw") if m.group(2) else inp.pt_text(m.group(3), m.group(4), "text_raw")
    if t is None:
        raise TabaError(f"ページの文字が無い（{shiryo}）")
    pages = t.split("\f")
    if not 1 <= p <= len(pages) or not pages[p - 1].strip():
        raise TabaError(f"ページが無いか空（{shiryo}）")
    return ks.danraku_gyo(pages[p - 1])


def kijutsu_gyo(inp, shiryo, hani):
    """資料のページの ID と段落の範囲 → 記述の段落の行の字の並び（束の gyo の順。離れた段落の範囲もよい）。"""
    gp = page_gyo(inp, shiryo)
    ns = ks.bangou(hani)
    if ns[-1] > len(gp):
        raise TabaError(f"範囲が段落の数（{len(gp)}）を超える（{shiryo}#{hani}）")
    return [l for i in ns for l in gp[i - 1]]


def shihyo_kouho(hyo):
    """tools/kisai.py の shihyo_of の並び → 候補の指標の並び。名前・数値・単位・時点が全部同じ指標は、tools/kisai.py の kijutsu と
    同じ考えで1つにし、そのことを chu に書く。字は計画のデータのまま。各候補の _moto は、もとのブロックと指標の位置の並び
    ((計画, tab, ブロックの番号), 指標の位置〔ブロックの items の1からの番号〕)、_it は、もとの指標の並び（束には入れない）。"""
    out, seen = [], {}
    for b in hyo:
        for j, it in enumerate(b["items"], 1):
            if b["type"] == "kpi_grid":
                k = ("kpi", it["label"], it["value"], it["unit"], it["asof"])
                atai = [dict(na=ATAI_NA["suchi"], ji=it["value"], jiten=it["asof"])]
            else:
                k = ("targets", it["label"], it["base"], it["base_asof"], it["target"], it["target_asof"], it["unit"])
                atai = [dict(na=ATAI_NA["base"], ji=it["base"], jiten=it["base_asof"]),
                        dict(na=ATAI_NA["target"], ji=it["target"], jiten=it["target_asof"])]
            if k in seen:
                r = seen[k]
                r["_src"].append(b["source"])
                r["_moto"].append((b["key"], j))
                r["_it"].append(it)
                continue
            r = dict(n=0, shurui=b["type"], namae=it["label"], tani=it["unit"], atai=atai, chu="", _src=[b["source"]],
                     _moto=[(b["key"], j)], _it=[it])
            seen[k] = r
            out.append(r)
    for i, r in enumerate(out, 1):
        r["n"] = i
        src = r["_src"]
        if len(src) > 1:
            r["chu"] = ("名前・数値・単位・時点が同じ指標が、計画のデータの" + str(len(src)) + "つの表（"
                        + "、".join(src) + "）にあるので、1つにした。")
    return out


def kouho_taba(kouho):
    """shihyo_kouho の並び → 束に入れる形（名前が _ で始まる項目を除く）。"""
    return [{k: v for k, v in r.items() if not k.startswith("_")} for r in kouho]


RIYU = dict(
    pages="ブロックの source のページが、記述のページの1つだけではない（条件1）",
    audit_nashi="検収の台帳に、そのブロックの行が無い（条件2）",
    audit_mikakunin="検収の台帳の、そのブロックの行に、checked が空の行がある（条件2）",
    kazu_nashi="ブロックに数の値が無い（kisai_hyo.kouho が除く。条件3の前提）",
    kazu_page="ブロックの数の値のうち、そのページのもとの資料の文字（text_raw）に無いものがある（条件3）",
)


def hyo_kouho(inp, shiryo):
    """計画のページの ID → そのページを出典とする table のブロックの全部（計画の JSON の順）。
    daseru は、tools/kisai_hyo.py の kouho（SCHEMA.md 7.13 の「表組で出すもの」の1〜3。記述の字に頼らない条件）に入るか。
    条件4（並びの数の9割以上がブロックの値にある）は記述の字に頼るので使わない。false のときは、riyu に当たる理由の全部。"""
    m = ks.RE_SHIRYO.match(shiryo)
    if not m or not m.group(3) or m.group(3) == ks.SOGO6:
        return []
    pid, file, pg = m.group(3), m.group(4), int(m.group(5))
    path = f"data/plans/{pid}.json"
    if path not in inp.files(inputs.SP, "data/plans/*.json"):
        return []
    plan = json.loads(inp.read_text(inputs.SP, path), parse_float=str, parse_int=str)
    ok = {tuple(x["key"]) for x in kh.kouho(inp, shiryo)}
    au = kh.audit_block(inp, pid)
    text = kh._page_text(inp, shiryo)
    pk = kh.page_kazu(text) if text else set()
    out = []
    for t in plan["tabs"]:
        for i, b in enumerate(t["blocks"]):
            if b.get("type") != "table":
                continue
            pp = ks.pdf_pages(inp.plan(pid), file, b.get("source"))
            if pg not in pp:
                continue
            rows = [[kh.cell(c) for c in r] for r in b.get("rows", [])]
            head = [kh.cell(c) for c in b.get("head", [])]
            key = (pid, t["id"], i)
            riyu = []
            if pp != {pg}:
                riyu.append("pages")
            ch = au.get((t["id"], str(i)), [])
            if not ch:
                riyu.append("audit_nashi")
            elif not all(ch):
                riyu.append("audit_mikakunin")
            vals = {n for r in rows for n in (kh.kazu(c) for c in r) if n is not None}
            if not vals:
                riyu.append("kazu_nashi")
            elif not vals <= pk:
                riyu.append("kazu_page")
            daseru = key in ok
            if daseru != (not riyu):
                raise TabaError(f"kisai_hyo.kouho と理由の判定が合わない（{shiryo} {key}）")
            out.append(dict(n=0, dai=kh.dai_of(b), head=head, rows=rows, daseru=daseru, chu="",
                            key=dict(keikaku=pid, tab=t["id"], block=i, source=b.get("source")), riyu=riyu))
    for n, h in enumerate(out, 1):
        h["n"] = n
    return out


def taba1(inp, shiryo, hani, jiko):
    """記述1つ → 束の1件。"""
    ps = ks.page_danraku(inp, shiryo)
    if ps is None:
        raise TabaError(f"段落が無い（{shiryo}）")
    gyo_p = page_gyo(inp, shiryo)
    if ["".join(g) for g in gyo_p] != ps:
        raise TabaError(f"段落の行をつないだ字が、page_danraku の段落と合わない（{shiryo}）")
    gyo = kijutsu_gyo(inp, shiryo, hani)
    hyo = ks.shihyo_of(inp, shiryo)
    if not hyo:
        raise TabaError(f"このページを出典とする指標が無い（{shiryo}）")
    return dict(kijutsu=dict(id=f"{shiryo}#{hani}", shiryo=shiryo, hani=hani, jiko=sorted(jiko)),
                gyo=[dict(n=i, ji=l) for i, l in enumerate(gyo, 1)],
                shihyo=kouho_taba(shihyo_kouho(hyo)),
                hyo=[{x: v for x, v in h.items() if x != "riyu"} for h in hyo_kouho(inp, shiryo)])


def sha(v):
    """束の字（JSON にできる値）→ sha256 の頭16字。"""
    return hashlib.sha256(json.dumps(v, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def taba_sha(t):
    """束の1件 → (段落の行の sha, 候補〔指標と表〕の sha)。表の候補を持たない形の束（4つめの直しの前）は、表の候補を空とみる。"""
    return sha(t["gyo"]), sha(dict(shihyo=t["shihyo"], hyo=t.get("hyo", [])))


def kijutsu_hyo(inp):
    """taio/kisai.tsv の hyo が 1 の行から、画面と同じ tools/kisai.py の kijutsu で作る記述の並び。"""
    out, _ = ks.kijutsu(inp, ks.read(), ks.bunsho_hiduke(), ks.wariate_set())
    return [x for x in out if x["hyo"] is not None]


def jiko_of(kij):
    d = collections.defaultdict(list)
    for x in kij:
        d[(x["source"], x["hani"])].append(x["jiko"])
    return d


def bunpu(v):
    return dict(saisho=min(v), chuo=statistics.median(v), saidai=max(v)) if v else {}


def zenbu(inp, dirpath):
    kij = kijutsu_hyo(inp)
    jk = jiko_of(kij)
    os.makedirs(dirpath, exist_ok=True)
    dekita, dekinai, files = {}, [], {}
    for x in kij:
        k = (x["source"], x["hani"])
        try:
            t = taba1(inp, x["source"], x["hani"], jk[k])
            dekita[x["jiko"], k] = t
            files[k] = t
        except (TabaError, ks.KisaiError) as e:
            dekinai.append((x["jiko"], x["source"], x["hani"], str(e)))
    for (s, h), t in files.items():
        name = re.sub(r"[^A-Za-z0-9_.-]", "_", f"{s}#{h}") + ".json"
        with open(os.path.join(dirpath, name), "w", encoding="utf-8") as f:
            json.dump(t, f, ensure_ascii=False, indent=1)
    kekka = dict(kijutsu=len(kij), dekita=len(dekita), dekinai=len(dekinai), taba=len(files),
                 riyu=collections.Counter(r for *_, r in dekinai),
                 gyo=bunpu([len(t["gyo"]) for t in files.values()]),
                 shihyo=bunpu([len(t["shihyo"]) for t in files.values()]),
                 matome=sum(1 for t in files.values() for s in t["shihyo"] if s["chu"]))
    with open(os.path.join(dirpath, "kekka.json"), "w", encoding="utf-8") as f:
        json.dump(dict(kekka, dekinai_ichiran=dekinai), f, ensure_ascii=False, indent=1)
    return kekka


def wakeru(ken, n=3):
    """件の並び → 行と候補（指標と表）の量がほぼ同じになる n の組（件の並びの順は保つ）。
    重みは、行の数と候補の数を、それぞれ全体で割って足したもの。重い件から、いちばん軽い組に入れる。"""
    g = sum(len(t["gyo"]) for t in ken) or 1
    k = sum(len(t["shihyo"]) + len(t["hyo"]) for t in ken) or 1

    def w(t):
        return len(t["gyo"]) / g + (len(t["shihyo"]) + len(t["hyo"])) / k
    kumi = [[] for _ in range(n)]
    for i in sorted(range(len(ken)), key=lambda i: (-w(ken[i]), i)):
        j = min(range(n), key=lambda j: (sum(w(ken[x]) for x in kumi[j]), j))
        kumi[j].append(i)
    return [[ken[i] for i in sorted(c)] for c in kumi]


def hyo_taba(inp, dirpath, hajime=7):
    """指標の表の記述の束のうち、表の候補が1つ以上ある件を3つに分けて書く。数を返す。"""
    kij = kijutsu_hyo(inp)
    jk = jiko_of(kij)
    ken = []
    for k in dict.fromkeys((x["source"], x["hani"]) for x in kij if x["hyo"]):
        ken.append(taba1(inp, k[0], k[1], jk[k]))
    aru = [t for t in ken if t["hyo"]]
    hyo = [h for t in aru for h in t["hyo"]]
    kekka = dict(ken=len(ken), hyo_aru=len(aru), hyo=len(hyo),
                 daseru_true=sum(h["daseru"] for h in hyo), daseru_false=sum(not h["daseru"] for h in hyo), taba=[])
    os.makedirs(dirpath, exist_ok=True)
    for n, c in enumerate(wakeru(aru), hajime):
        name = f"taba-{n:02d}.json"
        with open(os.path.join(dirpath, name), "w", encoding="utf-8") as f:
            f.write(json.dumps(c, ensure_ascii=False, indent=1) + "\n")
        kekka["taba"].append(dict(file=name, ken=len(c), gyo=sum(len(t["gyo"]) for t in c),
                                  shihyo=sum(len(t["shihyo"]) for t in c), hyo=sum(len(t["hyo"]) for t in c)))
    return kekka


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("ids", nargs="*")
    ap.add_argument("-o")
    ap.add_argument("--zenbu")
    ap.add_argument("--hyo-taba")
    ap.add_argument("--hajime", type=int, default=7)
    a = ap.parse_args(argv)
    inp = inputs.Inputs()
    if a.hyo_taba:
        print(json.dumps(hyo_taba(inp, a.hyo_taba, a.hajime), ensure_ascii=False, indent=1))
        return 0
    if a.zenbu:
        print(json.dumps(zenbu(inp, a.zenbu), ensure_ascii=False, indent=1))
        return 0
    if not a.ids:
        ap.print_help()
        return 1
    jk = jiko_of(kijutsu_hyo(inp))
    out = []
    for i in a.ids:
        s, h = i.split("#")
        if (s, h) not in jk:
            print(f"注意：{i} は taio/kisai.tsv の指標の表の記述に無い（論点は空）", file=sys.stderr)
        out.append(taba1(inp, s, h, jk.get((s, h), [])))
    text = json.dumps(out, ensure_ascii=False, indent=1)
    if a.o:
        with open(a.o, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
