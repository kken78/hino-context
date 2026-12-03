"""使い方のページ（about.html）の画面の画像（docs/design.md 4節の「使い方」と「使い方の画面の画像」。2026-12-02）。

  python3 -B tools/gamen_tsukai.py [--dir build/gamen]

表 docs/gamen-tsukai.tsv の撮影の行（shu が gazo）ごとに、作った画面（build/gamen/）を Playwright（Chrome）で開き、決まった幅で、
決まった操作（字を入れる、開く、待つ、押す）のあとに、決まった領域を撮って、build/gamen/tsukai/<画像の名前>.png に書く。番号の印は画像に焼き込まず、
印を付ける要素（説明の行 gyo の sel）の左上の位置を、画像の幅と高さに対する割合にして build/gamen/tsukai/ichi.json に書く
（ページを作るとき tools/build_gamen.py が読み、画像の上に重ねる）。撮った領域に見えている字（入力欄の字を含む）も ichi.json に
書く（tools/gamen_kensa.py が、説明の中の「」の字が、撮った画面にあることを確認する）。
領域の要素、印の要素が見つからないとき、Playwright か Chrome が無いときは、止める。tools/build_gamen.py の最後に呼ぶ。
"""
import json
import math
import os
import sys
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gamen  # noqa: E402

HYO = os.path.join(gamen.REPO, "docs", "gamen-tsukai.tsv")
DIR = "tsukai"          # build/gamen/ の下の、画像と ichi.json を置くフォルダ
ICHI = "ichi.json"
CHROME = os.environ.get("CHROMIUM_PATH", "/usr/bin/google-chrome")
COLS = ("shu", "setsu", "gazo", "n", "haba", "page", "sousa", "sel", "ichi", "href", "koumoku", "naiyo")
ICHI_KOUHO = ("hidari", "migi", "ue")   # 印の位置の候補（要素の左、右、左上の上）。列 ichi は、先に試す候補
SHU = ("hajime", "setsu", "gazo", "gyo")
KUGIRI = "；"           # 領域の要素と操作の区切り
YOHAKU = 12             # 領域のまわりの余白（px）
TAKASA = 900            # 開く画面の高さ（px。操作 takasa で変えられる）
SHIRUSHI_MAX = 5        # 1枚の印の数の上限
# 印の大きさと、いちばん狭い本文の幅（px）。印どうしが重ならないように、画像の上での間を、この比で求める（docs/design.md 4節）
SHIRUSHI_SEMAI = 22     # 狭い幅（599px 以下）のときの印の大きさ（tools/gamen.css の .ln-tm。16px の 1.3 倍に縁 2px）
HONBUN_SEMAI = 600      # 幅 599px 以下で、画像を表示するいちばん小さい幅（本文より広い画像は、この幅で横に動かせる。tools/gamen.css の .ln-hiro）
HIRO = HONBUN_SEMAI     # この幅より広い画像には、狭い幅で横に動かす印（class ln-hiro）を付ける
SHIRUSHI_HIROI = 30     # 広い幅のときの印の大きさ（tools/gamen.css の .ln-tm。20px の 1.3 倍に縁 2px）
HONBUN_HIROI = 940      # 幅 1280px のときの本文の幅（印を、画面の中の字に重ねないかを見る大きさ。docs/design.md 4節）
BAI = (1, 1.5, 2, 3)    # 要素から印を離す間の倍率（順に試す）
MARU = "①②③④⑤⑥⑦⑧⑨⑩"


