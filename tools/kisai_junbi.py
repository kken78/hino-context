"""資料の段落と事項の対応（taio/kisai.tsv。SCHEMA.md 7.13）の、まだ読んでいない計画を読むための準備（SCHEMA.md 7.13 の
「計画の読み取りの続きの準備」。2026-12-12。案）。読み取りそのものは行わない。

使い方：
  python3 -B tools/kisai_junbi.py                 準備の表（taio/yomi-kisai/junbi/junbi.tsv）を作る
  python3 -B tools/kisai_junbi.py --kensa         作り直した行が準備の表と同じかを確認する（違えば終了コード 1。書き換えない）
  python3 -B tools/kisai_junbi.py --zairyo <場所> [--taba <束,束,…>]
                                                  読み手に渡す材料（束ごとの本文、テーマごとの論点の一覧、束の記録）を、
                                                  リポジトリの外の <場所> に書く。--taba で束を選ぶ（省くと全部）
  python3 -B tools/kisai_junbi.py --torikomi <場所> [--taba <束,束,…>]
                                                  読み手 a と b の出力（<場所>/<読み手>/<分野>-<束>-<読み手>.tsv）を確認し、
                                                  taio/yomi-kisai/ に写して、束の記録 taba-<分野>.json に束を足す
                                                  （taio/kisai.tsv は作らない。SCHEMA.md 7.13 の「読みの材料と取り込み」）
  python3 -B tools/kisai_junbi.py --mitsumori     計画ごと、テーマごとのページ、段落、字、束、候補の論点の数を出す
  python3 -B tools/kisai_junbi.py --jisshi        実施計画（jisshi）を読むことで出力が変わるかの比較の数を出す

読む計画と、ページごとの候補のテーマ（決め方は SCHEMA.md 7.13。どれも入力から毎回求め、推し量らない）：
  sogo6       本編 honpen-03〜05 の、分野のページ（sogo6.json の programs のブロックの source で決める）。テーマは、その分野のテーマ
              （tools/kisai.py の theme_of_bunya）。honpen-02 の16ページと honpen-06 の2ページは、分野㉝のテーマ（b33）
  toshimaster 本編 honpen-01〜14 の全部のページ。テーマは、sogo6 のメタデータの sogo で相手の id がこの計画の分野のテーマ
  youho       本編（令和8年6月一部改正のあとの版）の全部のページと、令和7年3月策定の版のうち、本文が新しい版のどのページとも
              同じでないページ。テーマは、割り当ての表（taio/yomi-kisai/wariate.tsv）の youho の行の分野のテーマ（2026-12-13 は
              ①の hoiku だけ。依頼者の決定）
  senryaku2   本編のうち、総合戦略の取り組み（torikumi の programs のブロック）の出典のページ。テーマは、そのブロックの取り組みの
              分野（taio/kensho-bunya.tsv）のテーマ
段落：sogo6 と toshimaster は、もとの資料から取り出した文字が無いので、ページの画像から2人の読み手が書き写した字の一致した行
（tools/kakiutsushi.py の danraku。taio/yomi-kakiutsushi/。SCHEMA.md 3.1・7.13。依頼者の決定 2026-12-12）を段落にする。
ほかは data/text_raw のページを tools/kisai.py の danraku で分ける。
束：テーマと計画の組ごとに、ページの順に、字の数 60,000 字まで、ページ 100 までで分ける（2026-11-28 の束の大きさに合わせた）。
束の番号は、taio/yomi-kisai/taba-<分野>.json の使った番号のうち、いまの準備の表の束を除いたものの次から振る（取り込んだあとも
番号が変わらないようにするため。2026-12-13）。
"""
import argparse
import csv
import io
import json
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import inputs  # noqa: E402
import jiko  # noqa: E402
import kakiutsushi  # noqa: E402
import kisai as ks  # noqa: E402

