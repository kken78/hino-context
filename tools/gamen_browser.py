"""論点ノートの画面を、ブラウザ（Chrome。Playwright）で開いて確認する（docs/design.md 4節の「論点ノートの画面」の「検査」）。
時間がかかるので tools/kensa.py には入れない。先に tools/build_gamen.py を動かす。

  python3 -B tools/gamen_browser.py [--dir build/gamen] [--shot DIR] [--pages a.html,b.html] [--haba 360,390,768,1280]

1. 抜き取りの論点のページ25（下の選び方）と、トップページと、論点を探すと、使い方のページを、幅 360・390・768・
   1280px（--haba で指定できる）で開き、
   横のはみ出し、14px 未満の文字、エラー、「すべて開く」「すべて閉じる」、印刷のときに開く details の数を確認する。
2. 論点を探すで、検索の例を入力し、検索結果の数と、入力から表示までの時間を測る。論点のページから論点を探すへのリンクの
   # の状態（b・k・g・h）が、そのまま残るかを確認する。
3. 文字の大きさの静的な検査：同じページの中の CSS（<style> と style 属性）と、ページが読む CSS のファイルの font-size が、
   docs/design.md 5節の値の表の文字の大きさの変数（--ln-fs…）か inherit で、その変数の値が 14px 以上であること
   （hino-portal の shared/check.py は使わない。docs/design.md 4節の「検査」。2026-12-01）。
6. クリック済みのリンクの色（docs/design.md 5節。2026-12-02）：CSS の地の色の指定ごとに、クリック済みの色との明るさの比を出し、
   4.5 未満の地に、クリック前と同じ色にする指定があること（リンクを置かない地は名前を挙げて外す）。
5. 使い方のページ（docs/design.md 4節。2026-12-02）：番号の印が画像からはみ出さず、重ならないこと（印刷の形でも）。後半の節は
   初めはたたみ、# で指すとその節だけが開くこと。
7. 分野の表示の基本施策の中の順（docs/design.md 4節の「基本施策の中の順」。2026-12-03）：全部の分野の全部の基本施策（そのほかを
   含む）を開き、基本施策そのものの行と、その上の小見出し（sagasu-kihon-zentai。2026-12-13）、開け閉めの見出しの字と件数と初めの
   状態（見出しが基本施策の全体とそのほかだけの基本施策は、そのほかが開き、ほかは閉じている。2026-12-13）、中の論点（初めに見える行）の並びが、
   tools/gamen_kensa.py の kihon_narabi と同じこと。計画の見出しの中の論点の名前に、計画の名前を添えていないこと。
   基本施策を特定していない論点の節（x）を選んだときは、右の h2 と左のメニューの選んでいる行の字が sagasu-sonota-bunya、
   たたんだ欄の見出しの字が sagasu-sonota-bunya-tatami で、ほかの基本施策では sagasu-sonota-bunya でないこと（2026-12-03）。
   右の本文の領域が、基本施策、関連するほかの分野（ある分野だけ）、後期基本計画（素案）の案内の順で、そのあとに「このページについて」が
   あること（2026-12-03）。
4. 共通の枠（docs/design.md 4節。2026-12-01）：左のメニューが下へ進めても残ること（幅 1280px）、幅の狭いとき（390px）に
   たたんだ欄が開くことと、虫めがねで検索の欄が開くこと、論点のページの上の帯の検索の欄から検索結果に移れること、
   検索結果の左のメニューで分野を選ぶと絞り込めること、印刷の形で上の帯と左のメニューが出ないこと。
   トップページと検索のページの初めの表示で、例の行の最後の論点の ID（sagasu-rei-4）を押すと、その論点が結果の先頭に出て、
   該当箇所が sagasu-fukumu-id の字になること。例の行の下に、例の字と同じ大きさの sagasu-rei-id の1行があること（2026-12-03）。
8. 論点のページの印刷（docs/design.md 4節の「論点のページの印刷」。2026-12-03）：hoiku02、kokyo43、b34-k1 と、印刷する領域の行が
   いちばん少ない論点で、ボタンと窓（幅 390・1280px）、領域の選択、印刷で見えないもの、全部を選んだ PDF のページの数、表ごとの扱いの
   数、紙の幅からのはみ出し。--insatsu でこの確認だけを行い、--pdf DIR で PDF を残す。
9. 分野の表示の印刷（docs/design.md 4節の「分野の表示の印刷」。2026-12-03）：分野①、論点のいちばん多い分野、いちばん少ない分野で、
   リンクと窓（幅 390・1280px）、印刷の中身の行の並び（kihon_narabi の延べと同じ）、いま表示している基本施策だけの印刷、印刷で見えない
   もの、紙の幅からのはみ出し、PDF のページの数、検索結果の表示にリンクが出ないこと、戻したあとの画面。8 と同じに --insatsu で行う。
10. トップページの印刷（docs/design.md 4節の「トップページの印刷」。2026-12-04）：リンク（幅 390・1280px。押すと印刷の画面を開く）、
   印刷で見えないものと見えるもの、紙の幅からのはみ出し、PDF が1ページであること、戻したあとの画面。8 と同じに --insatsu で行う。
11. 質問が0件の論点（docs/design.md 4節の論点のページの6の「質問が0件の論点」。2026-12-13）：b24-123、hoiku154、b24-100、b24-119 で、幅 1280・390px の画面と
   印刷の形で、議会での質問と答弁の領域に gamen-gikai-zero の1行（質問との対応の読み取りがまだの論点 taio/shudai-mada.tsv の
   b24-123、hoiku154 は mcp-issue-hani-mada の1行。b24-119 は足した論点の読み取りで読んで質問が付かなかった論点）が見え、すべて開く・閉じるが無く、左のメニューの項目が領域の名前だけ。
   8 と同じに --insatsu でも行う。
12. 計画の指標の表の段落（docs/design.md 4節の「計画の指標の表の段落」と5節の「表の部品」。2026-12-14）：kokyo85、b25-06、b21-50、
   b26-23 で、幅 1280・390px の画面の表組の行の見出しと欄の見出しの字の大きさと色、数値のます目の折り返し、指標の表組のすぐ後ろの
   gamen-shihyo-chui の開け閉め、はみ出しとエラー（shihyo_kakunin）。
抜き取りの選び方：例の論点（teiin、b33-07、b06-k2、hoiku03、kaigo01、kokyo03、hiyo、b02-k6、hoiku28、hoiku11、b34-k1）と、
グループの論点がいちばん多い論点、質問と答弁の無い論点、
町の資料の記述だけの論点、資料が12を超える論点、質問項目が100を超える論点、名前に記号がある論点、案の論点、
章立ての論点、グループに分類されていない論点、いちばん大きいページ、から重ならないように選ぶ。
"""
import glob
import html
import json
import os
import re
import sys
import time
from urllib.parse import quote, unquote

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gamen  # noqa: E402

CHROME = os.environ.get("CHROMIUM_PATH", "/usr/bin/google-chrome")
REI = ["teiin", "b33-07", "b06-k2", "hoiku03", "kaigo01", "kokyo03", "hiyo", "b02-k6", "hoiku28", "hoiku11", "b34-k1"]
KENSAKU = ["公民館の機能強化", "公民館　機能強化", "学童保育", "新こども園 費用", "新こども園の建設費は適正か", "参与", "文化財 計画",
           "介護予防", "水道料金の値上げ", "わたむきホール虹の改修", "デマンドタクシー", "空き家", "防災無線", "町営住宅",
           "給食費の無償化について伺う"]
JS_SIZE = """() => {let small=[];document.querySelectorAll('body *').forEach(e=>{
 const has=[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim()); if(!has) return;
 const r=e.getBoundingClientRect(); if(r.width===0&&r.height===0) return;
 const fs=parseFloat(getComputedStyle(e).fontSize); if(fs<14) small.push(e.tagName+' '+fs+' '+e.textContent.slice(0,30));});
 return small;}"""
# 町の資料の記述の表を横に動かす枠（ln-hyo-w）と、使い方のページの画像の枠（ln-tg。狭い幅で横に動かす）の中の要素は数えない
# （枠そのものは数える。docs/design.md 4節。2026-12-01、2026-12-02）
JS_OVER = """() => {const w=document.documentElement.clientWidth; let o=[];
 document.querySelectorAll('body *').forEach(e=>{if(e.parentElement&&e.parentElement.closest('.ln-hyo-w,.ln-tg'))return;
 const r=e.getBoundingClientRect(); if(r.width>0 && r.right>w+1) o.push(e.tagName+'.'+e.className);});
 return {sw:document.documentElement.scrollWidth, cw:w, n:o.length, over:o.slice(0,3)};}"""


# 初めから見えている説明の段落（引用、名前、本文の該当箇所の抜粋を除く）が 200字を超えないか（docs/design.md 4節の「検査」）
JS_NAGAI = """() => {const out=[];document.querySelectorAll('p,li,dd').forEach(e=>{
 if(!e.offsetParent||e.closest('blockquote,.inyo,.ln-hbt,.ln-yq,.ln-src,details:not([open])'))return;
 const c=e.cloneNode(true);c.querySelectorAll('.namae,.inyo,.ln-sr,blockquote,p,li,ul,ol,dd').forEach(x=>x.remove());
 const t=c.textContent.replace(/\\s+/g,'');if(t.length>200)out.push(t.length+' '+t.slice(0,30));});return out;}"""


# 文字の段（docs/design.md 5節。2026-12-01）：計算された大きさが5つの段階のどれかで、太さが 400 か 700。見出しの要素の大きさの順。
# 見えている字の、大きさ×太さ×色の組を数える（ページの種類ごと。目安は 12 以下）
DAN = (14, 16, 18, 20, 24)
MIDASHI = {"H1": 24, "H2": 20, "H3": 18}
KUMI_MEYASU = 12
JS_DAN = """() => {const out={kumi:{},bad:[],h:[]};
 document.querySelectorAll('body *').forEach(e=>{
  const r=e.getBoundingClientRect(); if(r.width===0&&r.height===0) return;
  const cs=getComputedStyle(e); if(cs.visibility==='hidden') return;
  if(/^H[1-6]$/.test(e.tagName)) out.h.push([e.tagName,parseFloat(cs.fontSize),(e.textContent||'').trim().slice(0,20)]);
  const has=[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim()); if(!has) return;
  const k=parseFloat(cs.fontSize)+'px '+cs.fontWeight+' '+cs.color; out.kumi[k]=(out.kumi[k]||0)+1;
  out.bad.push([parseFloat(cs.fontSize),+cs.fontWeight,e.tagName+' '+(e.textContent||'').trim().slice(0,20)]);});
 return out;}"""


def dan_mondai(x):
    """JS_DAN の結果 → 問題の並び（5つの段階の外の大きさ、400・700 の外の太さ、見出しの要素と大きさの不一致、h4〜h6）。"""
    out = []
    for fs, fw, t in x["bad"]:
        if fs not in DAN:
            out.append(f"5つの文字の大きさ（14・16・18・20・24px）の外の大きさ {fs}px：{t}")
        if fw not in (400, 700):
            out.append(f"400・700 の外の太さ {fw}：{t}")
    for tag, fs, t in x["h"]:
        if tag not in MIDASHI:
            out.append(f"{tag} がある：{t}")
        elif fs != MIDASHI[tag]:
            out.append(f"{tag} の大きさが {fs}px：{t}")
    return out


def shurui(fn):
    """ページの種類（大きさ×太さ×色の組を数える単位）。"""
    if fn.startswith("ronten-"):
        return "論点のページ"
    return {"index.html": "トップページ", "sagasu.html": "論点を探す", gamen.ABOUT: "使い方"}.get(fn.split("#")[0], fn)


FS = re.compile(r"font-size\s*:\s*([^;}\"]+)")


# クリック済みのリンクの色（docs/design.md 5節。2026-12-02）：リンクを置かない地（名前を挙げて外す）
HOUMON_NOZOKU = {".ln-turn.kotae .role": "答弁の札（字だけ）", ".ln-kgo": "検索のボタン（button。リンクではない）",
                 ".ln-pbtn-shu": "印刷の窓の「印刷する」のボタン（button。リンクではない）"}
HOUMON_MIN = 4.5


def _akarusa(h):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def akarusa_hi(a, b):
    """2つの色（#RRGGBB）の明るさの比（WCAG の式）。"""
    x, y = _akarusa(a), _akarusa(b)
    return (max(x, y) + 0.05) / (min(x, y) + 0.05)


def css_kisoku(text):
    """CSS の字 → [(セレクタ, 中身)]（@media print の中は除く。ほかの @media の中は含む）。"""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    out, i = [], 0
    while True:
        j = text.find("{", i)
        if j < 0:
            return out
        sel = text[i:j].strip()
        if sel.startswith("@media"):
            dep, k = 1, j + 1
            while dep:
                dep += {"{": 1, "}": -1}.get(text[k], 0)
                k += 1
            if "print" not in sel:
                out += css_kisoku(text[j + 1:k - 1])
            i = k
            continue
        k = text.find("}", j)
        out.append((sel, text[j + 1:k]))
        i = k + 1


