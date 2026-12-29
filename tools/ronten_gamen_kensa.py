"""新しい版の論点ノートの画面（tools/ronten_gamen.py が build/gamen-ronten/ に作ったもの）の検査と、画像の撮影
（docs/design.md 6節の「新しい版の論点ノートの画面の検査」。2026-12-30）。

使い方：python3 -B tools/ronten_gamen.py --kensa（tools/kensa.py に入っている）。1つでも通らなければ、数と該当を示して終了コード 1。
  1. 言葉：ページを作るツールの中に、docs/design.md 3節の言葉が書かれていない。新しい版の画面の言葉の表の行を、どれもツールが引いていて、
     データの側の値が、12の表と入力にある
  2. ページ：ページを持つ論点の全部にページがある。34の分野の一覧があり、分野の一覧とトップページから、全部のページへ移れる
  3. 引用（全部のページ）：画面に出した引用の字が、表の引用の列の字と1字も違わない。指摘（表に引用の列が無く、入力から引く）は、
     表のもと（taio/yomi-ronten/page/）の引用の字と比較する
  4. 行（全部のページ）：表の行が、欄ごとに全部出ている（名前を引けないので出さない行と、同じ中身なので1つにした計画の記述を除く）。
     名前を引けない行が HIKENAI_MAX を超えない
  5. 画面の文（全部のページ）：2節の「使わない」言葉が無い。表と入力から出した字（data-d の印）と引用は除く。「中の論点」「ページの論点」は、
     引用のほかの、どの字にも無い
  6. 枠（全部のページ）：検索エンジンの設定と、上の帯の下の1行がある。外から読み込むものが無い。id が重ならず、リンクの先がある
  7. ブラウザ（形の違うページ）：横のはみ出し、14px より小さい字、スクリプトの誤り、外への通信が無い
表と入力から出した字の中の「使わない」言葉は、数を出すだけで、止めない（画面の都合で、データの字を直さないため）。
"""
import collections
import glob
import json
import os
import re
import sys
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_note as bn  # noqa: E402
import build_suji as bs  # noqa: E402
import gamen  # noqa: E402
import ronten_gamen as rg  # noqa: E402
import ronten_hyo as rh  # noqa: E402

TOOL = os.path.join(HERE, "ronten_gamen.py")
HIKENAI_MAX = 50
HABA = (320, 390, 768, 1280)
CHIISAI = 14
KARA = {"br", "meta", "link", "img", "input", "path", "circle"}      # 終わりのタグの無い要素
# データの側の名前 → その値がある、表の列（docs/design.md 3節の新しい版の画面の言葉の表）
DATA_RETSU = {
    "状態": [("teigi/ronten", "name_jotai"), ("teigi/ronten-page", "setsumei_jotai"), ("taio/ronten-keika", "yoyaku_jotai"), ("taio/ronten-yoin", "yoin_jotai"),
           ("taio/ronten-korekara", "nani_jotai"), ("taio/ronten-korekara", "sonogo_jotai"), ("taio/ronten-kisai", "naiyo_jotai"),
           ("taio/ronten-suji", "yomi"), ("taio/ronten-shiteki", "yomi")],
    "経過の種類": [("taio/ronten-keika", "shu")],
    "経過の印": [("taio/ronten-keika", "shirushi")],
    "討論の賛否": [("taio/ronten-keika", "sanpi")],
    "引用の字の種類": [("taio/ronten-keika", "inyo_shu"), ("taio/ronten-kisai", "inyo_shu")],
    "これからの区分": [("taio/ronten-korekara", "kubun")],
    "もとの資料との関係": [("taio/ronten-suji", "genten_kankei")],
}


