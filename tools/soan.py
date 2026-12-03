"""計画の案の表と、後期基本計画（素案）の分野のページ（SCHEMA.md 7.18）。

  python3 -B tools/soan.py --kensa   （表の検査と、分野とページの対応の表示。合わなければ終了コード 1）

計画の案の表（teigi/keikakuan.tsv）の行ごとに、入力の hino-town-docs の資料の文字（data/text。改ページで区切る）から、
いまの計画（shiga-hino-plans の sogo6.json）の分野ごとの、始まりのページと終わりのページを、作るたびに求める（表に書かない）。
分野の見出しの行と、政策の柱の扉のページは、行に SCHEMA.md §3 の正規化をかけた字で見る。決まりに合わなければ止まる
（SoanError）。素案の本文、指標、基本施策は読まない。
"""
import argparse
import csv
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bunya as bu  # noqa: E402
import inputs  # noqa: E402
import keys  # noqa: E402
import shogo  # noqa: E402

PATH = os.path.join(inputs.ROOT, "teigi", "keikakuan.tsv")
COLS = ["shiryo", "keikaku", "boshu", "chu"]
RE_SHIRYO = re.compile(r"doc:([a-z0-9][a-z0-9-]*)")
RE_KEIKAKU = re.compile(r"plan:([a-z0-9][a-z0-9-]*)")
# 正規化（空白を除き、全角の数字を半角にした字）の行の形
RE_MIDASHI = re.compile(r"分野([0-9]+)([^0-9]*)")
RE_TOBIRA = re.compile(r"政策の柱([0-9]+)")


class SoanError(ValueError):
    """表か、素案の文字が決まりに合わない。"""


def read(path=PATH):
    """→ 行の並び。表が無ければ空の並び。列が違えば SoanError。"""
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8", newline="") as f:
        text = f.read()
    rows = [r for r in csv.reader(io.StringIO(text), delimiter="\t", quoting=csv.QUOTE_NONE) if r]
    if not rows or rows[0] != COLS:
        raise SoanError(f"{path}：列が {COLS} でない（{rows[0] if rows else '空'}）")
    out = []
    for i, r in enumerate(rows[1:], 2):
        if len(r) != len(COLS):
            raise SoanError(f"{path} の {i} 行目：列の数が {len(r)}（{len(COLS)} のはず）")
        out.append(dict(zip(COLS, r)))
    return out


def bunya_list(kk):
    """いまの計画の分野の並び（柱の順）→ [(分野の番号の字, 名前, 柱の番号（1から）)]。"""
    return [(x["no"], x["name"], hi) for hi, h in enumerate(kk["hashira"], 1) for x in h["bunya"]]


def pages_of(inp, did, n_pages):
    """資料の文字（data/text）→ ページの字の並び（1ページめから）。区切った数が台帳の pages と合わなければ止まる。"""
    t = inp.doc_text(did, "text")
    if t is None:
        raise SoanError(f"{did}：入力に文字（data/text）が無い")
    ps = t.split("\f")
    if len(ps) == n_pages + 1 and not ps[-1].strip():
        ps = ps[:-1]
    if len(ps) != n_pages:
        raise SoanError(f"{did}：文字を改ページで区切った数 {len(ps)} が、台帳の pages {n_pages} と合わない")
    return ps


def taiou(pages, bunya):
    """ページの字の並びと、いまの計画の分野の並び → 分野の番号の字 → dict(hajime, owari, namae)（ページは1から）と、
    扉のページの並び。決まりに合わなければ SoanError（問題を全部挙げる）。"""
    mondai = []
    midashi, tobira = [], []          # [(ページ, 数字, 名前)]、[(ページ, 柱の数字)]
    for i, p in enumerate(pages, 1):
        ls = [x for x in (shogo.norm(y, page_bango=False) for y in p.split("\n")) if x]
        t = RE_TOBIRA.fullmatch(ls[0]) if ls else None
        if t:
            tobira.append((i, int(t.group(1))))
        hs = []
        for j, x in enumerate(ls):
            m = RE_MIDASHI.fullmatch(x)
            if m:
                name = m.group(2) or (ls[j + 1] if j + 1 < len(ls) else "")
                hs.append((i, int(m.group(1)), name))
        if len(hs) > 1:
            mondai.append(f"{i}ページに、分野の見出しの行が {len(hs)} ある")
        if hs and t:
            mondai.append(f"{i}ページ：政策の柱の扉のページに、分野の見出しの行がある")
        midashi += hs
    nums = [n for _, n, _ in midashi]
    if nums != list(range(1, len(bunya) + 1)):
        mondai.append(f"分野の見出しの数字が 1 から {len(bunya)} の順に1回ずつでない（{nums}）")
    for i, n, name in midashi:
        if not name:
            mondai.append(f"{i}ページ：分野{n} の名前が空")
    hashira = [h for _, h in tobira]
    if hashira != list(range(1, len(hashira) + 1)) or len(hashira) != max([h for _, _, h in bunya] or [0]):
        mondai.append(f"政策の柱の扉のページの柱の番号が、1 から柱の数の順でない（{tobira}）")
    if mondai:
        raise SoanError("；".join(mondai))
    tob = {i for i, _ in tobira}
    out = {}
    for k, (i, n, name) in enumerate(midashi):
        z = midashi[k + 1][0] - 1 if k + 1 < len(midashi) else len(pages)
        while z in tob:
            z -= 1
        if z < i:
            mondai.append(f"分野{n}：終わりのページ {z} が始まりのページ {i} より前")
        naka = sorted(x for x in tob if i <= x <= z)
        if naka:
            mondai.append(f"分野{n}：範囲 {i}〜{z} の中に、政策の柱の扉のページ {naka} がある")
        no, ima, _ = bunya[n - 1]
        out[no] = dict(hajime=i, owari=z, namae=name, ima=ima, kawaru=name != shogo.norm(ima, page_bango=False))
    # 扉の次の分野が、いまの計画のその柱の最初の分野であること
    saisho = {}
    for no, _, hi in bunya:
        saisho.setdefault(hi, no)
    for i, h in tobira:
        tsugi = next((n for j, n, _ in midashi if j > i), None)
        if tsugi is None or bunya[tsugi - 1][0] != saisho.get(h):
            mondai.append(f"{i}ページ：政策の柱{h} の扉の次の分野が、いまの計画の柱{h} の最初の分野（{saisho.get(h)}）でない")
    if mondai:
        raise SoanError("；".join(mondai))
    return out, [i for i, _ in tobira]


