"""数値にかかわる列の表 teigi/retsu.tsv を、表の実物と照合する（SCHEMA.md 7.20）。

使い方：
  python3 -B tools/retsu.py
      このリポジトリの表を照合する。入力の表は、inputs.lock.json にその repo の行があれば lock の版のファイルで照合し、
      無ければ照合せずに、repo の名前と列の表の行の数を出す（止めない）。
  python3 -B tools/retsu.py --nyuryoku <repo>=<場所>
      その repo の表を、<場所> の作業ツリーのファイルで照合する（lock に足す前の確認）。何回でも付けられる。
合わない所があれば、件数と行（表、行の番号、何が問題か）を出して終了コード 1。全部合えば 0。
"""
import csv
import glob
import io
import json
import os
import re
import subprocess
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import inputs  # noqa: E402

KONO = "hino-context"
RETSU_NAME = "teigi/retsu.tsv"
COLUMNS = ["repo", "hyo", "retsu", "imi", "sasu", "kubun", "hyojun"]
RE_HYO = re.compile(r"^([^#\s:]+)#([^#\s]+)$")
RE_ATAMA = re.compile(r"^([a-z]+):([^#\s:]+)#([^#\s]+)$")   # 頭の字を付けた形（2026-12-13）
RE_ID = re.compile(r"^ID:([a-z]+(?:;[a-z]+)*)$")
RE_KENSA = re.compile(r"^kensa:(\S+)$")


def read_rows(text):
    """TSV（引用符を使わない）→ [(行の番号, 列の並び)]。空の行は除く。行の番号は、列名の行を1とした番号。"""
    out = []
    for i, r in enumerate(csv.reader(io.StringIO(text), delimiter="\t", quoting=csv.QUOTE_NONE), 1):
        if r:
            out.append((i, r))
    return out


# ---- 表を読む場所 ----

class DirSource:
    """作業ツリーのファイル（このリポジトリか、--nyuryoku で名指しした場所）。"""

    def __init__(self, root):
        self.root = root

    def files(self, pattern):
        return sorted(os.path.relpath(p, self.root).replace(os.sep, "/")
                      for p in glob.glob(os.path.join(self.root, pattern)) if os.path.isfile(p))

    def read(self, path):
        with open(os.path.join(self.root, path), encoding="utf-8", newline="") as fh:
            return fh.read()

    def exists(self, path):
        return os.path.isfile(os.path.join(self.root, path))


class LockSource:
    """inputs.lock.json の版のファイル（`git show <SHA>:<path>`）。lock の files に当たるパスだけを読む。"""

    def __init__(self, repo, sha, patterns, root):
        self.repo, self.sha, self.patterns, self.root = repo, sha, patterns, root
        self._ls = None

    def _git(self, *args):
        r = subprocess.run(["git", "-C", self.root, *args], capture_output=True)
        if r.returncode != 0:
            raise inputs.InputError(f"{self.repo}: git {' '.join(args)} が終了コード {r.returncode}"
                                    f"（{r.stderr.decode('utf-8', 'replace').strip()}）")
        return r.stdout.decode("utf-8")

    def ls(self):
        if self._ls is None:
            self._ls = self._git("ls-tree", "-r", "--name-only", self.sha).splitlines()
        return self._ls

    def files(self, pattern):
        out = [p for p in self.ls() if inputs.match_lock(pattern, p)]
        nai = [p for p in out if not any(inputs.match_lock(q, p) for q in self.patterns)]
        if nai:
            raise inputs.InputError(f"{self.repo}: lock の files に無いパス（{'、'.join(nai)}）")
        return sorted(out)

    def read(self, path):
        return self._git("show", f"{self.sha}:{path}")

    def exists(self, path):
        return path in self.ls()


class Tables:
    """1つの repo の表を読み、覚えておく。"""

    def __init__(self, src):
        self.src = src
        self._rows = {}

    def files(self, pattern):
        return self.src.files(pattern)

    def rows(self, path):
        if path not in self._rows:
            self._rows[path] = read_rows(self.src.read(path))
        return self._rows[path]

    def values(self, pattern, col):
        """pattern に当たる表の、列 col の空でない字の集まり。当たる表が無いか、列が無ければ None。"""
        vals, found = set(), False
        for p in self.files(pattern):
            rs = self.rows(p)
            if not rs or col not in rs[0][1]:
                continue
            found = True
            j = rs[0][1].index(col)
            vals.update(r[j] for _, r in rs[1:] if j < len(r) and r[j])
        return vals if found else None