JUNBI_DIR = os.path.join(inputs.ROOT, "taio", "yomi-kisai", "junbi")
PATH = os.path.join(JUNBI_DIR, "junbi.tsv")
COLS = ["keikaku", "shiryo", "theme", "taba", "moto", "danraku", "ji", "sha256", "riyu"]
KEIKAKU = ("sogo6", "toshimaster", "youho", "senryaku2")      # 読む順（取りまとめ役の決定 2026-12-12）
KAKI, RAW = ks.KAKI, "text_raw"
JI_MAX, PAGE_MAX = 60000, 100
SOGO_BUNYA_FILES = ("honpen-03", "honpen-04", "honpen-05")
SOGO_B33 = (("honpen-02", 16), ("honpen-06", 2))              # SCHEMA.md 7.13 の、行政運営にかかわる字のあるページ
RE_SRC = re.compile(r"(\S+) p\.([0-9]+)(?:-([0-9]+))?")
YOUHO_SHIN, YOUHO_KYU = "honpen", "honpen-202503"


class JunbiError(Exception):
    pass


def pages_of(text):
    """ファイルの字 → ページの字の並び（改ページで区切る。最後の空のページは除く）。"""
    ps = text.split("\f")
    if ps and not ps[-1].strip():
        ps = ps[:-1]
    return ps


def files_of(inp, pid):
    """計画の資料の台帳（sources_index.tsv）の、その計画の PDF のファイルの名前（拡張子を除く）の並び（台帳の順）。"""
    return [r["file"][:-4] for r in inp.sources_index() if r["id"] == pid and r["file"].endswith(".pdf")]


def text_of(inp, pid, name, moto):
    t = inp.pt_text(pid, name, moto)
    if t is None:
        raise JunbiError(f"{pid}/{name} の {moto} が入力に無い")
    return pages_of(t)


def sogo_pages(plan):
    """sogo6.json → (ファイル, ページ) → 分野の番号。programs のブロックのうち分野が1つのものの source の範囲と、その前の
    ページ（前の分野の source の終わりの次から。ファイルの最初の分野は source の始めの1つ前から）を、その分野とする。"""
    out = {}
    for f in SOGO_BUNYA_FILES:
        srcs = []
        for t in plan["tabs"]:
            for b in t["blocks"]:
                m = RE_SRC.fullmatch(b.get("source") or "")
                if b.get("type") != "programs" or not m or m.group(1) != f or len(b["groups"]) != 1:
                    continue
                srcs.append((int(m.group(2)), int(m.group(3) or m.group(2)), b["groups"][0]["no"]))
        prev = None
        for a, z, no in sorted(srcs):
            for p in range(a - 1 if prev is None else prev + 1, z + 1):
                if (f, p) in out:
                    raise JunbiError(f"sogo6 {f} の {p} ページが2つの分野に当たる")
                out[(f, p)] = no
            prev = z
    return out


def kaki_pages(pid, f):
    """書き写しのあるページの数（そのファイルの、読み手 a と b の両方の書き写しがある最後のページ。無ければ 0。概要版は書き写して
    いない）。"""
    ps = [k[2] for k, y in kakiutsushi._files().items() if k[0] == pid and k[1] == f and set(y) == set(kakiutsushi.YOMITE)]
    return max(ps) if ps else 0


def paras_of(inp, kk, f, p, moto):
    """ページの段落の字の並び（tools/kisai.py の page_danraku と同じ作り方）。"""
    if moto == KAKI:
        ps = kakiutsushi.danraku(kk, f, p)
        if ps is None:
            raise JunbiError(f"{kk}/{f} の {p} ページの書き写しが無い")
        return ps
    return ks.danraku(text_of(inp, kk, f, moto)[p - 1])


def kanren_bunya(inp, pid):
    """sogo6 のメタデータの sogo で、相手の id が pid の分野の番号の並び（総合計画の並びの順。重ねない）。"""
    m = inp.metas().get(ks.SOGO6) or {}
    return list(dict.fromkeys(it["bunya_no"] for it in m.get("sogo") or [] if it["aite"].get("id") == pid))


def kensho_bunya(path=None):
    """taio/kensho-bunya.tsv → 取り組みの key（e001 など）→ 分野の番号の並び（表の順）。"""
    path = path or os.path.join(inputs.ROOT, "taio", "kensho-bunya.tsv")
    with open(path, encoding="utf-8") as f:
        rows = inputs.read_tsv(f.read(), os.path.relpath(path, inputs.ROOT))
    out = {}
    for r in rows:
        k = r["torikumi"].rsplit("/", 1)[-1]
        if r["bunya"] not in out.setdefault(k, []):
            out[k].append(r["bunya"])
    return out


