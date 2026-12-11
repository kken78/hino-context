"""入力の版のずれを出す（SCHEMA.md §1。2026-12-11）。

inputs.lock.json の SHA と、各入力の main の先頭（origin/main）を比較し、入力ごとに、遅れているコミットの数と、lock の files に当たる
ファイルのうち、足された・変わった・無くなったものの数を出す。入力の作業ツリーの HEAD は動かさない（git fetch で origin/main だけを
新しくする）。lock も入力も書き換えない。lock を上げるかどうかは、出力を見て人が決める（CLAUDE.md「進め方」の「足す前に比較する」）。

使い方：
  python3 -B tools/lock_zure.py [--no-fetch] [--summary <ファイル>]
      入力の場所は tools/inputs.py と同じ（環境変数 HINO_CONTEXT_INPUTS・HINO_CONTEXT_RONTEN）。--no-fetch は git fetch をしない。
      --summary は、同じ中身を Markdown の表にしてファイルの終わりに足す（GitHub Actions の GITHUB_STEP_SUMMARY に使う）。
  python3 -B tools/lock_zure.py --clone <場所>
      5つの入力を、公開のリポジトリから <場所>/<名前> に clone し、lock の SHA を HEAD にする（GitHub Actions の検査のため。
      HINO_CONTEXT_INPUTS=<場所>、HINO_CONTEXT_RONTEN=<場所>/hino-ronten として使う）。

終了コード：0 比較できた（ずれがあっても 0。ずれは出力で示す）／2 入力か lock を読めない。
"""
import argparse
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import inputs  # noqa: E402

OWNER = "kken78"
BRANCH = "main"
JOTAI = {"A": "足された", "M": "変わった", "D": "無くなった"}


class ZureError(Exception):
    pass


def git(d, *args):
    r = subprocess.run(["git", "-C", d, *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise ZureError(f"{d}：git {' '.join(args)} が終了コード {r.returncode}（{r.stderr.strip()}）")
    return r.stdout


def clone(basho, lock):
    """5つの入力を clone し、lock の SHA を HEAD にする。"""
    os.makedirs(basho, exist_ok=True)
    for repo in inputs.REPOS:
        d = os.path.join(basho, repo)
        if not os.path.isdir(os.path.join(d, ".git")):
            r = subprocess.run(["git", "clone", "-q", "--no-checkout", f"https://github.com/{OWNER}/{repo}.git", d],
                               capture_output=True, text=True)
            if r.returncode != 0:
                raise ZureError(f"{repo}：clone できない（{r.stderr.strip()}）")
        git(d, "-c", "advice.detachedHead=false", "checkout", "-q", "--detach", lock[repo]["sha"])
        print(f"{repo}：{lock[repo]['sha'][:7]}（{d}）")
    return 0


def zure(repo, lock, fetch=True):
    """入力1つ → dict（sha、main、okure、henka：[(状態, パス)]）"""
    d = inputs.repo_dir(repo)
    if not os.path.isdir(d):
        raise ZureError(f"{repo}：{d} が無い")
    if fetch:
        git(d, "fetch", "-q", "origin", f"+refs/heads/{BRANCH}:refs/remotes/origin/{BRANCH}")
    sha = lock[repo]["sha"]
    main = git(d, "rev-parse", f"origin/{BRANCH}").strip()
    if subprocess.run(["git", "-C", d, "merge-base", "--is-ancestor", sha, main]).returncode != 0:
        raise ZureError(f"{repo}：lock の {sha[:7]} が origin/{BRANCH} の祖先でない")
    okure = int(git(d, "rev-list", "--count", f"{sha}..{main}").strip())
    henka = []
    for line in git(d, "diff", "--name-status", "--no-renames", sha, main).splitlines():
        st, _, path = line.partition("\t")
        if any(inputs.match_lock(p, path) for p in lock[repo]["files"]):
            henka.append((st[:1], path))
    return dict(repo=repo, sha=sha, main=main, okure=okure, henka=henka)


def gyo(z):
    n = {k: sum(1 for s, _ in z["henka"] if s == k) for k in JOTAI}
    return n


def hyoji(rs):
    out = []
    for z in rs:
        n = gyo(z)
        if z["okure"] == 0:
            out.append(f"{z['repo']}：lock {z['sha'][:7]} は main と同じ")
            continue
        yomu = "読むファイルの違いは無い" if not z["henka"] else "読むファイルのうち " + "、".join(
            f"{JOTAI[k]} {n[k]}" for k in JOTAI if n[k])
        out.append(f"{z['repo']}：lock {z['sha'][:7]}、main {z['main'][:7]}、遅れているコミット {z['okure']}。{yomu}")
        for s, p in [x for x in z["henka"] if x[0] != "A"][:20]:
            out.append(f"  - {JOTAI.get(s, s)}：{p}")
    return out


def markdown(rs):
    out = ["## 入力の版のずれ（tools/lock_zure.py）", "", "| 入力 | lock | main | 遅れているコミット | 足された | 変わった | 無くなった |",
           "| --- | --- | --- | --- | --- | --- | --- |"]
    for z in rs:
        n = gyo(z)
        out.append(f"| {z['repo']} | {z['sha'][:7]} | {z['main'][:7]} | {z['okure']} | {n['A']} | {n['M']} | {n['D']} |")
    kawari = [(z["repo"], s, p) for z in rs for s, p in z["henka"] if s != "A"]
    if kawari:
        out += ["", "変わった・無くなった読むファイル（20件まで）：", ""]
        out += [f"- {r}：{JOTAI.get(s, s)}：{p}" for r, s, p in kawari[:20]]
    out.append("")
    out.append("lock を上げるかどうかは、CLAUDE.md「進め方」の「足す前に比較する」に沿って人が決める。")
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--no-fetch", action="store_true")
    ap.add_argument("--summary")
    ap.add_argument("--clone")
    a = ap.parse_args(argv)
    try:
        lock = inputs.load_lock()
        if a.clone:
            return clone(a.clone, lock)
        rs = [zure(repo, lock, not a.no_fetch) for repo in inputs.REPOS]
    except (ZureError, inputs.InputError) as e:
        print(f"止めた：{e}")
        return 2
    print("\n".join(hyoji(rs)))
    if a.summary:
        with open(a.summary, "a", encoding="utf-8") as f:
            f.write(markdown(rs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