class Hyo:
    """docs/gamen-tsukai.tsv を読む。hajime（はじめの文）、setsu（節の番号 → 題と、画像の無い節の字を確認するページ）、
    gazo（画像の名前 → 撮影の行）、gyo（節ごとの説明の行）。形が違えば SystemExit。"""

    def __init__(self, path=HYO):
        with open(path, encoding="utf-8") as f:
            lines = f.read().rstrip("\n").split("\n")
        if tuple(lines[0].split("\t")) != COLS:
            raise SystemExit(f"止めた：{path} の列が {COLS} でない")
        self.hajime, self.setsu, self.gazo, self.gyo = "", {}, {}, []
        bad = []
        for i, line in enumerate(lines[1:], 2):
            c = line.split("\t")
            c += [""] * (len(COLS) - len(c))   # 終わりの空の列は、書かなくてよい
            if len(c) != len(COLS):
                bad.append(f"{i}行め：列の数が {len(c)}")
                continue
            r = dict(zip(COLS, c))
            if r["shu"] not in SHU:
                bad.append(f"{i}行め：shu が {r['shu']}")
            elif r["shu"] == "hajime":
                self.hajime = r["naiyo"]
            elif r["shu"] == "setsu":
                self.setsu[r["setsu"]] = r
            elif r["shu"] == "gazo":
                if r["gazo"] in self.gazo or not (r["page"] and r["haba"].isdigit() and r["sel"]):
                    bad.append(f"{i}行め：撮影の行の名前が重なるか、page・haba・sel が無い")
                self.gazo[r["gazo"]] = r
            else:
                self.gyo.append(r)
        for r in self.gyo:
            if r["setsu"] not in self.setsu:
                bad.append(f"説明の行の節 {r['setsu']} の setsu の行が無い")
            if r["n"] and (r["gazo"] not in self.gazo or not r["sel"]):
                bad.append(f"番号のある行（{r['setsu']}・{r['n']}）の画像か sel が無い")
            if r["gazo"] and not r["n"]:
                bad.append(f"画像の行（{r['gazo']}・{r['koumoku']}）に番号が無い")
            if r["ichi"] and r["ichi"] not in ICHI_KOUHO:
                bad.append(f"説明の行（{r['setsu']}・{r['n']}）の ichi が {r['ichi']}")
            if not (r["koumoku"] and r["naiyo"]):
                bad.append(f"説明の行（{r['setsu']}）の項目か内容が無い")
        for g, gr in self.gazo.items():
            ns = [r["n"] for r in self.gyo if r["gazo"] == g]
            if len(ns) > SHIRUSHI_MAX:
                bad.append(f"{g} の印が {len(ns)}（{SHIRUSHI_MAX} まで）")
        for s in self.setsu:
            ns = [int(r["n"]) for r in self.gyo if r["setsu"] == s and r["n"]]
            if ns != list(range(1, len(ns) + 1)):
                bad.append(f"節 {s} の番号が 1 から順でない：{ns}")
        if bad:
            raise SystemExit("止めた：docs/gamen-tsukai.tsv の形\n" + "\n".join(bad))

    def gazo_of(self, setsu):
        return [g for g, r in self.gazo.items() if r["setsu"] == setsu]


def hanare_of(cw):
    """幅 cw の画像の上での、要素から印の中心までの間（px）。広い幅で表示したときの印の半径に、3px を足す。"""
    return math.ceil((SHIRUSHI_HIROI / 2 + 3) * cw / min(cw, HONBUN_HIROI))


def hankei_of(cw):
    """幅 cw の画像の上での、印を字に重ねないかを見る四角の半分の幅（px）。幅 1280px で表示したときの印の半径に 2px を足す。"""
    return (SHIRUSHI_HIROI / 2 + 2) * cw / min(cw, HONBUN_HIROI)


def aida_of(cw):
    """幅 cw の画像の上での、印の直径と間（px）。いちばん狭い本文の幅に縮めたときの印の大きさに、1割の余裕を足す。"""
    return math.ceil(SHIRUSHI_SEMAI * cw / min(cw, HONBUN_SEMAI) * 1.1)


def maru(n):
    return MARU[int(n) - 1]


def page_url(d, page):
    """表の page（?q= の字と # の字は、そのまま書く）→ file:// の URL。"""
    path, q, frag = page, "", ""
    if "#" in path:
        path, frag = path.split("#", 1)
    if "?" in path:
        path, q = path.split("?", 1)
    u = "file://" + quote(os.path.join(os.path.abspath(d), path))
    if q:
        u += "?" + "&".join(k + "=" + quote(v, safe="") for k, v in (x.split("=", 1) for x in q.split("&")))
    if frag:
        u += "#" + "&".join(k + "=" + quote(v, safe="") for k, v in (x.split("=", 1) for x in frag.split("&")))
    return u


