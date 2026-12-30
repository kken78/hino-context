"""新しい版の論点ノートの「使い方」のページ（build/gamen-ronten/tsukaikata.html）と、その中の画面の画像（docs/design.md 4節の
「使い方のページ」。2026-12-30）。tools/ronten_gamen.py が、ほかのページを作ったあとに呼ぶ。1つだけ作り直すとき：

  python3 -B tools/ronten_gamen_tsukai.py [--out build/gamen-ronten]

文は、表 docs/ronten-gamen-tsukai.tsv（列は docs/gamen-tsukai.tsv と同じ）から読む。旧版の tools/gamen_tsukai.py との違いは、次のとおり。
  - 画像は、PC（幅 1280px）とスマホ（幅 390px）の組にする。撮影の行の名前は「<組の名前>-pc」と「<組の名前>-sp」、説明の行の gazo は組の名前で、
    番号の印は、2枚の両方に置く。sel に「,」でつないだ要素は、見えている初めのものを使う（PC とスマホで部品が違うとき）
  - 撮影の行の naiyo は、画像の代わりの文（alt）
  - 操作 susumu:<sel> は、上へ動かして sel を画面の上に残る部品の下に出す。このときは、ページの全体ではなく、画面に見えている所を撮る
  - 縮めて表示しても字が読めるように、画素の数を2倍にして撮る
  - 外へつながない設定のブラウザ（tools/ronten_gamen_kensa.py の Browser）で撮る
画像と ichi.json は build/gamen-ronten/tsukai/ に置き、コミットしない。領域や印の要素が見つからないとき、印を置く所が無いときは、止める。
"""
import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gamen  # noqa: E402
import gamen_tsukai as gt  # noqa: E402
import ronten_gamen as rg  # noqa: E402

HYO = os.path.join(rg.REPO, "docs", "ronten-gamen-tsukai.tsv")
KUMI = (("pc", 1280, 900), ("sp", 390, 844))      # 画像の組：名前の終わりの字、幅、開く画面の高さ
ATO = "ato"             # 後半（論点ノートについて）の節
BAI = 2                 # 画素の数の倍率
SHIRUSHI = 22           # 番号の印の大きさ（px。tools/ronten_gamen.css の .rg-gz .ln-tm）
KUMI_HABA = 848         # 幅 1280px のときの、組の2枚を合わせた幅（px。間を除く）
SEMAI = 254             # 幅 320px のときの、画像を表示する幅（px）
E = gamen.E


class Hyo:
    """docs/ronten-gamen-tsukai.tsv を読む。hajime（はじめの文）、setsu（節 → 題）、gazo（画像の名前 → 撮影の行）、gyo（説明の行）、
    kumi（節 → 画像の組の名前の並び）。形が違えば止める。"""

    def __init__(self, path=HYO):
        with open(path, encoding="utf-8") as f:
            lines = f.read().rstrip("\n").split("\n")
        rows = [dict(zip(gt.COLS, x.split("\t") + [""] * len(gt.COLS))) for x in lines[1:]]
        bad = [] if tuple(lines[0].split("\t")) == gt.COLS else ["列の名前"]
        bad += [f"{n}行め：列の数か shu" for n, (x, r) in enumerate(zip(lines[1:], rows), 2) if x.count("\t") >= len(gt.COLS) or r["shu"] not in gt.SHU]
        self.rows = rows
        self.hajime = "".join(r["naiyo"] for r in rows if r["shu"] == "hajime")
        self.setsu = {r["setsu"]: r["koumoku"] for r in rows if r["shu"] == "setsu"}
        self.gazo = {r["gazo"]: r for r in rows if r["shu"] == "gazo"}
        self.gyo = [r for r in rows if r["shu"] == "gyo"]
        self.kumi = {}
        for g, r in self.gazo.items():
            k, _, na = g.rpartition("-")
            if (na, r["haba"]) not in [(a, str(w)) for a, w, _ in KUMI] or not (r["page"] and r["sel"] and r["naiyo"]):
                bad.append(f"{g}：名前の終わりの字と haba が合わないか、page・sel・naiyo が無い")
            if k not in self.kumi.setdefault(r["setsu"], []):
                self.kumi[r["setsu"]].append(k)
        kumi = [k for v in self.kumi.values() for k in v]
        bad += [f"{k}：PC とスマホの両方が無い" for k in kumi if not all(f"{k}-{a}" in self.gazo for a, _, _ in KUMI)]
        if len(self.gazo) != sum(r["shu"] == "gazo" for r in rows) or len(kumi) != len(set(kumi)):
            bad.append("画像の名前が重なっている")
        for r in self.gyo:
            if r["setsu"] not in self.setsu or not (r["koumoku"] and r["naiyo"]):
                bad.append(f"説明の行（{r['setsu']} {r['koumoku']}）の節、項目、内容のどれかが無い")
            if bool(r["n"]) != bool(r["gazo"]) or (r["n"] and (r["gazo"] not in self.kumi.get(r["setsu"], []) or not r["sel"])):
                bad.append(f"説明の行（{r['setsu']} {r['koumoku']}）の番号、画像、sel が合わない")
        for s in self.setsu:
            ns = [r["n"] for r in self.gyo if r["setsu"] == s and r["n"]]
            if ns != [str(n) for n in range(1, len(ns) + 1)]:
                bad.append(f"節 {s} の番号が 1 から順でない（{ns}）")
        if bad:
            rg.tomeru("docs/ronten-gamen-tsukai.tsv の形\n" + "\n".join(bad))

    def gyo_of(self, gazo, setsu=None):
        """画像の組の説明の行。gazo が空のときは、節の、画像の無い行。"""
        return [r for r in self.gyo if r["gazo"] == gazo and (gazo or r["setsu"] == setsu)]