class Yomu(HTMLParser):
    """ページの HTML → 引用（q：data-q → 字）、画面の文（bun）、表と入力から出した字（data）、id、リンクの先、読み込むもの。"""

    def __init__(self, h):
        super().__init__(convert_charrefs=True)
        self.q, self.bun, self.data, self.ids, self.href, self.yomikomi = {}, [], [], [], [], []
        self.st, self.robots, self.mihon = [], 0, ""
        self.feed(h)
        self.close()
        if self.st:
            raise ValueError(f"閉じていないタグ：{self.st[-1][0]}")

    def handle_starttag(self, t, a):
        a = dict(a)
        for k in ("src", "srcset", "data", "poster"):
            if a.get(k):
                self.yomikomi.append(a[k])
        if t == "link":
            self.yomikomi.append(a.get("href", ""))
        if t == "meta" and a.get("name") == "robots" and a.get("content") == "noindex":
            self.robots += 1
        if a.get("aria-label"):
            self.bun.append(a["aria-label"])
        if a.get("id"):
            self.ids.append(a["id"])
        if t == "a":
            self.href.append(a.get("href", ""))
        if t in KARA:
            return
        self.st.append((t, a.get("data-q"), "data-d" in a or t == "title", a.get("class", "")))

    def handle_endtag(self, t):
        if t in KARA:
            return
        if not self.st or self.st[-1][0] != t:
            raise ValueError(f"タグの組が合わない：{t}")
        self.st.pop()

    def handle_data(self, d):
        if any(x[0] in ("script", "style") for x in self.st):
            return
        q = next((x[1] for x in reversed(self.st) if x[1]), None)
        if q:
            self.q[q] = self.q.get(q, "") + d
        elif any(x[2] for x in self.st):
            self.data.append(d)
        elif d.strip():
            self.bun.append(d)
            if any(x[3] == "rg-mihon" for x in self.st):
                self.mihon += d


def tsukawanai(t, ng, ok):
    """字の中の、2節の「使わない」言葉 → [(言葉, 前後の字)]。右の列の言葉などの一部として出るものは除く（tools/build_note.py と同じ決まり）。"""
    out = []
    for w, where in ng:
        if where != "文" or w not in t:
            continue
        oi = [(m.start(), m.end()) for o in ok if w in o and o != w for m in re.finditer(re.escape(o), t)]
        out += [(w, t[max(0, m.start() - 12):m.end() + 12].replace("\n", "／")) for m in re.finditer(re.escape(w), t)
                if not any(a <= m.start() and m.end() <= z for a, z in oi)]
    return out


def kotoba_kensa(K, src):
    """ページを作るツールの文 src と、docs/design.md 3節の表が合うか。→ 問題の並び"""
    moji = bs.gamen_moji(src)
    gyo = set(moji.split("\n"))
    out = [f"新しい版の画面の言葉の行「{k}」を、ツールが引いていない" for k in K.rg if k not in gyo and k not in {i for v in K.data.values() for i in v.values()}]
    out += [f"データの側「{na}」を、ツールが引いていない" for na in K.data if na not in gyo]
    out += [f"ツールが引く ID「{k}」が、新しい版の画面の言葉の表に無い" for k in sorted(gyo) if re.fullmatch(r"rg-[a-z0-9-]+", k) and k in src
            and re.search(r'(?:\bb|\bB|gyo)\(\s*"' + re.escape(k) + '"', src) and k not in K.rg]
    atta = collections.Counter(K.rg.values())
    kyu = set(K.design.h2.values()) | {v[0] for v in K.design.h1.values()}
    onaji = {k for v in K.data.values() for k in v.values()}
    out += [f"新しい版の画面の言葉の行「{k}」は、上の表の行と同じ言葉" for k, t in K.rg.items() if t in kyu and k not in onaji]
    out += [f"新しい版の画面の言葉の「{t}」が2行にある" for t, n in atta.items() if n > 1 and any(K.rg[k] == t for k in K.rg if k not in onaji)]
    kotoba = set()
    for t in list(K.rg.values()) + list(K.design.h2.values()) + [v[0] for v in K.design.h1.values()]:
        if not bs.RE_DASANAI.fullmatch(t):
            kotoba |= {w for x in bs._fragments(t) for w in x.split("｜")}
    nokori = moji
    for k in sorted([*K.design.h1, *K.data], key=len, reverse=True):       # 行を引くための、データの側の名前は除く
        nokori = nokori.replace(k, "")
    return out + [f"ツールの中に、表の字「{w}」が書かれている" for w in sorted(kotoba) if len(w) >= bs.NAGASA and w in nokori]