def oku(rects, aida, hanare, saki=(), shogai=(), rr=0):
    """印を付ける要素の字の範囲（画像の上の px。[左, 上, 右, 下]）の並び → 印の中心の位置の並び [(x, y, ずらしたか)]。
    aida は、いちばん狭い幅で表示したときの印の直径を画像の上の px にしたもので、印どうしは縦か横に aida 以上離す。
    hanare は、要素から印の中心までの間。shogai は、撮った画面の中の字と部品の範囲（画像の上の px）で、印（中心から縦横に rr の
    四角）を重ねない。候補の位置を、要素の左、右、左上の上の順に（saki に行ごとに先に試す候補があれば、それを先に）、離す間を
    BAI の倍率で広げながら試し、前の印にも字にも重ならない最初の候補に置く。最初の候補（倍率 1 の、列 ichi か要素の左）
    以外に置いたものを「ずらした」とする。どの候補も置けないときは SystemExit。位置は画像の外になることがあり、そのときは
    画像のまわりに地の色の余白を足す（kakucho）。"""
    out = []

    def kasanaru(x, y):
        return any(abs(px - x) < aida and abs(py - y) < aida for px, py, _ in out)

    def ji_ni(x, y):
        return any(x - rr < q[2] and q[0] < x + rr and y - rr < q[3] and q[1] < y + rr for q in shogai)
    for k, (x0, y0, x1, y1) in enumerate(rects):
        jun = list(ICHI_KOUHO)
        if k < len(saki) and saki[k]:
            jun.remove(saki[k])
            jun.insert(0, saki[k])
        oita = None
        for bi, bai in enumerate(BAI):
            hn = hanare * bai
            cy = (y0 + y1) / 2 if y1 - y0 < aida else y0 + hn
            pos = {"hidari": (x0 - hn, cy), "migi": (x1 + hn, cy), "ue": (x0 + hn, y0 - hn)}
            for i, j in enumerate(jun):
                x, y = pos[j]
                if not kasanaru(x, y) and not ji_ni(x, y):
                    oita = (x, y, bi > 0 or i > 0)
                    break
            if oita:
                break
        if oita is None:
            raise SystemExit(f"止めた：{k + 1}番めの印を、ほかの印と画面の字に重ならない所に置けない（docs/gamen-tsukai.tsv の sel か ichi を見直す）")
        out.append(oita)
    return out


def kakucho(pts, w, h, aida):
    """印が画像の端から aida/2 より内に収まるように、画像のまわりに足す余白（左, 上, 右, 下。px）。"""
    r = aida / 2
    return (max(0, math.ceil(r - min((x for x, _, _ in pts), default=r))), max(0, math.ceil(r - min((y for _, y, _ in pts), default=r))),
            max(0, math.ceil(max((x for x, _, _ in pts), default=0) + r - w)), max(0, math.ceil(max((y for _, y, _ in pts), default=0) + r - h)))


# 要素の位置（ページの上の px）。セレクタごとに、見えている要素のうち最初のもの（無ければ空）
JS_RECT = """(sels) => sels.map(s => [...document.querySelectorAll(s)].filter(e => {const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&e.checkVisibility({visibilityProperty:true})})
  .map(e => {const r=e.getBoundingClientRect();return [r.left+scrollX, r.top+scrollY, r.right+scrollX, r.bottom+scrollY]}).slice(0, 1))"""
# 印を付ける要素の、字の範囲（ページの上の px）。最初の見えている要素の、中身の字の範囲（読み上げだけの字 ln-sr を除き、外部リンクの印 ln-nt を含む。
# 字の無い要素は、要素の範囲）
JS_JI = """(s) => {const e=[...document.querySelectorAll(s)].find(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&e.checkVisibility({visibilityProperty:true})});
 if(!e)return null;const rs=[];const w=document.createTreeWalker(e,NodeFilter.SHOW_TEXT);let n;
 while((n=w.nextNode())){if(!n.textContent.trim()||n.parentElement.closest('.ln-sr'))continue;
  const rg=document.createRange();rg.selectNodeContents(n);rs.push(...[...rg.getClientRects()].filter(r=>r.width>0&&r.height>0));}
 e.querySelectorAll('.ln-nt').forEach(x=>{const r=x.getBoundingClientRect();if(r.width>0&&r.height>0)rs.push(r);});
 if(!rs.length)rs.push(e.getBoundingClientRect());
 return [Math.min(...rs.map(r=>r.left))+scrollX, Math.min(...rs.map(r=>r.top))+scrollY, Math.max(...rs.map(r=>r.right))+scrollX, Math.max(...rs.map(r=>r.bottom))+scrollY];}"""
