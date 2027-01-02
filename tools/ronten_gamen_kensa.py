"""新しい版の論点ノートの画面（tools/ronten_gamen.py が build/gamen-ronten/ に作ったもの）の検査と、画像の撮影
（docs/design.md 6節の「新しい版の論点ノートの画面の検査」。2026-12-30）。

使い方：python3 -B tools/ronten_gamen.py --kensa（tools/kensa.py に入っている）。1つでも通らなければ、数と該当を示して終了コード 1。
  1. 言葉：ページを作るツールの中に、docs/design.md 3節の言葉が書かれていない。新しい版の画面の言葉の表の行を、どれもツールが引いていて、
     データの側の値が、12の表と入力にある
  2. ページ：ページを持つ論点の全部にページがある。34の分野の一覧があり、分野の一覧とトップページから、全部のページへ移れる
  3. 引用（全部のページ）：画面に出した引用の字が、表の引用の列の字と1字も違わない。指摘（表に引用の列が無く、入力から引く）は、
     表のもと（taio/yomi-ronten/page/）の引用の字と比較する
  4. 行（全部のページ）：表の行が、欄ごとに全部出ている（名前を引けないので出さない行と、同じ中身なので1つにした計画の記述を除く）。
     名前を引けない行が HIKENAI_MAX を超えない。数値の行は、表の行（data-r）が1つずつある。議案への質疑の行の、対象の議案の数が、入力と合う
  5. 画面の文（全部のページ）：2節の「使わない」言葉が無い。表と入力から出した字（data-d の印）と引用は除く。「中の論点」「ページの論点」は、
     引用のほかの、どの字にも無い
  6. 枠（全部のページ）：検索エンジンの設定と、上の帯の下の1行がある。外から読み込むものが無い。id が重ならず、リンクの先がある
  7. 質問項目のページ：経過の行が当たる質問項目の全部にページがあり、その質問項目の行の全部が出ていて、事業・制度のページの行からリンクがある
  8. 検索：データが、表の事業・制度、論点、経過の行の全部を持ち、結果から行くリンクの先がある。ファイルの大きさが上限を超えない
  9. ブラウザ（形の違うページ）：横のはみ出し、14px より小さい字、スクリプトの誤り、外への通信が無い。検索のページで、決まった言葉の結果が出る。異体字の組と、
     同じ意味の言葉の組は、どちらの字で探しても、同じ事業・制度が出る
  10. 移りやすさ：論点1つの中の「残りを表示」が1つまで。同じ質問項目で取り上げられた事業・制度が、経過の表から数え直したものと同じ（全部のページ）。
     押せる所の高さ、欄の帯、論点の一覧、スクリプトが動かないときの形、文章の折り返しと1行の長さ、印刷の形（ブラウザ）。部品の一覧へのリンクが、どのページにも無い
  11. 閉じた欄と、要素から要素への移動：初めに開いている欄が、説明と経過だけ（経過の行が無いページは、説明と次の1つ）。欄の終わりに、次の欄への
     リンクがある（全部のページ）。リンクで移ると閉じた欄が開き、見出しが画面に残る部品に隠れず、「戻る」でもとの位置へ戻る。閉じるボタン、
     画面に残る論点の名前、丸いボタンの場所と出し入れ、動きを減らす設定、印刷の形（ブラウザ）
  12. 「残りを表示」の字：経過は種類と数、数値は行の数が、たたみの中の行と合う（全部のページ）
  13. 「使い方」のページ：文の表の全部の行と画像がページにある。「」で引いた画面の字が、画面の言葉の表にある。会議録の範囲が、表から数え直した
     ものと同じ。番号の印が、画像の中にあり、重ならない。幅の狭い画面では、PC の画像がたたまれ、スマホの画像と全部の行が見えている（ブラウザ）
  14. 印刷：対象のページの全部に、印刷のボタンとファイルの名前と、各ページの上と下の欄の字がある。事業・制度のページだけに、紙の領域と、印刷する欄を
     選ぶ画面があり、チェックの行が、紙の領域の欄と同じ。紙の領域に、表の行が1つずつ全部あり、要約、引用、名前、数値の字が、表の字と同じ。年度ごとの
     表が、経過の表から数え直したものと同じで、日の順（全部のページ）。印刷の形で、紙の領域だけが出て、画面の領域が出ない。選んだ欄だけが出て、引用は、
     選んだときだけ出る。紙の幅からはみ出さず、いちばん小さい字の決まりより小さい字が無い。画面の形で、紙の領域が見えない。初めのチェック、フォーカス、
     Esc、印刷のあとにもとに戻ること。紙の途中で切ってよい行が、年度ごとの表の1年度と、指摘の長い引用だけ（全部のページ）。紙の領域の無いページは、全部の
     たたみが開いて出る。印の一覧だけは、画面で開いている月の行が全部出て、閉じている月と年度は、名前と数だけが出る（ブラウザ）
  15. 印の一覧（新型コロナと物価高騰）：行が、表の印の付いた行と同じで、日、種類、名前、要約の字と、年度と月の分け方と、並びが表のとおり。質問した議員と
     答弁した人の氏名の欄が無く、議員ごとの数や並びが無い（要約の字の中の氏名は、表の字と同じなら通す）。行のリンクの先の行と、事業・制度の
     ページの印のリンクの先の月がある。月の行の開け閉め、並びの切り替え、行と印を押した先、「戻る」（ブラウザ）
  16. 前の ID からの案内：ページが、移った先の表の前の ID と1つずつ合い、名前、ID、文、移った先のリンクと名前の全部（表の順）、新しい版に無い理由の字が、
     表のとおり。検索のページのほかに、案内のページへのリンクが無い（全部のページ）。検索の欄に前の ID を入力すると、案内の1件だけが出て、押すと案内の
     ページが開く。前の ID でない字では出ない。計画の行の欄へのリンクを押すと、閉じた欄が開いて見える（ブラウザ）
  17. 論点の一覧と中身、操作の形：左の一覧が論点の行と同じ、「次の論点」の行き先、「…を表示」と「…を閉じる」の字の組（全部のページ）。論点を選ぶ、切り替える、閉じる、
     すべて開く、すべて閉じる、読み直し、画面の幅を変えたときの形、右下の「戻る」の名前と戻る位置、「この中の並び」、キーボードだけの操作、要約と引用の並び（ブラウザ）
  18. テーマのページ：テーマのまとめの表（SCHEMA.md 9.17）の、出すはずの文が、字のまま、出すはずの数だけある。時期の表と数の枠の数、項目の並び、論点のグループの並びが、
     表から数え直したものと同じ。見出しと表に議員の字が無い。画面の文に、表の言葉の「見出し」と ID が無い。出来事の注と、印刷のボタンが無い。初めの形、たたみの重なり、左の一覧が
     決まりのとおり。トップページから移れる。形の違うページの1つとして、9、10、11、17 のブラウザの検査も行う。質問と答弁の左右の並び（ブラウザ）
表と入力から出した字の中の「使わない」言葉は、数を出すだけで、止めない（画面の都合で、データの字を直さないため）。
"""
import base64
import collections
import glob
import gzip
import html
import json
import os
import re
import sys
import urllib.parse
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_note as bn  # noqa: E402
import build_suji as bs  # noqa: E402
import gamen  # noqa: E402
import ronten_gamen as rg  # noqa: E402
import ronten_hyo as rh  # noqa: E402
import ronten_thema as rth  # noqa: E402

TOOL = os.path.join(HERE, "ronten_gamen.py")
TOOL_TSUKAI = os.path.join(HERE, "ronten_gamen_tsukai.py")
TOOL_THEMA = os.path.join(HERE, "ronten_gamen_thema.py")
HIKENAI_MAX = 50
HABA = (320, 360, 390, 768, 1024, 1280, 1600, 1920)
KIRIKAE = {767, 768, 1024, 1247, 1248, 1600}      # スタイルの、幅の切り替えの値の全部（docs/design.md 5節）
CHIISAI = 14
OSERU = 40                  # 押せる所の高さの下限（px）
OBI, OBI_MAX, NOKORU_MAX = 45, 48, 100       # 欄の帯の高さ、その上限と、画面の上に残るものの高さの合計の上限（px）
UE_HABA = (320, 390, 768, 1280)     # 丸いボタンの場所を見る幅
KARA = {"br", "meta", "link", "img", "input", "path", "circle"}      # 終わりのタグの無い要素
# データの側の名前 → その値がある、表の列（docs/design.md 3節の新しい版の画面の言葉の表）
DATA_RETSU = {
    "状態": [("teigi/ronten", "name_jotai"), ("teigi/ronten-page", "setsumei_jotai"), ("taio/ronten-keika", "yoyaku_jotai"), ("taio/ronten-yoin", "yoin_jotai"),
           ("taio/ronten-korekara", "nani_jotai"), ("taio/ronten-korekara", "sonogo_jotai"), ("taio/ronten-kisai", "naiyo_jotai"),
           ("taio/ronten-suji", "yomi"), ("taio/ronten-shiteki", "yomi"), ("taio/ronten-thema-midashi", "name_jotai"), ("taio/ronten-thema-komoku", "bun_jotai"),
           ("taio/ronten-thema-komoku", "ronten_yomi"), ("taio/ronten-thema-shitsumon", "yomi"), ("taio/ronten-thema-zentai", "bun_jotai")],
    "経過の種類": [("taio/ronten-keika", "shu")],
    "経過の印": [("taio/ronten-keika", "shirushi")],
    "討論の賛否": [("taio/ronten-keika", "sanpi")],
    "引用の字の種類": [("taio/ronten-keika", "inyo_shu"), ("taio/ronten-kisai", "inyo_shu")],
    "これからの区分": [("taio/ronten-korekara", "kubun")],
    "もとの資料との関係": [("taio/ronten-suji", "genten_kankei")],
    "移った先の分け方": [("teigi/ronten-mae", "wake")],
    "項目の種類": [("taio/ronten-thema-komoku", "shu")],
    "質問項目の扱い": [("taio/ronten-thema-shitsumon", "ireta")],
    "全体の要約の印": [("taio/ronten-thema-zentai", "shirushi")],
}


class Yomu(HTMLParser):
    """ページの HTML → 引用（q：data-q → 字）、画面の文（bun）、表と入力から出した字（data）、id、リンクの先、読み込むもの。"""

    def __init__(self, h):
        super().__init__(convert_charrefs=True)
        self.q, self.bun, self.data, self.ids, self.href, self.yomikomi = {}, [], [], [], [], []
        self.st, self.robots, self.mihon = [], 0, ""
        self.gyo, self.gyo_link, self.gian = [], collections.defaultdict(list), {}      # 数値の表の行（data-r）、経過の行の id → 質問項目のページへのリンク、対象の議案の数
        self.ran, self.toji, self.tsugi = [], {}, {}         # 欄の id の並び、開け閉めのできる欄の id → 初めに開いているか、欄の id → 次の欄へのリンク
        self.fukasa = 0                     # 欄を開いた中の、たたみの重なりの数のいちばん大きいもの
        self.mae = []                       # 論点1つ（details.rg-naka）ごとの、中の「残りを表示」の数
        self.zenbu = ""                     # 引用のほかの字の全部（要素ごとに改行）
        self.onaji, self.onaji_ji = [], ""  # 同じ質問項目で取り上げられた事業・制度のリンクと、その欄の字
        self.nokori = []                    # 「残りを表示」ごとの、欄の id、字、中の経過などの行の id、数値の行、論点の表の数
        self.gazo = []                      # 画像（img の属性）
        self.insatsu = 0                    # 印刷のボタンの数
        self.hako = {}                      # 印刷のボタンの属性（印刷の各ページの上と下の欄の字）
        self.erabu, self.midashi = [], {}   # 印刷する欄を選ぶ画面のチェックの行 [欄の id（「全部の論点」の行は空）, 初めのチェック, 字の並び]、欄の id → 見出しと数の字
        self.hanni = ""                     # 印刷の範囲の行
        self.kami, self.kami_ran, self.kami_ji = [], [], {}      # 紙の領域：表の行 dict(k=表の行の字, ran=欄, cells=欄の字, yo=要約, inyo=引用)、欄 (id, 初めに出すか)、欄 → 引用のほかの字
        self.kami_h3 = []                   # 紙の領域の、枠の中の見出し
        self.krow = None                    # いま中にいる、紙の領域の表の行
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
        if t == "img":
            self.gazo.append(a)
            self.bun += [a["alt"]] if a.get("alt") else []
        if a.get("aria-label"):
            self.bun.append(a["aria-label"])
        if a.get("id"):
            self.ids.append(a["id"])
        if a.get("data-r"):
            self.gyo.append(a["data-r"])
        if a.get("data-kami"):
            self.kami_ran.append((a["data-kami"], "ln-pr-off" not in a.get("class", "").split()))
            self.kami_ji[a["data-kami"]] = ""
        if any("rg-kami" in x[3].split() for x in self.st):
            if t in ("h2", "tr"):          # 前の行の終わりの議員の氏名と、次の枠の見出しの論点の番号や、次の行の初めの字は、続けて読まない
                self.zenbu += "\n"
            self.kami_h3 += [""] if t == "h3" else []
            if t == "tr" and {"rg-kz", "rg-kq"} & set(a.get("class", "").split()):          # 紙の途中で切ってよい行の中身（行の名前は、前の見出しの行にある）と、前の行の引用
                self.krow = self.kami[-1]
            elif t == "tr" and "rg-kf" not in a.get("class", "").split():
                # kire は、紙の途中で切ってよい行か（行の名前が、続きの紙にくり返して出る見出しの行にある）
                self.krow = dict(k=a.get("data-k", ""), ran=self.kami_ran[-1][0], cells=[], yo="", inyo="", kire=any("rg-kf" in x[3].split() for x in self.st) and self.st[-1][0] == "thead")
                self.kami.append(self.krow)
            elif t in ("td", "th") and self.krow and "rg-kk" not in a.get("class", "").split():
                self.krow["cells"].append("")
            elif t in ("br", "p") and self.krow and not any(x[0] == "blockquote" for x in self.st):          # 引用の中の改行は、欄の字に数えない
                self.krow["cells"][-1] += "\n"
        kado = next((x[4] for x in reversed(self.st) if x[0] == "article"), "")          # いま中にいる、質問と答弁の行の id
        if t == "li" and kado and any(x[3] == "rg-gian" for x in self.st):
            self.gian[kado] = self.gian.get(kado, 0) + 1
        self.insatsu += t == "button" and "rg-insatsu" in a.get("class", "").split()
        self.hako = a if t == "button" and "rg-insatsu" in a.get("class", "").split() else self.hako
        if t == "input" and any(x[0] == "dialog" for x in self.st):
            self.erabu.append([a.get("data-ryoiki", ""), "checked" in a, []])
        cls, ran = a.get("class", "").split(), next((x[4] for x in reversed(self.st) if x[0] == "section"), "")
        for x in self.st:
            if isinstance(x[5], dict):
                x[5]["ids"] += [a["id"]] if t == "article" or "rg-gyo" in cls and a.get("id") else []
                x[5]["gyo"] += [a["data-r"]] if a.get("data-r") else []
                x[5]["hyo"] += "rg-suji" in cls
        if "rg-mae" in cls:
            self.nokori.append(dict(ran=ran, ji="", ids=[], gyo=[], hyo=0))
        if t == "section" and "ln-sec" in cls:
            self.ran.append(a.get("id", ""))
        if "rg-toji" in cls:
            self.toji[ran] = "open" in a
        if t == "a" and any(x[3] == "rg-owari" for x in self.st):
            self.tsugi[ran] = a.get("href", "")
        if {"rg-naka", "rg-mae"} & set(cls):
            self.fukasa = max(self.fukasa, 1 + sum(bool({"rg-naka", "rg-mae"} & set(x[3].split())) for x in self.st))
        if "rg-naka" in cls:
            self.mae.append(0)
        if "rg-mae" in a.get("class", "").split() and any("rg-naka" in x[3].split() for x in self.st):
            self.mae[-1] += 1
        if t == "a":
            self.href.append(a.get("href", ""))
            if any(x[4] == "s-onaji" for x in self.st) and a.get("href", "")[:1] != "#":         # 欄の終わりの、次の欄へのリンクは除く
                self.onaji.append(a.get("href", ""))
            if kado and a.get("href", "").startswith("iq-"):
                self.gyo_link[kado].append(a["href"])
        if t in KARA:
            return
        self.st.append((t, a.get("data-q"), "data-d" in a or t == "title", a.get("class", ""), a.get("id", "") if t in ("article", "section") else "",
                        self.nokori[-1] if "rg-mae" in cls else None))

    def handle_endtag(self, t):
        if t in KARA:
            return
        if not self.st or self.st[-1][0] != t:
            raise ValueError(f"タグの組が合わない：{t}")
        self.st.pop()
        self.krow = None if t == "tr" else self.krow

    def handle_data(self, d):
        if any(x[0] in ("script", "style") for x in self.st):
            return
        if any(x[4] == "s-onaji" for x in self.st):
            self.onaji_ji += d + "\n"
        if len(self.st) > 2 and self.st[-1][3] == "rg-ake" and self.st[-2][0] == "summary" and self.st[-3][5] is not None:          # 閉じているときの字だけを読む
            self.st[-3][5]["ji"] += d
        if self.erabu and any(x[0] == "dialog" for x in self.st) and any(x[0] == "label" for x in self.st):
            self.erabu[-1][2].append(d)
        if any("ln-sech" in x[3].split() for x in self.st):
            self.midashi.setdefault(next((x[4] for x in reversed(self.st) if x[0] == "section"), ""), []).append(d)
        if any("rg-hanni" in x[3].split() for x in self.st):
            self.hanni += d
        if any("rg-kami" in x[3].split() for x in self.st):
            inyo = any(x[0] == "blockquote" for x in self.st)
            if self.krow:
                self.krow["cells"][-1] += "" if inyo else d
                self.krow["yo"] += d if any(x[3] == "rg-ky" for x in self.st) else ""
                self.krow["inyo"] += d if inyo else ""
            if inyo:
                return
            if self.st[-1][0] == "h3":
                self.kami_h3[-1] += d
            if self.kami_ran:
                self.kami_ji[self.kami_ran[-1][0]] += d
        q = next((x[1] for x in reversed(self.st) if x[1]), None)
        if q:
            self.q[q] = self.q.get(q, "") + d
            return
        self.zenbu += d.strip() + "\n" if d.strip() else ""
        if any(x[2] for x in self.st):
            self.data.append(d)
        elif d.strip():
            self.bun.append(d)
            if any(x[3] == "rg-mihon" for x in self.st):
                self.mihon += d


def ran_mondai(y, keika):
    """事業・制度のページの、初めに開いている欄と、次の欄へのリンクと、たたみの重なり。keika は、経過の行があるか。→ 問題の並び"""
    hiraku = [i for i in y.ran if y.toji.get(i, True)]
    hoshii = [i for i in y.ran if i in rg.HIRAKU] if keika else y.ran[:2]
    tsugi = {i: f"#{z}" for i, z in zip(y.ran, y.ran[1:]) if i in y.toji}
    return ([f"初めに開いている欄 {hiraku}"] if hiraku != hoshii or set(y.ran) - set(y.toji) != set(y.ran) & set(rg.HIRAKU) else []) + (
        [f"次の欄へのリンク {y.tsugi}"] if y.tsugi != tsugi else []) + ([f"たたみの重なり {y.fukasa}"] if y.fukasa > 2 else [])


def erabu_mondai(y, K, jigyo, namae):
    """印刷する欄を選ぶ画面のチェックの行と、紙の領域の欄と、印刷の範囲の行と、各ページの上と下の欄の字。jigyo は、事業・制度のページか、namae は、
    下の左に出すはずの名前（事業・制度のページと、印の一覧。ほかのページは空で、字があることだけを見る）。→ 問題の並び"""
    hoshii, deru = [], []
    keika = [x for x in y.kami if x["ran"] == "s-keika"]
    if jigyo:
        hoshii.append(["s-setsumei", True, [K.B("rg-kami-setsumei")] if K.B("rg-ronten") in y.kami_h3 else y.midashi["s-setsumei"]])
        if keika:
            hoshii += [["s-nendo", True, [K.B("rg-kami-nendo")]], ["s-keika", True, [K.B("rg-insatsu-keika").split("／")[0]]]]
            hoshii += [["", False, [K.B("rg-insatsu-inyo")]]] if any(x["inyo"] for x in keika) else []
        hoshii += [[i, False, y.midashi.get(i)] for i in y.ran if i not in rg.HIRAKU and i != "s-about"]
        # 初めに紙に出す欄：初めのチェックの欄と、画面で初めに開いている欄
        deru = [(x[0], x[1] or bool(y.toji.get(x[0]))) for x in hoshii if x[0]]
    out = [f"チェックの行 {y.erabu} が、欄 {hoshii} と違う"] if y.erabu != hoshii else []
    out += [f"紙の領域の欄 {y.kami_ran} が、{deru} と違う"] if y.kami_ran != deru else []
    if y.hanni != "、".join(x[2][0] for x in hoshii if dict(deru).get(x[0])):
        out.append(f"印刷の範囲の行 {y.hanni}")
    h = [y.hako.get(f"data-{k}", "") for k in ("ue", "hi", "shita", "pb")]
    if h[0] != K.B("gamen-app") or not re.fullmatch(re.escape(K.B("gamen-insatsu-ue-hi", hi="\0")).replace("\0", r"令和\S+年\d+月\d+日"), h[1]) or not h[2] or not h[3] or (
            (jigyo or namae) and h[2] != namae):
        out.append(f"各ページの上と下の欄の字 {h}")
    return out