def senryaku_pages(inp, kb):
    """senryaku2.json の torikumi の programs のブロック → (ファイル, PDF のページ) → 分野の番号の並び。"""
    plan = inp.plan("senryaku2")
    out = {}
    for t in plan["tabs"]:
        if t["id"] != "torikumi":
            continue
        for b in t["blocks"]:
            if b.get("type") != "programs":
                continue
            m = RE_SRC.fullmatch(b.get("source") or "")
            if not m:
                raise JunbiError(f"senryaku2 の取り組みのブロックの source の形が違う（{b.get('source')}）")
            keys = [i["key"] for g in b["groups"] for sg in g.get("subgroups", []) for i in sg.get("items", [])]
            keys += [i["key"] for g in b["groups"] for i in g.get("items", [])]
            nos = list(dict.fromkeys(no for k in keys for no in kb.get(k, [])))
            for p in sorted(ks.pdf_pages(plan, m.group(1), b["source"])):
                xs = out.setdefault((m.group(1), p), [])
                xs += [no for no in nos if no not in xs]
    return out


def no_theme(no):
    return ks.theme_of_bunya(f"{ord(no) - 0x2460 + 1:02d}" if no <= "⑳" else f"{ord(no) - 0x3251 + 21:02d}")


def pages(inp):
    """読むページの並び。ページごとに dict(keikaku, file, page, moto, themes=[(テーマ, 理由)])。KEIKAKU の順、ファイルの台帳の順、
    ページの順。"""
    out = []
    # sogo6
    sp = sogo_pages(inp.plan(ks.SOGO6))
    for f in files_of(inp, ks.SOGO6):
        for p in range(1, kaki_pages(ks.SOGO6, f) + 1):
            if (f, p) in sp:
                no = sp[(f, p)]
                out.append(dict(keikaku=ks.SOGO6, file=f, page=p, moto=KAKI,
                                themes=[(no_theme(no), f"総合計画の分野{no}のページ")]))
            elif (f, p) in SOGO_B33:
                out.append(dict(keikaku=ks.SOGO6, file=f, page=p, moto=KAKI,
                                themes=[("b33", "行政運営にかかわる字のあるページ（SCHEMA.md 7.13）")]))
    # toshimaster
    nos = kanren_bunya(inp, "toshimaster")
    if not nos:
        raise JunbiError("sogo6 のメタデータの sogo に、相手の id が toshimaster の項目が無い")
    for f in files_of(inp, "toshimaster"):
        if not f.startswith("honpen"):
            continue
        n = kaki_pages("toshimaster", f)
        if not n:
            raise JunbiError(f"toshimaster/{f} の書き写しが無い（taio/yomi-kakiutsushi/）")
        for p in range(1, n + 1):
            out.append(dict(keikaku="toshimaster", file=f, page=p, moto=KAKI,
                            themes=[(no_theme(no), f"総合計画の分野{no}の関連する個別計画") for no in nos]))
    # youho（テーマは割り当ての表の youho の行。依頼者の決定 2026-12-13）
    yno = [r["bunya"] for r in ks.read_wariate() if r["plan"] == "youho"]
    if not yno:
        raise JunbiError("割り当ての表（taio/yomi-kisai/wariate.tsv）に youho の行が無い")
    shin = text_of(inp, "youho", YOUHO_SHIN, RAW)
    keys = {page_key(x) for x in shin}
    for f, ps in ((YOUHO_SHIN, shin), (YOUHO_KYU, text_of(inp, "youho", YOUHO_KYU, RAW))):
        for p, t in enumerate(ps, 1):
            if f == YOUHO_KYU and page_key(t) in keys:
                continue
            if not t.strip():
                continue
            out.append(dict(keikaku="youho", file=f, page=p, moto=RAW,
                            themes=[(no_theme(no), f"割り当ての表の youho の行（分野{no}。依頼者の決定 2026-12-13）" if f == YOUHO_SHIN
                                     else f"令和7年3月策定の版で、本文が新しい版のどのページとも同じでないページ（割り当ての表の youho の行。"
                                     f"分野{no}）") for no in yno]))
    # senryaku2
    sk = senryaku_pages(inp, kensho_bunya())
    for (f, p), nos in sorted(sk.items(), key=lambda x: (x[0][0], x[0][1])):
        out.append(dict(keikaku="senryaku2", file=f, page=p, moto=RAW,
                        themes=[(no_theme(no), f"取り組みの分野{no}（taio/kensho-bunya.tsv）") for no in nos]))
    return out