# 幅の狭い画面の表で、欄の見出し（data-l）を出している範囲（ページの上の px）。::before の字は、gamen_tsukai の JS_SHOGAI に入らないため
JS_RAN = """()=>[...document.querySelectorAll('[data-l]')].filter(e=>e.checkVisibility()&&!['none','normal'].includes(getComputedStyle(e,'::before').content)).map(e=>{
const r=e.getBoundingClientRect(),k=e.firstElementChild.getBoundingClientRect();return [r.left+scrollX,r.top+scrollY,k.left+scrollX,r.bottom+scrollY]})"""
# 上へ動かして、要素を、画面の上に残る部品の下に出す
JS_SUSUMU = """s=>new Promise(f=>{const e=document.querySelector(s),b=document.querySelector('.rg-obi'),y=e.getBoundingClientRect().top+scrollY-(b&&b.offsetHeight||document.querySelector('.ln-bar').offsetHeight)-8;
scrollTo({top:y+300,behavior:'instant'});requestAnimationFrame(()=>requestAnimationFrame(()=>{scrollTo({top:y,behavior:'instant'});setTimeout(f,500)}))})"""


def toru(b, d, g, r, rows, h):
    """画像1枚を撮る。→ dict(clip の大きさ、印を付ける所、字の範囲、見えている字、地の色、png)"""
    pg = b.hiraku(None, int(r["haba"]), h, sp=g.endswith("-sp"), bai=BAI)
    pg.goto(gt.page_url(d, r["page"]))
    pg.wait_for_load_state("load")
    mado = False
    for s in [x for x in r["sousa"].split(gt.KUGIRI) if x]:
        if s.startswith("susumu:"):
            mado = True
            pg.evaluate(JS_SUSUMU, s.partition(":")[2])
        else:
            gt.sousa(pg, s)
    pg.wait_for_timeout(300)
    sels = r["sel"].split(gt.KUGIRI)
    rects = pg.evaluate(gt.JS_RECT, sels)
    if not all(rects):
        rg.tomeru(f"{g} の領域の要素が見つからない（{[s for s, x in zip(sels, rects) if not x]}）")
    al = [x[0] for x in rects]
    W, H, X, Y = pg.evaluate("[document.documentElement.scrollWidth,document.documentElement.scrollHeight,scrollX,scrollY]")
    x0, y0 = (max(0, math.floor(min(q[i] for q in al)) - gt.YOHAKU) for i in (0, 1))
    x1, y1 = min(W, math.ceil(max(q[2] for q in al)) + gt.YOHAKU), min(H, math.ceil(max(q[3] for q in al)) + gt.YOHAKU)
    if mado:
        y0, y1 = max(y0, math.ceil(Y)), min(y1, math.floor(Y) + h)
    if not mado and not any(s.startswith(".ln-bar") for s in sels):      # 上の帯を領域に選んでいないときは、上の帯の下から撮る
        y0 = max(y0, math.ceil(pg.evaluate("document.querySelector('.ln-bar').getBoundingClientRect().bottom+scrollY")))
    clip = [x0, y0, x1, y1]

    def utsusu(q):
        return [q[0] - x0, q[1] - y0, q[2] - x0, q[3] - y0]
    shirushi = []
    for x in rows:
        q = pg.evaluate(gt.JS_JI, x["sel"])
        if not (q and q[0] < x1 and q[2] > x0 and q[1] < y1 and q[3] > y0):
            rg.tomeru(f"{g} の印 {gt.maru(x['n'])} の要素が、領域の中に見つからない（{x['sel']}）")
        shirushi.append(utsusu(q))
    out = dict(w=x1 - x0, h=y1 - y0, shirushi=shirushi, shogai=[utsusu(q) for q in pg.evaluate(gt.JS_SHOGAI, clip) + pg.evaluate(JS_RAN)],
               moji=pg.evaluate(gt.JS_MOJI, clip), iro=pg.evaluate("getComputedStyle(document.body).backgroundColor"),
               png=pg.screenshot(full_page=not mado, clip=dict(x=x0 - (X if mado else 0), y=y0 - (Y if mado else 0), width=x1 - x0, height=y1 - y0)))
    if pg.evaluate(gt.JS_RECT, sels) != rects:
        rg.tomeru(f"{g} の領域の位置が、撮る間に動いた")
    if pg.mondai:
        rg.tomeru(f"{g}：{pg.mondai}")
    pg.close()
    return out