# 領域の中の、字（読み上げだけの字を除く。行ごとの範囲）と、字の無い部品（画像、入力欄、ボタン、外部リンクの印、開け閉めの三角）の範囲
# 開いている窓（dialog）があるときは、窓の外で窓に重なる字と部品は、窓に隠れて見えないので除く（使い方の印刷の節の画像。2026-12-04）
JS_SHOGAI = """(c) => {const out=[];const ok=r=>r.width>0&&r.height>0&&r.left+scrollX<c[2]&&r.right+scrollX>c[0]&&r.top+scrollY<c[3]&&r.bottom+scrollY>c[1];
 const dg=document.querySelector('dialog[open]'),dr=dg&&dg.getBoundingClientRect();
 const kakure=(e,r)=>dg&&!dg.contains(e)&&r.left<dr.right&&r.right>dr.left&&r.top<dr.bottom&&r.bottom>dr.top;
 const add=r=>out.push([r.left+scrollX,r.top+scrollY,r.right+scrollX,r.bottom+scrollY]);
 const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;
 while((n=w.nextNode())){if(!n.textContent.trim())continue;const p=n.parentElement;if(!p||p.closest('.ln-sr')||!p.checkVisibility({visibilityProperty:true}))continue;
  const rg=document.createRange();rg.selectNodeContents(n);for(const r of rg.getClientRects())if(ok(r)&&!kakure(p,r))add(r);}
 document.querySelectorAll('img,input,button,svg,select,textarea,.ln-nt').forEach(e=>{if(!e.checkVisibility({visibilityProperty:true}))return;const r=e.getBoundingClientRect();if(ok(r)&&!kakure(e,r))add(r);});
 document.querySelectorAll('summary').forEach(e=>{if(!e.checkVisibility({visibilityProperty:true}))return;const r=e.getBoundingClientRect();const lh=parseFloat(getComputedStyle(e).lineHeight)||20;
  const m={left:r.left,top:r.top,right:r.left+18,bottom:r.top+lh,width:18,height:lh};if(ok(m)&&!kakure(e,m))add(m);});
 return out;}"""
# 領域の中に見えている字（文字の節の範囲が領域に重なるもの。閉じた details の中の字は除く）と、入力欄の字
JS_MOJI = """(c) => {const out=[];const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;
 const dg=document.querySelector('dialog[open]'),dr=dg&&dg.getBoundingClientRect();
 while((n=w.nextNode())){const t=n.textContent;if(!t.trim())continue;const p=n.parentElement;if(!p||!p.checkVisibility({visibilityProperty:true,opacityProperty:true}))continue;
  const rg=document.createRange();rg.selectNodeContents(n);for(const r of rg.getClientRects()){const x=r.left+scrollX,y=r.top+scrollY;
   if(dg&&!dg.contains(p)&&r.left<dr.right&&r.right>dr.left&&r.top<dr.bottom&&r.bottom>dr.top)continue;
   if(r.width>0&&x<c[2]&&x+r.width>c[0]&&y<c[3]&&y+r.height>c[1]){out.push(t);break;}}}
 document.querySelectorAll('input').forEach(e=>{const r=e.getBoundingClientRect();if(r.width>0&&e.value)out.push(e.value)});
 return out.join('\\n');}"""


def sousa(pg, s):
    """操作の1つ：fill:<sel>=<字>、open:<sel>（details を開く）、wait:<sel>（見えるまで待つ）、click:<sel>（押す。印刷の窓を開くときなど）、
    takasa:<px>（開く画面の高さを変える。画面の中央に開く窓を、ほかの要素に重ならない位置にするとき）。"""
    kind, _, arg = s.partition(":")
    if kind == "takasa":
        if not arg.isdigit():
            raise SystemExit(f"止めた：画面の高さが数でない：{s}")
        pg.set_viewport_size({"width": pg.viewport_size["width"], "height": int(arg)})
        pg.wait_for_timeout(100)
    elif kind == "click":
        pg.click(arg, timeout=20000)
    elif kind == "fill":
        sel, _, val = arg.partition("=")
        pg.fill(sel, val)
    elif kind == "open":
        n = pg.evaluate("(s)=>{const ds=[...document.querySelectorAll(s)];ds.forEach(d=>d.open=true);return ds.length}", arg)
        if not n:
            raise SystemExit(f"止めた：開く details が無い：{arg}")
    elif kind == "wait":
        pg.wait_for_selector(arg, state="visible", timeout=20000)
    else:
        raise SystemExit(f"止めた：知らない操作：{s}")