def kami_mondai(y, D, i, w, nozoku, onaji):
    """事業・制度のページの紙の領域の行と字を、表（teigi/、taio/）の字と比較する。y はページの Yomu、w は、ページの引用（表の行 → 字の集まり）、nozoku は、
    同じ中身なので1つにした計画の記述、onaji は、同じ質問項目で取り上げられた事業・制度。→ 問題の並び"""
    K, B, out = D.K, D.K.B, []
    chu, nashi = B("rg-wakareta"), B("gamen-insatsu-nashi")
    gyo = {x["k"]: x for x in y.kami if x["k"]}
    hoshii = [x["_q"] for t in rg.Data.HYO for x in getattr(D, t)[i] if x["_q"] not in nozoku] + [f"onaji:{j}" for j, _ in onaji]
    aru = [x["k"] for x in y.kami if x["k"] and not x["k"].startswith("nendo:")]
    if sorted(aru) != sorted(hoshii):
        return [f"紙の行 {len(aru)}、表の行 {len(hoshii)}、違うもの {sorted(set(aru) ^ set(hoshii))[:4]}"]

    def onaji_ji(q, na, a, z):
        if a not in ((z,) if isinstance(z, str) else z):
            out.append(f"{q}：{na}の字が違う（{a[:30]}）")

    def bun(s, j):          # 生成AIが書いた文と、読みが分かれたときの注
        return rg.hi_bun(s) + ("\n" + chu if j == "分かれた" else "")
    for x in D.keika[i]:
        r, q = gyo[x["_q"]], x["_q"]
        onaji_ji(q, "要約", r["yo"], rg.hi_bun(x["yoyaku"]))
        onaji_ji(q, "引用", r["inyo"], x["inyo"].replace("\\n", ""))
        shu = {"iq": "mcp-issue-ippan", "sq": "mcp-issue-shitsugi", "sp": "rg-iinkai"}
        onaji_ji(q, "種類", r["cells"][0], B(shu[x["toi"][:2]]) if x["toi"] else K.D("経過の種類", x["shu"]))
        migi = r["cells"][2]
        aru_hazu = [rg.hi(x["hi"]) if x["hi"] else "", x["shutai"]]
        for m in x["moto"].split(","):          # 発言者（議員の答弁の行の、質問した議員の発言を含む）か、資料の名前
            h = D.hatsugen(m) if m.startswith("sp:") else None
            aru_hazu.append(D.shiryo(m)["name"] if not h else h["x"]["name"] if not x["toi"] or not h["giin"] or x["toi"].startswith("sp:") and m == x["moto"].split(",")[0] else "")
        if x["toi"][:2] in ("iq", "sq"):
            aru_hazu.append(B("rg-giin", name=D.sid[x["toi"][3:]]["name"]))
            aru_hazu += [D.shitsumon_mei(D.shitsumon_no(x))] if x["toi"].startswith("iq:") else D.gian_narabi(x) if len(D.gian_narabi(x)) <= rg.MISERU_GIAN else [
                f'{B("rg-gian-taisho")}（{len(D.gian_narabi(x))}）']
        out += [f"{q}：右の欄に「{t}」が無い" for t in aru_hazu if t not in migi]
    def sue(t, x):          # 文の下に添える字：これからは、時期と、その後。計画の記述は、引用の見出しと、書き写しの字の注
        if t == "korekara":
            return (f'\n{B("hyo-jiki")}：{x["jiki"]}' if x["jiki"] else "") + (f'\n{B("rg-sonogo")}：{bun(x["sonogo"], x["sonogo_jotai"])}' if x["sonogo"] else "")
        if t == "kisai" and x["inyo"]:
            return "\n" + B("rg-inyo") + (f'\n{K.D("引用の字の種類", x["inyo_shu"])}' if x["inyo_shu"] in K.data["引用の字の種類"] else "")
        return ""
    for t, c, j, n in (("yoin", "yoin", "yoin_jotai", 0), ("korekara", "nani", "nani_jotai", 0), ("kisai", "naiyo", "naiyo_jotai", 1)):
        for x in getattr(D, t)[i]:
            if x["_q"] in gyo:
                onaji_ji(x["_q"], "文", gyo[x["_q"]]["cells"][n], bun(x[c], x[j]) + sue(t, x))
    # 数値と計画の記述の引用：画面の引用と同じに、表の字と、改行も含めて同じ
    for x in D.suji[i] + D.kisai[i]:
        if x["_q"] in gyo:
            onaji_ji(x["_q"], "引用", gyo[x["_q"]]["inyo"], x["inyo"].replace("\\n", "\n"))
    for x in D.suji[i]:
        kj = "、".join(x[c] for c in ("kubun", "jiten") if x[c]) or nashi
        onaji_ji(x["_q"], "数値", gyo[x["_q"]]["cells"][:4], [[x["komoku"], kj, x["atai"], x["shurui"] or nashi]])
        kaki = f'\n{K.D("引用の字の種類", x["inyo_shu"])}' if x["inyo_shu"] in K.data["引用の字の種類"] else ""
        onaji_ji(x["_q"], "引用の行", gyo[x["_q"]]["cells"][5:], [["\n" + B("rg-inyo") + kaki] if x["inyo"] else []])
    for x in D.yosan[i]:
        v, c = D.jigyo(x["jigyo"]), gyo[x["_q"]]["cells"]
        onaji_ji(x["_q"], "予算", [c[0], c[1].split("\n")[0], c[2]], [[v["nendo"], v["name"], v["gaku"]]])
        out += [] if v["shiryo"]["name"] in c[3] else [f"{x['_q']}：もとの資料の名前が無い"]
    for x in D.shiteki[i]:
        onaji_ji(x["_q"], "指摘", gyo[x["_q"]]["inyo"], {t.replace("\n", "") for t in w[x["_q"]]})
    for j, d in onaji:
        onaji_ji(j, "名前と日", gyo[f"onaji:{j}"]["cells"], [[D.name(j), rg.hi(d)]])
    # 紙の途中で切ってよい行は、年度ごとの表の1年度の全部と、指摘の長い引用だけ。どちらも、行の名前が見出しの行にある
    nagai = {x["_q"] for x in D.shiteki[i] if len(gyo[x["_q"]]["inyo"]) >= 2 * rg.INYO_JI * max(rg.NOKOSU_GYO, -(-len(gyo[x["_q"]]["cells"][1]) // rg.RAN_JI))}
    chigau = [x["k"] for x in y.kami if x["kire"] != (x["k"].startswith("nendo:") or x["k"] in nagai) and x["k"]]
    out += [f"紙の途中で切ってよい行が、決まりと違う {chigau[:4]}"] if chigau or any(x["kire"] and not x["cells"][0] for x in y.kami) else []
    setsumei = y.kami_ji["s-setsumei"]
    out += [f"説明の文が無い（{t[:20]}）" for t in rg.bun_wakeru(D.page[i]["setsumei"]) if rg.hi_bun(t) not in setsumei]
    out += [f"説明と、論点の一覧の見出し {y.kami_h3}"] if y.kami_h3 != ([K.T("項目の表 nani"), B("rg-ronten")] if D.naka.get(i) else []) else []
    out += [f"論点の一覧に {n} の名前が無い" for n in D.naka.get(i, []) if D.name(n) not in setsumei]
    return out + nendo_mondai(y, D, i)


def nendo_mondai(y, D, i):
    """紙の領域の、年度ごとの表が、経過の表から数え直したものと同じで、日の新しい順か。議員は、質問項目ごとに1行ずつで、まとめない。→ 問題の並び"""
    K, B, out = D.K, D.K.B, []
    rows = [x for x in y.kami if x["ran"] == "s-nendo"]
    if not D.keika[i]:
        return ["経過の行が無いのに、年度ごとの表がある"] if rows else []
    head, g = rows[0]["cells"], rg.group(D.keika[i], "hi")
    nen = collections.defaultdict(list)
    for h, xs in g.items():
        nen[rg.nendo(h) or B("gamen-insatsu-nashi")] += xs
    if sorted(x["cells"][0] for x in rows[1:]) != sorted(nen):
        return [f"年度の行 {[x['cells'][0] for x in rows[1:]]}"]
    for r in rows[1:]:
        c = {a: [t for t in z.split("\n") if t] for a, z in zip(head, r["cells"])}
        iq, sq, hoka = {}, collections.defaultdict(set), collections.Counter()
        for x in nen[r["cells"][0]]:
            if x["toi"].startswith("iq:"):
                d = rg.hi(x["hi"])
                iq[D.shitsumon_no(x)] = (x["hi"], "　".join(t for t in (d if x["hi"][5:7] < "04" else d.partition("年")[2], D.shitsumon_mei(D.shitsumon_no(x)), B("rg-giin", name=D.sid[x["toi"][3:]]["name"])) if t))
            elif x["toi"].startswith("sq:"):
                sq["、".join(D.gian_narabi(x)) if len(D.gian_narabi(x)) <= rg.MISERU_GIAN else f'{B("rg-gian")} {len(D.gian_narabi(x))}', tuple(D.gian_narabi(x))].add(x["toi"])
            else:
                hoka[B("rg-iinkai") if x["toi"] else K.D("経過の種類", x["shu"])] += 1
        a = c.get(B("mcp-issue-ippan"), [])
        hi = {t: d for d, t in iq.values()}
        if sorted(a) != sorted(t for _, t in iq.values()) or [hi[t] for t in a] != sorted((hi[t] for t in a), reverse=True):
            out.append(f"{r['cells'][0]}：一般質問の行が、表から数え直したものと違うか、日の順でない")
        if sorted(c.get(B("mcp-issue-shitsugi"), [])) != sorted("　".join(t for t in (na, B("gamen-kazu-shitsumon", n=len(v))) if t) for (na, _), v in sq.items()):
            out.append(f"{r['cells'][0]}：議案への質疑の行")
        if sorted(c.get(B("sagasu-sonota"), [])) != sorted(f"{k} {n}" for k, n in hoka.items()):
            out.append(f"{r['cells'][0]}：ほかの種類の数")
    d = [max(x["hi"] for x in nen[r["cells"][0]] if len(x["hi"]) > 4) for r in rows[1:] if any(len(x["hi"]) > 4 for x in nen[r["cells"][0]])]
    return out + ([] if d == sorted(d, reverse=True) else ["年度の行が、新しい順でない"])


def nokori_mondai(y, K, shu, naka):
    """「残りを表示」の字が、たたみの中の行と合うか。shu は、経過の行の id → 種類、naka は、数値の行 → 論点（空は、論点に付かない行）。→ 問題の並び"""
    out = []
    for x in y.nokori:
        if x["ran"] == "s-keika":
            c = collections.Counter(K.B("gamen-waku-gikai-m") if shu[i] in rh.SHITSUMON else K.D("経過の種類", shu[i]) for i in x["ids"])
            hoshii = K.B("rg-nokori-shu", shu="、".join(f"{a} {n}" for a, n in c.items())) if c else ""
        elif x["ran"] == "s-suji":
            key = "rg-nokori-suji-hoka" if x["hyo"] else "rg-nokori-suji" if all(naka[q] for q in x["gyo"]) else "rg-nokori"
            hoshii = K.B(key, n=len(x["gyo"]))
        else:
            hoshii = K.B("rg-nokori", n=re.sub(r"\D", "", x["ji"]))
        out += [f"「{x['ji']}」が、中の行（{hoshii}）と違う"] if x["ji"] != hoshii else []
    return out


RE_KAGI = re.compile(r"「([^「」]+)」")


def tsukai_kensa(out, y, D, hyo):
    """「使い方」のページ：文の表の行、画像、「」の字、会議録の範囲。y は、ページの Yomu。→ 問題の並び"""
    import gamen_tsukai as gt
    import ronten_gamen_tsukai as rt
    K, H = D.K, rt.Hyo()
    # 会議録の範囲を、経過の表の、発言の ID の中の日から数え直す
    hi = [m for x in hyo["taio/ronten-keika"] for m in re.findall(r"sp:[^,/]*_(\d{8})_", x["moto"])]
    hani = K.B("kikan", **{k: rg.nendo(f"{d[:4]}-{d[4:6]}") for k, d in (("a", min(hi)), ("z", max(hi)))})
    ji = y.zenbu.split("\n")
    ng = [f"文の表の行が、ページに無い（{t}）" for r in H.rows for t in ([r["koumoku"], r["naiyo"].replace("{hani}", hani)] if r["shu"] != "gazo" else [])
          if t and not t.startswith("{") and t not in ji and not (r["shu"] == "setsu" and K.B("gamen-tg-midashi", n=r["setsu"], dai=t) in ji)]
    ng += [f"{k} の行が、ページに無い" for k in K.design.h2 if re.match("gamen-ab-(sk|hn)-", k) and K.B(k, hi="", commit="", repos="").partition("｜")[0] not in ji]
    with open(os.path.join(out, gt.DIR, gt.ICHI), encoding="utf-8") as f:
        ichi = json.load(f)
    if [(g["src"], g["alt"]) for g in y.gazo] != [(f"{gt.DIR}/{g}.png", H.gazo[g]["naiyo"]) for g in H.gazo] or set(ichi) != set(H.gazo):
        ng.append("画像の並びか代わりの文が、文の表と違う")
    ng += [f"画像が無い（{g['src']}）" for g in y.gazo if not os.path.isfile(os.path.join(out, g["src"]))]
    kotoba = {x.partition("（{")[0] for t in [*K.rg.values(), *K.design.h2.values(), *(v[0] for v in K.design.h1.values())] for x in (t, t.partition("｜")[0])}
    for r in H.rows:
        for w in RE_KAGI.findall(r["koumoku"] + r["naiyo"]):
            data = r["shu"] == "gazo" and (w in {D.name(i) for i in D.page} or w in r["page"])        # 代わりの文の、事業・制度の名前と、入力した言葉
            ng += [f"「{w}」が、画面の言葉の表に無い"] if w not in kotoba and not data else []
    return ng


# 「使い方」の画像の組ごとの、PC の画像、スマホの画像、たたみの見出しが見えているかと、見えていない説明の行の数
TSUKAI_MIE = """()=>({kumi:[...document.querySelectorAll('.rg-gz')].map(g=>['.rg-pcg img',':scope>.ln-tg img','.rg-pcg>summary'].map(s=>g.querySelector(s).checkVisibility())),
gyo:[...document.querySelectorAll('main dt,main dd')].filter(e=>!e.checkVisibility()).length})"""


def tsukai_browser(out):
    """「使い方」のページの番号の印：画像の中にあり、重ならず、幅 1280px で、画面の字に重ならない。画像が全部読める。→ 問題の並び"""
    import gamen_browser as gb
    import gamen_tsukai as gt
    with open(os.path.join(out, gt.DIR, gt.ICHI), encoding="utf-8") as f:
        ji = {v["file"]: v["ji"] for v in json.load(f).values()}
    ng = []
    with Browser() as b:
        for w in HABA:
            pg = b.hiraku(os.path.join(out, rg.TSUKAI), w)
            pg.evaluate("document.querySelectorAll('img').forEach(i=>i.loading='eager')")
            # 開く前の形：幅の狭い画面では PC の画像がたたまれ、幅の広い画面では両方が見える。文の表の行は、どちらでも全部見える
            x = pg.evaluate(TSUKAI_MIE)
            if x["kumi"] != [[w > 767, True, w < 768]] * len(x["kumi"]) or not x["kumi"] or x["gyo"]:
                ng.append(f"幅{w}：開く前の、PC の画像、スマホの画像、見出しの見え方 {x}")
            if w < 768:
                for i in range(len(x["kumi"])):
                    pg.locator(".rg-pcg>summary").nth(i).click()
            try:
                pg.wait_for_function("[...document.images].every(i=>i.complete&&i.naturalWidth>0)", timeout=20000)
            except Exception as e:
                ng.append(f"幅{w}：画像を読めない（{type(e).__name__}）")
            x = pg.evaluate(gb.JS_TSUKAI, ji)
            ng += [f"幅{w}：印が{t} {v}" for k, t in (("soto", "画像の外"), ("kasanari", "重なる"), ("mienai", "見えない")) for v in x[k]]
            ng += [f"幅{w}：印が画面の字に重なる {v}" for v in x["moji"]] if w == 1280 else []
            narabi = pg.evaluate("[...document.querySelectorAll('.rg-gz')].every(g=>{const [a,b]=[...g.children].map(e=>e.getBoundingClientRect());return innerWidth>1247?b.left>=a.right:b.top>=a.bottom})")
            ng += [] if x["n"] and narabi else [f"幅{w}：印が無いか、PC とスマホの画像の並びが違う"]
            pg.close()
    return ng


RE_GIIN_KAZU = re.compile(r"\S 議員\n?[ 　]*[（(]?\d+(?:件|回|問|）|\)|\n)")      # 議員の名前のすぐあとの数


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


def kotoba_kensa(K, src, js=""):
    """ページを作るツールの文 src（1つか、ファイルごとの並び。と、検索のスクリプト js）と、docs/design.md 3節の表が合うか。→ 問題の並び"""
    srcs = [src] if isinstance(src, str) else src
    moji, src = "\n".join(map(bs.gamen_moji, srcs)), "\n".join(srcs)
    hiku = set(rg.RE_JS_KEY.findall(js))
    gyo = set(moji.split("\n")) | hiku
    out = [f"新しい版の画面の言葉の行「{k}」を、ツールが引いていない" for k in K.rg if k not in gyo and k not in {i for v in K.data.values() for i in v.values()}]
    out += [f"データの側「{na}」を、ツールが引いていない" for na in K.data if na not in gyo]
    out += [f"ツールが引く ID「{k}」が、新しい版の画面の言葉の表に無い" for k in sorted(gyo) if re.fullmatch(r"rg-[a-z0-9-]+", k) and k in src
            and re.search(r'(?:\bb|\bB|gyo)\(\s*"' + re.escape(k) + '"', src) and k not in K.rg]
    out += [f"検索のスクリプトが引く ID「{k}」が、画面の言葉の表に無い" for k in sorted(hiku) if k not in K.rg and k not in K.design.h2]
    out += [f"検索のスクリプトに、画面の字になる字がある（{x}）" for x in re.findall(r"[^\x00-\x7f]+", js)[:5]]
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


def tool_src():
    """ページを作るツールの文：tools/ronten_gamen.py と、テーマのページの tools/ronten_gamen_thema.py。"""
    out = []
    for p in (TOOL, TOOL_THEMA):
        with open(p, encoding="utf-8") as f:
            out.append(f.read())
    return out


def data_kensa(K, hyo):
    """データの側の値が、表にあり、表の値の全部に行があるか。→ 問題の並び"""
    out = []
    for na, retsu in DATA_RETSU.items():
        aru = {y for t, c in retsu for x in hyo[t] for y in (x[c].split(";") if c == "shirushi" else [x[c]])}
        kaku = set(K.data[na])
        nozoku = {"引用の字の種類": {"", "moji"}, "経過の種類": set(rh.SHITSUMON), "これからの区分": set(), "移った先の分け方": {"まとめた", "分かれた"}}.get(na, {""})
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
            if (t, n) in nozoku or not x["ronten"] or x.get("dasanai"):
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


def buhin_q(out):
    with open(os.path.join(out, rg.BUHIN), encoding="utf-8") as f:
        return set(re.findall(r'data-q="([^"]+)"', f.read()))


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
    shitsumon = max(glob.glob(os.path.join(out, "iq-*.html")), key=os.path.getsize)
    return [(a, f"{i}.html") for a, i in e] + [("質問項目のページ", os.path.basename(shitsumon)), ("検索のページ", rg.SAGASU), ("分野の一覧", os.path.basename(bunya)), *mae_erabu(hyo), ("置く先の無いものの一覧", rg.NASHI), ("トップページ", rg.INDEX), *(("印の一覧", f) for f, _ in rg.SHIRUSHI_PAGE.values()), *(("テーマのページ", f"{x['ronten']}.html") for x in hyo["taio/ronten-thema"]), ("使い方のページ", rg.TSUKAI),
                                                           ("部品の一覧", rg.BUHIN)]


# 横に動かせる所（表の枠、欄の帯、「使い方」のページの画像）の中は、はみ出しに数えない
SHIRABE = """()=>{document.querySelectorAll('details').forEach(d=>d.open=true);const w=document.documentElement.clientWidth,o=[],s=[];
document.querySelectorAll('body *').forEach(e=>{const r=e.getBoundingClientRect();if(!r.width||e.closest('.ln-sr'))return;
if(r.right>w+1&&!(e.parentElement&&e.parentElement.closest('.ln-hyo-w,.rg-obi ul,.ln-tg')))o.push(e.tagName+'.'+e.className+' '+Math.round(r.right));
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

    def hiraku(self, path, w, h=844, sp=False, ugoki=True, bai=1, js=True):
        """path が None のときは、ページを開かない。ugoki は、なめらかな動きをするか（しないときは、動きを減らす設定にする）。bai は、画素の数の倍率、
        js は、スクリプトを動かすか。"""
        pg = self.br.new_page(viewport={"width": w, "height": h}, is_mobile=sp, has_touch=sp, reduced_motion="no-preference" if ugoki else "reduce",
                              device_scale_factor=bai, java_script_enabled=js)
        pg.mondai = []
        pg.on("pageerror", lambda e: pg.mondai.append(f"スクリプトの誤り：{e}"))
        pg.on("request", lambda r: None if r.url.startswith("file:") else pg.mondai.append(f"外への通信：{r.url}"))
        if path:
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


def onaji_hoshii(hyo, D):
    """経過の表から数え直した、同じ質問項目で取り上げられた事業・制度：ページ → [(ID, 日)]（日の新しい順。同じ日は ID の順）。"""
    koumoku, page = collections.defaultdict(set), collections.defaultdict(set)
    for x in hyo["taio/ronten-keika"]:
        if x["toi"].startswith("iq:"):
            k = D.shitsumon_no(x)
            koumoku[k].add(x["ronten"])
            page[x["ronten"]].add(k)
    out = {}
    for i, ks in page.items():
        hi = collections.defaultdict(set)
        for k in ks:
            for j in koumoku[k] - {i}:
                hi[j].add(D.seg[k[0]]["date"])
        ID = sorted(hi)
        out[i] = sorted(((j, max(hi[j])) for j in ID), key=lambda a: a[1], reverse=True)
    return out


# 見えている、押せる所の高さ：欄の帯のリンク、「論点の一覧」のボタンと並び、閉じた欄の見出し、論点の行、論点の名前の操作と画面に残る帯、「…を表示」、名前のあるたたみ、
# 左の一覧、この中の並び、論点の要因・数値・経過へのリンク、欄と論点の終わり、戻る、ページの上へ
TAKASA = """()=>[...document.querySelectorAll('.rg-obi a,.rg-ichiran-btn,.rg-toji>summary,.rg-hari,.rg-sb,.rg-owari>*,.rg-naka>summary,.rg-maru,.rg-tatami>summary,.rg-hidari a,.rg-naka-narabi a,.rg-iki a,.rg-nh a,.rg-modoru,.rg-ue a,.rg-insatsu')].map(e=>[e.className||e.parentElement.className||
e.parentElement.parentElement.parentElement.className,e.getBoundingClientRect()]).filter(x=>x[1].width&&x[1].height).map(x=>[x[0],x[1].height,x[1].width])"""
IMA = """()=>{const n=document.querySelector('.rg-obi'),r=n&&n.getBoundingClientRect(),
u=document.querySelector('.rg-ue a').getBoundingClientRect(),i=n&&n.querySelector('a[aria-current]'),q=i&&i.getBoundingClientRect(),f=document.querySelector('.ln-foot').getBoundingClientRect();
return {obi:n?[...n.querySelectorAll('a[aria-current]')].map(a=>a.getAttribute('href')):[],top:r&&r.top,h:r&&r.height,ue:[u.top,u.bottom,u.left,u.right,u.height,u.width],mieru:!!q&&q.left>=0&&q.right<=innerWidth,foot:f.top,W:innerWidth,H:innerHeight}}"""


def utsuri_kensa(out, pages):
    """欄の帯、ページの上へ、論点の一覧、押せる所の高さ、印刷の形。→ 問題の並び"""
    ng = []
    with Browser() as b:
        for na, f in pages:
            for w, h in ((390, 844), (1280, 900)):
                m = []
                pg = b.hiraku(os.path.join(out, f), w, h, ugoki=False)
                hajime = pg.evaluate(IMA)
                if hajime["ue"][0] < h and hajime["foot"] > 2 * h:
                    m.append("ページの頭で、ページの上へが残っている")
                pg.evaluate("document.querySelectorAll('details').forEach(d=>d.open=true)")
                pg.evaluate("document.querySelectorAll('.rg-naka-narabi').forEach(e=>e.hidden=false)")          # 「この中の並び」も開いて、高さを見る
                t = pg.evaluate(TAKASA)
                pg.evaluate("document.querySelectorAll('.rg-naka-narabi').forEach(e=>e.hidden=true)")
                m += [f"押せる所の高さ {x}" for x in t if x[1] < OSERU][:5]
                aru = pg.locator(".rg-obi").count()
                if pg.evaluate("getComputedStyle(document.querySelector('.ln-bar')).position") != "static" or pg.evaluate(UE) != (OBI if aru else 0):
                    m.append(f"上に残る高さ {pg.evaluate(UE)}（上の帯は残さず、欄の帯だけが残るはず）")
                if aru:
                    saki = pg.evaluate("[...document.querySelectorAll('.rg-obi>ul a')].map(a=>a.getAttribute('href'))")
                    m += [f"欄の帯のリンクの先が無い {x}" for x in saki if not pg.locator(f'[id="{x[1:]}"]').count()]
                    if saki != pg.evaluate("[...document.querySelectorAll('main section.ln-sec')].filter(e=>!e.parentElement.closest('section')).map(e=>'#'+e.id)"):
                        m.append("欄の帯と、ページの欄が違う")
                    for x in saki:
                        pg.evaluate("x=>document.querySelector(`.rg-obi>ul a[href=\"${x}\"]`).click()", x)
                        pg.wait_for_timeout(60)
                        y = pg.evaluate(IMA)
                        if y["obi"] != [x] or not y["mieru"]:
                            m.append(f"欄の帯：{x} を押したあとの、いまの欄 {y['obi']}、見えるか {y['mieru']}")
                        if abs(y["top"]) > 1 and pg.evaluate("scrollY") > hajime["top"]:
                            m.append(f"欄の帯が画面の上に残っていない {y['top']}")
                        if y["h"] > OBI_MAX:
                            m.append(f"欄の帯の高さ {y['h']}")
                        if pg.evaluate("scrollY>innerHeight") and (y["ue"][1] > h or y["ue"][3] > w or min(y["ue"][4:]) < 44 or y["ue"][1] > y["foot"] or y["ue"][0] < y["h"]):
                            m.append(f"ページの上への場所 {y['ue']}")
                pg.emulate_media(media="print")
                if pg.locator(".rg-obi:visible,.rg-ichiran-btn:visible,.rg-ichiran:visible,.rg-ue:visible,.rg-hari:visible,.rg-owari:visible,.rg-hidari:visible,.rg-sosa:visible,.rg-zen:visible,.rg-sb:visible,.rg-modoru:visible,.rg-hk:visible").count():
                    m.append("印刷の形に、画面に残る部品か、欄と論点の終わりが出ている")
                ng += [f"{na} {f} 幅{w}：{x}" for x in m]
                pg.close()
            path = os.path.join(out, f)
            ng += [f"{na} {f} {x}" for x in js_nashi(b, path) + orikaeshi_kensa(b, path) + (ichiran_kensa(b, path) if f != rg.BUHIN else [])]
    return ng


def toji_ji(t):
    """「…を表示」の字 → 開いたあとの「…を閉じる」の字。"""
    return t.replace("を表示", "を閉じる")


def js_nashi(b, path):
    """スクリプトが動かないとき：欄の帯が見え、リンクで欄へ移り、見出しが見え、押しても動かないボタンと並びが見えない。論点は、details のまま開く。→ 問題の並び"""
    m = []
    for w, h in ((390, 844), (1280, 900)):
        pg = b.hiraku(path, w, h, ugoki=False, js=False)
        if pg.locator(".rg-obi").count():
            if not pg.locator(".rg-obi").is_visible() or pg.locator(".rg-ichiran-btn:visible,.rg-ichiran:visible,.rg-tojiru:visible,.rg-hari:visible,.rg-hna:visible,.rg-hidari:visible,.rg-sb:visible,.rg-modoru:visible").count():
                m.append("欄の帯が見えないか、動かないボタンが見える")
            a = pg.locator(".rg-obi>ul a").last
            saki = a.get_attribute("href")
            a.click()
            pg.wait_for_timeout(100)
            r = pg.locator(f'[id="{saki[1:]}"]').bounding_box()
            if not r or not OBI <= r["y"] < h:
                m.append(f"欄の帯のリンクで、{saki} へ移らない（{r}）")
        for n in range(min(2, pg.locator(".rg-naka:visible").count())):          # 論点の行（閉じた欄の中のものを除く）
            d = pg.locator(".rg-naka:visible").nth(n)
            if d.get_attribute("open") is None:          # 部品の一覧には、初めから開いているものがある
                d.locator(":scope>summary").click()
            if not d.locator(":scope>.rg-nakain").is_visible():
                m.append("論点を押しても、中身が出ない")
        if pg.locator(".rg-ron").count() and pg.locator(".rg-ronm>.rg-naka>summary:visible").count() != pg.locator(".rg-ronm>.rg-naka").count():
            m.append("論点を開くと、ほかの論点の行が消える")
        if pg.locator(".rg-maru:visible").count():
            a = pg.locator(".rg-maru:visible").first
            mae = a.inner_text()
            a.click()
            if a.inner_text() != toji_ji(mae) or not a.locator("xpath=../*[last()]").is_visible():
                m.append(f"「{mae}」を押しても開かないか、字が変わらない（{a.inner_text()}）")
        m = [x if x.startswith("幅") else f"幅{w}、スクリプトなし：{x}" for x in m]
        pg.close()
    return m


# 「論点の一覧」の、ボタンと並びの見え方：[ボタン, 並び, 開いているという印]
ICHIRAN = """()=>{const b=document.querySelector('.rg-ichiran-btn'),l=document.querySelector('.rg-ichiran');return [b.checkVisibility(),l.checkVisibility(),b.getAttribute('aria-expanded')]}"""


def ichiran_kensa(b, path):
    """欄の帯の「論点の一覧」：幅 768px 以上でボタンが見え、押すと並びが開く。Esc、外、並びの中の論点を押すと閉じる。論点を押すと、その論点が開いて見出しが
    見える。幅 767px 以下では出ない。→ 問題の並び"""
    m = []
    for w, h in ((767, 900), (768, 900), (1023, 768), (1280, 900), (1920, 1080)):
        pg = b.hiraku(path, w, h, ugoki=False)
        if not pg.locator(".rg-ichiran-btn").count():
            pg.close()
            return []
        x = pg.evaluate(ICHIRAN)
        if x != [w > 767, False, "false"]:
            m.append(f"幅{w}：論点の一覧の、初めの見え方 {x}")
        wakeru = w > 1023 and pg.locator(".rg-hidari").count() > 0          # 論点を選ぶと、左の一覧が出て、ボタンが消える形か
        if w > 767:
            btn = pg.locator(".rg-ichiran-btn")
            for na, tojiru in (("Esc", lambda: pg.keyboard.press("Escape")), ("外", lambda: pg.locator(".ln-page h1").click(position=dict(x=4, y=4))), ("もう1度ボタン", btn.click)):
                btn.click()
                r = pg.locator(".rg-ichiran").bounding_box()
                if pg.evaluate(ICHIRAN) != [True, True, "true"] or not r or r["x"] < 0 or r["x"] + r["width"] > w or r["y"] + r["height"] > h:
                    m.append(f"幅{w}：論点の一覧が開かないか、画面に入らない {r}")
                tojiru()
                if pg.evaluate(ICHIRAN) != [True, False, "false"]:
                    m.append(f"幅{w}：論点の一覧が、{na}で閉じない")
                if na == "Esc" and not pg.evaluate("document.activeElement.matches('.rg-ichiran-btn')"):
                    m.append(f"幅{w}：Esc で閉じたあと、ボタンに戻らない")
            saki = pg.evaluate("[...document.querySelectorAll('.rg-ichiran a')].map(a=>a.getAttribute('href'))")
            for s in dict.fromkeys((saki[0], saki[len(saki) // 2], saki[-1])):
                if not btn.is_visible():
                    pg.locator(".rg-ronm>.rg-naka[open]>.rg-sosa>.rg-shimeru").click()
                    pg.evaluate(TOMARU)
                btn.click()
                a = pg.locator(f'.rg-ichiran a[href="{s}"]')
                if min(a.bounding_box()["height"], btn.bounding_box()["height"]) < OSERU:
                    m.append(f"幅{w}：論点の一覧の、押せる所の高さ")
                a.click()
                pg.evaluate(TOMARU)
                y = pg.evaluate("s=>{const t=document.querySelector(s),r=t.getBoundingClientRect();return [t.tagName!=='DETAILS'||t.open,r.top,r.height]}", s)
                if not y[0] or not OBI <= y[1] < h or not y[2] or pg.evaluate(ICHIRAN)[1]:
                    m.append(f"幅{w}：論点の一覧の {s} を押した先 {y}")
                if btn.is_visible() == (wakeru and pg.evaluate("s=>document.querySelector(s).tagName==='DETAILS'", s)):
                    m.append(f"幅{w}：{s} を選んだあとの、論点の一覧のボタンの出し方")
        m += pg.mondai
        pg.close()
    return m


# 文節で折り返す所（BUN）と、折り返さない所（SEMAI）。画面では BUN だけに、印刷では、どちらにも当たらない（紙の表の見出し rg-kt th は、前からの指定）
BUN = ".rg-setsumei>li>p,.rg-yo,.rg-items p:not(.ln-hosoku),.ln-ibun,.ln-q blockquote,.ln-turn blockquote,.rg-naka>summary h3,.rg-hari>span,.rg-hn"
SEMAI = ".ln-kazu *,.rg-obi>ul *,.rg-hyo *,.ln-crumb *,button:not(.rg-hari),summary:not(.rg-naka>summary),.rg-naka>summary .ln-hosoku,.rg-hidari .ln-hosoku,.ln-bar *"
ORIKAESHI = """([b,s])=>{const q=s=>[...document.querySelectorAll(s)].filter(e=>!e.closest('.rg-kami')),f=e=>{const c=getComputedStyle(e);return c.wordBreak==='auto-phrase'||c.textWrapStyle==='pretty'},
g=q('.ln-has-side :is(p,dd,blockquote)').filter(e=>e.textContent.trim()&&e.checkVisibility()).map(e=>[e.className||e.tagName,e.getBoundingClientRect().width/parseFloat(getComputedStyle(e).fontSize),e.matches('.ln-hosoku,.spk')?52:46,e.matches('.rg-iki,.rg-ko,.rg-nendo')]).filter(x=>!x[3]);
return {bun:q(b).filter(e=>getComputedStyle(e).wordBreak!=='auto-phrase').map(e=>e.className||e.tagName),semai:q(s).filter(f).map(e=>e.className||e.tagName),zen:q('body *').filter(f).length,nagai:g.filter(x=>x[1]>x[2]+.05).map(x=>x.slice(0,2))}}"""


def orikaeshi_kensa(b, path):
    """文章の折り返しと、1行の長さ（46em。補足の字は 52em）。→ 問題の並び"""
    pg, m = b.hiraku(path, 1920, 1080), []
    pg.evaluate("document.querySelectorAll('details').forEach(d=>d.open=true)")
    x = pg.evaluate(ORIKAESHI, [BUN, SEMAI])
    for k, na in (("bun", "文節で折り返していない文章"), ("semai", "文節で折り返している、幅の狭い所"), ("nagai", "1行が長すぎる文章")):
        m += [f"{na} {x[k][:4]}（{len(x[k])}）"] if x[k] else []
    pg.emulate_media(media="print")
    n = pg.evaluate(ORIKAESHI, [BUN, SEMAI])["zen"]
    m += [f"印刷の形に、文節の折り返しが当たっている（{n}）"] if n else []
    pg.close()
    return m


def kirikae_mondai(c):
    """スタイルの、幅の切り替えの値が、決めたものだけか。c は、作ったスタイルの字。→ 問題の並び"""
    aru = {int(x) for x in re.findall(r"@media[^{]*?-width:\s*(\d+)px", c)}
    return [f"幅の切り替え {sorted(aru)}"] if aru != KIRIKAE else []


def ichiran_mondai(h, y, naka):
    """事業・制度のページの「論点の一覧」が、経過の欄の論点と、並びも同じか。h はページの HTML、naka は、ページの論点。→ 問題の並び"""
    a = re.findall(r'<li><a href="#n-([^"]+)">', h.partition('class="rg-ichiran"')[2].partition("</nav>")[0])
    hoshii = [i[2:] for i in y.ids if i.startswith("n-") and i != "n-hoka"]
    return [] if a == hoshii and sorted(a) == sorted(naka) else [f"論点の一覧 {len(a)}、経過の欄の論点 {len(hoshii)}"]


RE_GYO = re.compile(r'<details class="rg-naka" id="(n-[^"]+)"(?: open)?><summary><h3>(.*?)</h3><span class="ln-hosoku">(.*?)</span></summary>')
RE_HIDARI = re.compile(r'<li><a href="#(n-[^"]+)"><span class="rg-hn">(.*?)</span><span class="ln-hosoku">(.*?)</span></a></li>')
RE_TSUGI_RONTEN = re.compile(r'<div class="rg-owari rg-owari-ronten"><button [^>]*>.*?</button>(?:<a href="#([^"]+)">(.*?)</a>)?</div>')
RE_MARU = re.compile(r'<summary class="rg-maru"><span class="rg-ake">(.*?)</span><span class="rg-shime">(.*?)</span></summary>')


def hidari_mondai(K, h, tsugi_id="rg-tsugi-ronten"):
    """事業・制度のページの左の一覧が、論点の行と、名前、数、日、並びも同じで、論点の行が2つ以上のページだけにあり、論点の終わりの「次の論点」が、次の論点の行を指すか
    （最後の論点と「そのほかの経過」には無い）。h はページ（テーマのページでは、欄）の HTML、tsugi_id は、「次の論点」の文の ID。→ 問題の並び"""
    gyo, ichi = RE_GYO.findall(h), RE_HIDARI.findall(h.partition('<nav class="rg-hidari"')[2].partition("</nav>")[0])
    out = [] if ichi == (gyo if len(gyo) > 1 else []) else [f"左の一覧 {len(ichi)}、論点の行 {len(gyo)}"]
    hoshii = [(b[0], K.B(tsugi_id, name="\0").replace("\0", b[1])) if b[0] != "n-hoka" else ("", "") for b in gyo[1:]] + [("", "")] * bool(gyo)
    tsugi = RE_TSUGI_RONTEN.findall(h)
    out += [f"次の論点へのリンク {[a for a, _ in tsugi][:4]}"] if tsugi != hoshii else []
    zen = h.count('class="rg-zen" hidden') - 2 * sum(x.partition('<div class="rg-owari ')[0].count('class="ln-more') > 1 for x in h.split('<details class="rg-naka" id="n-')[1:])
    return out + ([f"「すべて開く」の数が、決まりと違う（{zen}）"] if zen != (len(gyo) > 1) else [])


def maru_mondai(h):
    """「…を表示」のたたみの、開いたあとの字が「…を閉じる」で、ほかの形の「…を表示」が無いか。→ 問題の並び"""
    x = RE_MARU.findall(h)
    return [f"「{a}」と「{z}」" for a, z in x if "を表示" not in a or z != toji_ji(a)] + (
        ["丸い操作でない「…を表示」がある"] if re.search(r"<summary[^>]*>(?!<span class=\"rg-ake\">)[^<]*を表示", h) or h.count('<summary class="rg-maru">') != len(x) else [])


# 移った先の見出し（id か、画面の部品の選び方）の、画面での場所と、画面に残る部品に隠れていないか
MIDASHI = """s=>{const t=document.querySelector(s),e=t.tagName==='SECTION'?t.querySelector('h2'):t.tagName==='DETAILS'?t.querySelector(':scope>summary h3')||t.firstElementChild:t.querySelector('h3')||t,r=e.getBoundingClientRect(),
p=document.elementFromPoint(r.left+8,r.top+Math.min(r.height,28)/2);return {top:r.top,mieru:e.checkVisibility()&&!!p&&(e.contains(p)||p.contains(e))}}"""
TOMARU = """()=>new Promise(f=>{let y=-1,n=0;(function k(){n=scrollY===y?n+1:0;y=scrollY;n>14?f():requestAnimationFrame(k)})()})"""
HIRAITA = "[...document.querySelectorAll('.rg-toji[open],.rg-naka[open]')].map(d=>d.id||d.parentElement.id)"
HARI = "[...document.querySelectorAll('.rg-hb')].filter(e=>e.checkVisibility({visibilityProperty:true})).map(e=>{const r=e.getBoundingClientRect();return [r.top,r.height,e.closest('.rg-naka').id,r.bottom]})"
UE = """()=>[document.querySelector('.ln-bar'),document.querySelector('.rg-obi')].filter(e=>e&&['sticky','fixed'].includes(getComputedStyle(e).position)&&e.offsetHeight).reduce((a,e)=>a+e.offsetHeight,0)"""
# 丸いボタンに重なる、本文の字とリンク
KASANARI = """()=>{const u=document.querySelector('.rg-ue a').getBoundingClientRect(),o=[],w=document.createTreeWalker(document.querySelector('.ln-shell'),4);
while(w.nextNode()){const n=w.currentNode,e=n.parentElement;if(!n.data.trim()||e.closest('.rg-ue,.ln-sr')||!e.checkVisibility({visibilityProperty:true}))continue;const b=e.getBoundingClientRect();
if(b.bottom<u.top-40||b.top>u.bottom+40)continue;const g=document.createRange();g.selectNodeContents(n);
if([...g.getClientRects()].some(r=>r.width&&r.left<u.right&&r.right>u.left&&r.top<u.bottom&&r.bottom>u.top))o.push(n.data.slice(0,12))}return o}"""


def modoru(pg, osu, na):
    """リンク osu を押して移った所で1度止まり（呼んだ側が、移った先を見る）、次に「戻る」で戻って、問題（無ければ空の字）を返す。"""
    osu.evaluate("e=>e.scrollIntoView({block:'center',behavior:'instant'})")
    pg.wait_for_timeout(100)
    mae, hiraita = osu.bounding_box()["y"], set(pg.evaluate(HIRAITA))
    osu.click()
    pg.wait_for_load_state()
    pg.evaluate(TOMARU)
    yield
    pg.go_back()
    pg.wait_for_load_state()
    pg.evaluate(TOMARU)
    ato = osu.bounding_box()
    if not ato or abs(ato["y"] - mae) > 3:
        yield f"{na}：「戻る」で、もとの位置へ戻らない（{mae} → {ato and ato['y']}）"
    elif hiraita - set(pg.evaluate(HIRAITA)):
        yield f"{na}：「戻る」で、開いていた欄か論点が閉じた"
    else:
        yield ""


def idou_page(b, path, w, h, K, thema=False):
    """事業・制度のページ1つの、閉じた欄と移動。→ 問題の並び"""
    m = []
    pg = b.hiraku(path, w, h, ugoki=False)
    ue = pg.evaluate(UE)

    def tsuita(s, na, naka=0):
        """移った先の見出しが、残る部品の下に見えているか。ページの終わりで止まったときは、見えていればよい。"""
        x = pg.evaluate(MIDASHI, s)
        soko = pg.evaluate("scrollY+innerHeight>=document.documentElement.scrollHeight-2")
        if not x["mieru"] or x["top"] < ue + naka or (x["top"] > ue + naka + 60 and not soko):
            m.append(f"{na}：移った先 {s} の見出しが見えない（{x}）")
    # 欄の帯
    menu = ".rg-obi"
    for x in pg.evaluate("s=>[...document.querySelectorAll(s+' a[data-spy]')].map(a=>a.getAttribute('href'))", menu):
        pg.locator(f'{menu} a[data-spy][href="{x}"]').click()
        pg.evaluate(TOMARU)
        tsuita(x, "メニュー")
        if pg.evaluate("s=>{const d=document.querySelector(s+'>details.rg-toji');return !!d&&!d.open}", x):
            m.append(f"メニュー：{x} の欄が開かない")
        if not pg.evaluate("s=>{const a=document.activeElement,t=document.querySelector(s);return t.contains(a)&&a.matches('summary,h2')&&!!document.querySelector('.rg-tsuita')}", x):
            m.append(f"メニュー：{x} の見出しに、キーボードの位置か枠の線が無い")
    pg.close()
    # 論点の中のリンク、数値の欄、「戻る」
    pg = b.hiraku(path, w, h, ugoki=False)
    n = pg.evaluate("(document.querySelector('.rg-naka .rg-iki a[href^=\"#v-\"]')||{closest:()=>({id:''})}).closest('.rg-naka').id")
    if n:
        pg.click(f"#{n}>summary")
        a = pg.locator(f'#{n} .rg-iki a[href^="#v-"]')
        for saki, na in ((a, "この論点の数値"),):
            g = modoru(pg, saki, na)
            next(g)
            v = "#" + n.replace("n-", "v-")
            tsuita(v, na)
            if not pg.evaluate("s=>{const t=document.querySelector(s).parentElement.querySelector('table');return t.checkVisibility()&&t.getBoundingClientRect().top<innerHeight}", v):
                m.append(f"{na}：論点の表が見えない")
            m += filter(None, g)
        a.click()
        pg.evaluate(TOMARU)
        g = modoru(pg, pg.locator(f'{v} a[href="#{n}"]'), "この論点の経過")       # 上の欄の論点が、閉じた所から開いて、ページの長さが変わる形
        pg.evaluate("n=>{document.getElementById(n).open=false}", n)
        pg.evaluate(TOMARU)
        next(g)
        tsuita("#" + n, "この論点の経過")
        m += filter(None, g)
    # ほかのページへ移って戻る
    q = pg.evaluate("(()=>{const a=document.querySelector('.rg-naka a[href^=\"iq-\"]');if(!a)return '';for(let x=a;x;x=x.parentElement)if(x.tagName==='DETAILS')x.open=true;return a.closest('.rg-naka').id})()")
    if q:
        a = pg.locator(f'#{q} a[href^="iq-"]').first
        g = modoru(pg, a, "質問項目のページ")
        next(g)
        m += [] if "/iq-" in pg.url else ["質問項目のページへ移らない"]
        m += filter(None, g)
    # 画面に残る論点の名前と、「この論点を閉じる」（印の一覧では、月の名前と「この欄を閉じる」）。中の「残りを表示」も開いた、いちばん長い論点で見る
    n = pg.evaluate("(()=>{const d=[...document.querySelectorAll('.rg-naka')];d.forEach(x=>{x.open=true;const o=x.closest('.rg-toji');if(o)o.open=true;x.querySelectorAll('.rg-mae').forEach(y=>y.open=true)});"
                    "return (d.sort((a,b)=>b.offsetHeight-a.offsetHeight)[0]||{id:''}).id})()")
    if n and pg.evaluate("n=>document.querySelector('#'+n+'>.rg-nakain').offsetHeight>innerHeight*1.2", n):
        for k in (0.3, 0.6):
            pg.evaluate("([n,k])=>{const r=document.querySelector('#'+n+'>.rg-nakain').getBoundingClientRect();scrollTo(0,scrollY+r.top+r.height*k)}", [n, k])
            pg.evaluate(TOMARU)
            x = [y for y in pg.evaluate(HARI) if y[3] > ue]
            if len(x) != 1 or x[0][2] != n or abs(x[0][0] - ue) > 1 or not OSERU <= x[0][1] <= 44 or x[0][3] > NOKORU_MAX:
                m.append(f"画面に残る論点の名前 {x}（{n}）")
        for s in (*((".rg-hariw .rg-hari",) if w < 768 else (".rg-hariw .rg-shimeru", ">.rg-sosa .rg-shimeru")), ".rg-owari .rg-tojiru"):
            pg.evaluate("n=>{document.getElementById(n).open=true}", n)
            pg.evaluate(TOMARU)
            pg.locator(f"#{n} {s}").click()
            pg.evaluate(TOMARU)
            tsuita("#" + n, s)
            if pg.evaluate("n=>document.getElementById(n).open", n):
                m.append(f"{s}：論点が閉じない")
    pg.close()
    # 「この欄を閉じる」「次の欄」
    pg = b.hiraku(path, w, h, ugoki=False)
    pg.evaluate("document.querySelectorAll('.rg-toji').forEach(d=>d.open=true)")
    pg.evaluate(TOMARU)
    ran = pg.evaluate("[...document.querySelectorAll('.rg-toji')].map(d=>{const c=d.lastElementChild,o=c.querySelector(':scope>.rg-owari');"
                      "return [d.parentElement.id,c.offsetHeight-o.offsetHeight>innerHeight,o.querySelector('.rg-tojiru').checkVisibility(),(o.querySelector('a')||{hash:''}).hash]})")
    for i, nagai, mieru, tsugi in ran:
        if nagai != mieru:
            m.append(f"「この欄を閉じる」の出し方が、長さと合わない（{i}）")
        if tsugi:
            pg.evaluate("i=>{const d=document.querySelector(i+'>details');if(d)d.open=false}", tsugi)
            pg.locator(f"#{i}>details>.ln-secb>.rg-owari>a").click()
            pg.evaluate(TOMARU)
            tsuita(tsugi, "次の欄")
            if not pg.evaluate("i=>document.querySelector(i+'>details').open", tsugi):
                m.append(f"次の欄：{tsugi} が開かない")
        if mieru:
            pg.locator(f"#{i}>details>.ln-secb>.rg-owari>.rg-tojiru").click()
            pg.evaluate(TOMARU)
            tsuita("#" + i, "この欄を閉じる")
            if pg.evaluate("i=>document.querySelector('#'+i+'>details').open", i):
                m.append(f"「この欄を閉じる」で閉じない（{i}）")
    m += pg.mondai
    pg.close()
    # 印刷：スクリプトが動かないときも全部の欄が出る。印刷の前の準備で開き、終わると、もとに戻る
    pg = b.hiraku(path, w, h)
    mae, ake = pg.evaluate(HIRAITA), pg.evaluate(AKE)
    pg.emulate_media(media="print")
    if thema != (not pg.locator(".rg-hanni").count()):
        m.append("紙の領域の字の有無が、ページの種類と合わない（テーマのページだけが、紙の領域の字を持たない）")
    if thema:          # テーマのページ：紙の形が決まっていないので、全部のたたみが開いて出ることと、もとに戻ることだけを見る
        for na in ("印刷の形", "印刷の前の準備のあと"):
            x = pg.evaluate(INSATSU, KAMI)
            m += [f"{na}：{t} {sorted(set(x[k]))[:4]}" for k, t in (("nai", "出ていない中身"), ("deru", "出ている画面だけの部品")) if x[k]]
            pg.evaluate("window.dispatchEvent(new Event('beforeprint'))")
        m += ["印刷の前の準備のあとに、閉じた所がある"] if not all(pg.evaluate(AKE)) else []
        pg.evaluate("window.dispatchEvent(new Event('afterprint'))")
        m += ["印刷のあとに、もとの形に戻らない"] if pg.evaluate(AKE) != ake else []
        pg.close()
        return m
    kami = pg.locator(".rg-kami").count()          # 紙の領域の無いページ（印の一覧）は、画面で開いている月だけが出る
    m += [f"印刷の形：{x}" for x in (kami_deru(pg, None) if kami else tsuki_deru(pg, K))]
    pg.evaluate("window.dispatchEvent(new Event('beforeprint'))")
    m += [f"印刷の前の準備のあと：{x}" for x in (kami_deru(pg, set(rg.KAMI_HAJIME) | set(pg.evaluate("[...document.querySelectorAll('.rg-toji[open]')].map(d=>d.parentElement.id)")))
                                         if kami else tsuki_deru(pg, K, True))]
    pg.evaluate("window.dispatchEvent(new Event('afterprint'))")
    if pg.evaluate(HIRAITA) != mae or pg.evaluate(AKE) != ake:
        m.append("印刷のあとに、開いた欄がもとに戻らない")
    pg.close()
    return m


def ue_kensa(b, path):
    """丸いボタンが、本文の字とリンクに重ならない：ページの終わり（閉じた形と、全部の欄を開いた形）と、ボタンを本文の外側に置ける幅では、途中の全部。"""
    m = []
    for w in UE_HABA:
        pg = b.hiraku(path, w, 844, ugoki=False)
        for hiraku in (False, True):
            if hiraku:
                pg.evaluate("document.querySelectorAll('main details').forEach(d=>d.open=true)")
            soto = pg.evaluate("document.querySelector('.rg-ue a').getBoundingClientRect().left>=document.querySelector('main').getBoundingClientRect().right")
            H = pg.evaluate("document.documentElement.scrollHeight")
            for y in [*(range(900, min(H, 30000), 700) if soto else ()), H]:
                pg.evaluate("y=>scrollTo(0,y)", y)
                pg.evaluate("()=>new Promise(f=>requestAnimationFrame(()=>requestAnimationFrame(f)))")
                k = pg.evaluate(KASANARI)
                m += [f"幅{w}：丸いボタンが字に重なる（{y}/{H}）{k[:2]}"] if k else []
        if w == 1280 and pg.locator(".ln-has-side").count() and not soto:
            m.append(f"幅{w}：丸いボタンが、本文の列の外側に無い")
        pg.close()
    return m


MARU = "document.querySelector('.rg-ue a').checkVisibility({visibilityProperty:true})"


def maru_kensa(b, path):
    """丸いボタンの出し入れ：頭の1画面と、下へ進む間は見えず、キーボードでも移れない。上へ動かすと見える。ページの終わりで見える。スクリプトが
    動かないときは、いつも出す。動きを減らす設定のときは、出し入れの動きが無い。"""
    m = []
    for w, h in ((390, 844), (1280, 900)):
        for ugoki in (True, False):
            pg = b.hiraku(path, w, h, ugoki=ugoki)
            H = pg.evaluate("document.documentElement.scrollHeight")
            for na, y, hoshii in (("ページの頭", 0, False), ("頭の1画面の中", h // 2, False), ("下へ進む", int(h * 1.3), False), ("下へ進む", int(h * 1.6), False),
                                  ("上へ動かす", int(h * 1.5), True), ("もう1度、下へ進む", int(h * 1.7), False), ("ページの終わり", H, True),
                                  ("終わりから上へ動かす", H - int(h * 1.4), True), ("頭の1画面の中へ戻る", h // 2, False)):
                pg.evaluate("y=>scrollTo({top:y,behavior:'instant'})", y)
                pg.wait_for_timeout(350 if ugoki else 80)
                if pg.evaluate(MARU) != hoshii:
                    m.append(f"幅{w}：丸いボタン（{na}）が、{'見えない' if hoshii else '見える'}")
                if pg.evaluate("()=>{const a=document.querySelector('.rg-ue a');a.focus({preventScroll:true});const r=document.activeElement===a;a.blur();return r}") != hoshii:
                    m.append(f"幅{w}：丸いボタン（{na}）へ、キーボードで移れるかが、見えるかと違う")
            if (pg.evaluate("getComputedStyle(document.querySelector('.rg-ue a')).transitionDuration") != "0s") != ugoki:
                m.append(f"幅{w}：丸いボタンの出し入れの動きが、設定と違う")
            pg.close()
        pg = b.hiraku(path, w, h, js=False)
        if not pg.locator(".rg-ue a").is_visible():
            m.append(f"幅{w}：スクリプトが動かないとき、丸いボタンが見えない")
        pg.close()
    return m


def sugu_modoru(b, path):
    """移って止まったすぐあと（いまの位置を残す 250ms のタイマーが動くころ）に「戻る」を押しても、もとの位置へ戻る。"""
    m = []
    for t in range(230, 254, 3):
        pg = b.hiraku(path, 1280, 900, ugoki=False)
        mae, ato = pg.evaluate("""async t=>{const w=m=>new Promise(f=>setTimeout(f,m));document.querySelectorAll('.rg-toji').forEach(d=>d.open=true);
const a=document.querySelector('.rg-nh a[href^="#n-"]');a.scrollIntoView({block:'center'});await w(500);const y=a.getBoundingClientRect().top;a.click();await w(600);
scrollBy(0,6);await new Promise(f=>addEventListener('scroll',f,{once:true}));await w(t);history.back();const e=performance.now();while(performance.now()-e<15);await w(700);
return [y,a.getBoundingClientRect().top]}""", t)
        m += [f"移ってすぐ（{t}ms）の「戻る」で、もとの位置へ戻らない（{mae} → {ato}）"] if abs(mae - ato) > 3 else []
        pg.close()
    return m


def ugoki_kensa(b, path):
    """なめらかな動き：ふつうの設定では途中の位置を通り、動きを減らす設定では通らない。枠の線は、2秒ほどで消える。"""
    m = []
    for ugoki in (True, False):
        pg = b.hiraku(path, 390, ugoki=ugoki)
        s = pg.evaluate("getComputedStyle(document.documentElement).scrollBehavior")
        x = pg.evaluate("""()=>new Promise(f=>{const o=[];document.querySelector('.rg-obi a[href="#s-about"]').click();let n=0;(function k(){o.push(Math.round(scrollY));++n<90?requestAnimationFrame(k):f([...new Set(o)])})()})""")
        if s != ("smooth" if ugoki else "auto") or (len(x) > 4) != ugoki:
            m.append(f"なめらかな動き（{'ふつうの設定' if ugoki else '動きを減らす設定'}）：{s}、途中の位置 {len(x)}")
        if not pg.locator(".rg-tsuita").count():
            m.append("移った先に、枠の線が出ない")
        pg.wait_for_timeout(3000)
        if pg.locator(".rg-tsuita").count():
            m.append("枠の線が消えない")
        g = modoru(pg, pg.locator(".rg-setsumei a").first, "説明の文のリンク")
        next(g)
        m += filter(None, g)
        pg.close()
    return m


def idou_kensa(out, pages, K):
    """閉じた欄と、要素から要素への移動。→ 問題の並び"""
    ng = []
    with Browser() as b:
        for na, f in pages:
            path = os.path.join(out, f)
            with open(path, encoding="utf-8") as fh:
                jigyo = 'class="rg-toji"' in fh.read() and f != rg.BUHIN
            for w, h in ((390, 844), (1280, 900)) if jigyo else ():
                ng += [f"{na} {f} 幅{w}：{x}" for x in idou_page(b, path, w, h, K, na == "テーマのページ")]
            ng += [f"{na} {f} {x}" for x in ue_kensa(b, path)]
        ng += ugoki_kensa(b, os.path.join(out, f"{rg.BUHIN_REI}.html"))
        ng += sugu_modoru(b, os.path.join(out, f"{rg.BUHIN_REI}.html"))
        ng += maru_kensa(b, os.path.join(out, f"{rg.BUHIN_REI}.html"))
    return ng


# 論点が並ぶ欄の形：開いている論点、左の一覧が画面に出ているか、選んでいる印、「論点の一覧」のボタン、「戻る」の名前（出ていて、画面の中にあるとき。無ければ空）、見えている論点の行の数、
# 画面に残る部品の数（欄の帯、論点の名前の帯、右下の操作、左の一覧）、上に残る高さ、横のはみ出し
ERABI = """()=>{const v=e=>!!e&&e.checkVisibility({visibilityProperty:true})&&e.getBoundingClientRect().height>0,q=s=>document.querySelector(s),g=e=>{const r=e.getBoundingClientRect();return r.bottom>46&&r.top<innerHeight},
h=q('.rg-hidari'),m=q('.rg-modoru'),b=[...document.querySelectorAll('.rg-hb')].filter(v),l=v(h)&&g(h),u=[m,q('.rg-ue a')].filter(v),r=m&&m.getBoundingClientRect();
return {aku:[...document.querySelectorAll('.rg-ronm>.rg-naka[open]')].map(d=>d.id),hidari:l,ima:[...document.querySelectorAll('.rg-hidari a[aria-current]')].map(a=>a.hash.slice(1)),btn:v(q('.rg-ichiran-btn')),
modoru:v(m)?(r.top>=0&&r.bottom<=innerHeight&&r.left>=0&&r.right<=innerWidth?m.lastElementChild.textContent:'画面の外'):'',gyo:[...document.querySelectorAll('.rg-ronm>.rg-naka>summary')].filter(v).length,
nokoru:1+b.length+!!u.length+l,ue:Math.max(q('.rg-obi').offsetHeight,...b.map(e=>e.getBoundingClientRect().bottom)),hami:document.documentElement.scrollWidth-document.documentElement.clientWidth}}"""
# 論点の中の、「残り」のほかのたたみの、開け閉めの並びと、「残り」の開け閉め
NAKA = """n=>{const d=[...document.querySelectorAll('#'+n+' .rg-nakain details')];return [d.filter(e=>!e.matches('.rg-mae')&&!e.closest('.rg-mae:not([open])')).map(e=>e.open),d.filter(e=>e.matches('.rg-mae')).map(e=>e.open)]}"""
SOSA_JI = "s=>[...document.querySelectorAll(s+' .rg-sb')].filter(e=>e.checkVisibility()).map(e=>e.innerText.trim())"


def erabi_kensa(b, path, w, h):
    """幅 1024px 以上の、論点の一覧と中身：論点の行、左の一覧、「次の論点」、URL の # で選ぶ。閉じる、すべて開く、すべて閉じる、読み直し。→ 問題の並び"""
    m, pg = [], b.hiraku(path, w, h, ugoki=False)
    ns = pg.evaluate("[...document.querySelectorAll('.rg-ronm>.rg-naka')].map(d=>d.id)")

    def eranda(n, na, modoru=""):
        pg.evaluate(TOMARU)
        x, y = pg.evaluate(ERABI), pg.evaluate(MIDASHI, "#" + n)
        if (x["aku"], x["ima"], x["hidari"], x["btn"], x["gyo"]) != ([n], [n], True, False, 1) or x["modoru"] != modoru:
            m.append(f"{na}：{n} を選んだ形 {x}")
        if not y["mieru"] or not OBI <= y["top"] <= OBI + 60:
            m.append(f"{na}：{n} の見出しが見えない {y}")
        if x["nokoru"] > 4 or x["ue"] > NOKORU_MAX or x["hami"] > 0:
            m.append(f"{na}：画面に残る部品 {x['nokoru']}、上に残る高さ {x['ue']}、はみ出し {x['hami']}")

    def narabi(na, n=""):
        pg.evaluate(TOMARU)
        x = pg.evaluate(ERABI)
        if (x["aku"], x["hidari"], x["gyo"]) != ([], False, len(ns)) or n and not pg.evaluate(MIDASHI, "#" + n)["mieru"]:
            m.append(f"{na}：行の並びに戻らない {x}")
    narabi("初め")
    naka = ns[len(ns) // 2]
    pg.click(f"#{naka}>summary")
    eranda(naka, "論点の行")
    pg.evaluate("scrollBy(0,400)")
    pg.evaluate(TOMARU)
    for n in dict.fromkeys((ns[-1], ns[0])):
        pg.click(f'.rg-hidari a[href="#{n}"]')
        eranda(n, "左の一覧")
    pg.reload()
    eranda(ns[0], "読み直し")
    if pg.locator(f"#{ns[0]} .rg-owari-ronten>a").count():
        namae = pg.locator(f"#{ns[0]}>summary h3").inner_text()
        pg.click(f"#{ns[0]} .rg-owari-ronten>a")
        eranda(ns[1], "次の論点", namae)
        pg.click(".rg-modoru")
        pg.evaluate(TOMARU)
        x = pg.evaluate(ERABI)
        m += [f"次の論点から戻った形 {x}"] if (x["aku"], x["modoru"]) != ([ns[0]], "") else []
    pg.click(f"#{ns[0]}>.rg-sosa>.rg-shimeru")
    narabi("閉じる", ns[0])
    pg.click(f"#{naka}>summary")
    pg.click(f"#{naka}>summary", position=dict(x=20, y=20))
    narabi("もう1度、論点の行", naka)
    pg.click(f"#{naka}>summary")
    atama = ".ln-sech>.rg-zen>.rg-zen-"
    pg.click(atama + "ake")
    pg.wait_for_timeout(100)
    x = pg.evaluate(ERABI)
    m += [f"欄のすべて開く {x}"] if (x["aku"], x["hidari"], x["gyo"], x["btn"]) != (ns, False, len(ns), True) else []
    pg.evaluate("n=>{document.getElementById(n).open=false}", ns[0])
    pg.wait_for_timeout(100)
    m += ["全部を開いた形で、1つ閉じると、ほかも変わる"] if pg.evaluate(ERABI)["aku"] != ns[1:] else []
    pg.click(atama + "toji")
    narabi("欄のすべて閉じる")
    # ブラウザのページの中の検索などで、スクリプトの外から1つ開いたとき
    for n in (ns[0], ns[1]):
        pg.evaluate("n=>{document.getElementById(n).open=true}", n)
        pg.wait_for_timeout(100)
        m += [f"外から {n} を開いた形 {pg.evaluate(ERABI)['aku']}"] if pg.evaluate(ERABI)["aku"] != [n] else []
    m += pg.mondai
    pg.close()
    pg = b.hiraku(None, w, h, ugoki=False)
    pg.goto("file://" + os.path.abspath(path) + "#" + naka)
    eranda(naka, "URL の #")
    # 画面の幅を狭めると左右に分けず、広げると戻る。狭い幅で2つ開いたあとは、縦に開いた形のまま
    pg.set_viewport_size({"width": 1023, "height": h})
    pg.wait_for_timeout(100)
    x = pg.evaluate(ERABI)
    m += [f"幅1023に狭めた形 {x}"] if (x["hidari"], x["gyo"]) != (False, len(ns)) else []
    pg.click(f"#{ns[0] if naka != ns[0] else ns[1]}>summary")
    pg.wait_for_timeout(100)
    pg.set_viewport_size({"width": w, "height": h})
    pg.wait_for_timeout(100)
    x = pg.evaluate(ERABI)
    m += [f"2つ開いて広げた形 {x}"] if (len(x["aku"]), x["hidari"], x["gyo"]) != (2, False, len(ns)) else []
    pg.close()
    return m


def wakenai_kensa(b, path, w, h):
    """幅 1023px 以下では、左右に分けず、2つの論点を同時に開ける。→ 問題の並び"""
    pg = b.hiraku(path, w, h, ugoki=False)
    for n in (0, 1):
        pg.locator(".rg-ronm>.rg-naka").nth(n).locator(":scope>summary").click()
    x = pg.evaluate(ERABI)
    m = [f"2つ開いた形 {x}"] if (len(x["aku"]), x["hidari"], x["btn"]) != (2, False, w > 767) or x["nokoru"] > 3 or x["ue"] > NOKORU_MAX or x["hami"] > 0 else []
    pg.close()
    return m


def modoru_kensa(b, path, w, h):
    """右下の「戻る」：名前、画面の中に出ること、もとの位置と開け閉めに戻ること、2回続けて移ったとき、読み直し、左の一覧での切り替え。→ 問題の並び"""
    m, pg = [], b.hiraku(path, w, h, ugoki=False)
    hiroi = w > 1023
    ns = pg.evaluate("[...document.querySelectorAll('.rg-ronm>.rg-naka')].map(d=>[d.id,d.querySelector('h3').textContent])")
    n, na = ns[0]
    dai = pg.locator(".ln-page h1").inner_text()

    def osu(s):
        pg.locator(s).first.evaluate("e=>e.click()")
        pg.evaluate(TOMARU)
        pg.wait_for_timeout(50)

    def ima():
        return pg.evaluate(ERABI)["modoru"]
    if ima():
        m.append("初めから「戻る」が出ている")
    # 移った先が、ページの頭の1画面の中
    osu('.rg-obi>ul a')
    m += [f"ページの頭の近くへ移ったあとの「戻る」 {ima()!r}"] if ima() != dai else []
    osu(".rg-modoru")
    m += ["「戻る」を押しても消えない"] if ima() else []
    # 論点を開いて途中まで進め、2回続けて移り、1つずつ戻る
    pg.click(f"#{n}>summary")
    pg.evaluate("n=>{const r=document.getElementById(n).querySelector('.rg-nakain').getBoundingClientRect();scrollBy(0,r.top+Math.min(r.height-100,500)-60)}", n)
    pg.evaluate(TOMARU)
    pg.wait_for_timeout(300)
    mae = pg.evaluate("[scrollY,[...document.querySelectorAll('.rg-naka[open]')].map(d=>d.id)]")
    ran = pg.evaluate("[...document.querySelectorAll('.rg-obi>ul a')].filter(a=>document.querySelector('.rg-ron').compareDocumentPosition(document.querySelector(a.hash))&4).slice(0,2).map(a=>[a.hash,document.querySelector(a.hash+'-h').textContent])")
    osu(f'.rg-obi a[href="{ran[0][0]}"]')
    m += [f"論点の途中から移ったあとの「戻る」 {ima()!r}"] if ima() != na else []
    osu('.rg-ue a')
    m += [f"ページの上へ戻ったあとの「戻る」 {ima()!r}"] if ima() != ran[0][1] else []
    pg.reload()
    pg.evaluate(TOMARU)
    m += [f"読み直したあとの「戻る」 {ima()!r}"] if ima() != ran[0][1] else []
    osu(".rg-modoru")
    m += [f"1つ戻ったあとの「戻る」 {ima()!r}"] if ima() != na else []
    osu(".rg-modoru")
    ato = pg.evaluate("[scrollY,[...document.querySelectorAll('.rg-naka[open]')].map(d=>d.id)]")
    m += [f"2つ戻っても、もとの位置と形に戻らない {mae} → {ato}、{ima()!r}"] if abs(ato[0] - mae[0]) > 3 or ato[1] != mae[1] or ima() else []
    if hiroi:
        # 論点を選んだ形から、ほかの欄へ移って、別の論点の経過へ移り、左の一覧で2回切り替えてから戻る
        osu(f'.rg-hidari a[href="#{ns[1][0]}"]')
        m += [f"左の一覧で切り替えただけで、「戻る」が出る {ima()!r}"] if ima() else []
        osu(f'.rg-obi a[href="{ran[0][0]}"]')
        y = pg.evaluate("scrollY")
        osu(f'.rg-ichiran a[href="#{n}"]')
        for x, _ in (ns[1], ns[-1]):
            osu(f'.rg-hidari a[href="#{x}"]')
        m += [f"ほかの欄から移り、左の一覧で切り替えたあとの「戻る」 {ima()!r}"] if ima() != ran[0][1] else []
        osu(".rg-modoru")
        m += ["左の一覧で切り替えたあとの「戻る」で、もとの欄へ戻らない"] if abs(pg.evaluate("scrollY") - y) > 3 or ima() != ns[1][1] else []
        m += ["「戻る」で、選んでいた論点に戻らない"] if pg.evaluate(ERABI)["aku"] != [ns[1][0]] else []
    # ページの終わりで、本文の字に重ならない
    osu('.rg-obi a[href="#s-about"]')
    pg.evaluate("scrollTo(0,document.documentElement.scrollHeight)")
    pg.wait_for_timeout(100)
    x = pg.evaluate(KASANARI.replace(".rg-ue a", ".rg-modoru"))
    m += [f"ページの終わりで、「戻る」が字に重なる {x[:2]}"] if x or not ima() else []
    m += pg.mondai
    pg.close()
    return m


def sosa_kensa(b, path, w, h, K):
    """論点の中の「すべて開く」「すべて閉じる」と、「この中の並び」。論点の名前の行と、画面に残る帯で、同じ並び。→ 問題の並び"""
    m, pg = [], b.hiraku(path, w, h, ugoki=False)
    zen = [K.B("gamen-akeru"), K.B("gamen-tojiru")]
    # 「残り」を開かなくても、開く物が2つ以上ある論点と、1つも無い論点
    x = pg.evaluate("[...document.querySelectorAll('.rg-ronm>.rg-naka')].map(d=>[d.id,[...d.querySelectorAll('.rg-nakain details:not(.rg-mae)')].filter(e=>!e.closest('.rg-mae')).length,!!d.querySelector('.rg-konaka')])")
    aru, nai = next((a for a, n, k in x if n > 1), ""), next((a for a, n, k in x if n < 2), "")
    for n, hoshii in ((aru, zen), (nai, [])):
        if not n:
            continue
        pg.click(f"#{n}>summary")
        pg.wait_for_timeout(50)
        atama = pg.evaluate(SOSA_JI, f"#{n}>.rg-sosa")
        pg.evaluate("n=>{const r=document.querySelector('#'+n+'>.rg-nakain').getBoundingClientRect();scrollBy(0,r.top+20)}", n)
        pg.evaluate(TOMARU)
        obi, na = pg.evaluate(SOSA_JI, f"#{n} .rg-hb"), pg.locator(f"#{n} .rg-konaka").count()
        if w > 767 and (atama != [*hoshii, K.B("gamen-insatsu-tojiru")] or obi != [K.B("rg-konaka")] * na + atama) or w < 768 and (atama or obi != [K.B("gamen-ab-h-narabi")] * na):
            m.append(f"{n} の操作の字 {atama}、帯 {obi}")
        if n == aru and w > 767:
            for basho in (f"#{n}>.rg-sosa", f"#{n} .rg-hb"):
                hajime = pg.evaluate(NAKA, n)
                pg.click(f"{basho} .rg-zen-ake")
                x = pg.evaluate(NAKA, n)
                m += [f"{basho} のすべて開く {x}"] if not all(x[0]) or any(x[1]) else []
                pg.click(f"#{n}>.rg-sosa .rg-zen-toji" if basho.endswith("sosa") else f"{basho} .rg-zen-toji")
                x = pg.evaluate(NAKA, n)
                m += [f"{basho} のすべて閉じる {x}"] if x != hajime or any(x[0]) or not pg.evaluate("n=>document.getElementById(n).open", n) else []
                pg.evaluate("n=>{const r=document.querySelector('#'+n+'>.rg-nakain').getBoundingClientRect();scrollBy(0,r.top+20)}", n)
                pg.evaluate(TOMARU)
        if w > 1023:
            pg.evaluate("n=>document.querySelector('#'+n+'>.rg-sosa .rg-shimeru').click()", n)
    # この中の並び
    n = pg.evaluate("(()=>{const d=[...document.querySelectorAll('.rg-ronm>.rg-naka')].find(d=>d.querySelector('.rg-konaka')&&d.querySelector('.rg-mae'));return d?d.id:''})()")
    if n:
        if not pg.evaluate("n=>document.getElementById(n).open", n):
            pg.click(f"#{n}>summary")
        btn, nb = pg.locator(f"#{n} .rg-konaka"), pg.locator(f"#{n} .rg-naka-narabi")

        def susumu():
            pg.evaluate("n=>{const r=document.querySelector('#'+n+'>.rg-nakain').getBoundingClientRect();scrollBy(0,r.top+20)}", n)
            pg.evaluate(TOMARU)
        susumu()
        for na, f in (("Esc", lambda: pg.keyboard.press("Escape")), ("もう1度ボタン", btn.click), ("外", lambda: pg.mouse.click(5, h // 2))):
            btn.click()
            r = nb.bounding_box()
            m += [f"この中の並びが開かないか、画面に入らない {r}"] if not r or r["x"] < 0 or r["x"] + r["width"] > w or r["y"] + r["height"] > h or btn.get_attribute("aria-expanded") != "true" else []
            f()
            m += [f"この中の並びが、{na}で閉じない"] if nb.is_visible() or btn.get_attribute("aria-expanded") != "false" else []
            m += ["Esc で閉じたあと、ボタンに戻らない"] if na == "Esc" and not pg.evaluate("document.activeElement.matches('.rg-konaka')") else []
        li = pg.evaluate("n=>[...document.querySelectorAll('#'+n+' .rg-naka-narabi a')].map(a=>[a.getAttribute('href'),a.textContent,(t=>t.tagName==='DETAILS'?t.firstElementChild.textContent.slice(0,a.textContent.length):t.firstChild.textContent)(document.querySelector(a.getAttribute('href')))])", n)
        m += [f"この中の並びの名前 {x}" for x in li if x[1] != x[2]]
        for a, *_ in (li[1], li[-1]):
            susumu()
            btn.click()
            pg.locator(f'#{n} .rg-naka-narabi a[href="{a}"]').click()
            pg.evaluate(TOMARU)
            y = pg.evaluate(MIDASHI, a)
            soko = pg.evaluate("scrollY+innerHeight>=document.documentElement.scrollHeight-2")
            m += [f"この中の並びの {a} を押した先 {y}"] if not y["mieru"] or y["top"] < OBI + 44 or y["top"] > OBI + 44 + 60 and not soko or nb.is_visible() else []
    m += pg.mondai
    pg.close()
    return m


def kagi_kensa(b, path, w, h):
    """キーボードだけで、操作の全部を使う：Tab（と Shift+Tab）で移り、Enter で動かし、Esc で閉じる。→ 問題の並び"""
    m, pg = [], b.hiraku(path, w, h, ugoki=False)
    hiroi = w > 1023

    def iku(s, mae=False):
        """Tab で、s に当たる所まで進む。"""
        for _ in range(400):
            pg.keyboard.press("Shift+Tab" if mae else "Tab")
            if pg.evaluate("s=>document.activeElement.matches(s)", s):
                x = pg.evaluate("()=>{const e=document.activeElement,r=e.getBoundingClientRect();return e.checkVisibility({visibilityProperty:true})&&r.height>0&&r.bottom>0&&r.top<innerHeight}")
                m.extend([] if x else [f"{s} に移っても、見えない"])
                return
        m.append(f"{s} へ、Tab で移れない")

    def enter():
        pg.keyboard.press("Enter")
        pg.evaluate(TOMARU)
        pg.wait_for_timeout(50)

    def ng(a, na):
        m.extend([] if a else [na])
    n, tsugi = pg.evaluate("""()=>{const d=[...document.querySelectorAll('.rg-ronm>.rg-naka')],k=d.findIndex((x,i)=>x.querySelector('.rg-owari-ronten>a')&&x.querySelector('.rg-konaka')&&x.querySelector('.rg-mae')&&
[...x.querySelectorAll('.rg-nakain details:not(.rg-mae)')].filter(e=>!e.closest('.rg-mae')).length>1),j=k<0?d.findIndex(x=>x.querySelector('.rg-owari-ronten>a')&&x.querySelector('.rg-konaka')&&x.querySelector('.rg-mae')):k;return j<0?['','']:[d[j].id,d[j+1].id]}""")
    if not n:
        pg.close()
        return ["キーボードで見る論点が無い"]
    aku = lambda i: pg.evaluate("i=>document.getElementById(i).open", i)  # noqa: E731
    iku(".rg-obi a")
    if w > 767:
        iku(".rg-ichiran-btn")
        enter()
        ng(pg.locator(".rg-ichiran").is_visible(), "論点の一覧が、Enter で開かない")
        pg.keyboard.press("Escape")
        ng(not pg.locator(".rg-ichiran").is_visible(), "論点の一覧が、Esc で閉じない")
    iku(".ln-sech .rg-zen-ake")
    enter()
    ng(len(pg.evaluate(ERABI)["aku"]) > 1, "欄のすべて開くが、Enter で動かない")
    iku(".ln-sech .rg-zen-toji")
    enter()
    ng(not pg.evaluate(ERABI)["aku"], "欄のすべて閉じるが、Enter で動かない")
    iku(f"#{n}>summary")
    enter()
    ng(aku(n), "論点の行が、Enter で開かない")
    if pg.locator(f"#{n}>.rg-sosa .rg-zen").is_visible():
        iku(f"#{n}>.rg-sosa .rg-zen-ake")
        enter()
        ng(all(pg.evaluate(NAKA, n)[0]), "すべて開くが、Enter で動かない")
        iku(f"#{n}>.rg-sosa .rg-zen-toji")
        enter()
        ng(not any(pg.evaluate(NAKA, n)[0]), "すべて閉じるが、Enter で動かない")
    iku(f"#{n} .rg-maru")
    for hoshii in (True, False):
        enter()
        ng(pg.evaluate("document.activeElement.parentElement.open") == hoshii, "「…を表示」が、Enter で開け閉めできない")
    pg.evaluate("n=>{document.querySelector('#'+n+' .rg-mae').open=true}", n)          # 論点の名前の行が隠れるように、「残り」を開いて長くしておく
    pg.wait_for_timeout(50)
    iku(f"#{n} .rg-owari-ronten>a")
    enter()
    ng(aku(tsugi) and aku(n) != hiroi, "次の論点が、Enter で開かない")
    iku(".rg-modoru")
    enter()
    ng(aku(n) and pg.evaluate("s=>document.activeElement.matches(s)", f"#{n} .rg-owari-ronten>a"), "「戻る」で、もとのリンクに戻らない")
    iku(f"#{n} .rg-konaka", True)
    enter()
    ng(pg.locator(f"#{n} .rg-naka-narabi").is_visible(), "この中の並びが、Enter で開かない")
    pg.keyboard.press("Escape")
    ng(not pg.locator(f"#{n} .rg-naka-narabi").is_visible(), "この中の並びが、Esc で閉じない")
    enter()
    iku(f"#{n} .rg-naka-narabi a")
    saki = pg.evaluate("document.activeElement.getAttribute('href')")
    enter()
    ng(pg.evaluate("s=>{const t=document.querySelector(s);return document.activeElement===(t.tagName==='DETAILS'?t.firstElementChild:t)}", saki), "この中の並びのリンクで、見出しに移らない")
    if hiroi:
        iku(f'.rg-hidari a[href="#{tsugi}"]', True)
        enter()
        ng(pg.evaluate(ERABI)["aku"] == [tsugi], "左の一覧が、Enter で動かない")
        iku(f"#{tsugi}>.rg-sosa .rg-shimeru")
        enter()
        ng(not aku(tsugi) and pg.evaluate("s=>document.activeElement.matches(s)", f"#{tsugi}>summary"), "閉じるが、Enter で動かないか、論点の行に戻らない")
    else:
        iku(f"#{n} .rg-owari-ronten>a")
        iku(f"#{n} .rg-hb " + (".rg-hari" if w < 768 else ".rg-shimeru"), True)
        enter()
        ng(not aku(n), "閉じる操作が、Enter で動かない")
    # 見えている操作のどれも、キーボードで移れる要素か
    pg.evaluate("document.querySelectorAll('details').forEach(d=>d.open=true)")
    x = pg.evaluate("[...document.querySelectorAll('main summary,main button,main a')].filter(e=>e.checkVisibility()&&!(e.matches('summary,button:not(:disabled),a[href]')&&e.tabIndex>=0)).map(e=>e.className||e.textContent.slice(0,12))")
    m += [f"キーボードで移れない所 {x[:4]}"] if x else []
    m += pg.mondai
    pg.close()
    return m


def narabe_kensa(b, path):
    """質問と答弁：幅 1248px 以上では、引用が要約の右に、それより狭い幅では、下に出る。→ 問題の並び"""
    m = []
    for w in (1247, 1248, 1920):
        pg = b.hiraku(path, w, 900, ugoki=False)
        pg.evaluate("document.querySelectorAll('details').forEach(d=>d.open=true)")
        x = pg.evaluate("[...document.querySelectorAll('.ln-qa>.body')].filter(e=>e.querySelector(':scope>.ln-turn')&&e.querySelector(':scope>.rg-dl')&&e.checkVisibility()).map(e=>{const a=e.querySelector(':scope>.rg-dl').getBoundingClientRect(),"
                        "z=e.querySelector(':scope>.ln-turn').getBoundingClientRect();return z.left>=a.right&&Math.abs(z.top-a.top)<8?'右':z.top>=a.bottom?'下':'?'})")
        m += [f"幅{w}：要約と引用の並び {collections.Counter(x)}"] if set(x) - {"右" if w > 1247 else "下"} else []
        pg.close()
    return m


def retsu_kensa(b, path):
    """テーマのページの、質問の要旨と答弁の要旨、質問と答弁の組：幅 1024px 以上では左右、それより狭い幅では上下。全部の欄を縦に開いた形と、1つ選んだ形。→ 問題の並び"""
    m = []
    for w in (390, 1023, 1024, 1920):
        for hitotsu in (False, True):
            pg = b.hiraku(path, w, 900, ugoki=False)
            if hitotsu:
                pg.locator(".rg-ronm>.rg-naka>summary").first.click()
            pg.evaluate("s=>document.querySelectorAll(s).forEach(d=>d.open=true)", ".rg-ronm>.rg-naka[open] details" if hitotsu else "details")
            x = pg.evaluate("[...document.querySelectorAll('.rg-2retsu,.rg-kumi')].filter(e=>e.checkVisibility()&&e.children.length===2).map(e=>{const [a,z]=[...e.children].map(c=>c.getBoundingClientRect());return [e.className,z.left>=a.right&&Math.abs(z.top-a.top)<2?'右':z.top>=a.bottom?'下':'?'].join()})")
            hoshii = "右" if w > 1023 else "下"
            m += [f"幅{w}：質問と答弁の並び {collections.Counter(x)}"] if set(x) != {f"rg-2retsu,{hoshii}", f"rg-kumi,{hoshii}"} else []
            pg.close()
    return m


def katachi_kensa(out, pages, K):
    """論点の一覧と中身、戻る、操作の形、キーボード、質問と答弁の並び。→ 問題の並び"""
    def aru(f):          # 「残り」の外に、開く物が2つ以上ある論点と、次の論点と、この中の並びのあるページか
        with open(os.path.join(out, f), encoding="utf-8") as fh:
            return any(x.partition('<details class="ln-keika-mae')[0].count('<details class="ln-more') > 1 and all(t in x for t in ('class="ln-keika-mae', 'rg-konaka"', '<a href="#n-'))
                       for x in fh.read().partition('class="rg-ronm"')[2].split('<details class="rg-naka" id="n-')[1:-1])
    thema = [f for a, f in pages if a == "テーマのページ"]
    zen = next((f for f in sorted(os.listdir(out)) if re.fullmatch(r"r\d+\.html", f) and f not in thema and aru(f)), "")
    ng = [] if zen else ["「すべて開く」を見るページが無い"]
    fs = list(dict.fromkeys([f"{rg.BUHIN_REI}.html", pages[0][1], *([zen] if zen else []), *thema]))
    with Browser() as b:
        for f in fs:
            path = os.path.join(out, f)
            for w, h in ((1024, 768), (1280, 900), (1600, 900)):
                ng += [f"{f} 幅{w}：{x}" for x in erabi_kensa(b, path, w, h)]
            for w, h in ((390, 844), (1023, 768)):
                ng += [f"{f} 幅{w}：{x}" for x in wakenai_kensa(b, path, w, h)]
            for w, h in ((390, 844), (1024, 768), (1280, 900)):
                ng += [f"{f} 幅{w}：{x}" for x in modoru_kensa(b, path, w, h)]
            for w, h in ((390, 844), (800, 1000), (1280, 900)):
                ng += [f"{f} 幅{w}：{x}" for x in sosa_kensa(b, path, w, h, K)]
        for w, h in ((390, 844), (1280, 900)):
            ng += [f"{f} 幅{w}（キーボード）：{x}" for f in fs[:1] + fs[2:] for x in kagi_kensa(b, os.path.join(out, f), w, h)]
        for f in (*fs, next(f for a, f in pages if a == "質問項目のページ")):
            ng += [f"{f} {x}" for x in narabe_kensa(b, os.path.join(out, f))]
        ng += [f"{f} {x}" for f in thema for x in retsu_kensa(b, os.path.join(out, f))]
    return ng


# ページの中を移るリンク（この論点の要因・数値・経過、次の欄）と、閉じるボタンと、たたみの見出し。印刷の形には出さない
UTSURU = '.rg-iki,.rg-iki a,.rg-nh>a,.rg-owari,.rg-owari *,.rg-maru,.rg-hk,.rg-hidari,.rg-sosa,.rg-zen,.rg-sb,.rg-naka-narabi,.rg-modoru'
AKE = "[...document.querySelectorAll('details')].map(d=>d.open)"          # 全部のたたみの、開け閉め
KAMI = 680          # 印刷の本文の幅（px。A4 の縦から、左右の余白 15mm ずつを除いた 180mm）
# 印刷の形で、出ていない中身（欄、たたみの中身、引用、説明の行）、出ている画面だけの部品、紙の幅からはみ出したもの、幅に入らない表の数
INSATSU = """w=>{const v=e=>e.checkVisibility()&&e.getBoundingClientRect().height>0,q=s=>[...document.querySelectorAll(s)],k=e=>e.tagName+'.'+e.className+'#'+e.id;
const x=q('body *').filter(e=>{const r=e.getBoundingClientRect();return r.width&&r.right>w+1&&e.checkVisibility()&&!e.closest('.ln-sr')});
return {nai:q('main section.ln-sec>.ln-secb,main .rg-toji>.ln-secb,main details>:not(summary),main .inyo,main .rg-ichigyo,main dd,main img,.rg-insatsu-atama,.ln-crumb,h1').filter(e=>!v(e)&&(e.textContent.trim()||e.tagName==='IMG')&&!e.matches('.rg-owari,.rg-hariw,.rg-sosa')&&!e.closest('.ln-pr-off,.rg-jun details:not([open])')).map(k),
deru:q('.ln-bar,.rg-obi,.rg-ichiran-btn,.rg-ichiran,.rg-ue,.rg-hariw,.rg-hari,.rg-insatsu,.rg-narabi,.ln-insp,.ln-pr-off,.ln-more:not(.rg-midasu)>summary,UTSURU').filter(v).map(k),
soto:x.map(k),hyo:q('main table').filter(t=>t.getBoundingClientRect().right>w+1||t.scrollWidth>t.clientWidth+1||[...t.querySelectorAll('th,td')].some(c=>c.scrollWidth>c.clientWidth+1)).length}}""".replace("UTSURU", UTSURU)
# 欄を選ぶ画面の形：[開いているか, 中にキーボードの位置があるか, 画面の幅に収まるか, 押せる所のいちばん低い高さ, 「印刷する」を押せるか, チェックの行（欄の id → チェック。「引用も出す」は inyo）, 外せない行]
MADO = """()=>{const p=document.getElementById('ln-insp'),r=p.getBoundingClientRect();return {aku:p.open,naka:p.contains(document.activeElement),haba:!p.open||(r.left>=0&&r.right<=innerWidth&&r.bottom<=innerHeight&&p.scrollWidth<=p.clientWidth),
takasa:Math.min(...[...p.querySelectorAll('label,button')].map(e=>e.getBoundingClientRect().height)),oseru:!p.querySelector('[data-ins="suru"]').disabled,
erabu:Object.fromEntries([...p.querySelectorAll('input')].map(c=>[c.dataset.ryoiki||'inyo',c.checked])),hazusenai:[...p.querySelectorAll('input:disabled')].map(c=>c.dataset.ryoiki)}}"""
# 印刷の形の紙の領域：出ている欄、出ている画面の領域と画面だけの部品、経過の行の数と出ている数、欄ごとの引用の数と出ている数、頭と終わりが出ているか、紙の幅からはみ出したもの、
# 幅に入らない表、いちばん小さい字（pt）、印刷の範囲の行
KAMI_JS = """w=>{const v=e=>e.checkVisibility()&&e.getBoundingClientRect().height>0,q=s=>[...document.querySelectorAll(s)],k=e=>e.tagName+'.'+e.className+'#'+e.id;
const z=q('.rg-kami *').filter(v),g=q('[data-kami="s-keika"] tr[data-k]'),i=q('[data-kami]').map(e=>[e.dataset.kami,[...e.querySelectorAll('.rg-kq')]]).filter(x=>x[1].length);
return {ran:q('[data-kami]').filter(v).map(e=>e.dataset.kami),zen:q('[data-kami]').map(e=>e.dataset.kami),deru:q('.ln-shell,.ln-shell *,.ln-bar,.rg-mihon,.ln-foot,.ln-insp').filter(v).map(k).slice(0,4),gyo:[g.length,g.filter(v).length],inyo:i.map(x=>[x[0],x[1].length,x[1].filter(v).length]),
waku:q('.rg-kh,.rg-kh h1,.rg-kh .ln-crumb,.rg-hanni,.ln-prowari').filter(v).length,soto:z.filter(e=>e.getBoundingClientRect().right>w+1).map(k).slice(0,4),
hyo:q('.rg-kami table').filter(v).filter(t=>t.scrollWidth>t.clientWidth+1||[...t.querySelectorAll('th,td')].some(c=>v(c)&&c.scrollWidth>c.clientWidth+1)).length,
ji:Math.min(...z.filter(e=>[...e.childNodes].some(n=>n.nodeType===3&&n.data.trim())).map(e=>parseFloat(getComputedStyle(e).fontSize)))*.75,hanni:document.querySelector('.rg-hanni').textContent}}"""
# 印の一覧の印刷の形：出方が画面の開け閉めと違う行、月、年度（開いている年度の、開いている月の行だけが出て、開いている年度の月と、年度は、名前と数が出る）、開いている月の
# 名前、印刷の範囲の行の字と、出ているか、「この印刷について」が出ているか
TSUKI_JS = """()=>{const v=e=>e.checkVisibility({contentVisibilityAuto:true})&&e.getBoundingClientRect().height>0,q=s=>[...document.querySelectorAll('.rg-jun '+s)],n=e=>e.closest('.rg-toji').open,h=document.querySelector('.rg-hanni');
return {gyo:q('.rg-ichigyo').filter(e=>v(e)!==(n(e)&&e.closest('.rg-naka').open)).map(e=>e.dataset.k).slice(0,4),
tsuki:q('.rg-naka').filter(e=>[...e.querySelectorAll('summary h3,summary .ln-hosoku>span')].some(x=>v(x)!==n(e))).map(e=>e.id).slice(0,4),
nendo:q('.rg-toji').filter(e=>[...e.querySelectorAll('.ln-sech h2,.ln-sech .ln-hosoku')].filter(v).length!==2).map(e=>e.parentElement.id),
aku:q('.rg-toji[open] .rg-naka[open]>summary h3').map(e=>e.textContent),hanni:h.textContent,deru:v(h.parentElement),owari:v(document.querySelector('.ln-prowari'))}}"""
# 印の一覧の開け閉め：初めの形、開いている年度の、行のいちばん多い月を開いた形、もう1つ、閉じた年度の中の月を開いた形、年度を全部閉じた形
AKERU_TSUKI = """k=>{const d=[...document.querySelectorAll('.rg-toji')],m=e=>[...e.querySelectorAll('.rg-naka')].sort((a,b)=>b.querySelectorAll('.rg-ichigyo').length-a.querySelectorAll('.rg-ichigyo').length)[0];
if(k>0)m(d.find(e=>e.open)).open=true;if(k>1){m(d.find(e=>!e.open)).open=true;const z=d.filter(e=>!e.open).pop();z.open=true;m(z).open=true}if(k>2)d.forEach(e=>{e.open=false})}"""
JI_MIN = 7          # 印刷のいちばん小さい字（pt。docs/design.md 5節の「印刷の文字の大きさ」）
JOTAI = """[[...document.querySelectorAll('details')].map(d=>d.open),[...document.querySelectorAll('.rg-kami,[data-kami]')].map(e=>e.className),
(document.querySelector('.rg-hanni')||{}).textContent,scrollY]"""


def tsuki_deru(pg, K, junbi=False):
    """印の一覧の印刷の形で、画面で開いている月の行の全部が出て、閉じている月の行が1つも出ず、閉じている月と年度は、名前と数だけが出ているか。印刷の範囲の行は、
    スクリプトが、開いている月の名前を入れたとき（junbi。印刷の前の準備をしたあと）だけ出る。→ 問題の並び"""
    x, y = pg.evaluate(INSATSU, KAMI), pg.evaluate(TSUKI_JS)
    out = [f"{t} {sorted(set(x[k]))[:4]}" for k, t in (("nai", "出ていない中身"), ("deru", "出ている画面だけの部品")) if x[k]]
    out += [f"画面の開け閉めと違う{t} {y[k]}" for k, t in (("gyo", "行"), ("tsuki", "月"), ("nendo", "年度")) if y[k]]
    hanni = "、".join(y["aku"]) or K.B("rg-ichi-hanni")
    if (y["hanni"], y["deru"], y["owari"]) != ((hanni, True, True) if junbi else ("", False, True)):
        out.append(f"印刷の範囲の行 {y['hanni']}（出ている {y['deru']}）、開いている月 {y['aku']}")
    return out


def tsuki_kensa(b, path, K):
    """印の一覧の、開け閉めの形ごとの印刷：スクリプトが動かないとき、ボタンを押したとき、ブラウザの印刷のとき。印刷の画面をすぐ1回呼び、開け閉めは変わらない。→ 問題の並び"""
    m = []
    for k in range(4):
        for js in (False, True):
            pg = b.hiraku(path, KAMI, js=js)
            pg.evaluate(AKERU_TSUKI, k)
            mae = pg.evaluate(AKE)
            if js:
                pg.evaluate("()=>{window.print=()=>{window.KAI=(window.KAI||0)+1;dispatchEvent(new Event('beforeprint'))}}")
                pg.evaluate("k=>k%2?document.querySelector('.rg-insatsu').click():window.print()", k)
            pg.emulate_media(media="print")
            x, na = tsuki_deru(pg, K, js), f"開け方{k}（スクリプト{'あり' if js else 'なし'}）"
            y = pg.evaluate(INSATSU, KAMI)
            x += [f"紙の幅からのはみ出し {y['soto'][:4]}"] if y["soto"] else []
            if js:
                x += ["印刷の画面を、1回だけ呼ばない"] if pg.evaluate("window.KAI") != 1 else []
                x += ["印刷のときに、開け閉めが変わる"] if pg.evaluate(AKE) != mae else []
                pg.evaluate("window.dispatchEvent(new Event('afterprint'))")
                x += ["印刷のあとに、もとの形に戻らない"] if pg.evaluate(AKE) != mae or pg.evaluate("document.querySelector('.rg-hanni').textContent") else []
            m += [f"{na}：{t}" for t in x + pg.mondai]
            pg.close()
    return m


def kami_deru(pg, ran, inyo=False, haba=0):
    """印刷の形で、紙の領域だけが出て、欄 ran（None なら、初めのチェックの欄と、作ったときに出しておく欄）と、選んだときだけ引用が出ているか。haba は、紙の
    幅（px。0 なら見ない）。→ 問題の並び"""
    x = pg.evaluate(KAMI_JS, haba or 10 ** 6)
    if ran is None:
        ran = set(rg.KAMI_HAJIME) | set(pg.evaluate("[...document.querySelectorAll('[data-kami]:not(.ln-pr-off)')].map(e=>e.dataset.kami)"))
    keika = "s-keika" in ran
    out = [f"出ている欄 {x['ran']}、選んだ欄 {sorted(ran)}"] if x["ran"] != [i for i in x["zen"] if i in ran] else []
    out += [f"画面の領域が出ている {x['deru']}"] if x["deru"] else []
    out += [f"経過の行 {x['gyo']}"] if x["gyo"][1] != x["gyo"][0] * keika else []
    out += [f"引用 {t}" for t in x["inyo"] if t[2] != t[1] * (inyo and t[0] in ran)]          # 出している欄の引用だけが、全部出る
    out += [f"頭か終わりが出ていない（{x['waku']}）"] if x["waku"] != 5 else []
    out += [f"いちばん小さい字 {x['ji']}pt"] if x["ji"] < JI_MIN else []
    if haba:
        out += [f"紙の幅からのはみ出し {x['soto']}、幅に入らない表 {x['hyo']}"] if x["soto"] or x["hyo"] else []
    return out


def erabu_kensa(b, path, w, h, K):
    """印刷する欄を選ぶ画面を、ブラウザで動かす：何も開いていないとき、論点を1つと数値の欄（無ければ、ほかの閉じた欄）を開いたとき、全部を選んだ
    とき、引用だけを足したとき、引用を足して、経過のほかの全部を選んだとき（ほかの欄の引用は出る）、ボタンを使わないとき。→ 問題の並び"""
    m = []
    nashi, ari = K.B("rg-insatsu-keika").split("／")
    for na in ("何も開かない", "論点と欄を開く", "全部を選ぶ", "引用も出す", "経過を外す", "ボタンを使わない"):
        pg = b.hiraku(path, w, h, ugoki=False)
        pg.evaluate("()=>{window.print=()=>{window.KAI=(window.KAI||0)+1;dispatchEvent(new Event('beforeprint'))}}")
        if pg.evaluate("[...document.querySelectorAll('.ln-pr,.ln-pr *')].some(e=>e.checkVisibility())"):
            m.append(f"{na}：画面の形に、紙の領域が見えている")
        zen = pg.evaluate("[...document.querySelectorAll('[data-kami]')].map(e=>e.dataset.kami)")
        aru = pg.locator("#ln-insp input[data-inyo]").count() > 0          # 「引用も出す」の行があるか
        if na in ("論点と欄を開く", "ボタンを使わない"):
            pg.evaluate("()=>{const n=document.querySelector('.rg-naka');if(n)n.open=true;const d=document.querySelector('#s-suji>.rg-toji')||document.querySelector('.rg-toji:not([open])');if(d)d.open=true}")
        hiraita = set(pg.evaluate("[...document.querySelectorAll('.rg-toji[open]')].map(d=>d.parentElement.id)"))
        deru = {i for i in zen if i in rg.KAMI_HAJIME or i in hiraita}
        mae, inyo = pg.evaluate(JOTAI), False
        namae = pg.evaluate("Object.fromEntries([...document.querySelectorAll('#ln-insp input[data-ryoiki]')].map(c=>[c.dataset.ryoiki,c.nextElementSibling.textContent]))")
        if na == "ボタンを使わない":
            pg.emulate_media(media="print")
            pg.evaluate("window.dispatchEvent(new Event('beforeprint'))")
        else:
            pg.click(".rg-insatsu")
            x = pg.evaluate(MADO)
            if not (x["aku"] and x["naka"] and x["haba"] and x["oseru"]) or x["takasa"] < OSERU or x["hazusenai"] != ["s-setsumei"]:
                m.append(f"{na}：欄を選ぶ画面の形 {x}")
            if x["erabu"] != {i: i in deru for i in zen} | ({"inyo": False} if aru else {}):
                m.append(f"{na}：初めのチェック {x['erabu']}")
            if na == "何も開かない":          # Esc と「閉じる」で閉じると、ボタンに戻る
                for f in (lambda: pg.keyboard.press("Escape"), lambda: pg.click('[data-ins="tojiru"]')):
                    f()
                    pg.wait_for_timeout(50)
                    if pg.evaluate(MADO)["aku"] or not pg.evaluate("document.activeElement.matches('.rg-insatsu')") or pg.evaluate("window.KAI") or pg.evaluate(JOTAI) != mae:
                        m.append("閉じたあとに、ボタンに戻らないか、ページの形が変わった")
                    pg.click(".rg-insatsu")
            if na == "全部を選ぶ":
                for c in pg.locator("#ln-insp input:not(:disabled)").all():
                    c.check()
                deru, inyo = set(zen), aru
            if na in ("引用も出す", "経過を外す") and aru:
                pg.check("#ln-insp input[data-inyo]")
                inyo = na == "引用も出す"
            if na == "経過を外す" and "s-keika" in zen:
                for c in pg.locator("#ln-insp input[data-ryoiki]:not(:disabled)").all():
                    c.check()
                pg.uncheck('#ln-insp input[data-ryoiki="s-keika"]')
                deru, inyo = set(zen) - {"s-keika"}, aru
            pg.click('[data-ins="suru"]')
            pg.wait_for_function("window.KAI===1", timeout=20000)
            pg.emulate_media(media="print")
        m += [f"{na}：{x}" for x in kami_deru(pg, deru, inyo)]
        hanni = pg.evaluate("document.querySelector('.rg-hanni').textContent")
        if hanni != "、".join((ari if inyo else nashi) if i == "s-keika" else namae[i] for i in zen if i in deru):
            m.append(f"{na}：範囲の行 {hanni}")
        pg.emulate_media(media="screen")
        pg.evaluate("window.dispatchEvent(new Event('afterprint'))")
        if pg.evaluate(JOTAI) != mae:
            m.append(f"{na}：印刷のあとに、もとの形に戻らない")
        m += pg.mondai
        pg.close()
    return [f"幅{w}：{x}" for x in m]


def insatsu_kensa(out, pages, K):
    """印刷の形と、印刷のボタン。→ 問題の並び"""
    ng = []
    with Browser() as b:
        for na, f in pages:
            path, m = os.path.join(out, f), []
            ichi = f in {x for x, _ in rg.SHIRUSHI_PAGE.values()}          # 印の一覧は、画面で開いている月だけを出す
            m += tsuki_kensa(b, path, K) if ichi else []
            for js in () if ichi else (False, True):          # スクリプトが動かないとき（CSS だけ）と、印刷の前の準備をしたとき
                pg = b.hiraku(path, KAMI, js=js)
                pg.emulate_media(media="print")
                kami = pg.locator("#ln-insp").count()          # 事業・制度のページは、紙の領域。全部の欄と引用を選んだ形
                if js:
                    if kami:
                        pg.evaluate("()=>{window.print=()=>{};document.querySelector('.rg-insatsu').click();document.querySelectorAll('#ln-insp input').forEach(c=>{c.checked=true});"
                                    "document.querySelector('[data-ins=\"suru\"]').click()}")
                    else:
                        pg.evaluate("window.dispatchEvent(new Event('beforeprint'))")
                    if pg.evaluate("document.querySelectorAll('.ln-pr-off').length") or not kami and pg.evaluate("document.querySelectorAll('main details:not([open])').length"):
                        m.append("全部を選んでも、開かない所がある")
                    if not pg.evaluate("[...document.head.querySelectorAll('style')].some(s=>/^@page ln-rp{@top-left.*@top-right.*@bottom-left.*@bottom-right.*counter\\(page\\).*counter\\(pages\\)/.test(s.textContent))"):
                        m.append("各ページの上と下の欄の決まりが無い")
                if kami:
                    ran = set(pg.evaluate("[...document.querySelectorAll('[data-kami]')].map(e=>e.dataset.kami)")) if js else None
                    m += [f"紙の領域（スクリプト{'あり' if js else 'なし'}）：{x}" for x in kami_deru(pg, ran, js and pg.locator("#ln-insp input[data-inyo]").count() > 0, KAMI)]
                    pg.close()
                    continue
                x = pg.evaluate(INSATSU, KAMI)
                m += [f"{t}（スクリプト{'あり' if js else 'なし'}）{sorted(set(x[k]))[:4]}" for k, t in (("nai", "出ていない中身"), ("deru", "出ている画面だけの部品"), ("soto", "紙の幅からのはみ出し")) if x[k]]
                m += [f"紙の幅に入らない表 {x['hyo']}"] if x["hyo"] else []
                pg.close()
            for w, h in ((390, 844), (1280, 900)):
                pg = b.hiraku(path, w, h, ugoki=False)
                mae = pg.evaluate("[...document.querySelectorAll('details')].map(d=>d.open)")
                if ichi:
                    pg.evaluate(AKERU_TSUKI, 1)
                    mae = pg.evaluate("[...document.querySelectorAll('details')].map(d=>d.open)")
                pg.evaluate("()=>{window.print=()=>{window.KAI=(window.KAI||0)+1;window.TOJI=document.querySelectorAll('details:not([open])').length+[...document.images].filter(i=>!i.complete).length}}")
                r = pg.evaluate("[...document.querySelectorAll('h1,.rg-insatsu,.rg-dai')].map(e=>e.getBoundingClientRect()).map(r=>[r.left,r.top,r.right,r.bottom])")      # 囲み、題、ボタン
                if (r[2][1] < r[1][3] - 1) if w < 768 else (abs(r[2][2] - r[0][2]) > 1 or r[2][0] < r[1][2] or r[2][1] >= r[1][3]):
                    m.append(f"幅{w}：印刷のボタンの場所 {r}")
                if pg.locator("#ln-insp").count():
                    pg.close()
                    m += erabu_kensa(b, path, w, h, K)
                    continue
                pg.click(".rg-insatsu")
                try:
                    pg.wait_for_function("window.KAI===1", timeout=20000)
                except Exception as e:
                    m.append(f"幅{w}：ボタンを押しても、印刷の画面を呼ばない（{type(e).__name__}）")
                if ichi and pg.evaluate("[...document.querySelectorAll('details')].map(d=>d.open)") != mae:
                    m.append(f"幅{w}：印刷の画面を呼ぶときに、開け閉めが変わる")
                if not ichi and pg.evaluate("window.TOJI"):
                    m.append(f"幅{w}：印刷の画面を呼ぶときに、閉じている所か、読めていない画像がある")
                pg.evaluate("window.dispatchEvent(new Event('afterprint'))")
                if pg.evaluate("[...document.querySelectorAll('details')].map(d=>d.open)") != mae:
                    m.append(f"幅{w}：印刷のあとに、もとの形に戻らない")
                m += pg.mondai
                pg.close()
            ng += [f"{na} {f}：{x}" for x in m]
    return ng


def sagasu_data(out):
    """検索のデータのファイル → {P, N, R, M}（tools/ronten_gamen.py の sagasu_data）。"""
    with open(os.path.join(out, rg.SAGASU_DATA), encoding="utf-8") as f:
        m = re.fullmatch(r'window\.RG_KENSAKU="([A-Za-z0-9+/=]+)";\n', f.read())
    return json.loads(gzip.decompress(base64.b64decode(m.group(1))))


def sagasu_kensa(out, D, ids):
    """検索のデータの中身と、結果から行くリンクの先と、ファイルの大きさ。→ 問題の並び"""
    d = sagasu_data(out)
    ng = [f"事業・制度が違う（{len(d['P'])}）"] if [x[0] for x in d["P"]] != [*D.page, *D.thema] else []
    ng += ["論点が違う"] if [(d["P"][p][0], n) for p, n, _ in d["N"]] != [(i, n) for i in [*D.page, *D.thema] for n in D.naka.get(i, [])] else []
    ng += ["前の論点が違う"] if d["M"] != [[x, D.jiko[x]["name"]] for x in dict.fromkeys(y["mae"] for y in rh.read_tsv("teigi/ronten-mae.tsv"))] else []
    keika = {x["id"]: x for v in D.keika.values() for x in v}
    ng += ["経過の行が違う"] if collections.Counter(r[2] for r in d["R"]) != collections.Counter(keika.keys()) else []
    for p, n, i, _, y, q in d["R"]:
        x, saki = keika.get(i), ids.get(d["P"][p][0] + ".html", ())
        if not x or q != rg.modosu(x["inyo"]).replace("\n", "") or y != rg.hi_bun(x["yoyaku"]):
            ng.append(f"{i}：要約か引用の字が、表と違う")
        if i not in saki or (n >= 0 and f"n-{d['N'][n][1]}" not in saki):
            ng.append(f"{i}：結果から行くリンクの先が無い")
    ng += [f"{d['P'][p][0]}.html#n-{n}：リンクの先が無い" for p, n, _ in d["N"] if f"n-{n}" not in ids.get(d["P"][p][0] + ".html", ())]
    o = rg.sagasu_ookisa(out)
    return ng + ([f"大きさ {o:,} バイト"] if o > rg.SAGASU_MAX else [])


# 検索のページで入れる言葉 → 初めの結果に出るはずの、事業・制度のページ（空の並びは、結果が出ないはずの言葉。None は、結果が1つ以上あればよい）
SAGASU_REI = (("公民館　機能強化", "r00444"), ("チョイソコひの", "r00009"), ("r02804", "r02804"), ("hoiku02", "r02804"),
              ("町として今後の公共交通をどのように維持し、高齢者の移動手段の確保に取り組んでいくのか、町長の考えを伺う", None), ("橋", ""), ("地域における人づくり", "r03027"), ("住民の自己実現への支援", "r03027"))


# 同じ結果になるはずの2つの言葉：異体字の表の組（曽と曾）と、同じ意味の言葉の表の組。どの事業・制度が出るかだけを比較し、並びは比較しない
# （並びは、入力の字と名前が同じかでも決まるため）
SAGASU_ONAJI = (("宇曽川", "宇曾川"), ("空き家", "空家"))
KEKKA = "[...document.querySelectorAll('.rg-klist h2 a')].map(a=>a.getAttribute('href').replace('.html',''))"


def sagasu_onaji(b, out, K, kumi):
    """2つの言葉のそれぞれで探し、残りも全部表示して、結果の事業・制度を比較する。→ 問題の並び"""
    r = []
    for q in kumi:
        pg = b.hiraku(os.path.join(out, rg.SAGASU), 1280)
        pg.fill("form input[name=q]", q)
        pg.press("form input[name=q]", "Enter")
        dai = K.ji("sagasu-res-q").partition("{n}")[0].format(q=q)
        try:
            pg.wait_for_function("t=>document.getElementById('k-dai').textContent.startsWith(t)", arg=dai, timeout=20000)
        except Exception as e:
            pg.close()
            return [f"「{q}」：結果が出ない（{type(e).__name__}）"]
        while pg.locator("#k-motto").count():
            pg.click("#k-motto")
        r.append(set(pg.evaluate(KEKKA)))
        pg.close()
    if r[0] and r[0] == r[1]:
        return []
    return [f"「{kumi[0]}」の結果 {len(r[0])} と「{kumi[1]}」の結果 {len(r[1])} が同じでない（片方だけ：{sorted(r[0] ^ r[1])[:5]}）"]


def sagasu_browser(out, K, ids):
    """検索のページと、上の帯の検索の欄を、ブラウザで動かす。→ 問題の並び"""
    ng = []
    with Browser() as b:
        for q, saki in SAGASU_REI:
            pg = b.hiraku(os.path.join(out, rg.INDEX if q == SAGASU_REI[0][0] else "r00009.html"), 1280)
            if pg.locator(".ln-bbtn").count():
                pg.click(".ln-bbtn")
            pg.fill("form input[name=q]", q)
            pg.press("form input[name=q]", "Enter")
            dai = K.ji("sagasu-res-q").partition("{n}")[0].format(q=q)
            try:
                pg.wait_for_function("t=>document.getElementById('k-dai')&&document.getElementById('k-dai').textContent.startsWith(t)", arg=dai, timeout=20000)
            except Exception as e:                      # 結果が出ないときは、ほかの言葉の検査も続ける
                ng.append(f"「{q}」：結果が出ない（{type(e).__name__}）")
                pg.close()
                continue
            r = pg.evaluate(KEKKA)
            if (saki == "" and (r or K.B("rg-sagasu-1ji") not in pg.inner_text("#k-kekka"))) or (saki and r[:1] != [saki]) or (saki is None and not r):
                ng.append(f"「{q}」：結果 {r[:3]}")
            for h in pg.evaluate("[...document.querySelectorAll('.rg-klist a')].map(a=>a.getAttribute('href'))"):
                a, _, z = h.partition("#")
                if a not in ids or (z and z not in ids[a]):
                    ng.append(f"「{q}」：リンクの先が無い（{h}）")
            for w in HABA:
                pg.set_viewport_size({"width": w, "height": 844})
                x = pg.evaluate(SHIRABE)
                ng += [f"「{q}」 幅{w}：{x}"] if x["haba"] > 0 or x["o"] or x["s"] else []
            ng += [f"「{q}」：{m}" for m in pg.mondai]
            pg.close()
        for kumi in SAGASU_ONAJI:
            ng += sagasu_onaji(b, out, K, kumi)
        # 結果の経過の行のリンクから、事業・制度のページのその論点が開く
        pg = b.hiraku(os.path.join(out, rg.SAGASU), 1280)
        pg.evaluate("q=>{location.hash='#q='+q}", urllib.parse.quote(SAGASU_REI[0][0]))
        pg.click(".rg-kgyo a[href*='#k']")
        pg.wait_for_load_state()
        if not pg.evaluate("()=>{const x=document.getElementById(location.hash.slice(1));return !!x&&x.getBoundingClientRect().height>0}"):
            ng.append("結果の経過の行のリンクから、その行が開かない")
    return ng


# ---- 前の ID からの案内 ----

MAE_BUN = {"計画の記述": "rg-mae-kisai", "使わない": "rg-mae-nashi", "まとめた": "rg-mae-saki", "分かれた": "rg-mae-saki"}      # 表の wake → 文の ID


def mae_erabu(hyo):
    """ブラウザで開く、案内のページ：文の形ごとに、移った先のいちばん多いもの → [(形, ファイル)]。"""
    n = collections.defaultdict(set)
    for x in hyo["teigi/ronten-mae"]:
        n[x["wake"], x["mae"]].add(x["saki"])
    return [(f"前の ID からの案内（{w}）", rg.mae_file(max((m for a, m in n if a == w), key=lambda m: len(n[w, m])))) for w in MAE_BUN]


def mae_hoshii(K, hyo):
    """移った先の表から作った、案内のページにあるはずのもの：前の ID → (文, [(リンクの先, 名前)], 理由)。並びは表の順。"""
    mei = {x["id"]: x["name"] for x in hyo["teigi/ronten"]}
    for x in rh.read_tsv("teigi/jiko.tsv"):
        mei.setdefault(x["id"], x["name"])
    page, ue = {x["id"] for x in hyo["teigi/ronten-page"]}, group_ue(hyo)
    out = {}
    for x in hyo["teigi/ronten-mae"]:
        bun, saki, riyu = out.setdefault(x["mae"], (K.B(MAE_BUN[x["wake"]]), {}, []))
        s = x["saki"]
        if not s:
            riyu.append(x["chu"])
        for u in [s] if s in page else ue.get(s, []):
            v = saki.setdefault(u, [])
            a = [(f"{u}.html#s-kisai", K.B("rg-kisai"))] if x["wake"] == "計画の記述" else [] if s in page else [(f"{u}.html#n-{s}", mei[s])]
            v += [y for y in a if y not in v]
    return {m: (b, [z for u, v in s.items() for z in [(f"{u}.html", mei[u]), *v]], r) for m, (b, s, r) in out.items()}, mei


def group_ue(hyo):
    """論点 → それが入っている事業・制度（ページの表の順）。"""
    out = collections.defaultdict(set)
    for x in hyo["teigi/ronten-naka"]:
        out[x["naka"]].add(x["ue"])
    return {k: [x["id"] for x in hyo["teigi/ronten-page"] if x["id"] in v] for k, v in out.items()}


def mae_mondai(K, h, i, mei, hoshii):
    """案内のページ1つの HTML が、表のとおりか。→ 問題の並び"""
    bun, saki, riyu = hoshii
    m = re.search(r'<section [^>]*id="s-saki"[^>]*><div class="ln-sech"><h2 [^>]*>(.*?)</h2></div><div class="ln-secb">(.*?)</div></section>', h, re.S)
    if not m:
        return ["移った先の欄が無い"]
    ng = [] if [ji(x) for x in re.findall(r"<h1 [^>]*>(.*?)</h1>", h)] == [mei] else ["前の論点の名前が違う"]
    ng += [f"「{x}」が1つでない" for x in (K.B("rg-mae-dai"), K.B("gamen-id-gyo", id=i)) if [ji(y) for y in re.findall(r'<p class="ln-hosoku">(.*?)</p>', h)].count(x) != 1]
    ng += [] if ji(m.group(1)) == bun else [f"文が違う（{ji(m.group(1))}）"]
    atta = [(a, ji(t)) for a, t in re.findall(r'<a href="([^"]*)">(.*?)</a>', m.group(2))]
    ng += [] if atta == saki else [f"移った先が違う（表 {len(saki)}、出したもの {len(atta)}）"]
    ng += [] if (saki and not any(riyu)) or (not saki and len(riyu) == 1 and riyu[0] and ji(m.group(2)) == riyu[0]) else ["新しい版に無い理由が、表の注と違う"]
    return ng


def mae_kensa(K, hyo, out, link):
    """→ (問題の並び, 移った先のリンクの数)"""
    hoshii, mei = mae_hoshii(K, hyo)
    atta = {f for f in link if f.startswith("mae-")}
    ng = [f"{f}：表の前の ID と合わない" for f in sorted(atta ^ {rg.mae_file(i) for i in hoshii})]
    for i, x in hoshii.items():
        if rg.mae_file(i) in atta:
            with open(os.path.join(out, rg.mae_file(i)), encoding="utf-8") as f:
                ng += [f"{rg.mae_file(i)}：{y}" for y in mae_mondai(K, f.read(), i, mei[i], x)]
    ng += [f"{f}：案内のページへのリンクがある" for f, hs in link.items() if any(h.startswith("mae-") for h in hs)]
    return ng, sum(len(x[1]) for x in hoshii.values())


def mae_browser(out, K, hyo):
    """検索の欄に前の ID を入力して、案内のページを開く。前の ID でない字では、案内が出ない。→ 問題の並び"""
    ng, pages = [], [f for _, f in mae_erabu(hyo)]
    ID = [f[4:-5] for f in pages]
    mae = {x["mae"] for x in hyo["teigi/ronten-mae"]}
    nai = [ID[0][:-1] + "x", ID[0] + " " + ID[1], next(x["name"] for x in rh.read_tsv("teigi/jiko.tsv") if x["id"] == ID[0])] + [q for q, _ in SAGASU_REI]
    if set(nai) & mae:
        return [f"前の ID でない字の例が、前の ID になっている（{sorted(set(nai) & mae)}）"]
    with Browser() as b:
        for w, h in ((390, 844), (1280, 900)):
            for q in [*ID, f" {ID[0].upper()} ", *nai]:
                pg = b.hiraku(os.path.join(out, "r00009.html"), w, h)
                pg.click(".ln-bbtn")
                pg.fill("form input[name=q]", q)
                pg.press("form input[name=q]", "Enter")
                try:
                    pg.wait_for_function("t=>document.getElementById('k-dai')&&document.getElementById('k-dai').textContent.startsWith(t)",
                                         arg=K.ji("sagasu-res-q").partition("{n}")[0].format(q=q.strip()), timeout=20000)
                except Exception as e:
                    ng.append(f"幅{w}「{q}」：結果が出ない（{type(e).__name__}）")
                    pg.close()
                    continue
                r, t = pg.evaluate(KEKKA), pg.inner_text("#k-kekka")
                if q in nai:
                    ng += [f"幅{w}「{q}」：案内が出る"] if any(x.startswith("mae-") for x in r) or K.B("rg-mae-id") in t else []
                    pg.close()
                    continue
                f = rg.mae_file(q.strip().lower())
                x = pg.evaluate(SHIRABE)
                ng += [f"幅{w}「{q}」：形 {x}"] if x["haba"] > 0 or x["o"] or x["s"] else []
                if r != [f[:-5]] or t.count(K.B("rg-mae-id")) != 1:
                    ng.append(f"幅{w}「{q}」：結果 {r[:3]}")
                else:
                    pg.click(".rg-klist h2 a")
                    pg.wait_for_load_state()
                    if not pg.url.endswith("/" + f) or K.B("gamen-id-gyo", id=f[4:-5]) not in pg.inner_text(".ln-page"):
                        ng.append(f"幅{w}「{q}」：押しても、案内のページが開かない（{pg.url}）")
                ng += pg.mondai
                pg.close()
            pg = b.hiraku(os.path.join(out, pages[0]), w, h, ugoki=False)          # 計画の行の欄へのリンク
            pg.click("#s-saki a[href$='#s-kisai']")
            pg.wait_for_load_state()
            pg.wait_for_timeout(300)
            if not pg.evaluate("()=>{const s=document.getElementById('s-kisai'),r=s.getBoundingClientRect();return s.firstElementChild.open&&r.top>=0&&r.top<innerHeight/2&&s.querySelector('.rg-gyo').getBoundingClientRect().height>0}"):
                ng.append(f"幅{w}：リンクを押しても、行き先の欄が開いて見えない")
            ng += pg.mondai
            pg.close()
    return ng


RE_ICHIGYO = re.compile(r'<li class="rg-ichigyo" data-k="([^"]+)"><p [^>]*><span [^>]*>([^<]*)</span><span [^>]*>([^<]*)</span><a href="([^"]*)">(.*?)</a></p><p>(.*?)</p></li>')
RE_TSUKI = re.compile(r'<details class="rg-naka" id="([^"]+)"( open)?><summary><h3>([^<]*)</h3><span class="ln-hosoku"><span>(\d+)</span></span></summary>')


def ji(h):
    """HTML の中の字。"""
    return html.unescape(re.sub(r"<[^>]*>", "", h))


def shirushi_kensa(K, hyo, D, f, h, ids):
    """印の一覧のページ1つ（ファイルの名前 f、HTML h）を、経過の表と比較する。ids は、ページ → id の集まり。→ 問題の並び"""
    shirushi = next(v for v, k in K.data["経過の印"].items() if rg.SHIRUSHI_PAGE.get(k, ("",))[0] == f)
    hoshii = {x["id"]: x for x in hyo["taio/ronten-keika"] if shirushi in x["shirushi"].split(";")}
    ng, atta, nendo, kazu, tsuki, onaji = [], [], [], {}, [], set()
    for s in re.split(r'(?=<section )', h)[1:]:
        i, rows = re.search(r' id="([^"]+)"', s).group(1), RE_ICHIGYO.findall(s)
        nendo.append(i)
        kazu[i] = len(rows)
        if s.count('class="rg-ichigyo"') != len(rows):
            ng.append(f"{i}：行の形が違う")
        if f'</h2><span class="ln-hosoku">{len(rows)}</span>' not in s:
            ng.append(f"{i}：見出しの数が、行の数 {len(rows)} と違う")
        # 月の行：全部の行がどれかの月に入り、名前と数が中の行と合い、初めは閉じている
        g = re.split(r'(?=<details class="rg-naka")', s)
        naka, n_tsuki = {}, 0
        for t in g[1:]:
            m, ks = RE_TSUKI.match(t), [r[0] for r in RE_ICHIGYO.findall(t)]
            if not m or m.group(2) or m.group(3) != rg.hi(m.group(1)[2:]) or int(m.group(4)) != len(ks) or not ks:
                ng.append(f"{i}：月の行の形か、名前か、数が違う（{t[:60]}）")
                continue
            tsuki.append(m.group(1))
            n_tsuki += int(m.group(4))
            naka.update((k, m.group(1)) for k in ks)
        if n_tsuki != len(rows) or 'class="rg-ichigyo"' in g[0]:
            ng.append(f"{i}：月の行の数の合計 {n_tsuki} が、年度の行の数 {len(rows)} と違うか、月に入っていない行がある")
        for k, d, shu, a, na, y in rows:
            atta.append(k)
            x = hoshii.get(k)
            if not x:
                ng.append(f"{k}：表に、この印の付いた行が無い")
                continue
            if naka.get(k) != "m-" + x["hi"][:7]:
                ng.append(f"{k}：月が違う（{x['hi']} が {naka.get(k)}）")
            t, tk = (int(z) for z in x["hi"].split("-")[:2])
            if i != f"nd-{t if tk >= 4 else t - 1}":          # 4月から翌年3月まで
                ng.append(f"{k}：年度の欄が違う（{x['hi']} が {i}）")
            shurui = K.D("経過の種類", x["shu"]) if x["shu"] not in rh.SHITSUMON else K.B(
                "rg-iinkai" if x["toi"].startswith("sp:") else "mcp-issue-ippan" if x["toi"].startswith("iq:") else "mcp-issue-shitsugi")
            if (d, shu, ji(na)) != (rg.hi(x["hi"]), shurui, D.name(x["ronten"])):
                ng.append(f"{k}：日か種類か名前が、表と違う（{d} {shu} {ji(na)}）")
            if ji(y) != rg.hi_bun(x["yoyaku"]):
                ng.append(f"{k}：要約の字が、表と違う")
            else:
                onaji.add(k)
            if a != f"{x['ronten']}.html#{k}" or k not in ids.get(f"{x['ronten']}.html", ()):
                ng.append(f"{k}：リンクの先の行が無い（{a}）")
    if sorted(atta) != sorted(hoshii):
        ng.append(f"表の行 {len(hoshii)}、出した行 {len(atta)}")
    jun = [(hoshii[k]["hi"], hoshii[k]["ronten"]) for k in atta if k in hoshii]
    if [a for a, _ in jun] != sorted(a for a, _ in jun) or nendo != sorted(nendo) or tsuki != sorted(set(tsuki)):
        ng.append("日付の古い順に並んでいない")
    if sum(a != b for a, b in zip(jun, jun[1:])) != len(set(jun)) - 1:
        ng.append("同じ日の同じ事業・制度の行が、続いていない")
    hiraku = re.findall(r'<section [^>]*id="([^"]+)"[^>]*><details class="rg-toji" open>', h)
    if hiraku != [max(kazu, key=kazu.get)]:
        ng.append(f"初めに開いている欄 {hiraku}")
    # 印刷の終わりの範囲の行は、空で置き、スクリプトが、開いている月の名前か、開いた月が無いことを示す字を入れる
    a, z = K.B("gamen-insatsu-hanni", bun="").split("｜")
    if h.count(f'<dt>{rg.E(a)}</dt><dd>{rg.E(z)}<span class="rg-hanni" data-nashi="{rg.E(K.B("rg-ichi-hanni"))}"></span></dd>') != 1 or h.count(f'>{rg.E(K.B("gamen-insatsu-owari"))}<') != 1:
        ng.append("印刷の範囲の行が無いか、形が違う")
    # 表の字と同じ要約だけを除いた残りに、氏名が無いか（氏名の欄も、議員ごとの見出し、数、並びも、残りに氏名が出るので、ここで止まる）
    h = RE_ICHIGYO.sub(lambda m: m.group(0).replace(f"<p>{m.group(6)}</p></li>", "</li>") if m.group(1) in onaji else m.group(0), h)
    t = re.sub(r"\s", "", ji(re.sub(r"<(script|style).*?</\1>", "", h, flags=re.S)))
    return ng + [f"要約のほかの所に、発言者の氏名がある（{n}）" for n in sorted({re.sub(r"\s", "", x["name"]) for x in D.sid.values() if x["name"]}) if len(n) > 2 and n in t]


def shirushi_link(K, D, i, h, ids):
    """事業・制度のページ1つの、経過の行の印のリンクが、表の印と同じで、行き先の月があるか。→ (問題の並び, リンクのある行の数)"""
    gyo = re.split(r'<(?:article|div) class="(?:ln-qa|rg-gyo)" id="(k\d+)"', h)
    atta = {k: re.findall(r'<a class="rg-shirushi-e" href="([^"#]*)#([^"]*)"><span class="rg-shirushi">([^<]*)</span>', s) for k, s in zip(gyo[1::2], gyo[2::2])}
    ng, n = [], 0
    for x in D.keika[i]:
        hoshii = [(rg.SHIRUSHI_PAGE[k][0], "m-" + x["hi"][:7], K.rg[k]) for s in x["shirushi"].split(";") if s
                  for k in [K.data["経過の印"][s]] if k in rg.SHIRUSHI_PAGE]
        n += bool(hoshii)
        if atta.get(x["id"], []) != hoshii or any(z not in ids.get(a, ()) for a, z, _ in hoshii):
            ng.append(f"{i} {x['id']}：印のリンク {atta.get(x['id'])}")
    return ng, n


NARABI = """()=>{const v=(s,f)=>[...document.querySelectorAll(s)].map(f);return {ran:v('main section.ln-sec',e=>e.id),tsuki:v('.rg-jun .rg-naka',e=>e.id),gyo:v('.rg-ichigyo',e=>e.dataset.k),obi:v('.rg-obi a',e=>e.hash.slice(1)),
osu:v('.rg-narabi button',e=>e.getAttribute('aria-pressed')),tsugi:v('.rg-owari>a',e=>e.hidden?'':e.hash.slice(1)+e.textContent),na:v('main section.ln-sec h2',e=>e.textContent)}}"""
OSERU_SHIRUSHI = """()=>[...document.querySelectorAll('.rg-narabi button,.rg-ichigyo a,.rg-ie a,.rg-shirushi-e')].map(e=>[e.className||e.textContent.slice(0,12),e.getBoundingClientRect().height]).filter(x=>x[1]&&x[1]<%d).slice(0,4)""" % OSERU


def shirushi_browser(out, K):
    """印の一覧を、ブラウザで動かす：月の行の開け閉め、並びの切り替え、行を押した先、「戻る」、印を押した先、スクリプトが動かないときの形。→ 問題の並び"""
    ng = []
    with Browser() as b:
        for f, _ in rg.SHIRUSHI_PAGE.values():
            for w, h in ((390, 844), (1280, 900)):
                m = []
                pg = b.hiraku(os.path.join(out, f), w, h, ugoki=False)
                mae = pg.evaluate(NARABI)
                m += [f"押せる所の高さ {x}" for x in pg.evaluate(OSERU_SHIRUSHI)]
                # 初めは、行のいちばん多い年度だけが開き、月は全部閉じている。月の行を押すと開き、もう1度押すと閉じる
                if [x[:3] for x in pg.evaluate(HIRAITA)] != ["nd-"] or pg.locator(".rg-ichigyo:visible").count():
                    m.append(f"初めに開いているもの {pg.evaluate(HIRAITA)}")
                t = pg.locator(".rg-toji[open] .rg-naka").first
                for hiraku in (True, False):
                    t.locator("summary").click()
                    if pg.locator(".rg-ichigyo:visible").count() != (t.locator(".rg-ichigyo").count() if hiraku else 0):
                        m.append("月の行を押しても、開かないか、閉じない")
                pg.locator(".rg-narabi button").nth(1).click()
                ato = pg.evaluate(NARABI)
                if any(ato[k] != mae[k][::-1] for k in ("ran", "tsuki", "gyo", "obi", "osu", "na")) or len(set(mae["ran"])) < 2 or mae["osu"] != ["true", "false"]:
                    m.append("並びの切り替えで、順が逆にならない")
                for x in (mae, ato):
                    if x["tsugi"] != [i + K.B("rg-tsugi", name=t) for i, t in zip(x["ran"][1:], x["na"][1:])] + [""]:
                        m.append(f"次の欄へのリンクが、並びと違う {x['tsugi']}")
                # 新しい順のまま、論点に付く行を押し、「戻る」で戻る。印を押すと、一覧の年度の欄と月が開く
                k = pg.evaluate("""()=>{const a=[...document.querySelectorAll('.rg-toji[open] .rg-ichigyo a')];return a[a.length>>1].closest('li').dataset.k}""")
                pg.locator(f'.rg-naka:has([data-k="{k}"])>summary').click()
                g = modoru(pg, pg.locator(f'[data-k="{k}"] a'), f"行 {k}")
                next(g)
                x = pg.evaluate("""k=>{const e=document.getElementById(k),r=e&&e.getBoundingClientRect(),n=e&&e.closest('.rg-naka');return [location.hash.slice(1),!!r&&r.height>0&&r.top>=0&&r.top<innerHeight,!n||n.open]}""", k)
                if x != [k, True, True]:
                    m.append(f"行 {k} を押した先で、論点が開かないか、行が見えない {x}")
                m += [f"押せる所の高さ {x}" for x in pg.evaluate(OSERU_SHIRUSHI)]
                pg.wait_for_timeout(400)          # いまの位置を残す 250ms のタイマーが済んでから戻る（済む前だと、検査の側が、戻り終わる前に進む）
                m += filter(None, g)
                if pg.evaluate(NARABI) != ato:
                    m.append("「戻る」で、並びがもとに戻らない")
                pg.locator(f'[data-k="{k}"] a').click()
                pg.wait_for_load_state()
                pg.evaluate(TOMARU)
                a = pg.locator(f'[id="{k}"] a.rg-shirushi-e[href^="{f}"]')
                saki = a.get_attribute("href").partition("#")[2]
                a.click()
                pg.wait_for_load_state()
                pg.evaluate(TOMARU)
                y = pg.evaluate(MIDASHI, "#" + saki)
                if f"/{f}#" not in pg.url or not y["mieru"] or pg.evaluate("k=>{const t=document.querySelector(`[data-k=${k}]`);return t.checkVisibility()&&t.closest('.rg-naka').id}", k) != saki:
                    m.append(f"印を押した先の月 {saki} が開かないか、見えない {y}")
                # 初めは閉じている年度へ移るとき
                toji = mae["ran"][-1]
                pg.goto("file://" + os.path.abspath(os.path.join(out, rg.INDEX)))
                pg.goto("file://" + os.path.abspath(os.path.join(out, f)) + "#" + toji)
                pg.evaluate(TOMARU)
                if not pg.evaluate("i=>document.querySelector('#'+i+'>details').open", toji) or not pg.evaluate(MIDASHI, "#" + toji)["mieru"]:
                    m.append(f"閉じた年度の欄 {toji} が開かない")
                m += pg.mondai
                pg.close()
                pg = b.hiraku(os.path.join(out, f), w, h, js=False)
                if pg.locator(".rg-narabi button:visible").count():
                    m.append("スクリプトが動かないとき、並びの切り替えが見える")
                pg.close()
                ng += [f"{f} 幅{w}：{x}" for x in m]
        for f in (rg.INDEX, rg.SAGASU):
            pg = b.hiraku(os.path.join(out, f), 390)
            ng += [f"{f}：押せる所の高さ {x}" for x in pg.evaluate(OSERU_SHIRUSHI)]
            pg.close()
    return ng


RE_ID = re.compile(r"(?<![0-9A-Za-z])(?:[mdskjtr]\d{4,6}|(?:iq|sp|sq|doc|pt):\S*|[a-z]+_[a-z]+)(?![0-9A-Za-z])")          # 表の ID と列の名前


def thema_mondai(K, D, i, h, y, kazu):
    """テーマのページ1つが、テーマのまとめの表のとおりか。h はページの HTML、y はその Yomu。kazu（辞書）に、出した数と、出していない行の数を入れる。→ 問題の並び"""
    import inputs
    T = {k: rh.read_tsv(f) for k, f in (("th", rth.TH), ("sh", rth.SH), ("mi", rth.MI), ("ko", rth.KO), ("ts", rth.TS), ("to", rth.TO), ("de", rth.DE), ("dt", rth.DT), ("ze", rth.ZE))}
    T = {k: [x for x in v if x.get("ronten", i) == i or k == "ko"] for k, v in T.items()}
    hi = {("iq:" + x["from"], x["n"]): x["date"] for x in inputs.read_tsv(D.inp.read_bytes(rg.HS, "data/ippan.tsv"), "ippan.tsv")}
    ts, deki, q = {x["id"]: x for x in T["ts"]}, {x["id"]: x for x in T["de"]}, lambda x: (x["shitsumon"], x["n"])
    kg, kn = (deki[T["th"][0][c]]["hi"] for c in ("kugiri", "kugiri_nendo"))
    ato = lambda x: hi[q(x)] >= kg  # noqa: E731
    gun = {(m["id"], k): [x for x in T["ko"] if x["midashi"] == m["id"] and x["ki"] == k] for m in T["mi"] for k in ("あと", "前")}
    tsui = {k: list(dict.fromkeys(t for x in v for t in x["tsui"].split(","))) for k, v in gun.items()}
    out = []

    # 出すはずの文の全部が、出すはずの数より少なくない。質問と答弁の組の数は、ちょうど同じ
    hoshii = collections.Counter(x["bun"] for x in T["ko"]) + collections.Counter(x["bun"] for x in T["ze"])
    hoshii += collections.Counter(m[c] for m in T["mi"] for c in ("name", "yoyaku", "yoyaku_mae"))
    dasu = [x for x in T["de"] if x["hi"].split(";")[0].replace("年度", "-04-01") >= kg]
    hoshii += collections.Counter(x[c] for x in dasu for c in ("name", "naiyo"))
    hoshii += collections.Counter(ts[t][c] for v in tsui.values() for t in v for c in ("ronshi", "toben"))
    toku = [x for x in T["to"] for m in x["midashi"].split(",") if m]
    hoshii += collections.Counter(x[c] for x in toku for c in ("toi_yoshi", "uketa", "yoshi"))
    hoshii += collections.Counter([D.thema[i]["setsumei"]])
    del hoshii[""]
    atta = collections.Counter(y.data)
    nai = [(s, n, atta[s]) for s, n in hoshii.items() if atta[s] < n]
    out += [f"表の文が、字のまま出ていないか、足りない（{s[:30]}。表 {n}、出したもの {a}）" for s, n, a in nai[:8]]
    kumi, hazu = h.count('<div class="rg-kumi">'), sum(map(len, tsui.values())) + len(toku)
    out += [f"質問と答弁の組 {kumi}（表 {hazu}）"] if kumi != hazu else []
    nashi = sum(not ts[t]["moto"] for v in tsui.values() for t in v)
    out += [f"答弁の要約を掲載していない行 {y.bun.count(K.B('rg-th-nashi'))}（表 {nashi}）"] if y.bun.count(K.B("rg-th-nashi")) != nashi else []
    out += ["再質問の印の数"] if y.bun.count(K.B("rg-th-sai")) != sum(ts[t]["saishitsumon"] == "あり" for v in tsui.values() for t in v) else []
    deru = {t for v in tsui.values() for t in v}
    kazu.update({"照合した文": sum(hoshii.values()), "項目": len(T["ko"]), "対（のべ）": sum(map(len, tsui.values())), "出していない対": len(ts) - len(deru), "特別職の答弁（のべ）": len(toku),
                 "出していない特別職の答弁": sum(not x["midashi"] for x in T["to"]), "出来事": len(dasu), "出していない出来事": len(T["de"]) - len(dasu), "質問項目": len(T["sh"])})

    # 時期の表：表から数え直した、質問項目の数と、行き先
    jiki = list(dict.fromkeys(x["ki"] for x in T["ze"]))
    for m in T["mi"]:
        if m["oki"] == "本体":
            c = collections.Counter(rth.nendo_no_ki(hi[k], kn) for k in {q(ts[t]) for t in tsui[m["id"], "あと"]})
            hazu = "".join(f'<td><a href=#n-{m["id"]}-k{n}>{c[k]}</a></td>' if c[k] else "<td></td>" for n, k in enumerate(jiki, 1))
            tr = re.search(f'<tr data-m="{m["id"]}"><th [^>]*>.*?</th>(.*?)</tr>', h)
            out += [f"時期の表の行が、表から数え直したものと違う（{m['id']}）"] if not tr or tr.group(1) != hazu else []
    hako = re.findall(r'<span class="v">(\d+)</span>', h)
    hazu = [len(T["sh"]), sum(map(ato, T["sh"])), sum(x["ireta"] == rth.IRETA for x in T["sh"])]
    out += [f"数の枠 {hako}（表 {hazu}）"] if hako != list(map(str, hazu)) else []

    # 論点のグループの並びと、中の項目の並び（新しい順。同じ日は表の順。種類は、背景、課題、求め、答弁の順）
    atama = {k: {x["bun"]: n for n, x in enumerate(v)} for k, v in gun.items()}
    for g in h.split('<details class="rg-naka" id="n-')[1:]:
        m, g = g[:6], g.partition('<div class="rg-owari rg-owari-ronten">')[0]
        ue = g.partition(E_(K.B("rg-th-saku", a="\0", b="").partition("\0")[0]))[0].partition(E_(K.B("rg-th-saki", a=rg.hi(deki[T["th"][0]["kugiri_mae"]]["hi"][:7]))))[0]
        k = (m, "あと") if gun[m, "あと"] else None
        if k:
            v = [html.unescape(t) for t in re.findall(r'<li>(?:<p class="rg-nendo">.*?</p>)?<p><span data-d>(.*?)</span></p>', ue)]
            hazu = [x["bun"] for s in ("背景", "課題", "求め", "答弁") for x in sorted((x for x in gun[k] if x["shu"] == s), key=lambda x: max(hi[q(ts[t])] for t in x["tsui"].split(",")), reverse=True)]
            out += [f"項目の並びが、新しい順でないか、足りない（{m}。{len(v)}、表 {len(hazu)}）"] if v != hazu else []
    for o, ran in (("本体", "s-hontai"), ("前だけ", "s-mae"), ("関連", "s-kanren")):
        a = re.findall(r'<details class="rg-naka" id="n-([^"]+)"', section(h, ran))
        hazu = [x["id"] for x in T["mi"] if x["oki"] == o]
        hazu = sorted(hazu, key=lambda m: next(([*D.bunya].index(x["bunya"]) if x["bunya"] else 99) for x in T["mi"] if x["id"] == m)) if o == "関連" else hazu
        out += [f"{ran} の論点のグループの並び"] if a != hazu else []
        out += [f"{ran}：{x}" for x in (hidari_mondai(K, section(h, ran), "rg-th-tsugi") if o == "本体" else [])]
    ichi = re.findall(r'<li><a href="#n-([^"]+)">', h.partition('class="rg-ichiran"')[2].partition("</nav>")[0])
    out += ["欄の帯の、論点のグループの一覧"] if ichi != [x["id"] for x in T["mi"] if x["oki"] == "本体"] else []

    # 出さないもの
    midashi = [re.sub(r"<[^>]+>", "", x) for x in re.findall(r"<(?:h[1-6]|th|summary|caption)\b.*?</(?:h[1-6]|th|summary|caption)>", h, re.S)]
    giin = {re.sub(r"\s", "", x["member"]) for v in D.nyu.proceedings.values() for x in v["segments"] if x.get("member")}
    out += [f"見出しか表の欄に、議員の氏名がある（{x[:30]}）" for x in midashi if "議員" in x or any(g in x for g in giin)][:4]
    out += [f"画面の文に「見出し」がある（{x[:30]}）" for x in y.bun if "見出し" in x][:4]
    out += [f"画面の字に、表の ID か列の名前がある（{m.group(0)}）" for m in RE_ID.finditer(y.zenbu)][:4]
    out += [f"出来事の注が出ている（{x['id']}）" for x in T["de"] if x["chu"] and x["chu"] in "\n".join(y.data)]
    out += ["印刷のボタンがある"] if y.insatsu else []

    # 説明の文と、初めの形、次の欄へのリンク、たたみの重なり（論点のグループの中で、1つまで）、ページを持たない論点
    a = h.partition('<div class="rg-atama">')[2].partition("<ul")[0]
    out += ["説明の文か、生成AIが書いた文の行が、決まりの形でない"] if a != f'<div><p class="ln-ibun">{rg.M(D.thema[i]["setsumei"])}</p><p class="ln-hosoku">{E_(K.B("rg-ai"))}</p></div>' else []
    if y.ran[:3] != ["s-zentai", "s-hyo", "s-hontai"] or list(y.toji.items()) != [(r, False) for r in y.ran[3:]] or "<details open" in h or re.search(r"<details[^>]* open[ >]", h):
        out.append(f"初めの形 {y.ran} {y.toji}")
    out += [f"次の欄へのリンク {y.tsugi}"] if {k: v for k, v in y.tsugi.items() if k in y.toji and v[:3] == "#s-"} != {a: f"#{z}" for a, z in zip(y.ran[3:], y.ran[4:])} else []
    f = saidai = 0
    for m in re.finditer(r"<(/?)details\b([^>]*)>", h):
        f = f - 1 if m.group(1) else 1 if "rg-naka" in m.group(2) else f + 1 if f else 0
        f, saidai = max(f, 0), max(saidai, f)
    out += [f"論点のグループの中の、たたみの重なり {saidai}"] if saidai != 2 else []
    for n in D.naka[i]:
        x = re.findall(f'(<a [^>]*>|<span[^>]*>)<span data-d>{re.escape(E_(D.name(n)))}</span>', h)
        out += [f"ページを持たない論点の名前が無いか、リンクになっている（{n}）"] if not x or any(t.startswith("<a") for t in x) else []
    return out


def E_(s):
    return html.escape(s, quote=True)


def section(h, i):
    """ページの HTML の、欄1つ。"""
    return re.search(f'<section [^>]*id="{i}".*?</section>', h, re.S).group(0)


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
    hyo = {f[:-4]: rh.read_tsv(f) for f in (*rh.COLUMNS, *rth.COLUMNS)}
    with open(TOOL_TSUKAI, encoding="utf-8") as t, open(rg.SAGASU_PATH, encoding="utf-8") as g:
        miru("ページを作るツールの中に、3節の言葉が書かれていない", kotoba_kensa(K, tool_src(), g.read())
             + [x for x in kotoba_kensa(K, t.read()) if x.startswith("ツール")], f"新しい版の行 {len(K.rg)}")
    miru("データの側の値と、画面の言葉の表が合う", data_kensa(K, hyo))
    with open(os.path.join(out, rg.KIROKU), encoding="utf-8") as f:
        kiroku = json.load(f)
    hikenai = kiroku["hikenai"]
    miru(f"名前を引けない行が {HIKENAI_MAX} を超えない", [f"{len(hikenai)}"] if len(hikenai) > HIKENAI_MAX else [],
         f"出さなかった行 {len(hikenai)}" + "".join(f"（{t} の {n} 行目 {r} {m}）" for t, n, r, m in hikenai[:10]))
    nozoku = {(re.search(r"ronten-(\w+)\.tsv", t).group(1), n) for t, n, _, _ in hikenai}
    dasanai = {("suji", n) for n, x in enumerate(hyo["taio/ronten-suji"], 1) if x["dasanai"]}          # 出さない数値（SCHEMA.md 9.10）
    nozoku |= dasanai

    D = rg.Data()
    shitsumon = {rg.shitsumon_file(k): {x["id"] for x in v} for k, v in D.shitsumon.items()}
    tema = [x["ronten"] for x in hyo["taio/ronten-thema"]]
    nai = [i for i in tema if i not in {x["id"] for x in hyo["teigi/ronten-page"]}]
    miru("テーマの論点の全部に、ページの表の行がある", nai, f"テーマ {len(tema)}")
    hyo["teigi/ronten-page"] = [x for x in hyo["teigi/ronten-page"] if x["id"] not in tema]          # このあとは、事業・制度のページだけ。テーマのページは、別に見る
    page = [x["id"] for x in hyo["teigi/ronten-page"]]
    files = {f for f in os.listdir(out) if f.endswith(".html")}
    bunya = [rg.bunya_file(chr(c)) for c in (*range(0x2460, 0x2474), *range(0x3251, 0x325f))]       # ①〜⑳、㉑〜㉞
    hoshii = {f"{i}.html" for i in page + tema} | set(bunya) | {rg.INDEX, rg.SAGASU, rg.BUHIN, rg.TSUKAI} | {f for f, _ in rg.SHIRUSHI_PAGE.values()} | set(shitsumon) | {rg.mae_file(x["mae"]) for x in hyo["teigi/ronten-mae"]}
    miru("ページを持つ論点の全部と、質問項目の全部と、34の分野の一覧と、前の ID からの案内の全部と、検索のページと、トップページと、使い方のページと、部品の一覧がある", [f"無い：{x}" for x in sorted(hoshii - files)]
         + [f"余り：{x}" for x in sorted(files - hoshii - {rg.NASHI})], f"事業・制度のページ {len(page):,}、テーマのページ {len(tema)}、質問項目のページ {len(shitsumon)}、一覧 {len(files) - len(page) - len(tema) - len(shitsumon) - len(D.mae) - 4 - len(rg.SHIRUSHI_PAGE)}、前の ID からの案内 {len(D.mae):,}、印の一覧 {len(rg.SHIRUSHI_PAGE)}")

    want, kasanari = inyo_hoshii(hyo, nozoku)
    for k, v in D.shitsumon.items():           # 質問項目のページの引用は、事業・制度のページと同じ行の引用
        want[rg.shitsumon_file(k)[:-5]] = {x["_q"]: want[x["ronten"]][x["_q"]] for x in v if x["_q"] in want[x["ronten"]]}
    want[rg.BUHIN[:-5]] = {k: v for k, v in want[rg.BUHIN_REI].items() if k in buhin_q(out)}      # 部品の一覧の引用は、中身に使った事業・制度の引用
    kotoba_ng, kotoba_ok = bn.read_kotoba()
    p_ran = []
    p_giin, p_tatami, p_onaji, onaji, n_onaji = [], [], [], onaji_hoshii(hyo, D), 0
    p_inyo, p_gyo, p_bun, p_naka, p_waku, p_link, p_suji, p_gian, p_toi = [], [], [], [], [], [], [], [], []
    n_suji, n_gian = 0, collections.Counter()
    p_nokori, n_nokori, p_tsukai = [], 0, ["ページを読めない"]
    p_ronten, n_ronten = [], 0
    p_hidari, n_hidari, p_maru, n_maru = [], 0, [], 0
    shu = {x["id"]: x["shu"] for x in hyo["taio/ronten-keika"]}
    suji_naka = {f"suji:{n}": x["naka"] for n, x in enumerate(hyo["taio/ronten-suji"], 1)}
    n_inyo, data_ng, data_page = 0, collections.Counter(), set()
    n_gyo = {t: collections.Counter(x["ronten"] for n, x in enumerate(hyo[f"taio/ronten-{t}"], 1)
                                    if (t, n) not in nozoku and f"{t}:{n}" not in kasanari) for t in rg.Data.HYO}
    keika_id = collections.defaultdict(list)
    for n, x in enumerate(hyo["taio/ronten-keika"], 1):
        if ("keika", n) not in nozoku:
            keika_id[x["ronten"]].append(x["id"])
    mihon = K.B("rg-mihon")
    ids, link = {}, {}
    p_erabu, p_kami, n_kami, ichi_dai = [], [], 0, {f: K.B(d) for f, d in rg.SHIRUSHI_PAGE.values()} | {rg.mae_file(i): D.name(i) for i in D.mae}
    p_thema, n_thema = [], collections.OrderedDict()
    p_insatsu, insatsu = [], hoshii - {rg.INDEX, rg.SAGASU, rg.BUHIN} - {f"{i}.html" for i in tema} | (files & {rg.NASHI})        # 印刷のボタンを置くページ（テーマのページは、紙の形が決まるまで置かない）
    for f in sorted(files):
        with open(os.path.join(out, f), encoding="utf-8") as fh:
            h = fh.read()
            try:
                y = Yomu(h)
            except ValueError as e:
                p_waku.append(f"{f}：{e}")
                continue
        i = f[:-5]
        w = want.get(i, {})
        n_inyo += len(w)
        p_inyo += [f"{f} {k}：{'出ていない' if k not in y.q else '字が違う'}" for k in w if y.q.get(k) not in w[k]]
        p_inyo += [f"{f} {k}：表に無い引用" for k in y.q if k not in w]
        ids[f], link[f] = set(y.ids), [h for h in y.href if not h.startswith("https://")]
        if y.insatsu != (f in insatsu) or (f in y.zenbu.split("\n")) != (f in insatsu):
            p_insatsu.append(f"{f}：印刷のボタン {y.insatsu} か、ファイルの名前")
        if f in insatsu:
            p_erabu += [f"{f}：{x}" for x in erabu_mondai(y, K, i in kiroku["page"], D.name(i) if i in kiroku["page"] else ichi_dai.get(f, ""))]
        p_maru += [f"{f}：{x}" for x in maru_mondai(h)]
        n_maru += h.count('<summary class="rg-maru">')
        p_giin += [f"{f}：{m.group(0)!r}" for m in RE_GIIN_KAZU.finditer(y.zenbu)]
        p_tatami += [f"{f}：論点1つの中の「残りを表示」 {n}" for n in y.mae if n > 1 and i not in tema]          # テーマのページは、要旨の種類ごとに置く
        p_thema += [f"{f}：{x}" for x in thema_mondai(K, D, i, h, y, n_thema)] if i in tema else []
        if f == rg.TSUKAI:
            p_tsukai = tsukai_kensa(out, y, D, hyo)
        if i in kiroku["page"]:
            p_nokori += [f"{f}：{x}" for x in nokori_mondai(y, K, shu, suji_naka)]
            n_nokori += sum(x["ran"] in ("s-keika", "s-suji") for x in y.nokori)
            p_ran += [f"{f}：{x}" for x in ran_mondai(y, bool(D.keika[i]))]
            p_ronten += [f"{f}：{x}" for x in ichiran_mondai(h, y, D.naka.get(i, []))]
            n_ronten += bool(D.naka.get(i))
            p_hidari += [f"{f}：{x}" for x in hidari_mondai(K, h)]
            n_hidari += 'class="rg-hidari"' in h
            p_kami += [f"{f}：{x}" for x in kami_mondai(y, D, i, w, kasanari, onaji.get(i, []))]
            n_kami += sum(bool(x["k"]) for x in y.kami)
            o, atta = onaji.get(i, []), [x for x in y.onaji_ji.split("\n") if re.fullmatch(r"(?:令和|平成)\S+日", x)]
            n_onaji += bool(o)
            if y.onaji != [f"{j}.html" for j, _ in o] or atta != [rg.hi(d) for _, d in o] or ("s-onaji" in ids[f]) != bool(o):
                p_onaji.append(f"{f}：表から数えたもの {len(o)}、出したもの {len(y.onaji)}")
            if "議員" in y.onaji_ji and not any("議員" in D.name(j) for j, _ in o):
                p_onaji.append(f"{f}：欄に、議員の字がある")
            kz = kiroku["page"][i]
            p_gyo += [f"{f} {t}：表の行 {n_gyo[t][i]}、出した行 {kz.get(t, 0)}" for t in rg.Data.HYO if n_gyo[t][i] != kz.get(t, 0)]
            p_gyo += [f"{f}：経過の行 {k} が無い" for k in keika_id.get(i, []) if k not in ids[f]]
            n_suji += len(y.gyo)
            p_suji += [f"{f}：表の行 {len(D.suji[i])}、出した行 {len(y.gyo)}"] if sorted(y.gyo) != sorted(x["_q"] for x in D.suji[i]) else []
            for x in D.keika[i]:
                if x["toi"].startswith("sq:"):
                    n, m = len(D.seg[x["toi"][3:]]["bills"]) if x["toi"][3:] in D.seg else 0, y.gian.get(x["id"], 0)
                    n_gian[min(n, 2)] += 1
                    p_gian += [f"{f} {x['id']}：対象の議案 {n}、出した議案 {m}"] if m != (n if n > 1 else 0) else []
                if x["toi"].startswith("iq:") and y.gyo_link.get(x["id"]) != [rg.shitsumon_file(D.shitsumon_no(x))]:
                    p_toi.append(f"{f} {x['id']}：質問項目のページへのリンクが無い")
        elif f in shitsumon:
            p_toi += [f"{f}：行 {k} が無い" for k in sorted(shitsumon[f] - ids[f])]
        t = "\n".join(y.bun)
        p_bun += [f"{f}「{a}」：…{b}…" for a, b in tsukawanai(t, kotoba_ng, kotoba_ok)]
        zen = t + "\n" + "\n".join(y.data)
        p_naka += [f"{f}「{a}」" for a in ("中の論点", "ページの論点") if a in zen]
        d = tsukawanai("\n".join(y.data), kotoba_ng, kotoba_ok)
        data_ng.update(a for a, _ in d)
        data_page |= {f} if d else set()
        p_waku += [f"{f}：左のメニューがある"] if 'class="ln-side' in h else []
        if y.robots != 1:
            p_waku.append(f"{f}：検索エンジンの設定が1つでない")
        if y.mihon != mihon:
            p_waku.append(f"{f}：上の帯の下の1行が無い")
        p_waku += [f"{f}：読み込むもの {x}" for x in y.yomikomi if x not in (rg.CSS_NAME, rg.JS_NAME) and (f, x) != (rg.SAGASU, rg.SAGASU_JS)
                   and not (f == rg.TSUKAI and re.fullmatch(r"tsukai/[a-z0-9-]+\.png", x))]
        p_waku += [f"{f}：id が重なっている {k}" for k, n in collections.Counter(y.ids).items() if n > 1]
    for f, hs in link.items():
        for h in set(hs):
            a, _, z = h.partition("#")
            z = "" if (a or f) == rg.SAGASU and z.startswith("q=") else z          # 検索のページの言葉
            if f == rg.TSUKAI and os.path.isfile(os.path.join(out, a)) and a.endswith(".png"):
                continue
            if (a or f) not in ids or (z and z not in ids[a or f]):
                p_link.append(f"{f} → {h}")
    miru("引用の字が、表の引用の字と1字も違わない（全部のページ）", p_inyo, f"照合した引用 {n_inyo:,}、違い {len(p_inyo)}")
    miru("表の行が、欄ごとに全部出ている", p_gyo, f"同じ中身なので1つにした計画の記述 {len(kasanari)}")
    miru("数値の行が、表の行の数と合う", p_suji, f"数値の行 {len(hyo['taio/ronten-suji']):,}、出した行 {n_suji:,}、名前を引けないので出さなかった行 "
         f"{sum(t == 'suji' for t, _ in nozoku - dasanai)}、表で出さないとした行 {len(dasanai)}")
    p_gian += [] if {int(k): v for k, v in kiroku["gian"].items() if int(k) < 2} == {k: v for k, v in n_gian.items() if k < 2} else ["作った記録の数と違う"]
    miru("議案への質疑の行に、対象の議案の全部が出ている", p_gian,
         f"議案の名前を出した行 {n_gian[1] + n_gian[2]:,}（議案1つ {n_gian[1]:,}、2つ以上 {n_gian[2]:,}）、入力に議案が無いので出さなかった行 {n_gian[0]}")
    miru("質問項目のページに行が全部あり、事業・制度のページの行からリンクがある", p_toi, f"一般質問の行 {sum(map(len, shitsumon.values())):,}")
    miru("画面の文に、2節の「使わない」言葉が無い", p_bun)
    miru("「中の論点」「ページの論点」の字が無い", p_naka)
    print(f"数（止めない）：表と入力から出した字の中の、2節の「使わない」言葉　ページ {len(data_page)}、"
          + "、".join(f"{a} {n}" for a, n in data_ng.most_common(8)))
    miru("ページの枠（検索エンジンの設定、上の帯の下の1行、読み込むもの、id）", p_waku)
    miru("リンクの先がある", p_link)
    p_ichi, p_shirushi, n_shirushi = [], [], 0
    for f, _ in rg.SHIRUSHI_PAGE.values():
        with open(os.path.join(out, f), encoding="utf-8") as fh:
            p_ichi += [f"{f}：{x}" for x in shirushi_kensa(K, hyo, D, f, fh.read(), ids)]
        p_ichi += [f"{a}：{f} へのリンクが無い" for a in (rg.INDEX, rg.SAGASU) if f not in link.get(a, [])]
    for i in page:
        with open(os.path.join(out, f"{i}.html"), encoding="utf-8") as fh:
            x, n = shirushi_link(K, D, i, fh.read(), ids)
        p_shirushi, n_shirushi = p_shirushi + x, n_shirushi + n
    miru("印の一覧の行が、表の印の付いた行と同じで、日、種類、名前、要約、年度、月、並びが表のとおり。月の行の数の合計が年度の行の数と同じ。要約のほかに発言者の氏名が無く、行のリンクの先がある", p_ichi,
         "、".join(f"{f} {x['gyo']:,}" for f, x in kiroku["ichiran"].items()))
    miru("事業・制度のページの経過の行の印が、表の印と同じで、印の一覧のその月へ移れる", p_shirushi, f"印のリンクのある行 {n_shirushi:,}")
    x, n = mae_kensa(K, hyo, out, link)
    miru("前の ID からの案内のページが、表の前の ID と1つずつ合い、名前、文、移った先の全部、新しい版に無い理由が、表のとおりで、ほかのページからのリンクが無い", x,
         f"ページ {len(D.mae):,}、移った先のリンク {n:,}")
    miru("部品の一覧へのリンクが、どのページにも無い", [f for f in link if any(h.partition("#")[0] == rg.BUHIN for h in link[f])])
    miru("論点1つの中の「残りを表示」が、1つまで", p_tatami)
    miru("経過と数値の「残りを表示」の、種類と数が、たたみの中の行と合う", p_nokori, f"見た所 {n_nokori:,}")
    miru("「使い方」のページに、文の表の全部の行と画像があり、「」の字が、画面の言葉の表にある", p_tsukai)
    miru("印刷のボタンと、印刷に出すファイルの名前が、対象のページの全部にあり、ほかのページに無い", p_insatsu, f"対象のページ {len(insatsu)}")
    miru("印刷する欄を選ぶ画面が、事業・制度のページだけにあり、チェックの行が紙の領域の欄と同じで、印刷の範囲と、各ページの上と下の欄の字が決まりのとおり", p_erabu,
         f"事業・制度のページ {len(page)}")
    miru("紙の領域に、表の行が1つずつ全部あり、要約、引用、名前、数値の字が、表の字と同じで、年度ごとの表が、経過の表から数え直したものと同じ", p_kami, f"紙の行 {n_kami:,}")
    miru("使い方へのリンクが、上の帯にある（使い方のページを除く）", [f for f in link if f != rg.TSUKAI and rg.TSUKAI not in link[f]])
    miru("初めに開いている欄が、説明と経過だけで、開いた欄の終わりに次の欄へのリンクがあり、欄の中のたたみの重なりが2つまで", p_ran,
         f"経過の行が無いページ {sum(not D.keika[i] for i in page)}")
    miru("欄の帯の「論点の一覧」が、論点のあるページの全部にあり、経過の欄の論点と、並びも同じ", p_ronten, f"論点のあるページ {n_ronten}")
    miru("左の一覧が、論点の行が2つ以上のページの全部にあり、名前、数、日、並びが論点の行と同じで、論点の終わりの「次の論点」と、「すべて開く」の場所が決まりのとおり", p_hidari, f"左の一覧のあるページ {n_hidari}")
    miru("「…を表示」のたたみが、どれも丸い操作の形で、開いたあとの字が「…を閉じる」", p_maru, f"たたみ {n_maru:,}")
    miru("同じ質問項目で取り上げられた事業・制度が、経過の表から数え直したものと、並びも日も同じ", p_onaji, f"欄のあるページ {n_onaji}")
    top = {h.partition("#")[0] for h in link.get(rg.INDEX, [])}
    p_thema += [f"トップページから移れない：{i}" for i in tema if f"{i}.html" not in top]
    p_thema += [f"{f}：事業・制度のページなどに、テーマのページへのリンクがある" for f in link if f not in (rg.INDEX, *(f"{i}.html" for i in tema)) and any(h.partition("#")[0][:-5] in tema for h in link[f])]
    miru("テーマのページに、表の文が字のまま、出すはずの数だけあり、数、並び、初めの形、たたみ、左の一覧が決まりのとおりで、表の言葉、ID、注、議員ごとの見出しが出ていない", p_thema,
         "、".join(f"{k} {v:,}" for k, v in n_thema.items()))
    itaru = {h.partition("#")[0] for f in top if f.startswith("bunya-") for h in link.get(f, [])}
    miru("議員の名前に、数が添えられていない（全部のページ）", p_giin)
    miru("トップページから分野の一覧へ、分野の一覧から全部のページへ移れる",
         [f"トップページから移れない：{f}" for f in sorted(files) if f.startswith("bunya-") and f not in top]
         + [f"一覧から移れない：{i}" for i in page if f"{i}.html" not in itaru])
    miru("検索のデータが表の行の全部を持ち、結果から行くリンクの先がある", sagasu_kensa(out, D, ids),
         f"検索のファイルの大きさ {rg.sagasu_ookisa(out):,} バイト（上限 {rg.SAGASU_MAX:,}）")
    with open(os.path.join(out, rg.CSS_NAME), encoding="utf-8") as f:
        c = f.read()
    miru("スタイルに、外から読み込むものが無い", re.findall(r"@import[^;]*|url\((?!['\"]?data:)[^)]*\)|https?://[^\s\"')]+", c))
    miru("スタイルの、幅の切り替えの値が、決めたものだけ", kirikae_mondai(c), "・".join(map(str, sorted(KIRIKAE))) + "px")
    if any(ng.values()):
        print("ブラウザの検査は、上の検査が通ってから行う")
    else:
        pages = erabu(hyo, out)
        miru("検索のページで、決まった言葉の結果が出て、結果から行くリンクの先がある", sagasu_browser(out, K, ids), "入れた言葉 " + "、".join(f"「{q}」" for q, _ in SAGASU_REI)
             + "、同じ結果になる組 " + "、".join(f"「{x}」と「{y}」" for x, y in SAGASU_ONAJI))
        miru("検索の欄に前の ID を入力すると、案内の1件だけが出て、押すと案内のページが開き、前の ID でない字では出ない。計画の行の欄へのリンクで、その欄が開く",
             mae_browser(out, K, hyo), "幅 390・1280px")
        miru("印の一覧で、月の行の開け閉め、並びの切り替え、行と印を押した先、「戻る」が決まりのとおり", shirushi_browser(out, K), "幅 390・1280px")
        miru("ブラウザで開いて、横のはみ出し、小さい字、誤り、外への通信が無い", browser_kensa(out, pages),
             f"幅 {'・'.join(map(str, HABA))}px：" + "、".join(f"{a} {f}" for a, f in pages))
        miru("押せる所の高さ、欄の帯、論点の一覧、ページの上へ、スクリプトが動かないときの形、文章の折り返しと1行の長さ、印刷の形", utsuri_kensa(out, pages), "幅 390・1280px。論点の一覧は幅 767・768・1023・1280・1920px、1行の長さは幅 1920px")
        miru("「使い方」のページの番号の印が、画像の中にあり、重ならない。画像が全部読め、PC とスマホの画像の並びと、たたみが決まりのとおり", tsukai_browser(out))
        miru("論点を選ぶと左に一覧、右に中身が出て、ほかが閉じ、「戻る」「すべて開く」「すべて閉じる」「この中の並び」が決まりのとおりに動き、全部の操作がキーボードで使え、要約と引用の並びが幅のとおり",
             katachi_kensa(out, pages, K), "幅 390・800・1023・1024・1247・1248・1280・1600・1920px")          # テーマのページを含む
        nashi = next(i for i in page if not D.keika[i])
        miru("印刷の形に、事業・制度のページでは紙の領域の選んだ欄だけが出て、印の一覧では画面で開いている月の行だけが出て、ほかのページではたたみの全部が開いて出て、画面だけの部品が出ず、紙の幅に入り、印刷のボタンと、欄を選ぶ画面が決まりのとおりに動く",
             insatsu_kensa(out, [x for x in pages if x[1] in insatsu] + [("経過の行が無いページ", f"{nashi}.html")], K))
        miru("リンクで移ると閉じた欄が開いて見出しが見え、「戻る」でもとの位置へ戻り、閉じるボタン、画面に残る論点の名前、丸いボタン、動きを減らす設定、印刷の形が決まりのとおり",
             idou_kensa(out, [*pages, ("経過の行が無いページ", f"{nashi}.html"), ("部品の一覧の材料のページ", f"{rg.BUHIN_REI}.html")], K),
             f"幅 390・1280px。丸いボタンは幅 {'・'.join(map(str, UE_HABA))}px")
    bad = [k for k, v in ng.items() if v]
    print(f"新しい版の論点ノートの画面の検査 {len(ng)} のうち、止まったもの {len(bad)}" if bad
          else f"新しい版の論点ノートの画面の検査 {len(ng)} は全部通った（ページ {len(files)}、引用 {n_inyo:,}、違い 0）")
    return 1 if bad else 0