def data_kensa(K, hyo):
    """データの側の値が、表にあり、表の値の全部に行があるか。→ 問題の並び"""
    out = []
    for na, retsu in DATA_RETSU.items():
        aru = {y for t, c in retsu for x in hyo[t] for y in (x[c].split(";") if c == "shirushi" else [x[c]])}
        kaku = set(K.data[na])
        nozoku = {"引用の字の種類": {"", "moji"}, "経過の種類": set(rh.SHITSUMON), "これからの区分": set()}.get(na, {""})
        out += [f"データの側「{na}」：表にある値「{v}」の行が無い" for v in sorted(aru - kaku - nozoku)]
        out += [f"データの側「{na}」：行の値「{v}」が表に無い" for v in sorted(kaku - aru)]
    return out


def shiteki_moto():
    """表のもと（taio/yomi-ronten/page/）の、指摘の引用の字：指摘の表の moto → 字の集まり（決算審査意見書の1つの項目は、
    項目の全部の字と、その一部だけの字の、2つ以上が書かれていることがある）。"""
    out = collections.defaultdict(set)

    def aruku(o):
        if isinstance(o, dict):
            if o.get("shiteki_moto") and o.get("inyo"):
                out[o["shiteki_moto"]].add(o["inyo"])
            for v in o.values():
                aruku(v)
        elif isinstance(o, list):
            for v in o:
                aruku(v)
    for p in glob.glob(os.path.join(rh.REPO, rh.YOMI, "page", "*.json")):
        with open(p, encoding="utf-8") as f:
            aruku(json.load(f))
    return out


def inyo_hoshii(hyo, nozoku):
    """表の引用の列 → (ページ → {data-q: 字の集まり（どれかと同じならよい）}, 同じ中身なので1つにした計画の記述の data-q)。nozoku は、出さない行。"""
    out, kasanari, atta = collections.defaultdict(dict), set(), set()
    moto = shiteki_moto()
    for t in ("keika", "suji", "kisai", "shiteki"):
        for n, x in enumerate(hyo[f"taio/ronten-{t}"], 1):
            q = f"{t}:{n}"
            if (t, n) in nozoku or not x["ronten"]:
                continue
            if t == "kisai":
                k = tuple(x[c] for c in ("ronten", "moto", "inyo", "naiyo", "naka"))
                if k in atta:
                    kasanari.add(q)
                    continue
                atta.add(k)
            ji = moto.get(x["moto"], {"（表のもとに無い）"}) if t == "shiteki" else {x["inyo"].replace("\\n", "\n")} - {""}
            if ji:
                out[x["ronten"]][q] = ji
    return out, kasanari


def erabu(hyo, out):
    """ブラウザで開く、形の違うページ → [(形, ファイル)]。"""
    n = {t: collections.Counter(x["ronten"] for x in hyo[f"taio/ronten-{t}"]) for t in ("keika", "suji", "shiteki", "kisai")}
    naka = collections.Counter(x["ue"] for x in hyo["teigi/ronten-naka"])
    page = [x["id"] for x in hyo["teigi/ronten-page"]]
    nashi = [i for i in page if not naka[i]]
    kadai = [x["id"] for x in hyo["teigi/ronten-page"] if x["shu"] == "kadai-hoshin"]
    ookii = max(page, key=lambda i: os.path.getsize(os.path.join(out, f"{i}.html")))
    bunya = max(glob.glob(os.path.join(out, "bunya-[0-9]*.html")), key=os.path.getsize)
    e = [("論点が多いページ", max(page, key=lambda i: naka[i])), ("論点が無いページ", max(nashi, key=lambda i: n["keika"][i])),
         ("指摘だけが多いページ", max(nashi, key=lambda i: n["shiteki"][i] - n["keika"][i])), ("課題・方針のページ", max(kadai, key=lambda i: n["keika"][i])),
         ("数値の多いページ", max(page, key=lambda i: n["suji"][i])), ("計画の記述の多いページ", max(page, key=lambda i: n["kisai"][i])),
         ("いちばん大きいページ", ookii)]
    return [(a, f"{i}.html") for a, i in e] + [("分野の一覧", os.path.basename(bunya)), ("置く先の無いものの一覧", rg.NASHI), ("トップページ", rg.INDEX)]


