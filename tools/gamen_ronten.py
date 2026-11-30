"""論点のページ（docs/design.md 4節の「論点ノートの画面」）。MCP の応答（issue の続きの全部）から、論点1つを1つの HTML にする。
部品とページの枠は gamen.py。画面の言葉は docs/design.md の定型文（gamen- の行）。

ページは tools/build_gamen.py がまとめて作る（論点のページどうしのリンクと、論点を探すと同じ置き先を使うため）。
"""
import re

import gamen
from gamen import E

# 節ごとに、初めから表示する件数（残りは開け閉め）
SHOW = {"shiryo": 3, "setsumei": 3, "kongo": 99, "yosan": 3, "matome": 5, "issho": 5, "mokuteki": 3}
OPEN_Q = 5  # 初めから開いておく質問のカードの数（2026-11-30 の依頼者の決定）
KANREN_MAX = 3  # 「予算の事業があります」に挙げる関連する論点の数の上限

ORDER = ["shiryo", "gikai", "yosan", "setsumei", "kongo", "mokuteki", "matome", "issho"]


def kazu_bun(K, k, n):
    """節の見出しの横の件数の文。"""
    if k in ("shiryo", "setsumei", "kongo"):
        return K.bun("gamen-kazu-kijutsu", n=n)
    if k == "gikai":
        return K.bun("gamen-kazu-shitsumon", n=n)
    if k == "yosan":
        return K.bun("gamen-kazu-jigyo", n=n)
    if k in ("matome", "issho"):
        return K.bun("gamen-kazu-ronten", n=n)
    return K.bun("gamen-kazu", n=n)


def nokori_bun(K, k, n):
    """開け閉めの「残りの…件を表示」の文。"""
    if k == "yosan":
        return K.bun("gamen-nokori-jigyo", n=n)
    if k in ("matome", "issho"):
        return K.bun("gamen-nokori-ronten", n=n)
    return K.bun("gamen-nokori-kijutsu", n=n)


def section_names(D):
    """節の名前（応答の見出しの字。docs/design.md から読む）。"""
    T = D.teikei
    b = gamen.base_name
    return {
        "shiryo": b(T["mcp-midashi-issue-shiryo"]),
        "gikai": b(T["mcp-midashi-issue-gikai"].replace("（{n}件）", "")),
        "yosan": b(T["mcp-midashi-issue-yosan"]),
        "setsumei": b(T["mcp-midashi-issue-setsumei"]),
        "kongo": b(T["mcp-midashi-issue-kongo"]),
        "mokuteki": D.taio["つながりの記録 link が「目的と手段」"],
        "matome": b(T["mcp-midashi-issue-matome"]),
        "issho": b(T["mcp-midashi-issue-issho"]),
    }


