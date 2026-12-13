"""tools/retsu.py（数値にかかわる列の表の検査。SCHEMA.md 7.20）のテスト。"""
import os
import subprocess
import tempfile
import unittest

import retsu

HEAD = "\t".join(retsu.COLUMNS)


class MemSource:
    """テスト用の、メモリの中の表。"""

    def __init__(self, files):
        self.f = files

    def files(self, pattern):
        import inputs
        return sorted(p for p in self.f if inputs.match_lock(pattern, p))

    def read(self, path):
        return self.f[path]

    def exists(self, path):
        return path in self.f


def tsv(*lines):
    return "\n".join(lines) + "\n"


RETSU = [
    "r\tt/a.tsv\tid\t項目の ID\t\t\t",
    "r\tt/a.tsv\tjotai\t状態\t\t数値がある;欄が空\t",
    "r\td/*.tsv\tsuji\t項目\tt/a.tsv#id\t\t",
    "r\td/*.tsv\tshiryo\t資料\tID:pt;doc\t\t",
    "r\td/*.tsv\tbubun\t場所\tkensa:tools/k.py\t\t",
]
FILES = {
    "t/a.tsv": tsv("id\tjotai", "a1\t数値がある", "a2\t欄が空"),
    "d/x.tsv": tsv("suji\tshiryo\tbubun", "a1\tpt:p/1\t3", "a2\tdoc:d/2\t"),
    "d/y.tsv": tsv("suji\tshiryo\tbubun", "a1\t\t"),
    "tools/k.py": "",
}


def run(retsu_lines, files=None, sources=None):
    rows = retsu.read_rows(tsv(HEAD, *retsu_lines))
    srcs = {"r": MemSource(dict(FILES if files is None else files))}
    if sources is not None:
        srcs = sources
    return retsu.check(rows, srcs)