def houmon_kensa():
    """CSS の側で、クリック済みのリンクの色を確認する → (表の行の並び [(地の指定, 地の色, 比, 扱い)], 問題の並び)。
    地の色の指定ごとに、クリック済みの色との明るさの比を出し、HOUMON_MIN 未満の地（HOUMON_NOZOKU を除く）には、
    その地の指定に :visited を足した指定（「地 a:visited」か「地:visited」）があることを確認する。"""
    A = dict(gamen.atai())
    srcs = []
    for p in (gamen.KIHON_PATH, gamen.CSS_PATH, gamen.SAGASU_TPL):
        with open(p, encoding="utf-8") as f:
            t = f.read()
        if p.endswith(".html"):
            t = "\n".join(re.findall(r"<style>(.*?)</style>", t, re.S))
        srcs += css_kisoku(t)

    def iro(v):
        v = v.strip()
        m = re.fullmatch(r"var\((--ln-[a-z0-9-]+)\)", v)
        v = A.get(m.group(1), "") if m else v
        return v if re.fullmatch(r"#[0-9A-Fa-f]{3}(?:[0-9A-Fa-f]{3})?", v) else None
    houmon = {iro(m.group(1)) for sel, body in srcs if any(x.strip() == "a:visited" for x in sel.split(","))
              for m in [re.search(r"(?:^|;)\s*color:\s*([^;]+)", body)] if m}
    houmon.discard(None)
    mondai = []
    if len(houmon) != 1:
        return [], [f"a:visited の色の指定が1つでない：{sorted(houmon)}"]
    hc = houmon.pop()
    sels = {x.strip() for sel, _ in srcs for x in sel.split(",")}
    rows, seen = [], set()
    for sel, body in srcs:
        m = re.search(r"background(?:-color)?:\s*([^;]+)", body)
        c = iro(m.group(1).split()[0]) if m else None
        if not c:
            continue
        for x in (y.strip() for y in sel.split(",")):
            if (x, c) in seen or x.endswith(":hover"):
                continue
            seen.add((x, c))
            hi = akarusa_hi(hc, c)
            if hi >= HOUMON_MIN:
                rows.append((x, c, hi, "クリック済みの色のまま"))
            elif x in HOUMON_NOZOKU:
                rows.append((x, c, hi, "対象外：" + HOUMON_NOZOKU[x]))
            else:
                ok = f"{x} a:visited" in sels or f"{x}:visited" in sels
                rows.append((x, c, hi, "クリック前と同じ色にする指定あり" if ok else "指定が無い"))
                if not ok:
                    mondai.append(f"地 {x}（{c}）とクリック済みの色 {hc} の比 {hi:.2f}。{x} a:visited の指定が無い")
    for x in (".ln-bar", ".ln-foot"):
        if f"{x} a:visited" not in sels:
            mondai.append(f"{x} a:visited の指定が無い")
    return rows, mondai


def moji_ookisa(d, files):
    """文字の大きさの静的な検査 → 問題の並び。ページの中の <style> と style 属性と、ページが読む CSS のファイルの font-size が、
    5節の値の表の文字の大きさの変数（--ln-fs…）か inherit で、その変数の値が 14px 以上であること。"""
    atai = dict(gamen.atai())
    out = []
    for k, v in atai.items():
        if k.startswith("--ln-fs"):
            m = re.fullmatch(r"(\d+)px", v)
            if not m or int(m.group(1)) < 14:
                out.append(f"docs/design.md 5節の {k} の値が 14px 以上の px でない：{v}")
        if k.startswith("--ln-pfs"):
            m = re.fullmatch(r"(\d+(?:\.\d+)?)pt", v)
            if not m or float(m.group(1)) < PFS_MIN:
                out.append(f"docs/design.md 5節の {k} の値が {PFS_MIN}pt 以上の pt でない：{v}")
    css = {}
    for fn in files:
        with open(os.path.join(d, fn), encoding="utf-8") as f:
            h = f.read()
        texts = re.findall(r"<style>(.*?)</style>", h, re.S) + re.findall(r'\sstyle="([^"]*)"', h)
        for u in re.findall(r'<link [^>]*href="([^"]+\.css)"', h):
            if u not in css:
                with open(os.path.join(d, u), encoding="utf-8") as f:
                    css[u] = f.read()
        # ページの中の <style> も、@media print の中では印刷の文字の大きさ（--ln-pfs…）を使ってよい（分野の表示の印刷。2026-12-03）
        for x in texts:
            gamen_bu, insatsu_bu = print_wakeru(x)
            out += [f"{fn}：font-size:{v}" for v in FS.findall(gamen_bu) if not ok_fs(v, atai)]
            out += [f"{fn}：font-size:{v}" for v in FS.findall(insatsu_bu) if not ok_fs(v, atai, insatsu=True)]
    for u, x in css.items():
        out += [f"{u}：font-size:{v}" for v in FS.findall(x) if not ok_fs(v, atai, insatsu=True)]
        # 印刷の文字の大きさ（--ln-pfs…）は、@media print の中か、表の幅を測る間（.ln-sokutei）だけに使う
        out += [f"{u}：印刷の文字の大きさを画面で使っている {sel}" for sel, body in css_kisoku(x)
                if "--ln-pfs" in body and ".ln-sokutei" not in sel]
    return out


def print_wakeru(text):
    """CSS の字 → (@media print の外の字, @media print の中の字)。注は除く。"""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    soto, naka, i = [], [], 0
    for m in re.finditer(r"@media[^{]*print[^{]*\{", text):
        if m.start() < i:
            continue
        dep, k = 1, m.end()
        while dep and k < len(text):
            dep += {"{": 1, "}": -1}.get(text[k], 0)
            k += 1
        soto.append(text[i:m.start()])
        naka.append(text[m.end():k - 1])
        i = k
    soto.append(text[i:])
    return "".join(soto), "".join(naka)


PFS_MIN = 7  # 印刷の文字の大きさの下限（pt。docs/design.md 5節の「印刷の文字の大きさ」）


def ok_fs(v, atai, insatsu=False):
    """font-size の値が、5節の文字の大きさの変数（--ln-fs…。insatsu のときは印刷の --ln-pfs… も）か inherit か。"""
    v = re.sub(r"\s*!important$", "", v.strip())
    if v == "inherit":
        return True
    m = re.fullmatch(r"var\((--ln-p?fs[a-z0-9-]*)\)" if insatsu else r"var\((--ln-fs[a-z0-9-]*)\)", v)
    return bool(m) and m.group(1) in atai


# 使い方のページの画像と番号の印（docs/design.md 4節の「使い方」。2026-12-02）：印が画像からはみ出していないか、印どうしが重なって
# いないか、見えているか
JS_TSUKAI = """(ji) => {const out={n:0,soto:[],kasanari:[],mienai:[],moji:[]};
 document.querySelectorAll('.ln-tgw').forEach(w=>{const im=w.querySelector('img').getBoundingClientRect();
  const ms=[...w.querySelectorAll('.ln-tm')].map(m=>[m.textContent,m.getBoundingClientRect(),getComputedStyle(m)]);
  ms.forEach(([t,r,cs])=>{out.n++;if(cs.display==='none'||cs.visibility==='hidden'||r.width<14)out.mienai.push(t);
   if(r.left<im.left-1||r.top<im.top-1||r.right>im.right+1||r.bottom>im.bottom+1)out.soto.push(w.querySelector('img').getAttribute('src')+' '+t);
   const src=w.querySelector('img').getAttribute('src');
   (ji[src]||[]).forEach(q=>{const a=im.left+q[0]/100*im.width,b=im.top+q[1]/100*im.height,c=im.left+q[2]/100*im.width,d=im.top+q[3]/100*im.height;
    if(r.left<c&&a<r.right&&r.top<d&&b<r.bottom&&!out.moji.includes(src+' '+t))out.moji.push(src+' '+t);});});
  for(let i=0;i<ms.length;i++)for(let j=i+1;j<ms.length;j++){const a=ms[i][1],b=ms[j][1];
   if(a.left<b.right&&b.left<a.right&&a.top<b.bottom&&b.top<a.bottom)out.kasanari.push(w.querySelector('img').getAttribute('src')+' '+ms[i][0]+ms[j][0]);}});
 return out;}"""


def tsukai_kakunin(b, d, habas):
    """使い方のページ：幅ごとに、番号の印が画像からはみ出さず、重ならないこと（印刷の形でも見えること）。幅 1280px で、印が
    撮った画面の中の字と部品（ichi.json の ji）に重ならないこと（ほかの幅は数を表示する）。後半の節は初めはたたみ、
    # で指すとその節だけが開くこと。→ 問題の並び"""
    out = []
    url = "file://" + os.path.join(d, gamen.ABOUT)
    import gamen_tsukai as gt
    ji = {v["file"]: v.get("ji", []) for v in gt.yomu_ichi(d)["gazo"].values()}
    for w in habas:
        for media in ("screen", "print"):
            pg = b.new_page(viewport={"width": w, "height": 900})
            pg.emulate_media(media=media)
            pg.goto(url)
            pg.evaluate("document.querySelectorAll('img[loading=lazy]').forEach(i=>i.loading='eager')")
            pg.wait_for_function("[...document.images].every(i=>i.complete&&i.naturalWidth>0)", timeout=20000)
            x = pg.evaluate(JS_TSUKAI, ji)
            print(f"{gamen.ABOUT} 幅{w}（{media}）：番号の印 {x['n']}、画像の外 {len(x['soto'])}、重なり {len(x['kasanari'])}、"
                  f"見えない {len(x['mienai'])}、画面の字に重なる {len(x['moji'])}" + (f" {x['moji']}" if x["moji"] and w < 1280 else ""))
            if w >= 1280:
                out += [f"{gamen.ABOUT} 幅{w}（{media}）：印が画面の字に重なる {y}" for y in x["moji"]]
            out += [f"{gamen.ABOUT} 幅{w}（{media}）：印が画像の外 {y}" for y in x["soto"]]
            out += [f"{gamen.ABOUT} 幅{w}（{media}）：印が重なる {y}" for y in x["kasanari"]]
            out += [f"{gamen.ABOUT} 幅{w}（{media}）：印が見えない {y}" for y in x["mienai"]]
            if not x["n"]:
                out.append(f"{gamen.ABOUT} 幅{w}（{media}）：番号の印が無い")
            pg.close()
    pg = b.new_page(viewport={"width": 1280, "height": 900})
    js = "[...document.querySelectorAll('details.ln-abd')].filter(x=>x.open).map(x=>x.id)"
    pg.goto(url)
    if pg.evaluate(js):
        out.append(f"{gamen.ABOUT}：後半の節に、初めから開いているものがある {pg.evaluate(js)}")
    for i in ("s-kensaku", "s-renraku"):
        pg.goto("about:blank")
        pg.goto(url + "#" + i)
        got = pg.evaluate(js)
        print(f"{gamen.ABOUT}#{i}：開いた節 {got}")
        if got != [i]:
            out.append(f"{gamen.ABOUT}#{i} で開いた節が {got}")
    pg.close()
    return out


# 基本施策の領域の中身は、帯の見出し（.ln-sech）の下の枠（.ln-secb）の中（docs/design.md 4節の「画面の組み方の見直し」。2026-12-04 の案）
JS_NARABI = """()=>{const v=document.querySelector('#view section.ln-box:not(.ln-soan) > .ln-secb');const out=[];
  const ids=el=>[...el.querySelectorAll(':scope > li > a.namae')].map(a=>[decodeURIComponent(a.getAttribute('href').replace(/^ronten-|\\.html$/g,'')),a.textContent]);
  for(const el of v.children){
    if(el.matches('div.ln-zentai'))out.push(['j',el.querySelector(':scope > .zh > h3').textContent,ids(el.querySelector(':scope > ul.ln-jishin')),'']);
    else if(el.matches('ol.ln-rows'))out.push(['p','',ids(el),'']);
    else if(el.matches('details.ln-grp'))out.push(['d',el.querySelector('summary .namae').textContent,ids(el.querySelector('ol.ln-rows')),
      el.querySelector('summary .ln-hosoku').textContent]);}
  return out;}"""


# 基本施策の領域の中の開け閉めの見出しが、初めに開いているか（並びの順。docs/design.md 4節の「基本施策の中の順」。2026-12-13）
# 分野の目標の字の所（docs/design.md 4節の分野の表示。2026-12-13）：見えているか、字、件数の行の下で基本施策の領域より上か、横にはみ出さないか
JS_MEZASU = """()=>{const m=document.querySelector('#mezasu');if(!m)return null;const r=m.getBoundingClientRect();
  const k=document.querySelector('#kazurow').getBoundingClientRect();const v=document.querySelector('#kihon-h');const vt=v?v.getBoundingClientRect().top:null;
  return {mie:!m.hidden&&r.height>0,ji:m.innerText,ue:r.top>=k.bottom-1,shita:vt===null||r.bottom<=vt,
          hami:document.documentElement.scrollWidth>document.documentElement.clientWidth+1}}"""
JS_AKE = """()=>[...document.querySelectorAll('#view section.ln-box:not(.ln-soan) > .ln-secb > details.ln-grp')].map(d=>d.open)"""


