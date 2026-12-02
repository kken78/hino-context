"""公開した論点の ID の一覧（teigi/kokai-id.tsv。SCHEMA.md §2 の「論点のページの URL と、公開した論点の ID」）の検査と追加。

  python3 -B tools/kokai_id.py          一覧にある ID のページ（ronten-<ID>.html）が、作った画面（build/gamen/）にあるかを検査する。
                                        無い ID があれば、ID を示して止まる（終了コード 1）
  python3 -B tools/kokai_id.py --tasu   作った画面にあって一覧に無い ID を、一覧に足す（公開するときに行う）。行は消さない

--gamen <フォルダ> で、作った画面のフォルダを替えられる。
"""
import argparse
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICHIRAN = os.path.join(REPO, "teigi", "kokai-id.tsv")
PAGE = re.compile(r"^ronten-(.+)\.html$")


def yomu(path=ICHIRAN):
    with open(path, encoding="utf-8") as f:
        rows = f.read().split("\n")
    if rows[0] != "id":
        raise SystemExit(f"{path}：1行めが id でない")
    ids = [r for r in rows[1:] if r]
    if len(set(ids)) != len(ids):
        raise SystemExit(f"{path}：同じ ID が2回ある")
    if ids != sorted(ids):
        raise SystemExit(f"{path}：ID の順に並んでいない")
    return ids


def gamen_ids(d):
    if not os.path.isdir(d):
        raise SystemExit(f"作った画面のフォルダが無い：{d}")
    return sorted(m.group(1) for m in map(PAGE.match, os.listdir(d)) if m)


def nai(ids, pages):
    """一覧にあって、作った画面にページの無い ID。"""
    s = set(pages)
    return [i for i in ids if i not in s]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasu", action="store_true")
    ap.add_argument("--gamen", default=os.path.join(REPO, "build", "gamen"))
    a = ap.parse_args()
    ids, pages = yomu(), gamen_ids(a.gamen)
    x = nai(ids, pages)
    if x:
        print(f"止めた：公開した ID のページが、作った画面に無い {len(x)} 件")
        for i in x:
            print(f"  {i}")
        sys.exit(1)
    atarashii = sorted(set(pages) - set(ids))
    if a.tasu:
        with open(ICHIRAN, "w", encoding="utf-8") as f:
            f.write("id\n" + "".join(i + "\n" for i in sorted(set(ids) | set(pages))))
        print(f"公開した ID の一覧に足した ID {len(atarashii)}（一覧 {len(ids) + len(atarashii)}）")
        return
    print(f"公開した ID {len(ids)}：どの ID のページも、作った画面にある（一覧に無いページ {len(atarashii)}）")


if __name__ == "__main__":
    main()