def genshoku(path, yohaku=(0, 0, 0, 0), iro="rgb(255,255,255)"):
    """PNG のまわりに余白（左, 上, 右, 下。地の色 iro）を足し、色数を落として書き直す（256色）。→ バイト"""
    import re
    from PIL import Image
    im = Image.open(path).convert("RGB")
    if any(yohaku):
        c = tuple(int(v) for v in re.findall(r"\d+", iro)[:3])
        ex = Image.new("RGB", (im.width + yohaku[0] + yohaku[2], im.height + yohaku[1] + yohaku[3]), c)
        ex.paste(im, (yohaku[0], yohaku[1]))
        im = ex
    im.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(path, optimize=True)
    return os.path.getsize(path)


def satsuei(d, hyo=None):
    """作った画面 d（build/gamen/）を撮り、d/tsukai/ に画像と ichi.json を書く。→ ichi（dict）"""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise SystemExit("止めた：使い方の画面の画像を撮るには、Python の playwright（pip install playwright）と Chrome が要る")
    if not os.path.exists(CHROME):
        raise SystemExit(f"止めた：使い方の画面の画像を撮るには、Chrome（{CHROME}。環境変数 CHROMIUM_PATH で指定できる）が要る")
    H = hyo or Hyo()
    out = os.path.join(d, DIR)
    os.makedirs(out, exist_ok=True)
    for fn in os.listdir(out):
        os.remove(os.path.join(out, fn))
    ichi = {"gazo": {}}
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME)
        try:
            for g, gr in H.gazo.items():
                w = int(gr["haba"])
                pg = b.new_page(viewport={"width": w, "height": TAKASA})
                pg.goto(page_url(d, gr["page"]))
                pg.wait_for_load_state("load")
                pg.wait_for_timeout(300)
                for s in [x for x in gr["sousa"].split(KUGIRI) if x]:
                    sousa(pg, s)
                # 遅れて読む画像（loading="lazy"）も、撮る前に読む
                pg.evaluate("document.querySelectorAll('img[loading=lazy]').forEach(i=>i.loading='eager')")
                pg.wait_for_function("[...document.images].every(i=>i.complete)", timeout=20000)
                pg.wait_for_timeout(300)
                sels = gr["sel"].split(KUGIRI)
                rects = pg.evaluate(JS_RECT, sels)
                nai = [s for s, rs in zip(sels, rects) if not rs]
                if nai:
                    raise SystemExit(f"止めた：{g} の領域の要素が見つからない：{nai}")
                al = [r for rs in rects for r in rs]
                full_w = pg.evaluate("document.documentElement.scrollWidth")
                full_h = pg.evaluate("document.documentElement.scrollHeight")
                x0 = max(0, math.floor(min(r[0] for r in al)) - YOHAKU)
                y0 = max(0, math.floor(min(r[1] for r in al)) - YOHAKU)
                if ".ln-bar" not in sels:
                    # 上の帯を領域に選んでいないときは、上の帯の下から撮る
                    y0 = max(y0, math.ceil(pg.evaluate("(()=>{const b=document.querySelector('.ln-bar');return b?b.getBoundingClientRect().bottom+scrollY:0})()")))
                x1 = min(full_w, math.ceil(max(r[2] for r in al)) + YOHAKU)
                y1 = min(full_h, math.ceil(max(r[3] for r in al)) + YOHAKU)
                clip = [x0, y0, x1, y1]
                # 見えている字と印の位置は、撮る前に読む（撮ったあとに、遅れて読む画像で位置が動くことがあるため、撮ったあとに
                # 領域の位置が同じであることも確認する）
                moji = pg.evaluate(JS_MOJI, clip)
                shogai = [[q[0] - x0, q[1] - y0, q[2] - x0, q[3] - y0] for q in pg.evaluate(JS_SHOGAI, clip)]
                rows = [r for r in H.gyo if r["gazo"] == g]
                pts = []
                for r in rows:
                    q = pg.evaluate(JS_JI, r["sel"])
                    if not (q and q[0] < x1 and q[2] > x0 and q[1] < y1 and q[3] > y0):
                        raise SystemExit(f"止めた：{g} の印 {maru(r['n'])} の要素が、領域の中に見つからない：{r['sel']}")
                    pts.append((q[0] - x0, q[1] - y0, q[2] - x0, q[3] - y0))
                fn = f"{g}.png"
                # 開いている窓（dialog。画面に固定）があるときは、ページ全体に広げて撮ると窓の位置が変わるので、画面に見えている所を
                # 撮る（領域が画面の中に収まり、下へ進めていないときだけ。収まらなければ止める）
                mado = pg.evaluate("!!document.querySelector('dialog[open]')")
                if mado and (pg.evaluate("[scrollX,scrollY]") != [0, 0] or x1 > w or y1 > pg.viewport_size["height"]):
                    raise SystemExit(f"止めた：{g} は窓が開いているが、領域が画面の中に収まらない（{clip}）")
                pg.screenshot(path=os.path.join(out, fn), full_page=not mado,
                              clip={"x": x0, "y": y0, "width": x1 - x0, "height": y1 - y0})
                if pg.evaluate(JS_RECT, sels) != rects:
                    raise SystemExit(f"止めた：{g} の領域の位置が、撮る間に動いた")
                cw, ch = x1 - x0, y1 - y0
                aida = aida_of(cw)
                try:
                    z = oku(pts, aida, hanare_of(cw), [r["ichi"] for r in rows], shogai, hankei_of(cw))
                except SystemExit as e:
                    raise SystemExit(f"{g}：{e}")
                yo = kakucho(z, cw, ch, aida)
                if any(yo):
                    z = [(x + yo[0], y + yo[1], zz) for x, y, zz in z]
                    shogai = [[q[0] + yo[0], q[1] + yo[1], q[2] + yo[0], q[3] + yo[1]] for q in shogai]
                    cw, ch = cw + yo[0] + yo[2], ch + yo[1] + yo[3]
                size = genshoku(os.path.join(out, fn), yo, pg.evaluate("getComputedStyle(document.body).backgroundColor"))
                ichi["gazo"][g] = dict(
                    file=f"{DIR}/{fn}", setsu=gr["setsu"], haba=w, page=gr["page"], w=cw, h=ch, yohaku=list(yo), bytes=size, moji=moji,
                    ji=[[round(q[0] / cw * 100, 2), round(q[1] / ch * 100, 2), round(q[2] / cw * 100, 2), round(q[3] / ch * 100, 2)]
                        for q in shogai],
                    shirushi=[dict(n=int(r["n"]), x=round(x / cw * 100, 2), y=round(y / ch * 100, 2), zurashi=zz)
                              for r, (x, y, zz) in zip(rows, z)])
                pg.close()
        finally:
            b.close()
    with open(os.path.join(out, ICHI), "w", encoding="utf-8") as f:
        json.dump(ichi, f, ensure_ascii=False, indent=1)
    return ichi


def yomu_ichi(d):
    """d/tsukai/ichi.json を読む。無ければ SystemExit。"""
    p = os.path.join(d, DIR, ICHI)
    if not os.path.exists(p):
        raise SystemExit(f"止めた：{p} が無い（tools/gamen_tsukai.py で撮る）")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=os.path.join(gamen.REPO, "build", "gamen"))
    a = ap.parse_args(argv)
    ichi = satsuei(a.dir)
    tot = sum(v["bytes"] for v in ichi["gazo"].values())
    for g, v in ichi["gazo"].items():
        z = [maru(s["n"]) for s in v["shirushi"] if s["zurashi"]]
        print(f"{v['file']}　{v['w']}×{v['h']}　{v['bytes']:,} バイト　印 {len(v['shirushi'])}" + (f"（ずらした印 {''.join(z)}）" if z else ""))
    print(f"使い方の画面の画像 {len(ichi['gazo'])}、合計 {tot:,} バイト")
    return 0


if __name__ == "__main__":
    sys.exit(main())