def satsuei(d, hyo):
    """作った画面 d を撮り、d/tsukai/ に画像と ichi.json を書く。→ ichi（画像の名前 → dict）"""
    import ronten_gamen_kensa as rk
    out = os.path.join(d, gt.DIR)
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(out):
        os.remove(os.path.join(out, f))
    ichi = {}
    with rk.Browser() as b:
        for k in [k for v in hyo.kumi.values() for k in v]:
            rows = hyo.gyo_of(k)
            z = {f"{k}-{na}": toru(b, d, f"{k}-{na}", hyo.gazo[f"{k}-{na}"], rows, h) for na, _, h in KUMI}
            hiroi = min(1, KUMI_HABA / sum(v["w"] for v in z.values()))          # 幅 1280px のときに縮める率。組の2枚で同じ
            for g, v in z.items():
                w, h = v["w"], v["h"]
                semai = min(hiroi, gt.HONBUN_SEMAI / w if w > gt.HIRO else SEMAI / w)
                aida, hanare, rr = SHIRUSHI / semai * 1.1, (SHIRUSHI / 2 + 3) / hiroi, (SHIRUSHI / 2 + 2) / hiroi
                try:
                    pts = gt.oku(v["shirushi"], aida, hanare, [r["ichi"] for r in rows], v["shogai"], rr)
                except SystemExit as e:
                    raise SystemExit(f"{g}：{e}")
                yo = gt.kakucho(pts, w, h, aida)
                p = os.path.join(out, f"{g}.png")
                with open(p, "wb") as f:
                    f.write(v["png"])
                size = gt.genshoku(p, tuple(y * BAI for y in yo), v["iro"])
                W, H = w + yo[0] + yo[2], h + yo[1] + yo[3]

                def wari(x, y):
                    return round((x + yo[0]) / W * 100, 2), round((y + yo[1]) / H * 100, 2)
                ichi[g] = dict(file=f"{gt.DIR}/{g}.png", w=W, h=H, bytes=size, moji=v["moji"], ji=[[*wari(*q[:2]), *wari(*q[2:])] for q in v["shogai"]],
                               shirushi=[dict(zip(("n", "x", "y"), (r["n"], *wari(x, y)))) for r, (x, y, _) in zip(rows, pts)])
    with open(os.path.join(out, gt.ICHI), "w", encoding="utf-8") as f:
        json.dump(ichi, f, ensure_ascii=False, indent=1)
    return ichi


def kaigi_hani(D):
    """会議録の範囲：経過の表の、会議録の発言を指す行の、発言のあった会議の日の、いちばん古い日といちばん新しい日。"""
    hi = {D.hatsugen(m)["x"]["date"] for v in D.keika.values() for x in v for m in x["moto"].split(",") if m.startswith("sp:")}
    return min(hi), max(hi)


