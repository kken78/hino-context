"""新しい版の論点ノートの画面（docs/design.md 4節の「新しい版の論点ノートの画面」。2026-12-30）を作る：事業・制度のページ
（ページを持つ論点1つに1ページ）、分野の一覧（総合計画の分野1つに1ページと、置く先の無いものの一覧）、トップページ。
生成物は build/gamen-ronten/ に作り、コミットしない。公開する画面（build/gamen/）には何も置かない。

  python3 -B tools/ronten_gamen.py              全部を作る
  python3 -B tools/ronten_gamen.py --kensa      作ったものを検査する（tools/ronten_gamen_kensa.py。tools/kensa.py に入っている）
  python3 -B tools/ronten_gamen.py --gazo DIR --pages r00009,bunya-25
                                                作ったページの画像を DIR に撮る（幅 1280px と 390px）

材料は、新しい版の12の表（SCHEMA.md §9）、inputs-ronten.lock.json の版の入力、旧版の表のうち、論点の名前と位置づけ（teigi/jiko.tsv、
taio/ichi.tsv）、資料の日付（teigi/bunsho.tsv）、施策検証の欄の名前（teigi/kensho-ran.tsv）だけ。画面の言葉は docs/design.md 3節の
表から読み、ここに書かない。発言者、会議、資料の名前を引けない行は、出さずに数え、作った記録（sakusei.json）に書く。
"""
import argparse
import collections
import json
import os
import re
import shutil
import sys
import time
import unicodedata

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
INDEX, NASHI = "index.html", "bunya-nashi.html"
HS, SP, TD = inputs.HS, inputs.SP, inputs.TD
E = gamen.E

HEAD_RG = "| ID | 画面の文 | データの側 |"     # docs/design.md 3節の、新しい版の画面の言葉の表
MISERU = 3             # 経過と、資料ごとの指摘で、初めから見せる数
MISERU_HOKA = 5        # 数値の項目と、これからの区分ごとに、初めから見せる数
MISERU_YOIN = 3        # 要因で、初めから見せる論点の数
MISERU_NAKA = 6        # 分野の一覧で、これより多い論点の名前はたたむ
INYO_NAGASA = 160      # これより長い引用は、初めの部分を見せて残りをたたむ
SEIREKI_KARA = 2030    # 生成AIが書いた文の中の「2030年」以後の、年だけの書き方は、目標の年の呼び名なので、和暦に直さない
KAIGIROKU = "https://kken78.github.io/hino-council-search/#sid={}"
SHITSUMON = rh.SHITSUMON


class Tomeru(SystemExit):
    pass


def tomeru(s):
    raise Tomeru(f"止めた：{s}")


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

    def B(self, key, **kw):
        t = (self.rg if key.startswith("rg-") else self.design.h2).get(key)
        if t is None:
            tomeru(f"docs/design.md 3節の表に無い ID：{key}")
        return t.format(**kw)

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
        self.page = {x["id"]: x for x in r("teigi/ronten-page")}
        self.naka = {k: [x["naka"] for x in v] for k, v in group(r("teigi/ronten-naka"), "ue").items()}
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
                bad = self.hikenai_moto(t, x)
                if bad:
                    self.hikenai.append((f"taio/ronten-{t}.tsv", n, x["ronten"], bad))
                else:
                    nokosu.append(x)
            setattr(self, t, group(nokosu, "ronten"))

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


def sec(i, midashi, naka, kazu=""):
    k = f'<span class="ln-hosoku">{kazu}</span>' if kazu != "" else ""
    return (f'<section class="ln-sec" id="{i}" aria-labelledby="{i}-h"><div class="ln-sech"><h2 id="{i}-h">{midashi}</h2>{k}</div>'
            f'<div class="ln-secb">{naka}</div></section>')


def shi_id(m):
    return "m-" + re.sub(r"[^0-9A-Za-z-]", "-", m)


def bunya_file(no):
    return f"bunya-{int(unicodedata.numeric(no)):02d}.html"


