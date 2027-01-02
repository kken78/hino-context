"""新しい版の論点ノートの画面の、テーマのページ（docs/design.md 4節の「テーマのページ」。2027-01-02）を作る。事業・制度をまたぐテーマ1つに1ページ
（build/gamen-ronten/<テーマの論点の ID>.html）。tools/ronten_gamen.py が、ほかのページと一緒に作る。

材料は、テーマのまとめの9つの表（SCHEMA.md 9.17）と、ページの表の説明の文、inputs-ronten.lock.json の版の入力の一般質問の表（日と題）だけ。表の文は字のまま出す
（西暦も直さない）。数は、表の行から数える。画面の言葉は docs/design.md 3節の表から読み、ここに書かない。年月の入った言葉は、表の区切りの日から入れる。
部品とスタイルは、事業・制度のページと同じもの（tools/ronten_gamen.py の Buhin と tools/ronten_gamen.css）を使う。
"""
import collections
import re

import inputs
import ronten_gamen as rg
import ronten_hyo as rh

E, M, hi = rg.E, rg.M, rg.hi
SHITSUMON_SHU = ("背景", "課題", "求め")          # 質問の要旨に出す、項目の種類（並びの順）。残りの「答弁」は、答弁の要旨
TOBEN = "答弁"
# 欄の id → 見出しの文の ID、欄の帯の短い名前の文の ID、初めの形（None は開け閉めの無い欄、True は閉じておく欄）
RAN = {"s-zentai": ("rg-th-zentai", "", None), "s-hyo": ("rg-th-hyo", "rg-th-hyo-m", None), "s-hontai": ("rg-th-hontai", "rg-th-hontai-m", None),
       "s-kanren": ("rg-th-kanren", "rg-th-kanren-m", True), "s-mae": ("rg-th-mae", "rg-th-mae-m", True),
       "s-ichiran": ("rg-th-ichiran", "gamen-t-qno", True), "s-about": ("gamen-about", "gamen-side-page", True)}


def mae_tsuki(d):
    """日 → その前の月（「2020-07-11」→「2020-06」）。"""
    y, m = int(d[:4]), int(d[5:7])
    return f"{y - (m == 1)}-{(m - 2) % 12 + 1:02d}"


def wake(s):
    return [x for x in s.split(",") if x]


class Hyo:
    """テーマ1つの、9つの表の行。"""

    def __init__(self, i):
        def t(n):
            return [x for x in rh.read_tsv(f"taio/ronten-thema{n}.tsv") if x.get("ronten", i) == i or n == "-komoku"]
        self.thema, = t("")
        self.shitsumon, self.midashi, self.toku, self.zentai, self.taio = (t(f"-{n}") for n in ("shitsumon", "midashi", "tokubetsu", "zentai", "dekigoto"))
        self.mid = {m["id"]: m for m in self.midashi}
        self.komoku = [x for x in t("-komoku") if x["midashi"] in self.mid]
        self.tsui = {x["id"]: x for x in t("-tsui")}
        self.deki = {x["id"]: x for x in rh.read_tsv("teigi/dekigoto.tsv")}