def ks_nz(t):
    return re.sub(r"\s", "", t)


def page_key(t):
    """ページの本文を比較する字：行ごとに NFKC にして空白を除き、数字だけの行（印刷のページ番号）を除いてつなぐ。"""
    ls = [unicodedata.normalize("NFKC", l).strip() for l in t.split("\n")]
    return "".join(re.sub(r"\s", "", l) for l in ls if l and not re.fullmatch(r"[0-9]+", l))


def taba_used(nozoku=None):
    """taio/yomi-kisai/taba-<分野>.json → 分野の2桁 → 使った束の番号の最大。nozoku（束の名前の集まり）の束は数えない。省くと、
    いまの準備の表（junbi.tsv）の束を除く（取り込んだ束で番号がずれないようにする。SCHEMA.md 7.13。2026-12-13）。"""
    if nozoku is None:
        nozoku = {r["taba"] for r in read()} if os.path.exists(PATH) else set()
    out = {}
    for t in ks.read_taba():
        if t["keikaku"] and t["ki"] not in nozoku:
            b, n = t["ki"].split("-")
            out[b] = max(out.get(b, -1), int(n))
    return out


def theme_bunya2(theme):
    no = ks.bunya_of_theme(theme)
    return f"{ord(no) - 0x2460 + 1:02d}" if no <= "⑳" else f"{ord(no) - 0x3251 + 21:02d}"


def make_rows(inp):
    """準備の表の行（KEIKAKU の順、テーマの順〔分野の番号の順〕、ページの順）と、束ごとのページの並び。"""
    ps = pages(inp)
    used = taba_used()
    rows = []
    for kk in KEIKAKU:
        themes = sorted({th for p in ps if p["keikaku"] == kk for th, _ in p["themes"]}, key=theme_bunya2)
        for th in themes:
            b2 = theme_bunya2(th)
            cur, ji, n = [], 0, None
            for p in ps:
                if p["keikaku"] != kk:
                    continue
                riyu = next((r for t, r in p["themes"] if t == th), None)
                if riyu is None:
                    continue
                paras = paras_of(inp, kk, p["file"], p["page"], p["moto"])
                j = sum(len(x) for x in paras)
                if n is None or len(cur) >= PAGE_MAX or (cur and ji + j > JI_MAX):
                    used[b2] = used.get(b2, -1) + 1
                    n, cur, ji = used[b2], [], 0
                cur.append(p)
                ji += j
                rows.append(dict(keikaku=kk, shiryo=f"pt:{kk}/{p['file']}/{p['page']}", theme=th, taba=f"{b2}-{n}",
                                 moto=p["moto"], danraku=str(len(paras)), ji=str(j), sha256=ks.sha(paras), riyu=riyu))
    return rows


def dumps(rows):
    buf = io.StringIO()
    w = csv.writer(buf, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, escapechar=None)
    w.writerow(COLS)
    for r in rows:
        w.writerow([r[c] for c in COLS])
    return buf.getvalue()


def read(path=PATH):
    with open(path, encoding="utf-8") as f:
        return inputs.read_tsv(f.read(), os.path.relpath(path, inputs.ROOT), COLS)