class Ronten:
    def __init__(self, D, iid, files, bas, yoten_mode=True, zen_soto=False):
        self.D = D
        self.iid = iid
        self.files = files
        self.bas = bas
        self.K = gamen.Kesu(D)
        self.F = gamen.Fuda(D)
        self.KJ = gamen.Kiji(D, self.F)
        self.N = section_names(D)
        self.title, self.lead, self.secs, self.heads = gamen.read_issue(
            D, iid, keep_issue=(self.N["matome"], self.N["issho"]))
        # この論点の町の資料（資料ごとの形の応答だけにある）
        ich = D.teikei.get("mcp-midashi-issue-shiryo-ichiran")
        self.ichiran = self.secs.pop(gamen.base_name(ich), None) if ich else None
        names = set(self.N.values())
        extra = [s for s in self.secs if s not in names]
        if extra:
            raise SystemExit(f"止めた：画面の並びに無い節が応答にある（{iid}）：{extra}")
        T = D.teikei
        # 町の資料の記述が無い論点は、応答に節の見出しと「まだ載せていません」の文だけがある。
        # 節としては出さず、このページに載せていない情報に回す。ほかの0件の節は、知らない形なので止まる。
        for k, sec in list(self.secs.items()):
            if sec.count() == 0 and k != self.N["gikai"]:
                texts = [p for g in sec.groups.values() for p in g.pre + g.post]
                if k == self.N["shiryo"] and texts == [T["mcp-issue-shiryo-nashi"]]:
                    del self.secs[k]
                else:
                    raise SystemExit(f"止めた：記述の無い節がある（{iid}）：{k} {texts}")
        self.yoten = None
        if yoten_mode:
            import gamen_yoten
            self.yoten = gamen_yoten.Hyoji(D, iid, self.KJ, soto=zen_soto, files=files)
        self.shirushi_re = [re.compile(gamen.tmpl_re(T[k])) for k in ("yomi-setsumei", "kisai-yomi-setsumei")]

    def name(self):
        return self.K.kagi.sub("", self.title)

    def sec(self, k):
        return self.secs.get(self.N[k])

    def take_shirushi(self):
        """表示の見方を述べた応答の文を、節の頭から抜き出す（「このページについて」に移す）。"""
        out = []
        for s in self.secs.values():
            for g in s.groups.values():
                keep = []
                for p in g.pre:
                    if any(r.fullmatch(p) for r in self.shirushi_re):
                        if p not in out:
                            out.append(p)
                    else:
                        keep.append(p)
                g.pre = keep
        return out

    # ---- 数 ----

    def count(self, k, s):
        if k == "gikai":
            return len(s.groups[""].items)
        return s.count()

    def gikai_kinds(self):
        """議会での質問の、一般質問と議案への質疑の数（質問の行の2つめの字）。"""
        s = self.sec("gikai")
        out = {}
        if s is None:
            return out
        for q in s.groups[""].items:
            parts = q.text.split("　")
            k = parts[1] if len(parts) > 1 else ""
            out[k] = out.get(k, 0) + 1
        return out

    def shiryo_names(self):
        """町の資料の記述の、資料の数（資料ごとの見出しか、もとの資料の行の資料の名前で数える）。"""
        s = self.sec("shiryo")
        if s is None:
            return 0
        if any(h for h in s.groups):
            return len([h for h in s.groups if h])
        moto = self.D.taio["資料の一覧の表 namae と、shiryo のページ"] + "："
        names = set()
        for it in s.groups[""].items:
            for k in it.kids:
                if k.text.startswith(moto):
                    names.add(re.split(r"　\d+ページ", k.text[len(moto):])[0])
        return len(names)

    def tiles_html(self):
        D, K = self.D, self.D.K
        b = gamen.base_name
        items = []
        s = self.sec("shiryo")
        n = s.count() if s else 0
        items.append((self.N["shiryo"], n, K.bun("gamen-tani-ken"), K.bun("gamen-tile-shiryo-sub", n=self.shiryo_names()) if n else "",
                      "s-shiryo", K.bun("gamen-tile-go-shiryo")))
        s = self.sec("gikai")
        n = self.count("gikai", s) if s else 0
        # 補いは、質問の種類（一般質問、議案への質疑。応答の質問の行の字）ごとの数
        sub = "・".join(f"{k} {v}" for k, v in self.gikai_kinds().items()) if n else ""
        items.append((self.N["gikai"], n, K.bun("gamen-tani-ken"), sub, "s-gikai", K.bun("gamen-tile-go-gikai")))
        s = self.sec("yosan")
        n = s.count() if s else 0
        heads = [h for h, g in s.groups.items() if h and g.items] if s else []
        items.append((self.N["yosan"], n, K.bun("gamen-tani-ken"), K.bun("gamen-tile-yosan-sub", n=len(heads)) if heads else "",
                      "s-yosan", K.bun("gamen-tile-go-yosan")))
        items.append((b(K.bun("midashi-hyo")), 0, K.bun("gamen-tani-ken"), K.bun("gamen-nai-suji"), None, None))
        return gamen.tiles(items, K.bun("gamen-tiles-aria-ronten"))

    # ---- 節 ----

    def shiryo_ids(self):
        """町の資料の記述の、資料ごとの見出し（### ）→ ページの中の ID。新しい順の形の応答（見出しが無い）は空。"""
        s = self.sec("shiryo")
        if s is None:
            return {}
        return {self.K.kagi.sub("", h): f"s-shiryo-{i}" for i, h in enumerate([h for h in s.groups if h], 1)}

    def ichiran_rows(self):
        """この論点の町の資料の行 → [(資料の名前, 記述の数, 質問の数, 策定中の質問の数か None)]。"""
        T = self.D.teikei
        rxs = [(re.compile("^" + gamen.tmpl_re(T[k]) + "$"), k) for k in ("shiryo-ichiran-gyo-sakutei", "shiryo-ichiran-gyo")]
        out = []
        for it in self.ichiran.groups[""].items:
            for rx, k in rxs:
                m = rx.match(it.text)
                if m:
                    out.append((m.group(1), m.group(2), m.group(3), m.group(4) if k.endswith("sakutei") else None))
                    break
            else:
                raise SystemExit(f"止めた：mcp-midashi-issue-shiryo-ichiran の節の行が読めない（{self.iid}）：{it.text}")
        return out

    def ichiran_html(self):
        """この論点の町の資料の一覧。欄の頭に並びの根拠の文、次に資料ごとの行（資料の名前は、その資料の記述へのリンク）、
        最後に一覧の説明の文（開け閉め）。無ければ空。"""
        if self.ichiran is None:
            return ""
        T, K = self.D.teikei, self.D.K
        ids = self.shiryo_ids()
        g = self.ichiran.groups[""]
        setsumei = T["shiryo-ichiran-setsumei"]
        if setsumei not in g.pre:
            raise SystemExit(f"止めた：shiryo-ichiran-setsumei の文が無い（{self.iid}）")
        narabi = [p for p in g.pre if p != setsumei]
        li = []
        for name, n, q, s in self.ichiran_rows():
            if name not in ids:
                raise SystemExit(f"止めた：mcp-midashi-issue-shiryo-ichiran の節の資料が、mcp-midashi-issue-shiryo の節の見出しに無い（{self.iid}）：{name}")
            nm, dt = split_date(name, self.D.taio["資料の一覧の表 hiduke が空"])
            # 数の字は、docs/design.md の行の文（shiryo-ichiran-gyo・-sakutei）を「　」で分けたもの
            t = T["shiryo-ichiran-gyo-sakutei" if s is not None else "shiryo-ichiran-gyo"].split("　")
            if len(t) != 3 or t[0] != "{shiryo}":
                raise SystemExit("止めた：shiryo-ichiran-gyo の文の形が、試作の読み方と違う")
            nt = t[1].replace("{n}", n)
            qs = t[2].replace("{q}", q).replace("{s}", s or "")
            li.append(f'<li><a href="#{ids[name]}"><span class="nmw"><span class="nm namae">{E(nm)}</span>'
                      + (f'<span class="dt">{E(dt)}</span>' if dt else "") + "</span>"
                      f'<span class="n">{E(nt)}</span><span class="n">{E(qs)}</span></a></li>')
        inner = (f'<div class="ln-narabi">{gamen.p_html(narabi, self.F)}</div>'
                 + f'<ul class="ln-docs">{"".join(li)}</ul>' + gamen.p_html(g.post, self.F)
                 + f'<details class="ln-more"><summary>{E(K.bun("gamen-ichiran-about"))}</summary>'
                 + gamen.p_html([setsumei], self.F) + "</details>")
        return gamen.sec("s-docs", gamen.base_name(T["mcp-midashi-issue-shiryo-ichiran"]), K.bun("gamen-kazu-shiryo", n=len(li)), inner)

    def generic(self, k, s, P):
        show = SHOW.get(k, 3)
        rw = lambda n: nokori_bun(self.D.K, k, n)  # noqa: E731
        out = []
        if k == "shiryo" and any(h for h in s.groups):
            return self.shiryo_html(s, show, rw)
        for head, g in s.groups.items():
            if head:
                cnt = kazu_bun(self.D.K, k, len(g.items)) if g.items else ""
                out.append(f'<h3 class="ln-h3">{E(self.K.kagi.sub("", head))}'
                           + (f'<span class="ln-cnt">{E(cnt)}</span>' if cnt else "") + "</h3>")
            out.append(gamen.p_html(g.pre, self.F))
            if k in ("matome", "issho"):
                out.append(self.ronten_list(g.items, show, k, P))
            elif k == "yosan":
                out.append(gamen.yosan_items_html(g.items, gamen.Yosan(self.D, self.F, self.iid), show, rw))
            else:
                out.append(gamen.items_html(g.items, self.KJ, show, rw))
            out.append(gamen.p_html(g.post, self.F))
        return "".join(out)

    def shiryo_html(self, s, show, rw):
        """町の資料の記述を、資料ごとに出す（資料ごとの形の応答）。先頭の資料だけ記述を開いておき、
        ほかの資料は見出しだけにする（見出しを押すと開く。docs/design.md 4節の issue の「この論点の町の資料」）。"""
        ids = self.shiryo_ids()
        g0 = s.groups[""]
        out = [gamen.p_html(g0.pre, self.F)]
        for i, (head, g) in enumerate([(h, g) for h, g in s.groups.items() if h]):
            name = self.K.kagi.sub("", head)
            nm, dt = split_date(name, self.D.taio["資料の一覧の表 hiduke が空"])
            kazu = self.D.K.bun("gamen-kazu-kijutsu", n=len(g.items))
            h = (f'<span class="namae">{E(nm)}</span>' + (f'<span class="dt">{E(dt)}</span>' if dt else "")
                 + f'<span class="ln-cnt">{E(kazu)}</span>')
            body = gamen.p_html(g.pre, self.F) + gamen.items_html(g.items, self.KJ, show, rw) + gamen.p_html(g.post, self.F)
            if i == 0:
                out.append(f'<div class="ln-docblk" id="{ids[name]}"><h3 class="ln-h3">{h}</h3>{body}</div>')
            else:
                out.append(f'<details class="ln-docblk ln-docfold" id="{ids[name]}"><summary><h3 class="ln-h3">{h}</h3>'
                           f'</summary>{body}</details>')
        out.append(gamen.p_html(g0.post, self.F))
        return "".join(out)

    def ronten_list(self, items, show, k, P):
        def li(i):
            return "<li>" + P.ronten_item(i.text) + "</li>"
        out = '<ul class="ln-list">' + "".join(li(i) for i in items[:show]) + "</ul>"
        if len(items) > show:
            out += (f'<details class="ln-more"><summary>{E(nokori_bun(self.D.K, k, len(items) - show))}</summary>'
                    f'<ul class="ln-list">' + "".join(li(i) for i in items[show:]) + "</ul></details>")
        return out

    def qa_html(self, q, s, bubun_re, zentai):
        """質問1つのカード。見出し：日付・種類・目印・質問項目の名前・議員の氏名・部分の数・会議録へのリンク。"""
        bubun = [c for c in q.kids if bubun_re.match(c.text)]
        if len(bubun) != 1:
            raise SystemExit(f"止めた：質問の部分の数の行が1つでない：{q.text}")
        key = q.text + "　" + bubun[0].text
        if key not in s.groups:
            raise SystemExit(f"止めた：質問の部分が応答の続きに無い：{key}")
        g = s.groups[key]
        marks = [c for c in q.kids if c.text in self.F.words]
        other = [c for c in q.kids if c not in marks and c not in bubun]
        parts = q.text.split("　")
        if len(parts) < 3:
            raise SystemExit(f"止めた：質問の行の形が違う：{q.text}")
        giin_t = self.D.K.bun("shitsumon-giin", shimei="\0").split("\0")
        has_giin = parts[-1].endswith(giin_t[1]) if giin_t[1] else False
        date, kind = parts[0], parts[1]
        title = "　".join(parts[2:-1] if has_giin else parts[2:])
        giin = parts[-1] if has_giin else ""
        whole = " ・ ".join([E(bubun[0].text)] + [gamen.inline(c.text, self.F) for c in other])
        head = (f'<header><p class="when"><span>{E(date)}</span><span class="ln-kind">{E(kind)}</span>'
                + "".join(self.F.mark(c.text) for c in marks) + f'</p><h3><span class="namae">{E(title)}</span></h3>'
                + (f'<p class="who"><span class="namae">{E(giin)}</span></p>' if giin else "") + f'<p class="whole">{whole}</p></header>')
        body = gamen.p_html([p for p in g.pre if p not in [c.text for c in q.kids] and not p.startswith(zentai)], self.F)
        if self.yoten is not None:
            # 先に表示する文（gamen_yoten.py）
            body += self.yoten.card_body(g.items, title)
        else:
            body += "".join(self.KJ.html(it) for it in g.items)
        body += gamen.p_html(g.post, self.F)
        return key, f'<article class="ln-qa">{head}<div class="body">{body}</div></article>'

    def gikai(self, s):
        T, K = self.D.teikei, self.D.K
        bubun_re = re.compile("^" + gamen.tmpl_re(T["mcp-issue-bubun"]) + "$")
        zentai = T["mcp-issue-zentai"]
        g0 = s.groups[""]
        out = [gamen.p_html(g0.pre, self.F)]
        if self.yoten is not None:
            out.append(f'<p class="ln-lead ln-ysetsu">{E(K.bun("gamen-yo-setsumei-a"))}</p>')
            out.append(f'<p class="ln-printonly">{E(K.bun("gamen-yo-insatsu"))}</p>')
        used, cards = set(), []
        for q in g0.items:
            key, h = self.qa_html(q, s, bubun_re, zentai)
            used.add(key)
            cards.append(h)
        out += cards[:OPEN_Q]
        if len(cards) > OPEN_Q:
            out.append(f'<details class="ln-more"><summary>{E(K.bun("gamen-nokori-shitsumon", n=len(cards) - OPEN_Q))}</summary>'
                       + "".join(cards[OPEN_Q:]) + "</details>")
        left = [k for k in s.groups if k and k not in used]
        if left:
            raise SystemExit(f"止めた：一覧に無い質問の部分がある：{left}")
        if g0.post:
            out.append(f'<details class="ln-more"><summary>{E(K.bun("gamen-gikai-hani"))}</summary>'
                       + gamen.p_html(g0.post, self.F) + "</details>")
        return "".join(out)

    # ---- このページに載せていない情報 ----

    def issho_ids(self):
        s = self.sec("issho")
        out = []
        if s is None:
            return out
        for g in s.groups.values():
            for it in g.items:
                m = gamen.KAGI_ISSUE.match(it.text)
                if m:
                    out.append((m.group(1), m.group(2)))
        return out

    def nai_items(self, P, suji=True, toben=None):
        """[(見出しの字, 理由の HTML, 種類)]。種類は「sagyo」（作業がそこまで進んでいない）か
        「yonda」（読んだが無かった）。toben は、質問項目のページの答弁の有無（None なら見ない）。"""
        K = self.D.K
        b = gamen.base_name
        out = []
        if self.sec("shiryo") is None:
            out.append((b(K.bun("mcp-midashi-issue-shiryo")), E(K.bun("mcp-issue-shiryo-nashi")), "sagyo"))
        if self.sec("setsumei") is None:
            g = self.sec("gikai")
            kakutei = self.D.teikei["shitsumon-kakutei"]
            if g is not None and g.groups[""].items and not any(
                    c.text == kakutei for q in g.groups[""].items for c in q.kids):
                out.append((b(K.bun("mcp-midashi-issue-setsumei")), E(K.bun("gamen-nai-setsumei")), "sagyo"))
        elif self.sec("kongo") is None:
            out.append((b(K.bun("mcp-midashi-issue-kongo")), E(K.bun("gamen-nai-kongo")), "yonda"))
        if toben is False:
            out.append((K.bun("gamen-t-toben-rei"), E(K.bun("gamen-nai-toben")), "yonda"))
        if self.sec("yosan") is None:
            r = E(K.bun("gamen-nai-yosan"))
            ari = [(n, i) for n, i in self.issho_ids() if i in gamen.yosan_ari(self.D)][:KANREN_MAX]
            if ari:
                a, z = K.bun("gamen-nai-yosan-kanren", names="\0").split("\0")
                names = ""
                for n, i in ari:
                    # 1つの文に論点の名前をつないで並べるので、計画の名前は添えない（docs/design.md 4節の
                    # 「論点の名前に添える計画の名前」の添えない所）。応答の字に添えてあれば外す
                    s = self.D.kei_soe_ji(i)
                    if s and n.endswith(s):
                        n = n[:-len(s)]
                    x, y = K.bun("gamen-nai-yosan-kanren-mei", name="\0").split("\0")
                    names += E(x) + P.ronten(n, i) + E(y)
                r += " " + E(a) + names + E(z)
            out.append((b(K.bun("mcp-midashi-issue-yosan")), r, "yonda"))
        if suji:
            out.append((K.bun("midashi-hyo"), E(K.bun("gamen-nai-suji")), "sagyo"))
        return out

    def nai_html(self, items, tag="h2", hid=""):
        K = self.D.K
        if not items:
            return ""
        riyu = K.bun("nosete-inai-riyu") if any(k == "sagyo" for _, _, k in items) else K.bun("gamen-nai-riyu-yonda")
        inner = (f'<{tag}{(" id=%s" % chr(34) + hid + "-h" + chr(34)) if hid else ""}>{E(K.bun("midashi-nosete-inai"))}</{tag}><ul>'
                 + "".join(f"<li>{E(l)}：{r}</li>" for l, r, _ in items) + "</ul>"
                 + f"<p>{E(riyu)}</p>")
        if hid:
            return (f'<section class="ln-sec" id="{hid}" aria-labelledby="{hid}-h"><div class="ln-calm">{inner}</div>'
                    "</section>")
        return f'<div class="ln-calm">{inner}</div>'

    # ---- このページについて ----

    def about_html(self, shirushi, all_text, extra, P):
        D, K, F = self.D, self.D.K, self.F
        marks = [w for w in F.words if w in all_text and "主な分野" not in w and "関係する分野" not in w]
        ps = bas_ikkai = ""
        if any(p["y"] == 2 for p in (self.bas.get(self.iid) or {}).get("p", [])):
            bas_ikkai = f"<p>{E(K.bun("gamen-bunrui-ikkai-setsumei"))}</p>"
            if F.ichi_ikkai not in marks:
                marks.append(F.ichi_ikkai)
        ps += "".join(f"<p>{E(x)}</p>" for x in extra)
        # 総合計画の分野での分類のグループの説明の文（パンくずのグループの説明。論点の一覧の字）
        for pl in gamen.ichi(D).of(self.iid):
            if pl["tool"] == "field" and pl["gid"]:
                ps += P.group_setsumei(pl["gid"])
        th = P.theme_html(self.iid)
        if th:
            ps += f'<p class="ln-abouth">{E(K.bun("gamen-theme"))}</p>{th}'
        legend = f'<div class="ln-legend">{"".join(F.mark(w) for w in marks)}</div>' if marks else ""
        ps += legend + "".join(f"<p>{E(b)}</p>" for b in shirushi) + bas_ikkai + f"<p>{E(K.bun("gamen-kazu-setsumei"))}</p>"
        return f'<details class="ln-about"><summary>{E(K.bun("gamen-about"))}</summary><div class="in">{ps}</div></details>'

    # ---- ページ ----

    def html(self):
        D = self.D
        K = D.K
        P = gamen.Page(D, self.iid, self.files)
        all_text = "\n".join(it.all_text() for s in self.secs.values() for g in s.groups.values()
                             for it in g.items)
        shirushi = self.take_shirushi()
        name = self.name()
        row = D.jiko_row(self.iid)
        shurui = D.taio.get(f"事項の表 shurui が「{row['shurui']}」")
        betsu = [x for x in row["betsumei"].split(";") if x]
        h1extra = ""
        if shurui:
            h1extra += f'<p class="ln-kindp"><span class="ln-kind">{E(K.bun("gamen-kind-label", s=shurui))}</span></p>'
        if betsu:
            h1extra += f'<p class="ln-alias">{E(K.bun("gamen-betsumei", b="、".join(betsu)))}</p>'
        lead = [self.K.line(l) for l in self.lead]
        lead = [l for l in lead if l]
        body = [self.tiles_html()]
        if lead:
            body.append(f'<p class="ln-leadp">{E(lead[0])}</p>')
        body.append(self.about_html(shirushi, all_text, lead[1:], P))
        body.append(gamen.tools(K))
        body.append(self.ichiran_html())
        for k in ORDER:
            s = self.sec(k)
            if s is None:
                continue
            inner = self.gikai(s) if k == "gikai" else self.generic(k, s, P)
            if k == "yosan":
                inner += f'<p class="ln-lead">{E(K.bun("gamen-yosan-r"))}</p>'  # 年度の略記の注（ポータルの決まり 6.4）
            body.append(gamen.sec(f"s-{k}", re.sub(r"（\d+件）$", "", self.heads[s.name]), kazu_bun(K, k, self.count(k, s)), inner))
        # 年度の略記（R＋数字）が記述や事業にあって、予算の事業の節の注が無いときは、「このページについて」に注を足す（ポータルの決まり 6.4）
        joined = "".join(body)
        if re.search(r"R\d", re.sub(r"<[^>]+>", " ", joined)) and K.bun("gamen-yosan-r") not in joined:
            j = next(i for i, x in enumerate(body) if x.startswith('<details class="ln-about"'))
            body[j] = body[j][:-len("</div></details>")] + f'<p>{E(K.bun("gamen-yosan-r"))}</p></div></details>'
        body.append(self.nai_html(self.nai_items(P), hid="s-nai"))
        body.append(fb_html(D, self.iid))
        crumb = gamen.crumb_html(self.bas, self.iid, f'<span class="namae">{E(name)}</span>', K, self.F)
        zen = self.iid if self.yoten is not None and self.yoten.soto else None
        # <title> は論点の名前だけにする（試作であることは、後ろの gamen-title-ato にある。dai の「（試作）」と重ねない）
        return gamen.page(K, name, K.bun("gamen-area-ronten"), f'<span class="namae">{E(name)}</span>', "".join(body),
                           crumb=crumb, h1extra=h1extra, zen=zen)

    def zen_js(self):
        """「掲載している部分をすべて表示」の中身のファイル（gamen.zen_js）。中身が無い論点は None。"""
        if self.yoten is None or not self.yoten.soto:
            return None
        return gamen.zen_js(self.iid, self.yoten.soto)


