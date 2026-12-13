"""第6次日野町総合計画の分野ごとの「めざす姿」の字と、そのページを、入力から求める（SCHEMA.md 7.19。2026-12-13）。

使い方：
  python3 -B tools/mezasu.py            分野ごとの字とページを出す
  python3 -B tools/mezasu.py --kensa    求められないときは、問題を出して終了コード 1

字は、入力の sogo6.json の tab kousou の programs（groups の no が「柱」で始まる block。tools/bunya.py の keikaku が柱と政策を
読むものと同じ）の item の desc の、頭の「めざす姿:」から最初の改行の前まで（入力の字のまま）。ページは、分野の基本施策と同じ
ファイルの、生成AIの読み手2人の書き写しの一致した行の段落（tools/kakiutsushi.py の danraku）を、SCHEMA.md §3 の正規化で比較して
字が含まれるページ。1つに決まらなければ止まる。表は持たない（作るたびに入力から読む）。
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bunya as bu  # noqa: E402
import inputs  # noqa: E402
import kakiutsushi as ku  # noqa: E402
import keys  # noqa: E402
import shogo  # noqa: E402

RE_DESC = re.compile(r"めざす姿[:：]([^\n]*)(?:\n|$)")


class MezasuError(ValueError):
    """めざす姿の字かページが、入力から1つに決まらない。"""


def items(inp):
    """入力の柱・政策・分野の block の item の並び（入力の順）。block が1つでなければ MezasuError。"""
    p = inp.plan(bu.PLAN)
    if p is None:
        raise MezasuError(f"入力に data/plans/{bu.PLAN}.json が無い")
    tabs = {t["id"]: t for t in p["tabs"]}
    bl = [b for b in tabs[bu.TAB_HASHIRA]["blocks"]
          if b.get("type") == "programs" and b.get("groups") and all(g["no"].startswith(bu.HASHIRA) for g in b["groups"])]
    if len(bl) != 1:
        raise MezasuError(f"tab {bu.TAB_HASHIRA} の柱・政策・分野の block が1つでない（{len(bl)}）")
    return [i for g in bl[0]["groups"] for sg in g["subgroups"] for i in sg["items"]]


def ji_of(desc):
    """item の desc → めざす姿の字。頭が「めざす姿:」でないか、字が空なら None。"""
    m = RE_DESC.match(desc or "")
    return m.group(1) if m and m.group(1).strip() else None


def pages_with(f, ji, kk=bu.PLAN):
    """ファイル f の書き写しのページのうち、段落の字に ji が含まれるページの番号の並び（§3 の正規化で比較）。"""
    n = shogo.norm(ji)
    out = []
    for (k, ff, p) in sorted(ku._files()):
        if k != kk or ff != f:
            continue
        ds = ku.danraku(kk, f, p)
        if ds is not None and n in shogo.norm("\n".join(ds)):
            out.append(p)
    return out


def matome(inp, kk):
    """→ 分野の番号 → dict(ji, tokoro)。ji は入力の字、tokoro はページの ID（pt:sogo6/<ファイル>/<ページ>）。
    分野の番号・名前・数が kk（tools/bunya.py の keikaku）と合わない、字が無い、ページが1つに決まらないときは MezasuError。"""
    bunya = {x["no"]: x for h in kk["hashira"] for x in h["bunya"]}
    its = items(inp)
    bad = []
    if [i["no"] for i in its] != [x["no"] for h in kk["hashira"] for x in h["bunya"]]:
        bad.append(f"block の分野の番号の並びが、分野と基本施策の表と合わない（{len(its)} と {len(bunya)}）")
    out = {}
    for i in its:
        x = bunya.get(i["no"])
        if x is None or x["name"] != i["name"]:
            bad.append(f"{i['key']} {i['no']}{i['name']}：分野と基本施策の表に無いか、名前が違う")
            continue
        if i["no"] in out:
            bad.append(f"{i['key']} {i['no']}：分野が2回ある")
            continue
        ji = ji_of(i.get("desc"))
        if ji is None:
            bad.append(f"{i['key']} {i['no']}：desc の頭が「めざす姿:」でないか、字が空")
            continue
        kind, g = keys.parse(x["tokoro"][0])
        f = g[1]
        ps = pages_with(f, ji)
        if len(ps) != 1:
            bad.append(f"{i['key']} {i['no']}：書き写しの一致した字に、めざす姿の字があるページが1つでない（{f} の {ps}）")
            continue
        out[i["no"]] = dict(ji=ji, tokoro=f"pt:{bu.PLAN}/{f}/{ps[0]}")
    if bad:
        raise MezasuError(f"めざす姿を求められない（{len(bad)} 件）：" + "／".join(bad))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--kensa", action="store_true")
    ap.parse_args(sys.argv[1:] if argv is None else argv)
    try:
        inp = inputs.Inputs()
        kk = bu.keikaku(inp)
        m = matome(inp, kk)
    except (MezasuError, bu.BunyaError, ku.KakiError, inputs.InputError) as e:
        print(f"止めた：{e}")
        return 1
    for no, y in m.items():
        print(f"{no}\t{y['tokoro']}\t{y['ji']}")
    print(f"めざす姿：分野 {len(m)}。問題 0 件")
    return 0


if __name__ == "__main__":
    sys.exit(main())