SHIRABE = """()=>{document.querySelectorAll('details').forEach(d=>d.open=true);const w=document.documentElement.clientWidth,o=[],s=[];
document.querySelectorAll('body *').forEach(e=>{const r=e.getBoundingClientRect();if(!r.width||e.closest('.ln-sr'))return;
if(r.right>w+1&&!(e.parentElement&&e.parentElement.closest('.ln-hyo-w')))o.push(e.tagName+'.'+e.className+' '+Math.round(r.right));
if([...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim())&&parseFloat(getComputedStyle(e).fontSize)<%d)s.push(e.tagName+'.'+e.className)});
return {haba:document.documentElement.scrollWidth-w,o:[...new Set(o)].slice(0,4),s:[...new Set(s)].slice(0,4),h:document.documentElement.scrollHeight}}""" % CHIISAI


class Browser:
    """外へつながない設定で起こしたブラウザ。名前の解決を全部止め、ブラウザが自分で行う通信も止める。"""

    def __enter__(self):
        from playwright.sync_api import sync_playwright
        self.p = sync_playwright().start()
        self.br = self.p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH", "/usr/bin/google-chrome"), args=[
            "--no-sandbox", "--disable-background-networking", "--disable-component-update", "--disable-sync", "--no-first-run",
            "--host-resolver-rules=MAP * ~NOTFOUND", "--no-proxy-server"])
        return self

    def __exit__(self, *a):
        self.br.close()
        self.p.stop()

    def hiraku(self, path, w, h=844, sp=False):
        pg = self.br.new_page(viewport={"width": w, "height": h}, is_mobile=sp, has_touch=sp)
        pg.mondai = []
        pg.on("pageerror", lambda e: pg.mondai.append(f"スクリプトの誤り：{e}"))
        pg.on("request", lambda r: None if r.url.startswith("file:") else pg.mondai.append(f"外への通信：{r.url}"))
        pg.goto("file://" + os.path.abspath(path))
        return pg


def browser_kensa(out, pages):
    """→ 問題の並び。"""
    ng = []
    with Browser() as b:
        for na, f in pages:
            for w in HABA:
                pg = b.hiraku(os.path.join(out, f), w)
                x = pg.evaluate(SHIRABE)
                m = list(pg.mondai)
                if x["haba"] > 0 or x["o"]:
                    m.append(f"横のはみ出し {x['haba']}px {x['o']}")
                if x["s"]:
                    m.append(f"{CHIISAI}px より小さい字 {x['s']}")
                ng += [f"{na} {f} 幅{w}：{y}" for y in m]
                pg.close()
    return ng


def gazo(out, saki, pages):
    """PC（幅1280px）とスマホ（幅390px）で、ページ全体（zentai）と、開いた直後の画面（hajime）を撮る。長いページは、分けて撮ってつなぐ。"""
    from io import BytesIO
    from PIL import Image
    os.makedirs(saki, exist_ok=True)
    with Browser() as b:
        for n in pages:
            for na, w, h in (("pc", 1280, 800), ("sp", 390, 844)):
                pg = b.hiraku(os.path.join(out, f"{n}.html"), w, h, na == "sp")
                pg.screenshot(path=os.path.join(saki, f"{n}-{na}-hajime.png"))
                H = pg.evaluate("document.documentElement.scrollHeight")
                im = Image.new("RGB", (w, H))
                for y in range(0, H, 4000):
                    with Image.open(BytesIO(pg.screenshot(full_page=True, clip={"x": 0, "y": y, "width": w, "height": min(4000, H - y)}))) as q:
                        im.paste(q, (0, y))
                im.save(os.path.join(saki, f"{n}-{na}-zentai.png"), optimize=True)
                print(f"{n}-{na}：長さ {H:,}px")
                pg.close()
    return 0