# 分野の表示の右の本文の領域の並び（素案の案内の位置。docs/design.md 4節の「分野の表示」。2026-12-03）
JS_RYOIKI = """()=>{const v=document.querySelector('#view');const ab=document.querySelector('#about');
  return [[...v.children].map(e=>e.classList.contains('ln-soan')?'soan':e.classList.contains('ln-kanren')?'kanren':e.querySelector('#kihon-h')?'kihon':e.tagName),
    !!(v.compareDocumentPosition(ab)&Node.DOCUMENT_POSITION_FOLLOWING)];}"""


JS_SONOTA = """()=>{const t=el=>el?el.firstChild.textContent:null;
  return [t(document.querySelector('#kihon-h')),t(document.querySelector('#sidenav a[data-kihon][aria-current]')),
    (t(document.querySelector('#sidesum .ln-side-ima'))||'').replace(/ \\S+$/,'')];}"""


def narabi_kakunin(b, d):
    """分野の表示の基本施策の中の順（上の 7）。→ 問題の並び。"""
    import gamen_kensa as gk
    G = gamen.Data()
    K = G.K
    with open(os.path.join(d, "sagasu.html"), encoding="utf-8") as f:
        D = gk.sagasu_data(f.read())
    N = gk.kihon_narabi(D)
    out = []
    pg = b.new_page(viewport={"width": 1280, "height": 900})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("file://" + os.path.join(d, "sagasu.html"))
    pg.wait_for_timeout(200)
    n_bloc = n_kihon = n_soan = n_ake = 0
    # 分野の目標の字の所：34の分野で、幅 1280 と 390 で見え、件数の行の下・基本施策の領域の上にあり、はみ出さない。検索結果と初めの表示では見えない
    n_mz = 0
    mz_ari = {y["no"]: y.get("mz") for h in D["taikei"] for y in h["b"]}
    midashi = K.bun("bunya-mezasu-midashi")
    for w in (1280, 390):
        pg.set_viewport_size({"width": w, "height": 900})
        for no, mz in mz_ari.items():
            pg.evaluate("h=>{location.hash=h;}", "#b=" + quote(no))
            pg.wait_for_timeout(20)
            r = pg.evaluate(JS_MEZASU)
            if not mz or not r or not r["mie"] or not r["ji"].startswith(midashi) or not r["ue"] or not r["shita"] or r["hami"]:
                out.append(f"分野の表示 {no}（幅 {w}）：分野の目標の字の所が {r}（データ {'あり' if mz else '無し'}）")
            else:
                n_mz += 1
        for h in ("#q=" + quote("公民館"), ""):
            pg.evaluate("h=>{location.hash=h;}", h or "#")
            pg.wait_for_timeout(50)
            r = pg.evaluate(JS_MEZASU)
            if r and r["mie"]:
                out.append(f"表示 {h or '初め'}（幅 {w}）：分野の目標の字の所が見えている")
    pg.set_viewport_size({"width": 1280, "height": 900})
    for (no, code), x in N.items():
        if not x["ids"]:
            continue
        n_kihon += 1
        pg.evaluate("h=>{location.hash=h;}", "#b=" + quote(no) + "&k=" + quote(code))
        pg.wait_for_timeout(20)
        got = pg.evaluate(JS_NARABI)
        ake = pg.evaluate(JS_AKE)
        ji = pg.evaluate(JS_SONOTA)
        ry, ab_ato = pg.evaluate(JS_RYOIKI)
        soan_ari = "so" in next(y for h in D["taikei"] for y in h["b"] if y["no"] == no)
        want = ["kihon"] + (["kanren"] if "kanren" in ry else []) + (["soan"] if soan_ari else [])
        if ry != want or not ab_ato:
            out.append(f"分野の表示 {no} {code}：右の本文の領域の並びが {ry}（{want} でない）か、「このページについて」が後ろに無い")
        n_soan += soan_ari
        sb = K.bun("sagasu-sonota-bunya")
        if code == "x":
            st = K.bun("sagasu-sonota-bunya-tatami")
            if ji != [sb, sb, st]:
                out.append(f"分野の表示 {no} {code}：h2・左のメニューの選んでいる行・たたんだ欄の見出しの字が {ji}（{[sb, sb, st]} でない）")
        elif sb in ji:
            out.append(f"分野の表示 {no} {code}：基本施策の所に {sb} がある（{ji}）")
        bloc = x["bloc"]
        guru = [t for t in bloc if t[0] != "j"]
        exp = []
        for t, n, v in bloc:
            if t == "j":
                exp.append(("j", K.bun("sagasu-kihon-zentai"), v, ""))
            elif len(guru) == 1 and t == "s" and len(bloc) == 1:
                exp.append(("p", "", v, ""))
            else:
                name = {"k": lambda: K.bun("sagasu-keikaku-ronten", keikaku=n), "g": lambda: D["M"][n]["n"],
                        "s": lambda: K.bun("sagasu-sonota")}[t]()
                exp.append(("d", name, v, K.bun("gamen-kazu", n=f"{len(v):,}")))
        n_bloc += len(exp)
        gk_ = [(a, n, [i for i, _ in v], c) for a, n, v, c in got]
        ex_ = [(a, n, v[:len(g[2])] if g else v, c) for (a, n, v, c), g in zip(exp, gk_ + [None] * len(exp))]
        if [(a, n, c) for a, n, _, c in gk_] != [(a, n, c) for a, n, _, c in ex_] or any(g[2] != e[2] for g, e in zip(gk_, ex_)) \
                or any(len(g[2]) < min(len(e[2]), 12) for g, e in zip(gk_, exp)):
            out.append(f"分野の表示 {no} {code}：並びが kihon_narabi と違う（表示 {[(a, n, len(v)) for a, n, v, _ in gk_]}、"
                       f"決まり {[(a, n, len(v)) for a, n, v, _ in exp]}）")
        # 見出しが基本施策の全体とそのほかだけの基本施策は、そのほかを開いて出し、ほかの開け閉めは閉じて出す（2026-12-13）
        kinds = [t for t, _, _ in bloc]
        ake_k = [kinds == ["j", "s"] and t == "s" for t, _, _ in bloc if t != "j" and not (len(guru) == 1 and t == "s" and len(bloc) == 1)]
        n_ake += sum(ake)
        if ake != ake_k:
            out.append(f"分野の表示 {no} {code}：開け閉めの初めの状態が {ake}（{ake_k} でない）")
        for (a, _n, v, c), (t, n, _v) in zip(got, bloc):
            if t == "k" and any(nm.endswith(K.bun("ronten-keikaku", keikaku=n)) for _, nm in v):
                out.append(f"分野の表示 {no} {code}：計画の見出し「{n}」の中の論点の名前に、計画の名前を添えている")
    pg.close()
    print(f"分野の表示の基本施策の中の順：基本施策 {n_kihon}、見出しと行のまとまり {n_bloc}、違うもの {len(out)}、エラー {len(errs)}。"
          f"素案の案内を、関連するほかの分野の下で確認した表示 {n_soan}。初めに開いている「そのほか」{n_ake}。"
          f"分野の目標の字の所を確認した表示 {n_mz}（34の分野、幅 1280 と 390）")
    return out + [f"分野の表示：{e}" for e in errs]


def waku_kakunin(b, d):
    """共通の枠の動き（docs/design.md 4節の「共通の枠」「上の帯と検索の欄」）→ 問題の並び。"""
    out = []
    F = lambda x: "file://" + os.path.join(d, x)  # noqa: E731
    u = F("ronten-b34-k1.html")
    # 幅 1280px：左のメニューが下へ進めても残る
    pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.goto(u)
    pg.wait_for_timeout(200)
    r0 = pg.evaluate("(()=>{const s=document.querySelector('.ln-side');return [s.open,getComputedStyle(s).position]})()")
    pg.evaluate("window.scrollTo(0, 1500)")
    pg.wait_for_timeout(200)
    r1 = pg.evaluate("""(()=>{const r=document.querySelector('.ln-side nav').getBoundingClientRect();
      const c=document.querySelector('.ln-side a[aria-current]');return [Math.round(r.top),Math.round(r.bottom),window.scrollY,c?c.getAttribute('href'):'']})()""")
    print(f"左のメニュー（幅1280）：開いている {r0[0]}、position {r0[1]}、下へ進めたあとの上端 {r1[0]}px（scrollY {r1[2]}）、いまの領域 {r1[3]}")
    if not (r0[0] and r0[1] == "sticky" and 0 <= r1[0] <= 120 and r1[2] > 1000):
        out.append(f"左のメニューが下へ進めても残っていない {r0} {r1}")
    # 論点のページ：上の帯の「検索」のボタンで欄が開き、Esc で閉じ、もう一度開いて検索できる
    k0 = pg.evaluate("[document.getElementById('ln-bpanel').hidden, document.querySelector('.ln-bbtn').getAttribute('aria-expanded')]")
    pg.click(".ln-bbtn")
    k1 = pg.evaluate("[document.getElementById('ln-bpanel').hidden, document.activeElement.id]")
    pg.keyboard.press("Escape")
    k2 = pg.evaluate("[document.getElementById('ln-bpanel').hidden, document.activeElement.className]")
    pg.click(".ln-bbtn")
    pg.fill("#bq", "公民館")
    pg.press("#bq", "Enter")
    pg.wait_for_timeout(1500)
    k3 = pg.evaluate("[decodeURIComponent(location.hash), document.querySelector('#q').value, document.querySelectorAll('#view .ln-rows>li').length, document.querySelector('#dai').textContent]")
    print(f"論点のページの「検索」のボタン：初め {k0}、押す {k1}、Esc {k2}、検索 {k3}")
    if k0 != [True, "false"] or k1 != [False, "bq"] or k2 != [True, "ln-bbtn"] or k3[0] != "#q=公民館" or k3[1] != "公民館" or not k3[2]:
        out.append(f"論点のページの検索のボタンの動きが違う {k0} {k1} {k2} {k3}")
    # 検索結果で、言葉を直して検索し直す。左のメニューで分野を選んで絞り込む
    pg.fill("#q", "学童保育")
    pg.press("#q", "Enter")
    pg.wait_for_timeout(800)
    s1 = pg.evaluate("""[decodeURIComponent(location.hash), document.querySelector('#dai').textContent, document.querySelectorAll('#view .ln-rows>li').length,
      document.querySelectorAll('#sidenav li a').length, !document.querySelector('#narabi').hidden, document.querySelector('.ln-bbtn').hidden]""")
    pg.click("#sidenav li a")
    pg.wait_for_timeout(500)
    s2 = pg.evaluate("""[decodeURIComponent(location.hash), document.querySelectorAll('#view .ln-rows>li').length,
      document.querySelector('#hosoku').textContent, !!document.querySelector('#sidenav a[aria-current]')]""")
    print(f"検索し直す「学童保育」：{s1}、分野で絞り込み：{s2}")
    if s1[0] != "#q=学童保育" or not s1[1].startswith("「学童保育」の検索結果") or not s1[2] or not s1[3] or not s1[4] or not s1[5] \
            or not s2[0].startswith("#q=学童保育&b=") or not s2[1] or not s2[3]:
        out.append(f"検索結果で検索し直す、分野での絞り込みが違う {s1} {s2}")
    # 印刷の形：上の帯と左のメニューと検索の欄を出さない
    pg.emulate_media(media="print")
    pr = pg.evaluate("['.ln-bar','.ln-side','#f'].map(x=>getComputedStyle(document.querySelector(x)).display)")
    print(f"印刷の形（検索のページ）：上の帯・左のメニュー・検索の欄 {pr}")
    if pr != ["none", "none", "none"]:
        out.append(f"印刷の形で上の帯か左のメニューか検索の欄が出る {pr}")
    pg.close()
    # 分野の表示：本文の欄は無く、上の帯の「検索」のボタンから検索できる
    pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.goto(F("sagasu.html") + "#b=" + quote("②"))
    pg.wait_for_timeout(300)
    b0 = pg.evaluate("[document.querySelector('#f').hidden, document.querySelector('.ln-bbtn').hidden]")
    pg.click(".ln-bbtn")
    pg.fill("#bq", "給食")
    pg.press("#bq", "Enter")
    pg.wait_for_timeout(800)
    b1 = pg.evaluate("[decodeURIComponent(location.hash), document.querySelectorAll('#view .ln-rows>li').length, document.querySelector('#f').hidden]")
    print(f"分野の表示の「検索」のボタン：初め（本文の欄が隠れている、ボタンが隠れている）{b0}、検索 {b1}")
    if b0 != [True, False] or b1[0] != "#q=給食" or not b1[1] or b1[2]:
        out.append(f"分野の表示の検索のボタンの動きが違う {b0} {b1}")
    pg.close()
    # トップページ：本文の欄から検索できる。上の帯に検索のボタンが無い
    pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.goto(F("index.html"))
    t0 = pg.evaluate("[document.querySelectorAll('.ln-bar .ln-bbtn').length, Math.round(document.querySelector('#q').getBoundingClientRect().height)]")
    pg.fill("#q", "学童保育")
    pg.press("#q", "Enter")
    pg.wait_for_timeout(1000)
    t1 = pg.evaluate("[decodeURIComponent(location.hash), document.querySelectorAll('#view .ln-rows>li').length]")
    print(f"トップページの検索の欄：上の帯のボタン {t0[0]}、欄の高さ {t0[1]}px、検索 {t1}")
    if t0[0] or t1[0] != "#q=学童保育" or not t1[1]:
        out.append(f"トップページの検索が違う {t0} {t1}")
    pg.close()
    # 例の論点の ID（sagasu-rei-4。2026-12-03 の依頼者の決定）：トップページの例と、検索のページの初めの表示の例を押すと、
    # その ID の論点が結果の先頭に出て、該当箇所が sagasu-fukumu-id の字になる。例の行の下に sagasu-rei-id の1行がある
    Kd = gamen.bs.read_design()
    rid_q, rid_t = Kd.bun("sagasu-rei-4-q"), Kd.bun("sagasu-rei-4")
    rei_id, fukumu_id = Kd.bun("sagasu-rei-id"), Kd.bun("sagasu-fukumu", why=Kd.bun("sagasu-fukumu-id"))
    for where, url, sel in (("トップページ", F("index.html"), ".ln-irei a"), ("検索のページの初めの表示", F("sagasu.html"), "#ichiran .ln-ex button")):
        pg = b.new_page(viewport={"width": 1280, "height": 900})
        pg.goto(url)
        pg.wait_for_timeout(300)
        e0 = pg.evaluate("""([sel])=>{const xs=[...document.querySelectorAll(sel)];const n=document.querySelector(sel).closest('p').nextElementSibling;
          return [xs.map(x=>x.textContent), n?n.textContent:'', n?getComputedStyle(n).fontSize:'', n?getComputedStyle(n).color:'',
            getComputedStyle(document.querySelector(sel)).fontSize]}""", [sel])
        pg.click(f"{sel}:last-of-type")
        pg.wait_for_timeout(1500)
        e1 = pg.evaluate("""()=>{const li=document.querySelector('#view .ln-rows>li');
          return [decodeURIComponent(location.hash), li?li.querySelector('a.namae').getAttribute('href'):'', li&&li.querySelector('.where')?li.querySelector('.where').textContent:'']}""")
        print(f"例の論点の ID（{where}）：例 {e0[0]}、下の行「{e0[1]}」（{e0[2]}・{e0[3]}。例の字 {e0[4]}）、押した先 {e1}")
        if e0[0][-1:] != [rid_t] or e0[1] != rei_id or e0[2] != e0[4] or e1[0] != "#q=" + rid_q \
                or e1[1] != f"ronten-{rid_q}.html" or e1[2] != fukumu_id:
            out.append(f"{where}の例の論点の ID が違う {e0} {e1}")
        pg.close()
    # 狭い幅：たたんだ欄が開く。上の帯に「検索」の字と「使い方」が見える
    for w in (360, 390):
        pg = b.new_page(viewport={"width": w, "height": 900})
        pg.goto(u)
        pg.wait_for_timeout(200)
        a = pg.evaluate("document.querySelector('.ln-side').open")
        pg.click(".ln-side>summary")
        z = pg.evaluate("""[document.querySelector('.ln-side').open, document.querySelector('.ln-side nav').getBoundingClientRect().height>0,
          (()=>{const r=document.querySelector('.ln-bbtn span').getBoundingClientRect();return r.width>0})(),
          (()=>{const r=document.querySelector('.ln-babout').getBoundingClientRect();return r.width>0&&r.right<=document.documentElement.clientWidth})()]""")
        print(f"幅{w}：たたんだ欄 {a} → {z[:2]}、上の帯の「検索」の字 {z[2]}、使い方 {z[3]}")
        if a or z != [True, True, True, True]:
            out.append(f"幅{w} の左のメニューか上の帯が違う {a} {z}")
        pg.close()
    # 検索のしかた（初めはたたみ、開いた中身は「項目｜内容」の行と例）。何も選んでいない検索のページの題
    pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.goto("file://" + os.path.join(d, "sagasu.html") + "#q=" + quote("学童保育"))
    pg.wait_for_timeout(500)
    h0 = pg.evaluate("[document.querySelector('#howto').open, document.querySelector('#howto').hidden]")
    pg.evaluate("document.querySelector('#howto').open=true")
    h1 = pg.evaluate("[document.querySelectorAll('#howto dt').length, document.querySelector('#howto').textContent.replace(/\\s+/g,'').length]")
    pg.goto("file://" + os.path.join(d, "sagasu.html"))
    pg.wait_for_timeout(300)
    pg.reload()
    pg.wait_for_timeout(300)
    t0 = pg.evaluate("[document.querySelector('#dai').textContent, document.title, document.querySelector('#ichiran').hidden, document.querySelector('#howto').hidden, document.querySelector('#f').hidden, document.querySelector('.ln-bbtn').hidden]")
    print(f"検索のしかた：初め 開いている {h0[0]}、開いた中身 {h1[0]}項目・{h1[1]}字。何も選んでいない検索のページ：{t0}")
    if h0 != [False, False] or h1[0] != 6 or h1[1] > 300 or t0[2] or not t0[3] or t0[4] or not t0[5] or "論点を探す" in t0[0] + t0[1]:
        out.append(f"検索のしかたか、何も選んでいない検索のページが違う {h0} {h1} {t0}")
    pg.close()
    return out