def ronten_ichiran(jiko_rows, theme, kihon_names):
    """テーマの論点の一覧の字（読み手に渡す）。分野のテーマは、基本施策ごとの見出しの下に、基本施策そのものの論点を先に並べる。"""
    rows = jiko.of_theme(jiko_rows, theme)
    L = [f"# 論点の一覧（テーマ {theme}。{len(rows)}）", ""]
    if jiko.is_bunya(theme):
        no = ks.bunya_of_theme(theme)
        ks_ = sorted({k for r in rows for k in jiko.kihon_of(r) if k.startswith(no)}, key=lambda k: kihon_names and
                     list(kihon_names).index(k) if k in kihon_names else 999)
        done = set()
        for k in ks_:
            L.append(f"## {k} {kihon_names.get(k, '')}")
            xs = [r for r in rows if k in jiko.kihon_of(r) and r["id"] not in done]
            xs.sort(key=lambda r: r["name"] != kihon_names.get(k))
            L += [f"- {r['name']}" for r in xs]
            done |= {r["id"] for r in xs}
            L.append("")
        rest = [r for r in rows if r["id"] not in done]
        if rest:
            L.append("## そのほか")
            L += [f"- {r['name']}" for r in rest]
    else:
        L += [f"- {r['name']}" for r in rows]
    return "\n".join(L).rstrip() + "\n"


def erabu(rows, taba):
    """準備の表の行のうち、束の名前の並び taba（None なら全部）の行。準備の表に無い束があれば JunbiError。"""
    if taba is None:
        return rows
    have = {r["taba"] for r in rows}
    nai = [t for t in taba if t not in have]
    if nai:
        raise JunbiError(f"準備の表に無い束（{'、'.join(nai)}）")
    return [r for r in rows if r["taba"] in set(taba)]


def taba_kiroku(inp, rs):
    """束の準備の表の行 → 束の記録（taio/yomi-kisai/taba-<分野>.json の束の番号の位置に置くページの並び）。"""
    fn = f"honbun-{rs[0]['taba']}.txt"
    return [dict(shiryo=r["shiryo"], danraku=int(r["danraku"]), sha256=r["sha256"], ji=int(r["ji"]),
                 hyo=len(ks.shihyo_of(inp, r["shiryo"])), file=fn, **({"moto": KAKI} if r["moto"] == KAKI else {}))
            for r in rs]


def zairyo(inp, rows, out):
    """読み手に渡す材料を out に書く。束ごとの本文 honbun-<束>.txt、テーマごとの論点の一覧 ronten-<テーマ>.txt、
    分野ごとの束の記録 taba-<分野>.json（taio/yomi-kisai/taba-<分野>.json に足す形。足すのは読み取りのあと。--torikomi）。"""
    os.makedirs(out, exist_ok=True)
    jrows = jiko.read()
    kn = jiko.kihon_names_of(inp)
    by = {}
    for r in rows:
        by.setdefault(r["taba"], []).append(r)
    taba = {}
    for tb, rs in by.items():
        fn = f"honbun-{tb}.txt"
        L = [f"# 束 {tb}（テーマ {rs[0]['theme']}。計画 {rs[0]['keikaku']}。ページ {len(rs)}）", ""]
        for r in rs:
            _, kk, f, p = re.match(r"pt:([^/]+)/([^/]+)/([0-9]+)", r["shiryo"]).group(0, 1, 2, 3)
            paras = paras_of(inp, kk, f, int(p), r["moto"])
            if ks.sha(paras) != r["sha256"]:
                raise JunbiError(f"{r['shiryo']} の段落が、準備の表と違う")
            if r["moto"] == KAKI:
                moto = "ページの画像から2人が書き写した字の、一致した行（行の頭の【】は、読み手が付けた部分の種類）"
                kinds = [x["kind"] for x in kakiutsushi.paragraphs(kk, f, int(p))]
                L.append(f"## {r['shiryo']}（段落 {r['danraku']}。段落の字のもと：{moto}）")
                L += [f"[{i}]【{k}】{x}" for i, (k, x) in enumerate(zip(kinds, paras), 1)]
            else:
                L.append(f"## {r['shiryo']}（段落 {r['danraku']}。段落の字のもと：もとの資料から取り出した文字）")
                L += [f"[{i}] {x}" for i, x in enumerate(paras, 1)]
            L.append("")
        with open(os.path.join(out, fn), "w", encoding="utf-8") as f:
            f.write("\n".join(L))
        b2, n = tb.split("-")
        taba.setdefault(b2, {})[int(n)] = taba_kiroku(inp, rs)
    for b2, xs in taba.items():
        with open(os.path.join(out, f"taba-{b2}.json"), "w", encoding="utf-8") as f:
            json.dump([xs.get(i) for i in range(max(xs) + 1)], f, ensure_ascii=False, indent=1)
    for th in sorted({r["theme"] for r in rows}):
        with open(os.path.join(out, f"ronten-{th}.txt"), "w", encoding="utf-8") as f:
            f.write(ronten_ichiran(jrows, th, kn))
    return len(by)


