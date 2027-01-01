"""物の種類をまたいで、同じ字の ID が無いかの検査（SCHEMA.md §2。2026-11-29）。

使い方：
  python3 -B tools/kasanari.py
集める ID：事項（teigi/jiko.tsv の id）、テーマ（同じ表の theme の字）、項目（teigi/suji.tsv の id）、資料（teigi/bunsho.tsv の
bunsho と、teigi/konkyo-namae.tsv の shu が「資料」の行の id）、出来事（teigi/konkyo-namae.tsv の shu が「出来事」の行の id）、
分野に無い話題（teigi/bunya-wadai.tsv の id）、施設（teigi/bubun.tsv の shisetsu）。
新しい版の論点ノートの、テーマのまとめの表（SCHEMA.md 9.17。2027-01-01）からは、見出し、項目の文、論旨と答弁の対、特別職の答弁、
出来事の台帳の行を集める（THEMA_HYO の表の id）。
2つ以上の種類にある字があれば、字と種類を示して止まる（終了コード 1）。
まとまりの ID（見出しの ID のあとに「:」と名前）は、形で検査する：まとまりの表のテーマが資料・施設の ID の頭の字でないこと、
「:」を含まない種類の ID に「:」が無いこと。
"""
import collections
import csv
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEIGI = os.path.join(REPO, "teigi")
ATAMA = ("doc", "pt", "plan", "fa")          # 資料・施設の ID の頭の字（SCHEMA.md §2）
# 新しい版の論点ノートの、テーマのまとめの表 → 種類の名前
THEMA_HYO = {"テーマの見出し": "taio/ronten-thema-midashi.tsv", "テーマの項目の文": "taio/ronten-thema-komoku.tsv",
             "テーマの論旨と答弁の対": "taio/ronten-thema-tsui.tsv", "テーマの特別職の答弁": "taio/ronten-thema-tokubetsu.tsv",
             "出来事の台帳の行": "teigi/dekigoto.tsv"}
KORON_NASHI = ("事項", "テーマ", "項目", "出来事", "分野に無い話題", *THEMA_HYO)   # 「:」を含まない種類


def _rows(name):
    with open(os.path.join(TEIGI, name), encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def atsumeru():
    """→ {種類: ID の集まり}。"""
    sp = collections.defaultdict(set)
    for r in _rows("jiko.tsv"):
        sp["事項"].add(r["id"])
        for t in r["theme"].split(","):
            if t.strip():
                sp["テーマ"].add(t.strip())
    for r in _rows("suji.tsv"):
        sp["項目"].add(r["id"])
    for r in _rows("bunsho.tsv"):
        sp["資料"].add(r["bunsho"])
    for r in _rows("konkyo-namae.tsv"):
        if r["id"]:
            sp["資料" if r["shu"] == "資料" else "出来事"].add(r["id"])
    for r in _rows("bunya-wadai.tsv"):
        sp["分野に無い話題"].add(r["id"])
    for r in _rows("bubun.tsv"):
        if r.get("shisetsu"):
            sp["施設"].add(r["shisetsu"])
    for shu, path in THEMA_HYO.items():
        for r in _rows(os.path.join("..", path)):
            sp[shu].add(r["id"])
    return sp


def kasanari(sp):
    """{種類: ID の集まり} → [(ID, 種類の並び)]（2つ以上の種類にある ID。ID の順）。"""
    shu = collections.defaultdict(set)
    for k, ids in sp.items():
        for i in ids:
            shu[i].add(k)
    return [(i, sorted(ks)) for i, ks in sorted(shu.items()) if len(ks) > 1]


def matome_katachi(sp, matome_themes):
    """まとまりの ID の形の検査 → 合わない所の説明の並び。matome_themes はまとまりの表の theme の集まり。"""
    out = [f"まとまりの表のテーマが、資料・施設の ID の頭の字と同じ（{t}）" for t in sorted(matome_themes) if t in ATAMA]
    for k in KORON_NASHI:
        out += [f"{k}の ID に「:」がある（{i}）" for i in sorted(sp.get(k, ())) if ":" in i]
    return out


def main():
    sp = atsumeru()
    kas = kasanari(sp)
    kat = matome_katachi(sp, {r["theme"] for r in _rows("matome.tsv")})
    print("集めた ID：" + "、".join(f"{k} {len(v)}" for k, v in sorted(sp.items())))
    if kas or kat:
        print(f"止めた：物の種類をまたいで ID が重なっている（{len(kas)} 件）、まとまりの ID の形が合わない（{len(kat)} 件）")
        for i, ks in kas:
            print(f"  - {i}：{'、'.join(ks)}")
        for x in kat:
            print(f"  - {x}")
        return 1
    print("物の種類をまたいで重なっている ID は無い")
    return 0


if __name__ == "__main__":
    sys.exit(main())
