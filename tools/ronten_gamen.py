"""新しい版の論点ノートの画面（docs/design.md 4節の「新しい版の論点ノートの画面」。2026-12-30）を作る：事業・制度のページ
（ページを持つ論点1つに1ページ）、質問項目のページ（一般質問の質問項目1つに1ページ）、分野の一覧（総合計画の分野1つに1ページと、
置く先の無いものの一覧）、印の一覧（新型コロナと物価高騰の、経過の行の一覧。2ページ）、前の ID からの案内のページ（旧版の論点の ID 1つに1ページ）、検索のページ、トップページ、部品の一覧（buhin.html。どのページからもリンクしない）、「使い方」のページ（tools/ronten_gamen_tsukai.py）、
テーマのページ（テーマの論点1つに1ページ。tools/ronten_gamen_thema.py。2027-01-02）。
生成物は build/gamen-ronten/ に作り、コミットしない。公開する画面（build/gamen/）には何も置かない。

  python3 -B tools/ronten_gamen.py              全部を作る
  python3 -B tools/ronten_gamen.py --kensa      作ったものを検査する（tools/ronten_gamen_kensa.py。tools/kensa.py に入っている）
  python3 -B tools/ronten_gamen.py --gazo DIR --pages r00009,bunya-25
                                                作ったページの画像を DIR に撮る（幅 1280px と 390px）

材料は、新しい版の12の表（SCHEMA.md §9）、inputs-ronten.lock.json の版の入力、旧版の表のうち、論点の名前と位置づけ（teigi/jiko.tsv、
taio/ichi.tsv）、資料の日付（teigi/bunsho.tsv）、施策検証の欄の名前（teigi/kensho-ran.tsv）だけ。画面の言葉は docs/design.md 3節の
表から読み、ここに書かない。検索は、ブラウザの中のスクリプト（tools/ronten_gamen_sagasu.js）が、別のファイル（sagasu-data.js）を読んで
行う。発言者、会議、資料の名前を引けない行は、出さずに数え、作った記録（sakusei.json）に書く。
"""
import argparse
import base64
import collections
import gzip
import json
import os
import re
import shutil
import sys
import time
import unicodedata
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_suji as bs  # noqa: E402
import gamen  # noqa: E402
import inputs  # noqa: E402
import jiko  # noqa: E402
import ronten_hyo as rh  # noqa: E402

REPO = os.path.dirname(HERE)
OUT = os.path.join(REPO, "build", "gamen-ronten")
CSS_PATH = os.path.join(HERE, "ronten_gamen.css")
CSS_NAME, JS_NAME, KIROKU = "ronten-gamen.css", "ronten-gamen.js", "sakusei.json"
SAGASU_PATH = os.path.join(HERE, "ronten_gamen_sagasu.js")
SAGASU, SAGASU_JS, SAGASU_DATA = gamen.SAGASU, "sagasu.js", "sagasu-data.js"      # 検索のページ、スクリプト、検索するデータ
SAGASU_MAX = 15_000_000      # 検索のページ、スクリプト、データを合わせた大きさの上限（バイト）
INDEX, NASHI, BUHIN, TSUKAI = "index.html", "bunya-nashi.html", "buhin.html", "tsukaikata.html"
HS, SP, TD = inputs.HS, inputs.SP, inputs.TD
E = gamen.E

HEAD_RG = "| ID | 画面の文 | データの側 |"     # docs/design.md 3節の、新しい版の画面の言葉の表
MISERU = 3             # 経過（論点ごと）で、初めから見せる数
MISERU_HOKA = 5        # 計画の記述で、初めから見せる数
MISERU_KOREKARA = 2    # これからの区分ごとに、初めから見せる数
MISERU_SHITEKI = 1     # 資料ごとの指摘で、初めから見せる数
MISERU_YOIN = 3        # 要因と数値で、初めから見せる論点の数
MISERU_SUJI = 3        # 数値で、論点ごとに、初めから見せる行の数
MISERU_GIAN = 3        # 議案への質疑の議案が、これより多いときは、全部をたたんで、数だけを見せる（印刷の紙では、数だけを出す）
MISERU_ICHIRAN = 20    # 分野の一覧で、基本施策ごとに、初めから見せる数
MISERU_ONAJI = 5       # 同じ質問項目で取り上げられた事業・制度で、初めから見せる数
BUHIN_REI = "r00009"   # 部品の一覧の中身に使う事業・制度
MISERU_NAKA = 6        # 分野の一覧で、これより多い論点の名前はたたむ
INYO_NAGASA = 160      # これより長い引用は、初めの部分を見せて残りをたたむ
SEIREKI_KARA = 2030    # 生成AIが書いた文の中の「2030年」以後の、年だけの書き方は、目標の年の呼び名なので、和暦に直さない
SHIRUSHI_PAGE = {"rg-shirushi-1": ("corona.html", "rg-corona"), "rg-shirushi-2": ("bukka.html", "rg-bukka")}      # 印の言葉の ID → 印の一覧のページと、題の ID
KAIGIROKU = "https://kken78.github.io/hino-council-search/#sid={}"
SHITSUMON = rh.SHITSUMON
RE_JS_KEY = re.compile(r'K\["([a-z0-9-]+)"\]')      # 検索のスクリプトが使う、画面の言葉の ID


class Tomeru(SystemExit):
    pass


def tomeru(s):
    raise Tomeru(f"止めた：{s}")


HIRAKU = ("s-setsumei", "s-keika")      # 事業・制度のページで、いつも開いている欄。ほかの欄は、初めは閉じておく
NOKOSU_GYO, RAN_JI, INYO_JI = 3, 11, 31         # 印刷で、指摘の長い引用を紙の途中で切るときに、切れ目の前と後に残す行の数と、欄の名前と引用の1行の字の数
KAMI_HAJIME = ("s-setsumei", "s-nendo", "s-keika")      # 印刷で、初めにチェックを入れておく欄（s-nendo は、紙だけにある、年度ごとの表）。1つめは外せない
YAJIRUSHI = '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M12 20V5M5 12l7-7 7 7"/></svg>'


def _shirushi(d, n=16):
    """操作の字に添える印（1辺 16px。「戻る」だけ 20px）。"""
    return f'<svg width="{n}" height="{n}" viewBox="0 0 {n} {n}" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="{d}"/></svg>'


BATSU, AKERU_E, SHIMERU_E = _shirushi("M3 3l10 10M13 3L3 13"), _shirushi("M3 3l5 4 5-4M3 9l5 4 5-4"), _shirushi("M3 7l5-4 5 4M3 13l5-4 5 4")
MODORU_E = _shirushi("M17 10H4M10 4l-6 6 6 6", 20)
# 「…を表示」の文の ID → 開いたあとの「…を閉じる」の文の ID（小さな丸い操作。Buhin.maru）
TOJI_JI = {"rg-nokori": "rg-nokori-toji", "rg-nokori-shu": "rg-nokori-shu-toji", "rg-nokori-suji": "rg-nokori-suji-toji", "rg-nokori-suji-hoka": "rg-nokori-suji-hoka-toji",
           "rg-moto-n": "rg-moto-n-toji", "rg-inyo-miru": "rg-inyo-miru-toji", "rg-inyo-tsuzuki": "rg-inyo-tsuzuki-toji", "rg-naka-ichiran": "rg-naka-ichiran-toji", "rg-pc-gazo": "rg-pc-gazo-toji",
           "rg-th-youyaku": "rg-th-youyaku-toji", "rg-th-hirake": "rg-th-hirake-toji", "rg-th-dekigoto-e": "rg-th-dekigoto-e-toji"}


# ---- 言葉（docs/design.md 3節） ----

def read_rg(path=bs.DESIGN_PATH):
    """docs/design.md 3節の、新しい版の画面の言葉の表 → (ID → 文, データの側の名前 → {値: ID}（表の行の順）)。"""
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()
    s = next((i for i, x in enumerate(lines) if x.startswith(bs.SETSU3)), len(lines))
    e = next((j for j in range(s + 1, len(lines)) if lines[j].startswith("## ")), len(lines))
    bun, data = {}, {}
    for k, (t, d) in bs._table(lines[s:e], HEAD_RG, 3, path).items():
        if not k.startswith("rg-"):
            tomeru(f"新しい版の画面の言葉の ID が rg- で始まらない（{k}）")
        bun[k] = t
        m = re.fullmatch(r"([^「」]+)「([^「」]*)」", d)
        if m:
            data.setdefault(m.group(1), {})[m.group(2)] = k
        elif d != "－":
            tomeru(f"新しい版の画面の言葉の表の、データの側の形が違う（{k}：{d}）")
    return bun, data


class Kotoba:
    """画面の言葉。B は文を ID で引く（rg- は新しい版の表、ほかは旧版の定型文の表）。T は、データの側と画面の言葉の表の行を引く。
    D は、データの値から、新しい版の表の文を引く。どれも HTML にする前の字。"""

    def __init__(self, path=bs.DESIGN_PATH):
        self.design = bs.read_design(path)
        self.rg, self.data = read_rg(path)

    def ji(self, key):
        """文の字のまま（検索のスクリプトの側で、{…} に字を入れる文）。"""
        t = (self.rg if key.startswith("rg-") else self.design.h2).get(key)
        if t is None:
            tomeru(f"docs/design.md 3節の表に無い ID：{key}")
        return t

    def B(self, key, **kw):
        return self.ji(key).format(**kw)

    bun = B      # 旧版の画面の部品（gamen.kensaku_form と gamen.rei）が使う名前

    def T(self, key):
        if key not in self.design.h1:
            tomeru(f"docs/design.md 3節の表に無い行：{key}")
        return self.design.h1[key][0]

    def D(self, na, v):
        k = self.data[na].get(v)
        if k is None:
            tomeru(f"docs/design.md 3節の表に、データの側の行が無い（{na}「{v}」）")
        return self.rg[k]

    def gyo(self, key):
        """「項目｜内容」の文 → (項目の HTML, 内容の HTML)。"""
        a, sep, z = self.B(key).partition("｜")
        if not sep:
            tomeru(f"{key} が「項目｜内容」の形でない")
        return E(a), E(z)


# ---- 読む ----

def norm(s):
    return rh.norm(s)


def group(rows, k):
    out = collections.defaultdict(list)
    for x in rows:
        out[x[k]].append(x)
    return out


class Data:
    """表と入力。表の行には、表の名前と行の番号の字（data-q と、行を1つに決めるのに使う）を _q に持たせる。"""

    HYO = ("keika", "yoin", "korekara", "yosan", "kisai", "suji", "shiteki")

    def __init__(self, nyu=None):
        self.K = Kotoba()
        self.nyu = nyu or rh.Nyuryoku()
        self.inp, self.sid, self.gian = self.nyu.inp, self.nyu.idx, self.nyu.gian

        def tsv(repo, p):
            return inputs.read_tsv(self.inp.read_bytes(repo, p), f"{repo} {p}")
        r = lambda n: rh.read_tsv(f"{n}.tsv")  # noqa: E731
        self.jiko = {x["id"]: x for x in r("teigi/jiko")}
        self.ronten = {x["id"]: x for x in r("teigi/ronten")}
        page, tema = r("teigi/ronten-page"), {x["ronten"] for x in r("taio/ronten-thema")}
        self.page = {x["id"]: x for x in page if x["id"] not in tema}          # 事業・制度のページ
        self.thema = {x["id"]: x for x in page if x["id"] in tema}             # テーマのページ（tools/ronten_gamen_thema.py）
        self.naka = {k: [x["naka"] for x in v] for k, v in group(r("teigi/ronten-naka"), "ue").items()}
        # 前の論点の ID → 移った先の行。同じ対で、読みの状態（yomi）だけが違う行は、1つにする
        self.mae = {k: list({x["saki"]: x for x in reversed(v)}.values())[::-1] for k, v in group(r("teigi/ronten-mae"), "mae").items()}
        self.ichi = group(r("taio/ronten-ichi"), "jiko")
        self.ichi_mae = group(r("taio/ichi"), "jiko")
        self.bunsho = {x["bunsho"]: x for x in r("teigi/bunsho")}
        self.ran = {x["ran"]: x for x in r("teigi/kensho-ran")}
        self.seg = {}
        for v in self.nyu.proceedings.values():
            for s in v["segments"]:
                if s.get("from") and s["kind"] in ("ippan", "shitsugi", "report"):
                    self.seg.setdefault(s["from"], s)
        self.doc = {x["id"]: x for x in tsv(TD, "data/sources.tsv")}
        self.src = {(x["id"], os.path.splitext(x["file"])[0]): x for x in tsv(SP, "data/sources_index.tsv")}
        self.bun = {(x["doc"], x["ran"], x["n"], x["page"]): x for x in tsv(TD, "data/struct/senryaku-bun.tsv")}
        self.sheet = {(x["doc"], x["kihon_no"], x["no"]): x for x in tsv(TD, "data/struct/senryaku-sheet.tsv")}
        self.iken = tsv(TD, "data/struct/kessan-iken.tsv")
        self.hosei = {(x["kai"], x["key"]): x for n in ("maru", "jiko") for x in tsv(TD, f"data/struct/hosei-{n}.tsv")}
        self.kai = {x["id"]: x for x in tsv(TD, "data/struct/hosei-kai.tsv")}
        self._plan, self._fuhyo, self._shiryo, self._jigyo, self._shiteki = {}, {}, {}, {}, {}
        self._bunya()
        self.hikenai = []      # 発言者、会議、資料の名前を引けないので、出さない行：(表, 行の番号, ページ, 引けないもの)
        for t in self.HYO:
            rows = r(f"taio/ronten-{t}")
            nokosu = []
            for n, x in enumerate(rows, 1):
                x["_q"] = f"{t}:{n}"
                if t == "shiteki" and not x["ronten"]:
                    continue          # 当たるページが無い指摘（SCHEMA.md 9.11）
                if t == "suji":
                    if x["dasanai"]:
                        continue          # 出さない数値（SCHEMA.md 9.10）
                    x["inyo_shu"] = rh.inyo_shu(x["moto"].split(",")) if x["inyo"] else ""
                bad = self.hikenai_moto(t, x)
                if bad:
                    self.hikenai.append((f"taio/ronten-{t}.tsv", n, x["ronten"], bad))
                else:
                    nokosu.append(x)
            setattr(self, t, group(nokosu, "ronten"))
        self.shitsumon = collections.defaultdict(list)      # 質問項目（区切りの ID、番号）→ 経過の行
        for rows in self.keika.values():
            for x in rows:
                if x["toi"].startswith("iq:"):
                    self.shitsumon[self.shitsumon_no(x)].append(x)
        self.shitsumon = {k: self.shitsumon[k] for k in sorted(self.shitsumon)}

    def _bunya(self):
        """第6次日野町総合計画の分野、基本施策、政策の柱。"""
        self.bunya, self.hashira, self.hashira_mei = collections.OrderedDict(), {}, collections.OrderedDict()
        for t in self.plan("sogo6")["tabs"]:
            for b in t["blocks"]:
                for g in b.get("groups", []) if b.get("type") == "programs" else []:
                    if t["id"] == "mokuhyo":
                        self.bunya[g["no"]] = (g["name"], [(i["no"], i["name"]) for i in g["subgroups"][0]["items"]])
                    if t["id"] == "kousou" and g["no"].startswith("柱"):
                        self.hashira_mei[g["no"][1:]] = g["name"]
                        for sg in g["subgroups"]:
                            for i in sg["items"]:
                                self.hashira[i["no"]] = g["no"][1:]
        self.bunya_theme = {jiko.bunya_theme(no): no for no in self.bunya}
        if len(self.bunya) != 34 or set(self.bunya) != set(self.hashira):
            tomeru(f"入力 sogo6 の分野が34でないか、柱と合わない（{len(self.bunya)}、{len(self.hashira)}）")

    def plan(self, i):
        if i not in self._plan:
            p = self.nyu.plans.get(i)
            self._plan[i] = self.inp.read_json(SP, p) if p else None
        return self._plan[i]

    def fuhyo(self, i):
        if i not in self._fuhyo:
            p = f"data/fuhyo/{i}.json"
            self._fuhyo[i] = self.inp.read_json(SP, p) if p in self.inp.files(SP, "data/fuhyo/fuhyo-*.json") else None
        return self._fuhyo[i]

    def text(self, i):
        return self.inp.read_text(TD, f"data/text/{i}.txt")

    # ---- 名前を引く ----

    def name(self, i):
        x = self.ronten.get(i) or self.jiko.get(i)
        if not x:
            tomeru(f"名前を引けない（{i}）")
        return x["name"]

    def name_jotai(self, i):
        return self.ronten[i]["name_jotai"] if i in self.ronten else self.jiko[i]["jotai"]

    def hatsugen(self, m):
        """「sp:<発言>/<段落>」→ dict(sid, p, 発言, 議員か)。引けなければ None。"""
        sid, _, p = m[3:].partition("/")
        x = self.sid.get(sid)
        if not x or not x["name"] or not x["meeting"] or not x["date"]:
            return None
        return dict(sid=sid, p=p.split("-")[0], x=x, giin=bool(re.fullmatch(r"\d+番", x["role"] or "")))

    def inyo_moto(self, x, hs=None):
        """経過の行の、引用の字がある発言。"""
        hs = hs or [self.hatsugen(m) for m in x["moto"].split(",")]
        q = [norm(t) for t in re.split(r"・・・+|…+|\\n", x["inyo"]) if norm(t)]
        return next((h for h in hs if q and all(t in self.nyu.honbun(h["sid"]) for t in q)), hs[0])

    def inyo_midashi(self, x):
        """質問と答弁の行の、引用の見出しの文の ID。引用の字がある発言をした人で決める。委員会での問いは、委員長報告の字。"""
        return "rg-inyo-hokoku" if x["toi"].startswith("sp:") else "rg-inyo-toi" if self.inyo_moto(x)["giin"] else "rg-inyo-kotae"

    def kankei(self, x):
        """数値の行の、もとの資料との関係の文。発言がもとの資料に触れていないものは空。会議録をもとの場所とする行には、「この資料に書かれた数値」と出さない。"""
        t = self.K.D("もとの資料との関係", x["genten_kankei"])
        return "" if bs.RE_DASANAI.fullmatch(t) or (x["genten_kankei"] == rh.KONO_SHIRYO and x["moto"].startswith("sp:")) else t

    def shitsumon_no(self, x):
        """一般質問の経過の行 → その質問項目（区切りの ID、質問項目の番号）。行の場所より前に始まる質問項目のうち、いちばん後のもの。"""
        s = self.seg.get(x["toi"][3:])
        sid, _, p = x["moto"].split(",")[0][3:].partition("/")
        if not s or s["kind"] != "ippan" or sid.rsplit("_", 1)[0] != s["from"].rsplit("_", 1)[0]:
            tomeru(f"iq の行の区切りを引けない（{x['id']} {x['toi']}）")
        ima = (int(sid[-4:]) - int(s["from"][-4:]), int(p.split("-")[0] or 0))
        q = [y for y in s["questions"] if tuple(y["start"]) <= ima]
        if not q:
            tomeru(f"iq の行の questions を引けない（{x['id']} {x['moto']}）")
        return s["from"], q[-1]["n"]

    def shitsumon_mei(self, k):
        """質問項目の名前。入力に無ければ空。"""
        return next(y["title"] for y in self.seg[k[0]]["questions"] if y["n"] == k[1])

    def gian_narabi(self, x):
        """議案への質疑の行 → その議員の質疑の区切りの、議案の名前の並び。"""
        s = self.seg.get(x["toi"][3:])
        t = [self.gian_mei(s["from"].split("_")[0], b) for b in s.get("bills", [])] if s else []
        return [y for y in t if y]

    def shiryo(self, m):
        """資料の ID → dict(name, page, url)。引けなければ None。"""
        if m not in self._shiryo:
            self._shiryo[m] = self._shiryo_yomu(m)
        return self._shiryo[m]

    def _shiryo_yomu(self, m):
        kind, _, r = m.partition(":")
        p = r.split("/")
        name = url = None
        page = ""
        if kind == "pt" and len(p) == 3:
            pl, s = self.plan(p[0]), self.src.get((p[0], p[1]))
            name, page, url = pl and pl["meta"]["name"], p[2], s and s["url"]
        elif kind == "doc" and len(p) == 2:
            s = self.doc.get(p[0])
            name, page, url = s and s["title"], p[1], s and (s["archive_url"] or s["url"])
        elif kind == "plan":
            pl = self.plan(p[0])
            name, url = pl and pl["meta"]["name"], pl and pl["meta"].get("url")
        elif kind == "fh" and len(p) == 2:
            f = self.fuhyo(p[0])
            x = next((i for h in f["pillars"] for i in h["items"] if i["key"] == p[1]), None) if f else None
            s = next((v for (a, _), v in self.src.items() if a == p[0] and v["file"] == f["source"]["file"]), None) if f else None
            if x and s:
                name, page, url = re.sub(r"\.pdf.*$", "", s["label"]), str(x["page"]), s["url"]
        if not name or not url:
            return None
        return dict(name=name, page=page, url=f"{url}#page={page}" if page else url)

    def jigyo(self, j):
        """予算の事業の ID → dict(hyo, name, nen（並べるための年度の数）, nendo, gaku, kubun, shiryo（名前と URL の並び）, kai)。
        引けなければ None。hyo は tousho、hosei、jisshi。"""
        if j not in self._jigyo:
            self._jigyo[j] = self._jigyo_yomu(j)
        return self._jigyo[j]

    def _jigyo_yomu(self, j):
        kind, _, r = j.partition(":")
        a, _, key = r.partition("/")
        if kind == "fh":
            f, s = self.fuhyo(a), self.shiryo(j)
            if not s:
                return None
            x = next(i for h in f["pillars"] for i in h["items"] if i["key"] == key)
            y = f["fiscal_year"]["year"]
            return dict(hyo="tousho", name=x["name"], nen=y, nendo=nen(y) + "度", gaku=f'{x["amount"]:,}千円', kubun="", kai="", shiryo=s)
        if kind in ("hj", "hz"):
            x, k = self.hosei.get((a, key)), self.kai.get(a)
            s = x and self.shiryo(f'doc:{x["doc"]}/{x["page"]}')
            if not (x and k and s):
                return None
            y, ku = int(k["fiscal_year"]), self.K.data["補正予算の種類"].get(x["kind"])
            return dict(hyo="hosei", name=x["name"], nen=y, nendo=nen(y) + "度", gaku=f'{int(x["amount"]):,}{x["unit"]}',
                        kubun=self.K.rg[ku] if ku else "", kai=k["title"], shiryo=s)
        p = self.plan(a) if kind == "node" else None
        hit = []

        def aruku(o, moto=""):
            if isinstance(o, dict):
                moto = o["source"] if isinstance(o.get("source"), str) else moto
                if o.get("key") == key and "cost" in o:
                    hit.append((o, moto))
                for v in o.values():
                    aruku(v, moto)
            elif isinstance(o, list):
                for v in o:
                    aruku(v, moto)
        aruku(p)
        q = re.match(r"^(\S+) p\.(\d+)", hit[0][1]) if len(hit) == 1 else None       # 分野ごとの資料と、そのページ
        if not q or (a, q.group(1)) not in self.src:
            return None
        x, m = hit[0][0], p["meta"]
        ys = [reiwa(y) for y in x["years"]]
        t = nen(ys[0]) + "度" + (f"〜{nen(ys[-1])}度" if len(ys) > 1 else "")
        kikan = "〜".join(nen(reiwa(m["period"][y])) + "度" for y in ("start", "end"))
        return dict(hyo="jisshi", name=x["name"], nen=ys[0], nendo=t, gaku=f'{x["cost"]["amount"]:,}{x["cost"]["unit"]}', kubun="", kai="",
                    shiryo=dict(name=f'{m["name"]}（{kikan}）', page=q.group(2), url=f'{self.src[(a, q.group(1))]["url"]}#page={q.group(2)}'))

    def shiteki_yomu(self, m):
        """指摘の表の moto（SCHEMA.md 9.14 の2）→ dict(ji（引用の字）, hi, ran, page, doc, tori)。引けなければ None。"""
        if m not in self._shiteki:
            self._shiteki[m] = self._shiteki_yomu(m)
        return self._shiteki[m]

    def _shiteki_yomu(self, m):
        p = m.split("/")
        doc = self.doc.get(p[0])
        if not doc:
            return None
        if len(p) == 2:                          # 決算審査意見書：番号は、意見の表の全体の中の順
            x = self.iken[int(p[1]) - 1] if int(p[1]) <= len(self.iken) else None
            if not x or x["doc"] != p[0]:
                return None
            t = self.text(p[0])
            ji = "\n".join(t.split("\n")[int(x["line_from"]) - 1:int(x["line_to"])]).strip("\n\f")
            d = re.search(r"令\s*和\s*(\S+?)\s*年\s*(\S+?)\s*月\s*(\S+?)\s*日", t.split("\f")[1])
            if not d:
                return None
            y, mo, da = (int(unicodedata.normalize("NFKC", g)) for g in d.groups())
            return dict(ji=ji, hi=f"{y + 2018}-{mo:02d}-{da:02d}", ran=self.K.B("rg-iken"), page=x["page"], doc=p[0], tori="")
        _, sh, ran, n = p
        s = self.sheet.get((p[0], *sh.split("-")[:2]))
        x = s and self.bun.get((p[0], ran, n, s["page"]))
        k, b = self.ran.get(ran), self.bunsho.get("doc:" + p[0])
        if not (x and k and b and b["hiduke"]):
            return None
        midashi = k["midashi"].split(";")
        me = re.findall(r"「●?([^」]*)」", s["note"]) if "欄の見出しが決まりと違う" in s["note"] else []
        nm = next((y for y in me if y in midashi), midashi[0])
        t = self.text(p[0]).split("\f")
        pg = next((str(c) for c in (int(s["page"]), int(s["page"]) + 1)      # 2ページのシートは、字のあるページを示す
                   if c <= len(t) and norm(x["line"]) in norm(t[c - 1])), s["page"])
        ue = self.ran[k["kubun"]]["midashi"] + "　" if k["kubun"] in self.ran else ""
        return dict(ji=x["line"], hi=b["hiduke"], ran=ue + nm, page=pg, doc=p[0], tori=s["name"])

    def hikenai_moto(self, t, x):
        """行の、名前を引けないもの（場所の字）。全部引ければ空。"""
        if t == "shiteki":
            return "" if self.shiteki_yomu(x["moto"]) else x["moto"]
        if t == "yosan":
            return "" if self.jigyo(x["jigyo"]) else x["jigyo"]
        bas = [m for c in ("moto", "toi", "sonogo_moto") for m in re.split("[,;]", x.get(c, "")) if m and not m.startswith(("iq:", "sq:"))]
        # 質問のまとまりの ID（iq、sq）の、「:」のあとの字は、質問の最初の発言（SCHEMA.md §2）
        bas += ["sp:" + x["toi"][3:]] if x.get("toi", "")[:3] in ("iq:", "sq:") else []
        for m in bas:
            if not (self.hatsugen(m) if m.startswith("sp:") else self.shiryo(m)):
                return m
        for m in x.get("genten", "").split(","):
            if m and not (self.jigyo(m) if m.split(":")[0] in ("node", "hj", "hz") else self.shiryo(m)):
                return m
        if x.get("gian") and not self.gian_mei(*x["gian"][3:].split("/")):
            return x["gian"]
        return ""

    def gian_mei(self, kaigi, no):
        t = next((a["title"] for a in self.gian.get(kaigi, {}).get("agenda", []) if a["no"] == no), "")
        return f"{no}　{t}" if t else ""

    def hiduke(self, m):
        """資料の場所（「,」でつないだものは初めの1つ）→ 資料の日付（資料の一覧の表）。資料そのものの行を先に見て、無ければ計画の行を見る。
        分からなければ空。"""
        kind, _, r = m.split(",")[0].partition(":")
        p = r.split("/")
        for k in (f"{kind}:{'/'.join(p[:2])}" if kind == "pt" else f"{kind}:{p[0]}", "" if kind == "doc" else f"plan:{p[0]}"):
            if k in self.bunsho and self.bunsho[k]["hiduke"]:
                return self.bunsho[k]["hiduke"]
        return ""

    def oku(self, i):
        """ページの論点 → 置く先の並び（SCHEMA.md 9.7）。旧版の ID は、旧版の位置づけ（事項の表の基本施策と分野、taio/ichi.tsv）。
        同じ分野の基本施策がある分野だけの行は、除く。"""
        out = [x["oku"] for x in self.ichi.get(i, []) if x["oku"]]
        if i in self.jiko:
            x = self.jiko[i]
            out += jiko.kihon_of(x) + [y["oku"] for y in self.ichi_mae.get(i, []) if y["oku"]]
            out += [self.bunya_theme[t] for t in jiko.themes_of(x) if t in self.bunya_theme]
        out = list(dict.fromkeys(out))
        return [o for o in out if len(o) > 1 or not any(len(z) > 1 and z[0] == o for z in out)]