# ---- 検査 ----

def sasu_kata(sasu):
    """sasu の形 → ('hyo', パス, 列, 頭の字)・('id', {頭の字})・('kensa', パス)・None（空）。頭の字は、頭の字を付けた形
    （`<頭の字>:<表のパス>#<列>`）のときだけ字で、ほかは空。形に当たらなければ ValueError。"""
    if not sasu:
        return None
    m = RE_HYO.match(sasu)
    if m:
        return ("hyo", m.group(1), m.group(2), "")
    m = RE_ATAMA.match(sasu)
    if m and m.group(1) != "kensa":
        return ("hyo", m.group(2), m.group(3), m.group(1))
    m = RE_ID.match(sasu)
    if m:
        return ("id", set(m.group(1).split(";")))
    m = RE_KENSA.match(sasu)
    if m:
        return ("kensa", m.group(1))
    raise ValueError(sasu)


def check_retsu(rows):
    """列の表そのものの検査。rows は read_rows の結果。→ (止める理由の並び, 正しい行の辞書の並び)。"""
    bad, good = [], []
    if not rows or rows[0][1] != COLUMNS:
        bad.append(f"{RETSU_NAME} 1行：列名の行が {COLUMNS} でない（{rows[0][1] if rows else '無い'}）")
        return bad, good
    seen = {}
    for n, r in rows[1:]:
        if len(r) != len(COLUMNS):
            bad.append(f"{RETSU_NAME} {n}行：列の数が {len(r)}（{len(COLUMNS)} のはず）")
            continue
        d = dict(zip(COLUMNS, r), _n=n)
        for c in ("repo", "hyo", "retsu", "imi"):
            if not d[c]:
                bad.append(f"{RETSU_NAME} {n}行：{c} が空")
        k = (d["repo"], d["hyo"], d["retsu"])
        if k in seen:
            bad.append(f"{RETSU_NAME} {n}行：repo・hyo・retsu の組が {seen[k]}行と重なる（{'｜'.join(k)}）")
            continue
        seen[k] = n
        try:
            d["_sasu"] = sasu_kata(d["sasu"])
        except ValueError:
            bad.append(f"{RETSU_NAME} {n}行：sasu が決まった形のどれでもない（{d['sasu']}）")
            d["_sasu"] = None   # 表の列名の行の照合には使う
        good.append(d)
    return bad, good


def check_repo(repo, rows, tables):
    """1つの repo の列の表の行（列の表の順）を、tables の表と照合する。→ (止める理由の並び, 出す行の並び)。"""
    bad, lines = [], []
    groups = {}
    for d in rows:
        groups.setdefault(d["hyo"], []).append(d)
    for hyo, ds in groups.items():
        want = [d["retsu"] for d in ds]
        try:
            paths = tables.files(hyo)
        except inputs.InputError as e:
            bad.append(f"{repo} {hyo}：{e}")
            continue
        if not paths:
            bad.append(f"{repo} {hyo}：当たる表が無い（{RETSU_NAME} {ds[0]['_n']}行）")
            continue
        nrows = 0
        for p in paths:
            trs = tables.rows(p)
            head = trs[0][1] if trs else []
            if head != want:
                bad.append(f"{repo} {p} 1行：列名の行が列の表の並び {want} と違う（{head}）")
                continue
            for n, r in trs[1:]:
                if len(r) != len(head):
                    bad.append(f"{repo} {p} {n}行：列の数が {len(r)}（{len(head)} のはず）")
                    continue
                nrows += 1
                for j, d in enumerate(ds):
                    v = r[j]
                    if not v:
                        continue
                    if d["kubun"] and v not in d["kubun"].split(";"):
                        bad.append(f"{repo} {p} {n}行：{d['retsu']} の字「{v}」が kubun に無い")
                    s = d["_sasu"]
                    if s is None:
                        continue
                    if s[0] == "hyo":
                        vals = sasu_values(tables, s, d, bad)
                        atama = s[3] + ":" if s[3] else ""
                        if atama and not v.startswith(atama):
                            bad.append(f"{repo} {p} {n}行：{d['retsu']} の字「{v}」が頭の字「{atama}」で始まらない")
                        elif vals is not None and v[len(atama):] not in vals:
                            bad.append(f"{repo} {p} {n}行：{d['retsu']} の字「{v}」が {d['sasu']} に無い")
                    elif s[0] == "id":
                        if v.split(":", 1)[0] not in s[1] or ":" not in v:
                            bad.append(f"{repo} {p} {n}行：{d['retsu']} の字「{v}」の頭の字が {d['sasu']} のどれでもない")
        for d in ds:
            s = d["_sasu"]
            if s and s[0] == "kensa" and not tables.src.exists(s[1]):
                bad.append(f"{RETSU_NAME} {d['_n']}行：{repo} の sasu のツール {s[1]} が無い")
            if s and s[0] == "hyo":
                sasu_values(tables, s, d, bad)
        lines.append(f"- {repo}｜{hyo}｜{len(want)}列｜表 {len(paths)}｜行 {nrows}")
    return bad, lines