class Buhin:
    """言葉を使う部品。"""

    def __init__(self, D):
        self.D, self.K = D, D.K

    def b(self, key, **kw):
        return E(self.K.B(key, **kw))

    def soto(self, url, ji):
        return (f'<a href="{E(url)}" target="_blank" rel="noopener">{ji}<span class="ln-nt" aria-hidden="true"></span>'
                f'<span class="ln-sr">{self.b("gamen-shintab")}</span></a>')

    def kaigi_link(self, h):
        return self.soto(KAIGIROKU.format(h["sid"]) + (f'&p={h["p"]}' if h["p"] else ""), self.b("rg-link"))

    def shiryo_ji(self, s):
        return M(self.K.B("rg-tokoro", name=s["name"], n=s["page"]) if s["page"] else s["name"])

    def shiryo_link(self, m):
        s = self.D.shiryo(m)
        return self.soto(s["url"], self.shiryo_ji(s))

    def hito(self, h):
        x = h["x"]
        return M(self.K.B("rg-giin", name=x["name"]) if h["giin"] else f'{x["role"]} {x["name"]}'.strip())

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
        return q(s[:n]) + f'<details class="ln-more rg-tsuzuki"><summary>{self.b("rg-inyo-tsuzuki")}</summary>{q(s[n:])}</details>'

    def tatamu(self, items, n, bun, kazu=None):
        """初めの n を見せ、残りをたたむ。bun は残りの数を入れた文を返す関数、kazu は、items のそれぞれに入っている数。"""
        if len(items) <= n:
            return "".join(items)
        return "".join(items[:n]) + (f'<details class="ln-keika-mae rg-mae"><summary>{bun(sum(kazu[n:]) if kazu else len(items) - n)}</summary>'
                                     f'<div class="rg-maein">{"".join(items[n:])}</div></details>')

    def nokori(self, n):
        return self.b("rg-nokori", n=n)

    def kazoe(self, rows):
        """議会での質問の数：一般質問は質問項目ごと、議案への質疑は議員ごとの区切りごと、委員会での問いは1つずつ。
        足した数は出さない。→ [(名前の HTML, 数)]（0 は除く）"""
        q = [x for x in rows if x["shu"] in SHITSUMON]
        n = {t: {x["toi"] for x in q if x["toi"].startswith(t)} for t in ("iq:", "sq:")}
        iin = [x for x in q if x["toi"].startswith("sp:")]
        if len(q) != len(iin) + sum(x["toi"].startswith(("iq:", "sq:")) for x in q):
            tomeru("shu が質問の行に、toi の形が違うものがある")
        return [(k, v) for k, v in ((self.b("mcp-issue-ippan"), len(n["iq:"])), (self.b("mcp-issue-shitsugi"), len(n["sq:"])),
                                    (self.b("rg-iinkai"), len(iin))) if v]

    def kazu_gyo(self, rows, n_naka=0):
        """質問の数、論点の数、最も新しい日の行。"""
        out = [f"{a} {n}" for a, n in self.kazoe(rows)] + ([f'{self.b("rg-ronten")} {n_naka}'] if n_naka else [])
        d = max((x["hi"] for x in rows), default="")
        return "　".join(out + ([self.b("rg-saishin", hi=hi(d))] if d else []))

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

    def waku(self, dai, atama, menu, honbun):
        """ページの枠。menu は [(領域の id, 見出しの HTML)]。空なら左のメニューを置かない（トップページ）。"""
        side = ""
        if menu:
            a, z = self.K.B("gamen-side-sum", midashi=self.K.B("gamen-side-page"), ima="\0").split("\0")
            li = "".join(f'<li><a href="#{i}" data-spy="1">{t}</a></li>' for i, t in menu)
            side = (f'<details class="ln-side" open><summary>{E(a)}<span class="ln-side-ima">{menu[0][1]}</span>{E(z)}</summary>'
                    f'<nav aria-label="{self.b("gamen-mokuji-aria")}"><div class="ln-sideb"><p class="ln-sideh">{self.b("gamen-side-page")}</p>'
                    f'<ul>{li}</ul></div></nav></details>')
        return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
{gamen.ROBOTS}
<title>{E(dai)}｜{self.b("gamen-title-ato")}</title>
<link rel="stylesheet" href="{CSS_NAME}">
</head>
<body id="top" class="ln-rp">
<header class="ln-bar" id="bar"><div class="ln-barin"><a class="ln-app" href="{INDEX}">{self.b("gamen-app")}</a><div class="ln-bmigi"><span class="ln-bbtn">{gamen.MUSHI}<span>{self.b("sagasu-go")}</span></span><span class="rg-tsukai">{self.b("gamen-nav-tsukai")}</span></div></div></header>
<div class="rg-mihon"><p>{self.b("rg-mihon")}</p></div>
<div class="ln-shell{" ln-has-side" if menu else ""}">
<div class="ln-page">{atama}</div>
{side}
<main class="ln-wrapmain">{honbun}<p class="rg-ue"><a href="#top">{self.b("gamen-totop")}</a></p></main>
</div>
<footer class="ln-foot"><div class="ln-wrap"><p>{self.b("gamen-foot-sakusei")}</p></div></footer>
<script src="{JS_NAME}"></script>
</body>
</html>
"""


def kihon_id(a):
    """基本施策の番号「(1)」→ 分野の一覧の中の id。"""
    return "k-" + a.strip("()")


class Page(Buhin):
    """事業・制度のページ1つ。"""

    def __init__(self, D, i):
        super().__init__(D)
        self.i = i
        self.k = D.keika[i]
        self.naka = D.naka.get(i, [])
        self.jotai = collections.defaultdict(collections.Counter)      # 種類（bun、suji、shiteki、namae）→ 状態 → 数
        self.kazu = collections.OrderedDict()                          # 欄ごとの、出した行の数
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

    def atama(self):
        D, k = self.D, self.k
        oku = D.oku(self.i)
        h = self.crumb_html(self.crumb(oku[0] if oku else "")) + f'<h1 class="ln-title">{self.namae(self.i)}</h1>'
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
        if li:
            h += f'<ul class="ln-kazu ln-waku rg-waku" style="--rg-n:{max(len(waku), 1)}">{li}</ul>'
        if len(oku) > 1:
            x = "".join(f'<ol class="ln-mcrumb">{"".join(self.crumb(o)[1:])}</ol>' for o in oku[1:])
            h += f'<div class="rg-hoka"><p class="ln-hosoku">{self.b("gamen-hoka-bunrui")}</p>{x}</div>'
        return h

    # ---- 説明 ----

    def moto_link(self, m):
        x = next((x for x in self.k if x["id"] == m), None)
        if x:
            if x["shu"] in SHITSUMON:
                t = self.b("gamen-waku-gikai-m")
            elif x["moto"].startswith("sp:"):
                t = E(self.K.D("経過の種類", x["shu"]))
            else:
                t = self.shiryo_ji(self.D.shiryo(x["moto"].split(",")[0]))
            return f'<a href="#{m}">{E(hi(x["hi"])) + "　" if x["hi"] else ""}{t}</a>'
        if any(x["moto"] == m for x in self.D.shiteki[self.i]):
            v = self.D.shiteki_yomu(m)
            return f'<a href="#{shi_id(m)}">{E(hi(v["hi"]))}　{M(self.D.doc[v["doc"]]["title"])}</a>'
        if any(m in x["moto"].split(",") for x in self.D.kisai[self.i]):
            return f'<a href="#{shi_id(m)}">{self.shiryo_ji(self.D.shiryo(m))}</a>'
        return tomeru(f"説明の文のもとが、ページに無い（{self.i} {m}）")

    def setsumei(self):
        p = self.D.page[self.i]
        bun, moto = bun_wakeru(p["setsumei"]), p["setsumei_moto"].split(";")
        if len(bun) != len(moto):
            tomeru(f"説明の文の数と、もとの数が違う（{self.i}）")
        li = ""
        for t, m in zip(bun, moto):
            ls = [f"<li>{self.moto_link(x)}</li>" for x in m.split(",") if x]
            if len(ls) > 2:
                x = f'<details class="ln-more"><summary>{self.b("rg-moto-n", n=len(ls))}</summary><ul class="rg-moto">{"".join(ls)}</ul></details>'
            else:
                x = f'<ul class="rg-moto" aria-label="{self.b("rg-moto")}">{"".join(ls)}</ul>' if ls else ""
            li += f"<li><p>{M(hi_bun(t))}</p>{x}</li>"
        self.kazu["setsumei"] = 1
        return (f'<ul class="rg-setsumei">{li}</ul><p class="ln-hosoku">{self.b("rg-ai")}</p>' + self.chu(p["setsumei_jotai"]))

    # ---- 経過 ----

    def koumoku(self, x):
        """質問項目の名前か、議案の名前（入力の会議録の区切りから引けるときだけ）。"""
        s = self.D.seg.get(x["toi"][3:])
        if not s:
            return ""
        if s["kind"] == "ippan":
            sid, _, p = x["moto"].split(",")[0][3:].partition("/")
            if sid.rsplit("_", 1)[0] != s["from"].rsplit("_", 1)[0]:
                return ""
            ima = (int(sid[-4:]) - int(s["from"][-4:]), int(p.split("-")[0] or 0))
            zen = s.get("questions", [])
            q = [y for y in zen if y.get("start") and tuple(y["start"]) <= ima] or zen[:1]
            return dl([(self.b("gamen-t-qno"), M(q[-1]["title"]))]) if q and q[-1].get("title") else ""
        if s["kind"] == "shitsugi":
            # 1人の質疑が2つ以上の議案にわたるときは、どの議案の質問かが入力から分からないので、出さない
            t = self.D.gian_mei(s["from"].split("_")[0], s["bills"][0]) if len(s.get("bills", [])) == 1 else ""
            return dl([(self.b("rg-gian"), M(t))]) if t else ""
        return ""

    def youyaku(self, s):
        """「質問：…。答弁：…。」の要約を、質問と答弁に分ける。"""
        p = re.split(r"(?:(?<=。)|^)(質問|再質問|答弁)(（[^（）]*）)?：", hi_bun(s))
        rows = [(self.b("rg-youyaku"), M(p[0]))] if p[0].strip() else []
        kagi = {"質問": "rg-you-toi", "再質問": "rg-you-sai", "答弁": "rg-you-toben"}
        return dl(rows + [(self.b(kagi[a]), M((w or "") + t)) for a, w, t in zip(p[1::3], p[2::3], p[3::3])])

    def inyo_moto(self, x, hs):
        """引用の字がある発言。"""
        q = [norm(t) for t in re.split(r"・・・+|…+|\\n", x["inyo"]) if norm(t)]
        return next((h for h in hs if q and all(t in self.D.nyu.honbun(h["sid"]) for t in q)), hs[0])

    def shirushi(self, x):
        return "".join(f'<span class="rg-shirushi">{E(self.K.D("経過の印", s))}</span>' for s in x["shirushi"].split(";") if s)

    def kaki(self, x):
        return (f'<p class="ln-hosoku">{E(self.K.D("引用の字の種類", x["inyo_shu"]))}</p>'
                if x["inyo"] and x["inyo_shu"] in self.K.data["引用の字の種類"] else "")

    def toi_card(self, x):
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
            hito.append((self.b("gamen-role-kotae"), "、".join(dict.fromkeys(self.hito(h) for h in hs if not h["giin"]))))
        h = self.inyo_moto(x, hs)
        body = self.youyaku(x["yoyaku"]) + self.chu(x["yoyaku_jotai"])
        if x["inyo"]:
            yaku, cls = ("rg-hokoku", "toi") if iinkai else ("gamen-role-toi", "toi") if h["giin"] else ("gamen-role-kotae", "kotae")
            body += (f'<div class="ln-turn {cls}"><p class="spk"><span class="role">{self.b(yaku)}</span><span>{self.b("rg-inyo")}</span>'
                     f'{self.kaigi_link(h)}</p>{self.inyo(modosu(x["inyo"]), x["_q"])}{self.kaki(x)}</div>')
        else:
            body += f'<p class="ln-hosoku">{self.kaigi_link(h)}</p>'
        hoka = [self.kaigi_link(o) for o in hs if o["sid"] != h["sid"]]
        if hoka:
            body += f'<p class="ln-hosoku rg-hokalink">{"".join(hoka)}</p>'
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
        rows.append((self.b("rg-youyaku"), M(hi_bun(x["yoyaku"])) + self.chu(x["yoyaku_jotai"])))
        q = ""
        if x["inyo"]:
            q = (f'<details class="ln-more"><summary>{self.b("rg-inyo-miru")}</summary><div class="ln-q"><blockquote><span class="inyo" '
                 f'data-q="{x["_q"]}">{ji_html(modosu(x["inyo"]))}</span></blockquote>{self.kaki(x)}</div></details>')
        return f'<div class="rg-gyo" id="{x["id"]}">' + (f'<p class="rg-hi ln-hosoku">{a}</p>' if a else "") + f"{dl(rows)}{q}</div>"

    def nendo_goto(self, rows, f, bun):
        """新しい順に並べ、年度の字を添える。初めの MISERU を見せ、残りをたたむ。"""
        rows = sorted(sorted(rows, key=lambda x: x["moto"]), key=lambda x: x["hi"], reverse=True)
        out, mae = [], None
        for j, x in enumerate(rows):
            t = nendo(x["hi"])
            out.append((f'<p class="rg-nendo">{E(t)}</p>' if t and (t != mae or j == MISERU) else "") + f(x))
            mae = t
        return self.tatamu(out, MISERU, bun)

    def keika_naka(self, rows):
        q = [x for x in rows if x["shu"] in SHITSUMON]
        h = ""
        if q:
            h += f'<p class="rg-ko">{self.b("gamen-waku-gikai-m")}</p>' + self.nendo_goto(q, self.toi_card, lambda n: self.b("rg-izen-toi", n=n))
        for s in self.K.data["経過の種類"]:
            r = [x for x in rows if x["shu"] == s]
            if r:
                h += (f'<p class="rg-ko">{E(self.K.D("経過の種類", s))}<span class="ln-hosoku">{len(r)}</span></p>'
                      + self.nendo_goto(r, self.hoka_gyo, lambda n: self.b("rg-izen", n=n)))
        return h

    def keika_html(self):
        k = self.k
        hoka = {x["shu"] for x in k} - set(SHITSUMON) - set(self.K.data["経過の種類"])
        if hoka or {x["naka"] for x in k} - {"", *self.naka}:
            tomeru(f"経過の行の種類か論点が、決まりに無い（{self.i} {hoka}）")
        self.kazu["keika"] = len(k)
        if not self.naka:
            return self.keika_naka(k)
        g = group(k, "naka")
        d = {n: max((x["hi"] for x in g.get(n, [])), default="") for n in self.naka}
        h = ""
        for n in sorted((n for n in self.naka if g.get(n)), key=lambda n: d[n], reverse=True) + ([""] if g.get("") else []):
            h += (f'<details class="rg-naka" id="n-{n or "hoka"}"><summary><h3>{self.namae(n) if n else self.b("rg-hoka")}</h3>'
                  f'<span class="ln-hosoku">{self.kazu_gyo(g[n])}</span></summary><div class="rg-nakain">{self.keika_naka(g[n])}</div></details>')
        nashi = [n for n in self.naka if not g.get(n)]
        if nashi:
            h += '<ul class="rg-list">' + "".join(f'<li>{self.namae(n)}<span class="ln-hosoku">{self.b("rg-naka-nashi")}</span></li>' for n in nashi) + "</ul>"
        return h

    # ---- 要因 ----

    def yoin_html(self):
        rows = self.D.yoin[self.i]
        g = group(rows, "naka")
        jun = sorted(g, key=lambda n: max(self.hi_of(x) for x in g[n]), reverse=True)
        out = []
        for n in jun:
            li = "".join(f'<li><p>{M(hi_bun(x["yoin"]))}</p><p class="ln-hosoku rg-src">{self.moto_html(x["moto"])}</p>{self.chu(x["yoin_jotai"])}</li>'
                         for x in sorted(g[n], key=self.hi_of, reverse=True))
            midashi = f'<h3 class="rg-h3">{self.namae(n) if n else self.b("rg-hoka")}</h3>' if self.naka else ""
            out.append(f'{midashi}<ul class="rg-items">{li}</ul>')
        self.kazu["yoin"] = len(rows)
        return self.tatamu(out, MISERU_YOIN, self.nokori, [len(g[n]) for n in jun])

    # ---- 数値 ----

    def suji_html(self):
        rows = self.D.suji[self.i]
        g = group(rows, "komoku")
        jun = sorted(g, key=lambda k: max(self.hi_of(x) for x in g[k]), reverse=True)
        out = []
        for k in jun:
            sh = group(sorted(g[k], key=self.hi_of, reverse=True), "shurui")       # 種類（目標値、実績など）の違う数値は、別の表にする
            out.append(f'<div class="rg-suji"><h3 class="rg-h3">{M(k)}</h3>{"".join(self.suji_hyo(k, s, r) for s, r in sh.items())}</div>')
        self.kazu["suji"] = len(rows)
        return self.tatamu(out, MISERU_HOKA, self.nokori, [len(g[k]) for k in jun])

    def suji_hyo(self, komoku, shurui, rows):
        cols = [(self.b("kisai-shihyo-ran-suchi"), "atai")] + ([(E(self.K.T("事項の表 shurui")), "shurui")] if shurui else [])
        if any(x["jiten"] for x in rows):
            cols.insert(0, (self.b("kisai-shihyo-ran-jiten"), "jiten"))
        if any(x["kubun"] for x in rows):
            cols.insert(0, (E(self.K.T("施設の記録 kind")), "kubun"))
        body = []
        for x in rows:
            td = [(a, f'<span class="rg-orazu">{M(x[c])}</span>' if c == "atai" and len(x[c]) <= 12 else M(x[c]) or self.b("gamen-insatsu-nashi"),
                   "rg-atai" if c == "atai" else "") for a, c in cols]
            q = ""
            if x["inyo"]:
                q = (f'<details class="ln-more"><summary>{self.b("rg-inyo-miru")}</summary><blockquote><span class="inyo" data-q="{x["_q"]}">'
                     f'{ji_html(modosu(x["inyo"]))}</span></blockquote></details>')
            td.append((self.b("rg-suji-dare"), f'<span class="rg-src">{self.moto_html(x["moto"])}</span>{q}', ""))
            m = [E(self.K.D("もとの資料との関係", x["genten_kankei"]))]
            if x["genten"] and x["genten"] != x["moto"]:
                m += [self.genten(y) for y in x["genten"].split(",")]
            if x["ato"]:
                m.append(self.b("rg-suji-ato"))
            td.append((self.b("rg-suji-moto"), "<br>".join(m) + self.chu(x["yomi"], "suji"), ""))
            body.append(td)
        return self.hyo([(a, "") for a, _, _ in body[0]], body, komoku)

    def hyo(self, head, body, caption=""):
        """表。body の行は [(欄の見出し, 中身, class)]。幅の狭いときは、1行を1つの枠にし、欄の見出し（data-l）を添える。"""
        th = "".join(f'<th scope="col">{a}</th>' for a, _ in head)
        tr = "".join("<tr>" + "".join(f'<td data-l="{a}"{f" class={c}" if c else ""}><div>{v}</div></td>' for a, v, c in r) + "</tr>" for r in body)
        cap = f'<caption class="ln-sr">{M(caption)}</caption>' if caption else ""
        return f'<div class="ln-hyo-w"><table class="rg-hyo">{cap}<thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'

    def genten(self, m):
        if m.split(":")[0] in ("node", "hj", "hz"):
            s = self.D.jigyo(m)["shiryo"]
            return self.soto(s["url"], self.shiryo_ji(s))
        return self.shiryo_link(m)

    # ---- これから ----

    def korekara_html(self):
        rows = self.D.korekara[self.i]
        h = ""
        for k in self.K.data["これからの区分"]:
            r = sorted((x for x in rows if x["kubun"] == k), key=self.hi_of, reverse=True)
            if not r:
                continue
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
                  + self.tatamu(out, MISERU_HOKA, self.nokori))
        self.kazu["korekara"] = len(rows)
        return h

    # ---- 予算 ----

    def yosan_html(self):
        rows = [(x, self.D.jigyo(x["jigyo"])) for x in self.D.yosan[self.i]]
        h = ""
        for t, midashi, gk in (("tousho", self.b("rg-yosan-tousho"), self.b("rg-yosan-gaku")), ("hosei", self.b("rg-yosan-hosei"), self.b("rg-yosan-gaku")),
                               ("jisshi", self.b("rg-yosan-jisshi"), self.b("rg-yosan-gaisan"))):
            r = sorted(((x, v) for x, v in rows if v["hyo"] == t), key=lambda a: a[1]["nen"], reverse=True)
            if not r:
                continue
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
        self.kazu["yosan"] = len(rows)
        return h

    # ---- 計画の記述 ----

    def kisai_html(self):
        rows = {}
        for x in self.D.kisai[self.i]:            # 同じ場所、同じ引用、同じ要約のものは、1つにする
            rows.setdefault((x["moto"], x["inyo"], x["naiyo"], x["naka"]), x)
        self.kasanari = len(self.D.kisai[self.i]) - len(rows)
        out, ids = [], set()
        for x in sorted(rows.values(), key=lambda x: self.D.hiduke(x["moto"]), reverse=True):
            d, ms = self.D.hiduke(x["moto"]), x["moto"].split(",")
            a = "".join(f'<span id="{i}"></span>' for i in map(shi_id, ms) if i not in ids)       # 説明の文からのリンクの先
            ids |= set(map(shi_id, ms))
            r = [(E(self.K.T("資料の一覧の表 namae と、shiryo のページ")), "<br>".join(self.shiryo_link(m) for m in ms)),
                 (E(self.K.T("資料の一覧の表 hiduke、発言の日")), E(hi(d)) if d else ""),
                 (self.b("rg-ronten"), self.namae(x["naka"]) if x["naka"] else ""),
                 (self.b("rg-youyaku"), M(hi_bun(x["naiyo"])) + self.chu(x["naiyo_jotai"]) if x["naiyo"] else "")]
            q = f'<div class="ln-q">{self.inyo(modosu(x["inyo"]), x["_q"])}{self.kaki(x)}</div>' if x["inyo"] else ""
            out.append(f'<div class="rg-gyo">{a}{dl(r)}{q}</div>')
        self.kazu["kisai"] = len(rows)
        return self.tatamu(out, MISERU_HOKA, self.nokori)

    # ---- 監査や検証の指摘 ----

    def shiteki_html(self):
        """資料ごとにまとめ、資料の名前と日付を1回出し、その下に、欄の名前と引用を並べる。資料の日付の新しい順。"""
        rows = [(x, self.D.shiteki_yomu(x["moto"])) for x in self.D.shiteki[self.i]]
        g = collections.OrderedDict()
        for x, y in sorted(rows, key=lambda a: a[1]["hi"], reverse=True):
            g.setdefault(y["doc"], []).append((x, y))
        h = ""
        for doc, r in g.items():
            out = []
            for x, y in r:
                s = self.D.shiryo(f'doc:{doc}/{y["page"]}')
                a = [(self.b("rg-ran"), M(y["ran"])), (E(self.K.T("事項の表 shurui が「torikumi」")), M(y["tori"]))]
                out.append(f'<div class="rg-gyo" id="{shi_id(x["moto"])}">{dl(a)}<div class="ln-q">{self.inyo(y["ji"], x["_q"])}</div>'
                           f'<p class="ln-hosoku">{self.soto(s["url"], self.b("page", n=y["page"]))}</p>{self.chu(x["yomi"], "shiteki")}</div>')
            h += (f'<h3 class="rg-h3">{M(self.D.doc[doc]["title"])}<span class="ln-hosoku rg-hidzuke">{E(hi(r[0][1]["hi"]))}</span></h3>'
                  + self.tatamu(out, MISERU, self.nokori))
        self.kazu["shiteki"] = len(rows)
        return h

    # ---- このページについて ----

    def about(self):
        for n in dict.fromkeys([self.i, *self.naka]):
            self.jotai["namae"][self.D.name_jotai(n)] += 1
        h = dl([self.K.gyo("rg-ab-ai"), self.K.gyo("rg-ab-inyo"), self.K.gyo("rg-ab-narabi"), (self.b("rg-kazu"), self.b("rg-kazu-chui"))])
        for s, midashi in (("bun", self.b("rg-yomi-bun")), ("suji", self.b("rg-yomi-suji")), ("shiteki", self.b("rg-yomi-shiteki")),
                           ("namae", self.b("rg-yomi-namae"))):
            c = self.jotai[s]
            for v in c:
                self.K.D("状態", v)
            if c:
                h += f'<h3 class="rg-h3">{midashi}</h3>' + dl([(E(self.K.D("状態", k)), str(c[k])) for k in self.K.data["状態"] if c[k]], "rg-dl rg-jotai")
        return h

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
             ("s-about", self.b("gamen-about"), True, self.about)]
        s = [(a, t, f) for a, t, aru, f in s if aru]
        honbun = "".join(sec(a, t, f(), "" if a in ("s-setsumei", "s-keika", "s-about") else self.kazu[a[2:]]) for a, t, f in s)
        return self.waku(D.name(i), self.atama(), [(a, t) for a, t, _ in s], honbun)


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
            li = (f'<details class="ln-more"><summary>{self.b("rg-naka-ichiran", n=len(nk))}</summary>{li}</details>' if len(nk) > MISERU_NAKA
                  else f'<p class="ln-hosoku">{self.b("rg-ronten")}</p>{li}')
        return (f'<div class="rg-gyo"><h3 class="rg-h3n"><a href="{i}.html">{M(D.name(i))}</a></h3><p class="ln-hosoku">'
                f'{self.kazu_gyo(D.keika[i], len(nk))}</p><p>{M(hi_bun(bun_wakeru(D.page[i]["setsumei"])[0]))}</p>{li}</div>')

    def narabi(self, ids):
        return sorted(ids, key=lambda i: self.new[i], reverse=True)

    def about(self):
        return sec("s-about", self.b("gamen-about"), dl([self.K.gyo("rg-ichiran-narabi"), (self.b("rg-kazu"), self.b("rg-kazu-chui")), self.K.gyo("rg-ichiran-ai")]))

    def tsukuru(self, dai, atama, s, waku):
        """s は [(id, 見出し, 事業・制度の ID の並び)]。waku は数の枠の [(名前, 数)]。"""
        w = "".join(f'<li><a href="#{s[0][0] if s else "s-about"}"><span class="l">{a}</span><span class="v">{v}</span></a></li>' for a, v in waku if v)
        honbun = "".join(sec(a, t, "".join(self.gyo(i) for i in ids), len(ids)) for a, t, ids in s) + self.about()
        return self.waku(dai, atama + (f'<ul class="ln-kazu ln-waku">{w}</ul>' if w else ""),
                         [(a, t) for a, t, _ in s] + [("s-about", self.b("gamen-about"))], honbun)

    def n_naka(self, ids):
        """一覧の中の論点の数（同じ論点は1つと数える）。"""
        return len({n for i in ids for n in self.D.naka.get(i, [])})

    def bunya(self, no):
        nm, shisaku = self.D.bunya[no]
        ids = [i for i in self.D.page if any(o[0] == no for o in self.oku[i])]
        s = [(kihon_id(a), M(a + n), self.narabi(i for i in ids if no + a in self.oku[i])) for a, n in shisaku]
        s.append(("k-hoka", self.b("rg-bunya-hoka"), self.narabi(i for i in ids if no in self.oku[i])))
        s = [x for x in s if x[2]]
        h = self.crumb_html(self.crumb(no, naka=True)) + f'<h1 class="ln-title">{M(f"{no}　{nm}")}</h1>'
        n_kihon = sum(1 for a, _, _ in s if a != "k-hoka")
        return self.tsukuru(f"{no} {nm}", h, s, [(self.b("rg-page"), len(ids)), (self.b("rg-ronten"), self.n_naka(ids)), (self.b("rg-kihon"), n_kihon)])

    def nashi_ids(self):
        return [i for i in self.D.page if not self.oku[i]]

    def nashi(self):
        ids, t = self.narabi(self.nashi_ids()), self.K.B("rg-bunya-nashi")
        return self.tsukuru(t, self.crumb_html(self.crumb()) + f'<h1 class="ln-title">{E(t)}</h1>', [("k-hoka", self.b("rg-page"), ids)],
                            [(self.b("rg-page"), len(ids)), (self.b("rg-ronten"), self.n_naka(ids))])

    def top(self):
        D = self.D
        hashira = "".join(
            f'<div class="ln-ihashira p{h}"><h3><span class="no">{h}</span>{M(n)}</h3><ul class="ln-ibunya">'
            + "".join(f'<li><a class="pm p{h}" href="{bunya_file(no)}">{M(f"{no} {D.bunya[no][0]}")}</a></li>' for no in D.bunya if D.hashira[no] == h)
            + "</ul></div>" for h, n in D.hashira_mei.items())
        nashi = f'<p class="rg-inashi"><a href="{NASHI}">{self.b("rg-bunya-nashi")}</a></p>' if self.nashi_ids() else ""
        body = f'<p class="ln-ibun">{self.b("gamen-i-bun")}</p><div class="ln-iview">{sec("s-bunya", self.b("gamen-i-bunya"), hashira + nashi)}</div>'
        return self.waku(self.K.B("gamen-i-title"), f'<h1 class="ln-title">{self.b("gamen-i-dai")}</h1>', [], body)


# ---- スタイルとスクリプト ----

JS = """
(function(){
 var mq=window.matchMedia('(min-width:768px)'),sd=document.querySelector('details.ln-side');
 function set(){if(sd)sd.open=mq.matches}
 set();if(mq.addEventListener)mq.addEventListener('change',set);
 function hiraku(id){var t=document.getElementById(id),x=t;while(t){if(t.tagName==='DETAILS')t.open=true;t=t.parentElement}return x}
 document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a[href^="#"]');if(!a)return;
  hiraku(decodeURIComponent(a.getAttribute('href').slice(1)));if(sd&&!mq.matches&&sd.contains(a))sd.open=false;});
 function h(){var i=decodeURIComponent(location.hash.slice(1)),x=i&&hiraku(i);if(x)x.scrollIntoView()}
 h();window.addEventListener('hashchange',h);
 var ls=sd?[].slice.call(sd.querySelectorAll('a[data-spy]')):[],ima=document.querySelector('.ln-side-ima'),tick=false;
 function upd(){tick=false;var a=ls[0];if(!a)return;ls.forEach(function(l){var t=document.getElementById(l.getAttribute('href').slice(1));if(t&&t.getBoundingClientRect().top<=140)a=l});
  ls.forEach(function(l){if(l===a)l.setAttribute('aria-current','location');else l.removeAttribute('aria-current')});if(ima)ima.textContent=a.textContent}
 window.addEventListener('scroll',function(){if(!tick){tick=true;requestAnimationFrame(upd)}},{passive:true});upd();
 window.addEventListener('beforeprint',function(){document.querySelectorAll('details').forEach(function(d){d.open=true})});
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