# ---- 年度と日付 ----

def reiwa(s):
    """「R7」「H30」→ 西暦。"""
    return int(s[1:]) + {"R": 2018, "H": 1988}[s[0]]


def nen(y, m=0, d=0):
    """西暦の年（と月、日）→ 和暦の年。改元の日より前は、前の元号。"""
    for g, k, hajime in (("令和", 2018, (2019, 5, 1)), ("平成", 1988, (1989, 1, 8)), ("昭和", 1925, (1926, 12, 25)), ("大正", 1911, (1912, 7, 30))):
        if (y, m or 12, d or 31) >= hajime:
            return f"{g}{'元' if y - k == 1 else y - k}年"
    return f"{y}年"


def hi(d, seireki=False):
    """「2023-03-09」「2023-03」「2023」→ 画面の書き方。"""
    p = [int(x) for x in d.split("-")]
    return (f"{p[0]}年" if seireki else nen(*p)) + "".join(f"{x}{t}" for x, t in zip(p[1:], "月日"))


def nendo(d):
    """日 → 年度の字。月の分からない日は、年度を決めず、年だけにする。空は空。"""
    p = [int(x) for x in d.split("-")] if d else []
    if len(p) < 2:
        return nen(p[0]) if p else ""
    return nen(p[0] if p[1] >= 4 else p[0] - 1) + "度"


def nendo_su(d):
    """日 → 年度の、西暦の数。月の分からない日は、年度を決められないので止まる。"""
    p = [int(x) for x in d.split("-")] if d else []
    if len(p) < 2:
        tomeru(f"印の付いた経過の行の、年度が決まらない（{d}）")
    return p[0] if p[1] >= 4 else p[0] - 1


RE_WAREKI_ATO = r"(?!（(?:令和|平成|昭和|[RH]\d))"       # すぐあとに和暦が添えてあるものは、直さない
RE_WAREKI_MAE = r"(?<!\d)(?<!年（)(?<!年度（)"             # 和暦のあとの括弧の中の西暦は、直さない
RE_NEN = re.compile(RE_WAREKI_MAE + r"(20\d\d)年(?!度|代|問題|世界農林業|\d+月)" + RE_WAREKI_ATO)
RE_HANI = re.compile(r"20\d\d年?(?:度)?[〜～\-－]20\d\d年")


def hi_bun(s):
    """生成AIが書いた文の中の日付を、画面の書き方にそろえる（docs/design.md 4節）。「」の中（資料の字）は変えない。"""
    def tsuki(m):
        return nen(int(m.group(1)), int(m.group(2))) + m.group(2) + "月"

    def naosu(t):
        t = re.sub(r"(?<!\d)(20\d\d-\d\d(?:-\d\d)?)(?![\d-]) ?", lambda m: hi(m.group(1)), t)
        if RE_HANI.search(t):
            return t
        t = re.sub(RE_WAREKI_MAE + r"(20\d\d)年度" + RE_WAREKI_ATO, lambda m: nen(int(m.group(1))) + "度", t)
        t = re.sub(RE_WAREKI_MAE + r"(20\d\d)年(\d+)月" + RE_WAREKI_ATO, tsuki, t)
        return RE_NEN.sub(lambda m: nen(int(m.group(1))) if int(m.group(1)) < SEIREKI_KARA else m.group(0), t)
    return "".join(x if x.startswith("「") else naosu(x) for x in re.split(r"(「[^」]*」)", s))


# ---- 部品 ----

def M(s):
    """表と入力から出す字（画面の文ではない字）。検査で、画面の文と見分けるための印を付ける。"""
    return f"<span data-d>{E(s)}</span>" if s else ""


def yo(h):
    """要約。文節の切れ目で折り返す所の印を付ける（tools/ronten_gamen.css の「文章の折り返し」）。"""
    return f'<span class="rg-yo">{h}</span>'


def modosu(s):
    """表のセルの中の「\\n」は、もとの資料の改行。"""
    return s.replace("\\n", "\n")


def ji_html(s):
    """引用の字。資料の中の改行は、字として残したまま、画面では折り返さない（空の行は改行にする）。"""
    return "".join(f"<span hidden>{x}</span>" + ("<br>" if len(x) > 1 else "") if x.startswith("\n") else E(x)
                   for x in re.split(r"(\n+)", s))


def bun_wakeru(s):
    """文に分ける。「」の中の「。」では分けない。"""
    out, now, k = [], "", 0
    for c in s:
        now += c
        k += (c == "「") - (c == "」")
        if c == "。" and k == 0:
            out.append(now)
            now = ""
    return out + ([now] if now.strip() else [])


def dl(rows, cls="rg-dl"):
    return f'<dl class="{cls}">' + "".join(f"<dt>{a}</dt><dd>{b}</dd>" for a, b in rows if b) + "</dl>"


def sec(i, midashi, naka, kazu="", sen=False, tojiru=None, sosa=""):
    """欄1つ。sen は、見出しを、濃い帯でなく、白い地に線の形にするか。tojiru は、開け閉めのできる欄で、初めに閉じておくか（None は、
    開け閉めの無い欄）。sosa は、見出しの右の端に置く操作。"""
    m = f'<h2 id="{i}-h">{midashi}</h2>' + (f'<span class="ln-hosoku">{kazu}</span>' if kazu != "" else "") + sosa
    h = f'<div class="ln-sech">{m}</div><div class="ln-secb">{naka}</div>'
    if tojiru is not None:
        h = f'<details class="rg-toji"{"" if tojiru else " open"}><summary class="ln-sech">{m}</summary><div class="ln-secb">{naka}</div></details>'
    return f'<section class="ln-sec{" rg-sen" if sen else ""}" id="{i}" aria-labelledby="{i}-h">{h}</section>'


def koumoku_menu(i, midashi, kazu="", mijikai=""):
    """欄の帯の項目1つ。mijikai は、帯の中だけで使う短い名前。"""
    return dict(i=i, midashi=midashi, kazu=kazu, mijikai=mijikai)


def shi_id(m):
    return "m-" + re.sub(r"[^0-9A-Za-z-]", "-", m)


def bunya_file(no):
    return f"bunya-{int(unicodedata.numeric(no)):02d}.html"


def mae_file(i):
    """前の論点の ID → 案内のページのファイルの名前。"""
    return f"mae-{i}.html"


def shitsumon_file(k):
    """質問項目（区切りの ID、番号）→ ページのファイルの名前。"""
    return f"iq-{k[0]}-{k[1]}.html"