def kensa(out=rg.OUT):
    if not os.path.exists(os.path.join(out, rg.KIROKU)):
        print(f"止めた：{out} に、作った画面が無い（先に python3 -B tools/ronten_gamen.py）")
        return 1
    ng = collections.OrderedDict()

    def miru(na, xs, bun=""):
        """検査1つの結果を出す。xs は問題の並び。"""
        ng[na] = list(xs)
        print(f"{'止まった' if ng[na] else '通った'}：{na}{'　' + bun if bun else ''}")
        for x in ng[na][:20]:
            print(f"  - {x}")
        if len(ng[na]) > 20:
            print(f"  - ほか {len(ng[na]) - 20}")

    K = rg.Kotoba()
    hyo = {f[:-4]: rh.read_tsv(f) for f in rh.COLUMNS}
    with open(TOOL, encoding="utf-8") as f:
        miru("ページを作るツールの中に、3節の言葉が書かれていない", kotoba_kensa(K, f.read()), f"新しい版の行 {len(K.rg)}")
    miru("データの側の値と、画面の言葉の表が合う", data_kensa(K, hyo))
    with open(os.path.join(out, rg.KIROKU), encoding="utf-8") as f:
        kiroku = json.load(f)
    hikenai = kiroku["hikenai"]
    miru(f"名前を引けない行が {HIKENAI_MAX} を超えない", [f"{len(hikenai)}"] if len(hikenai) > HIKENAI_MAX else [],
         f"出さなかった行 {len(hikenai)}" + "".join(f"（{t} の {n} 行目 {r} {m}）" for t, n, r, m in hikenai[:10]))
    nozoku = {(re.search(r"ronten-(\w+)\.tsv", t).group(1), n) for t, n, _, _ in hikenai}

    page = [x["id"] for x in hyo["teigi/ronten-page"]]
    files = {f for f in os.listdir(out) if f.endswith(".html")}
    bunya = [rg.bunya_file(chr(c)) for c in (*range(0x2460, 0x2474), *range(0x3251, 0x325f))]       # ①〜⑳、㉑〜㉞
    hoshii = {f"{i}.html" for i in page} | set(bunya) | {rg.INDEX}
    miru("ページを持つ論点の全部と、34の分野の一覧と、トップページがある", [f"無い：{x}" for x in sorted(hoshii - files)]
         + [f"余り：{x}" for x in sorted(files - hoshii - {rg.NASHI})], f"事業・制度のページ {len(page)}、一覧 {len(files) - len(page) - 1}")

    want, kasanari = inyo_hoshii(hyo, nozoku)
    kotoba_ng, kotoba_ok = bn.read_kotoba()
    p_inyo, p_gyo, p_bun, p_naka, p_waku, p_link = [], [], [], [], [], []
    n_inyo, data_ng, data_page = 0, collections.Counter(), set()
    n_gyo = {t: collections.Counter(x["ronten"] for n, x in enumerate(hyo[f"taio/ronten-{t}"], 1)
                                    if (t, n) not in nozoku and f"{t}:{n}" not in kasanari) for t in rg.Data.HYO}
    keika_id = collections.defaultdict(list)
    for n, x in enumerate(hyo["taio/ronten-keika"], 1):
        if ("keika", n) not in nozoku:
            keika_id[x["ronten"]].append(x["id"])
    mihon = K.B("rg-mihon")
    ids, link = {}, {}
    for f in sorted(files):
        with open(os.path.join(out, f), encoding="utf-8") as fh:
            try:
                y = Yomu(fh.read())
            except ValueError as e:
                p_waku.append(f"{f}：{e}")
                continue
        i = f[:-5]
        w = want.get(i, {})
        n_inyo += len(w)
        p_inyo += [f"{f} {k}：{'出ていない' if k not in y.q else '字が違う'}" for k in w if y.q.get(k) not in w[k]]
        p_inyo += [f"{f} {k}：表に無い引用" for k in y.q if k not in w]
        ids[f], link[f] = set(y.ids), [h for h in y.href if not h.startswith("https://")]
        if i in kiroku["page"]:
            kz = kiroku["page"][i]
            p_gyo += [f"{f} {t}：表の行 {n_gyo[t][i]}、出した行 {kz.get(t, 0)}" for t in rg.Data.HYO if n_gyo[t][i] != kz.get(t, 0)]
            p_gyo += [f"{f}：経過の行 {k} が無い" for k in keika_id.get(i, []) if k not in ids[f]]
        t = "\n".join(y.bun)
        p_bun += [f"{f}「{a}」：…{b}…" for a, b in tsukawanai(t, kotoba_ng, kotoba_ok)]
        zen = t + "\n" + "\n".join(y.data)
        p_naka += [f"{f}「{a}」" for a in ("中の論点", "ページの論点") if a in zen]
        d = tsukawanai("\n".join(y.data), kotoba_ng, kotoba_ok)
        data_ng.update(a for a, _ in d)
        data_page |= {f} if d else set()
        if y.robots != 1:
            p_waku.append(f"{f}：検索エンジンの設定が1つでない")
        if y.mihon != mihon:
            p_waku.append(f"{f}：上の帯の下の1行が無い")
        p_waku += [f"{f}：読み込むもの {x}" for x in y.yomikomi if x not in (rg.CSS_NAME, rg.JS_NAME)]
        p_waku += [f"{f}：id が重なっている {k}" for k, n in collections.Counter(y.ids).items() if n > 1]
    for f, hs in link.items():
        for h in set(hs):
            a, _, z = h.partition("#")
            if (a or f) not in ids or (z and z not in ids[a or f]):
                p_link.append(f"{f} → {h}")
    miru("引用の字が、表の引用の字と1字も違わない（全部のページ）", p_inyo, f"照合した引用 {n_inyo:,}、違い {len(p_inyo)}")
    miru("表の行が、欄ごとに全部出ている", p_gyo, f"同じ中身なので1つにした計画の記述 {len(kasanari)}")
    miru("画面の文に、2節の「使わない」言葉が無い", p_bun)
    miru("「中の論点」「ページの論点」の字が無い", p_naka)
    print(f"数（止めない）：表と入力から出した字の中の、2節の「使わない」言葉　ページ {len(data_page)}、"
          + "、".join(f"{a} {n}" for a, n in data_ng.most_common(8)))
    miru("ページの枠（検索エンジンの設定、上の帯の下の1行、読み込むもの、id）", p_waku)
    miru("リンクの先がある", p_link)
    top = {h.partition("#")[0] for h in link.get(rg.INDEX, [])}
    itaru = {h.partition("#")[0] for f in top if f.startswith("bunya-") for h in link.get(f, [])}
    miru("トップページから分野の一覧へ、分野の一覧から全部のページへ移れる",
         [f"トップページから移れない：{f}" for f in sorted(files) if f.startswith("bunya-") and f not in top]
         + [f"一覧から移れない：{i}" for i in page if f"{i}.html" not in itaru])
    with open(os.path.join(out, rg.CSS_NAME), encoding="utf-8") as f:
        c = f.read()
    miru("スタイルに、外から読み込むものが無い", re.findall(r"@import[^;]*|url\((?!['\"]?data:)[^)]*\)|https?://[^\s\"')]+", c))
    if any(ng.values()):
        print("ブラウザの検査は、上の検査が通ってから行う")
    else:
        pages = erabu(hyo, out)
        miru("ブラウザで開いて、横のはみ出し、小さい字、誤り、外への通信が無い", browser_kensa(out, pages),
             f"幅 {'・'.join(map(str, HABA))}px：" + "、".join(f"{a} {f}" for a, f in pages))
    bad = [k for k, v in ng.items() if v]
    print(f"新しい版の論点ノートの画面の検査 {len(ng)} のうち、止まったもの {len(bad)}" if bad
          else f"新しい版の論点ノートの画面の検査 {len(ng)} は全部通った（ページ {len(files)}、引用 {n_inyo:,}、違い 0）")
    return 1 if bad else 0