def torikomi(inp, rows, src, taba=None, yomi_dir=None):
    """読み手 a と b の出力（src/<読み手>/<分野>-<束>-<読み手>.tsv）を確認して、yomi_dir（省くと taio/yomi-kisai/）に写し、
    束の記録 taba-<分野>.json の束の番号の位置に束を足す（SCHEMA.md 7.13 の「読みの材料と取り込み」）。taba を省くと、a と b の
    両方の出力がある束の全部。合わないものが1つでもあれば、何も書かずに JunbiError。→ (取り込んだ束の名前の並び,
    候補の名前のうち teigi/kisai-kouho.tsv に無いものの数)。"""
    yomi_dir = yomi_dir or ks.YOMI_DIR
    by = {}
    for r in rows:
        by.setdefault(r["taba"], []).append(r)
    ari = {}
    for y in ks.YOMITE:
        d = os.path.join(src, y)
        for fn in (sorted(os.listdir(d)) if os.path.isdir(d) else []):
            m = ks.RE_FILE.match(fn)
            if not m or m.group(3) != y:
                raise JunbiError(f"出力のファイルの名前の形が違う（{y}/{fn}）")
            ari.setdefault(f"{m.group(1)}-{m.group(2)}", set()).add(y)
    if taba is None:
        katahou = sorted(t for t, ys in ari.items() if ys != set(ks.YOMITE))
        if katahou:
            raise JunbiError(f"片方の読み手の出力しか無い束（{'、'.join(katahou)}）")
        taba = sorted(ari)
    bad, kaku, kiroku, tlist, yomi = [], {}, {}, [], []
    for tb in taba:
        if tb not in by:
            bad.append(f"束 {tb} が準備の表に無い")
            continue
        if ari.get(tb, set()) != set(ks.YOMITE):
            bad.append(f"束 {tb} の、読み手 {'・'.join(sorted(set(ks.YOMITE) - ari.get(tb, set())))} の出力が無い")
            continue
        rec = taba_kiroku(inp, by[tb])
        pages = {p["shiryo"]: p for p in rec}
        for y in ks.YOMITE:
            fn = f"{tb}-{y}.tsv"
            with open(os.path.join(src, y, fn), encoding="utf-8", newline="") as f:
                ji = f.read()
            rd = csv.DictReader(io.StringIO(ji), delimiter="\t", quoting=csv.QUOTE_NONE)
            if rd.fieldnames != ks.FILE_COLS_KEIKAKU:
                bad.append(f"{y}/{fn} の列が違う（{rd.fieldnames}）")
                continue
            for g, r in enumerate(rd, 2):
                w = f"{y}/{fn} {g} 行目"
                if None in r or any(v is None for v in r.values()):
                    bad.append(f"{w}：列の数が違う")
                    continue
                yomi.append(dict(r, yomite=y, gyo=g, theme=by[tb][0]["theme"], ki=len(tlist), file=f"{y}/{fn}"))
                if r["shiryo"] not in pages:
                    bad.append(f"{w}：shiryo が束のページに無い（{r['shiryo']}）")
                    continue
                try:
                    ns = ks.bangou(r["hani"])
                except ks.KisaiError as e:
                    bad.append(f"{w}：{e}")
                    continue
                if not ns or ns[0] < 1 or ns[-1] > pages[r["shiryo"]]["danraku"]:
                    bad.append(f"{w}：{r['shiryo']} に無い段落がある（{r['hani']}）")
            saki = os.path.join(yomi_dir, fn)
            if os.path.exists(saki):
                with open(saki, encoding="utf-8", newline="") as f:
                    if f.read() != ji:
                        bad.append(f"{os.path.relpath(saki, inputs.ROOT)} がすでにあり、字が出力と違う")
            kaku[saki] = ji
        tlist.append(dict(theme=by[tb][0]["theme"], ki=tb, pages=rec, files={}, keikaku=True))
        b2, n = tb.split("-")
        path = os.path.join(yomi_dir, f"taba-{b2}.json")
        if path not in kiroku:
            kiroku[path] = []
            if os.path.exists(path):
                with open(path, encoding="utf-8") as f:
                    kiroku[path] = json.load(f)
        xs = kiroku[path]
        xs += [None] * (int(n) + 1 - len(xs))
        if xs[int(n)] is not None and xs[int(n)] != rec:
            bad.append(f"{os.path.relpath(path, inputs.ROOT)} の束の番号 {n} の位置に、別の記録がある")
        xs[int(n)] = rec
    if not bad:                         # tools/kisai.py の読み手の行の検査（point の名前、重なり、mayoi、hyo）
        jr = jiko.read()
        names = {t["theme"]: {r["name"] for r in jiko.of_theme(jr, t["theme"])} for t in tlist}
        bad += ks.check_yomi(yomi, tlist, names)
    if bad:
        raise JunbiError(f"取り込めない（{len(bad)} 件）\n" + "\n".join("  - " + b for b in bad[:200]))
    for saki, ji in kaku.items():
        with open(saki, "w", encoding="utf-8", newline="") as f:
            f.write(ji)
    for path, xs in kiroku.items():
        with open(path, "w", encoding="utf-8") as f:
            json.dump(xs, f, ensure_ascii=False, indent=1)
    have = {(r["theme"], r["namae"]) for r in ks.read_kouho()}
    nai = {(r["theme"], r["kouho"].strip()) for r in yomi if r["kouho"].strip()} - have
    return list(taba), len(nai)