class Thema(rg.Buhin):
    """テーマのページ1つ。i は、テーマの論点の ID。"""

    TOJI_RONTEN, TSUGI_RONTEN, ICHIRAN = "rg-th-toji", "rg-th-tsugi", "rg-th-group-ichiran"

    def __init__(self, D, i):
        super().__init__(D)
        self.i, self.T = i, Hyo(i)
        T = self.T
        self.ippan = {("iq:" + x["from"], x["n"]): x for x in inputs.read_tsv(D.inp.read_bytes(rg.HS, "data/ippan.tsv"), "ippan.tsv")}
        self.keika = {x["id"]: x for v in D.keika.values() for x in v}
        # 対象の期間の初めの日、その前の期間を分ける日（無ければ空）、年度の中を分ける日（無ければ空）
        self.kugiri, self.shimon, self.ninki = (T.deki[T.thema[c]]["hi"] if T.thema[c] else "" for c in ("kugiri", "kugiri_mae", "kugiri_nendo"))
        self.km = rg.group(T.komoku, "midashi")
        self.oya = {}                      # ページの中の論点 → 入っている、初めの事業・制度
        for p in D.page:
            for n in D.naka.get(p, []):
                self.oya.setdefault(n, p)
        self.ki = list(dict.fromkeys(x["ki"] for x in T.zentai))          # 時期（全体の要約の表の順）
        self.jotai = collections.defaultdict(collections.Counter)
        self.mita, self.tsukatta, self.nashi_id = set(), set(), set()
        self.kazu = collections.OrderedDict()          # 作った記録：出した行の数

    # ---- 引く ----

    def q(self, x):
        return x["shitsumon"], x["n"]

    def hiq(self, q):
        """質問項目 → 質問の日。"""
        return self.ippan[q]["date"]

    def hi_tsui(self, i):
        return self.hiq(self.q(self.T.tsui[i]))

    def jiki(self, d):
        """日 → 時期。年度の中を分けた年度は、分ける日の前と後。"""
        n = rg.nendo(d)
        if n in self.ki:
            return n
        k = [k for k in self.ki if k.startswith(n + "（")]
        if len(k) != 2:
            rg.tomeru(f"テーマの時期が決まらない（{self.i} {d}）")
        return k[d >= self.ninki]

    def jiki_html(self, k):
        """時期の名前。括弧の中では折り返さない。"""
        a, b, z = k.partition("（")
        return f'<span data-d>{E(a)}{f"<span class=rg-orazu>{E(b + z)}</span>" if b else ""}</span>'

    def jiki_id(self, m, k):
        """論点のグループの、個別の質問と答弁の中の、時期の見出しの id。"""
        return f"n-{m}-k{self.ki.index(k) + 1}"

    def hitotachi(self, moto):
        out = [self.D.hatsugen(m) for m in wake(moto)]
        if None in out:
            rg.tomeru(f"テーマの表の発言を引けない（{moto}）")
        return out

    def hito_narabi(self, moto):
        return "、".join(dict.fromkeys(self.hito(h) for h in self.hitotachi(moto)))

    def links(self, moto):
        """会議録の該当発言へのリンクの行。2つ以上あるときは、2つめからは番号だけを見せ、読み上げには言葉も出す。"""
        h, j = [], self.b("rg-link")
        for n, x in enumerate(self.hitotachi(moto), 1):
            a = self.kaigi_link(x)
            h.append(a if n == 1 else a.replace(f">{j}<", f'><span class="ln-sr">{j} </span>{n}<', 1))
        return f'<p class="ln-hosoku rg-hokalink">{"".join(h)}</p>' if h else ""

    def bun(self, s, j):
        """生成AIが書いた文。同じ文が2か所以上に出るときは、状態を1つと数える。"""
        if (s, j) not in self.mita:
            self.mita.add((s, j))
            self.jotai["bun"][j] += 1
        return M(s)

    def nendo_hito(self, ts, giin):
        """対の並び → 質問の年度（giin なら、質問した議員を添える）。新しい順。"""
        d = collections.OrderedDict()
        for t in sorted(sorted(ts, key=lambda t: t["id"]), key=lambda t: self.hiq(self.q(t)), reverse=True):
            v, a = d.setdefault(rg.nendo(self.hiq(self.q(t))), []), self.hito(self.hitotachi(t["toi"])[0])
            if a not in v:
                v.append(a)
        return "／".join(E(n) + ("　" + "、".join(v) if giin else "") for n, v in d.items())

    def ronten(self, x):
        """項目に対応する論点の名前。事業・制度のページか、その中の論点へのリンク。テーマのために足した論点は、ページが無いので、名前だけを出す
        （初めの1か所に、検索の結果から移る先の id を付ける）。"""
        out = []
        if x["ronten"]:
            self.jotai["ronten"][x["ronten_yomi"]] += 1
        for i in wake(x["ronten"]):
            na = M(self.D.name(i))
            f = f"{i}.html" if i in self.D.page else f"{self.oya[i]}.html#n-{i}" if i in self.oya else ""
            if f:
                out.append(f'<a href="{f}">{na}</a>')
                continue
            if i not in self.D.naka[self.i]:
                rg.tomeru(f"テーマの項目の論点に、ページも、テーマの論点に入る行も無い（{x['id']} {i}）")
            out.append(f'<span{"" if i in self.nashi_id else f" id=n-{i}"}>{na}</span>')
            self.nashi_id.add(i)
        return f'<p class="ln-hosoku rg-hokalink"><span class="ln-sr">{self.b("rg-ronten")}</span>{"".join(out)}</p>' if out else ""

    # ---- 論点のグループ1つ ----

    def atarashii(self, xs, hi_):
        """日の新しい順。同じ日のものは、もとの順のまま。"""
        return sorted(xs, key=hi_, reverse=True)

    def komoku(self, x):
        ts = [self.T.tsui[i] for i in wake(x["tsui"])]
        self.tsukatta.update(wake(x["tsui"]))
        toben = x["shu"] == TOBEN
        a = f'<p class="rg-nendo">{self.hito_narabi(",".join(t["moto"] for t in ts))}</p>' if toben else ""
        return f'<li>{a}<p>{self.bun(x["bun"], x["bun_jotai"])}</p><p class="ln-hosoku">{self.nendo_hito(ts, not toben)}</p>{self.ronten(x)}</li>'

    def narabe(self, ks, shu, tojiru):
        """種類1つの項目の並び。もとの対の質問の、いちばん新しい日が新しい順。tojiru なら、初めの MISERU を見せ、残りをたたむ。"""
        xs = self.atarashii([x for x in ks if x["shu"] == shu], lambda x: max(map(self.hi_tsui, wake(x["tsui"]))))
        return self.tatamu([self.komoku(x) for x in xs], rg.MISERU if tojiru else len(xs), ul="rg-items", shu=[self.K.D("項目の種類", shu)] * len(xs)) if xs else ""

    def youshi(self, ks, tojiru, na=None):
        """質問の要旨（左）と、答弁の要旨（右）。na（list）を渡すと、見出しに id を付けて、「この中の並び」に足す。"""
        h = "".join(f'<p class="rg-nendo">{E(self.K.D("項目の種類", s))}</p>{li}' for s in SHITSUMON_SHU for li in [self.narabe(ks, s, tojiru)] if li)
        out = "".join(f'<div><p class="rg-ko"{self.id_(na, t)}>{E(t)}</p>{x}</div>'
                      for t, x in ((self.K.B("rg-th-toi"), h), (self.K.D("項目の種類", TOBEN), self.narabe(ks, TOBEN, tojiru))) if x)
        return f'<div class="rg-2retsu">{out}</div>' if out else ""

    def id_(self, na, t):
        """「この中の並び」に足して、id の属性を返す。"""
        if na is None:
            return ""
        na.append((f"h-{self.ima}-{len(na) + 1}", t, 0))
        return f' id="{na[-1][0]}"'

    def tatami_id(self, na, t, n, naka):
        """名前と数のあるたたみの行。「この中の並び」に足す。"""
        t = f"{t}（{n}）"
        i = self.id_(na, t)
        return self.tatami(E(t), naka).replace("<details", f"<details{i}", 1)

    def youyaku(self, s, j, tojiru, na=None):
        """要約。tojiru なら、「要約を表示」でたたむ（「すべて開く」では開かないので、「残りを表示」と同じ部品にする）。"""
        t = self.K.B("rg-youyaku")
        p = f"<p>{rg.yo(self.bun(s, j))}</p>"
        if not tojiru:
            return f'<p class="rg-ko"{self.id_(na, t)}>{E(t)}</p>{p}'
        return f'<details class="ln-keika-mae rg-mae"{self.id_(na, t)}>{self.maru("rg-th-youyaku")}<div class="rg-maein">{p}</div></details>'

    def atama(self, q):
        """質問項目の、日、質問した議員、題。"""
        p = self.ippan[q]
        return (f'<header><p class="ln-hosoku rg-hi"><span>{E(hi(p["date"]))}</span><span>{M(self.K.B("rg-giin", name=self.D.sid[p["from"]]["name"]))}</span></p>'
                f'<p class="rg-na">{M(p["title"])}</p></header>')

    def kumi(self, toi, kotae, sai=False):
        """質問（左）と答弁（右）の組。toi は (文の HTML, 発言)、kotae は (文の HTML, 発言, 文の前に出す HTML)。発言の無い答弁は、掲載していないことだけを書く。"""
        s = f'<span class="rg-shirushi">{self.b("rg-th-sai")}</span>' if sai else ""
        h = f'<div class="ln-turn toi"><p class="spk"><span class="role">{self.b("gamen-role-toi")}</span>{s}</p><p>{rg.yo(toi[0])}</p>{self.links(toi[1])}</div>'
        if kotae[1]:
            h += (f'<div class="ln-turn kotae"><p class="spk"><span class="role">{self.b("gamen-role-kotae")}</span><span>{self.hito_narabi(kotae[1])}</span></p>'
                  f'{kotae[2]}<p>{rg.yo(kotae[0])}</p>{self.links(kotae[1])}</div>')
        else:
            h += f'<p class="ln-hosoku">{self.b("rg-th-nashi")}</p>'
        return f'<div class="rg-kumi">{h}</div>'

    def tokubetsu(self, xs):
        """質疑を受けての特別職の答弁。質問項目ごとにまとめる。"""
        g = collections.OrderedDict()
        for x in xs:
            uketa = f'<p class="ln-hosoku">{self.b("rg-th-uketa")}：{self.bun(x["uketa"], x["uketa_jotai"])}</p>'
            g.setdefault(self.q(x), []).append(self.kumi((self.bun(x["toi_yoshi"], x["toi_yoshi_jotai"]), x["toi"]), (self.bun(x["yoshi"], x["yoshi_jotai"]), x["moto"], uketa)))
        return "".join(f'<article class="ln-qa">{self.atama(q)}<div class="body">{"".join(v)}</div></article>' for q, v in g.items())

    def kobetsu(self, ids, m=""):
        """個別の質問と答弁。質問項目ごとにまとめ、日の新しい順に並べる（1つの質問項目の中は、表の順）。m は、時期の見出しに、時期の表から移る先の
        id を付けるときの、論点のグループの ID。"""
        T, g = self.T, collections.OrderedDict()
        for i in self.atarashii(sorted(ids, key=lambda i: (self.q(T.tsui[i]), i)), self.hi_tsui):
            g.setdefault(self.q(T.tsui[i]), []).append(T.tsui[i])
        h, mae = "", None
        for q, ts in g.items():
            k = self.jiki(self.hiq(q)) if m else rg.nendo(self.hiq(q))
            if k != mae:
                h += f'<p class="rg-nendo"{f" id={self.jiki_id(m, k)}" if m else ""}>{M(k) if m else E(k)}</p>'
                mae = k
            r = "".join(self.kumi((self.bun(t["ronshi"], t["ronshi_jotai"]), t["toi"]), (self.bun(t["toben"], t["toben_jotai"]) if t["moto"] else "", t["moto"], ""), t["saishitsumon"] == "あり") for t in ts)
            h += f'<article class="ln-qa">{self.atama(q)}<div class="body">{r}</div></article>'
        return h

    def mae(self, m, ks, toku, tojiru, na=None):
        """対象の期間より前の質問と答弁の、要約、要旨、特別職の答弁。「前」を分ける日があれば、その前と後で分ける（項目は、もとの対の1つでも後なら、後）。"""
        h = self.youyaku(m["yoyaku_mae"], m["yoyaku_mae_jotai"], tojiru, na) if m["yoyaku_mae"] else ""
        a, b = hi(self.shimon[:7]), hi(mae_tsuki(self.kugiri))
        for t, ato in ((self.b("rg-th-saku", a=a, b=b), True), (self.b("rg-th-saki", a=a), False)):
            x = [x for x in ks if any(self.hi_tsui(i) >= self.shimon for i in wake(x["tsui"])) == ato]
            y = [x for x in toku if (self.hiq(self.q(x)) >= self.shimon) == ato]
            if x or y:
                h += f'<p class="rg-h3 rg-na">{t}</p>{self.youshi(x, tojiru)}' + (f'<p class="rg-ko">{self.b("rg-th-toku")}</p>{self.tokubetsu(y)}' if y else "")
        return h

    def ids(self, ks):
        return list(dict.fromkeys(i for x in ks for i in wake(x["tsui"])))

    def qs(self, ks):
        return {self.q(self.T.tsui[i]) for i in self.ids(ks)}

    def kikan(self, m):
        """論点のグループの項目を、対象の期間と、それより前に分ける。"""
        return [[x for x in self.km[m["id"]] if x["ki"] == k] for k in ("あと", "前")]

    def gyo_atama(self, m):
        """論点のグループの行の (id, 名前の HTML, 質問項目の数と最も新しい日の HTML)。行と、左の一覧で、同じものを使う。"""
        a, b = self.kikan(m)
        q = self.qs(a or b)
        return f'n-{m["id"]}', M(m["name"]), f'<span>{self.b("gamen-t-qno")} {len(q)}</span> <span>{self.saishin(max(map(self.hiq, q)), sr=True)}</span>' if q else ""

    def group(self, m, tsugi=None):
        """論点のグループの行1つ。tsugi は、次の論点のグループ (id, 名前の HTML)。"""
        i, na, kz = self.gyo_atama(m)
        self.jotai["namae"][m["name_jotai"]] += 1
        self.ima, narabi = m["id"], []
        a, b = self.kikan(m)
        toku = self.atarashii(sorted((x for x in self.T.toku if m["id"] in wake(x["midashi"])), key=lambda x: (self.q(x), x["moto"])), lambda x: self.hiq(self.q(x)))
        ta, tb = ([x for x in toku if (self.hiq(self.q(x)) >= self.kugiri) == f] for f in (True, False))
        self.kazu["toku"] = self.kazu.get("toku", 0) + len(toku)
        h = self.youyaku(m["yoyaku"], m["yoyaku_jotai"], True, narabi) if m["yoyaku"] else ""
        h += self.youshi(a, True, narabi)
        if ta:
            h += self.tatami_id(narabi, self.K.B("rg-th-toku"), len(ta), f'<p class="ln-hosoku">{self.b("rg-th-toku-setsu")}</p>{self.tokubetsu(ta)}')
        if a:
            h += self.tatami_id(narabi, self.K.B("rg-th-kobetsu"), len(self.ids(a)), self.kobetsu(self.ids(a), m["id"]))
        if b or tb or m["yoyaku_mae"]:
            j = self.ids(b)
            if m["oki"] == "前だけ":          # この欄の論点のグループは、期間が1つなので、たたまずに見せる
                h += self.mae(m, b, tb, True, narabi) + (self.tatami_id(narabi, self.K.B("rg-th-kobetsu"), len(j), self.kobetsu(j)) if j else "")
            else:                # 開く操作を2回までにするため、この中では、要約、要旨の残り、個別の質問と答弁をたたまない
                x = self.mae(m, b, tb, False) + (f'<p class="rg-ko">{self.b("rg-th-kobetsu")}<span class="ln-hosoku">{len(j)}</span></p>{self.kobetsu(j)}' if j else "")
                h += self.tatami_id(narabi, self.K.B("rg-th-maeran", a=hi(mae_tsuki(self.kugiri))), f'{self.K.B("gamen-t-qno")} {len(self.qs(b))}', x)
        zen = h.count('<details class="ln-more') + h.count('<details id="') > 1
        return (f'<details class="rg-naka" id="{i}"><summary><h3>{na}</h3><span class="ln-hosoku">{kz}</span></summary>{self.sosa(zen)}'
                f'<div class="rg-nakain">{h}{self.hari(na, True, zen, "h-" + m["id"], narabi if len(narabi) > 1 else ())}{self.owari(True, tsugi)}</div></details>')

    def groups(self, ms):
        return [self.group(m, self.gyo_atama(z)[:2] if z else None) for m, z in zip(ms, ms[1:] + [None])]

    # ---- 欄 ----

    def zentai(self):
        """全体の要約の1段階め：時期ごとのまとめと、開いて読む、質問の行と答弁の行。"""
        T, ko = self.T, {x["id"]: x for x in self.T.komoku}
        h = f'<p class="ln-hosoku">{self.b("rg-th-ninki", n=rg.nendo(self.ninki), a=hi(self.ninki[:7]))}</p>' if self.ninki else ""
        self.kazu["zentai"] = len(T.zentai)

        def li(x, k):
            ks = [ko[i] for i in wake(x["komoku"])]
            d = ""
            if x["shu"] == TOBEN:          # 答弁した職（その時期の答弁だけ）
                d = "、".join(dict.fromkeys(M(a["x"]["role"]) for y in ks for i in wake(y["tsui"]) if self.jiki(self.hi_tsui(i)) == k for a in self.hitotachi(T.tsui[i]["moto"])))
            s = f' <span class="rg-shirushi">{E(self.K.D("全体の要約の印", x["shirushi"]))}</span>' if x["shirushi"] else ""
            m = "".join(f'<a href="#n-{i}">{M(T.mid[i]["name"])}</a>' for i in dict.fromkeys(y["midashi"] for y in ks))
            return f'<li>{f"<p class=rg-nendo>{d}</p>" if d else ""}<p>{self.bun(x["bun"], x["bun_jotai"])}{s}</p><p class="ln-hosoku rg-hokalink">{m}</p></li>'
        for k in self.ki:
            g = rg.group([x for x in T.zentai if x["ki"] == k], "shu")
            naka = "".join(f'<div><p class="rg-ko">{self.b(t)}</p><ul class="rg-items">{"".join(li(x, k) for x in g[s])}</ul></div>'
                           for t, s in (("rg-th-toriage", "質問"), ("rg-th-omona", TOBEN)) if g[s])
            h += (f'<div class="rg-gyo rg-jiki"><h3 class="rg-h3n">{self.jiki_html(k)}</h3>' + "".join(f'<p>{rg.yo(self.bun(x["bun"], x["bun_jotai"]))}</p>' for x in g["まとめ"])
                  + f'<details class="ln-more">{self.maru("rg-th-hirake", n=len(g["質問"]) + len(g[TOBEN]))}<div class="rg-2retsu">{naka}</div></details></div>')
        return h

    def deki_jun(self):
        """時期 → [(番号, 出来事)]。対象の期間の出来事を、古い順に並べる。年度だけの日は、その年度の初めに置く。"""
        def key(x):
            return re.sub(r"^(\d{4})年度$", r"\1-04-01", x["hi"].split(";")[0])
        ari = {x["dekigoto"] for x in self.T.taio} | {self.T.thema[c] for c in ("kugiri", "kugiri_mae", "kugiri_nendo")}
        out = collections.OrderedDict((k, []) for k in self.ki)
        for n, x in enumerate(sorted((x for x in self.T.deki.values() if x["id"] in ari and key(x) >= self.kugiri), key=key), 1):
            out[self.jiki(key(x))].append((n, x))
        return out

    def deki_hi(self, s):
        return "、".join(rg.nen(int(x[:4])) + "度" if x.endswith("年度") else hi(x) for x in s.split(";"))

    def deki_moto(self, moto):
        """出来事のもとの発言と資料。経過の行は、その行のもとの場所にする。"""
        out = []
        for m in wake(moto):
            if m.startswith("k") and m not in self.keika:
                rg.tomeru(f"出来事のもとの経過の行が無い（{m}）")
            for y in (wake(self.keika[m]["moto"]) if m.startswith("k") else [m]):
                if y.startswith("sp:"):
                    a, = self.hitotachi(y)
                    out.append(f'{E(hi(a["x"]["date"]))}　{self.hito(a)}　{self.kaigi_link(a)}')
                elif y.startswith("doc:") and "/" not in y:
                    s = self.D.doc[y[4:]]
                    out.append(self.soto(s["archive_url"] or s["url"], M(s["title"])))
                else:
                    out.append(self.shiryo_link(y))
        return "".join(f"<span>{x}</span>" for x in dict.fromkeys(out))

    def hyo(self):
        """全体の要約の2段階め：論点のグループと時期の表に、出来事を重ねたものと、出来事の一覧。"""
        T, deki, K = self.T, self.deki_jun(), self.K
        dm = rg.group(T.taio, "dekigoto")

        def th(k):
            a, _, z = k.partition("（")
            return f'<span data-d>{E(a[:2])}<br>{E(a[2:])}{f"<br>{E(z.rstrip("）"))}" if z else ""}</span>'
        tr = (f'<tr class="rg-deki"><th scope="row">{self.b("rg-th-dekigoto")}</th>'
              + "".join(f'<td>{" ".join(f"<a href=#d-{n}>{n}</a>" for n, _ in v)}</td>' for v in deki.values()) + "</tr>")
        for m in T.midashi:
            if m["oki"] == "本体":
                c = collections.Counter(self.jiki(self.hiq(q)) for q in self.qs(self.kikan(m)[0]))
                tr += (f'<tr data-m="{m["id"]}"><th scope="row"><a href="#n-{m["id"]}">{M(m["name"])}</a></th>'
                       + "".join(f'<td>{f"<a href=#{self.jiki_id(m["id"], k)}>{c[k]}</a>" if c[k] else ""}</td>' for k in self.ki) + "</tr>")
        na = self.b("rg-th-hyo")
        h = (f'<div class="ln-hyo-w" tabindex="0" role="region" aria-label="{na}"><table class="rg-jikihyo"><caption class="ln-sr">{na}</caption><thead><tr><th scope="col">{self.b("rg-th-group")}</th>'
             + "".join(f'<th scope="col">{th(k)}</th>' for k in self.ki) + f"</tr></thead><tbody>{tr}</tbody></table></div>")
        li = ""
        for k, v in deki.items():
            li += f'<h3 class="rg-nendo">{M(k)}</h3>' if v else ""
            for n, x in v:
                ms = "".join(f'<a href="#n-{y["midashi"]}">{M(T.mid[y["midashi"]]["name"])}</a>' for y in dm.get(x["id"], []))
                li += (f'<div class="rg-gyo" id="d-{n}"><p class="ln-hosoku">{n}　{E(self.deki_hi(x["hi"]))}</p><p class="rg-na">{M(x["name"])}</p><p>{rg.yo(self.bun(x["naiyo"], x["naiyo_jotai"]))}</p>'
                       + rg.dl([(self.b("rg-moto"), f'<span class="rg-src ln-hosoku">{self.deki_moto(x["moto"])}</span>'), (self.b("rg-th-kakawaru"), f'<span class="rg-hokalink">{ms}</span>' if ms else "")]) + "</div>")
        self.kazu["dekigoto"] = n = sum(map(len, deki.values()))
        return (f'<p class="ln-hosoku">{self.b("rg-th-hyo-setsu", a=K.B("rg-th-dekigoto"), b=K.B("rg-kazu-chui"))}</p>{h}'
                f'<details class="ln-keika-mae rg-mae">{self.maru("rg-th-dekigoto-e", n=n)}<div class="rg-maein">{li}</div></details>')

    def hontai(self):
        ms = [m for m in self.T.midashi if m["oki"] == "本体"]
        return f'<div class="rg-ron">{self.hidari(map(self.gyo_atama, ms))}<div class="rg-ronm">{"".join(self.groups(ms))}</div></div>'

    def kanren(self):
        """関連する議論：総合計画の分野ごとに、分野の番号の順。分野に分類していないものは、終わりに置く。"""
        g = rg.group([m for m in self.T.midashi if m["oki"] == "関連"], "bunya")
        nos = [n for n in self.D.bunya if n in g] + [""] * ("" in g)
        ms = [m for no in nos for m in g[no]]
        hs = dict(zip((m["id"] for m in ms), self.groups(ms)))
        h = ""
        for no in nos:
            a = f'<a href="{rg.bunya_file(no)}">{M(no + self.D.bunya[no][0])}</a>' if no else self.b("rg-th-bunya-nashi")
            h += f'<div class="rg-nh"><h3 class="rg-h3">{a}</h3></div>' + "".join(hs[m["id"]] for m in g[no])
        return h

    def ichiran(self):
        """読んだ質問項目の一覧。扱いごとに分け、古い順。"""
        h, n = "", 0
        for v in self.K.data["質問項目の扱い"]:
            li = []
            for x in sorted((x for x in self.T.shitsumon if x["ireta"] == v), key=lambda x: (self.hiq(self.q(x)), x["shitsumon"], int(x["n"]))):
                p = self.ippan[self.q(x)]
                self.jotai["shitsumon"][x["yomi"]] += 1
                r = f'<p class="ln-hosoku">{self.b("rg-th-riyu")}：{M(x["riyu"])}</p>' if x["riyu"] else ""
                li.append(f'<li><p class="ln-hosoku rg-hi"><span>{E(hi(p["date"]))}</span><span>{M(self.K.B("rg-giin", name=self.D.sid[p["from"]]["name"]))}</span></p><p>{M(p["title"])}</p>{r}</li>')
            n += len(li)
            h += f'<h3 class="rg-ko">{E(self.K.D("質問項目の扱い", v))}<span class="ln-hosoku">{len(li)}</span></h3>' + self.tatamu(li, rg.MISERU_ICHIRAN, ul="rg-items")
        self.kazu["shitsumon"] = n
        return h

    def about(self):
        h = rg.dl([self.K.gyo("rg-th-ab-ai"), self.K.gyo("rg-th-ab-moto"), (self.b("rg-kazu"), self.b("rg-kazu-chui"))])
        for s, t in (("bun", "rg-yomi-bun"), ("namae", "rg-th-yomi-namae"), ("ronten", "rg-th-yomi-ronten"), ("shitsumon", "rg-th-yomi-shitsumon")):
            c = self.jotai[s]
            if set(c) - set(self.K.data["状態"]):
                rg.tomeru(f"状態の字が、決まりに無い（{self.i} {s} {dict(c)}）")
            h += f'<h3 class="rg-h3">{self.b(t)}</h3>' + rg.dl([(E(self.K.D("状態", k)), str(c[k])) for k in self.K.data["状態"] if c[k]], "rg-dl rg-jotai")
        return h

    # ---- ページ ----

    def page_atama(self):
        """題、説明の文、「生成AIが書いた文です。」の行、数の枠。印刷の形が決まっていないので、印刷のボタンは置かない。"""
        p, sh = self.D.thema[self.i], self.T.shitsumon
        self.jotai["bun"][p["setsumei_jotai"]] += 1
        ds = [self.hiq(self.q(x)) for x in sh]
        a, z = hi(self.kugiri[:7]), hi(max(ds)[:7])
        ireta = next(iter(self.K.data["質問項目の扱い"]))
        waku = [(self.b("rg-th-yonda"), len(sh)), (self.b("rg-th-kara", a=a), sum(d >= self.kugiri for d in ds)), (E(self.K.D("質問項目の扱い", ireta)), sum(x["ireta"] == ireta for x in sh))]
        li = "".join(f'<li><a href="#s-ichiran"><span class="l">{t}</span><span class="v">{n}</span></a></li>' for t, n in waku)
        li += f'<li class="rg-kikan"><a href="#s-zentai"><span class="l">{self.b("rg-th-kikan")}</span><span class="v">{self.b("kikan", a=a, z=z)}</span></a></li>'
        return (self.crumb_html(self.crumb()) + f'<h1 class="ln-title">{M(self.D.name(self.i))}</h1><div class="rg-atama"><div><p class="ln-ibun">{M(p["setsumei"])}</p><p class="ln-hosoku">{self.b("rg-ai")}</p></div>'
                f'<ul class="ln-kazu ln-waku rg-waku rg-matome" style="--rg-n:{len(waku)}">{li}</ul></div>')

    def tsukuru(self):
        oki = collections.Counter(m["oki"] for m in self.T.midashi)
        if set(oki) - {"本体", "関連", "前だけ"}:
            rg.tomeru(f"見出しの置き場所が、決まりに無い（{dict(oki)}）")
        atama = self.page_atama()
        naka = {"s-zentai": (self.zentai(), ""), "s-hyo": (self.hyo(), ""), "s-hontai": (self.hontai(), oki["本体"]), "s-kanren": (self.kanren(), oki["関連"]),
                "s-mae": ("".join(self.groups([m for m in self.T.midashi if m["oki"] == "前だけ"])), oki["前だけ"]), "s-ichiran": (self.ichiran(), len(self.T.shitsumon))}
        naka = {i: x for i, x in naka.items() if x[0]}
        naka["s-about"] = (self.about(), "")          # 状態の数を数え終わってから作る
        if self.nashi_id != set(self.D.naka[self.i]):
            rg.tomeru(f"テーマの論点に入る論点のうち、ページに名前の出ていないものがある（{sorted(set(self.D.naka[self.i]) - self.nashi_id)}）")
        a = hi(mae_tsuki(self.kugiri))
        ran = [(i, self.b(RAN[i][0], a=a), self.b(RAN[i][1], a=a) if RAN[i][1] else "", RAN[i][2], *x) for i, x in naka.items()]
        honbun = ""
        for n, (i, t, _, tojiru, h, kz) in enumerate(ran):
            h += self.owari(tsugi=ran[n + 1][:2] if n + 1 < len(ran) else None) if tojiru is not None else ""
            honbun += rg.sec(i, t, h, kz, sen=i != "s-hontai", tojiru=tojiru, sosa=self.zen() if i == "s-hontai" else "")
        self.kazu.update(midashi=len(self.T.midashi), komoku=len(self.T.komoku), tsui=len(self.tsukatta), tsui_zen=len(self.T.tsui))
        hontai = [self.gyo_atama(m)[:2] for m in self.T.midashi if m["oki"] == "本体"]
        return self.waku(self.D.name(self.i), atama, [rg.koumoku_menu(i, t, kz, m) for i, t, m, _, _, kz in ran], honbun, naka=hontai)