class RetsuTest(unittest.TestCase):
    def test_ok(self):
        bad, lines = run(RETSU)
        self.assertEqual(bad, [])
        self.assertEqual(lines, ["- r｜t/a.tsv｜2列｜表 1｜行 2", "- r｜d/*.tsv｜3列｜表 2｜行 3"])

    def test_not_checked(self):
        bad, lines = run(RETSU, sources={})
        self.assertEqual(bad, [])
        self.assertEqual(len(lines), 1)
        self.assertIn("照合しなかった：r（列の表の行 5", lines[0])

    def test_retsu_head(self):
        rows = retsu.read_rows(tsv("repo\thyo\tretsu\timi\tsasu\tkubun", *RETSU))
        bad, _ = retsu.check(rows, {"r": MemSource(FILES)})
        self.assertEqual(len(bad), 1)
        self.assertIn("列名の行", bad[0])

    def test_empty_column(self):
        bad, _ = run(RETSU[:1] + ["r\tt/a.tsv\tjotai\t\t\t数値がある;欄が空\t"] + RETSU[2:])
        self.assertEqual(bad, ["teigi/retsu.tsv 3行：imi が空"])

    def test_table_head(self):
        f = dict(FILES, **{"d/y.tsv": tsv("suji\tbubun\tshiryo", "a1\t\t")})
        bad, _ = run(RETSU, f)
        self.assertEqual(len(bad), 1)
        self.assertIn("d/y.tsv 1行：列名の行", bad[0])

    def test_kubun(self):
        f = dict(FILES, **{"t/a.tsv": tsv("id\tjotai", "a1\t数値がある", "a2\t無い")})
        bad, _ = run(RETSU, f)
        self.assertEqual(bad, ["r t/a.tsv 3行：jotai の字「無い」が kubun に無い"])

    def test_sasu_hyo(self):
        f = dict(FILES, **{"d/y.tsv": tsv("suji\tshiryo\tbubun", "a9\t\t")})
        bad, _ = run(RETSU, f)
        self.assertEqual(bad, ["r d/y.tsv 2行：suji の字「a9」が t/a.tsv#id に無い"])

    def test_sasu_hyo_tsunagi(self):
        """資料の id を「；」でつないだ字は、どの id とも同じでないので止まる（緩めない）。"""
        f = dict(FILES, **{"d/y.tsv": tsv("suji\tshiryo\tbubun", "a1；a2\t\t")})
        bad, _ = run(RETSU, f)
        self.assertEqual(len(bad), 1)
        self.assertIn("「a1；a2」", bad[0])

    def test_sasu_atama(self):
        """頭の字を付けた形（`<頭の字>:<表のパス>#<列>`）。頭の字で始まり、残りの字がその列にあれば合う（SCHEMA.md 7.20。2026-12-13）。"""
        r = RETSU[:2] + ["r\td/*.tsv\tsuji\t項目\ttk:t/a.tsv#id\t\t"] + RETSU[3:]
        f = dict(FILES, **{"d/x.tsv": tsv("suji\tshiryo\tbubun", "tk:a1\tpt:p/1\t3", "tk:a2\tdoc:d/2\t"),
                           "d/y.tsv": tsv("suji\tshiryo\tbubun", "\t\t")})
        self.assertEqual(run(r, f)[0], [])
        f = dict(f, **{"d/y.tsv": tsv("suji\tshiryo\tbubun", "a1\t\t", "tk:a9\t\t", "tk:tk:a1\t\t")})
        bad, _ = run(r, f)
        self.assertEqual(bad, ["r d/y.tsv 2行：suji の字「a1」が頭の字「tk:」で始まらない",
                               "r d/y.tsv 3行：suji の字「tk:a9」が tk:t/a.tsv#id に無い",
                               "r d/y.tsv 4行：suji の字「tk:tk:a1」が tk:t/a.tsv#id に無い"])

    def test_sasu_atama_saki_nai(self):
        f = dict(FILES, **{"d/x.tsv": tsv("suji\tshiryo\tbubun", "tk:a1\t\t"), "d/y.tsv": tsv("suji\tshiryo\tbubun")})
        bad, _ = run(RETSU[:2] + ["r\td/*.tsv\tsuji\t項目\ttk:t/b.tsv#id\t\t"] + RETSU[3:], f)
        self.assertEqual(bad, ["teigi/retsu.tsv 4行：sasu の tk:t/b.tsv#id に当たる表か列が無い"])

    def test_sasu_id(self):
        f = dict(FILES, **{"d/y.tsv": tsv("suji\tshiryo\tbubun", "a1\tsp:x/1\t", "a1\tpt\t")})
        bad, _ = run(RETSU, f)
        self.assertEqual(len(bad), 2)
        self.assertIn("「sp:x/1」の頭の字", bad[0])
        self.assertIn("「pt」の頭の字", bad[1])

    def test_sasu_kensa(self):
        f = {k: v for k, v in FILES.items() if k != "tools/k.py"}
        bad, _ = run(RETSU, f)
        self.assertEqual(bad, ["teigi/retsu.tsv 6行：r の sasu のツール tools/k.py が無い"])

    def test_sasu_kata(self):
        for s in ("t/a.tsv", "ID:", "ID:PT", "kensa:", "t/a.tsv#id#x", "参照", "TK:t/a.tsv#id", "tk:t/a.tsv",
                  "tk:x:t/a.tsv#id", ":t/a.tsv#id"):
            bad, _ = run(RETSU[:2] + [f"r\td/*.tsv\tsuji\t項目\t{s}\t\t"] + RETSU[3:])
            self.assertEqual(len(bad), 1, s)
            self.assertIn("sasu が決まった形のどれでもない", bad[0])

    def test_sasu_saki_nai(self):
        bad, _ = run(RETSU[:2] + ["r\td/*.tsv\tsuji\t項目\tt/b.tsv#id\t\t"] + RETSU[3:])
        self.assertEqual(bad, ["teigi/retsu.tsv 4行：sasu の t/b.tsv#id に当たる表か列が無い"])

    def test_hyo_nai(self):
        bad, _ = run(RETSU + ["r\tz/*.tsv\tid\t何か\t\t\t"])
        self.assertEqual(bad, ["r z/*.tsv：当たる表が無い（teigi/retsu.tsv 7行）"])

    def test_kasanari(self):
        bad, _ = run(RETSU + ["r\tt/a.tsv\tid\t別\t\t\t"])
        self.assertEqual(bad, ["teigi/retsu.tsv 7行：repo・hyo・retsu の組が 2行と重なる（r｜t/a.tsv｜id）"])

    def test_lock_source(self):
        """lock の版のファイルで照合する。lock の files に無いパスは読まずに止まる。"""
        with tempfile.TemporaryDirectory() as d:
            for p, t in FILES.items():
                os.makedirs(os.path.join(d, os.path.dirname(p)), exist_ok=True)
                with open(os.path.join(d, p), "w", encoding="utf-8") as fh:
                    fh.write(t)
            g = ["git", "-C", d, "-c", "user.name=t", "-c", "user.email=t@t"]
            subprocess.run(["git", "init", "-q", d], check=True)
            subprocess.run(g + ["add", "."], check=True)
            subprocess.run(g + ["commit", "-qm", "t"], check=True)
            sha = subprocess.run(g + ["rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
            ok = retsu.LockSource("r", sha, ["t/a.tsv", "d/*.tsv", "tools/k.py"], d)
            self.assertEqual(run(RETSU, sources={"r": ok})[0], [])
            ng = retsu.LockSource("r", sha, ["t/a.tsv", "tools/k.py"], d)
            bad, _ = run(RETSU, sources={"r": ng})
            self.assertEqual(len(bad), 1)
            self.assertIn("lock の files に無いパス", bad[0])

    def test_repo(self):
        self.assertEqual(retsu.main([]), 0)


if __name__ == "__main__":
    unittest.main()