def erabu(d):
    """抜き取りの論点（25まで）。"""
    G = gamen.Data()
    out = []

    def add(i, why):
        if i and i not in [x for x, _ in out] and os.path.exists(os.path.join(d, f"ronten-{i}.html")) and len(out) < 25:
            out.append((i, why))
    for i in REI:
        add(i, "例")
    info = {}
    for p in glob.glob(os.path.join(d, "ronten-*.html")):
        i = os.path.basename(p)[len("ronten-"):-len(".html")]
        with open(p, encoding="utf-8") as f:
            h = f.read()
        info[i] = dict(qa=h.count('<article class="ln-qa">'), docs=len(re.findall(r'<ul class="ln-docl">(.*?)</ul>', h, re.S)[0].split("<li>")) - 1
                       if '<ul class="ln-docl">' in h else 0, shiryo='id="s-shiryo"' in h, size=len(h),
                       side=h.count("<li>", h.find('class="ln-side"'), h.find("</details>", h.find('class="ln-side"'))))
    ids = sorted(info)
    add(max(ids, key=lambda i: info[i]["side"]), "左のメニューの論点がいちばん多い")
    add(next((i for i in ids if info[i]["qa"] == 0 and not info[i]["shiryo"]), None), "質問と答弁も町の資料の記述も無い")
    add(next((i for i in ids if info[i]["qa"] == 0 and info[i]["shiryo"]), None), "町の資料の記述だけ")
    add(max(ids, key=lambda i: info[i]["docs"]), "資料がいちばん多い")
    add(next((i for i in ids if info[i]["docs"] > 12 and i not in [x for x, _ in out]), None), "資料が12を超える")
    add(max(ids, key=lambda i: info[i]["qa"]), "質問がいちばん多い")
    add(next((i for i in sorted(ids, key=lambda i: -info[i]["qa"]) if 100 < info[i]["qa"] and i not in [x for x, _ in out]), None),
        "質問が100を超える")
    add(max(ids, key=lambda i: info[i]["size"]), "いちばん大きいページ")
    for i in ids:
        r = G.jiko.get(i)
        if r and re.search(r"[「」（）()・〜～/／＋+&＆]", r["name"]):
            add(i, "名前に記号")
            break
    for i in ids:
        r = G.jiko.get(i)
        if r and r["jotai"] == "案":
            add(i, "案の論点")
            break
    for i in ids:
        r = G.jiko.get(i)
        if r and r["taikei"] and r["taikei"] != "nashi":
            add(i, "章立ての論点")
            break
    for i in ids:
        r = G.jiko.get(i)
        if r and not r["matome"]:
            add(i, "グループに分類されていない")
            break
    for i in ids[::max(1, len(ids) // 30)]:
        add(i, "順に抜き取り")
    return out


# 論点のページの印刷（docs/design.md 4節の「論点のページの印刷」。2026-12-03）
INSATSU_REI = ["hoiku02", "kokyo43", "b34-k1"]
INSATSU_MIHON = {"hoiku02": 22, "kokyo43": 73, "b34-k1": 59}  # 見本の PDF のページの数（2026-12-03。比較のために表示する）
MM = 96 / 25.4
# 印刷の形で、紙の幅（縦のページの本文の幅）からはみ出している要素（横のページの表と、はみ出しを許した表の中は除く）と、
# 横のページの表で、横の本文の幅からはみ出しているもの
JS_PR_OVER = """([tate,yoko]) => {const o=[],oy=[];const l0=document.querySelector('main').getBoundingClientRect().left;
 document.querySelectorAll('body *').forEach(e=>{const r=e.getBoundingClientRect();if(!r.width)return;
  if(e.closest('.ln-yoko,[data-ln-fit=c]')){if(e.closest('[data-ln-fit=b]')&&r.right-l0>yoko+1)oy.push(e.tagName);return;}
  if(r.right-l0>tate+1)o.push(e.tagName+'.'+e.className+' '+Math.round(r.right-l0));});
 return {n:o.length,over:o.slice(0,3),yoko:oy.length};}"""
# 印刷の終わり（docs/design.md 4節の「印刷の終わり」。2026-12-13）：印刷のメディアで、まとまり（.ln-prowari）が1つだけ見えていて、
# 見えているほかの要素（ページの上と下の欄を除く本文）のどれよりも下にある
JS_PR_OWARI = """() => {const vis=e=>getComputedStyle(e).display!=='none'&&e.getClientRects().length>0;
 const o=[...document.querySelectorAll('.ln-prowari')].filter(vis);if(o.length!==1)return ['ln-prowari の数 '+o.length];
 const top=o[0].getBoundingClientRect().top+window.scrollY;
 const shita=[...document.querySelectorAll('body *')].filter(e=>!o[0].contains(e)&&!e.contains(o[0])&&vis(e)&&e.getBoundingClientRect().height>0
   &&e.getBoundingClientRect().bottom+window.scrollY>top+1);
 return shita.slice(0,3).map(e=>'まとまりの下にある要素 '+e.tagName+'.'+e.className)}"""
JS_PR_MIENAI = """() => ['.ln-bar','.ln-side','#ln-insbtn','#ln-insp','.ln-foot','#s-about'].map(s=>{const e=document.querySelector(s);
 return [s,!e||getComputedStyle(e).display==='none'||!e.getClientRects().length]})"""


def insatsu_erabu(d):
    """印刷を確認する論点：INSATSU_REI と、印刷する領域の行がいちばん少ない論点（名前の順で最初）。"""
    best = None
    for p in sorted(glob.glob(os.path.join(d, "ronten-*.html"))):
        with open(p, encoding="utf-8") as f:
            n = f.read().count("data-ryoiki=")
        if best is None or n < best[0]:
            best = (n, os.path.basename(p)[len("ronten-"):-len(".html")])
    return INSATSU_REI + ([best[1]] if best and best[1] not in INSATSU_REI else [])


def insatsu_kakunin(b, d, pdf_dir=""):
    """印刷の確認 → 問題の並び。論点ごとに、(1) ボタンを押すと窓が開き、窓の中にフォーカスが移り、Esc で閉じてボタンに戻る。
    チェックを外した領域（最後の領域。「一般質問だけ」があれば、それも）が、印刷のメディアで見えない。(2) 印刷のメディアで、
    上の帯・左のメニュー・ボタン・窓・フッター・このページについてが見えない。(3) 全部を選んで「印刷する」を押したあとの形（junbi）で
    PDF を作り、ページの数を表示する（見本の数と並べる）。(4) 表ごとの扱いの数（そのまま、(a)、(b)、(c)）を表示する（(c) は止めない）。
    (5) 印刷のメディアで、紙の幅からはみ出している要素が無い（(b)(c) の表を除く。(b) の表は横の紙の幅で見る）。
    幅 390px と 1280px で、窓が画面の幅に収まること。window.print は呼ばない。pdf_dir があれば、PDF をそこに残す。"""
    import io
    mondai = []
    try:
        import pypdf
    except ImportError:
        pypdf = None
    tate = (gamen.PAPER["tate"] - 2 * gamen.PAPER["hidari"]) * MM
    yoko = (gamen.PAPER["yoko"] - 2 * gamen.PAPER["hidari"]) * MM
    for iid in insatsu_erabu(d):
        fn = f"ronten-{iid}.html"
        for w in (390, 1280):
            pg = b.new_page(viewport={"width": w, "height": 900})
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto("file://" + os.path.join(d, fn))
            pg.wait_for_timeout(100)
            r0 = pg.evaluate("""() => {const b=document.getElementById('ln-insbtn'),r=b.getBoundingClientRect();
              return [!b.hidden&&r.width>0, Math.round(r.height), Math.round(r.right), document.documentElement.clientWidth]}""")
            pg.click("#ln-insbtn")
            r1 = pg.evaluate("""() => {const p=document.getElementById('ln-insp'),r=p.getBoundingClientRect();
              return [p.open, p.contains(document.activeElement), Math.round(r.left), Math.round(r.right), document.documentElement.clientWidth,
               [...p.querySelectorAll('button')].map(x=>Math.round(x.getBoundingClientRect().height))]}""")
            pg.keyboard.press("Escape")
            r2 = pg.evaluate("[document.getElementById('ln-insp').open, document.activeElement && document.activeElement.id]")
            print(f"印刷 {fn} 幅{w}：ボタン（見える {r0[0]}、高さ {r0[1]}px）、窓（開いた {r1[0]}、中にフォーカス {r1[1]}、"
                  f"左右 {r1[2]}〜{r1[3]}px／{r1[4]}px、ボタンの高さ {r1[5]}）、Esc（閉じた {not r2[0]}、戻った先 {r2[1]}）、エラー {len(errs)}")
            if not r0[0] or r0[1] < 40 or r0[2] > r0[3] or not r1[0] or not r1[1] or r1[2] < 0 or r1[3] > r1[4] \
                    or min(r1[5]) < 40 or r2[0] or r2[1] != "ln-insbtn" or errs:
                mondai.append(f"印刷のボタンと窓 {fn} 幅{w}：{r0} {r1} {r2} {errs[:2]}")
            if w == 390:
                pg.close()
                continue
            # (1) チェックを外した領域が、印刷で見えない
            pg.click("#ln-insbtn")
            ids = pg.evaluate("[...document.querySelectorAll('#ln-insp input[data-ryoiki]')].map(x=>x.dataset.ryoiki)")
            off = ids[-1]
            pg.uncheck(f'#ln-insp input[data-ryoiki="{off}"]')
            ippan = pg.locator("#ln-insp input[data-ippan]").count() > 0
            if ippan:
                pg.check("#ln-insp input[data-ippan]")
            dis = pg.evaluate("document.querySelector('#ln-insp [data-ins=suru]').disabled")
            pg.evaluate("window.LN_INSATSU.junbi()")
            pg.emulate_media(media="print")
            x = pg.evaluate("""([off]) => {const s=document.getElementById(off);
              const vis=e=>e&&getComputedStyle(e).display!=='none'&&e.getClientRects().length>0;
              return [vis(s), [...document.querySelectorAll('article.ln-qa[data-shitsugi]')].filter(vis).length,
                [...document.querySelectorAll('.ln-keika .ln-k-shitsugi')].filter(vis).length]}""", [off])
            print(f"印刷 {fn}：{off} を外す（見える {x[0]}）、一般質問だけ {ippan}（議案への質疑のカードで見えるもの {x[1]}、"
                  f"経過の表の議案への質疑の欄で見えるもの {x[2]}）、「印刷する」を押せない {dis}")
            if x[0] or (ippan and (x[1] or x[2])) or dis:
                mondai.append(f"印刷する領域の選択 {fn}：{x} {dis}")
            # 全部を外すと「印刷する」を押せない
            pg.emulate_media(media="screen")
            pg.evaluate("window.LN_INSATSU.modosu()")
            pg.evaluate("document.querySelectorAll('#ln-insp input[data-ryoiki]').forEach(c=>{c.checked=false;c.dispatchEvent(new Event('change'))})")
            dis0 = pg.evaluate("document.querySelector('#ln-insp [data-ins=suru]').disabled")
            if not dis0:
                mondai.append(f"印刷 {fn}：チェックが無いのに「印刷する」を押せる")
            pg.close()
        # (2)〜(5)：全部を選んだ形
        pg = b.new_page(viewport={"width": round(tate), "height": 900})
        pg.goto("file://" + os.path.join(d, fn))
        pg.wait_for_timeout(100)
        n = pg.evaluate("window.LN_INSATSU.junbi()")
        pg.emulate_media(media="print")
        mienai = pg.evaluate(JS_PR_MIENAI)
        bad = [s for s, ok in mienai if not ok]
        bad += pg.evaluate(JS_PR_OWARI)
        ov = pg.evaluate(JS_PR_OVER, [tate, yoko])
        pdf = pg.pdf(prefer_css_page_size=True, print_background=True)
        if pdf_dir:
            with open(os.path.join(pdf_dir, f"insatsu-{iid}.pdf"), "wb") as f:
                f.write(pdf)
        np = len(pypdf.PdfReader(io.BytesIO(pdf)).pages) if pypdf else len(re.findall(rb"/Type\s*/Page[^s]", pdf))
        mh = INSATSU_MIHON.get(iid)
        print(f"印刷 {fn}：PDF {np} ページ" + (f"（見本 {mh}）" if mh else "") + f"、表 そのまま {n['sonomama']}・(a) {n['a']}・(b) {n['b']}・(c) {n['c']}、"
              f"紙の幅からのはみ出し {ov['n']}（横のページの表 {ov['yoko']}）、印刷で見えるもの {bad}")
        if bad or ov["n"] or ov["yoko"]:
            mondai.append(f"印刷の形 {fn}：見えるもの {bad}、はみ出し {ov['over']}、横のページの表 {ov['yoko']}")
        pg.close()
    return mondai


# 分野の表示の印刷（docs/design.md 4節の「分野の表示の印刷」。2026-12-03）
BUNYA_MIHON = {"①": 9}  # 見本の PDF のページの数（2026-12-03。比較のために表示する）
# 印刷の中身の本文：基本施策ごとの節の記号と、その中の論点の行（論点の ID）の並び
JS_BP_GYO = """() => [...document.querySelectorAll('#ln-prb section.ln-prk')].map(s=>[s.dataset.k,
 [...s.querySelectorAll('li > a.namae')].map(a=>decodeURIComponent(a.getAttribute('href').replace(/^ronten-|\\.html$/g,''))),
 [...s.querySelectorAll('li .ln-prid')].length])"""
# 印刷の中身の基本施策の節ごとの、小見出し「基本施策の全体」（sagasu-kihon-zentai）の字と、その下の論点（2026-12-13）
JS_BP_ZENTAI = """() => [...document.querySelectorAll('#ln-prb section.ln-prk')].map(s=>[s.dataset.k,
 [...s.querySelectorAll('.ln-zentai')].map(z=>[z.querySelector(':scope > .zh > h3').textContent,
 [...z.querySelectorAll('li > a.namae')].map(a=>decodeURIComponent(a.getAttribute('href').replace(/^ronten-|\\.html$/g,'')))])])"""
JS_BP_MIENAI = """() => ['.ln-bar','.ln-side','#ln-insbtn','#ln-insp','.ln-foot','#about','#view','.ln-kanren','.ln-soan','.ln-kazurow',
 '.ln-totop'].map(s=>{const e=document.querySelector(s);return [s,!e||getComputedStyle(e).display==='none'||!e.getClientRects().length]})"""
JS_BP_GAMEN = """() => [document.getElementById('view').innerHTML,document.getElementById('sidenav').innerHTML,document.body.className,
 document.getElementById('ln-prb').innerHTML,document.getElementById('ln-prhead').innerHTML,document.title,document.getElementById('dai').textContent,
 getComputedStyle(document.getElementById('view')).display]"""


def bunya_insatsu_kakunin(b, d, pdf_dir=""):
    """分野の表示の印刷の確認 → 問題の並び。分野①、論点のいちばん多い分野、いちばん少ない分野で、(1) 幅 390・1280px でリンクが見えて
    （高さ 40px 以上、画面の幅の中）、押すと窓が開き、窓の中にフォーカスが移り、窓が画面の幅に収まり、Esc で閉じてリンクに戻る。
    (2) 「この分野の全部」の準備（junbi）のあと、印刷の中身の基本施策の節の並びと、節ごとの論点の行の並びが、tools/gamen.py の
    kihon_narabi（基本施策ごとの延べ）と同じで、どの行にも論点の ID がある。(3) 「いま表示している基本施策だけ」で、その基本施策の行だけ。
    (4) 印刷のメディアで、上の帯・左のメニュー・リンク・窓・フッター・このページについて・画面の分野の表示・関連するほかの分野・素案の
    案内・件数の行が見えず、紙の幅からはみ出す要素が無い。(5) PDF のページの数を表示する。(6) 検索結果の表示にはリンクが出ず、
    準備をしても何もしない。(7) 準備のあとに戻す（modosu）と、画面（分野の表示、左のメニュー、body の class、印刷だけの欄、題）が前と同じ。
    1つのファイルに収めた形（sagasu-hitotsu.html）でも、分野①の行の並びが同じ。window.print は呼ばない。"""
    import io
    import gamen_kensa as gk
    try:
        import pypdf
    except ImportError:
        pypdf = None
    with open(os.path.join(d, "sagasu.html"), encoding="utf-8") as f:
        D = gk.sagasu_data(f.read())
    N = gk.kihon_narabi(D)
    K = gamen.Data().K
    tate = (gamen.PAPER["tate"] - 2 * gamen.PAPER["hidari"]) * MM
    yoko = (gamen.PAPER["yoko"] - 2 * gamen.PAPER["hidari"]) * MM
    kazu = {}
    for (no, code), x in N.items():
        kazu.setdefault(no, set()).update(x["ids"])
    oi = max(kazu, key=lambda n: (len(kazu[n]), n))
    sukunai = min(kazu, key=lambda n: (len(kazu[n]), n))
    mondai = []

    def kitai(no, codes=None):
        secs = [(c, [i for _, _, v in x["bloc"] for i in v]) for (n, c), x in N.items() if n == no and (c != "x" or x["ids"])]
        secs = [s for s in secs if s[0] != "x"] + [s for s in secs if s[0] == "x"]
        return [s for s in secs if codes is None or s[0] in codes]

    for no in dict.fromkeys(["①", oi, sukunai]):
        url = "file://" + os.path.join(d, "sagasu.html") + "#b=" + quote(no)
        for w in (390, 1280):
            pg = b.new_page(viewport={"width": w, "height": 900})
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(url)
            pg.wait_for_timeout(200)
            r0 = pg.evaluate("""() => {const b=document.getElementById('ln-insbtn'),r=b.getBoundingClientRect();
              return [!b.hidden&&r.width>0, Math.round(r.height), Math.round(r.right), document.documentElement.clientWidth]}""")
            pg.click("#ln-insbtn")
            r1 = pg.evaluate("""() => {const p=document.getElementById('ln-insp'),r=p.getBoundingClientRect();
              return [p.open, p.contains(document.activeElement), Math.round(r.left), Math.round(r.right), document.documentElement.clientWidth,
               [...p.querySelectorAll('button')].map(x=>Math.round(x.getBoundingClientRect().height)),
               document.getElementById('ln-hani-zen').textContent, document.getElementById('ln-hani-kihon').textContent]}""")
            pg.keyboard.press("Escape")
            r2 = pg.evaluate("[document.getElementById('ln-insp').open, document.activeElement && document.activeElement.id]")
            print(f"分野の表示の印刷 {no} 幅{w}：リンク（見える {r0[0]}、高さ {r0[1]}px）、窓（開いた {r1[0]}、中にフォーカス {r1[1]}、"
                  f"左右 {r1[2]}〜{r1[3]}px／{r1[4]}px、ボタンの高さ {r1[5]}、範囲の補足「{r1[6]}」「{r1[7]}」）、"
                  f"Esc（閉じた {not r2[0]}、戻った先 {r2[1]}）、エラー {len(errs)}")
            if not r0[0] or r0[1] < 40 or r0[2] > r0[3] or not r1[0] or not r1[1] or r1[2] < 0 or r1[3] > r1[4] \
                    or min(r1[5]) < 40 or r2[0] or r2[1] != "ln-insbtn" or errs or not r1[6] or not r1[7]:
                mondai.append(f"分野の表示の印刷のリンクと窓 {no} 幅{w}：{r0} {r1} {r2} {errs[:2]}")
            pg.close()
        # (2)(4)(5)(7)：この分野の全部
        pg = b.new_page(viewport={"width": round(tate), "height": 900})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(url)
        pg.wait_for_timeout(200)
        mae = pg.evaluate(JS_BP_GAMEN)
        n = pg.evaluate("window.LN_INSATSU.junbi()")
        got = pg.evaluate(JS_BP_GYO)
        exp = kitai(no)
        nobe = sum(len(v) for _, v in exp)
        if [(c, v) for c, v, _ in got] != exp or any(len(v) != m for _, v, m in got):
            mondai.append(f"分野の表示の印刷 {no}：印刷の中身の行が kihon_narabi と違う（印刷 {[(c, len(v)) for c, v, _ in got]}、"
                          f"決まり {[(c, len(v)) for c, v in exp]}）")
        zen = pg.evaluate(JS_BP_ZENTAI)
        zk = [(c, [[K.bun("sagasu-kihon-zentai"), v] for t, _, v in x["bloc"] if t == "j"])
              for c, _ in exp for (n, c2), x in N.items() if n == no and c2 == c]
        if [(c, z) for c, z in zen] != zk:
            mondai.append(f"分野の表示の印刷 {no}：小見出し「基本施策の全体」と、その下の論点が kihon_narabi と違う（印刷 {zen}、決まり {zk}）")
        ids = {i for _, v, _ in got for i in v}
        if ids != kazu[no]:
            mondai.append(f"分野の表示の印刷 {no}：印刷の中身の論点の集まりが、分野の論点と違う（{len(ids)} と {len(kazu[no])}）")
        pg.emulate_media(media="print")
        mienai = pg.evaluate(JS_BP_MIENAI)
        bad = [s for s, ok in mienai if not ok]
        bad += pg.evaluate(JS_PR_OWARI)
        # 分野の目標の字の所は、印刷の1ページめの頭（題の下、論点の一覧の前）に出す（2026-12-13）
        mz = pg.evaluate("""()=>{const m=document.getElementById('mezasu'),p=document.getElementById('ln-prhead');
          return !m.hidden&&m.getBoundingClientRect().height>0&&m.getBoundingClientRect().bottom<=p.getBoundingClientRect().top+1}""")
        if not mz:
            mondai.append(f"分野の表示の印刷 {no}：分野の目標の字の所が、印刷で論点の一覧の前に見えない")
        ov = pg.evaluate(JS_PR_OVER, [tate, yoko])
        pdf = pg.pdf(prefer_css_page_size=True, print_background=True)
        if pdf_dir:
            with open(os.path.join(pdf_dir, f"bunya-insatsu-{no}.pdf"), "wb") as f:
                f.write(pdf)
        np = len(pypdf.PdfReader(io.BytesIO(pdf)).pages) if pypdf else len(re.findall(rb"/Type\s*/Page[^s]", pdf))
        pg.emulate_media(media="screen")
        pg.evaluate("window.LN_INSATSU.modosu()")
        ato = pg.evaluate(JS_BP_GAMEN)
        mh = BUNYA_MIHON.get(no)
        print(f"分野の表示の印刷 {no}（論点 {len(kazu[no])}）：この分野の全部 基本施策 {n and n['kihon']}・行 {n and n['gyo']}"
              f"（決まりの延べ {nobe}）、PDF {np} ページ" + (f"（見本 {mh}）" if mh else "")
              + f"、紙の幅からのはみ出し {ov['n']}、印刷で見えるもの {bad}、戻したあと画面が前と同じ {mae == ato}、エラー {len(errs)}")
        if bad or ov["n"] or mae != ato or errs or not n or n["gyo"] != nobe:
            mondai.append(f"分野の表示の印刷の形 {no}：見えるもの {bad}、はみ出し {ov['over']}、戻したあとの違い "
                          f"{[i for i, (x, y) in enumerate(zip(mae, ato)) if x != y]}、行 {n}、{errs[:2]}")
        # (3) いま表示している基本施策だけ（行のいちばん多い基本施策）
        code = max(exp, key=lambda s: len(s[1]))[0]
        pg.goto("about:blank")
        pg.goto(url + "&k=" + quote(code))
        pg.wait_for_timeout(200)
        pg.click("#ln-insbtn")
        pg.check('#ln-insp input[value="kihon"]')
        pg.keyboard.press("Escape")
        n = pg.evaluate("window.LN_INSATSU.junbi()")
        got = pg.evaluate(JS_BP_GYO)
        print(f"分野の表示の印刷 {no}：いま表示している基本施策だけ（{code}）行 {n and n['gyo']}")
        if [(c, v) for c, v, _ in got] != kitai(no, {code}):
            mondai.append(f"分野の表示の印刷 {no}：基本施策 {code} だけの印刷の中身が違う {[(c, len(v)) for c, v, _ in got]}")
        pg.close()
    # 1つのファイルに収めた形
    pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.goto("file://" + os.path.join(d, "sagasu-hitotsu.html") + "#b=" + quote("①"))
    pg.wait_for_timeout(200)
    pg.evaluate("window.LN_INSATSU.junbi()")
    got = pg.evaluate(JS_BP_GYO)
    print(f"分野の表示の印刷 sagasu-hitotsu.html ①：行 {sum(len(v) for _, v, _ in got)}")
    if [(c, v) for c, v, _ in got] != kitai("①"):
        mondai.append("分野の表示の印刷：sagasu-hitotsu.html の分野①の印刷の中身が、kihon_narabi と違う")
    # (6) 検索結果の表示
    pg.goto("about:blank")
    pg.goto("file://" + os.path.join(d, "sagasu.html") + "#q=" + quote("公民館"))
    pg.wait_for_timeout(300)
    r = pg.evaluate("""() => {const b=document.getElementById('ln-insbtn');return [b.hidden||!b.getClientRects().length,
      window.LN_INSATSU.junbi(), document.getElementById('ln-prb').innerHTML, document.body.classList.contains('ln-bp')]}""")
    print(f"分野の表示の印刷：検索結果の表示でリンクが見えない {r[0]}、準備の結果 {r[1]}")
    if not r[0] or r[1] is not None or r[2] or r[3]:
        mondai.append(f"分野の表示の印刷：検索結果の表示で、リンクが見えるか、準備で印刷の中身を作った {r}")
    pg.close()
    return mondai


# トップページの印刷（docs/design.md 4節の「トップページの印刷」。2026-12-04）：印刷のメディアで見えないもの、見えるもの、画面の状態
JS_TOP_MIENAI = """() => ['.ln-bar','.ln-notice','form[role=search]','.ln-irei','.ln-irei-id','.ln-itsukai','.ln-iview','.ln-idx','#ln-itopbtn',
 '.ln-foot','.ln-totop'].map(s=>{const e=document.querySelector(s);return [s,!e||getComputedStyle(e).display==='none'||!e.getClientRects().length]})"""
JS_TOP_MIERU = """() => ['h1.ln-title','.ln-ibun','#ln-ipr','#ln-ipr .ln-dl','#ln-ipr .ln-iprc'].map(s=>{const e=document.querySelector(s);
 return [s,!!e&&getComputedStyle(e).display!=='none'&&e.getClientRects().length>0]})"""
JS_TOP_GAMEN = """() => [document.body.innerHTML,document.body.className,document.title]"""


def top_insatsu_kakunin(b, d, pdf_dir=""):
    """トップページの印刷の確認 → 問題の並び。(1) 幅 390・1280px でリンクが見えて（高さ 40px 以上、画面の幅の中）、押すと window.print が
    1回呼ばれる（確認では window.print を数えるだけの関数に替える）。(2) 印刷のメディアで、上の帯、断りの1行、検索の欄、例、
    「はじめての方へ」、画面の分野の一覧、論点ノートについての入口、リンク、フッター、ページの上へ戻るが見えず、題、論点ノートが何かの文、
    印刷の欄が見えて、紙の幅からはみ出す要素が無い。(3) PDF が1ページ。(4) 準備（junbi）のあとに戻す（modosu）と、画面が前と同じ。"""
    import io
    try:
        import pypdf
    except ImportError:
        pypdf = None
    url = "file://" + os.path.join(d, "index.html")
    tate = (gamen.PAPER["tate"] - 2 * gamen.PAPER["hidari"]) * MM
    yoko = (gamen.PAPER["yoko"] - 2 * gamen.PAPER["hidari"]) * MM
    mondai = []
    for w in (390, 1280):
        pg = b.new_page(viewport={"width": w, "height": 900})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(url)
        pg.wait_for_timeout(200)
        r0 = pg.evaluate("""() => {const b=document.getElementById('ln-itopbtn'),r=b.getBoundingClientRect();
          return [!b.hidden&&r.width>0, Math.round(r.height), Math.round(r.right), document.documentElement.clientWidth]}""")
        # 式の値が関数だと Playwright がそれを呼ぶので、終わりに 0 を置く
        pg.evaluate("window.LN_P=0;window.print=function(){window.LN_P++};0")
        pg.click("#ln-itopbtn")
        n_print = pg.evaluate("window.LN_P")
        print(f"トップページの印刷 幅{w}：リンク（見える {r0[0]}、高さ {r0[1]}px、右の端 {r0[2]}px／{r0[3]}px）、押して印刷の画面を開いた回数 {n_print}、"
              f"エラー {len(errs)}")
        if not r0[0] or r0[1] < 40 or r0[2] > r0[3] or n_print != 1 or errs:
            mondai.append(f"トップページの印刷のリンク 幅{w}：{r0} 印刷 {n_print} {errs[:2]}")
        pg.close()
    pg = b.new_page(viewport={"width": round(tate), "height": 900})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(url)
    pg.wait_for_timeout(200)
    mae = pg.evaluate(JS_TOP_GAMEN)
    nb = pg.evaluate("document.querySelectorAll('.ln-ibunya li').length")
    n = pg.evaluate("window.LN_INSATSU.junbi()")
    pg.emulate_media(media="print")
    bad = [s for s, ok in pg.evaluate(JS_TOP_MIENAI) if not ok] + [s for s, ok in pg.evaluate(JS_TOP_MIERU) if not ok]
    bad += pg.evaluate(JS_PR_OWARI)
    ov = pg.evaluate(JS_PR_OVER, [tate, yoko])
    pdf = pg.pdf(prefer_css_page_size=True, print_background=True)
    if pdf_dir:
        with open(os.path.join(pdf_dir, "top-insatsu.pdf"), "wb") as f:
            f.write(pdf)
    np = len(pypdf.PdfReader(io.BytesIO(pdf)).pages) if pypdf else len(re.findall(rb"/Type\s*/Page[^s]", pdf))
    pg.emulate_media(media="screen")
    pg.evaluate("window.LN_INSATSU.modosu()")
    ato = pg.evaluate(JS_TOP_GAMEN)
    print(f"トップページの印刷：準備の結果 {n}（画面の分野 {nb}）、PDF {np} ページ、紙の幅からのはみ出し {ov['n']}、印刷で見え方が違うもの {bad}、"
          f"戻したあと画面が前と同じ {mae == ato}、エラー {len(errs)}")
    if bad or ov["n"] or np != 1 or mae != ato or errs or not n or n.get("bunya") != nb:
        mondai.append(f"トップページの印刷の形：見え方 {bad}、はみ出し {ov['over']}、PDF {np} ページ、準備 {n}、戻したあと同じ {mae == ato}、{errs[:2]}")
    pg.close()
    return mondai


# 画面の組み方（docs/design.md 4節の「画面の組み方の見直し」。2026-12-04 の依頼者の指摘による見直しの案）：領域の見出し（h2）の形が
# 1つ（濃い色の帯。「このページについて」のたたんだ欄と、印刷の窓を除く）で、帯の外に h2 が無いこと、枠（帯の下の枠、検索結果の枠、
# 「このページについて」）の幅が1つ、本文の1行の字の数（字下げと余白を除いた幅を、字の大きさ×1.02〔字の間 .02em〕で割ったもの）
KUMIKATA_PAGES = ("index.html", "sagasu.html#q=" + quote("待機児童"), "sagasu.html#b=" + quote("②"), "ronten-hoiku02.html",
                  "ronten-kokyo43.html", "ronten-b34-k1.html", gamen.ABOUT)
KUMIKATA_JI = {1280: (40, 46), 390: (21, None), 360: (19, None)}
JS_KUMIKATA = """()=>{const vis=e=>{const r=e.getBoundingClientRect();const s=getComputedStyle(e);return r.width>0&&r.height>0&&s.display!='none'&&s.visibility!='hidden'};
 const forms=new Set(),soto=[];
 document.querySelectorAll('h2').forEach(h=>{if(!vis(h)||h.closest('dialog,.ln-pr,.ln-about'))return;const band=h.closest('.ln-sech,.ln-ibh');
  if(!band){soto.push(h.textContent.trim().slice(0,20));return}const c=getComputedStyle(band),hc=getComputedStyle(h);
  forms.add(c.backgroundColor+' '+hc.color+' '+hc.fontSize+' '+c.paddingTop+' '+c.paddingLeft);});
 const ws=new Set();document.querySelectorAll('.ln-secb,.ln-res,.ln-about').forEach(e=>{if(vis(e)&&!e.closest('dialog,.ln-pr'))ws.add(Math.round(e.getBoundingClientRect().width))});
 const ji=[];document.querySelectorAll('.ln-q:not(.ln-qsub) > blockquote,.ln-turn > blockquote,.ln-qa .ln-yq,#view .ln-rows > li,.ln-ibun').forEach(e=>{
  if(!vis(e)||e.closest('details:not([open]),dialog,.ln-pr,.ln-srcx'))return;const c=getComputedStyle(e);const f=parseFloat(c.fontSize);if(f!==16||e.innerText.length<=60)return;
  const w=e.getBoundingClientRect().width-parseFloat(c.paddingLeft)-parseFloat(c.paddingRight)-parseFloat(c.borderLeftWidth)-parseFloat(c.borderRightWidth);
  ji.push(Math.floor(w/(f*1.02)));});
 ji.sort((a,b)=>a-b);return {forms:[...forms],soto,ws:[...ws].sort((a,b)=>a-b),ji:ji.length?[ji.length,ji[0],ji[ji.length-1]]:[0,null,null]};}"""


def kumikata_kakunin(b, d):
    """画面の組み方の確認（上の JS_KUMIKATA）。→ 問題の並び。"""
    mondai, forms = [], set()
    for w, (lo, hi) in KUMIKATA_JI.items():
        for fn in KUMIKATA_PAGES:
            pg = b.new_page(viewport={"width": w, "height": 900})
            pg.goto("file://" + os.path.join(d, fn.split("#")[0]) + ("#" + fn.split("#", 1)[1] if "#" in fn else ""))
            pg.wait_for_timeout(400)
            x = pg.evaluate(JS_KUMIKATA)
            pg.close()
            forms.update(x["forms"])
            n, mn, mx = x["ji"]
            print(f"画面の組み方 {unquote(fn)} 幅{w}：見出しの帯の形 {len(x['forms'])}、帯の外の h2 {len(x['soto'])}、枠の幅 {x['ws']}、"
                  f"本文の1行の字の数 {mn}〜{mx}（{n}か所）")
            if x["soto"]:
                mondai.append(f"画面の組み方 {unquote(fn)} 幅{w}：帯の外の h2 {x['soto'][:3]}")
            if len(x["ws"]) > 1:
                mondai.append(f"画面の組み方 {unquote(fn)} 幅{w}：枠の幅が1つでない {x['ws']}")
            if n and (mn < lo or (hi is not None and mx > hi)):
                mondai.append(f"画面の組み方 {unquote(fn)} 幅{w}：本文の1行の字の数 {mn}〜{mx}（決まり {lo}〜{hi or ''}）")
    print(f"画面の組み方：領域の見出しの帯の形（全部のページと幅）{len(forms)} {sorted(forms)}")
    if len(forms) != 1:
        mondai.append(f"画面の組み方：領域の見出しの帯の形が1つでない {sorted(forms)}")
    return mondai


KEIKA_REI = ["hoiku02", "b26-k1", "kokyo43"]  # 経過の以前の質問のたたみを確認する論点（年の途中で区切るもの、年の多いもの、3件以下のもの）
JS_KEIKA = """()=>{const vis=e=>!!e&&e.checkVisibility()&&e.getClientRects().length>0;
 const ts=[...document.querySelectorAll('#s-keika table.ln-keika')],km=document.querySelector('details.ln-keika-mae');
 const rs=t=>[...t.querySelectorAll('tbody>tr')].filter(vis);
 const w=t=>[...t.querySelector('tr').children].map(c=>Math.round(c.getBoundingClientRect().width));
 const nen=[].concat(...ts.filter(vis).map(t=>rs(t).map(r=>r.querySelector('th').textContent)));
 const s=km&&km.querySelector('summary');
 return {n:ts.length,mieru:ts.filter(vis).length,rows:ts.map(t=>rs(t).length),gyo:ts.map(t=>rs(t).reduce((a,r)=>a+r.querySelectorAll('li').length,0)),
  zen:ts.reduce((a,t)=>a+t.querySelectorAll('li').length,0),nen:nen.length,nen1:new Set(nen).size,
  km:!!km,open:km?km.open:null,sum:s?[vis(s),Math.round(s.getBoundingClientRect().height)]:null,haba:ts.filter(vis).map(w),
  nosg:ts.filter(vis).map(t=>[t.classList.contains('ln-k-nosg'),[...t.querySelectorAll('.ln-k-shitsugi')].some(vis)])}}"""


def keika_kakunin(b, d):
    """経過の以前の質問のたたみの確認（docs/design.md 4節。2026-12-04）→ 問題の並び。幅 1280px で、質問の行が KEIKA_MISERU を超える論点は、
    上の表の質問の行が KEIKA_MISERU で、たたんだ欄が初めは閉じていて、見出しが見えて高さ 40px 以上で、押すと開き、2つの表の年度の列の幅が同じ
    （どちらの表にも議案への質疑の列があるときは、全部の列の幅が同じ）。
    印刷の準備（junbi）のあとは、見える表が1つで、年の行が1回ずつ、質問の行が全部出て、戻す（modosu）と前の形になる。超えない論点は、
    たたんだ欄が無い。"""
    import gamen_ronten
    mondai, miseru = [], gamen_ronten.KEIKA_MISERU
    for iid in KEIKA_REI:
        fn = f"ronten-{iid}.html"
        if not os.path.isfile(os.path.join(d, fn)):
            mondai.append(f"経過の確認：{fn} が無い")
            continue
        pg = b.new_page(viewport={"width": 1280, "height": 900})
        pg.goto("file://" + os.path.join(d, fn))
        pg.wait_for_timeout(200)
        x0 = pg.evaluate(JS_KEIKA)
        if x0["km"]:
            pg.click("details.ln-keika-mae>summary")
            pg.wait_for_timeout(100)
        x1 = pg.evaluate(JS_KEIKA)
        pg.evaluate("window.LN_INSATSU.junbi()")
        pg.emulate_media(media="print")
        x2 = pg.evaluate(JS_KEIKA)
        pg.emulate_media(media="screen")
        pg.evaluate("window.LN_INSATSU.modosu()")
        x3 = pg.evaluate(JS_KEIKA)
        pg.close()
        print(f"経過 {fn} 幅1280：質問の行 {x0['zen']}、初め（表 {x0['mieru']}、見える質問の行 {x0['gyo']}、たたんだ欄 {x0['km']}・開いている {x0['open']}・"
              f"見出し {x0['sum']}）、開いたあと（見える質問の行 {x1['gyo']}、列の幅 {x1['haba']}）、印刷の準備のあと（見える表 {x2['mieru']}、"
              f"年の行 {x2['nen']}・違う年 {x2['nen1']}、質問の行 {x2['gyo']}）、戻したあと（見える質問の行 {x3['gyo']}、開いている {x3['open']}）")
        if x0["zen"] > miseru:
            ok = (x0["km"] and x0["open"] is False and x0["sum"][0] and x0["sum"][1] >= 40 and x0["gyo"][0] == miseru and x0["mieru"] == 1
                  and x1["open"] and x1["gyo"] == [miseru, x0["zen"] - miseru] and len(x1["haba"]) == 2 and x1["haba"][0][0] == x1["haba"][1][0]
                  and (any(n for n, _ in x1["nosg"]) or x1["haba"][0] == x1["haba"][1])
                  and x2["mieru"] == 1 and x2["gyo"][0] == x0["zen"] and x2["nen"] == x2["nen1"] and x3["gyo"] == x1["gyo"]
                  and x3["rows"] == x1["rows"] and x3["open"])
        else:
            ok = not x0["km"] and x0["n"] == 1 and x0["gyo"] == [x0["zen"]] and x2["gyo"] == [x0["zen"]]
        # 議案への質疑の無い表（ln-k-nosg）は、画面でその列が見えず、印刷では1つの表の全部の列が出る（2026-12-04）
        print(f"経過 {fn}：議案への質疑の列を出さない表（印、列が見える） 画面 {x1['nosg']}、印刷 {x2['nosg']}")
        if any(n and v for n, v in x1["nosg"]) or (x2["nosg"] and any(n for n, _ in x2["nosg"]) and not all(v for _, v in x2["nosg"])):
            ok = False
        if not ok:
            mondai.append(f"経過の以前の質問のたたみ {fn}：{x0} {x1} {x2} {x3}")
    return mondai


CHUO_PAGES = ["index.html", "sagasu.html?q=" + quote("待機児童"), "sagasu.html#b=" + quote("②"), "ronten-hoiku02.html", "about.html"]
JS_CHUO = """()=>{const W=document.documentElement.clientWidth;
 const naka=e=>{const r=e.getBoundingClientRect(),c=getComputedStyle(e);return [r.left+parseFloat(c.paddingLeft),r.right-parseFloat(c.paddingRight)]};
 const s=document.querySelector('.ln-shell'),[l,r]=naka(s),b=document.querySelector('.ln-barin'),f=document.querySelector('.ln-foot .ln-wrap');
 return {W,hidari:Math.round(l),migi:Math.round(W-r),haba:Math.round(r-l),bar:b?Math.round(naka(b)[0]):null,foot:f?Math.round(naka(f)[0]):null}}"""


def chuo_kakunin(b, d):
    """画面の中央に置くことの確認（docs/design.md 4節。2026-12-04）→ 問題の並び。幅 1280・1440・1920px で、5種類のページの中身の列の左右の
    空きの差が 1px 以内で、上の帯の中身とフッターの中身の左の端が、中身の列の左の端と同じ（差 1px 以内）。"""
    mondai = []
    for w in (1280, 1440, 1920):
        for fn in CHUO_PAGES:
            pg = b.new_page(viewport={"width": w, "height": 900})
            pg.goto("file://" + os.path.join(d, fn.split("#")[0]) + ("#" + fn.split("#", 1)[1] if "#" in fn else ""))
            pg.wait_for_timeout(300)
            x = pg.evaluate(JS_CHUO)
            pg.close()
            print(f"中央 {unquote(fn)} 幅{w}：左の空き {x['hidari']}px、右の空き {x['migi']}px、中身の列 {x['haba']}px、上の帯の中身の左 {x['bar']}px、フッターの中身の左 {x['foot']}px")
            if abs(x["hidari"] - x["migi"]) > 1 or (x["bar"] is not None and abs(x["bar"] - x["hidari"]) > 1) or (x["foot"] is not None and abs(x["foot"] - x["hidari"]) > 1):
                mondai.append(f"中央に置くこと {unquote(fn)} 幅{w}：{x}")
    return mondai


# 質問が0件の論点（docs/design.md 4節の論点のページの6の「質問が0件の論点」。2026-12-13）
ZERO_REI = ["b24-123", "hoiku154", "b24-100", "b24-119"]   # 前の2つは taio/shudai-mada.tsv にある（mcp-issue-hani-mada）。b24-119 は足した論点の読み取りで読んで、質問が付かなかった論点（gamen-gikai-zero。2026-12-14）


def zero_kakunin(b, d):
    """質問が0件の論点の確認 → 問題の並び。幅 1280px と 390px の画面と、印刷の形（junbi のあと）で、議会での質問と答弁の領域に
    gamen-gikai-zero の1行（taio/shudai-mada.tsv の論点は mcp-issue-hani-mada の1行）が見えていて、領域の中にすべて開く・閉じるが無く、
    左のメニューの項目の字が領域の名前だけであること。"""
    mondai = []
    G = gamen.Data()
    js = """() => {const s=document.getElementById('s-gikai');if(!s)return null;
      const vis=e=>e&&getComputedStyle(e).display!=='none'&&e.getClientRects().length>0;const p=s.querySelector('.ln-zero');
      const m=document.querySelector('.ln-side a[href="#s-gikai"]');
      return {zero:p?p.textContent:'',mieru:vis(p),akeru:s.querySelectorAll('[data-akeru]').length,
        menu:m?m.textContent:'',h2:s.querySelector('h2').textContent,ue:p?Math.round(p.getBoundingClientRect().height):0}}"""
    for iid in ZERO_REI:
        fn = f"ronten-{iid}.html"
        zero = G.K.bun("mcp-issue-hani-mada" if iid in G.taio_mada else "gamen-gikai-zero")
        if not os.path.exists(os.path.join(d, fn)):
            mondai.append(f"質問が0件の論点 {fn} が無い")
            continue
        for w, pr in ((1280, False), (390, False), (round((gamen.PAPER["tate"] - 2 * gamen.PAPER["hidari"]) * MM), True)):
            pg = b.new_page(viewport={"width": w, "height": 900})
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto("file://" + os.path.join(d, fn))
            pg.wait_for_timeout(100)
            if pr:
                pg.evaluate("window.LN_INSATSU.junbi()")
                pg.emulate_media(media="print")
            x = pg.evaluate(js)
            pg.close()
            print(f"質問が0件 {fn} 幅{w}{'（印刷）' if pr else ''}：{x}、エラー {len(errs)}")
            if not x or x["zero"] != zero or not x["mieru"] or x["akeru"] or (not pr and x["menu"] != x["h2"]) or errs:
                mondai.append(f"質問が0件の論点 {fn} 幅{w}{'（印刷）' if pr else ''}：{x} {errs[:2]}")
    return mondai


SHIHYO_REI = ["kokyo85", "b25-06", "b21-50", "b26-23"]   # 計画の指標の表の段落：指標の表組、行を絞った表、資料の表の層の表、表の形の表組2つ


def shihyo_kakunin(b, d):
    """計画の指標の表の段落の記述（docs/design.md 4節の「計画の指標の表の段落」と5節の「表の部品」。2026-12-14）の確認 → 問題の並び。
    幅 1280px と 390px で、町の資料に書かれていることの領域を全部開き、表組（figure.ln-hyo）の行の見出しの字が 16px・本文の色、
    欄の見出しの字が 14px・本文の色、数値のます目（td.r）が折り返さない指定、指標の表組（ln-shihyo-hyo）のすぐ後ろに gamen-shihyo-chui の
    開け閉めがあり、横のはみ出し（JS_OVER）とエラーが無いこと。"""
    mondai = []
    js = """() => {const s=document.getElementById('s-shiryo');if(!s)return null;
      s.querySelectorAll('details').forEach(x=>x.open=true);
      const cs=e=>getComputedStyle(e);const out={row:[],col:[],tdr:[],shihyo:0,chui:0};
      s.querySelectorAll('figure.ln-hyo th[scope=row]').forEach(e=>out.row.push(cs(e).fontSize+' '+cs(e).color));
      s.querySelectorAll('figure.ln-hyo th[scope=col]').forEach(e=>out.col.push(cs(e).fontSize+' '+cs(e).color));
      s.querySelectorAll('figure.ln-hyo td.r').forEach(e=>out.tdr.push(cs(e).whiteSpace));
      s.querySelectorAll('figure.ln-shihyo-hyo').forEach(f=>{out.shihyo++;const n=f.nextElementSibling;
        if(n&&n.matches('details.ln-shihyo'))out.chui++;});
      out.row=[...new Set(out.row)];out.col=[...new Set(out.col)];out.tdr=[...new Set(out.tdr)];return out}"""
    for iid in SHIHYO_REI:
        fn = f"ronten-{iid}.html"
        if not os.path.exists(os.path.join(d, fn)):
            mondai.append(f"計画の指標の表の段落 {fn} が無い")
            continue
        for w in (1280, 390):
            pg = b.new_page(viewport={"width": w, "height": 900})
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto("file://" + os.path.join(d, fn))
            pg.wait_for_timeout(100)
            x = pg.evaluate(js)
            ov = pg.evaluate(JS_OVER)
            pg.close()
            print(f"計画の指標の表の段落 {fn} 幅{w}：{x}、はみ出し {ov['n']}、エラー {len(errs)}")
            ink = "rgb(26, 35, 51)"
            if (not x or x["row"] != ["16px " + ink] or x["col"] != ["14px " + ink] or x["tdr"] not in ([], ["nowrap"])
                    or x["chui"] < (1 if x["shihyo"] else 0) or ov["n"] or errs):
                mondai.append(f"計画の指標の表の段落 {fn} 幅{w}：{x} はみ出し {ov['n']} {errs[:2]}")
    return mondai


def main(argv=None):
    import argparse
    from playwright.sync_api import sync_playwright
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=os.path.join(gamen.REPO, "build", "gamen"))
    ap.add_argument("--shot", default="")
    ap.add_argument("--pages", default="", help="開くページ（build/gamen/ の中のファイルの名前を「,」で区切る）。既定は抜き取り")
    ap.add_argument("--haba", default="360,390,768,1280", help="開く幅（px を「,」で区切る）")
    ap.add_argument("--pdf", default="", help="印刷の確認で作った PDF を残す場所")
    ap.add_argument("--insatsu", action="store_true", help="印刷の確認だけを行う")
    a = ap.parse_args(argv)
    d = os.path.abspath(a.dir)
    habas = [int(x) for x in a.haba.split(",") if x]
    if a.pages:
        files = [x for x in a.pages.split(",") if x]
        nai = [x for x in files if not os.path.isfile(os.path.join(d, x))]
        if nai:
            print(f"止めた：無いページ {nai}")
            return 1
    else:
        sample = erabu(d)
        files = [f"ronten-{i}.html" for i, _ in sample] + ["index.html", "sagasu.html", gamen.ABOUT]
        print("抜き取り：", ", ".join(f"{i}（{w}）" for i, w in sample))
    mondai = []
    kumi = {}
    t0 = time.time()
    if a.insatsu:
        with sync_playwright() as p:
            b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
            mondai = insatsu_kakunin(b, d, a.pdf)
            mondai += zero_kakunin(b, d)
            mondai += bunya_insatsu_kakunin(b, d, a.pdf)
            mondai += top_insatsu_kakunin(b, d, a.pdf)
            b.close()
        print(f"時間 {time.time() - t0:.0f}秒")
        for x in mondai:
            print("  ", x)
        return 1 if mondai else 0
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        for fn in files:
            for w in habas:
                pg = b.new_page(viewport={"width": w, "height": 900})
                errs = []
                pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
                pg.goto("file://" + os.path.join(d, fn))
                pg.wait_for_timeout(100)
                ov0 = pg.evaluate(JS_OVER)
                errs += [f"200字を超える説明 {x}" for x in pg.evaluate(JS_NAGAI)]
                if a.shot and w == max(habas) and fn in ("sagasu.html", "index.html", "ronten-b06-k2.html", gamen.ABOUT):
                    os.makedirs(a.shot, exist_ok=True)
                    pg.screenshot(path=os.path.join(a.shot, fn.replace(".html", f"-{w}.png")))
                has_btn = pg.locator("button[data-akeru='1']").count() > 0
                n_det = pg.evaluate("document.querySelectorAll('details').length")
                n_zen = pg.evaluate("document.querySelectorAll('details[data-zen]').length")
                if has_btn:
                    pg.click("button[data-akeru='1']")
                zen = ""
                if n_zen:
                    # 「掲載している部分をすべて表示」の中身を、別のファイルから読んで入れたか（すべて開くで開いたもの）
                    try:
                        pg.wait_for_function("[...document.querySelectorAll('details[data-zen][open] .ln-zenin')].every("
                                             "c=>c.childNodes.length&&!c.hasAttribute('data-err'))", timeout=20000)
                    except Exception:
                        errs.append("すべて表示の中身を読み込めなかった")
                    z = pg.evaluate("""()=>{const c=[...document.querySelectorAll('details[data-zen] .ln-zenin')];
                      return {n:c.length,ari:c.filter(x=>x.querySelector('blockquote')).length,iro:document.querySelectorAll('.ln-zenin .ln-ys').length,
                        ysiro:(()=>{const y=document.querySelector('.ln-zenin .ln-ys');return y?getComputedStyle(y).backgroundColor:''})()}}""")
                    zen = f"、すべて表示の中身 {z['ari']}／{z['n']}（色の文 {z['iro']}、色 {z['ysiro']}）"
                    if z["ari"] != z["n"]:
                        errs.append(f"すべて表示の中身が入っていない {z['n'] - z['ari']}")
                # 「このページについて」も開いた状態で、はみ出しと文字の段を見る
                pg.evaluate("document.querySelectorAll('details.ln-about,details.ln-narabi').forEach(d=>d.open=true)")
                ov1 = pg.evaluate(JS_OVER)
                small = pg.evaluate(JS_SIZE)
                dan = pg.evaluate(JS_DAN)
                for x in dan_mondai(dan):
                    mondai.append(f"{fn} 幅{w}（すべて開く）：{x}")
                kumi.setdefault(shurui(fn), set()).update(dan["kumi"])
                n_open = pg.evaluate("document.querySelectorAll('details[open]').length")
                if has_btn:
                    pg.click("button[data-akeru='0']")
                n_close = pg.evaluate("document.querySelectorAll('details[open]').length")
                pg.emulate_media(media="print")
                pg.evaluate("window.dispatchEvent(new Event('beforeprint'))")
                n_print = pg.evaluate("document.querySelectorAll('details[open]').length")
                pg.evaluate("window.dispatchEvent(new Event('afterprint'))")
                line = (f"{fn} 幅{w}：はみ出し {ov0['n']}（すべて開く {ov1['n']}）、14px 未満 {len(small)}、エラー {len(errs)}、"
                        f"details {n_det}（すべて開く {n_open}、すべて閉じる {n_close}、印刷 {n_print}）{zen}")
                print(line)
                if ov0["n"] or ov1["n"] or small or errs:
                    mondai.append(line + f" {ov0['over']} {ov1['over']} {small[:2]} {errs[:2]}")
                pg.close()
        # 論点を探すの状態（分野①・②・⑱・㉞の表示でグループを開いた状態、検索「公民館」）の、はみ出しと文字の段
        for frag in ("", "#b=①", "#b=②", "#b=⑱", "#b=㉞", "#q=" + quote("公民館"), "#q=" + quote("学童保育")):
            for w in habas:
                pg = b.new_page(viewport={"width": w, "height": 900})
                errs = []
                pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.goto("file://" + os.path.join(d, "sagasu.html") + frag)
                pg.wait_for_timeout(300)
                pg.evaluate("document.querySelectorAll('details.ln-grp').forEach(x=>x.open=true)")
                ov = pg.evaluate(JS_OVER)
                dan = pg.evaluate(JS_DAN)
                kumi.setdefault("論点を探す", set()).update(dan["kumi"])
                dm = dan_mondai(dan) + [f"200字を超える説明 {x}" for x in pg.evaluate(JS_NAGAI)]
                print(f"sagasu.html{unquote(frag)} 幅{w}：はみ出し {ov['n']}、文字の大きさと太さの決まりに合わないもの {len(dm)}、エラー {len(errs)}")
                mondai += [f"sagasu.html{unquote(frag)} 幅{w}：{x}" for x in dm + errs] + (
                    [f"sagasu.html{unquote(frag)} 幅{w}：はみ出し {ov['over']}"] if ov["n"] else [])
                pg.close()
        mondai += waku_kakunin(b, d)
        mondai += narabi_kakunin(b, d)
        mondai += kumikata_kakunin(b, d)
        mondai += keika_kakunin(b, d)
        mondai += chuo_kakunin(b, d)
        mondai += tsukai_kakunin(b, d, habas)
        mondai += insatsu_kakunin(b, d, a.pdf)
        mondai += zero_kakunin(b, d)
        mondai += shihyo_kakunin(b, d)
        mondai += bunya_insatsu_kakunin(b, d, a.pdf)
        mondai += top_insatsu_kakunin(b, d, a.pdf)
        # 論点を探す：検索の例と時間、# の状態
        pg = b.new_page(viewport={"width": 1280, "height": 900})
        pg.goto("file://" + os.path.join(d, "sagasu.html"))
        pg.wait_for_timeout(200)
        pg.evaluate("hbLoad()")
        pg.wait_for_function("HB.st===2||HB.st===3", timeout=60000)
        st = pg.evaluate("HB.st")
        if st != 2:
            mondai.append("論点を探す：本文の検索用のデータを読み込めなかった")
        for q in KENSAKU:
            r = pg.evaluate("""q=>{const t0=performance.now();const f=find(q);const ms=performance.now()-t0;
              return {ms:Math.round(ms),n:f.res.length,mode:f.mode,top:f.res.slice(0,3).map(h=>D.R[h.x.id].n)}}""", q)
            print(f"検索「{q}」：{r['n']}件（{r['mode']}）{r['ms']}ms 上から {r['top']}")
            if q == "参与" and any("森林環境譲与税" in x for x in r["top"]):
                mondai.append("検索「参与」で森林環境譲与税が表示された")
        # 目次の検索の欄は sagasu.html?q=… で開く。論点を探すが # の q に移し、検索結果を表示するか
        pg.goto("file://" + os.path.join(d, "sagasu.html") + "?q=" + quote("学童保育"))
        pg.wait_for_timeout(300)
        got = pg.evaluate("[location.hash, document.querySelector('#q').value, document.querySelectorAll('#view .ln-rows>li').length]")
        print(f"検索の欄から（?q=学童保育）：# {unquote(got[0])}、入力欄 {got[1]}、検索結果の行 {got[2]}")
        if unquote(got[0]) != "#q=学童保育" or got[1] != "学童保育" or not got[2]:
            mondai.append(f"検索の欄から検索のページへ移ったときの状態が違う {got}")
        if a.shot:
            for q in ("公民館の機能強化", "公民館　機能強化"):
                pg.goto("file://" + os.path.join(d, "sagasu.html") + "#q=" + q)
                pg.wait_for_timeout(1500)
                pg.screenshot(path=os.path.join(a.shot, f"sagasu-{q.replace('　', '_')}.png"), full_page=False)
        sag = set()
        for fn in files:
            with open(os.path.join(d, fn), encoding="utf-8") as f:
                for m in re.finditer(r'href="sagasu\.html#([^"]+)"', f.read()):
                    sag.add(html.unescape(m.group(1)))
        ng = []
        for frag in sorted(sag):
            pg.goto("file://" + os.path.join(d, "sagasu.html") + "#" + frag)
            pg.wait_for_timeout(30)
            got = pg.evaluate("H(S)")
            if sorted(unquote(got[1:]).split("&")) != sorted(unquote(frag).split("&")):
                ng.append((unquote(frag), unquote(got)))
        print(f"論点を探すの絞り込みの状態へのリンク {len(sag)} 種類、状態が変わったもの {len(ng)} {ng[:3]}")
        mondai += [f"論点を探すの状態：{x}" for x in ng]
        b.close()
    for k, v in sorted(kumi.items()):
        print(f"文字の大きさ×太さ×色の組（{k}）：{len(v)}" + ("（目安の 12 を超える）" if len(v) > KUMI_MEYASU else ""))
        for x in sorted(v):
            print("   ", x)
    # クリック済みのリンクの色（docs/design.md 5節。2026-12-02）
    hr, hm = houmon_kensa()
    print(f"クリック済みのリンクの色：地の色の指定 {len(hr)}、問題 {len(hm)}")
    for x, c, hi, t in hr:
        print(f"    {x}　{c}　比 {hi:.2f}　{t}")
    mondai += [f"クリック済みの色：{x}" for x in hm]
    # 文字の大きさの静的な検査（hino-portal の shared/check.py は使わない）
    fs = moji_ookisa(d, files)
    print(f"文字の大きさの静的な検査：ページ {len(files)}、問題 {len(fs)}")
    mondai += [f"文字の大きさ：{x}" for x in fs]
    print(f"時間 {time.time() - t0:.0f}秒")
    if mondai:
        print(f"止めた：{len(mondai)}件")
        for x in mondai[:20]:
            print("  ", x)
        return 1
    print("ブラウザでの確認は全部通った")
    return 0


if __name__ == "__main__":
    sys.exit(main())