def mitsumori(rows, jiko_rows):
    """計画ごと、テーマごとの数の行。"""
    L = ["計画\tテーマ\tページ\t段落\t字\t束\t候補の論点"]
    for kk in KEIKAKU:
        rs = [r for r in rows if r["keikaku"] == kk]
        for th in dict.fromkeys(r["theme"] for r in rs):
            x = [r for r in rs if r["theme"] == th]
            L.append(f"{kk}\t{th}\t{len(x)}\t{sum(int(r['danraku']) for r in x)}\t{sum(int(r['ji']) for r in x)}\t"
                     f"{len({r['taba'] for r in x})}\t{len(jiko.of_theme(jiko_rows, th))}")
        L.append(f"{kk}\t計\t{len({r['shiryo'] for r in rs})}（重ねない）\t{sum(int(r['danraku']) for r in rs)}\t"
                 f"{sum(int(r['ji']) for r in rs)}\t{len({r['taba'] for r in rs})}\t"
                 f"{len({j['id'] for th in {r['theme'] for r in rs} for j in jiko.of_theme(jiko_rows, th)})}（重ねない）")
    return "\n".join(L)


RE_KINGAKU = re.compile(r"^[○〇\s]*[0-9,]*$")
MIDASHI = ("事業の概要", "実施計画年度", "めざす姿単位")