def tsukuru(out=OUT):
    t0 = time.time()
    D = Data()
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    kaku(out, CSS_NAME, css())
    kaku(out, JS_NAME, JS)
    kiroku = dict(page={}, kasanari=0, hikenai=D.hikenai)
    for i in D.page:
        P = Page(D, i)
        kaku(out, f"{i}.html", P.tsukuru())
        kiroku["page"][i] = P.kazu
        kiroku["kasanari"] += P.kasanari
    I = Ichiran(D)
    for no in D.bunya:
        kaku(out, bunya_file(no), I.bunya(no))
    if I.nashi_ids():
        kaku(out, NASHI, I.nashi())
    kaku(out, INDEX, I.top())
    kaku(out, KIROKU, json.dumps(kiroku, ensure_ascii=False, indent=1))
    size = sum(os.path.getsize(os.path.join(out, f)) for f in os.listdir(out))
    print(f"名前を引けないので出さなかった行 {len(D.hikenai)}、同じ中身なので1つにした kisai の行 {kiroku['kasanari']}")
    for x in D.hikenai[:50]:
        print("  - " + "　".join(str(y) for y in x))
    print(f"事業・制度のページ {len(D.page)}、分野の一覧 {len(D.bunya)}、置く先の無いものの一覧 {int(bool(I.nashi_ids()))}（{len(I.nashi_ids())}）、"
          f"入口 1、大きさ {size:,} バイト、{time.time() - t0:.0f}秒")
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