class Tsukai(rg.Buhin):
    """「使い方」のページ。前半は節ごとの画面の画像と説明の行、後半は論点ノートについて。"""

    def __init__(self, D, hyo, ichi):
        super().__init__(D)
        self.hyo, self.ichi = hyo, ichi

    def gazo(self, g):
        v, src = self.ichi[g], E(self.ichi[g]["file"])
        mk = "".join(f'<span class="ln-tm" style="left:{m["x"]}%;top:{m["y"]}%" aria-hidden="true">{gt.maru(m["n"])}</span>' for m in v["shirushi"])
        return (f'<figure class="ln-tg"><div class="ln-tgw{" ln-hiro" if v["w"] > gt.HIRO else ""}"><a href="{src}" target="_blank" rel="noopener">'
                f'<img src="{src}" width="{v["w"]}" height="{v["h"]}" loading="lazy" alt="{E(self.hyo.gazo[g]["naiyo"])}">'
                f'<span class="ln-sr">{self.b("gamen-shintab")}</span></a>{mk}</div></figure>')

    def gyo(self, rows):
        return rg.dl([((f'<span class="ln-tn">{gt.maru(r["n"])}</span>' if r["n"] else "") + E(r["koumoku"]), E(r["naiyo"])) for r in rows]) if rows else ""

    def sakusei(self):
        """作成者・ライセンス・連絡先。言葉とリンクは、旧版の「使い方」の同じ行（tools/build_gamen.py の about_html）。"""
        url, B = gamen.github_base(self.K)[0], self.b
        lic = f"{url}/blob/{gamen.han()['commit']}/LICENSE-DATA.md"
        link = {"gamen-ab-sk-4": self.soto(lic, B("gamen-ab-license-link")), "gamen-ab-sk-5": self.soto(f"{url}/issues", B("gamen-ab-renraku-link"))}
        return rg.dl([(a, z + (f"（{link[k]}）" if k in link else "")) for k in ("gamen-ab-sk-1", "gamen-ab-sk-2", "gamen-ab-sk-3", "gamen-ab-sk-4", "gamen-ab-sk-7",
                                                                            "gamen-ab-sk-5", "gamen-ab-sk-6") for a, z in [self.K.gyo(k)]])

    def han(self):
        """作った日と版。読んだ資料の版は、inputs-ronten.lock.json の版。"""
        (url, owner), H = gamen.github_base(self.K), gamen.han()
        c = self.soto(f"{url}/commit/{H['commit']}", rg.M(H["commit"][:12])) + (self.b("gamen-ab-han-henko") if H["henko"] else "")
        lock = "".join("<li>" + self.K.B("gamen-ab-han-repo", repo=E(r), sha=self.soto(f"{owner}/{r}/tree/{v['sha']}", rg.M(v["sha"][:12]))) + "</li>"
                       for r, v in rg.rh.load_lock().items())
        hi, commit, moto = (self.K.B(f"gamen-ab-hn-{k}", hi=H["hi"], commit="", repos="").partition("｜") for k in ("hi", "commit", "nyuryoku"))
        return rg.dl([(E(hi[0]), E(hi[2])), (E(commit[0]), c), (E(moto[0]), f'<ul class="rg-toriage">{lock}</ul>')])

    def tsukuru(self):
        H = self.hyo
        ireru = {"{sakusei}": self.sakusei, "{han}": self.han}
        a, z = (rg.nendo(d) for d in kaigi_hani(self.D))
        body, menu = f'<p class="ln-ibun">{E(H.hajime)}</p>', []
        for no, dai in H.setsu.items():
            if no == ATO:
                i, t = "s-note", E(dai)
                rows = [dict(r, naiyo=r["naiyo"].replace("{hani}", self.K.B("kikan", a=a, z=z))) for r in H.gyo_of("", no)]
                h = self.gyo([r for r in rows if r["naiyo"] not in ireru])
                h += "".join(f'<h3 class="rg-h3">{E(r["koumoku"])}</h3>{ireru[r["naiyo"]]()}' for r in rows if r["naiyo"] in ireru)
            else:
                i, t = f"t-{no}", self.b("gamen-tg-midashi", n=no, dai=dai)
                h = "".join('<div class="rg-gz">' + "".join(self.gazo(f"{k}-{na}") for na, _, _ in KUMI) + "</div>" + self.gyo(H.gyo_of(k)) for k in H.kumi.get(no, []))
                h += self.gyo(H.gyo_of("", no))
            body += rg.sec(i, t, h)
            menu.append(rg.koumoku_menu(i, t))
        t = self.K.B("gamen-nav-tsukai")
        return self.waku(t, self.crumb_html(self.crumb()) + f'<h1 class="ln-title">{E(t)}</h1>', menu, body, tsukai=True)


def tsukuru(D, out):
    """画像を撮り、ページを作る。→ (画像の数, 画像の大きさの合計)"""
    hyo = Hyo()
    rg.kaku(out, rg.TSUKAI, "")          # 撮る画面の「使い方」のリンクの先
    ichi = satsuei(out, hyo)
    rg.kaku(out, rg.TSUKAI, Tsukai(D, hyo, ichi).tsukuru())
    return len(ichi), sum(v["bytes"] for v in ichi.values())


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("--out", default=rg.OUT)
    o = a.parse_args(argv)
    n, size = tsukuru(rg.Data(), o.out)
    print(f"「使い方」のページと画像 {n}（{size:,} バイト）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