def matome(inp, kk, rows=None):
    """計画の案の表の行ごとに → dict(shiryo, did, namae, page_url, boshu, pages, bunya, tobira) の並び。
    kk は tools/bunya.py の keikaku。いまの計画と違う keikaku の行は止める。決まりに合わなければ SoanError。"""
    rows = read() if rows is None else rows
    docs = inp.docs()
    out, mondai = [], []
    seen = set()
    for n, r in enumerate(rows, 2):
        m, k = RE_SHIRYO.fullmatch(r["shiryo"]), RE_KEIKAKU.fullmatch(r["keikaku"])
        if not m:
            mondai.append(f"{n} 行目：shiryo の形が doc:<id> でない（{r['shiryo']}）")
            continue
        if r["shiryo"] in seen:
            mondai.append(f"{n} 行目：shiryo が重なっている（{r['shiryo']}）")
        seen.add(r["shiryo"])
        if not k or r["keikaku"] != kk["id"]:
            mondai.append(f"{n} 行目：keikaku が、いまの計画 {kk['id']} でない（{r['keikaku']}）")
            continue
        did = m.group(1)
        d = docs.get(did)
        if not d:
            mondai.append(f"{n} 行目：{did} が入力の台帳に無い")
            continue
        if not r["boshu"].strip():
            mondai.append(f"{n} 行目：boshu が空")
        elif shogo.norm(r["boshu"], page_bango=False) not in shogo.norm(d.get("note", ""), page_bango=False):
            mondai.append(f"{n} 行目：boshu の字「{r['boshu']}」が、入力の台帳の {did} の note に無い")
        if not d.get("url") or not d.get("page_url") or not d.get("title"):
            mondai.append(f"{n} 行目：入力の台帳の {did} の title、url、page_url のどれかが空")
            continue
        try:
            ps = pages_of(inp, did, int(d["pages"]))
            bunya, tobira = taiou(ps, bunya_list(kk))
        except (SoanError, ValueError) as e:
            mondai.append(f"{n} 行目（{did}）：{e}")
            continue
        out.append(dict(shiryo=r["shiryo"], did=did, namae=d["title"], page_url=d["page_url"], boshu=r["boshu"], pages=len(ps), bunya=bunya, tobira=tobira))
    if mondai:
        raise SoanError("；".join(mondai))
    return out


def page_url(inp, x, no):
    """案内1つ（matome の要素）と分野の番号 → もとの資料のその分野の始まりのページの url（#page=）。"""
    return keys.source_url(inp, f"doc:{x['did']}/{x['bunya'][no]['hajime']}")


def kensa(inp, kk, xs):
    """matome の結果の検査（SCHEMA.md 7.18）→ 問題の並び。範囲が資料のページ数の中にあり、重ならず、全部の分野にあり、
    リンクの #page が始まりのページと同じこと。"""
    out = []
    nos = [no for no, _, _ in bunya_list(kk)]
    for x in xs:
        b = x["bunya"]
        if list(b) != nos:
            out.append(f"{x['shiryo']}：分野の並びが、いまの計画の分野の並びと違う")
        mae = 0
        for no in nos:
            if no not in b:
                continue
            y = b[no]
            if not (1 <= y["hajime"] <= y["owari"] <= x["pages"]):
                out.append(f"{x['shiryo']} {no}：範囲 {y['hajime']}〜{y['owari']} が 1〜{x['pages']} の中にない")
            if y["hajime"] <= mae:
                out.append(f"{x['shiryo']} {no}：範囲が前の分野と重なる")
            mae = y["owari"]
            u = page_url(inp, x, no)
            if not u.endswith(f"#page={y['hajime']}"):
                out.append(f"{x['shiryo']} {no}：リンクの #page が始まりのページと違う（{u}）")
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--kensa", action="store_true")
    p.parse_args(sys.argv[1:] if argv is None else argv)
    try:
        inp = inputs.Inputs()
        kk = bu.keikaku(inp)
        xs = matome(inp, kk)
    except (SoanError, inputs.InputError) as e:
        print(f"止めた：{e}")
        return 1
    mondai = kensa(inp, kk, xs)
    for x in xs:
        print(f"{x['shiryo']}（{x['namae']}。{x['pages']}ページ。扉のページ {x['tobira']}）")
        for no, y in x["bunya"].items():
            kawaru = f"\t素案の名前「{y['namae']}」（いまの計画「{y['ima']}」）" if y["kawaru"] else ""
            print(f"  {no}\t{y['hajime']}〜{y['owari']}{kawaru}")
        print(f"  名前が違う分野：{[no for no, y in x['bunya'].items() if y['kawaru']]}")
    if mondai:
        for m in mondai:
            print("問題：" + m)
        print(f"止めた：問題 {len(mondai)} 件")
        return 1
    print(f"計画の案の表：{len(xs)} 行。問題 0 件")
    return 0


if __name__ == "__main__":
    sys.exit(main())
