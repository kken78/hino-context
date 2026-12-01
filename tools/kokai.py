"""論点ノートの画面の、公開する中身を作る（docs/design.md 4節の「公開の手順」）。push はしない。

  python3 -B tools/kokai.py <コミット> [--out DIR]

1. 名指ししたコミットを、git archive で別の場所に取り出す（このリポジトリの作業ツリーとブランチは変えない）。
2. 取り出した場所で、build/ の無い状態から tools/kensa.py を行う（全部の検査と、論点ノートの画面の作成と点検を含む）。
   論点ノートについてのページの版には、名指ししたコミットが入る（環境変数 HINO_CONTEXT_COMMIT）。
3. 終了コードが 0 のときだけ、build/gamen/ を公開する中身のフォルダ（DIR/site）に写す。作った記録の sakusei.json は写さない。
   .nojekyll を足す。
4. 写したフォルダで tools/gamen_kensa.py をもう一度行い、0 のときだけ、場所、ファイルの数、合計の大きさと、ファイルごとの
   sha256 の一覧を表示する（一覧は DIR/sha256.txt にも書く）。
どこかで失敗したら、件数と該当を示して終了コード 1。DIR が既にあれば、何もせずに止める。
入力のリポジトリ（HINO_CONTEXT_INPUTS、HINO_CONTEXT_RONTEN）は、いまの環境のものを使う（入力が lock の版でなければ
tools/inputs.py が止める）。hino-portal は使わない（論点ノートの画面は hino-portal の共通の部品を使わない。2026-12-01）。
"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
PY = [sys.executable, "-B"]
SITE = "site"
KIROKU = "sakusei.json"   # tools/build_gamen.py が書く、作った記録（公開しない）


def git(*args, **kw):
    return subprocess.run(["git", "-C", REPO, *args], capture_output=True, **kw)


def toridasu(sha, dest):
    """コミット sha の中身を dest に取り出す（git archive と tar）。"""
    os.makedirs(dest)
    a = subprocess.Popen(["git", "-C", REPO, "archive", "--format=tar", sha], stdout=subprocess.PIPE)
    t = subprocess.run(["tar", "-x", "-C", dest], stdin=a.stdout)
    a.stdout.close()
    if a.wait() or t.returncode:
        raise SystemExit(f"止めた：コミット {sha} を取り出せない（git archive {a.returncode}、tar {t.returncode}）")


def ichiran(site):
    """→ [(場所, 大きさ, sha256)]（site からの場所の順）。"""
    out = []
    for root, _, fs in os.walk(site):
        for f in fs:
            p = os.path.join(root, f)
            with open(p, "rb") as fh:
                b = fh.read()
            out.append((os.path.relpath(p, site), len(b), hashlib.sha256(b).hexdigest()))
    return sorted(out)


def utsusu(src_gamen, site):
    """build/gamen/ を site に写し、.nojekyll を足す。作った記録（sakusei.json）は写さない。"""
    shutil.copytree(src_gamen, site, ignore=lambda d, names: [KIROKU] if os.path.samefile(d, src_gamen) and KIROKU in names else [])
    with open(os.path.join(site, ".nojekyll"), "w", encoding="utf-8"):
        pass


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("commit")
    ap.add_argument("--out", default="")
    a = ap.parse_args(argv)
    r = git("rev-parse", "--verify", "--quiet", a.commit + "^{commit}", text=True)
    if r.returncode:
        print(f"止めた：コミット {a.commit} が無い")
        return 1
    sha = r.stdout.strip()
    out = os.path.abspath(a.out or os.path.join(tempfile.gettempdir(), f"hino-context-kokai-{sha[:12]}"))
    if os.path.exists(out):
        print(f"止めた：{out} が既にある（別の場所を --out で指定する）")
        return 1
    work = tempfile.mkdtemp(prefix="hino-context-kokai-src-")
    src = os.path.join(work, "src")
    try:
        toridasu(sha, src)
        env = dict(os.environ, HINO_CONTEXT_COMMIT=sha)
        print(f"取り出した：{sha}（{src}）。tools/kensa.py を行う", flush=True)
        r = subprocess.run(PY + [os.path.join(src, "tools", "kensa.py")], cwd=src, env=env)
        if r.returncode:
            print(f"止めた：tools/kensa.py の終了コード {r.returncode}。公開する中身は作っていない")
            return 1
        gdir = os.path.join(src, "build", "gamen")
        if not os.path.isdir(gdir):
            print(f"止めた：{gdir} が無い")
            return 1
        os.makedirs(out)
        site = os.path.join(out, SITE)
        utsusu(gdir, site)
        r = subprocess.run(PY + [os.path.join(src, "tools", "gamen_kensa.py"), "--dir", site], cwd=src, env=env)
        if r.returncode:
            print(f"止めた：写したフォルダの tools/gamen_kensa.py の終了コード {r.returncode}（{site} は残している）")
            return 1
    finally:
        shutil.rmtree(work, ignore_errors=True)
    L = ichiran(site)
    lines = [f"{h}  {p}" for p, _, h in L]
    with open(os.path.join(out, "sha256.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"コミット {sha}")
    print(f"公開する中身：{site}（ファイル {len(L)}、合計 {sum(n for _, n, _ in L):,} バイト）")
    print(f"sha256 の一覧：{os.path.join(out, 'sha256.txt')}（sha256 {hashlib.sha256(open(os.path.join(out, 'sha256.txt'), 'rb').read()).hexdigest()}）")
    print("push はしていない")
    return 0


if __name__ == "__main__":
    sys.exit(main())