def jisshi_hikaku(inp):
    """実施計画の本編のページの段落を分ける → (数の dict, 分けた段落の並び [(ページ, 種類, 字)])。種類は、
    事業（実施計画の事業の名前を含む段落）、事業の続き（同じページで、事業の段落か事業の続きのすぐ後の、見出しの字の無い段落。
    事業の説明の2つめの文）、年度と事業費（○と数だけ）、見出し（「事業の概要」「実施計画年度」「めざす姿単位」を含む段落。政策と分野の名前と
    めざす姿、表の見出し）、そのほか（表紙と裏表紙）。"""
    plan = inp.plan("jisshi")
    items = [i for t in plan["tabs"] for b in t["blocks"] if b.get("type") == "programs"
             for g in b["groups"] for sg in g.get("subgroups", []) for i in sg.get("items", [])]
    items += [i for t in plan["tabs"] for b in t["blocks"] if b.get("type") == "programs"
              for g in b["groups"] for i in g.get("items", [])]
    nzn = [ks_nz(i["name"]) for i in items if i.get("name")]
    ps = text_of(inp, "jisshi", "honpen", RAW)
    n = dict(pages=len(ps), danraku=0, jigyo_kazu=len(items))
    out, prev = [], None
    for p, t in enumerate(ps, 1):
        prev = None
        for x in ks.danraku(t):
            y = ks_nz(x)
            if any(nm in y for nm in nzn):
                k = "事業"
            elif RE_KINGAKU.match(x.strip()):
                k = "年度と事業費"
            elif any(m in y for m in MIDASHI):
                k = "見出し"
            elif prev in ("事業", "事業の続き"):
                k = "事業の続き"
            else:
                k = "そのほか"
            if k != "年度と事業費":
                prev = k
            n["danraku"] += 1
            n[k] = n.get(k, 0) + 1
            n[k + "の字"] = n.get(k + "の字", 0) + len(y)
            out.append((p, k, x))
    return n, out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--kensa", action="store_true")
    g.add_argument("--zairyo")
    g.add_argument("--mitsumori", action="store_true")
    g.add_argument("--jisshi", action="store_true")
    g.add_argument("--torikomi")
    ap.add_argument("--taba", help="束の名前を「,」でつなぐ（--zairyo と --torikomi で使う）")
    a = ap.parse_args(argv)
    sel = [t for t in a.taba.split(",") if t] if a.taba else None
    try:
        inp = inputs.Inputs()
        if a.jisshi:
            n, xs = jisshi_hikaku(inp)
            print(json.dumps(n, ensure_ascii=False))
            for p, k, x in xs:
                if k in ("見出し", "そのほか", "事業の続き"):
                    print(f"{p}\t{k}\t{x[:150]}")
            return 0
        rows = make_rows(inp)
    except (inputs.InputError, JunbiError, ks.KisaiError) as e:
        print(f"止めた：{e}", file=sys.stderr)
        return 1
    if a.kensa:
        if not os.path.exists(PATH):
            print(f"止めた：{os.path.relpath(PATH, inputs.ROOT)} が無い", file=sys.stderr)
            return 1
        old = read()
        new = inputs.read_tsv(dumps(rows), "作り直した行", COLS)
        if old != new:
            bad = [f"{i}: {o} → {n_}" for i, (o, n_) in enumerate(zip(old, new), 2) if o != n_][:20]
            print(f"止めた：準備の表が、作り直した行と違う（前 {len(old)} 行、作り直し {len(new)} 行）", file=sys.stderr)
            print("\n".join("  - " + b for b in bad), file=sys.stderr)
            return 1
        print(f"準備の表：作り直した行と同じ（{len(rows)} 行、束 {len({r['taba'] for r in rows})}）")
        return 0
    if a.torikomi:
        try:
            xs, nai = torikomi(inp, rows, a.torikomi, sel)
        except (JunbiError, OSError, UnicodeDecodeError) as e:
            print(f"止めた：{e}", file=sys.stderr)
            return 1
        print(f"取り込んだ：束 {len(xs)}（{'、'.join(xs)}）。候補の名前のうち teigi/kisai-kouho.tsv に無いもの {nai}"
              "（taio/kisai.tsv を作る前に、扱いを決める）")
        return 0
    if a.zairyo:
        try:
            n = zairyo(inp, erabu(rows, sel), a.zairyo)
        except JunbiError as e:
            print(f"止めた：{e}", file=sys.stderr)
            return 1
        print(f"材料を書いた：{a.zairyo}（束 {n}）")
        return 0
    if a.mitsumori:
        print(mitsumori(rows, jiko.read()))
        return 0
    os.makedirs(JUNBI_DIR, exist_ok=True)
    with open(PATH, "w", encoding="utf-8") as f:
        f.write(dumps(rows))
    print(f"書いた：{os.path.relpath(PATH, inputs.ROOT)}（{len(rows)} 行、束 {len({r['taba'] for r in rows})}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