class Buhin:
    """言葉を使う部品。"""

    # 論点の行の操作の文の ID：閉じる、次の論点、論点の一覧（テーマのページは、論点のグループの文にする）
    TOJI_RONTEN, TSUGI_RONTEN, ICHIRAN = "rg-toji-ronten", "rg-tsugi-ronten", "sagasu-insatsu-ichiran"

    def __init__(self, D):
        self.D, self.K = D, D.K

    def b(self, key, **kw):
        return E(self.K.B(key, **kw))

    def soto(self, url, ji):
        return (f'<a href="{E(url)}" target="_blank" rel="noopener">{ji}<span class="ln-nt" aria-hidden="true"></span>'
                f'<span class="ln-sr">{self.b("gamen-shintab")}</span></a>')

    def kaigi_link(self, h):
        return self.soto(KAIGIROKU.format(h["sid"]) + (f'&p={h["p"]}' if h["p"] else ""), self.b("rg-link"))

    def shiryo_na(self, s):
        """資料の名前とページ。HTML にする前の字。"""
        return self.K.B("rg-tokoro", name=s["name"], n=s["page"]) if s["page"] else s["name"]

    def shiryo_ji(self, s):
        return M(self.shiryo_na(s))

    def shiryo_link(self, m):
        s = self.D.shiryo(m)
        return self.soto(s["url"], self.shiryo_ji(s))

    def hito_na(self, h):
        """発言者（議員は氏名、ほかは職名と氏名）。HTML にする前の字。"""
        x = h["x"]
        return self.K.B("rg-giin", name=x["name"]) if h["giin"] else f'{x["role"]} {x["name"]}'.strip()

    def hito(self, h):
        return M(self.hito_na(h))

    def inyo(self, s, key):
        """引用。長いものは、文の切れ目で分け、残りをたたむ。"""
        def q(t):
            return f'<blockquote><span class="inyo" data-q="{E(key)}">{ji_html(t)}</span></blockquote>'
        if len(s) <= INYO_NAGASA:
            return q(s)
        kire = [m.end() for m in re.finditer("。", s) if 60 <= m.end() <= INYO_NAGASA]
        n = kire[-1] if kire else INYO_NAGASA - 40
        if len(s) - n < 30:
            return q(s)
        return q(s[:n]) + f'<details class="ln-more rg-tsuzuki">{self.maru("rg-inyo-tsuzuki")}{q(s[n:])}</details>'

    def maru(self, key, **kw):
        """たたみの見出しのうち、「…を表示」：＋の印の、小さな丸い操作。開くと、印が−に、字が「…を閉じる」になる（字は両方を HTML に入れ、スタイルで
        切り替えるので、スクリプトが動かないときも同じ）。key は、「…を表示」の文の ID。"""
        return f'<summary class="rg-maru"><span class="rg-ake">{self.b(key, **kw)}</span><span class="rg-shime">{self.b(TOJI_JI[key], **kw)}</span></summary>'

    def tatami(self, namae, naka):
        """名前のあるたたみ：薄い地の行。右の端に「開く」「閉じる」の字と山形。印刷では、名前だけを出す。"""
        return (f'<details class="ln-more rg-midasu rg-tatami"><summary>{namae}<span class="rg-hk" aria-hidden="true"><span class="rg-ake">{self.b("rg-akeru")}</span>'
                f'<span class="rg-shime">{self.b("gamen-insatsu-tojiru")}</span></span></summary>{naka}</details>')

    def zen(self):
        """「すべて開く」と「すべて閉じる」。初めは hidden で、スクリプトが、開く物が2つ以上あるときに出す。"""
        return (f'<span class="rg-zen" hidden><button type="button" class="rg-sb rg-zen-ake">{AKERU_E}{self.b("gamen-akeru")}</button>'
                f'<button type="button" class="rg-sb rg-zen-toji">{SHIMERU_E}{self.b("gamen-tojiru")}</button></span>')

    def sosa(self, zen=False, ronten=True):
        """開いた論点の名前の行の、右の端の操作の並び（初めの行と、画面に残る帯で同じ）。スクリプトが動くときだけ出すので、初めは hidden。zen は、中に、
        「すべて開く」で開く物が2つ以上あるか。"""
        return (f'<span class="rg-sosa" hidden>{self.zen() if zen else ""}<button type="button" class="rg-sb rg-shimeru" '
                f'title="{self.b(self.TOJI_RONTEN if ronten else "rg-toji-ran")}">{BATSU}{self.b("gamen-insatsu-tojiru")}</button></span>')

    def tatamu(self, items, n, kazu=None, ul="", key="rg-nokori", shu=None):
        """初めの n を見せ、残りをたたむ。kazu は、items のそれぞれに入っている数。ul は、items が li のときの、ul の class。key は、残りの数を
        書く文の ID。shu は、items のそれぞれの種類の名前（あれば、残りの中身を、種類と数で書く）。"""
        def t(xs):
            return f'<ul class="{ul}">{"".join(xs)}</ul>' if ul else "".join(xs)
        if len(items) <= n:
            return t(items)
        if shu:
            a = self.maru("rg-nokori-shu", shu="、".join(f"{x} {c}" for x, c in collections.Counter(shu[n:]).items()))
        else:
            a = self.maru(key, n=sum(kazu[n:]) if kazu else len(items) - n)
        return t(items[:n]) + (f'<details class="ln-keika-mae rg-mae">{a}'
                               f'<div class="rg-maein">{t(items[n:])}</div></details>')

    def owari(self, ronten=False, tsugi=None):
        """開いた欄か論点の終わり：閉じるボタン（中身が1画面より長いときだけ、スクリプトが見せる）と、次の欄か論点 (id, 名前の HTML) へのリンク。"""
        a = self.b(self.TSUGI_RONTEN if ronten else "rg-tsugi", name=chr(0)).replace(chr(0), tsugi[1]) if tsugi else ""
        a = f'<a href="#{tsugi[0]}">{a}</a>' if tsugi else ""
        return (f'<div class="rg-owari{" rg-owari-ronten" if ronten else ""}"><button type="button" class="rg-tojiru" hidden>{BATSU}{self.b(self.TOJI_RONTEN if ronten else "rg-toji-ran")}'
                f'</button>{a}</div>')

    def hari(self, namae, ronten=True, zen=False, i="", narabi=()):
        """画面に残る、開いた論点の名前の帯。論点の見出しが画面の上に隠れている間だけ、スクリプトが見せる。幅の広い画面では、名前の字、「この中の並び」、
        操作の並び。幅の狭い画面では、名前の全体が閉じるボタンで、その横に「並び」。ronten は、論点の行か（印の一覧の月の行でないか）。narabi は、中の
        見出しの (id, 名前, 深さ) の並び（2つ以上あるときだけ、「この中の並び」を置く）、i は、その並びの id。HTML の中では、中身のあと、終わりのリンクの前に
        置く（帯は、進んだときだけ見えるので、中身より前に置くと、Tab で移れないことがあるため）。"""
        b = ""
        if narabi:
            li = "".join(f'<li{" class=rg-fukai" if f else ""}><a href="#{a}">{E(t)}</a></li>' for a, t, f in narabi)
            b = (f'<button type="button" class="rg-sb rg-konaka" aria-expanded="false" aria-controls="{i}"><span class="rg-hiroi-ji">{self.b("rg-konaka")}</span>'
                 f'<span class="rg-semai-ji">{self.b("gamen-ab-h-narabi")}</span></button><div class="rg-naka-narabi" id="{i}" hidden><ul>{li}</ul></div>')
        return (f'<div class="rg-hariw"><div class="rg-hb"><button type="button" class="rg-hari" aria-expanded="true" title="{self.b(self.TOJI_RONTEN if ronten else "rg-toji-ran")}">'
                f'<span>{namae}</span></button><span class="rg-hna">{namae}</span>{b}{self.sosa(zen, ronten)}</div></div>')

    def hidari(self, gyo):
        """論点が並ぶ欄の、左の一覧。gyo は、論点の行の (行き先の id, 名前の HTML, 数と日の HTML) の並び。幅の広い画面で、論点を1つ選んでいる間だけ、
        スクリプトの付ける印で出す。"""
        return (f'<nav class="rg-hidari" aria-label="{self.b(self.ICHIRAN)}"><ul>'
                + "".join(f'<li><a href="#{a}"><span class="rg-hn">{na}</span><span class="ln-hosoku">{kz}</span></a></li>' for a, na, kz in gyo) + "</ul></nav>")

    def saishin(self, d, sr=False):
        """最も新しい日。sr は、日だけを見せ、ほかの字を読み上げだけに出すか。"""
        if not sr:
            return self.b("rg-saishin", hi=hi(d))
        a, z = self.K.B("rg-saishin", hi="\0").split("\0")
        return "".join(f'<span class="ln-sr">{E(t)}</span>' if k else E(t) for t, k in ((a, 1), (hi(d), 0), (z, 1)) if t)

    def kazoe(self, rows):
        """議会での質問の数：一般質問は質問項目ごと、議案への質疑は議員ごとの区切りごと、委員会での問いは1つずつ。
        足した数は出さない。→ [(名前の HTML, 数)]（0 は除く）"""
        q = [x for x in rows if x["shu"] in SHITSUMON]
        n = {"iq:": {self.D.shitsumon_no(x) for x in q if x["toi"].startswith("iq:")}, "sq:": {x["toi"] for x in q if x["toi"].startswith("sq:")}}
        iin = [x for x in q if x["toi"].startswith("sp:")]
        if len(q) != len(iin) + sum(x["toi"].startswith(("iq:", "sq:")) for x in q):
            tomeru("shu が質問の行に、toi の形が違うものがある")
        return [(k, v) for k, v in ((self.b("mcp-issue-ippan"), len(n["iq:"])), (self.b("mcp-issue-shitsugi"), len(n["sq:"])),
                                    (self.b("rg-iinkai"), len(iin))) if v]

    def kazu_gyo(self, rows, n_naka=0):
        """質問の数、論点の数、最も新しい日の行。"""
        out = [f"{a} {n}" for a, n in self.kazoe(rows)] + ([f'{self.b("rg-ronten")} {n_naka}'] if n_naka else [])
        d = max((x["hi"] for x in rows), default="")
        return "　".join(out + ([self.saishin(d)] if d else []))

    def crumb(self, oku="", naka=False):
        """パンくずの項目の並び。naka は、分野の一覧のページの中か（分野をリンクにしない）。"""
        li = [f'<li><a href="{INDEX}">{self.b("gamen-app")}</a></li>']
        if oku:
            no = oku[0]
            nm, sh = self.D.bunya[no]
            tag, href = ("span", "") if naka else ("a", f' href="{bunya_file(no)}"')
            li.append(f'<li><{tag}{href} class="pm p{self.D.hashira[no]}"><span class="no">{no}</span>{M(nm)}</{tag}></li>')
            li += [f'<li><a href="{bunya_file(no)}#{kihon_id(a)}">{M(a + n)}</a></li>' for a, n in sh if no + a == oku]
        return li

    def crumb_html(self, li):
        return f'<nav class="ln-crumb" aria-label="{self.b("gamen-crumb-aria")}"><ol>{"".join(li)}</ol></nav>'

    def shitsumon_ji(self, k):
        """質問項目の名前。入力に無いものは、日と議員の名前。HTML にする前の字。"""
        s = self.D.seg[k[0]]
        return self.D.shitsumon_mei(k) or f'{hi(s["date"])}　{self.K.B("rg-giin", name=self.D.sid[s["from"]]["name"])}'

    def obi(self, menu, naka=()):
        """欄の帯：欄の名前と数を横に並べる。短い名前にしたものは、読み上げに、もとの名前を出す。naka は、論点の (行き先の id, 名前の HTML) の並びで、
        あれば、帯の右の端に、並びを開くボタンを置く（スクリプトが動くときだけ出すので、初めは hidden。幅の狭い画面では、スタイルで出さない）。"""
        def t(x):
            m = x["mijikai"]
            return (f'<span aria-hidden="true">{m}</span><span class="ln-sr">{x["midashi"]}</span>' if m else x["midashi"]) + (
                f'<span class="ln-hosoku">{x["kazu"]}</span>' if x["kazu"] != "" else "")
        h = "".join(f'<li><a href="#{a}">{na}</a></li>' for a, na in naka)
        if h:
            h = (f'<button type="button" class="rg-ichiran-btn" aria-expanded="false" aria-controls="ronten-ichiran" hidden>{self.b(self.ICHIRAN)}</button>'
                 f'<div class="rg-ichiran" id="ronten-ichiran" hidden><ul>{h}</ul></div>')
        return (f'<nav class="rg-obi" aria-label="{self.b("gamen-mokuji-aria")}"><ul>'
                + "".join(f'<li><a href="#{x["i"]}" data-spy="1">{t(x)}</a></li>' for x in menu) + f"</ul>{h}</nav>")

    def sakusei_hi(self):
        """作った日の行（gamen-insatsu-hi）→ (項目の字, 和暦の日)。HTML にする前の字。"""
        d = hi("-".join(f"{int(x):02}" for x in re.findall(r"\d+", gamen.han()["hi"])))
        a, _, z = self.K.B("gamen-insatsu-hi", hi=d).partition("｜")
        return a, z

    def dai(self, t, name, shita, mado=""):
        """題（h1）の行と、右の端の印刷のボタン（スクリプトが動くときだけ出すので、初めは hidden）と、印刷だけに出す、作った日とファイルの名前。
        ボタンは、印刷の各ページの上と下の欄の字を持つ（旧版の gamen.insatsu_data と同じ形。日は和暦）。shita は、下の左に出すページの名前（HTML に
        する前の字）。mado は、印刷する欄を選ぶ画面（事業・制度のページだけ。作った日とファイルの名前は、紙の領域に置くので、ここには出さない）。"""
        a, z = self.sakusei_hi()
        ran = gamen.insatsu_data(self.K, shita).replace(E(self.K.B("gamen-insatsu-ue-hi", hi=gamen.han()["hi"])), self.b("gamen-insatsu-ue-hi", hi=z))
        aria = ' aria-haspopup="dialog" aria-controls="ln-insp"' if mado else ""
        return (f'<div class="rg-dai"><h1 class="ln-title">{t}</h1><button type="button" class="ln-plink rg-insatsu" hidden{aria}{ran}>{self.b("gamen-insatsu-btn")}</button></div>'
                + (mado or f'<p class="ln-pr rg-insatsu-atama"><span>{E(a)}　{E(z)}</span>{M(name)}</p>'))

    def pc_gazo(self, h):
        """「使い方」のページの、PC の画面の画像。幅の狭い画面ではたたみ、幅の広い画面と印刷では、見出しを出さずに、開いて見せる。"""
        return f'<details class="ln-more rg-pcg">{self.maru("rg-pc-gazo")}{h}</details>'

    def ue(self, modoru=False):
        """画面の右下の、場所を動かす操作：ページの上へ戻る、上向きの矢印だけの丸いボタン（言葉は、読み上げと title に出す）。modoru は、その左に「戻る」を
        置くか（戻る先があるときだけ、スクリプトが、戻る先の名前を入れて出す。data-e は、読み上げと title の文）。"""
        t = self.b("gamen-totop")
        m = f'<button type="button" class="rg-modoru" data-e="{E(self.K.ji("rg-modoru-e"))}" hidden>{MODORU_E}<b>{self.b("rg-modoru-ji")}</b><span></span></button>' if modoru else ""
        return f'<p class="rg-ue">{m}<a href="#top" title="{t}"><span class="ln-sr">{t}</span>{YAJIRUSHI}</a></p>'

    def about_menu(self):
        return koumoku_menu("s-about", self.b("gamen-about"), mijikai=self.b("gamen-side-page"))

    def waku(self, dai, atama, menu, honbun, kensaku=True, owari="", tsukai=False, kami="", naka=()):
        """ページの枠。menu は koumoku_menu の並び。空なら欄の帯を置かず、枠も広げない（トップページ、検索のページ、前の ID からの案内）。naka は、
        欄の帯の、論点の並び（obi）。欄の帯のあるページの枠には、旧版のクラス ln-has-side を付ける（1列のページの幅の決まりから外すため）。kensaku は、
        上の帯に検索のボタンを置くか（本文の頭に検索の欄があるページでは、置かない）。owari は、終わりに足す HTML。
        tsukai は、「使い方」のページか（上の帯の「使い方」をリンクにしない）。
        kami は、紙の領域（事業・制度のページだけ）。あるときは、印刷の形に、画面の領域を出さずに、この領域を出す。"""
        btn = panel = ""
        if kensaku:
            btn = (f'<a class="ln-bbtn" href="{SAGASU}" aria-controls="ln-bpanel" aria-expanded="false">{gamen.MUSHI}'
                   f'<span>{self.b("sagasu-go")}</span></a>')
            panel = f'<div class="ln-bpanel" id="ln-bpanel" hidden><div class="ln-bpanelin">{gamen.kensaku_form(self.K, "bq")}</div></div>'
        obi = self.obi(menu, naka) if menu else ""
        t = self.b("gamen-nav-tsukai")
        t = f'<span class="ln-babout" aria-current="page">{t}</span>' if tsukai else f'<a class="ln-babout" href="{TSUKAI}">{t}</a>'
        return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
{gamen.ROBOTS}
<title>{E(dai)}｜{self.b("gamen-title-ato")}</title>
<link rel="stylesheet" href="{CSS_NAME}">
</head>
<body id="top" class="ln-rp{" rg-k" if kami else ""}">
<header class="ln-bar" id="bar"><div class="ln-barin"><a class="ln-app" href="{INDEX}">{self.b("gamen-app")}</a><div class="ln-bmigi">{btn}{t}</div></div>{panel}</header>
<div class="rg-mihon"><p>{self.b("rg-mihon")}</p></div>
<div class="ln-shell{" ln-has-side" if menu else ""}{" rg-hiroi" if tsukai else ""}">
<div class="ln-page">{atama}</div>
{obi}
<main class="ln-wrapmain">{honbun}{self.ue(bool(menu))}</main>
</div>{kami}
<footer class="ln-foot"><div class="ln-wrap"><p>{self.b("gamen-foot-sakusei")}</p></div></footer>
<script src="{JS_NAME}"></script>{owari}
</body>
</html>
"""


def nendo_id(n):
    """年度の数 → 印の一覧の中の、年度の欄の id。"""
    return f"nd-{n}"


def tsuki_id(d):
    """日 → 印の一覧の中の、月の行の id。"""
    return "m-" + d[:7]


def kihon_id(a):
    """基本施策の番号「(1)」→ 分野の一覧の中の id。"""
    return "k-" + a.strip("()")


class Page(Buhin):
    """事業・制度のページ1つ。"""

    SHIRUSHI_E = True      # 経過の行の印から、印の一覧へ移れるようにするか

    def __init__(self, D, i):
        super().__init__(D)
        self.i = i
        self.k = D.keika[i]
        self.naka = D.naka.get(i, [])
        self.jotai = collections.defaultdict(collections.Counter)      # 種類（bun、suji、shiteki、namae）→ 状態 → 数
        self.kazu = collections.OrderedDict()                          # 欄ごとの、出した行の数
        self.gian = collections.Counter()                              # 議案への質疑の行の、出した議案の数 → 行の数
        self.kasanari = 0                                              # 同じ場所、引用、要約なので1つにした計画の記述の数

    def chu(self, j, shu="bun"):
        """状態を数え、3回読んで分かれたものにだけ注を付ける。"""
        self.jotai[shu][j] += 1
        return f'<span class="ln-hosoku rg-chu">{self.b("rg-wakareta")}</span>' if j == "分かれた" else ""

    def namae(self, n):
        return M(self.D.name(n))

    # ---- もとの場所 ----

    def moto_bun(self, moto):
        """もとの場所（「,」でつないだ字）→ [(日, 人か資料, リンク)]。"""
        out = []
        for m in moto.split(","):
            if m.startswith("sp:"):
                h = self.D.hatsugen(m)
                # 委員長報告の発言は、述べた議員の答えと読み違えないように、委員長報告であることを添える
                hokoku = self.D.seg.get(h["sid"], {}).get("kind") == "report"
                out.append((h["x"]["date"], (self.b("rg-hokoku") + "　" if hokoku else "") + self.hito(h), self.kaigi_link(h)))
            else:
                out.append((self.D.hiduke(m), self.shiryo_link(m), ""))
        return out

    def moto_html(self, moto):
        return "".join(f"<span>{x}</span>" for x in dict.fromkeys(
            "　".join(t for t in (E(hi(d)) if d else "", a, l) if t) for d, a, l in self.moto_bun(moto)))

    def hi_of(self, x):
        """行のもとの場所の、いちばん新しい日。"""
        return max((self.D.hatsugen(m)["x"]["date"] if m.startswith("sp:") else self.D.hiduke(m) for m in x["moto"].split(",")), default="")

    # ---- 頭 ----

    def kazu_waku(self):
        """数の枠。幅の狭い画面では、1つの枠にまとめる（tools/ronten_gamen.css の rg-matome）。"""
        D, k = self.D, self.k
        waku = [("#s-keika", a, a, n) for a, n in self.kazoe(k)]
        if self.naka:
            waku.append(("#s-keika", self.b("rg-ronten"), self.b("rg-ronten"), len(self.naka)))
        elif D.shiteki[self.i]:
            waku.append(("#s-shiteki", self.b("rg-shiteki"), self.b("rg-shiteki-m"), len(D.shiteki[self.i])))
        li = "".join(f'<li><a href="{a}"><span class="l"><span class="ln-waku-n">{n}</span><span class="ln-waku-m" aria-hidden="true">{m}</span>'
                     f'</span><span class="v">{v}</span></a></li>' for a, n, m, v in waku)
        ds = sorted(x["hi"] for x in k if x["hi"])
        if ds:
            w, s = (self.b("kikan", a=hi(ds[0][:7], x), z=hi(ds[-1][:7], x)) for x in (False, True))
            li += (f'<li class="rg-kikan"><a href="#s-keika"><span class="l">{self.b("rg-kikan")}</span><span class="v">{w}</span>'
                   f'<span class="rg-seireki">{s}</span></a></li>')
        return f'<ul class="ln-kazu ln-waku rg-waku rg-matome" style="--rg-n:{max(len(waku), 1)}">{li}</ul>' if li else ""

    def insatsu_mado(self, ran):
        """印刷する欄を選ぶ画面（旧版の印刷の窓と同じ部品）。ran は、紙の領域の欄（kami_ran の並び）。初めのチェックは、いつも出す欄だけに付けておき、
        ほかの欄は、押したときに、スクリプトが、画面で開いているかで決める。説明の欄は外せない。"""
        li = ""
        for x in ran:
            kz = f'<span class="ln-hosoku">{x["kazu"]}</span>' if x["kazu"] != "" else ""
            sub = f'<ul><li><label><input type="checkbox" data-inyo="1"><span>{self.b("rg-insatsu-inyo")}</span></label></li></ul>' if x["inyo"] else ""
            li += (f'<li><label><input type="checkbox"{" checked" if x["i"] in KAMI_HAJIME else ""}{" disabled" if x["i"] == KAMI_HAJIME[0] else ""} data-ryoiki="{x["i"]}">'
                   f'<span>{x["midashi"]}</span>{kz}</label>{sub}</li>')
        return gamen.insatsu_mado(self.K, self.K.B("rg-insatsu-midashi"), li, "")

    def atama(self, ran):
        oku = self.D.oku(self.i)
        h = (self.crumb_html(self.crumb(oku[0] if oku else "")) + self.dai(self.namae(self.i), f"{self.i}.html", self.D.name(self.i), self.insatsu_mado(ran))
             + self.kazu_waku())
        if len(oku) > 1:
            x = "".join(f'<ol class="ln-mcrumb">{"".join(self.crumb(o)[1:])}</ol>' for o in oku[1:])
            h += f'<div class="rg-hoka"><p class="ln-hosoku">{self.b("gamen-hoka-bunrui")}</p>{x}</div>'
        return h

    # ---- 説明 ----

    def moto_ji(self, m):
        """説明の文のもと（経過の行の ID か、資料の場所）→ (ページの中のリンクの先, 日, 名前)。HTML にする前の字。"""
        x = next((x for x in self.k if x["id"] == m), None)
        if x:
            if x["shu"] in SHITSUMON:
                t = self.K.B("gamen-waku-gikai-m")
            elif x["moto"].startswith("sp:"):
                t = self.K.D("経過の種類", x["shu"])
            else:
                t = self.shiryo_na(self.D.shiryo(x["moto"].split(",")[0]))
            return m, hi(x["hi"]) if x["hi"] else "", t
        if any(x["moto"] == m for x in self.D.shiteki[self.i]):
            v = self.D.shiteki_yomu(m)
            return shi_id(m), hi(v["hi"]), self.D.doc[v["doc"]]["title"]
        if any(m in x["moto"].split(",") for x in self.D.kisai[self.i]):
            return shi_id(m), "", self.shiryo_na(self.D.shiryo(m))
        return tomeru(f"説明の文のもとが、ページに無い（{self.i} {m}）")

    def moto_link(self, m):
        saki, d, t = self.moto_ji(m)
        x = next((x for x in self.k if x["id"] == m), None)
        return f'<a href="#{saki}">{E(d) + "　" if d else ""}{E(t) if x and x["moto"].startswith("sp:") else M(t)}</a>'

    def setsumei_bun(self):
        """説明の文 → [(文, もとの並び)]。"""
        p = self.D.page[self.i]
        bun, moto = bun_wakeru(p["setsumei"]), p["setsumei_moto"].split(";")
        if len(bun) != len(moto):
            tomeru(f"説明の文の数と、もとの数が違う（{self.i}）")
        return [(t, [y for y in m.split(",") if y]) for t, m in zip(bun, moto)]

    def setsumei(self):
        p = self.D.page[self.i]
        li = ""
        for t, m in self.setsumei_bun():
            ls = [f"<li>{self.moto_link(x)}</li>" for x in m]
            if len(ls) > 2:
                x = f'<details class="ln-more">{self.maru("rg-moto-n", n=len(ls))}<ul class="rg-moto">{"".join(ls)}</ul></details>'
            else:
                x = f'<ul class="rg-moto" aria-label="{self.b("rg-moto")}">{"".join(ls)}</ul>' if ls else ""
            li += f"<li><p>{M(hi_bun(t))}</p>{x}</li>"
        self.kazu["setsumei"] = 1
        return (f'<ul class="rg-setsumei">{li}</ul><p class="ln-hosoku">{self.b("rg-ai")}</p>' + self.chu(p["setsumei_jotai"]))

    # ---- 経過 ----

    def koumoku(self, x):
        """質問項目の名前（質問項目のページへのリンク）か、議案の名前（入力の会議録の区切りから引けるときだけ）。"""
        if x["toi"].startswith("iq:"):
            k = self.D.shitsumon_no(x)
            return dl([(self.b("gamen-t-qno"), f'<a href="{shitsumon_file(k)}">{M(self.shitsumon_ji(k))}</a>')])
        # 1人の質疑が2つ以上の議案にわたるときは、どの議案の質問かが入力から分からないので、対象の議案を全部出す
        g = self.D.gian_narabi(x)
        self.gian[len(g)] += 1
        if len(g) < 2:
            return dl([(self.b("rg-gian"), "".join(map(M, g)))]) if g else ""
        li = [f"<li>{M(t)}</li>" for t in g]
        h = f'<ul class="rg-gian">{"".join(li)}</ul>'
        if len(g) > MISERU_GIAN:        # 初めの1つだけを見せると、その質問の議案のように見えるため、どれも見せない
            return self.tatami(f'{self.b("rg-gian-taisho")}（{len(g)}）', h)
        return dl([(self.b("rg-gian-taisho"), h)])

    def youyaku(self, s):
        """「質問：…。答弁：…。」の要約を、質問と答弁に分ける。"""
        p = re.split(r"(?:(?<=。)|^)(質問|再質問|答弁)(（[^（）]*）)?：", hi_bun(s))
        rows = [(self.b("rg-youyaku"), yo(M(p[0])))] if p[0].strip() else []
        kagi = {"質問": "rg-you-toi", "再質問": "rg-you-sai", "答弁": "rg-you-toben"}
        return dl(rows + [(self.b(kagi[a]), yo(M((w or "") + t))) for a, w, t in zip(p[1::3], p[2::3], p[3::3])])

    def shirushi(self, x):
        def h(s):
            t = f'<span class="rg-shirushi">{E(self.K.D("経過の印", s))}</span>'
            f = SHIRUSHI_PAGE.get(self.K.data["経過の印"][s]) if self.SHIRUSHI_E else None
            return f'<a class="rg-shirushi-e" href="{f[0]}#{tsuki_id(x["hi"])}">{t}</a>' if f else t
        return "".join(h(s) for s in x["shirushi"].split(";") if s)

    def kaki(self, x):
        return (f'<p class="ln-hosoku">{E(self.K.D("引用の字の種類", x["inyo_shu"]))}</p>'
                if x["inyo"] and x["inyo_shu"] in self.K.data["引用の字の種類"] else "")

    def toi_card(self, x, atama=True):
        """質問と答弁の行。atama が偽のとき（質問項目のページ）は、ページの頭にある日、会議、質問項目の名前、質問した議員を出さない。"""
        D = self.D
        hs = [D.hatsugen(m) for m in x["moto"].split(",")]
        t = D.hatsugen("sp:" + x["toi"][3:])
        iinkai = x["toi"].startswith("sp:")
        seg = D.seg.get(x["toi"][3:]) or {}
        kaigi = (seg.get("committee") if iinkai else "") or re.sub("会議録$", "", hs[0]["x"]["meeting"])
        shu = self.b("rg-iinkai") if iinkai else self.b("mcp-issue-ippan") if x["toi"].startswith("iq:") else self.b("mcp-issue-shitsugi")
        a = f'<p class="ln-hosoku rg-hi"><span class="ln-qshu">{shu}</span><span>{E(hi(x["hi"]))}</span>{M(kaigi)}</p>'
        hito = [(self.b("gamen-role-toi"), self.b("rg-iin") if iinkai else self.hito(t))]
        if iinkai:
            hito.append((self.b("rg-hokoku"), E(hi(hs[0]["x"]["date"])) + "　" + self.hito(hs[0])))
        else:
            hito.append((self.b("gamen-role-kotae"), "、".join(dict.fromkeys(self.hito(h) for h in hs if not h["giin"])) or self.b("rg-kotae-nashi")))
        h = D.inyo_moto(x, hs)
        body = self.youyaku(x["yoyaku"]) + self.chu(x["yoyaku_jotai"])
        if x["inyo"]:
            m = D.inyo_midashi(x)
            body += (f'<div class="ln-turn {"kotae" if m == "rg-inyo-kotae" else "toi"}"><p class="spk"><span class="role">{self.b(m)}</span>'
                     f'{self.kaigi_link(h)}</p>{self.inyo(modosu(x["inyo"]), x["_q"])}{self.kaki(x)}</div>')
        else:
            body += f'<p class="ln-hosoku">{self.kaigi_link(h)}</p>'
        hoka = [self.kaigi_link(o) for o in hs if o["sid"] != h["sid"]]
        if hoka:
            body += f'<p class="ln-hosoku rg-hokalink">{"".join(hoka)}</p>'
        if not atama:
            a, hito = "", hito[1:]
            naka = self.shirushi(x) + (dl(hito, "rg-dl rg-hito") if hito[0][1] else "")
            return f'<article class="ln-qa" id="{x["id"]}">{f"<header>{naka}</header>" if naka else ""}<div class="body">{body}</div></article>'
        return (f'<article class="ln-qa" id="{x["id"]}"><header>{a}{self.shirushi(x)}{"" if iinkai else self.koumoku(x)}{dl(hito, "rg-dl rg-hito")}</header>'
                f'<div class="body">{body}</div></article>')

    def hoka_gyo(self, x):
        """質問と答弁のほかの、経過。"""
        a = f'<span>{E(hi(x["hi"]))}</span>' if x["hi"] else ""
        if x["sanpi"]:
            a += f'<span class="rg-shirushi">{E(self.K.D("討論の賛否", x["sanpi"]))}</span>'
        a += self.shirushi(x)
        rows = [(self.b("rg-dare"), M(x["shutai"])), (self.b("rg-gian"), M(self.D.gian_mei(*x["gian"][3:].split("/"))) if x["gian"] else "")]
        ms = x["moto"].split(",")
        hs = [self.D.hatsugen(m) for m in ms if m.startswith("sp:")]
        sh = [m for m in ms if not m.startswith("sp:")]
        if hs:
            t = "、".join(dict.fromkeys(self.hito(h) for h in hs)) + "　" + M(re.sub("会議録$", "", hs[0]["x"]["meeting"]))
            if hs[0]["x"]["date"] != x["hi"]:
                t += "　" + E(hi(hs[0]["x"]["date"]))
            rows.append((self.b("rg-nobeta"), t + "　" + "　".join(dict.fromkeys(self.kaigi_link(h) for h in hs))))
        if sh:
            rows.append((E(self.K.T("資料の一覧の表 namae と、shiryo のページ")), "<br>".join(self.shiryo_link(m) for m in sh)))
        rows.append((self.b("rg-youyaku"), yo(M(hi_bun(x["yoyaku"]))) + self.chu(x["yoyaku_jotai"])))
        q = ""
        if x["inyo"]:
            q = (f'<details class="ln-more">{self.maru("rg-inyo-miru")}<div class="ln-q"><blockquote><span class="inyo" '
                 f'data-q="{x["_q"]}">{ji_html(modosu(x["inyo"]))}</span></blockquote>{self.kaki(x)}</div></details>')
        return f'<div class="rg-gyo" id="{x["id"]}">' + (f'<p class="rg-hi ln-hosoku">{a}</p>' if a else "") + f"{dl(rows)}{q}</div>"

    def keika_naka(self, rows, i="", narabi=None):
        """経過の行：質問と答弁、ほかの種類の順。種類の中は、新しい順に並べ、年度の字を添える。初めの MISERU を見せ、残りは1つにたたみ、
        残りの中身を、種類と数で書く。narabi（list）を渡すと、種類と年度の見出しに id（i と番号）を付け、(id, 名前, 深さ) を足す。"""
        def id_(t, f):
            if narabi is None:
                return ""
            narabi.append((f"{i}-{len(narabi) + 1}", t, f))
            return f' id="{narabi[-1][0]}"'
        s = [(self.K.B("gamen-waku-gikai-m"), False, [x for x in rows if x["shu"] in SHITSUMON], self.toi_card)]
        for t in self.K.data["経過の種類"]:
            s.append((self.K.D("経過の種類", t), True, [x for x in rows if x["shu"] == t], self.hoka_gyo))
        out, shu = [], []
        for na, kz, r, f in s:
            mae = None
            shu += [na] * len(r)
            for n, x in enumerate(sorted(sorted(r, key=lambda x: x["moto"]), key=lambda x: x["hi"], reverse=True)):
                t, h = nendo(x["hi"]), ""
                if n == 0:
                    h = f'<p class="rg-ko"{id_(na, 0)}>{E(na)}' + (f'<span class="ln-hosoku">{len(r)}</span>' if kz else "") + "</p>"
                if t and (t != mae or len(out) == MISERU):          # たたむ所の初めには、同じ年度の字をもう1度出す（並びには、1度だけ入れる）
                    h += f'<p class="rg-nendo"{id_(t, 1) if t != mae else ""}>{E(t)}</p>'
                out.append(h + f(x))
                mae = t
        return self.tatamu(out, MISERU, shu=shu)

    def naka_jun(self):
        """論点の並び：経過の最も新しい日が新しい順、経過の無い論点、論点に付かないもの（空の字）。"""
        d = {n: max((x["hi"] for x in self.k if x["naka"] == n), default="") for n in self.naka}
        aru = {x["naka"] for x in self.k}
        return sorted(self.naka, key=lambda n: (n in aru, d[n]), reverse=True) + [""]

    def ikisaki(self, n):
        """論点を開いた中の頭の、同じ論点の要因と数値へのリンク。無いものは出さない。"""
        kz = [(k, na, sum(x["naka"] == n for x in rows[self.i])) for k, na, rows in (("rg-yoin-e", "y", self.D.yoin), ("rg-suji-e", "v", self.D.suji))] if n else []
        a = "".join(f'<a href="#{na}-{n}">{self.b(k, n=c)}</a>' for k, na, c in kz if c)
        return f'<p class="rg-iki">{a}</p>' if a else ""

    def naka_midashi(self, na, n, hoka):
        """要因と数値の欄の、論点の見出し（id は na と論点の ID）と、その論点の経過へのリンク。hoka は、論点に付かない行の見出し。"""
        if not self.naka:
            return ""
        if not n:
            return f'<div class="rg-nh"><h3 class="rg-h3">{hoka}</h3></div>'
        a = f'<a href="#n-{n}">{self.b("rg-keika-e")}</a>' if any(x["naka"] == n for x in self.k) else ""
        return f'<div class="rg-nh" id="{na}-{n}"><h3 class="rg-h3">{self.namae(n)}</h3>{a}</div>'

    def naka_atama(self, n, rows):
        """論点の行の (id, 名前の HTML, 質問の数と最も新しい日の HTML)。論点の行と、左の一覧で、同じものを使う。"""
        d = max((x["hi"] for x in rows), default="")
        kz = [f"{a} {c}" for a, c in self.kazoe(rows)] + ([self.saishin(d, sr=True)] if d else [])
        return f'n-{n or "hoka"}', self.namae(n) if n else self.b("rg-hoka"), " ".join(f"<span>{x}</span>" for x in kz)

    def naka_gyo(self, n, rows, hiraku=False, tsugi=None):
        """論点1つの経過。閉じた形は、名前、質問の数、最も新しい日の1行。tsugi は、次の論点 (id, 名前の HTML)。"""
        i, na, kz = self.naka_atama(n, rows)
        midashi = []
        h = self.keika_naka(rows, "h" + i[1:], midashi)
        midashi = midashi if max(collections.Counter(f for *_, f in midashi).values()) > 1 else []          # 見出しが1か所だけの論点には、並びを置かない
        zen = h.count('<details class="ln-more') > 1
        return (f'<details class="rg-naka" id="{i}"{" open" if hiraku else ""}><summary><h3>{na}</h3><span class="ln-hosoku">{kz}</span></summary>{self.sosa(zen)}'
                f'<div class="rg-nakain">{self.ikisaki(n)}{h}{self.hari(na, True, zen, "h" + i[1:], midashi)}{self.owari(True, tsugi)}</div></details>')

    def keika_html(self):
        k = self.k
        hoka = {x["shu"] for x in k} - set(SHITSUMON) - set(self.K.data["経過の種類"])
        if hoka or {x["naka"] for x in k} - {"", *self.naka}:
            tomeru(f"経過の行の種類か論点が、決まりに無い（{self.i} {hoka}）")
        self.kazu["keika"] = len(k)
        if not self.naka:
            return self.keika_naka(k)
        g = group(k, "naka")
        ns = [n for n in self.naka_jun() if g.get(n)]
        # 次の論点へのリンクは、最後の論点と、論点ではない「そのほかの経過」には置かない
        h = "".join(self.naka_gyo(n, g[n], tsugi=self.naka_atama(z, g[z])[:2] if z else None) for n, z in zip(ns, ns[1:] + [""]))
        if len(ns) > 1:
            h = f'<div class="rg-ron">{self.hidari([self.naka_atama(n, g[n]) for n in ns])}<div class="rg-ronm">{h}</div></div>'
        nashi = [n for n in self.naka if not g.get(n)]
        if nashi:
            h += '<ul class="rg-list">' + "".join(f'<li id="n-{n}">{self.namae(n)}<span class="ln-hosoku">{self.b("rg-naka-nashi")}</span></li>' for n in nashi) + "</ul>"
        return h

    # ---- 要因 ----

    def yoin_html(self):
        out, g = [], self.yoin_jun()
        for n, rows in g:
            li = "".join(f'<li><p>{M(hi_bun(x["yoin"]))}</p><p class="ln-hosoku rg-src">{self.moto_html(x["moto"])}</p>{self.chu(x["yoin_jotai"])}</li>' for x in rows)
            out.append(f'{self.naka_midashi("y", n, self.b("rg-hoka"))}<ul class="rg-items">{li}</ul>')
        self.kazu["yoin"] = len(self.D.yoin[self.i])
        return self.tatamu(out, MISERU_YOIN, [len(rows) for _, rows in g])

    def yoin_jun(self):
        """要因の行の並び → [(論点, 行の並び)]。どちらも新しい順。"""
        g = {n: sorted(r, key=self.hi_of, reverse=True) for n, r in group(self.D.yoin[self.i], "naka").items()}
        return [(n, g[n]) for n in sorted(g, key=lambda n: self.hi_of(g[n][0]), reverse=True)]

    # ---- 数値 ----

    def suji_html(self):
        """論点ごとに1つの表。"""
        out, g = [], self.suji_jun()
        for n, rows in g:
            out.append(f'<div class="rg-suji">{self.naka_midashi("v", n, self.b("rg-suji-hoka"))}{self.suji_hyo(self.D.name(n) if n else "", rows, bool(n))}</div>')
        self.kazu["suji"] = len(self.D.suji[self.i])
        return self.tatamu(out, MISERU_YOIN, [len(rows) for _, rows in g], key="rg-nokori-suji-hoka")

    def suji_jun(self):
        """数値の行の並び → [(論点, 行の並び)]。項目の並びは、項目の最も新しい日が新しい順（ページの全体で決める）。項目の中は、種類ごとに、新しい順。"""
        rows = self.D.suji[self.i]
        k = group(rows, "komoku")
        jun = []
        for i in sorted(k, key=lambda i: max(self.hi_of(x) for x in k[i]), reverse=True):
            for r in group(sorted(k[i], key=self.hi_of, reverse=True), "shurui").values():
                jun += r
        g = group(jun, "naka")
        ns = [n for n in self.naka_jun() if g.get(n)]
        if sum(len(g[n]) for n in ns) != len(rows):
            tomeru(f"数値の行の論点が、ページの論点に無い（{self.i}）")
        return [(n, g[n]) for n in ns]

    def suji_hyo(self, caption, rows, ronten=True):
        """論点1つの数値の表。初めの MISERU_SUJI 行を見せ、残りの行は、同じ欄の見出しの、もう1つの表にしてたたむ。ronten は、論点に付く行か
        （論点に付かない行では、たたみに「この論点の」と書かない）。"""
        # (欄の見出し, 列, class)。その表の行に数値などが1つも無い列は出さない
        cols = [(E(self.K.T("施設の記録 kind")), "kubun", "rg-c-kubun"), (self.b("kisai-shihyo-ran-jiten"), "jiten", "rg-c-jiten"),
                (self.b("kisai-shihyo-ran-suchi"), "atai", "rg-atai"), (E(self.K.T("事項の表 shurui")), "shurui", "rg-c-shurui")]
        cols = [c for c in cols if any(x[c[1]] for x in rows)]
        body, mae = [], None
        for n, x in enumerate(rows):
            mae = None if n == MISERU_SUJI else mae          # たたむ表の初めの行には、項目の名前を出す
            # 同じ項目が続く行の項目の名前は、幅の広い画面では見せず、幅の狭い画面（1行が1つの枠）と読み上げでは出す
            t = M(x["komoku"])
            td = [(E(self.K.T("施設の記録 aspect")), f'<span class="rg-onaji">{t}</span>' if x["komoku"] == mae else t, "rg-komoku")]
            mae = x["komoku"]
            td += [(a, M(x[c]) or self.b("gamen-insatsu-nashi"), k) for a, c, k in cols]
            q = ""
            if x["inyo"]:
                q = (f'<details class="ln-more">{self.maru("rg-inyo-miru")}<blockquote><span class="inyo" data-q="{x["_q"]}">'
                     f'{ji_html(modosu(x["inyo"]))}</span></blockquote>{self.kaki(x)}</details>')
            td.append((self.b("rg-suji-dare"), f'<span class="rg-src">{self.moto_html(x["moto"])}</span>{q}', "rg-c-dare"))
            t = self.D.kankei(x)
            m = [E(t)] if t else []          # 発言がもとの資料に触れていない数値は、空欄
            if x["genten"] and x["genten"] != x["moto"]:
                m += [self.genten(y) for y in x["genten"].split(",")]
            if x["ato"]:
                m.append(self.b("rg-suji-ato"))
            td.append((self.b("rg-suji-moto"), "<br>".join(m) + self.chu(x["yomi"], "suji"), "rg-c-moto"))
            body.append(td)
        if not any(td[-1][1] for td in body):          # 数値のもとの資料の欄の字が、その論点に1つも無い
            body = [td[:-1] for td in body]
        head, q, n = [(a, c) for a, _, c in body[0]], [x["_q"] for x in rows], MISERU_SUJI
        h = self.hyo(head, body[:n], caption, q[:n])
        return h if len(rows) <= n else self.tatamu([h, self.hyo(head, body[n:], caption, q[n:])], 1, [0, len(rows) - n],
                                                       key="rg-nokori-suji" if ronten else "rg-nokori")

    def hyo(self, head, body, caption="", gyo=()):
        """表。body の行は [(欄の見出し, 中身, class)]。幅の狭いときは、1行を1つの枠にし、欄の見出し（data-l）を添える。
        gyo は、行ごとの、表の行の字（data-r。検査で、行が全部出ているかを見る）。あるときは、列の幅を決めた表にし、1列めを行の見出しにする。"""
        def td(j, a, v, c):
            t, s = ("th", ' scope="row"') if gyo and j == 0 else ("td", "")
            return f'<{t}{s} data-l="{a}"{f" class={c}" if c else ""}><div>{v}</div></{t}>'
        th = "".join(f'<th scope="col"{f" class={c}" if c else ""}>{a}</th>' for a, c in head)
        tr = "".join(f'<tr{f" data-r={chr(34)}{gyo[n]}{chr(34)}" if gyo else ""}>{"".join(td(j, *x) for j, x in enumerate(r))}</tr>'
                     for n, r in enumerate(body))
        cap = f'<caption class="ln-sr">{M(caption)}</caption>' if caption else ""
        return f'<div class="ln-hyo-w"><table class="rg-hyo{" rg-hyo-suji" if gyo else ""}">{cap}<thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'

    def genten(self, m):
        if m.split(":")[0] in ("node", "hj", "hz"):
            s = self.D.jigyo(m)["shiryo"]
            return self.soto(s["url"], self.shiryo_ji(s))
        return self.shiryo_link(m)

    # ---- これから ----

    def korekara_html(self):
        h = ""
        for k, r in self.korekara_jun():
            out = []
            for x in r:
                chu = self.chu(x["nani_jotai"])
                dr = [(self.b("rg-ronten"), self.namae(x["naka"]) if x["naka"] else ""), (self.b("hyo-jiki"), M(x["jiki"]))]
                if x["sonogo"]:
                    dr.append((self.b("rg-sonogo"), M(hi_bun(x["sonogo"])) + self.chu(x["sonogo_jotai"])))
                ato = (f'<div class="rg-ato"><p class="ln-hosoku">{self.b("rg-ato")}</p><p>{M(hi_bun(x["ato_shiryo"]))}</p>'
                       f'<p class="ln-hosoku">{self.b("rg-ato-chu")}</p></div>') if x["ato_shiryo"] else ""
                out.append(f'<div class="rg-gyo"><p>{M(hi_bun(x["nani"]))}</p><p class="ln-hosoku rg-src">{self.moto_html(x["moto"])}</p>{chu}'
                           + (dl(dr) if any(v for _, v in dr) else "") + f"{ato}</div>")
            h += (f'<h3 class="rg-h3">{E(self.K.D("これからの区分", k))}<span class="ln-hosoku">{len(r)}</span></h3>'
                  + self.tatamu(out, MISERU_KOREKARA))
        self.kazu["korekara"] = len(self.D.korekara[self.i])
        return h

    def korekara_jun(self):
        """これからの行の並び → [(区分, 行の並び)]。区分は、言葉の表の行の順、行は新しい順。"""
        g = {k: sorted((x for x in self.D.korekara[self.i] if x["kubun"] == k), key=self.hi_of, reverse=True) for k in self.K.data["これからの区分"]}
        return [(k, r) for k, r in g.items() if r]

    # ---- 予算 ----

    def yosan_html(self):
        h = ""
        for midashi, gk, r in self.yosan_jun():
            nashi = self.b("gamen-insatsu-nashi")
            body = []
            for x, v in r:
                s = self.soto(v["shiryo"]["url"], self.shiryo_ji(v["shiryo"]))
                td = [(self.b("rg-yosan-jigyo"), M(v["name"]), "")]
                if any(w["kubun"] for _, w in r):
                    td.append((E(self.K.T("施設の記録 kind")), E(v["kubun"]) or nashi, ""))
                td += [(self.b("gamen-insatsu-nen"), E(v["nendo"]), ""), (gk, f'<span class="rg-orazu">{M(v["gaku"])}</span>', "rg-atai")]
                if any(y["naka"] for y, _ in r):
                    td.append((self.b("rg-ronten"), self.namae(x["naka"]) if x["naka"] else nashi, ""))
                td.append((E(self.K.T("資料の一覧の表 namae と、shiryo のページ")), (M(v["kai"]) + "<br>" if v["kai"] else "") + s, ""))
                body.append(td)
            h += f'<h3 class="rg-h3">{midashi}</h3>' + self.hyo([(a, "") for a, _, _ in body[0]], body)
        self.kazu["yosan"] = len(self.D.yosan[self.i])
        return h

    def yosan_jun(self):
        """予算の行の並び → [(表の見出し, 額の欄の見出し, [(行, 事業)])]。当初予算、補正予算、実施計画の概算事業費は、分けたままにする。表の中は、新しい年度の順。"""
        rows = [(x, self.D.jigyo(x["jigyo"])) for x in self.D.yosan[self.i]]
        out = []
        for t, midashi, gk in (("tousho", self.b("rg-yosan-tousho"), self.b("rg-yosan-gaku")), ("hosei", self.b("rg-yosan-hosei"), self.b("rg-yosan-gaku")),
                               ("jisshi", self.b("rg-yosan-jisshi"), self.b("rg-yosan-gaisan"))):
            r = sorted(((x, v) for x, v in rows if v["hyo"] == t), key=lambda a: a[1]["nen"], reverse=True)
            out += [(midashi, gk, r)] if r else []
        return out

    # ---- 計画の記述 ----

    def kisai_html(self):
        rows = self.kisai_jun()
        self.kasanari = len(self.D.kisai[self.i]) - len(rows)
        out, ids = [], set()
        for x in rows:
            d, ms = self.D.hiduke(x["moto"]), x["moto"].split(",")
            a = "".join(f'<span id="{i}"></span>' for i in map(shi_id, ms) if i not in ids)       # 説明の文からのリンクの先
            ids |= set(map(shi_id, ms))
            r = [(E(self.K.T("資料の一覧の表 namae と、shiryo のページ")), "<br>".join(self.shiryo_link(m) for m in ms)),
                 (E(self.K.T("資料の一覧の表 hiduke、発言の日")), E(hi(d)) if d else ""),
                 (self.b("rg-ronten"), self.namae(x["naka"]) if x["naka"] else ""),
                 (self.b("rg-youyaku"), yo(M(hi_bun(x["naiyo"]))) + self.chu(x["naiyo_jotai"]) if x["naiyo"] else "")]
            q = f'<div class="ln-q">{self.inyo(modosu(x["inyo"]), x["_q"])}{self.kaki(x)}</div>' if x["inyo"] else ""
            out.append(f'<div class="rg-gyo">{a}{dl(r)}{q}</div>')
        self.kazu["kisai"] = len(rows)
        return self.tatamu(out, MISERU_HOKA)

    def kisai_jun(self):
        """計画の記述の行の並び。資料の日付の新しい順。同じ場所、同じ引用、同じ要約のものは、1つにする。"""
        rows = {}
        for x in self.D.kisai[self.i]:
            rows.setdefault((x["moto"], x["inyo"], x["naiyo"], x["naka"]), x)
        return sorted(rows.values(), key=lambda x: self.D.hiduke(x["moto"]), reverse=True)

    # ---- 監査や検証の指摘 ----

    def shiteki_html(self):
        """資料ごとにまとめ、資料の名前と日付を1回出し、その下に、欄の名前と引用を並べる。資料の日付の新しい順。"""
        h = ""
        for doc, r in self.shiteki_jun():
            out = []
            for x, y in r:
                s = self.D.shiryo(f'doc:{doc}/{y["page"]}')
                a = [(self.b("rg-ran"), M(y["ran"])), (E(self.K.T("事項の表 shurui が「torikumi」")), M(y["tori"]))]
                out.append(f'<div class="rg-gyo" id="{shi_id(x["moto"])}">{dl(a)}<div class="ln-q">{self.inyo(y["ji"], x["_q"])}</div>'
                           f'<p class="ln-hosoku">{self.soto(s["url"], self.b("page", n=y["page"]))}</p>{self.chu(x["yomi"], "shiteki")}</div>')
            h += (f'<h3 class="rg-h3">{M(self.D.doc[doc]["title"])}<span class="ln-hosoku rg-hidzuke">{E(hi(r[0][1]["hi"]))}</span></h3>'
                  + self.tatamu(out, MISERU_SHITEKI))
        self.kazu["shiteki"] = len(self.D.shiteki[self.i])
        return h

    def shiteki_jun(self):
        """監査や検証の指摘の行の並び → [(資料, [(行, 指摘)])]。資料の日付の新しい順。"""
        g = collections.OrderedDict()
        for x, y in sorted(((x, self.D.shiteki_yomu(x["moto"])) for x in self.D.shiteki[self.i]), key=lambda a: a[1]["hi"], reverse=True):
            g.setdefault(y["doc"], []).append((x, y))
        return list(g.items())

    # ---- 同じ質問項目で取り上げられた事業・制度 ----

    def onaji(self):
        """このページの一般質問の質問項目で、ほかに取り上げられた事業・制度 → [(ID, その質問項目の、いちばん新しい日)]。日の新しい順。"""
        d = {}
        for k in {self.D.shitsumon_no(x) for x in self.k if x["toi"].startswith("iq:")}:
            for x in self.D.shitsumon[k]:
                d[x["ronten"]] = max(d.get(x["ronten"], ""), self.D.seg[k[0]]["date"])
        d.pop(self.i, None)
        return sorted(sorted(d.items()), key=lambda x: x[1], reverse=True)

    def onaji_html(self):
        xs = self.onaji()
        self.kazu["onaji"] = len(xs)
        return self.tatamu([f'<li><a href="{i}.html">{self.namae(i)}</a><span class="ln-hosoku"><span class="ln-sr">{self.b("rg-t-hi")} </span>{E(hi(d))}</span></li>'
                            for i, d in xs], MISERU_ONAJI, ul="rg-list")

    # ---- このページについて ----

    def about(self):
        for n in dict.fromkeys([self.i, *self.naka]):
            self.jotai["namae"][self.D.name_jotai(n)] += 1
        return dl([self.K.gyo("rg-ab-ai"), self.K.gyo("rg-ab-inyo"), self.K.gyo("rg-ab-narabi"), (self.b("rg-kazu"), self.b("rg-kazu-chui"))]) + self.yomikata()

    def yomikata(self):
        """読み方ごとの数。"""
        h = ""
        for s, midashi in (("bun", self.b("rg-yomi-bun")), ("suji", self.b("rg-yomi-suji")), ("shiteki", self.b("rg-yomi-shiteki")),
                           ("namae", self.b("rg-yomi-namae"))):
            c = self.jotai[s]
            for v in c:
                self.K.D("状態", v)
            if c:
                h += f'<h3 class="rg-h3">{midashi}</h3>' + dl([(E(self.K.D("状態", k)), str(c[k])) for k in self.K.data["状態"] if c[k]], "rg-dl rg-jotai")
        return h

    # ---- 印刷の紙の領域（docs/design.md 4節の「印刷」）。画面には出さない。並びは画面の欄と同じ関数から取り、字は、同じ表の同じ行から作る ----

    def kchu(self, j):
        return f'<p class="rg-ks">{self.b("rg-wakareta")}</p>' if j == "分かれた" else ""

    def kmoto(self, moto):
        """もとの場所の、日、発言者か資料の名前（画面の moto_html と同じ字。リンクは付けない）。"""
        out = []
        for m in moto.split(","):
            if m.startswith("sp:"):
                h = self.D.hatsugen(m)
                hokoku = self.D.seg.get(h["sid"], {}).get("kind") == "report"
                out.append((h["x"]["date"], (self.K.B("rg-hokoku") + "　" if hokoku else "") + self.hito_na(h)))
            else:
                out.append((self.D.hiduke(m), self.shiryo_na(self.D.shiryo(m))))
        return "<br>".join(dict.fromkeys(E((hi(d) + "　" if d else "") + t) for d, t in out))

    def kinyo(self, x):
        """数値と計画の記述の引用（画面の引用と同じ字）。初めは出さず、「引用も出す」を選んだときだけ出す（rg-kq）。"""
        return f'<p class="rg-ks">{self.b("rg-inyo")}</p><blockquote>{ji_html(modosu(x["inyo"]))}</blockquote>' if x["inyo"] else ""

    def shurui(self, x):
        """経過の行の種類。HTML にする前の字。"""
        if x["shu"] not in SHITSUMON:
            return self.K.D("経過の種類", x["shu"])
        return self.K.B({"iq": "mcp-issue-ippan", "sq": "mcp-issue-shitsugi", "sp": "rg-iinkai"}[x["toi"][:2]])

    def waku_kami(self, midashi, naka, kazu=""):
        """紙の枠1つ：濃い帯の見出しと、右の数と、中身。"""
        k = f'<span class="rg-ks">{kazu}</span>' if kazu else ""
        return f'<div class="rg-kw"><h2><span>{midashi}</span>{k}</h2>{naka}</div>'

    def khyo(self, cls, head, gun):
        """添える欄の表。head は欄の見出し、gun は [(小見出し, 行の並び)]。小見出しが空なら出さない。行は [(表の行の字, [(中身, 補足の字か)])]。
        行の3つめに引用があるときは、行のすぐ下の、全部の欄にわたる行に出す（列の幅が狭い表のため）。"""
        th = "".join(f'<th scope="col">{a}</th>' for a in head)
        tb = ""
        for midashi, rows in gun:
            tb += "<tbody>" + (f'<tr class="rg-kg"><th colspan="{len(head)}" scope="rowgroup">{midashi}</th></tr>' if midashi else "")
            for q, td, *inyo in rows:
                tb += f'<tr data-k="{q}">' + "".join(f'<td data-d{" class=rg-ks" if s else ""}>{v}</td>' for v, s in td) + "</tr>"
                tb += f'<tr class="rg-kq"><td colspan="{len(head)}">{inyo[0]}</td></tr>' if inyo and inyo[0] else ""
            tb += "</tbody>"
        return f'<table class="rg-kt {cls}"><thead><tr>{th}</tr></thead>{tb}</table>'

    def kami_atama(self):
        """頭：分野の色の帯、パンくず（字だけ）、題、数の行、断りの文。"""
        oku = self.D.oku(self.i)
        a, z = self.sakusei_hi()
        kz = [f"{x} {n}" for x, n in ([(self.b("rg-ronten"), len(self.naka))] if self.naka else []) + self.kazoe(self.k)]
        ds = sorted(x["hi"] for x in self.k if x["hi"])
        if ds:
            kz.append(f'{self.b("rg-kikan")} {self.b("kikan", a=hi(ds[0][:7]), z=hi(ds[-1][:7]))}')
        kz.append(f"{E(a)} {E(z)}")
        crumb = re.sub(r"</?a\b[^>]*>", "", "".join(self.crumb(oku[0] if oku else "")))
        ai, ai_z = self.K.gyo("rg-ab-ai")
        return (f'<div class="rg-kh{f" p{self.D.hashira[oku[0][0]]}" if oku else ""}"><div class="ln-crumb"><ol>{crumb}</ol></div><h1 class="ln-title">{self.namae(self.i)}</h1>'
                f'<p class="rg-kn">{"".join(f"<span>{x}</span>" for x in kz)}</p><p class="rg-ks">{self.b("rg-mihon")}<br>{ai}：{ai_z}</p></div>')

    def kami_setsumei(self, midashi):
        """説明（文の終わりに、もとの資料の名前とページ）と、論点の一覧（番号、名前、いちばん新しい日）。"""
        p = "".join(f'{E(hi_bun(t))}' + (f'<span class="rg-ks">（{E("、".join(dict.fromkeys("　".join(y for y in self.moto_ji(x)[1:] if y) for x in m)))}）</span>' if m else "")
                    for t, m in self.setsumei_bun())
        h = f'<p data-d class="rg-kz">{p}</p>{self.kchu(self.D.page[self.i]["setsumei_jotai"])}'
        if not self.naka:
            return self.waku_kami(midashi, f'<div class="rg-kb">{h}</div>')
        li, g = "", group(self.k, "naka")
        for n in self.naka_jun():
            if n:
                d = hi(max(x["hi"] for x in g[n])) if g.get(n) else self.K.B("rg-naka-nashi")
                li += f'<li>{self.namae(n)}　<span class="rg-ks">{E(d)}</span></li>'
        return self.waku_kami(midashi, f'<div class="rg-kb rg-k2"><div><h3>{E(self.K.T("項目の表 nani"))}</h3>{h}</div>'
                                       f'<div><h3>{self.b("rg-ronten")}</h3><ol>{li}</ol></div></div>')

    def kwake(self, q, n, atama, naka):
        """紙の途中で切ってよい行1つ（docs/design.md 4節の「印刷」のページの切れ目）。行の名前（atama）を、高さの無い見出しの行に置く。見出しの行は、続きの
        紙にもくり返して出るので、切れたときも、何の行か分かる。n は、外の表の列の数、naka は、行の中身の欄。"""
        return (f'<tr class="rg-kf"><td colspan="{n}"><table><thead><tr data-k="{q}">{atama}</tr></thead>'
                f'<tbody><tr class="rg-kz">{naka}</tr></tbody></table></td></tr>')

    def kami_nendo(self, midashi):
        """年度ごとの表：一般質問（日、質問項目の名前、議員）、議案への質疑（議案の名前と、質問の数）、委員会での問いの数、ほかの種類と数。年度も、年度の中も、
        新しい順。委員会での問いの数は、議員の氏名のすぐあとの欄に数だけが並ばないように、ほかの種類の数と同じ列に、種類の名前を付けて出す。
        議員ごとに数えたり、まとめたりしない。"""
        g = collections.OrderedDict()
        # 月の分からない日は、年だけの行にし、同じ数の年度の行のあとに置く。日の分からない行は、終わりに置く
        def kagi(x):
            p = x["hi"].split("-")
            return (int(p[0]) - (len(p) > 1 and int(p[1]) < 4), len(p) > 1) if x["hi"] else (0, False)
        for x in sorted(sorted(self.k, key=lambda x: x["moto"]), key=lambda x: (kagi(x), x["hi"]), reverse=True):
            g.setdefault(nendo(x["hi"]), []).append(x)
        ran = collections.OrderedDict((k, []) for k in ("ippan", "shitsugi", "hoka"))
        for rows in g.values():
            iq, sq, hoka = {}, {}, collections.Counter()
            for x in rows:
                if x["toi"].startswith("iq:"):
                    iq.setdefault(self.D.shitsumon_no(x), x)
                elif x["toi"].startswith("sq:"):
                    sq.setdefault(tuple(self.D.gian_narabi(x)), set()).add(x["toi"])
                else:
                    hoka[self.shurui(x)] += 1
            li = []
            for k, x in iq.items():
                p = x["hi"].split("-")
                d = hi(x["hi"]) if int(p[1]) < 4 else hi(x["hi"]).partition("年")[2]          # 1月から3月は、年度の数の翌年なので、年を付ける
                li.append("　".join(y for y in (d, self.D.shitsumon_mei(k), self.hito_na(self.D.hatsugen("sp:" + k[0]))) if y))
            ran["ippan"].append(li)
            ran["shitsugi"].append(["　".join(y for y in ("、".join(t) if len(t) <= MISERU_GIAN else f'{self.K.B("rg-gian")} {len(t)}',
                                                          self.K.B("gamen-kazu-shitsumon", n=len(v))) if y) for t, v in sq.items()])
            ran["hoka"].append([f"{t} {hoka[t]}" for t in [self.K.B("rg-iinkai")] + [self.K.D("経過の種類", y) for y in self.K.data["経過の種類"]] if hoka[t]])
        na = dict(ippan=self.b("mcp-issue-ippan"), shitsugi=self.b("mcp-issue-shitsugi"), hoka=self.b("sagasu-sonota"))
        ks = [k for k in ran if any(ran[k])]
        th = f'<th scope="col" class="rg-kn-n">{self.b("gamen-insatsu-nen")}</th>' + "".join(f'<th scope="col" class="rg-kn-{k}">{na[k]}</th>' for k in ks)
        tr = "".join(self.kwake(f"nendo:{n}", len(ks) + 1, f'<th scope="row" class="rg-kn-n"><div>{E(y) or self.b("gamen-insatsu-nashi")}</div></th>'
                                + "".join(f'<td class="rg-kk rg-kn-{k}"></td>' for k in ks),
                                '<td class="rg-kk"></td>' + "".join(f'<td data-d>{"".join(f"<p>{E(t)}</p>" for t in ran[k][n])}</td>' for k in ks)) for n, y in enumerate(g))
        return self.waku_kami(midashi, f'<table class="rg-kt rg-kt-nendo"><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table>')

    def kami_gyo(self, x):
        """経過の1行：種類、要約（質問と答弁を分ける）と引用、日と、質問項目か議案の名前と、質問した議員と、答弁した人（画面の行に出しているもの）。"""
        D, B = self.D, self.K.B
        ms = x["moto"].split(",")
        hs = [D.hatsugen(m) for m in ms if m.startswith("sp:")]
        ue = "　".join(([hi(x["hi"])] if x["hi"] else []) + ([self.K.D("討論の賛否", x["sanpi"])] if x["sanpi"] else []) + [self.K.D("経過の印", s) for s in x["shirushi"].split(";") if s])
        li, yaku = [ue], ""
        if x["toi"]:
            t, iin = D.hatsugen("sp:" + x["toi"][3:]), x["toi"].startswith("sp:")
            if x["toi"].startswith("iq:"):
                li.append(D.shitsumon_mei(D.shitsumon_no(x)))
            elif not iin:
                g = D.gian_narabi(x)
                li += g if len(g) <= MISERU_GIAN else [f'{B("rg-gian-taisho")}（{len(g)}）']
            li.append(f'{B("gamen-role-toi")} {B("rg-iin") if iin else self.hito_na(t)}')
            kotae = "、".join(dict.fromkeys(self.hito_na(h) for h in hs if not h["giin"]))
            li.append(f'{B("rg-hokoku")} {hi(hs[0]["x"]["date"])}　{self.hito_na(hs[0])}' if iin else f'{B("gamen-role-kotae")} {kotae or B("rg-kotae-nashi")}')
            yaku = B(D.inyo_midashi(x))
        else:
            li += [x["shutai"], D.gian_mei(*x["gian"][3:].split("/")) if x["gian"] else ""]
            if hs:
                d = hs[0]["x"]["date"]
                li.append("　".join([f'{B("rg-nobeta")} ' + "、".join(dict.fromkeys(self.hito_na(h) for h in hs)), re.sub("会議録$", "", hs[0]["x"]["meeting"])] + ([hi(d)] if d != x["hi"] else [])))
            li += dict.fromkeys(self.shiryo_na(D.shiryo(m)) for m in ms if not m.startswith("sp:"))      # 版の違う資料で、名前とページが同じものは、1回だけ書く
        y = re.sub(r"(?:(?<=。)|^)((?:質問|再質問|答弁)(?:（[^（）]*）)?：)", "\n\\1", hi_bun(x["yoyaku"])).strip("\n").split("\n")
        y = "<br>".join(re.sub(r"^((?:質問|再質問|答弁)(?:（[^（）]*）)?)：", r"<b>\1</b>：", E(t)) for t in y)
        q = ""
        if x["inyo"]:
            q = (f'<div class="rg-kq"><p class="rg-ks">{E(yaku or B("rg-inyo"))}</p><blockquote>{E(modosu(x["inyo"]).replace(chr(10), ""))}</blockquote>'
                 + (f'<p class="rg-ks">{E(self.K.D("引用の字の種類", x["inyo_shu"]))}</p>' if x["inyo_shu"] in self.K.data["引用の字の種類"] else "") + "</div>")
        return (f'<tr data-k="{x["_q"]}"><th scope="row">{E(self.shurui(x))}</th><td><div data-d class="rg-ky">{y}</div>{self.kchu(x["yoyaku_jotai"])}{q}</td>'
                f'<td data-d class="rg-km">{"<br>".join(E(t) for t in li if t)}</td></tr>')

    def kami_keika(self, midashi):
        """論点ごとの枠。論点の並びと番号は、論点の一覧と同じ。論点の無いページは、1つの枠にする。"""
        g = group(self.k, "naka")
        h = ""
        for n, i in enumerate(self.naka_jun() if self.naka else [""], 1):
            if g.get(i):
                rows = sorted(sorted(g[i], key=lambda x: x["moto"]), key=lambda x: x["hi"], reverse=True)
                m = f"({n})　{self.namae(i)}" if i else self.b("rg-hoka") if self.naka else self.b("rg-keika")
                h += self.waku_kami(m, f'<table class="rg-kt rg-kt-keika"><tbody>{"".join(self.kami_gyo(x) for x in rows)}</tbody></table>',
                                    "　".join(f"{a} {c}" for a, c in self.kazoe(rows)))
        return h

    def kami_gun(self, g, hoka):
        """論点ごとの小見出し。論点の無いページでは、出さない。"""
        return [((self.namae(n) if n else hoka) if self.naka else "", rows) for n, rows in g]

    def kami_yoin(self, midashi):
        gun = [(n, [(x["_q"], [(E(hi_bun(x["yoin"])) + self.kchu(x["yoin_jotai"]), 0), (self.kmoto(x["moto"]), 1)]) for x in rows]) for n, rows in self.yoin_jun()]
        return self.waku_kami(midashi, self.khyo("rg-kt-2", [self.b("rg-yoin"), self.b("rg-suji-dare")], self.kami_gun(gun, self.b("rg-hoka"))))

    def kami_suji(self, midashi):
        nashi, K = self.b("gamen-insatsu-nashi"), self.K
        gun = []
        for n, rows in self.suji_jun():
            out = []
            for x in rows:
                t = self.D.kankei(x)
                m = [E(t)] if t else []
                if x["genten"] and x["genten"] != x["moto"]:
                    m += [E(self.shiryo_na(self.D.jigyo(y)["shiryo"] if y.split(":")[0] in ("node", "hj", "hz") else self.D.shiryo(y))) for y in x["genten"].split(",")]
                m += [self.b("rg-suji-ato")] if x["ato"] else []
                kj = "、".join(E(x[c]) for c in ("kubun", "jiten") if x[c])
                out.append((x["_q"], [(E(x["komoku"]), 0), (kj or nashi, 1), (E(x["atai"]), 0), (E(x["shurui"]) or nashi, 1),
                                      ("<br>".join([self.kmoto(x["moto"])] + m) + self.kchu(x["yomi"]), 1)], self.kinyo(x) + self.kaki(x).replace("ln-hosoku", "rg-ks")))
            gun.append((n, out))
        head = [E(K.T("施設の記録 aspect")), f'{E(K.T("施設の記録 kind"))}・{self.b("kisai-shihyo-ran-jiten")}', self.b("kisai-shihyo-ran-suchi"), E(K.T("事項の表 shurui")),
                f'{self.b("rg-suji-dare")}・{E(K.T("資料の一覧の表 namae と、shiryo のページ"))}']
        return self.waku_kami(midashi, self.khyo("rg-kt-suji", head, self.kami_gun(gun, self.b("rg-suji-hoka"))))

    def kami_korekara(self, midashi):
        """文の下に、画面と同じ、時期と、その後を、あるときだけ添える。"""
        def sue(x):
            h = f'<p class="rg-ks">{self.b("hyo-jiki")}：{E(x["jiki"])}</p>' if x["jiki"] else ""
            return h + (f'<p class="rg-ks">{self.b("rg-sonogo")}：{E(hi_bun(x["sonogo"]))}</p>{self.kchu(x["sonogo_jotai"])}' if x["sonogo"] else "")
        gun = [(E(self.K.D("これからの区分", k)), [(x["_q"], [(E(hi_bun(x["nani"])) + self.kchu(x["nani_jotai"]) + sue(x), 0), (self.kmoto(x["moto"]), 1)]) for x in rows])
               for k, rows in self.korekara_jun()]
        return self.waku_kami(midashi, self.khyo("rg-kt-2", [midashi, self.b("rg-suji-dare")], gun))

    def kami_yosan(self, midashi):
        h = ""
        for m, gk, rows in self.yosan_jun():
            r = [(x["_q"], [(E(v["nendo"]), 1), (E(v["name"]) + (f'<br><span class="rg-ks">{E(v["kubun"])}</span>' if v["kubun"] else ""), 0), (E(v["gaku"]), 0),
                            ((E(v["kai"]) + "<br>" if v["kai"] else "") + E(self.shiryo_na(v["shiryo"])), 1)]) for x, v in rows]
            h += self.khyo("rg-kt-yosan", [self.b("gamen-insatsu-nen"), self.b("rg-yosan-jigyo"), gk, E(self.K.T("資料の一覧の表 namae と、shiryo のページ"))], [(m, r)])
        return self.waku_kami(midashi, h)

    def kami_kisai(self, midashi):
        def q(x):
            return f'<div class="rg-kq">{self.kinyo(x)}{self.kaki(x).replace("ln-hosoku", "rg-ks")}</div>' if x["inyo"] else ""
        rows = [(x["_q"], [("<br>".join(E(self.shiryo_na(self.D.shiryo(m))) for m in x["moto"].split(",")), 1), (E(hi_bun(x["naiyo"])) + self.kchu(x["naiyo_jotai"]) + q(x), 0)])
                for x in self.kisai_jun()]
        return self.waku_kami(midashi, self.khyo("rg-kt-3", [E(self.K.T("資料の一覧の表 namae と、shiryo のページ")), self.b("rg-youyaku")], [("", rows)]))

    def kami_shiteki(self, midashi):
        """長い引用は、紙の途中で切ってよい。続きの紙に、資料の名前と、ページと、欄の名前が、くり返して出る。欄の名前が次の行に重ならないように、切れ目の前と後に、
        欄の名前の行の数（少なくとも NOKOSU_GYO）だけ、引用の行を残し、それだけの行の無い引用は、切らない。"""
        h = ""
        for doc, r in self.shiteki_jun():
            tr = ""
            for x, y in r:
                na = "　".join(t for t in (y["ran"], y["tori"]) if t)
                n, t = max(NOKOSU_GYO, -(-len(na) // RAN_JI)), y["ji"].replace(chr(10), "")
                p, inyo = self.b("page", n=y["page"]), f'<blockquote>{E(t)}</blockquote>{self.kchu(x["yomi"])}'
                if len(t) < 2 * n * INYO_JI:
                    tr += (f'<tr class="rg-kf rg-kirazu"><td><table><tbody><tr data-k="{x["_q"]}"><td data-d class="rg-ks">{p}</td><td data-d class="rg-ks">{E(na)}</td>'
                           f'<td data-d>{inyo}</td></tr></tbody></table></td></tr>')
                    continue
                tr += self.kwake(x["_q"], 1, f'<td data-d class="rg-ks"><div>{p}</div></td><td data-d class="rg-ks"><div>{E(na)}</div></td><td class="rg-kk"></td>',
                                 f'<td class="rg-kk"></td><td class="rg-kk" data-ran="{E(na)}" style="--n:{n}"></td>'
                                 f'<td data-d style="orphans:{n};widows:{n}">{inyo}</td>')
            h += (f'<tr class="rg-kf"><td colspan="3"><table><thead><tr class="rg-kg"><th scope="rowgroup">{M(self.D.doc[doc]["title"])}<span class="rg-ks">　{E(hi(r[0][1]["hi"]))}</span></th></tr></thead>'
                  f'<tbody>{tr}</tbody></table></td></tr>')
        th = "".join(f'<th scope="col">{a}</th>' for a in (E(self.K.T("資料の一覧の表 namae と、shiryo のページ")), self.b("rg-ran"), self.b("rg-inyo")))
        return self.waku_kami(midashi, f'<table class="rg-kt rg-kt-shiteki"><thead><tr>{th}</tr></thead><tbody>{h}</tbody></table>')

    def kami_onaji(self, midashi):
        rows = [(f"onaji:{i}", [(E(self.D.name(i)), 0), (E(hi(d)), 1)]) for i, d in self.onaji()]
        return self.waku_kami(midashi, self.khyo("rg-kt-2", [self.b("rg-page"), self.b("rg-t-hi")], [("", rows)]))

    def kami_ran(self, s):
        """紙の領域の欄の並び：印刷する欄を選ぶ画面のチェックの行の、id、名前、数、「引用も出す」を置くか。s は、このページの画面の欄 id → (見出し, 数)。"""
        out = [dict(i="s-setsumei", midashi=self.b("rg-kami-setsumei") if self.naka else s["s-setsumei"][0], kazu="", inyo=False)]
        if self.k:
            out += [dict(i="s-nendo", midashi=self.b("rg-kami-nendo"), kazu="", inyo=False),
                    dict(i="s-keika", midashi=self.b("rg-insatsu-keika").split("／")[0], kazu="", inyo=any(x["inyo"] for x in self.k))]
        return out + [dict(i=i, midashi=t, kazu=n, inyo=False) for i, (t, n) in s.items() if i not in HIRAKU]

    def kami(self, ran, hiraku):
        """紙の領域。初めのチェックの形にしておき（スクリプトが動かないとき）、スクリプトが、選んだ欄に合わせて直す。hiraku は、画面で初めに開いている欄。"""
        h, hani = "", []
        for x in ran:
            deru = x["i"] in KAMI_HAJIME or x["i"] in hiraku
            hani += [x["midashi"]] if deru else []
            h += f'<div data-kami="{x["i"]}"{"" if deru else " class=ln-pr-off"}>{getattr(self, "kami_" + x["i"][2:])(x["midashi"])}</div>'
        a, z = (E(t) for t in self.K.B("gamen-insatsu-hanni", bun="\0").split("｜"))
        keika = self.b("rg-insatsu-keika").split("／")
        rows = [(a, z.replace("\0", f'<span class="rg-hanni" data-nashi="{keika[0]}" data-inyo="{keika[1]}">{"、".join(hani)}</span>')),
                self.K.B("gamen-insatsu-kakunin-gyo").split("｜")]
        s, d = self.sakusei_hi()
        rows.append((s, f"{E(d)}　{M(self.i + '.html')}"))
        return f'\n<div class="ln-pr rg-kami">{self.kami_atama()}{h}{gamen.insatsu_owari(self.K, rows, hi=False)}</div>'

    def tsukuru(self):
        D, i = self.D, self.i
        # (領域の id, 見出し, 行があるか, 中身を作る関数)。このページについては、状態の数を数え終わってから作る
        s = [("s-setsumei", E(self.K.T("項目の表 nani")), True, self.setsumei),
             ("s-keika", self.b("rg-keika"), self.k or self.naka, self.keika_html),
             ("s-yoin", self.b("rg-yoin"), D.yoin[i], self.yoin_html),
             ("s-suji", self.b("kisai-shihyo-ran-suchi"), D.suji[i], self.suji_html),
             ("s-korekara", self.b("rg-korekara"), D.korekara[i], self.korekara_html),
             ("s-yosan", E(self.K.T("資料の一覧の表 shurui が「yosan」")), D.yosan[i], self.yosan_html),
             ("s-kisai", self.b("rg-kisai"), D.kisai[i], self.kisai_html),
             ("s-shiteki", self.b("rg-shiteki"), D.shiteki[i], self.shiteki_html),
             ("s-onaji", self.b("rg-onaji-toi"), self.onaji(), self.onaji_html),
             ("s-about", self.b("gamen-about"), True, self.about)]
        mijikai = {"s-shiteki": self.b("rg-shiteki-m"), "s-onaji": self.b("rg-page")}
        honbun, menu = "", []
        s = [x for x in s if x[2]]
        # 経過の行が無いページは、説明の次の欄を開いておく
        hiraku = HIRAKU + (() if self.k else (next((a for a, *_ in s if a != HIRAKU[0]), ""),))
        for n, (a, t, _, f) in enumerate(s):
            naka = f()          # 欄の数は、中身を作ったあとに決まる
            kz = "" if a in ("s-setsumei", "s-keika", "s-about") else self.kazu[a[2:]]
            if a not in HIRAKU:
                naka += self.owari(tsugi=s[n + 1][:2] if n + 1 < len(s) else None)
            sosa = self.zen() if a == "s-keika" and 'class="rg-ron"' in naka else ""
            honbun += sec(a, t, naka, kz, sen=a != "s-keika", tojiru=None if a in HIRAKU else a not in hiraku, sosa=sosa)
            menu.append(self.about_menu() if a == "s-about" else koumoku_menu(a, t, (len(self.naka) or "") if a == "s-keika" else kz, mijikai.get(a, "")))
        ran = self.kami_ran({a: (t, "" if a in HIRAKU else self.kazu[a[2:]]) for a, t, *_ in s if a != "s-about"})
        return self.waku(D.name(i), self.atama(ran), menu, honbun, kami=self.kami(ran, hiraku), naka=self.naka_narabi())

    def naka_narabi(self):
        """欄の帯の、論点の並び → [(行き先の id, 名前の HTML)]。並びは経過の欄と同じ。"""
        return [(f"n-{n}", self.namae(n)) for n in self.naka_jun() if n]


class Shitsumon(Page):
    """質問項目のページ1つ：質問した議員、日、会議、取り上げられた事業・制度と論点、質問と答弁、同じ議員の同じ日のほかの質問項目。"""

    SHIRUSHI_E = False

    def __init__(self, D, k):
        Buhin.__init__(self, D)
        self.k, self.seg = k, D.seg[k[0]]
        self.jotai = collections.defaultdict(collections.Counter)
        self.g = collections.OrderedDict()        # 事業・制度 → 論点 → 経過の行。並びは、会議録の中の順
        for x in sorted(D.shitsumon[k], key=lambda x: (D.hatsugen(x["moto"].split(",")[0])["sid"], int(x["moto"].split(",")[0].partition("/")[2].split("-")[0] or 0))):
            self.g.setdefault(x["ronten"], collections.OrderedDict()).setdefault(x["naka"], []).append(x)

    def toriage(self):
        h = ""
        for i, naka in self.g.items():
            li = "".join(f'<li><a href="{i}.html#n-{n or "hoka"}">{self.namae(n) if n else self.b("rg-hoka")}</a></li>' for n in naka if self.D.naka.get(i))
            h += f'<li><a href="{i}.html">{self.namae(i)}</a>{f"<ul>{li}</ul>" if li else ""}</li>'
        return f'<ul class="rg-toriage">{h}</ul>'

    def gikai(self):
        h = ""
        for i, naka in self.g.items():
            h += f'<h3 class="rg-h3">{self.namae(i)}</h3>'
            for n, rows in naka.items():
                if self.D.naka.get(i):
                    h += f'<p class="rg-ko">{self.namae(n) if n else self.b("rg-hoka")}</p>'
                h += "".join(self.toi_card(x, False) for x in rows)
        return h

    def hoka(self):
        """同じ議員の、同じ日の、ページのあるほかの質問項目。"""
        s = self.D.seg
        ks = [k for k in self.D.shitsumon if k != self.k and (s[k[0]]["date"], s[k[0]]["member"]) == (self.seg["date"], self.seg["member"])]
        return "".join(f'<li><a href="{shitsumon_file(k)}">{M(self.shitsumon_ji(k))}</a></li>' for k in ks)

    def tsukuru(self):
        t = self.D.hatsugen("sp:" + self.k[0])
        dai, hoka = self.shitsumon_ji(self.k), self.hoka()
        crumb = self.crumb_html(self.crumb() + [f'<li><span>{self.b("gamen-t-crumb")}</span></li>'])
        kaigi = re.sub("会議録$", "", t["x"]["meeting"])
        atama = (crumb + self.dai(M(dai), shitsumon_file(self.k), dai)
                 + dl([(self.b("rg-t-giin"), self.hito(t)), (self.b("rg-t-hi"), E(hi(self.seg["date"]))), (self.b("rg-t-kaigi"), M(kaigi))]))
        s = [("s-toriage", self.b("rg-t-toriage"), self.toriage()), ("s-gikai", self.b("gamen-waku-gikai-m"), self.gikai())]
        if hoka:
            s.append(("s-hoka", self.b("rg-t-hoka"), f'<ul class="rg-toriage">{hoka}</ul>'))
        s.append(("s-about", self.b("gamen-about"), dl([self.K.gyo("rg-t-ai"), self.K.gyo("rg-ab-inyo")])))
        mijikai = {"s-toriage": self.b("rg-page"), "s-hoka": self.b("gamen-t-qno")}
        menu = [self.about_menu() if a == "s-about" else koumoku_menu(a, b, mijikai=mijikai.get(a, "")) for a, b, _ in s]
        return self.waku(dai, atama, menu, "".join(sec(a, b, c) for a, b, c in s))


class Mae(Page):
    """前の ID からの案内のページ1つ：前の論点の名前と ID、移った先（事業・制度のページと、その中の論点か、計画の行の欄）へのリンク。"""

    def __init__(self, D, i):
        Buhin.__init__(self, D)
        self.i, self.rows = i, D.mae[i]
        self.jotai = collections.defaultdict(collections.Counter)
        self.bun = {self.K.data["移った先の分け方"].get(x["wake"], "rg-mae-saki") for x in self.rows}
        if len(self.bun) != 1:
            tomeru(f"前の ID の移った先の分け方が、2つ以上ある（{i}）")
        self.bun = self.bun.pop()

    def saki(self, x):
        """移った先の行 → [(事業・制度の ID, その中の行き先の id, 行き先の名前の HTML)]。行き先がページの全体のときは、id は空。"""
        s = x["saki"]
        if self.bun == "rg-mae-kisai":
            if not self.D.kisai.get(s):
                tomeru(f"移った先のページに、計画の行の欄が無い（{self.i} {s}）")
            return [(s, "s-kisai", self.b("rg-kisai"))]
        out = [(s, "", "")] if s in self.D.page else [(u, f"n-{s}", self.namae(s)) for u in self.D.page if s in self.D.naka.get(u, [])]
        if not out:
            tomeru(f"移った先のページが無い（{self.i} {s}）")
        return out

    def ichiran(self):
        g = collections.OrderedDict()        # 事業・制度 → 中の行き先。並びは、表の順
        for x in self.rows:
            for u, a, na in self.saki(x):
                g.setdefault(u, []).extend([(a, na)] if a else [])
        self.namae_id = [self.i, *g, *(x["saki"] for x in self.rows)]
        h = ""
        for u, v in g.items():
            li = "".join(f'<li><a href="{u}.html#{a}">{na}</a></li>' for a, na in v)
            h += f'<li><a href="{u}.html">{self.namae(u)}</a>{f"<ul>{li}</ul>" if li else ""}</li>'
        return f'<ul class="rg-toriage">{h}</ul>'

    def riyu(self):
        """新しい版に無い論点の、理由（表の注の字のまま）。"""
        self.namae_id = [self.i]
        if len(self.rows) != 1 or self.rows[0]["saki"] or not self.rows[0]["chu"]:
            tomeru(f"新しい版に無い論点の理由が、表に無い（{self.i}）")
        return f'<p>{M(self.rows[0]["chu"])}</p>'

    def tsukuru(self):
        na, nashi = self.D.name(self.i), self.bun == "rg-mae-nashi"
        atama = (self.crumb_html(self.crumb()) + f'<p class="ln-hosoku">{self.b("rg-mae-dai")}</p>' + self.dai(M(na), mae_file(self.i), na)
                 + f'<p class="ln-hosoku">{self.b("gamen-id-gyo", id=self.i)}</p>')
        naka = self.riyu() if nashi else self.ichiran()
        for n in dict.fromkeys(self.namae_id):
            self.jotai["namae"][self.D.name_jotai(n)] += 1
        about = dl([self.K.gyo("gamen-ab-ch-3" if nashi else "gamen-ab-ch-1")]) + self.yomikata()
        return self.waku(na, atama, [], sec("s-saki", self.b(self.bun), naka) + sec("s-about", self.b("gamen-about"), about))


# ---- 分野の一覧とトップページ ----

class Ichiran(Buhin):
    def __init__(self, D):
        super().__init__(D)
        self.oku = {i: D.oku(i) for i in D.page}
        self.new = {i: max((x["hi"] for x in D.keika[i]), default="") for i in D.page}

    def gyo(self, i):
        """一覧の中の、事業・制度1つ。"""
        D = self.D
        nk = D.naka.get(i, [])
        li = ""
        if nk:
            li = f'<ul class="rg-nakamei">{"".join(f"<li>{M(D.name(x))}</li>" for x in nk)}</ul>'
            li = (f'<details class="ln-more">{self.maru("rg-naka-ichiran", n=len(nk))}<p class="ln-hosoku ln-printonly">{self.b("rg-ronten")}</p>{li}</details>' if len(nk) > MISERU_NAKA
                  else f'<p class="ln-hosoku">{self.b("rg-ronten")}</p>{li}')
        return (f'<div class="rg-gyo"><h3 class="rg-h3n"><a href="{i}.html">{M(D.name(i))}</a></h3><p class="ln-hosoku">'
                f'{self.kazu_gyo(D.keika[i], len(nk))}</p><p>{M(hi_bun(bun_wakeru(D.page[i]["setsumei"])[0]))}</p>{li}</div>')

    def narabi(self, ids):
        return sorted(ids, key=lambda i: self.new[i], reverse=True)

    def about(self):
        return sec("s-about", self.b("gamen-about"), dl([self.K.gyo("rg-ichiran-narabi"), (self.b("rg-kazu"), self.b("rg-kazu-chui")), self.K.gyo("rg-ichiran-ai")]))

    def tsukuru(self, dai, atama, s, waku, mijikai=None, kihon=()):
        """s は [(id, 見出し, 事業・制度の ID の並び)]。waku は数の枠の [(名前, 数)]。mijikai は、欄の帯の短い名前（id → HTML）。kihon は、
        ページの頭の一覧に出す基本施策（s と同じ形）。"""
        w = "".join(f'<li><a href="#{s[0][0] if s else "s-about"}"><span class="l">{a}</span><span class="v">{v}</span></a></li>' for a, v in waku if v)
        honbun = "".join(sec(a, t, self.tatamu([self.gyo(i) for i in ids], MISERU_ICHIRAN), len(ids)) for a, t, ids in s) + self.about()
        li = "".join(f'<li><a href="#{a}">{t}</a><span class="ln-hosoku">{len(ids)}</span></li>' for a, t, ids in kihon)
        k = f'<nav class="rg-kihon" aria-labelledby="kihon-h"><p class="ln-hosoku" id="kihon-h">{self.b("rg-kihon")}</p><ul class="rg-list">{li}</ul></nav>' if li else ""
        return self.waku(dai, atama + (f'<ul class="ln-kazu ln-waku rg-matome">{w}</ul>' if w else "") + k,
                         [koumoku_menu(a, t, len(ids), (mijikai or {}).get(a, "")) for a, t, ids in s] + [self.about_menu()], honbun)

    def n_naka(self, ids):
        """一覧の中の論点の数（同じ論点は1つと数える）。"""
        return len({n for i in ids for n in self.D.naka.get(i, [])})

    def bunya(self, no):
        nm, shisaku = self.D.bunya[no]
        ids = [i for i in self.D.page if any(o[0] == no for o in self.oku[i])]
        s = [(kihon_id(a), M(a + n), self.narabi(i for i in ids if no + a in self.oku[i])) for a, n in shisaku]
        s.append(("k-hoka", self.b("rg-bunya-hoka"), self.narabi(i for i in ids if no in self.oku[i])))
        s = [x for x in s if x[2]]
        h = self.crumb_html(self.crumb(no, naka=True)) + self.dai(M(f"{no}　{nm}"), bunya_file(no), f"{no}　{nm}")
        kihon = [x for x in s if x[0] != "k-hoka"]
        mijikai = {kihon_id(a): M(a) for a, _ in shisaku} | {"k-hoka": self.b("sagasu-sonota")}
        return self.tsukuru(f"{no} {nm}", h, s, [(self.b("rg-page"), len(ids)), (self.b("rg-ronten"), self.n_naka(ids)), (self.b("rg-kihon"), len(kihon))], mijikai, kihon)

    def nashi_ids(self):
        return [i for i in self.D.page if not self.oku[i]]

    def nashi(self):
        ids, t = self.narabi(self.nashi_ids()), self.K.B("rg-bunya-nashi")
        return self.tsukuru(t, self.crumb_html(self.crumb()) + self.dai(E(t), NASHI, t), [("k-hoka", self.b("rg-page"), ids)],
                            [(self.b("rg-page"), len(ids)), (self.b("rg-ronten"), self.n_naka(ids))])

    def top(self):
        D = self.D
        hashira = "".join(
            f'<div class="ln-ihashira p{h}"><h3><span class="no">{h}</span>{M(n)}</h3><ul class="ln-ibunya">'
            + "".join(f'<li><a class="pm p{h}" href="{bunya_file(no)}">{M(f"{no} {D.bunya[no][0]}")}</a></li>' for no in D.bunya if D.hashira[no] == h)
            + "</ul></div>" for h, n in D.hashira_mei.items())
        nashi = f'<p class="rg-inashi"><a href="{NASHI}">{self.b("rg-bunya-nashi")}</a></p>' if self.nashi_ids() else ""
        body = f'<div class="ln-iview">{sec("s-bunya", self.b("gamen-i-bunya"), hashira + nashi)}{self.thema_iriguchi()}{shirushi_iriguchi(self)}</div>'
        atama = (f'<h1 class="ln-title">{self.b("gamen-i-dai")}</h1><p class="ln-ibun">{self.b("gamen-i-bun")}</p>{gamen.kensaku_form(self.K, "q")}'
                 + self.rei())
        return self.waku(self.K.B("gamen-i-title"), atama, [], body, kensaku=False)

    def thema_iriguchi(self):
        """トップページの「テーマのまとめ」の欄：テーマのページへのリンク。"""
        li = "".join(f'<li><a href="{i}.html">{M(self.D.name(i))}</a></li>' for i in self.D.thema)
        return sec("s-thema", self.b("rg-th-matome"), f'<ul class="rg-ie">{li}</ul>') if li else ""

    def rei(self):
        """検索の例の行と、論点の ID でも検索できることの行。"""
        a = "".join(f'<a href="{SAGASU}#q={urllib.parse.quote(q)}">{E(t)}</a>' for t, q in gamen.rei(self.K))
        return f'<p class="ln-irei"><span>{self.b("sagasu-rei")}</span>{a}</p><p class="ln-hosoku ln-irei-id">{self.b("sagasu-rei-id")}</p>'

    # ---- 検索 ----

    def sagasu(self, js):
        """検索のページ。結果は、スクリプト（js）が、言葉（js の K["…"] の行）と、異体字の表と同じ意味の言葉の表
        （会議録の検索の辞書。旧版の検索と同じ）と、別のファイルのデータから作る。"""
        K = {k: self.K.ji(k) for k in dict.fromkeys(RE_JS_KEY.findall(js))}
        K["setsumei"] = self.K.T("項目の表 nani")
        J = dict(v=self.D.inp.read_json(HS, "dict/variants.json"), s=self.D.inp.read_json(HS, "dict/synonyms.json"))
        ji = json.dumps(dict(K=K, f=SAGASU_DATA, J=J), ensure_ascii=False).replace("<", "\\u003c")
        crumb = self.crumb_html(self.crumb() + [f'<li><span id="k-crumb">{self.b("sagasu-title")}</span></li>'])
        atama = (f'{crumb}{gamen.kensaku_form(self.K, "q", form_id="f")}<h1 class="ln-title" id="k-dai" tabindex="-1">{self.b("sagasu-title")}</h1>'
                 f'<p class="ln-hosoku" id="k-narabi" hidden>{self.b("sagasu-kz-narabi")}</p>')
        howto = dl([self.K.gyo("sagasu-howto-nyuryoku"), self.K.gyo("rg-sagasu-hani"), self.K.gyo("sagasu-howto-hyoki"),
                    self.K.gyo("sagasu-howto-id")])
        body = (f'<div id="k-hajime" class="rg-kekka"><p>{self.b("sagasu-annai")}</p>{self.rei()}</div><div id="k-kekka" class="rg-kekka" aria-live="polite" hidden></div>'
                f'<details class="ln-more rg-howto"><summary>{self.b("sagasu-q-setsumei-sum")}</summary>{howto}</details>{shirushi_iriguchi(self)}')
        return self.waku(self.K.B("sagasu-title"), atama, [], body, kensaku=False,
                         owari=f'<script type="application/json" id="k-data">{ji}</script><script src="{SAGASU_JS}"></script>')

    def sagasu_data(self):
        """検索するデータ：P=事業・制度と、終わりにテーマ [ID, 名前, 説明]、N=論点 [P の番号, ID, 名前]、R=経過の行 [P の番号, N の番号（論点に付かない行は -1）,
        ID, 日, 要約, 引用]、M=前の論点 [ID, 名前]。R は新しい順。gzip で縮めて base64 にし、スクリプトの形にする（file:// で開いても読めるようにするため）。"""
        D = self.D
        page = D.page | D.thema
        P = [[i, D.name(i), hi_bun(x["setsumei"])] for i, x in page.items()]
        pn = {x[0]: n for n, x in enumerate(P)}
        N = [[pn[i], n, D.name(n)] for i in page for n in D.naka.get(i, [])]
        nn = {(P[x[0]][0], x[1]): n for n, x in enumerate(N)}
        rows = sorted(sorted((x for v in D.keika.values() for x in v), key=lambda x: x["id"]), key=lambda x: x["hi"], reverse=True)
        R = [[pn[x["ronten"]], nn[x["ronten"], x["naka"]] if x["naka"] else -1, x["id"], hi(x["hi"]) if x["hi"] else "", hi_bun(x["yoyaku"]),
              modosu(x["inyo"]).replace("\n", "")] for x in rows]
        b = json.dumps(dict(P=P, N=N, R=R, M=[[i, D.name(i)] for i in D.mae]), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        return f'window.RG_KENSAKU="{base64.b64encode(gzip.compress(b, compresslevel=9, mtime=0)).decode("ascii")}";\n'


# ---- 印の一覧（新型コロナと物価高騰。docs/design.md 4節の「印の一覧」） ----

def shirushi_iriguchi(B):
    """トップページと検索のページに置く、印の一覧へのリンク。B は Buhin。"""
    return '<ul class="rg-ie">' + "".join(f'<li><a href="{f}">{B.b(dai)}</a></li>' for f, dai in SHIRUSHI_PAGE.values()) + "</ul>"


class ShirushiIchiran(Buhin):
    """経過の行のうち、印が1つ付いたものを、事業・制度をまたいで、日付の順に並べるページ1つ。shirushi は、印の言葉の ID。"""

    def __init__(self, D, shirushi):
        super().__init__(D)
        self.f, self.dai_id = SHIRUSHI_PAGE[shirushi]
        jun = {i: n for n, i in enumerate(D.page)}
        # 日付の古い順。同じ日の同じ事業・制度の行は、続けて並べる
        self.rows = sorted((x for v in D.keika.values() for x in v if shirushi in [self.K.data["経過の印"][s] for s in x["shirushi"].split(";") if s]),
                           key=lambda x: (x["hi"], jun[x["ronten"]], x["moto"], x["id"]))
        self.nen = collections.OrderedDict()          # 年度の数 → 行
        for x in self.rows:
            self.nen.setdefault(nendo_su(x["hi"]), []).append(x)

    def shu(self, x):
        """新しい版の種類の言葉。質問と答弁は、質問のまとまりの ID の頭の字で分ける（事業・制度のページの行と同じ）。"""
        if x["shu"] not in SHITSUMON:
            return E(self.K.D("経過の種類", x["shu"]))
        return self.b({"iq": "mcp-issue-ippan", "sq": "mcp-issue-shitsugi", "sp": "rg-iinkai"}[x["toi"][:2]])

    def gyo(self, x):
        """1行：日、種類、事業・制度の名前（そのページの、その行へのリンク）、要約。"""
        return (f'<li class="rg-ichigyo" data-k="{x["id"]}"><p class="rg-hi ln-hosoku"><span class="rg-ihi">{E(hi(x["hi"]))}</span><span class="ln-qshu">{self.shu(x)}</span>'
                f'<a href="{x["ronten"]}.html#{x["id"]}">{M(self.D.name(x["ronten"]))}</a></p><p>{M(hi_bun(x["yoyaku"]))}</p></li>')

    def tsuki(self, rows):
        """年度の欄の中：月ごとの行（論点の行と同じ部品。月の名前と、行の数）。開いた中は、日付の順。日の無い行は、月の初めに来る。"""
        g = collections.OrderedDict()
        for x in rows:
            g.setdefault(x["hi"][:7], []).append(x)
        return '<div data-jun>' + "".join(
            f'<details class="rg-naka" id="{tsuki_id(d)}"><summary><h3>{E(hi(d))}</h3><span class="ln-hosoku"><span>{len(v)}</span></span></summary>{self.sosa(ronten=False)}'
            f'<div class="rg-nakain"><ul class="rg-ichi" data-jun>{"".join(self.gyo(x) for x in v)}</ul>{self.hari(E(hi(d)), ronten=False)}{self.owari()}</div></details>'
            for d, v in g.items()) + "</div>"

    def atama(self, hiraku):
        a, z = self.rows[0]["hi"][:7], self.rows[-1]["hi"][:7]
        w, s = (self.b("kikan", a=hi(a, x), z=hi(z, x)) for x in (False, True))
        li = "".join(f'<li><a href="#{hiraku}"><span class="l">{t}</span><span class="v">{n:,}</span></a></li>'
                     for t, n in ((self.b("rg-keika"), len(self.rows)), (self.b("rg-page"), len({x["ronten"] for x in self.rows}))))
        li += (f'<li class="rg-kikan"><a href="#{hiraku}"><span class="l">{self.b("rg-kikan")}</span><span class="v">{w}</span>'
               f'<span class="rg-seireki">{s}</span></a></li>')
        # 並びの切り替えは、スクリプトが動くときだけ出す
        narabi = "".join(f'<button type="button" aria-pressed="{p}">{self.b(k)}</button>' for k, p in (("rg-furui", "true"), ("rg-atarashii", "false")))
        return (self.crumb_html(self.crumb() + [f"<li><span>{self.b(self.dai_id)}</span></li>"]) + self.dai(self.b(self.dai_id), self.f, self.K.B(self.dai_id))
                + f'<div class="rg-atama"><p class="ln-ibun">{self.b("rg-ichi-narabi")}<br>{self.b("rg-ichi-ai")}</p>'
                f'<ul class="ln-kazu ln-waku rg-waku rg-matome" style="--rg-n:2">{li}</ul></div><div class="rg-narabi" hidden>{narabi}</div>')

    def tsukuru(self):
        ran = [(nendo_id(n), E(nen(n) + "度"), rows) for n, rows in self.nen.items()]
        hiraku = max(ran, key=lambda r: len(r[2]))[0]          # 行のいちばん多い年度だけを開いておく
        h = ""
        for n, (i, t, rows) in enumerate(ran):
            owari = self.owari(tsugi=ran[n + 1][:2] if n + 1 < len(ran) else None)
            owari = owari if "<a " in owari else owari.replace("</div>", "<a hidden></a></div>")      # 新しい順にしたときの、次の欄へのリンクの場所
            h += sec(i, t, self.tsuki(rows) + owari, len(rows), sen=True, tojiru=i != hiraku)
        # 印刷の範囲は、スクリプトが、開いている月の名前か、開いた月が無いときの字（data-nashi）を入れる（空のままなら、行を出さない）
        a, z = self.K.B("gamen-insatsu-hanni", bun="\0").split("｜")
        rows = [(a, E(z).replace("\0", f'<span class="rg-hanni" data-nashi="{self.b("rg-ichi-hanni")}"></span>')), self.K.B("gamen-insatsu-kakunin-gyo").split("｜")]
        return self.waku(self.K.B(self.dai_id), self.atama(hiraku), [koumoku_menu(i, t, len(rows)) for i, t, rows in ran],
                         f'<div class="rg-jun" data-jun data-tsugi="{E(self.K.ji("rg-tsugi"))}">{h}</div>{gamen.insatsu_owari(self.K, rows, hi=False)}')


# ---- 部品の一覧（公開しない。どのページからもリンクしない） ----

def read_buhin(path=bs.DESIGN_PATH):
    """docs/design.md 5節の、新しい版の画面の部品の表 → (5節の名前, クラスの名前 → 部品の欄の字)。"""
    with open(path, encoding="utf-8") as f:
        t = f.read()
    setsu = re.search(r"^## 5\. (.+)$", t, re.M)
    hyo = t[setsu.end():].partition("\n| 部品 | 形 |\n")[2].partition("\n\n")[0] if setsu else ""
    out = {c: m.group(1) for m in re.finditer(r"^\| ([^|]+?) \|", hyo, re.M) for c in re.findall(r"(?:rg|ln)-[a-z0-9-]+", m.group(1))}
    if not out:
        tomeru("docs/design.md 5節の、新しい版の画面の部品の表を読めない")
    return setsu.group(1), out


class BuhinIchiran(Page):
    """部品を1ページに並べたもの。中身は、事業・制度のページを作る関数で作る。部品の名前は、docs/design.md 5節の表から読む。"""

    def madowaku(self, haba, takasa, naka):
        """決まった幅の画面での形（幅の切り替えは画面の幅で決まるので、別の枠の中に出す）。"""
        h = (f'<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8"><title>{haba}px</title><base target="_top"><link rel="stylesheet" href="{CSS_NAME}"></head>'
             f'<body class="ln-rp"><div class="ln-shell">{naka}</div></body></html>')
        return f'<p class="ln-hosoku">{M(f"{haba}px")}</p><div class="ln-hyo-w"><iframe class="rg-mado" title="{haba}px" width="{haba}" height="{takasa}" srcdoc="{E(h)}"></iframe></div>'

    def tsukuru(self):
        dai, mei = read_buhin()
        g = group(self.k, "naka")
        ns = [n for n in self.naka_jun() if n and g.get(n)]
        aku = max(ns[1:], key=lambda n: (bool(self.ikisaki(n)), len(g[n]) > MISERU, -len(g[n])))
        suji = group(self.D.suji[self.i], "naka")
        v = max((n for n in ns if suji.get(n)), key=lambda n: (n == aku, -len(suji[n])))
        toi = next(x for n in ns if n not in (aku, ns[0]) for x in g[n] if x["shu"] in SHITSUMON)
        menu = [koumoku_menu("s-setsumei", E(self.K.T("項目の表 nani"))), koumoku_menu("s-keika", self.b("rg-keika"), len(self.naka)),
                koumoku_menu("s-suji", self.b("kisai-shihyo-ran-suchi"), len(self.D.suji[self.i])),
                koumoku_menu("s-shiteki", self.b("rg-shiteki"), len(self.D.shiteki[self.i]), self.b("rg-shiteki-m")), self.about_menu()]
        toji = "".join(sec(f"rei-{n}", x["midashi"], self.setsumei(), x["kazu"], sen=True, tojiru=n == 1) for n, x in enumerate(menu[2:4], 1))
        owari = "".join(f"<div>{x}</div>" for x in (self.owari(tsugi=(menu[3]["i"], menu[3]["midashi"])), self.owari(True, self.naka_atama(ns[0], g[ns[0]])[:2]))).replace(" hidden>", ">")
        midashi = []
        self.keika_naka(g[ns[0]], "h-" + ns[0], midashi)
        hari = (f'<div class="rg-nakain">{self.hari(self.namae(ns[0]), True, True, "h-" + ns[0], midashi)}</div>').replace('"rg-hariw"', '"rg-hariw rg-deru"').replace(" hidden>", ">")
        modoru = self.ue(True).replace(" hidden>", ">").replace("<span></span>", f"<span>{self.namae(ns[0])}</span>")
        hidari = f'<div class="rg-ron rg-erabu">{self.hidari([self.naka_atama(n, g[n]) for n in ns[:4]])}</div>'.replace("<a ", '<a aria-current="true" ', 1)
        gian = next(x for v in self.D.keika.values() for x in v if x["toi"].startswith("sq:") and len(self.D.gian_narabi(x)) > MISERU_GIAN)
        # (クラスの名前, 線の見出しか, 中身)
        s = [("ln-sech", False, self.setsumei()), ("rg-sen", True, self.setsumei()), ("rg-toji", False, toji), ("rg-naka", False, self.naka_gyo(ns[0], g[ns[0]]) + self.naka_gyo(aku, g[aku], True)),
             ("ln-qa", True, self.toi_card(toi)),
             ("rg-hyo-suji", True, f'<div class="rg-suji">{self.naka_midashi("v", v, "")}{self.suji_hyo(self.D.name(v), suji[v])}</div>'),
             ("rg-mae", True, self.onaji_html()), ("rg-tatami", True, self.koumoku(gian)),
             ("rg-waku", True, self.madowaku(790, 160, f'<div class="ln-page">{self.kazu_waku()}</div>') + self.madowaku(390, 140, f'<div class="ln-page">{self.kazu_waku()}</div>')),
             ("rg-obi", True, "".join(self.madowaku(w, 70, self.obi(menu, self.naka_narabi()).replace("<a ", '<a aria-current="location" ', 1).replace(" hidden>", ">", 1))
                                      for w in (790, 390))),
             ("rg-hidari", True, self.madowaku(1100, 300, hidari)), ("rg-owari", True, self.madowaku(390, 220, owari)),
             ("rg-hari", True, self.madowaku(790, 400, hari) + self.madowaku(390, 400, hari)), ("rg-modoru", True, self.madowaku(390, 90, modoru)), ("rg-ue", True, self.madowaku(390, 90, self.ue()))]
        if [c for c, _, _ in s if c not in mei]:
            tomeru(f"docs/design.md 5節の部品の表に無い部品（{[c for c, _, _ in s if c not in mei]}）")
        honbun = "".join(sec("b-" + c, M(mei[c]), t, sen=sen) for c, sen, t in s)
        h = self.waku(dai, f'<h1 class="ln-title">{M(dai)}</h1>', [koumoku_menu("b-" + c, M(mei[c]), mijikai=M(c)) for c, _, _ in s], honbun)
        ids = set(re.findall(r' id="([^"]+)"', h))
        return re.sub(r'href="#([^"]+)"', lambda m: m.group(0) if m.group(1) in ids else f'href="{self.i}.html#{m.group(1)}"', h)


# ---- スタイルとスクリプト ----

# 画面のスクリプトの、読みにくい所の注（字の中には、画面の言葉と紛れるので書かない）：
#   me は、位置の目印。画面に残る部品（左の一覧、論点の名前の帯、右下の操作）の中のものは使わない。
#   rw は、論点が並ぶ欄の囲み、gs は論点の行、aita はいま開いている論点、zen は左右に分けずに縦に開く形か。幅 1024px 以上で、論点が1つだけ開いていて zen で
#   ないとき（katachi が rg-erabu を付ける）だけ、スタイルが左右に分ける。1つ開くと、erabu がほかを閉じる。2つ以上が1度に開いたときは zen にする。
#   mo は、戻る先の名前（n）と、履歴をいくつ戻るか（b）。履歴（history.state）の中に持つので、読み直しても残る。左の一覧で切り替えたときは、前の戻る先を
#   そのまま持ち、無ければ出さない。戻った先の # が同じときは hashchange が起きないので、popstate で戻す（koko）。
#   naka は、論点の中の、残りのたたみのほかのたたみ。閉じた残りの中にあるものは、残りを開いてから数える。
JS = gamen.HAKO_SCRIPT + """
(function(){
 var D=document,W=window,main=D.querySelector('main'),nav=!!D.querySelector('a[data-spy]'),nerai='',ugoki=0,tick=false,sawatta=false,insatsu=null,matsu=0,mae=W.pageYOffset,ageta=false,modoru=null;
 function all(s,o){return [].slice.call((o||D).querySelectorAll(s))}
 var ls=all('a[data-spy]'),ds=all('details',main),ue=D.querySelector('.rg-ue'),ua=ue&&ue.querySelector('a');
 var me=all('a,p,li,tr,summary',main).filter(function(x){return !x.closest('.rg-hidari,.rg-hariw,.rg-ue')});
 function id(h){try{return D.getElementById(decodeURIComponent(h.slice(1)))}catch(e){return null}}
 var nb=all('.rg-narabi button'),jun=0;
 function narabe(j){if(!nb.length||j===jun)return;jun=j;
  all('[data-jun],.rg-obi>ul').forEach(function(p){[].slice.call(p.children).reverse().forEach(function(c){p.appendChild(c)})});
  nb.forEach(function(b,i){b.setAttribute('aria-pressed',i===j?'true':'false')});ls=all('a[data-spy]');
  var w=D.querySelector('.rg-jun'),ss=[].slice.call(w.children);
  ss.forEach(function(s,i){var a=s.querySelector('.rg-owari>a'),t=ss[i+1];a.hidden=!t;
   if(t){a.href='#'+t.id;a.textContent=w.getAttribute('data-tsugi').replace('{name}',t.querySelector('h2').textContent)}else a.removeAttribute('href')})}
 nb.forEach(function(b,i){b.parentElement.hidden=false;b.addEventListener('click',function(){narabe(i);ugoita()})});
 function atai(k){return parseFloat(getComputedStyle(D.body).getPropertyValue(k))||0}
 function te(){return atai('--rg-te')}
 var rw=D.querySelector('.rg-ron'),hl=rw&&rw.querySelector('.rg-hidari'),gs=rw?all('.rg-ronm>.rg-naka',rw):[],hiroi=W.matchMedia('(min-width:1024px)'),zen=false,aita=[];
 function aku(){return gs.filter(function(g){return g.open})}
 function wake(){return !!rw&&hiroi.matches&&rw.classList.contains('rg-erabu')}
 function katachi(){if(!hl)return;aita=aku();var n=aita.length,e;if(n>1)zen=true;if(!n)zen=false;e=n===1&&!zen;rw.classList.toggle('rg-erabu',e);
  all('a',hl).forEach(function(a){if(!e||id(a.hash)!==aita[0]){a.removeAttribute('aria-current');return}
   a.setAttribute('aria-current','true');var r=a.getBoundingClientRect(),q=hl.getBoundingClientRect();if(r.top<q.top||r.bottom>q.bottom)hl.scrollTop+=r.top-q.top-q.height/3})}
 function erabu(g){if(!zen&&hiroi.matches)gs.forEach(function(x){if(x!==g)x.open=false});g.open=true;katachi()}
 function hiraku(t){var g=gs.filter(function(x){return x.contains(t)})[0];if(g)erabu(g);var c=t.firstElementChild,x=t,p;if(t.tagName==='DETAILS')t.open=true;if(t.tagName==='SECTION'&&c&&c.tagName==='DETAILS')c.open=true;
  for(;(p=x.parentElement);x=p)if(p.tagName==='DETAILS'&&x.tagName!=='SUMMARY')p.open=true}
 function iku(t,y){W.scrollTo({top:Math.max(0,y),behavior:'instant'})}
 function ue_e(t){hiraku(t);t.scrollIntoView({behavior:'instant',block:'start'})}
 function tomattara(f){var y=-1,n=0;(function k(){var z=W.pageYOffset;n=z===y?n+1:0;y=z;if(n>12)f();else W.requestAnimationFrame(k)})()}
 function tsuku(t){var m=t===D.body?D.querySelector('h1'):t.tagName==='SECTION'?t.querySelector('summary,h2'):t.tagName==='DETAILS'?t.firstElementChild:
   t.classList.contains('rg-nh')?t.querySelector('h3'):t.tagName==='SPAN'?t.parentElement:t,w;
  if(!m)return;if(m.tabIndex<0)m.setAttribute('tabindex','-1');m.focus({preventScroll:true});w=m.closest('.ln-sech')||m;
  all('.rg-tsuita').forEach(function(x){x.classList.remove('rg-tsuita')});w.classList.add('rg-tsuita');
  tomattara(function(){setTimeout(function(){w.classList.remove('rg-tsuita')},2000)})}
 function hozon(a){if(!nav||insatsu)return;var e=me.indexOf(a),y,t,m=(wake()?rw.lastElementChild:main).getBoundingClientRect(),v=W.innerHeight;
  for(y=te()+60;e<0&&y<v;y+=40){t=D.elementFromPoint(m.left+40,y);t=t&&t.closest('a,p,li,tr,summary');e=t?me.indexOf(t):-1}
  try{history.replaceState({rg:{n:ds.length,o:ds.reduce(function(o,d,i){if(d.open)o.push(i);return o},[]),e:e,t:e<0?0:me[e].getBoundingClientRect().top,y:W.pageYOffset,j:jun,z:zen,m:mo}},'')}catch(x){}}
 function atode(){clearTimeout(matsu);matsu=setTimeout(function(){hozon()},250)}
 function modosu(s){narabe(s.j||0);
  if(hl&&hiroi.matches&&s.n===ds.length){var o=gs.filter(function(g){return s.o.indexOf(ds.indexOf(g))>=0});zen=!!s.z||o.length>1;gs.forEach(function(g){g.open=o.indexOf(g)>=0});katachi()}
  var e=me[s.e];if(!e){iku(0,s.y);return}hiraku(e);iku(0,W.pageYOffset+e.getBoundingClientRect().top-s.t)}
 function rireki(){try{return history.state&&history.state.rg}catch(e){return null}}
 function toji(d){var s=d.firstElementChild;d.open=false;katachi();(d.parentElement.tagName==='SECTION'?d.parentElement:d).scrollIntoView({behavior:'instant',block:'start'});tsuku(d)}
 var mb=D.querySelector('.rg-modoru'),mo=null,koko=location.hash;
 function mset(m){if(!mb)return;mo=m||null;mb.hidden=!mo;if(!mo)return;var t=mb.dataset.e.replace('{name}',function(){return mo.n});mb.lastChild.textContent=mo.n;mb.title=t;mb.setAttribute('aria-label',t)}
 function na(h){return h.querySelector(h.tagName==='SECTION'?'h2':'h3').textContent}
 function doko(a){var n=main.contains(a)&&(a.closest('.rg-naka')||a.closest('section.ln-sec')),y=te()+60;if(n)return na(n);
  all('section.ln-sec',main).forEach(function(x){if(x.getBoundingClientRect().top<=y)n=x});if(!n)return D.querySelector('h1').textContent;
  all('.rg-naka[open]',n).forEach(function(x){var r=x.getBoundingClientRect();if(r.top<=y&&r.bottom>y)n=x});return na(n)}
 if(mb)mb.addEventListener('click',function(){if(mo)history.go(-mo.b)});
 function naka(g){return all('.rg-nakain details',g).filter(function(d){return !d.classList.contains('rg-mae')&&!d.closest('.rg-mae:not([open])')})}
 function zenbu(b){var o=b.classList.contains('rg-zen-ake'),g=b.closest('.rg-naka'),h=!!b.closest('.rg-hariw'),e=b,y,t,m;
  if(!g){zen=o;gs.forEach(function(x){x.open=o});katachi();return}
  if(h)for(m=g.lastElementChild.getBoundingClientRect(),y=te()+atai('--rg-hari')+10;y<W.innerHeight;y+=20){t=D.elementFromPoint(m.left+40,y);t=t&&t.closest('a,p,li,tr,summary');if(t&&me.indexOf(t)>=0){e=t;break}}
  t=e.getBoundingClientRect().top;(o?naka(g):all('.rg-nakain details',g)).forEach(function(d){d.open=o});
  for(y=e;(y=y.parentElement);)if(y.tagName==='DETAILS'&&!y.open&&!(e.tagName==='SUMMARY'&&e.parentElement===y)){y=0;break}
  if(y===0){g.scrollIntoView({behavior:'instant',block:'start'});tsuku(g)}else iku(0,W.pageYOffset+e.getBoundingClientRect().top-t)}
 function nset(b,o){D.getElementById(b.getAttribute('aria-controls')).hidden=!o;b.setAttribute('aria-expanded',o?'true':'false')}
 function ntoji(x){all('.rg-konaka[aria-expanded="true"]').forEach(function(b){if(b!==x)nset(b,false)})}
 D.addEventListener('keydown',function(e){var b=e.key==='Escape'&&D.querySelector('.rg-konaka[aria-expanded="true"]');if(b){nset(b,false);b.focus()}});
 D.addEventListener('click',function(e){var c=e.target.closest;if(!c)return;var b=e.target.closest('.rg-tojiru,.rg-hari,.rg-shimeru'),a=e.target.closest('a[href]'),n=e.target.closest('.rg-konaka'),t,s;
  if(a||n||!e.target.closest('.rg-naka-narabi'))ntoji(n);
  if(n){nset(n,n.getAttribute('aria-expanded')!=='true');return}
  if(b){toji(b.closest('.rg-naka,.rg-toji'));return}
  if(b=e.target.closest('.rg-zen-ake,.rg-zen-toji')){zenbu(b);return}
  b=e.target.closest('summary');t=b&&b.parentElement;
  if(t&&gs.indexOf(t)>=0&&hiroi.matches&&!zen){e.preventDefault();if(t.open)toji(t);else{erabu(t);t.scrollIntoView({behavior:'instant',block:'start'})}return}
  if(!a||e.defaultPrevented||e.button||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;
  hozon(a);t=a.getAttribute('href').charAt(0)==='#'&&id(a.getAttribute('href'));if(!t)return;
  if(a.hash!==location.hash)mset(!a.closest('.rg-hidari')?{n:doko(a),b:1}:mo&&{n:mo.n,b:mo.b+1});
  clearTimeout(matsu);hiraku(t);if(wake()&&gs.indexOf(t)>=0)t.scrollIntoView({behavior:'instant',block:'start'});s=t.closest('main section[id]');nerai=s&&ls.some(function(l){return l.getAttribute('href')==='#'+s.id})?'#'+s.id:'';ugoki++;
  W.requestAnimationFrame(function(){tsuku(t);upd();tomattara(function(){ugoki--})})});
 function modotta(s){nerai='';modosu(s);W.requestAnimationFrame(function(){modosu(s);var e=me[s.e];if(e&&e.tagName==='A')e.focus({preventScroll:true});upd()})}
 W.addEventListener('popstate',function(){clearTimeout(matsu);modoru=rireki();if(modoru){mset(modoru.m);if(location.hash===koko){modotta(modoru);modoru=null}}koko=location.hash});
 W.addEventListener('hashchange',function(){var s=modoru||rireki(),t=id(location.hash);modoru=null;koko=location.hash;
  if(s){modotta(s);return}
  if(t){hiraku(t);t.scrollIntoView();tsuku(t)}});
 var bb=D.querySelector('.ln-bbtn'),bp=D.getElementById('ln-bpanel');
 function bset(o){bp.hidden=!o;bb.setAttribute('aria-expanded',o?'true':'false');if(o)bp.querySelector('input').focus()}
 if(bb&&bp){bb.setAttribute('role','button');bb.addEventListener('click',function(e){e.preventDefault();bset(bp.hidden)});
  D.addEventListener('keydown',function(e){if(e.key==='Escape'&&!bp.hidden){bset(false);bb.focus()}})}
 var gb=D.querySelector('.rg-ichiran-btn'),gl=D.querySelector('.rg-ichiran');
 function gset(o){gl.hidden=!o;gb.setAttribute('aria-expanded',o?'true':'false')}
 if(gb){gb.hidden=false;gb.addEventListener('click',function(){gset(gl.hidden)});
  D.addEventListener('click',function(e){if(!e.target.closest('.rg-ichiran-btn')&&(e.target.closest('a')||!e.target.closest('.rg-ichiran')))gset(false)});
  D.addEventListener('keydown',function(e){if(e.key==='Escape'&&!gl.hidden){gset(false);gb.focus()}})}
 function owari(){all('.rg-naka[open]').forEach(function(g){var z=all('.rg-zen',g);if(z.length){var k=naka(g).length<2;z.forEach(function(x){x.hidden=k})}});all('.rg-tojiru').forEach(function(b){var c=b.closest('.rg-nakain,.ln-secb');b.hidden=!c||c.offsetHeight-b.parentElement.offsetHeight<=W.innerHeight})}
 function upd(){tick=false;var y=W.pageYOffset,v=W.innerHeight,a='',t0=te();
  if(Math.abs(y-mae)>4){ageta=y<mae;mae=y}
  if(ue){ue.classList.toggle('rg-ukabu',y>v||!!mo);ue.classList.toggle('rg-kotei',!!mo&&main.getBoundingClientRect().top>v-60);
   ue.classList.toggle('rg-kakusu',y<=v||!(ageta||y+v>=D.documentElement.scrollHeight-2||ua===D.activeElement))}
  if(gb&&rw){var q=rw.getBoundingClientRect(),g=wake()&&q.top<v&&q.bottom>t0+60;gb.classList.toggle('rg-nashi',g);if(g&&!gl.hidden)gset(false)}
  all('.rg-naka[open]>.rg-nakain>.rg-hariw').forEach(function(w){var n=w.parentElement;
   w.classList.toggle('rg-deru',n.getBoundingClientRect().top<=t0&&n.getBoundingClientRect().bottom>t0);
   var b=w.querySelector('.rg-konaka[aria-expanded="true"]');if(b&&!w.classList.contains('rg-deru'))nset(b,false)});
  if(!ls.length)return;
  if(nerai&&!ugoki&&y+v<D.documentElement.scrollHeight-2)nerai='';
  ls.forEach(function(l){var i=l.getAttribute('href'),t=D.getElementById(i.slice(1));if(!a||t&&t.getBoundingClientRect().top<=t0+16)a=i});
  if(y>0&&y+v>=D.documentElement.scrollHeight-2)a=ls[ls.length-1].getAttribute('href');
  a=nerai||a;
  ls.forEach(function(l){var ima=l.getAttribute('href')===a;if(ima===l.hasAttribute('aria-current'))return;
   if(!ima){l.removeAttribute('aria-current');return}
   l.setAttribute('aria-current','location');
   var u=l.closest('.rg-obi>ul');if(u)u.scrollLeft=l.parentElement.offsetLeft-(u.clientWidth-l.offsetWidth)/2})}
 function ugoita(){if(!tick){tick=true;W.requestAnimationFrame(upd)}atode()}
 W.addEventListener('scroll',ugoita,{passive:true});W.addEventListener('resize',function(){owari();ugoita()});
 D.addEventListener('toggle',function(e){var a,n;if(!insatsu&&gs.indexOf(e.target)>=0){a=aku();n=a.filter(function(x){return aita.indexOf(x)<0});
   if(n.length===1&&!zen)erabu(n[0]);else if(n.length||a.length!==aita.length)katachi()}owari();ugoita()},true);
 all('.rg-naka .rg-sosa').forEach(function(x){x.hidden=false});if(hl)all('section>.ln-sech>.rg-zen').forEach(function(x){x.hidden=false});
 ['wheel','touchstart','keydown','mousedown'].forEach(function(k){W.addEventListener(k,function(){sawatta=true},{passive:true})});
 W.addEventListener('pagehide',function(){hozon()});
 var ib=D.querySelector('.rg-insatsu'),ip=D.getElementById('ln-insp'),ic=ip?all('input[data-ryoiki]',ip):[],iz=ip&&ip.querySelector('input[data-inyo]'),ih=D.querySelector('.rg-hanni'),ij=D.querySelector('.rg-jun'),kp=D.querySelector('.rg-kami');
 function hajimeno(){return {r:ic.filter(function(c){var s=D.getElementById(c.getAttribute('data-ryoiki')),d=s&&s.firstElementChild;return c.defaultChecked||(d&&d.tagName==='DETAILS'&&d.open)}),q:false}}
 function junbi(o){if(insatsu)return;var i=insatsu={y:W.pageYOffset,d:[],k:[],h:null},h=[];
  if(ij){i.h=ih.textContent;ih.textContent=all('.rg-toji[open] .rg-naka[open]>summary h3',ij).map(function(x){return x.textContent}).join('、')||ih.dataset.nashi;return}
  if(!ip){all('details').forEach(function(d){if(!d.open){i.d.push(d);d.open=true}});return}
  function kaeru(e,k,a){if(e.classList.contains(k)!==a){i.k.push([e,k]);e.classList.toggle(k)}}
  ic.forEach(function(c){var r=c.getAttribute('data-ryoiki'),a=o.r.indexOf(c)>=0;kaeru(kp.querySelector('[data-kami="'+r+'"]'),'ln-pr-off',!a);
   if(a)h.push(r==='s-keika'?(o.q?ih.dataset.inyo:ih.dataset.nashi):c.nextElementSibling.textContent)});
  kaeru(kp,'rg-kq-deru',o.q);i.h=ih.textContent;ih.textContent=h.join('、')}
 function modosu_insatsu(){var i=insatsu;if(!i)return;i.d.forEach(function(d){d.open=false});i.k.forEach(function(x){x[0].classList.toggle(x[1])});if(i.h!==null)ih.textContent=i.h;iku(0,i.y);insatsu=null}
 W.addEventListener('beforeprint',function(){junbi(hajimeno())});W.addEventListener('afterprint',modosu_insatsu);
 if(ib){var st=D.createElement('style');st.textContent='@page ln-rp{'+lnHako(ib.dataset,ib.dataset.shita)+'}';D.head.appendChild(st)}
 function insatsu_suru(){var g=all('img',main).filter(function(i){return !i.complete});if(!g.length){W.print();return}
  Promise.all(g.map(function(i){i.loading='eager';return i.decode().catch(function(){})})).then(function(){W.print()})}
 if(ib&&typeof W.print==='function'&&(!ip||typeof ip.showModal==='function')){ib.hidden=false;
  if(!ip)ib.addEventListener('click',function(){junbi();insatsu_suru()});
  else{ib.addEventListener('click',function(){var o=hajimeno();ic.forEach(function(c){c.checked=o.r.indexOf(c)>=0});if(iz)iz.checked=o.q;if(!ip.open)ip.showModal();(ic[1]||ip.querySelector('[data-ins="suru"]')).focus()});
   ip.addEventListener('close',function(){ib.focus()});
   ip.querySelector('[data-ins="tojiru"]').addEventListener('click',function(){ip.close()});
   ip.querySelector('[data-ins="suru"]').addEventListener('click',function(){var o={r:ic.filter(function(c){return c.checked}),q:!!(iz&&iz.checked)};ip.close();junbi(o);insatsu_suru()})}}
 var s0=rireki(),t0=id(location.hash);if(s0)mset(s0.m);katachi();
 function hajime(){if(s0){if(s0.n===ds.length)s0.o.forEach(function(i){ds[i].open=true});modosu(s0)}else if(t0&&t0!==D.body)ue_e(t0)}
 if(nav&&(s0||t0)){hajime();if(!s0)tsuku(t0);W.addEventListener('load',function(){if(!sawatta)hajime();upd()})}
 owari();upd();
})();
"""


def css():
    """docs/design.md 5節の値の表、旧版の画面の2つの CSS、新しい版の CSS。幅の切り替えは 768px の1つにそろえる（5節）。"""
    ji = []
    for p in (gamen.KIHON_PATH, gamen.CSS_PATH, CSS_PATH):
        with open(p, encoding="utf-8") as f:
            ji.append(f.read())
    t = re.sub(r"/\*.*?\*/", "", "\n".join(ji), flags=re.S)
    t = re.sub(r"\(min-width:(?:600|700|900)px\)", "(min-width:768px)", t)
    t = re.sub(r"\(max-width:(?:599|699|899)px\)", "(max-width:767px)", t)
    if re.search(r"url\((?!['\"]?data:)|@import", t):
        tomeru("CSS に、外から読み込むものがある")
    aru = gamen.atai()
    nai = gamen.tsukau_hensu(t) - {k for k, _ in aru}
    if nai:
        tomeru(f"CSS が、docs/design.md 5節の値の表に無い変数を使っている（{sorted(nai)}）")
    return ":root{" + ";".join(f"{k}:{v}" for k, v in aru) + "}\n" + re.sub(r"\n\s*\n+", "\n", t)


# ---- 作る ----

def kaku(out, name, s):
    with open(os.path.join(out, name), "w", encoding="utf-8") as f:
        f.write(s)


def sagasu_ookisa(out):
    """検索のページ、スクリプト、データを合わせた大きさ（バイト）。"""
    return sum(os.path.getsize(os.path.join(out, f)) for f in (SAGASU, SAGASU_JS, SAGASU_DATA))


def tsukuru(out=OUT):
    t0 = time.time()
    D = Data()
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    kaku(out, CSS_NAME, css())
    kaku(out, JS_NAME, JS)
    kiroku = dict(page={}, shitsumon={}, gian=collections.Counter(), kasanari=0, hikenai=D.hikenai)
    for i in D.page:
        P = Page(D, i)
        kaku(out, f"{i}.html", P.tsukuru())
        kiroku["page"][i] = P.kazu
        kiroku["kasanari"] += P.kasanari
        kiroku["gian"] += P.gian
    import ronten_gamen_thema as rgt      # このファイルの部品を使うので、ここで読む
    kiroku["thema"] = {}
    for i in D.thema:
        P = rgt.Thema(D, i)
        kaku(out, f"{i}.html", P.tsukuru())
        kiroku["thema"][i] = P.kazu
    for k, rows in D.shitsumon.items():
        kaku(out, shitsumon_file(k), Shitsumon(D, k).tsukuru())
        kiroku["shitsumon"][shitsumon_file(k)] = len(rows)
    for i in D.mae:
        kaku(out, mae_file(i), Mae(D, i).tsukuru())
    kiroku["ichiran"] = {}
    for k, (f, _) in SHIRUSHI_PAGE.items():
        S = ShirushiIchiran(D, k)
        kaku(out, f, S.tsukuru())
        kiroku["ichiran"][f] = dict(gyo=len(S.rows), nendo={n: len(v) for n, v in S.nen.items()})
    I = Ichiran(D)
    for no in D.bunya:
        kaku(out, bunya_file(no), I.bunya(no))
    if I.nashi_ids():
        kaku(out, NASHI, I.nashi())
    kaku(out, INDEX, I.top())
    kaku(out, BUHIN, BuhinIchiran(D, BUHIN_REI).tsukuru())
    with open(SAGASU_PATH, encoding="utf-8") as f:
        js = f.read()
    kaku(out, SAGASU, I.sagasu(js))
    kaku(out, SAGASU_JS, js)
    kaku(out, SAGASU_DATA, I.sagasu_data())
    import ronten_gamen_tsukai as rt      # 画面の画像を撮るので、ほかのページを作ったあとに作る
    n_gazo, n_byte = rt.tsukuru(D, out)
    n_sagasu = sagasu_ookisa(out)
    if n_sagasu > SAGASU_MAX:
        tomeru(f"検索のファイルが {SAGASU_MAX:,} バイトを超える（{n_sagasu:,}）")
    kaku(out, KIROKU, json.dumps(kiroku, ensure_ascii=False, indent=1))
    size = sum(os.path.getsize(os.path.join(out, f)) for f in os.listdir(out)) + n_byte
    print(f"名前を引けないので出さなかった行 {len(D.hikenai)}、同じ中身なので1つにした kisai の行 {kiroku['kasanari']}")
    for x in D.hikenai[:50]:
        print("  - " + "　".join(str(y) for y in x))
    g = kiroku["gian"]
    print(f"sq の行のうち、議案の名前を出した行 {sum(g.values()) - g[0]}（議案1つ {g[1]}、2つ以上 {sum(g.values()) - g[0] - g[1]}）、"
          f"入力に議案が無いので出さなかった行 {g[0]}")
    for f, x in kiroku["ichiran"].items():
        print(f"{f}：経過の行 {x['gyo']:,}、年ごと {x['nendo']}")
    for i, x in kiroku["thema"].items():
        print(f"{i}.html：見出し {x['midashi']}、項目 {x['komoku']:,}、対 {x['tsui_zen']:,} のうち出した対 {x['tsui']:,}、shitsumon の行 {x['shitsumon']}、出来事 {x['dekigoto']}、zentai の行 {x['zentai']}")
    print(f"事業・制度のページ {len(D.page)}、テーマのページ {len(D.thema)}、iq のページ {len(D.shitsumon)}、前の ID からの案内 {len(D.mae)}、分野の一覧 {len(D.bunya)}、置く先の無いものの一覧 {int(bool(I.nashi_ids()))}（{len(I.nashi_ids())}）、"
          f"検索 1（ファイル {n_sagasu:,} バイト）、入口 1、部品の一覧 1、使い方 1（画像 {n_gazo}、{n_byte:,} バイト）、大きさ {size:,} バイト、{time.time() - t0:.0f}秒")
    return 0


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("--kensa", action="store_true")
    a.add_argument("--gazo", metavar="DIR")
    a.add_argument("--pages", default="")
    a.add_argument("--out", default=OUT)
    o = a.parse_args(argv)
    if o.kensa or o.gazo:
        import ronten_gamen_kensa as rk
        return rk.gazo(o.out, o.gazo, [x for x in o.pages.split(",") if x]) if o.gazo else rk.kensa(o.out)
    return tsukuru(o.out)


if __name__ == "__main__":
    sys.exit(main())