def sasu_values(tables, s, d, bad):
    """sasu が表の列を指すときの、その列の字の集まり。当たる表か列が無ければ、止める理由を1回だけ足して None。"""
    key = (s[1], s[2])
    cache = tables.__dict__.setdefault("_sasu", {})
    if key not in cache:
        try:
            cache[key] = tables.values(s[1], s[2])
        except inputs.InputError as e:
            cache[key] = None
            bad.append(f"{RETSU_NAME} {d['_n']}行：sasu の表を読めない（{e}）")
            return None
        if cache[key] is None:
            bad.append(f"{RETSU_NAME} {d['_n']}行：sasu の {d['sasu']} に当たる表か列が無い")
    return cache[key]


def check(retsu_rows, sources):
    """retsu_rows は列の表の read_rows の結果。sources は repo → 表を読む場所（照合しない repo は None）。
    → (止める理由の並び, 出す行の並び)。"""
    bad, good = check_retsu(retsu_rows)
    lines = []
    by_repo = {}
    for d in good:
        by_repo.setdefault(d["repo"], []).append(d)
    for repo, ds in by_repo.items():
        src = sources.get(repo)
        if src is None:
            lines.append(f"- 照合しなかった：{repo}（列の表の行 {len(ds)}。inputs.lock.json にこの repo の行が無い）")
            continue
        b, ls = check_repo(repo, ds, Tables(src))
        bad += b
        lines += ls
    return bad, lines


def lock_sources(lock_path=inputs.LOCK_PATH):
    """lock にある repo → LockSource。lock の形の検査は tools/inputs.py が行うので、ここでは sha と files だけを読む。"""
    with open(lock_path, encoding="utf-8") as fh:
        lock = json.load(fh)
    return {repo: LockSource(repo, v["sha"], v["files"], inputs.repo_dir(repo)) for repo, v in lock.items()}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    nyuryoku = {}
    it = iter(argv)
    for a in it:
        v = next(it, None) if a == "--nyuryoku" else None
        if a != "--nyuryoku" or not v or "=" not in v:
            print("使い方：python3 -B tools/retsu.py [--nyuryoku <repo>=<場所>]...")
            return 2
        repo, basho = v.split("=", 1)
        if not os.path.isdir(basho):
            print(f"止めた：{basho} が無い")
            return 1
        nyuryoku[repo] = DirSource(basho)
    with open(os.path.join(REPO, RETSU_NAME), encoding="utf-8", newline="") as fh:
        retsu_rows = read_rows(fh.read())
    sources = lock_sources()
    sources[KONO] = DirSource(REPO)
    sources.update(nyuryoku)
    bad, lines = check(retsu_rows, sources)
    print("\n".join(lines))
    if bad:
        print(f"止めた：列の表と表が合わない（{len(bad)} 件）")
        print("\n".join("  - " + b for b in bad))
        return 1
    print(f"列の表 {len(retsu_rows) - 1} 行と表が合った")
    return 0


if __name__ == "__main__":
    sys.exit(main())