DATE_RE = re.compile(r"^(.*)（([^（）]*)）$")


def split_date(name, nashi):
    """資料の名前（応答の字）→ (名前, 版の表記と日付)。名前の終わりの括弧に、年（「2024年」の形）があるか、
    日付が無いことの字（docs/design.md の「資料の一覧の表 hiduke が空」）があるときだけ分ける。
    「（第9期）」のように、名前の一部の括弧は分けない。分けても、字は応答のまま（並べ替えも、書き換えもしない）。"""
    m = DATE_RE.match(name)
    if m and (re.search(r"\d{4}年", m.group(2)) or m.group(2) == nashi):
        return m.group(1), m.group(2)
    return name, ""


def fb_html(D, iid=None):
    K = D.K
    idp = f"<p>{E(K.bun("gamen-id", id=iid))}</p>" if iid else ""
    return (f'<div class="ln-calm ln-fb"><h2>{E(K.bun("gamen-fb"))}</h2><p>{E(K.bun("gamen-fb-bun"))}</p><ul>'
            f'<li>{E(K.bun("gamen-fb-1"))}</li><li>{E(K.bun("gamen-fb-2"))}</li><li>{E(K.bun("gamen-fb-3"))}</li></ul>{idp}'
            f'<p><a href="{gamen.ABOUT}#s-renraku">{E(K.bun("gamen-fb-saki"))}</a></p></div>')


def file_name(iid):
    return f"ronten-{iid}.html"
