"""tools/lock_zure.py のテスト（入力の版のずれ。2026-12-11）。"""
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import lock_zure as lz  # noqa: E402


def g(d, *a):
    return subprocess.run(["git", "-C", d, "-c", "user.name=t", "-c", "user.email=t@example.jp", "-c", "commit.gpgsign=false",
                           *a], check=True, capture_output=True, text=True).stdout.strip()


class TestZure(unittest.TestCase):
    def test_zure(self):
        # lock の SHA から origin/main までのコミットの数と、lock の files に当たるファイルの変化だけを数える
        with tempfile.TemporaryDirectory() as t:
            d = os.path.join(t, "x")
            os.makedirs(os.path.join(d, "data"))
            g(t, "init", "-q", d)
            for name, s in (("data/a.tsv", "1"), ("data/b.tsv", "1"), ("memo.txt", "1")):
                open(os.path.join(d, name), "w").write(s)
            g(d, "add", ".")
            g(d, "commit", "-q", "-m", "1")
            sha = g(d, "rev-parse", "HEAD")
            open(os.path.join(d, "data", "a.tsv"), "w").write("2")
            open(os.path.join(d, "data", "c.tsv"), "w").write("1")
            open(os.path.join(d, "memo.txt"), "w").write("2")
            os.remove(os.path.join(d, "data", "b.tsv"))
            g(d, "add", "-A")
            g(d, "commit", "-q", "-m", "2")
            g(d, "update-ref", "refs/remotes/origin/main", "HEAD")
            lock = {"x": {"sha": sha, "files": ["data/*.tsv"]}}
            with mock.patch.object(lz.inputs, "repo_dir", lambda repo: d):
                z = lz.zure("x", lock, fetch=False)
            self.assertEqual(z["okure"], 1)
            self.assertEqual(sorted(z["henka"]), [("A", "data/c.tsv"), ("D", "data/b.tsv"), ("M", "data/a.tsv")])
            self.assertIn("| x | ", lz.markdown([z]))
            self.assertIn("遅れているコミット 1", lz.hyoji([z])[0])


if __name__ == "__main__":
    unittest.main()
