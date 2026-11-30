"""論点の町の資料の一覧と、町の資料の記述の並び（SCHEMA.md 7.10・7.13、docs/design.md 4節の issue の2。2026-11-30）。

論点の上で、2つの関係を合わせて使う。新しい表は作らない。
- 「資料が、論点について記す」：論点の町の資料の記述（tools/build_note.py の Page.ronten の docs）。資料ごとにまとめる。
- 「質問が、資料を取り上げる」：質問が取り上げた資料と出来事の表（taio/konkyo.tsv）。論点の質問のうち、その資料を取り上げた
  と読まれた質問を、資料ごとに数える。

aite は、資料の ID（基本の台帳）で比較する。aite が名前のままの行は、次の決まりで資料の ID に対応づける（ate）。
(1) aite が資料の一覧の表の ID なら、その ID。
(2) 資料と出来事の名前の表の、その行のテーマの行が「出来事」なら当てない。資料の行で id があるのに aite が名前のままの行は、
    質問の日以前の日付の資料が無い行（tools/yomi.py の aite_of）なので、当てない。
(3) ほかは、aite の字が、資料の一覧の表の namae、計画ライブラリの計画の JSON の meta.name、hino-town-docs の資料の台帳
    （data/sources.tsv）の title と、SCHEMA.md §3 の正規化をかけて同じときだけ、その資料を候補にする。似ているだけの名前は
    当てない。候補のうち、資料の日付（資料の一覧の表の hiduke。表に無い町の資料は台帳の date）が質問の日より前か同じ日の
    もので、いちばん新しい資料の ID にする（tools/yomi.py の aite_of と同じ決め方）。日付の分からない候補は使わない。

使い方：
  python3 -B tools/ronten_shiryo.py --namae    名前ごとの当て方の数と、当てられなかった名前を、取り上げた質問の多い順に出す
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import inputs  # noqa: E402
import keys  # noqa: E402
import keikaku_kankei as kk  # noqa: E402
import kisai as ks  # noqa: E402
import shogo  # noqa: E402
import yomi as ym  # noqa: E402

# 当て方の種類（ate の2つめの値）
ID, NAMAE, DEKIGOTO, MAE, NASHI = "ID", "名前", "出来事", "前", "なし"
MAE_HYO = "前（名前の表）"      # 名前の表に id があるが、質問の日以前の日付の資料が無い行
SAKUTEI = "策定中"              # 質問の日以前の日付の資料が無く、質問の日が、その計画の策定の期間の中にある行（SCHEMA.md 7.13。2026-11-30）


def norm(s):
    return shogo.norm(s)


class Ate:
    """aite の字 → 資料の一覧の表の ID（SCHEMA.md 7.10。2026-11-30）。"""

    def __init__(self, inp, bunsho_rows=None, namae_rows=None, kankei=None):
        self.inp = inp
        self.kankei = kankei
        bunsho_rows = ks.bunsho_rows() if bunsho_rows is None else bunsho_rows
        self.hiduke = {r["bunsho"]: r["hiduke"] for r in bunsho_rows}
        namae_rows = ym.read_namae() if namae_rows is None else namae_rows
        self.namae = {(r["theme"], r["namae"]): r for r in namae_rows}
        self.namae_ids = {}
        for r in namae_rows:
            if r["shu"] != ym.DEKIGOTO and r["id"]:
                self.namae_ids.setdefault((r["theme"], r["namae"]), []).append(r["id"])
        docs = inp.docs()
        self.doc_hi = {f"doc:{i}": r.get("date", "") for i, r in docs.items()}
        # 正規化した名前 → 資料の ID の集まり
        self.moto = {}
        for r in bunsho_rows:
            self.moto.setdefault(norm(r["namae"]), set()).add(r["bunsho"])
        plans = {}
        for b in self.hiduke:
            k = keys.RE_PLAN.fullmatch(b) or ks.RE_SHIRYO.match(b + "/1")
            pid = k.group(1) if k and b.startswith("plan:") else (k.group(3) if k else None)
            if pid:
                plans.setdefault(pid, set()).add(b)
        # 計画ライブラリの計画は、台帳（sources_index.tsv）にある計画の JSON の meta.name
        for pid in dict.fromkeys(r["id"] for r in inp.sources_index()):
            name = ((inp.plan(pid) or {}).get("meta") or {}).get("name", "")
            if name:
                # 計画の資料の ID は、資料の一覧の表の、その計画の行（版ごとの行の全部）。表に無い計画は plan:<id>（日付が無いので使わない）
                self.moto.setdefault(norm(name), set()).update(plans.get(pid) or {f"plan:{pid}"})
        for i, r in docs.items():
            if r.get("title"):
                self.moto.setdefault(norm(r["title"]), set()).add(f"doc:{i}")

    def hi(self, b):
        """資料の ID → 資料の日付（比較に使う YYYY-MM-DD）。分からなければ空。"""
        h = self.hiduke.get(b) or self.doc_hi.get(b, "")
        return ym.hi_of(h) if len(h) in (7, 10) else ""

    def __call__(self, theme, aite, question):
        """→ (資料の ID か None, 当て方の種類)。"""
        if aite in self.hiduke:
            return aite, ID
        r = self.namae.get((theme, aite))
        if r is not None and r["shu"] == ym.DEKIGOTO:
            return None, DEKIGOTO
        qh = ym.q_hi(question)
        if r is not None and r["id"]:
            b = self.sakuteichu(self.namae_ids.get((theme, aite), []), qh)
            return (b, SAKUTEI) if b else (None, MAE_HYO)
        kouho = self.moto.get(norm(aite), set())
        if not kouho:
            return None, NASHI
        mae = sorted((self.hi(b), b) for b in kouho if self.hi(b) and self.hi(b) <= qh)
        if not mae:
            b = self.sakuteichu(kouho, qh)
            return (b, SAKUTEI) if b else (None, MAE)
        return mae[-1][1], NAMAE

    def sakuteichu(self, kouho, qh):
        """質問の日 qh より後の日付の資料のうち、その計画の策定の期間（tools/keikaku_kankei.py の sakutei_kikan）の中に qh がある
        計画の資料で、いちばん早い日付のもの。無ければ None（SCHEMA.md 7.13。2026-11-30）。"""
        if self.kankei is None:
            return None
        xs = []
        for b in kouho:
            pid = kk.pid_of(b)
            h = self.hi(b)
            k = self.kankei.sakutei_kikan(pid) if pid else None
            if h and h > qh and k and k[0] <= qh <= k[1]:
                xs.append((h, b))
        return min(xs)[1] if xs else None


KONKYO_PATH = os.path.join(inputs.ROOT, "taio", "konkyo.tsv")
KONKYO_COLS = ["question", "n", "theme", "aite", "hani", "yomi", "chu"]     # tools/konkyo.py の COLS と同じ
_CACHE = {}


def konkyo_rows(path=KONKYO_PATH):
    """taio/konkyo.tsv の行（tools/konkyo.py の read と同じ。tools/konkyo.py は tools/build_note.py を読み込むので、ここで読む）。
    表が無ければ空。"""
    if path not in _CACHE:
        if not os.path.exists(path):
            _CACHE[path] = []
        else:
            with open(path, encoding="utf-8") as f:
                _CACHE[path] = inputs.read_tsv(f.read(), os.path.relpath(path, inputs.ROOT), KONKYO_COLS)
    return _CACHE[path]


def ate_of(inp):
    """入力ごとに1つの Ate。"""
    k = ("ate", id(inp))
    if k not in _CACHE:
        _CACHE[k] = Ate(inp, kankei=kk.kankei_of(inp))
    return _CACHE[k]


def bunsho_key(x):
    """町の資料の記述 → 資料の ID（資料の一覧の表の ID。表に無い資料は、ページを除いた ID）。"""
    b = x.get("bunsho") or ks.bunsho_of(x["source"])
    if b:
        return b
    try:
        kind, g = keys.parse(x["source"])
    except keys.KeyFormError:
        return x["source"]
    return f"doc:{g[0]}" if kind == "doc" else (f"pt:{g[0]}/{g[1]}" if kind == "pt" else x["source"])


def basho(inp, x, file_jun):
    """記述 → 資料の中の場所の順のキー（ファイルの順、ページ、段落の番号）。段落の番号は、生成AIが付けた記述は範囲の始め、
    確定済みの記録は、引用の始めの字があるページの段落（見つからなければ、そのページの最後）。"""
    try:
        kind, g = keys.parse(x["source"])
    except keys.KeyFormError:
        return (0, 0, 0)
    if kind == "doc":
        f, page = 0, int(g[1])
    elif kind == "pt":
        f, page = file_jun.get((g[0], g[1]), 999), int(g[2])
    else:
        return (0, 0, 0)
    if x.get("jun"):
        return (f, page, x["jun"][2])
    ps = ks.page_danraku(inp, x["source"]) or []
    q = norm(x.get("quote", ""))[:20]
    if q:
        zen = [norm(p) for p in ps]
        pos = "".join(zen).find(q)
        if pos >= 0:
            n = 0
            for i, z in enumerate(zen):
                n += len(z)
                if pos < n:
                    return (f, page, i + 1)
    return (f, page, len(ps) + 1)


def file_jun(inp):
    """(計画, ファイルの名前（拡張子を除く）) → 計画ライブラリの台帳（sources_index.tsv）の中の順。"""
    out = {}
    for i, r in enumerate(inp.sources_index()):
        out[(r["id"], os.path.splitext(r["file"])[0])] = i
    return out


def narabi(inp, docs, qkeys, konkyo_rows, ate, hiduke_of, fj=None, P=None, kankei=None):
    """論点の町の資料の記述 docs と、論点の質問 qkeys（質問の並び。質問ごとに (question, n) の組の集まり）→ (資料の並び, 並びの根拠)。

    資料ごとに dict(bunsho, items（資料の中の場所の順）, hiduke（資料の日付。比較に使う字）, shitsumon（その資料を取り上げた
    と読まれた質問の数）, sakuteichu（そのうち、策定中の質問の数）, dan（1 主に扱う計画、2 その計画が記している策定にかかわる資料、
    3 その計画が上位として挙げている計画、4 そのほか）)。並びは narabe（SCHEMA.md 7.13 の「計画の位置づけによる並び」。2026-11-30）。
    P は論点の名前、kankei は tools/keikaku_kankei.py の Kankei（どちらかが None なら、資料の日付の新しい順）。
    ate は、Ate か、Ate を返す関数（当てる行があるときだけ作る）。fj は file_jun（None なら入力から作る）。"""
    if fj is None:
        fj = _CACHE.setdefault(("fj", id(inp)), file_jun(inp))
    by_q = {}
    for r in konkyo_rows:
        by_q.setdefault((r["question"], r["n"]), []).append(r)
    gr = {}
    for x in docs:
        gr.setdefault(bunsho_key(x), []).append(x)
    kazu = {b: 0 for b in gr}
    saku = {b: 0 for b in gr}
    for pairs in qkeys:
        ids = {}
        for k in pairs:
            for r in by_q.get(k, []):
                if not isinstance(ate, Ate):
                    ate = ate()
                b, why = ate(r["theme"], r["aite"], r["question"])
                if b:
                    ids[b] = ids.get(b, True) and why == SAKUTEI
        for b in set(ids) & set(gr):
            kazu[b] += 1
            saku[b] += 1 if ids[b] else 0
    out = []
    for b, xs in gr.items():
        items = [x for _, _, x in sorted(((basho(inp, x, fj), i, x) for i, x in enumerate(xs)), key=lambda t: (t[0], t[1]))]
        out.append(dict(bunsho=b, items=items, hiduke=hiduke_of(b, xs), shitsumon=kazu[b], sakuteichu=saku[b], dan=4))
    riyu = narabe(out, P, kankei)
    return out, riyu


def _hi_key(d):
    return ("" if d["hiduke"] else "1", _hanten(d["hiduke"]), -len(d["items"]), d["bunsho"])


def narabe(out, P, K):
    """資料の並び out を、計画どうしの関係で並べ替える（SCHEMA.md 7.13 の「計画の位置づけによる並び」。2026-11-30）。
    → 並びの根拠 dict(kimari（主に扱う計画の決まり方。決まらなければ None）, shu（主に扱う単位の並び）, konkyo, sakutei（資料 →
    資料どうしの関係の表の行）, ue（上位として挙げる単位 → 深さ）, node（資料 → 並べる単位）)。"""
    out.sort(key=_hi_key)
    if K is None or P is None or not out:
        return dict(kimari=None, shu=[], konkyo=[], sakutei={}, ue={}, node={})
    node = {d["bunsho"]: K.node(d["bunsho"]) for d in out}
    S = set(node.values())
    M, kimari, konkyo = K.shu(P, S)
    if not M:
        return dict(kimari=None, shu=[], konkyo=[], sakutei={}, ue={}, node=node)
    sogo = K.ser(kk.SOGO)
    sakutei = K.sakutei_shiryo(M, set(node))
    ue = K.ue_tadoru(M, S)
    for d in out:
        n = node[d["bunsho"]]
        d["dan"] = 1 if n in M else 2 if d["bunsho"] in sakutei else 3 if n in ue else 4
    saishin = {}
    for d in out:
        n = node[d["bunsho"]]
        if d["hiduke"] and d["hiduke"] > saishin.get(n, ""):
            saishin[n] = d["hiduke"]

    def kai_no_kazu(n, nakama):
        # 同じ順の中で、n を上位として挙げている単位の数（下位の側を先にする。関係の向き）
        return len({lo for lo, up, _ in K.ue if up == n and lo in nakama and lo != n})

    dan_no = {}
    for d in out:
        dan_no.setdefault(d["dan"], set()).add(node[d["bunsho"]])

    def key(d):
        n = node[d["bunsho"]]
        if d["dan"] in (1, 3):
            return (d["dan"], 1 if n == sogo else 0, ue.get(n, 0), kai_no_kazu(n, dan_no[d["dan"]]), K.kanren_jun(P, n),
                    "" if saishin.get(n) else "1", _hanten(saishin.get(n, "")), n) + _hi_key(d)
        return (d["dan"],) + _hi_key(d)
    out.sort(key=key)
    shu = list(dict.fromkeys(node[d["bunsho"]] for d in out if d["dan"] == 1))
    return dict(kimari=kimari, shu=shu, konkyo=konkyo, sakutei=sakutei, ue=ue, node=node)


def _hanten(h):
    """日付の字を、新しい順に並ぶ字にする。"""
    return "".join(chr(0x10FFFF - ord(c)) for c in h)


def namae_tokei(inp, konkyo_rows, ate):
    """konkyo の行の、名前（aite が資料の ID でない字）ごとの当て方 → {(theme, aite): (当て方の種類の数, 質問の集まり, 当てた ID)}。"""
    out = {}
    for r in konkyo_rows:
        b, why = ate(r["theme"], r["aite"], r["question"])
        if why == ID:
            continue
        x = out.setdefault((r["theme"], r["aite"]), ({}, set(), set()))
        x[0][why] = x[0].get(why, 0) + 1
        x[1].add((r["question"], r["n"]))
        if b:
            x[2].add(b)
    return out


def main(argv=None):
    import konkyo
    p = argparse.ArgumentParser(description="論点の町の資料の一覧に使う、質問が取り上げた資料の名前の当て方を出す")
    p.add_argument("--namae", action="store_true")
    p.add_argument("--n", type=int, default=30)
    a = p.parse_args(argv)
    try:
        inp = inputs.Inputs()
        ate = Ate(inp)
        rows = konkyo.read()
    except (inputs.InputError, OSError) as e:
        print(f"止めた：{e}", file=sys.stderr)
        return 1
    t = namae_tokei(inp, rows, ate)
    shiryo = {k: v for k, v in t.items() if DEKIGOTO not in v[0]}
    for why in (NAMAE, MAE, MAE_HYO, NASHI):
        ks_ = [k for k, v in shiryo.items() if why in v[0]]
        print(f"{why}：名前 {len(ks_)}（質問 {sum(len(shiryo[k][1]) for k in ks_)}）")
    if a.namae:
        for why in (NAMAE, NASHI):
            print(f"\n## {why}（取り上げた質問の多い順）")
            for k, v in sorted(((k, v) for k, v in shiryo.items() if why in v[0]), key=lambda kv: (-len(kv[1][1]), kv[0]))[:a.n]:
                print(f"{k[0]}\t{k[1]}\t質問 {len(v[1])}\t{'、'.join(sorted(v[2]))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
