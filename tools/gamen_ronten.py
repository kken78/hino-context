"""論点のページ（docs/design.md 4節の「論点ノートの画面」）。MCP の応答（issue の続きの全部）から、論点1つを1つの HTML にする。
部品とページの枠は gamen.py。画面の言葉は docs/design.md の定型文（gamen- の行）。

ページは tools/build_gamen.py がまとめて作る（論点のページどうしのリンクと、論点を探すと同じ置き先を使うため）。
"""
import collections
import os
import re

import gamen
from gamen import E

# 節ごとに、初めから表示する件数（残りは開け閉め）
SHOW = {"shiryo": 3, "setsumei": 3, "kongo": 99, "yosan": 5, "matome": 5, "issho": 5, "mokuteki": 3}
SHIRYO_MISERU = 1  # 町の資料で、資料ごとに初めから出す記述の数（2026-12-04 の依頼者の決定）
OPEN_Q = 3  # 初めから開いておく質問のカードの数（2026-11-30 の依頼者の決定。2026-12-04 の依頼者の決定で5から3に）
KEIKA_MISERU = 3  # 「これまでの経過」で、たたまずに出す質問の行（一般質問の質問項目、議案への質疑の議案）の数（2026-12-04 の依頼者の決定。5件から3件に）
KANREN_MAX = 3  # 「予算の事業があります」に挙げる関連する論点の数の上限
# 質問が0件の論点の議会での質問と答弁の出し方（docs/design.md 4節の論点のページの6の「質問が0件の論点」。2026-12-13）。
# A：領域を出し、中身を gamen-gikai-zero の1行にする。B：領域と左のメニューの項目を出さない（比較の画像のための作業用の値。
# 依頼者が決めたら消す）
ZERO_KATA = os.environ.get("LN_GIKAI_ZERO", "A")

# 領域の並び（docs/design.md 4節の論点のページの6。2026-12-01）。同じグループの論点と同じ質問項目で取り上げられた論点は、
# 関連する論点の領域にまとめる
REGION = ["gikai", "setsumei", "kongo", "shiryo", "mokuteki", "yosan"]


def kazu_bun(K, k, n):
    """領域と見出しの横の件数の文（docs/design.md 4節の「件数の書き方」。町の資料の中の場所は「Nか所」）。"""
    if k == "shiryo":
        return K.bun("gamen-kazu-kijutsu", n=n)
    if k == "gikai":
        return K.bun("gamen-kazu-shitsumon", n=n)
    if k == "yosan":
        return K.bun("gamen-kazu-jigyo", n=n)
    return K.bun("gamen-kazu", n=n)


def ryoiki_kazu(K, k, n):
    """印刷する領域の欄の件数の字（左のメニューの件数と同じ字：町の資料は「Nか所」、ほかは「N件」）。"""
    return K.bun("gamen-kazu-kijutsu", n=n) if k == "shiryo" else K.bun("gamen-kazu", n=n)


def nokori_bun(K, k, n):
    """開け閉めの「残りの…を表示」の文。"""
    if k == "yosan":
        return K.bun("gamen-nokori-jigyo", n=n)
    if k in ("matome", "issho"):
        return K.bun("gamen-nokori-ronten", n=n)
    if k == "shiryo":
        return K.bun("gamen-nokori-kijutsu", n=n)
    return K.bun("sagasu-motto", n=n)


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
    def __init__(self, D, iid, files, bas, yoten_mode=True, zen_soto=False, C=None):
        """C は、論点を探すと同じ計算（gamen_sagasu.keisan）の結果。左のメニューの「同じグループの論点」に使う（無ければ出さない）。"""
        self.D = D
        self.C = C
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

    def shitsumon_ari(self):
        """議会での質問と答弁に、質問が1件以上あるか。"""
        s = self.sec("gikai")
        return s is not None and bool(s.groups[""].items)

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

    def shitsumon_kazu(self, n):
        """質問の数の文（「質問 N件（一般質問 N件、議案への質疑 N件）」。docs/design.md 4節の「件数の書き方」）。"""
        K = self.D.K
        uchi = "、".join(K.bun("gamen-kazu-shurui", shu=k, n=v) for k, v in self.gikai_kinds().items() if v)
        if not uchi:
            # 内訳が無い（質問が0件の）論点は、空の括弧を出さない（docs/design.md 4節の「件数の書き方」。2026-12-13）
            return K.bun("gamen-kazu-shitsumon", n=n)
        return K.bun("gamen-kazu-shitsumon-uchi", n=n, uchi=uchi)

    def waku_html(self):
        """題の下の数の枠（docs/design.md 4節の「画面の組み方の見直し」。2026-12-04 の案）：議会での質問と答弁（補足に内訳）、町の資料に
        書かれていること、予算の事業。数は印刷の1ページめの枠と同じ（gamen-kazu、gamen-kazu-kijutsu）。0件のものは出さない。枠は、その
        領域へのページの中のリンク。名前は、幅の狭いときの短い形（gamen-waku-…-m）も持つ。どれも無ければ空。印刷では出さない（ln-kazu）。"""
        K = self.D.K
        out = []
        s = self.sec("gikai")
        n = self.count("gikai", s) if s else 0
        if n:
            uchi = "、".join(K.bun("gamen-kazu-shurui", shu=k, n=v) for k, v in self.gikai_kinds().items() if v)
            out.append(("s-gikai", self.N["gikai"], K.bun("gamen-waku-gikai-m"), K.bun("gamen-kazu", n=n), uchi))
        s = self.sec("shiryo")
        if s and s.count():
            out.append(("s-shiryo", K.bun("gamen-r-shiryo"), K.bun("gamen-waku-shiryo-m"), K.bun("gamen-kazu-kijutsu", n=s.count()), ""))
        s = self.sec("yosan")
        if s and s.count():
            out.append(("s-yosan", self.N["yosan"], self.N["yosan"], K.bun("gamen-kazu", n=self.count("yosan", s)), ""))
        if not out:
            return ""
        li = "".join(f'<li><a href="#{h}"><span class="l"><span class="ln-waku-n">{E(a)}</span>'
                     + f'<span class="ln-waku-m" aria-hidden="true">{E(m)}</span>'
                     + f'</span><span class="v">{E(v)}</span>' + (f'<span class="s">{E(u)}</span>' if u else "") + "</a></li>"
                     for h, a, m, v, u in out)
        return f'<ul class="ln-kazu ln-waku">{li}</ul>'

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
        """この論点の町の資料の一覧（町の資料に書かれていることの領域の頭）。資料の名前は、その資料の見出しへのリンク。
        並びの根拠の文と一覧の説明の文は「このページについて」に移す（about_r）。無ければ空。"""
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
            # 質問の数の字は、docs/design.md の行の文（shiryo-ichiran-gyo・-sakutei）を「　」で分けたもの。記述の数は、
            # 画面だけの言葉（gamen-kazu-kijutsu の「Nか所」。docs/design.md 4節の「画面だけの言葉」）
            t = T["shiryo-ichiran-gyo-sakutei" if s is not None else "shiryo-ichiran-gyo"].split("　")
            if len(t) != 3 or t[0] != "{shiryo}":
                raise SystemExit("止めた：shiryo-ichiran-gyo の文の形が、画面の読み方と違う")
            nt = K.bun("gamen-kazu-kijutsu", n=n)
            # 質問の数が0件の行は、質問の字を出さない（docs/design.md 4節の論点のページの6。件数の書き方の「0件のものは表示しない」。2026-12-14）
            qs = "" if q == "0" else t[2].replace("{q}", q).replace("{s}", s or "")
            li.append(f'<li><a href="#{ids[name]}"><span class="namae">{E(nm)}</span></a>'
                      f'<span class="ln-hosoku">{"　".join(E(x) for x in (dt, nt, qs) if x)}</span></li>')
        nb = self.narabi_html(narabi + g.post)
        return nb + f'<ul class="ln-docl">{"".join(li)}</ul>'

    def narabi_html(self, lines):
        """町の資料の並びの根拠（応答の narabi- の文）→ たたんだ欄「資料の並びの根拠」の中の「項目｜内容」の行（docs/design.md 4節の
        「ページごとの事実は落とさない」）。引用はもとの字のまま。知らない形の文があれば止まる。"""
        T, K = self.D.teikei, self.D.K
        kata = {"narabi-sakutei": K.ji("gamen-nb-sakutei"), "narabi-sakutei-shiryo": K.ji("gamen-nb-sakutei-shiryo"),
                "narabi-shotate": K.ji("gamen-nb-shotate"), "narabi-ue-joui": K.ji("gamen-nb-joui"),
                "narabi-ue-midashi": K.ji("gamen-nb-midashi"), "narabi-ue-inyo": K.ji("gamen-nb-inyo"),
                "narabi-ue-inyo-shiryo": K.ji("gamen-nb-inyo-shiryo"), "narabi-kanren": K.ji("gamen-nb-kanren"),
                "narabi-kanren-betsumei": K.ji("gamen-nb-betsumei"), "narabi-saki": K.ji("gamen-nb-saki"),
                "narabi-kimaranai": K.ji("gamen-nb-kimaranai"), "hiduke-nashi-setsumei": K.ji("gamen-nb-hiduke")}
        rows = []
        for l in lines:
            x = gamen.katachi_yomu(T, list(kata), l)
            if x is None:
                raise SystemExit(f"止めた：narabi- の文の形が分からない（{self.iid}）：{l}")
            rows.append(gamen.gyo_kata(kata[x[0]], x[1]))
        if not rows:
            return ""
        return (f'<details class="ln-more ln-narabi"><summary>{E(K.bun("gamen-nb-sum"))}</summary>{gamen.dl(rows)}</details>')

    def hani_rows(self):
        """質問の読んだ範囲（議会での質問と答弁の終わりの応答の mcp-issue-hani- の文）→ 「項目｜内容」の行。どのページでも同じ
        一般の説明の文（keisai-yomi、keisai-yomi-theme、mcp-issue-keisai、mcp-issue-owari）は置かない。知らない形の文があれば止まる。"""
        s = self.sec("gikai")
        if s is None:
            return []
        T, K = self.D.teikei, self.D.K
        kata = {"mcp-issue-hani": [K.ji("gamen-hn-theme"), K.ji("gamen-hn-hito")],
                "mcp-issue-hani-toi-dake": [K.ji("gamen-hn-theme"), K.ji("gamen-hn-hito-toi")],
                "mcp-issue-hani-shitsugi-dake": [K.ji("gamen-hn-theme"), K.ji("gamen-hn-hito-shitsugi")],
                "mcp-issue-hani-toi": [K.ji("gamen-hn-mada-toi")], "mcp-issue-hani-shitsugi": [K.ji("gamen-hn-mada-shitsugi")],
                "mcp-issue-hani-yomi": [K.ji("gamen-hn-yomi")], "mcp-issue-hani-yomi-nashi": [K.ji("gamen-hn-yomi-nashi")],
                "mcp-issue-hani-bunya": [K.ji("gamen-hn-bunya")], "mcp-issue-hani-bunya-nashi": [K.ji("gamen-hn-bunya-nashi")],
                "mcp-issue-hani-bunya-hoka": [K.ji("gamen-hn-bunya-hoka")],
                "mcp-issue-hani-shitsugi-yomi": [K.ji("gamen-hn-shitsugi")],
                "mcp-issue-hani-mada": [K.ji("gamen-hn-mada")]}
        ippan = ("keisai-yomi", "keisai-yomi-theme", "mcp-issue-keisai", "mcp-issue-owari")
        g0 = s.groups[""]
        lines = g0.post
        if not g0.items:
            # 質問が0件の節は、範囲の文も節の頭にある（docs/design.md 4節の「質問が0件の論点」。2026-12-13）
            ippan += ("mcp-issue-gikai-setsumei", "mcp-issue-gikai-tsuzuki")
            lines = g0.pre + g0.post
        rows = []
        for l in lines:
            if gamen.katachi_yomu(T, list(ippan), l):
                continue
            x = gamen.katachi_yomu(T, list(kata), l)
            if x is None:
                raise SystemExit(f"止めた：mcp-issue-hani- の文の形が分からない（{self.iid}）：{l}")
            rows += [gamen.gyo_kata(t, x[1]) for t in kata[x[0]]]
        return rows

    def about_add(self, k, h):
        """領域の頭と終わりの応答の文。画面には出さない（docs/design.md 4節の論点のページの7。2026-12-01 に、要る事実だけを
        「このページについて」の行にし、決まりは論点ノートについてに置いた）。"""
        return

    def generic(self, k, s, P):
        show = SHOW.get(k, 3)
        K = self.D.K
        rw = lambda n: nokori_bun(K, k, n)  # noqa: E731
        out = []
        if k == "shiryo" and any(h for h in s.groups):
            return self.shiryo_html(s, show, rw)
        for head, g in s.groups.items():
            if not head:
                # 領域の頭の文は「このページについて」に移す（docs/design.md 4節の論点のページの6・7）
                self.about_add(k, gamen.p_html(g.pre + g.post, self.F, ""))
            elif k == "yosan":
                cnt = kazu_bun(K, k, len(g.items)) if g.items else ""
                out.append(f'<p class="ln-yshu">{E(self.K.kagi.sub("", gamen.base_name(head)))}'
                           + (f'　{E(cnt)}' if cnt else "") + "</p>")
            else:
                cnt = kazu_bun(K, k, len(g.items)) if g.items else ""
                out.append(f'<h3 class="ln-h3">{E(self.K.kagi.sub("", head))}'
                           + (f'<span class="ln-hosoku">{E(cnt)}</span>' if cnt else "") + "</h3>")
            if head:
                out.append(gamen.p_html(g.pre, self.F))
            if k == "yosan":
                out.append(gamen.yosan_items_html(g.items, gamen.Yosan(self.D, self.F, self.iid), show, rw))
            else:
                out.append(gamen.items_html(g.items, self.KJ, show, rw))
            if head:
                out.append(gamen.p_html(g.post, self.F))
        return "".join(out)

    def shiryo_html(self, s, show, rw):
        """町の資料に書かれていることを、資料ごとに出す。どの資料も同じ見出し（h3 と補足）にし、どの資料も1か所め（SHIRYO_MISERU）の
        記述を出して、その資料の残りの記述だけを開け閉めにする（docs/design.md 4節の論点のページの6。2026-12-04 の依頼者の決定で、
        資料ごとの開け閉めと、その中の残りの記述の開け閉めの入れ子をやめた）。"""
        ids = self.shiryo_ids()
        g0 = s.groups[""]
        K = self.D.K
        self.about_add("shiryo", gamen.p_html(g0.pre + g0.post, self.F, ""))
        out = []
        for head, g in [(h, g) for h, g in s.groups.items() if h]:
            name = self.K.kagi.sub("", head)
            nm, dt = split_date(name, self.D.taio["資料の一覧の表 hiduke が空"])
            kazu = K.bun("gamen-kazu-kijutsu", n=len(g.items))
            h = (f'<h3 class="ln-h3"><span class="namae">{E(nm)}</span></h3>'
                 f'<p class="ln-hosoku ln-dochs">{"　".join(E(x) for x in (dt, kazu) if x)}</p>')
            body = gamen.p_html(g.pre, self.F) + gamen.items_html(g.items, self.KJ, SHIRYO_MISERU, rw) + gamen.p_html(g.post, self.F)
            out.append(f'<div class="ln-docblk" id="{ids[name]}">{h}{body}</div>')
        return "".join(out)

    def ronten_list(self, items, show, k, P):
        def li(i):
            return "<li>" + P.ronten_item(i.text) + "</li>"
        out = '<ul class="ln-list">' + "".join(li(i) for i in items[:show]) + "</ul>"
        if len(items) > show:
            out += (f'<details class="ln-more"><summary>{E(nokori_bun(self.D.K, k, len(items) - show))}</summary>'
                    f'<ul class="ln-list">' + "".join(li(i) for i in items[show:]) + "</ul></details>")
        return out

    def q_parts(self, q):
        """質問の行（応答の mcp-issue-shitsumon の文と shitsumon-giin の文）→ (日付, 種類, 質問項目, 議員の氏名か空)。"""
        parts = q.text.split("　")
        if len(parts) < 3:
            raise SystemExit(f"止めた：質問の行の形が違う：{q.text}")
        giin_t = self.D.K.bun("shitsumon-giin", shimei="\0").split("\0")
        has_giin = parts[-1].endswith(giin_t[1]) if giin_t[1] else False
        return (parts[0], parts[1], "　".join(parts[2:-1] if has_giin else parts[2:]), parts[-1] if has_giin else "")

    def is_shitsugi(self, kind):
        return kind == self.D.teikei["mcp-issue-shitsugi"]

    def qa_html(self, q, s, bubun_re, zentai, no=0):
        """質問1つのカード。見出し h3：質問項目の名前。補足：日付・種類・議員の氏名・人が確認した印、部分の数・会議録へのリンク。
        議案への質疑のカードには data-shitsugi（印刷で「一般質問だけ」を選んだときに出さないため。docs/design.md 4節の「論点のページの印刷」）。"""
        bubun = [c for c in q.kids if bubun_re.match(c.text)]
        if len(bubun) != 1:
            raise SystemExit(f"止めた：質問の部分の数の行が1つでない：{q.text}")
        key = q.text + "　" + bubun[0].text
        if key not in s.groups:
            raise SystemExit(f"止めた：質問の部分が応答の続きに無い：{key}")
        g = s.groups[key]
        marks = [c for c in q.kids if c.text in self.F.words]
        other = [c for c in q.kids if c not in marks and c not in bubun]
        date, kind, title, giin = self.q_parts(q)
        # 部分の数は表示しない（docs/design.md 4節の論点のページの6。2026-12-01）。会議録へのリンクだけ
        whole = "　".join(gamen.inline(c.text, self.F) for c in other)
        mk = "".join(self.F.mark(c.text) for c in marks)
        # カードの頭の id（q-<番号>。これまでの経過の表からのリンクの先）と、画面だけの種類の印（ln-qshu。日付の行の中の同じ字
        # 〔ln-qshu-ji〕は画面では出さない。印刷は前と同じ。docs/design.md 4節の「画面の組み方の見直し」。2026-12-04 の案）
        hid = f' id="q-{no}"' if no else ""
        head = (f'<header{hid}><h3><span class="namae">{E(title)}</span></h3>'
                f'<p class="ln-hosoku"><span class="ln-qshu">{E(kind)}</span>{E(date)}<span class="ln-qshu-ji">　{E(kind)}</span>'
                + (f'　<span class="namae">{E(giin)}</span>' if giin else "") + (f" {mk}" if mk else "") + "</p>"
                + (f'<p class="ln-hosoku">{whole}</p>' if whole else "") + '</header>')
        body = gamen.p_html([p for p in g.pre if p not in [c.text for c in q.kids] and not p.startswith(zentai)], self.F)
        if self.yoten is not None:
            # 先に表示する文（gamen_yoten.py）
            body += self.yoten.card_body(g.items, title)
        else:
            body += "".join(self.KJ.html(it) for it in g.items)
        body += gamen.p_html(g.post, self.F)
        sg = ' data-shitsugi="1"' if self.is_shitsugi(kind) else ""
        return key, f'<article class="ln-qa"{sg}>{head}<div class="body">{body}</div></article>'

    def gikai(self, s):
        T, K = self.D.teikei, self.D.K
        bubun_re = re.compile("^" + gamen.tmpl_re(T["mcp-issue-bubun"]) + "$")
        zentai = T["mcp-issue-zentai"]
        g0 = s.groups[""]
        # 領域の頭と終わりの文（質問の選び方など）と、先に表示する文の説明は、「このページについて」に移す
        self.about_add("gikai", gamen.p_html(g0.pre, self.F, ""))
        self.about_add("gikai", g0.post)
        out = []
        if not g0.items:
            # 質問が0件の論点（docs/design.md 4節の論点のページの6の「質問が0件の論点」。2026-12-13）。質問との対応の読み取りが
            # まだの論点（SCHEMA.md 7.10 の taio/shudai-mada.tsv）は mcp-issue-hani-mada、ほかは gamen-gikai-zero
            bun = K.bun("mcp-issue-hani-mada") if self.iid in self.D.taio_mada else K.bun("gamen-gikai-zero")
            return f'<p class="ln-zero">{E(bun)}</p>'
        # 年度の帯（印刷だけ。docs/design.md 4節の「論点のページの印刷」と「これまでの経過の年度」）：年度が変わるカードの前に置く。
        # その年度のカードが議案への質疑だけのときは、「一般質問だけ」を選んだ印刷で出さない（data-shitsugi）
        nen_ippan = collections.defaultdict(bool)
        for q in g0.items:
            date, kind, _, _ = self.q_parts(q)
            nen_ippan[nendo_of(date, K)] |= not self.is_shitsugi(kind)
        used, cards, mae = set(), [], None
        for no, q in enumerate(g0.items, 1):
            key, h = self.qa_html(q, s, bubun_re, zentai, no)
            used.add(key)
            nen = nendo_of(self.q_parts(q)[0], K)
            if nen != mae:
                sg = "" if nen_ippan[nen] else ' data-shitsugi="1"'
                h = f'<p class="ln-pr ln-prnen"{sg}>{E(nen)}</p>' + h
                mae = nen
            cards.append(h)
        out += cards[:OPEN_Q]
        if len(cards) > OPEN_Q:
            out.append(f'<details class="ln-more"><summary>{E(K.bun("gamen-nokori-shitsumon", n=len(cards) - OPEN_Q))}</summary>'
                       + "".join(cards[OPEN_Q:]) + "</details>")
        left = [k for k in s.groups if k and k not in used]
        if left:
            raise SystemExit(f"止めた：一覧に無い質問の部分がある：{left}")
        return "".join(out)

    # ---- 印刷（docs/design.md 4節の「論点のページの印刷」。2026-12-03） ----

    def keika_rows(self):
        """これまでの経過の表の行（議会での質問と答弁の質問の一覧と同じデータ。新しい順）→ [(年, [(月日, 質問項目, 議員, カードの番号)],
        {議案の名前: (質問の数, 最初のカードの番号)})]。カードの番号は、質問の一覧の順（1 から。カードの頭の id q-<番号>）。"""
        s = self.sec("gikai")
        if s is None:
            return []
        rows = collections.OrderedDict()
        seen = []
        for q in s.groups[""].items:
            date, kind, title, giin = self.q_parts(q)
            r = rows.setdefault(nendo_of(date, self.D.K), ([], collections.OrderedDict()))
            no = len(seen) + 1
            seen.append(no)
            if self.is_shitsugi(kind):
                c, mae = r[1].get(title, (0, no))
                r[1][title] = (c + 1, mae)
            else:
                r[0].append((keika_hiduke(date, self.D.K), title, giin, no))
        return [(n, a, b) for n, (a, b) in rows.items()]

    def keika_html(self):
        """これまでの経過（年ごとの、一般質問の質問項目と議員、議案への質疑の議案の名前と質問の数の表）。無ければ空。
        議員の氏名は、質問のカードの字と同じ。議員ごとに数えない（CLAUDE.md 守ることの5）。前は印刷だけの領域で、2026-12-04 の案
        （docs/design.md 4節の「画面の組み方の見直し」）で画面にも出す：質問項目の名前と議案の名前は、その質問のカードへのページの中の
        リンク。表は、幅の狭いときに年ごとの行の形にするたたんだ欄（ln-keikad。見出しは年の範囲と質問の数）の中に置く。幅の狭いときの
        列の見出しの字（ln-k-mlbl）は、画面の幅の狭いときだけに出す。質問の行が KEIKA_MISERU を超えるときは、残りの行を、表の
        すぐ下のたたんだ欄（ln-keika-mae）の2つめの表に置く（keika_wakeru。2026-12-04）。印刷の形は前と同じ（印刷の準備で1つの表に戻す）。"""
        rows = self.keika_rows()
        if not rows:
            return ""
        K, T = self.D.K, self.D.teikei
        ippan = any(a for _, a, _ in rows)
        shitsugi = any(b for _, _, b in rows)
        sq = ' class="ln-k-shitsugi"'
        head = f'<th scope="col">{E(K.bun("gamen-insatsu-nen"))}</th>'
        if ippan:
            head += f'<th scope="col">{E(T["mcp-issue-ippan"])}</th>'
        if shitsugi:
            head += f'<th scope="col"{sq}>{E(T["mcp-issue-shitsugi"])}</th>'
        ml_i = f'<span class="ln-k-mlbl">{E(T["mcp-issue-ippan"])}</span>'
        ml_s = f'<span class="ln-k-mlbl">{E(T["mcp-issue-shitsugi"])}</span>'

        def tr_of(nen, a, b):
            tr = ' class="ln-k-shitsugi"' if not a else ""
            cells = f'<th scope="row">{E(nen)}</th>'
            if ippan:
                cells += "<td>" + ml_i + "<ul>" + "".join(
                    f'<li>{E(md)}　<a href="#q-{no}"><span class="namae">{E(ti)}</span></a>' + (f'　<span class="namae">{E(gi)}</span>' if gi else "") + "</li>"
                    for md, ti, gi, no in a) + "</ul></td>" if a else "<td></td>"
            if shitsugi:
                cells += (f"<td{sq}>" + ml_s + "<ul>" + "".join(f'<li><a href="#q-{no}"><span class="namae">{E(nm)}</span></a>　{E(K.bun("gamen-kazu-shitsumon", n=c))}</li>'
                                                              for nm, (c, no) in b.items()) + "</ul></td>") if b else f"<td{sq}></td>"
            return f"<tr{tr}>{cells}</tr>"

        def tbl(rs, cls="ln-keika"):
            # その表に議案への質疑が無いときは ln-k-nosg（幅の広い画面で、その表の議案への質疑の列を出さない。2026-12-04 の依頼者の決定。
            # 列の欄は HTML に残すので、印刷の準備で1つの表に戻したときと印刷の形は前と同じ）
            if shitsugi and not any(b for _, _, b in rs):
                cls += " ln-k-nosg"
            return f'<table class="{cls}"><thead><tr>{head}</tr></thead><tbody>{"".join(tr_of(*r) for r in rs)}</tbody></table>'

        def kazu(rs):
            return sum(len(a) + sum(c for c, _ in b.values()) for _, a, b in rs)

        def hani(rs):
            return rs[-1][0], rs[0][0], kazu(rs)

        # 新しいほうから KEIKA_MISERU の質問の行だけを上の表に出し、残りは、表のすぐ下のたたんだ欄（ln-keika-mae）の表に置く。年の途中でも
        # 区切る（2026-12-04 の依頼者の決定。docs/design.md 4節の「これまでの経過の以前の質問のたたみ」）。印刷の準備で1つの表に戻す（gamen.py の SCRIPT）
        ue, shita = keika_wakeru(rows, KEIKA_MISERU)
        naka = tbl(ue)
        if shita:
            kara, made, n = hani(shita)
            mi = K.bun("gamen-keika-izen", kara=kara, made=made, n=n) if kara != made else K.bun("gamen-keika-izen-1", nen=kara, n=n)
            naka += (f'<details class="ln-keika-mae"><summary>{E(mi)}</summary>'
                     f'{tbl(shita, "ln-keika ln-keika-maet")}</details>')
        kara, made, n = hani(rows)
        tatami = (K.bun("gamen-keika-tatami", kara=kara, made=made, n=n) if kara != made else K.bun("gamen-keika-tatami-1", nen=kara, n=n))
        return (f'<section class="ln-sec" id="s-keika" aria-labelledby="s-keika-h"><div class="ln-sech"><h2 id="s-keika-h">'
                f'{E(K.bun("gamen-insatsu-keika"))}</h2><span class="ln-hosoku">{E(K.bun("gamen-insatsu-keika-hyo"))}</span></div>'
                f'<div class="ln-secb"><details class="ln-keikad" open><summary>{E(tatami)}</summary>{naka}</details></div></section>')

    def insatsu_html(self, ryoiki):
        """「印刷・PDF に保存」のボタン（補足の字のリンクの形）と、印刷する領域を選ぶ窓（dialog。画面だけ。スクリプトが動くときだけ
        ボタンを出す）→ (ボタンの HTML, 窓の HTML)。置き場所は insatsu_basho の1か所で決める。ryoiki は [(領域の id, 名前, 件数の字)]
        （画面の順。中身のある領域だけ）。"""
        K = self.D.K
        kinds = self.gikai_kinds()
        n_ippan = kinds.get(self.D.teikei["mcp-issue-ippan"], 0)
        n_shitsugi = kinds.get(self.D.teikei["mcp-issue-shitsugi"], 0)
        li = []
        for rid, nm, cnt in ryoiki:
            c = f'<span class="ln-hosoku">{E(cnt)}</span>' if cnt else ""
            sub = ""
            if rid == "s-gikai" and n_ippan and n_shitsugi:
                sub = (f'<ul><li><label><input type="checkbox" data-ippan="1"><span>{E(K.bun("gamen-insatsu-ippan"))}</span>'
                       f'<span class="ln-hosoku">{E(K.bun("gamen-kazu", n=n_ippan))}</span></label></li></ul>')
            li.append(f'<li><label><input type="checkbox" checked data-ryoiki="{rid}"><span>{E(nm)}</span>{c}</label>{sub}</li>')
        btn = gamen.insatsu_btn(K)
        dlg = gamen.insatsu_mado(K, K.bun("gamen-insatsu-midashi"), "".join(li),
                                 gamen.insatsu_data(K, K.bun("gamen-insatsu-shita", name=self.name(), id=self.iid)))
        return btn, dlg

    @staticmethod
    def insatsu_basho(idgyo, btn, dlg):
        """ボタンの置き場所（docs/design.md 4節の「論点のページの印刷」。2026-12-03 の依頼者の指摘（目立ちすぎる）により、論点の ID の
        行の右の端。幅が狭いときは、その行の下。依頼者の返事を待っている）。置き場所を替えるときは、ここだけを直す。"""
        return f'<div class="ln-idrow">{idgyo}{btn}</div>{dlg}'

    def prhead_html(self):
        """印刷の1ページめの頭の欄（印刷だけ）：件数の3つの枠（議会での質問と答弁、町の資料に書かれていること、予算の事業。無いものは
        gamen-insatsu-nashi）。論点の ID などは、印刷の終わり（owari_html。2026-12-13）。"""
        K = self.D.K
        nashi = K.bun("gamen-insatsu-nashi")
        waku = []
        s = self.sec("gikai")
        n = self.count("gikai", s) if s else 0
        uchi = "、".join(K.bun("gamen-kazu-shurui", shu=k, n=v) for k, v in self.gikai_kinds().items() if v) if n else ""
        waku.append((self.N["gikai"], K.bun("gamen-kazu", n=n) if n else nashi, uchi))
        s = self.sec("shiryo")
        n = s.count() if s else 0
        waku.append((K.bun("gamen-r-shiryo"), K.bun("gamen-kazu-kijutsu", n=n) if n else nashi, ""))
        s = self.sec("yosan")
        n = self.count("yosan", s) if s else 0
        waku.append((self.N["yosan"], K.bun("gamen-kazu", n=n) if n else nashi, ""))
        li = "".join(f'<li><span class="l">{E(a)}</span><span class="v">{E(b)}</span>'
                     + (f'<span class="s">{E(c)}</span>' if c else "") + "</li>" for a, b, c in waku)
        return f'<div class="ln-pr ln-prhead"><ul class="ln-prwaku">{li}</ul></div>'

    def owari_html(self):
        """印刷の終わりの「この印刷について」（docs/design.md 4節の「論点のページの印刷」の「印刷の終わり」。2026-12-13）：論点の ID、
        論点のページ、もとの資料、印刷の範囲（議会での質問と答弁に先に表示する文があるときだけ）、作成日、位置づけ。"""
        K = self.D.K
        rows = [gamen.gyo(K, "gamen-insatsu-id", id=self.iid),
                gamen.gyo(K, "gamen-insatsu-url", url="\0", naiyo=f'<span class="ln-prurl">{E(K.bun("gamen-kokai-url") + file_name(self.iid))}</span>'),
                gamen.gyo(K, "gamen-insatsu-moto")]
        if self.shitsumon_ari() and self.yoten is not None:
            rows.append(gamen.gyo(K, "gamen-insatsu-hanni", bun=K.bun("gamen-yo-insatsu")))
        return gamen.insatsu_owari(K, rows)

    # ---- 関連する論点 ----

    ISSHO_NOKOSU = ("多い順に並べています", "議論の量を示すものではありません")

    def kanren_html(self, P):
        """関連する論点の領域（docs/design.md 4節の論点のページの6）：同じグループの論点（グループごとに h3）、同じ質問項目で
        取り上げられた論点（h3）、ほかの分野での分類、テーマの中の位置。無ければ空。"""
        K = self.D.K
        out = []
        s = self.sec("matome")
        if s is not None:
            if any(h for h in s.groups):
                raise SystemExit(f"止めた：mcp-midashi-issue-matome の節に、### の見出しがある（{self.iid}）")
            for pre, items in s.blocks:
                if not items:
                    continue
                # グループの名前（頭の文の字）→ この論点が分類されているグループの ID（field と theme の論点の一覧から）
                I = gamen.ichi(self.D)
                gid_of = {I.groups[p["gid"]][0]: p["gid"] for p in I.of(self.iid) if p["gid"] and p["gid"] in I.groups}
                # 頭の文（mcp-issue-matome の文）から、グループの名前を読む
                rx = re.compile(gamen.tmpl_re(self.D.teikei["mcp-issue-matome"]))
                names = [m.group(2) for m in (rx.fullmatch(p) for p in pre) if m]
                hs = [E(K.bun("mcp-matome-mei", matome="\0").split("\0")[0])
                      + (P.group_link(gid_of[n], self.iid) if n in gid_of else f'<span class="namae">{E(n)}</span>') for n in names]
                hs.append(E(K.bun("gamen-kazu", n=len(items))))
                out.append(f'<h3 class="ln-h3">{E(self.N["matome"])}<span class="ln-hosoku">{"　".join(hs)}</span></h3>')
                self.about_add("kanren", gamen.p_html(pre, self.F, ""))
                out.append(self.ronten_list(items, SHOW["matome"], "matome", P))
        s = self.sec("issho")
        if s is not None and s.count():
            g0 = s.groups[""]
            out.append(f'<h3 class="ln-h3">{E(self.N["issho"])}<span class="ln-hosoku">{E(K.bun("gamen-kazu", n=s.count()))}</span></h3>')
            bun = [b for p in g0.pre for b in re.split(r"(?<=。)", p) if b]
            nokosu = [b for b in bun if any(w in b for w in self.ISSHO_NOKOSU)]
            if nokosu:
                out.append(f'<p class="ln-hosoku ln-hline">{E("".join(nokosu))}</p>')
            self.about_add("kanren", gamen.p_html(["".join(b for b in bun if b not in nokosu)] + g0.post, self.F, ""))
            out.append(self.ronten_list(g0.items, SHOW["issho"], "issho", P))
        hb = gamen.hoka_bunrui_html(self.bas, self.iid, K, self.F)
        if hb:
            out.append(f'<h3 class="ln-h3">{E(K.bun("gamen-hoka-bunrui"))}</h3>{hb}')
        th = P.theme_html(self.iid)
        if th:
            out.append(f'<h3 class="ln-h3">{E(K.bun("gamen-theme"))}</h3>{th}')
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
        「yonda」（読んだが無かった）。toben は、質問項目のページの答弁の有無（None なら見ない）。
        suji は、数値の表がまだ無いことの行を足すか（論点のページでは足さない。docs/design.md 4節の論点のページの6）。"""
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

    def about_html(self, all_text, P, body_text):
        """このページについて（h2 を見出しにした開け閉め。初めはたたむ）：4つの小見出し（このページ、作り方、表示の見方、そのほか）と
        「項目｜内容」の行（docs/design.md 4節の論点のページの7。2026-12-01）。そのページに無い物の行は出さない。"""
        D, K, F = self.D, self.D.K, self.F
        row = D.jiko_row(self.iid)
        ps = (self.bas.get(self.iid) or {}).get("p", [])
        # このページ
        kono = [gamen.gyo(K, "gamen-sx-naiyo", name="\0", naiyo=f'<span class="namae">{E(self.name())}</span>'), gamen.gyo(K, "gamen-sx-moto"), gamen.gyo(K, "gamen-sx-iken")]
        if ps:
            kono.append((K.bun("gamen-taikei"), "".join(f'<div class="ln-crumb ln-hokab"><ol>{gamen.bunya_lis(p, K, F)}</ol></div>' for p in ps)))
        th = P.theme_html(self.iid, setsumei=False)
        if th:
            kono.append((K.bun("gamen-theme"), th))
        betsu = [x for x in row["betsumei"].split(";") if x]
        if betsu:
            kono.append(gamen.gyo(K, "gamen-sx-betsumei", b="、".join(betsu)))
        # 作り方
        kakutei = D.teikei["shitsumon-kakutei"]
        s_g = self.sec("gikai")
        n_hito = sum(1 for q in (s_g.groups[""].items if s_g else []) if any(c.text == kakutei for c in q.kids))
        tsukuri = [gamen.gyo(K, "gamen-sx-wakugumi"), gamen.gyo(K, "gamen-sx-bunrui")] + self.hani_rows() + [gamen.gyo(K, "gamen-sx-kakunin")]
        if n_hito:
            tsukuri.append(gamen.gyo(K, "gamen-sx-hito", n=n_hito))
        tsukuri.append(gamen.gyo(K, "gamen-sx-shogo"))
        if row["jotai"] == "案":
            tsukuri.append(gamen.gyo(K, "gamen-sx-an"))
        # 表示の見方（そのページに出ている物の行だけ）
        marks = [w for w in F.words if w in all_text and w not in F.kakusu]
        ikkai = any(p["y"] == 2 for p in ps) or any("ikkai" in F.mark(w) for w in marks)
        mikata = []
        if ikkai:
            mikata.append(gamen.gyo(K, "gamen-sx-ikkai"))
        if kakutei in all_text:
            mikata.append(gamen.gyo(K, "gamen-sx-hito-m"))
        if self.shitsumon_ari() and self.yoten is not None:
            mikata += [gamen.gyo(K, "gamen-sx-bubun"), gamen.gyo(K, "gamen-sx-futoji"), gamen.gyo(K, "gamen-sx-yoten")]
        mikata.append(gamen.gyo(K, "gamen-sx-kensu"))
        if K.ji("mcp-issue-chu").split("{chu}")[0] in body_text:
            mikata.append(gamen.gyo(K, "gamen-sx-chu"))
        if self.ichiran is not None:
            mikata.append(gamen.gyo(K, "gamen-sx-narabi-s"))
        if self.sec("yosan") is not None:
            mikata.append(gamen.gyo(K, "gamen-sx-gaku"))
        if self.F.shihyo_setsumei in all_text:
            mikata.append(gamen.gyo(K, "gamen-sx-shihyo"))
        # 表とグラフ（docs/design.md 4節。2026-12-01）：そのページにある表の種類ごとに1行
        if K.ji("kisai-hyo-setsumei") in all_text:
            mikata.append(gamen.gyo(K, "gamen-sx-hyo"))
        if K.ji("kisai-sou-ai2") in all_text:
            mikata.append(gamen.gyo(K, "gamen-sx-hyo-ai2"))
        if K.ji("kisai-sou-hito") in all_text:
            mikata.append(gamen.gyo(K, "gamen-sx-hyo-hito"))
        if K.ji("kisai-hyo-link").split("{page}")[0] in all_text:
            mikata.append(gamen.gyo(K, "gamen-sx-hyo-link"))
        if 'class="ln-gazo"' in getattr(self, "_body_html", ""):
            mikata.append(gamen.gyo(K, "gamen-sx-hyo-gazo"))
        if re.search(r"R\d", body_text):
            mikata.append(gamen.gyo(K, "gamen-sx-r"))
        if "△" in body_text:
            mikata.append(gamen.gyo(K, "gamen-sx-sankaku"))
        # そのほか
        sonota = self.nai_rows(P)
        sonota.append(gamen.gyo(K, "gamen-sx-id", id=self.iid))
        sonota.append(gamen.gyo(K, "gamen-sx-fb", naiyo=f'<a href="{gamen.ABOUT}#s-renraku">{E(K.bun("gamen-sx-fb").partition("｜")[2])}</a>'))
        sonota.append(gamen.gyo(K, "gamen-sx-sakusei", naiyo=f'<a href="{gamen.ABOUT}#{gamen.ABOUT_ATO}">{E(K.bun("gamen-sx-sakusei").partition("｜")[2])}</a>'))
        ps_h = gamen.setsumei(K, kono, tsukuri, mikata, sonota)
        return (f'<section class="ln-sec" id="s-about" aria-labelledby="s-about-h"><details class="ln-about">'
                f'<summary><h2 id="s-about-h">{E(K.bun("gamen-about"))}</h2></summary><div class="in">{ps_h}</div></details></section>')

    def nai_rows(self, P):
        """このページに掲載していない情報 → 「項目｜内容」の行（docs/design.md 4節の論点のページの7のそのほか）。"""
        K = self.D.K
        out = []
        if self.sec("shiryo") is None:
            out.append(gamen.gyo(K, "gamen-sx-nai-shiryo"))
        if self.sec("setsumei") is None:
            s = self.sec("gikai")
            kakutei = self.D.teikei["shitsumon-kakutei"]
            if s is not None and s.groups[""].items and not any(c.text == kakutei for q in s.groups[""].items for c in q.kids):
                out.append(gamen.gyo(K, "gamen-sx-nai-setsumei"))
        elif self.sec("kongo") is None:
            out.append(gamen.gyo(K, "gamen-sx-nai-kongo"))
        if self.sec("yosan") is None:
            out.append(gamen.gyo(K, "gamen-sx-nai-yosan"))
            ari = [(n, i) for n, i in self.issho_ids() if i in gamen.yosan_ari(self.D)][:KANREN_MAX]
            if ari:
                names = []
                for n, i in ari:
                    s = self.D.kei_soe_ji(i)
                    if s and n.endswith(s):
                        n = n[:-len(s)]
                    names.append(P.ronten(n, i))
                out.append(gamen.gyo(K, "gamen-sx-nai-kanren", names="\0", naiyo="、".join(names)))
        if out:
            out.append(gamen.gyo(K, "gamen-sx-nai-imi"))
        return out

    # ---- ページ ----

    def side_html(self, menu):
        """左のメニュー（docs/design.md 4節の論点のページの5）：このページ、同じグループの論点（か、同じ基本施策の論点）、上へ。
        menu は [(領域の id, 項目の字)]。"""
        K = self.D.K
        li = "".join(f'<li><a href="#{k}" data-spy="1" data-ima="{E(t)}">{E(t)}</a></li>' for k, t in menu)
        blocks = [(K.bun("gamen-side-page"), f"<ul>{li}</ul>")]
        ps = (self.bas.get(self.iid) or {}).get("p", [])
        if ps:
            pl = ps[0]
            g = self.group_side(pl)
            if g:
                blocks.append(g)
            kc = gamen.kihon_code(pl["k"])
            blocks.append((K.bun("gamen-side-ue"),
                           f'<a class="ln-sidel" href="{E(gamen._q(b=pl["b"], k=kc))}">{E(gamen.kihon_mei(pl, K))}</a>'))
        return gamen.side(K, blocks, K.bun("gamen-side-page"), menu[0][1] if menu else "")

    SIDE_MAX = 12   # 同じグループの論点を、全部並べる数の上限
    SIDE_MADO = 10  # 上限を超えるときに、いまの論点の前後あわせて並べる数

    def narabi(self):
        """分野の表示の、基本施策ごとの表示の並び（gamen.kihon_narabi。ページのある論点だけ）。全部の論点のページで同じなので、C に持つ。"""
        if "_narabi" not in self.C:
            fields = [dict(no=no, sec=secs, j=self.C["jishin"].get(no, {})) for no, secs in self.C["tree"].items()]
            files, kei = self.files, self.D.kei
            self.C["_narabi"] = gamen.kihon_narabi(fields, lambda i: i in files, kei.get)
        return self.C["_narabi"]

    def group_side(self, pl):
        """左のメニューの「同じグループの論点」（主なグループ。分野の表示と同じ並び）。グループに入っていない論点は、同じ基本施策の
        「そのほか」の論点（gamen-side-kihon）。→ (見出し, HTML) か None。"""
        if self.C is None or pl["b"] not in self.C["tree"]:
            return None
        D, K = self.D, self.D.K
        kc = gamen.kihon_code(pl["k"])
        # グループに入っていない論点は、分野の表示の基本施策の中の順の分け方に合わせる（docs/design.md 4節の論点のページの5。
        # 2026-12-03）：計画の章立ての論点は同じ計画の見出し、基本施策そのものの論点は欄を出さない、どちらでもなければ「そのほか」
        bl = None
        for t in self.narabi().get((pl["b"], kc), {}).get("bloc", []):
            if (t[0] == "g" and t[1] == pl["g"]) or (not pl["g"] and t[0] != "g" and self.iid in t[2]):
                bl = t
                break
        if bl is None or bl[0] == "j" or not bl[2]:
            return None
        ids = bl[2]
        mk = gamen.bloc_g(bl)
        an = D.taio["事項の表 jotai が「案」"]
        # 左のメニューでは、計画の名前を添えない。添えないと同じ名前になる論点が2つ以上あるときだけ添える（docs/design.md 4節）
        moto = {i: D.jiko_row(i)["name"] + (an if D.jiko_row(i)["jotai"] == "案" else "") for i in ids}
        onaji = {n for n, c in collections.Counter(moto.values()).items() if c > 1}

        def mei(i):
            return moto[i] + (D.kei_soe_ji(i) if moto[i] in onaji else "")

        def li(i):
            if i == self.iid:
                return f'<li><span aria-current="page">{E(mei(i))}</span></li>'
            return f'<li><a href="{E(self.files[i])}">{E(mei(i))}</a></li>'
        if len(ids) > self.SIDE_MAX:
            pos = ids.index(self.iid) if self.iid in ids else 0
            a = max(0, min(pos - self.SIDE_MADO // 2, len(ids) - self.SIDE_MADO))
            mado = ids[a:a + self.SIDE_MADO]
            nokori = [i for i in ids if i not in mado]
            lst = (f'<ul>{"".join(li(i) for i in mado)}</ul><details><summary>{E(K.bun("gamen-nokori-ronten", n=len(nokori)))}</summary>'
                   f'<ul>{"".join(li(i) for i in nokori)}</ul></details>')
        else:
            lst = f'<ul>{"".join(li(i) for i in ids)}</ul>'
        if bl[0] == "s":
            namae, midashi = K.bun("sagasu-sonota"), K.bun("gamen-side-kihon")
        elif bl[0] == "k":
            namae, midashi = K.bun("sagasu-keikaku-ronten", keikaku=bl[1]), K.bun("gamen-side-group")
        else:
            namae, midashi = K.bun("mcp-matome-mei", matome=self.C["matome_d"][mk]["n"]), K.bun("gamen-side-group")
        link = f'<a class="ln-sidel" href="{E(gamen._q(b=pl["b"], k=kc, g=kc + "." + mk))}">{E(namae)}</a>'
        return midashi, link + f'<div class="ln-sidein">{lst}</div>'

    def html(self):
        D = self.D
        K = D.K
        P = gamen.Page(D, self.iid, self.files, self.bas)
        self.about_r = {}
        all_text = "\n".join(it.all_text() for s in self.secs.values() for g in s.groups.values()
                             for it in g.items)
        self.take_shirushi()  # 表示の見方を述べた応答の文は、領域から外す（画面には出さない）
        name = self.name()
        row = D.jiko_row(self.iid)
        betsu = [x for x in row["betsumei"].split(";") if x]
        # 題の下：件数の行、別名（補足）。種類と論点の説明の文は「このページについて」に移す（docs/design.md 4節の論点のページの2〜4）
        h1extra = ""
        h1extra += self.waku_html()
        if betsu:
            h1extra += f'<p class="ln-hosoku">{E(K.bun("gamen-betsumei", b="、".join(betsu)))}</p>'
        # 題の下の1行の下に、論点の ID の行（gamen-id-gyo。docs/design.md 4節の論点のページの4。2026-12-03）
        notice = gamen.hikoshiki_ronten(K)
        idgyo = f'<p class="ln-hosoku ln-idgyo">{E(K.bun("gamen-id-gyo", id=self.iid))}</p>'
        regions, body, menu = [], [], []
        # 印刷する領域の欄の行（画面の順。中身のある領域だけ。名前と件数は、領域の見出しと左のメニューの字。docs/design.md 4節）
        ryoiki = []
        keika = self.keika_html()
        if keika:
            body.append(keika)
            menu.append(("s-keika", K.bun("gamen-insatsu-keika")))
            ryoiki.append(("s-keika", K.bun("gamen-insatsu-keika"), K.bun("gamen-insatsu-keika-hyo")))
        for k in REGION:
            s = self.sec(k)
            if s is None:
                continue
            nm = re.sub(r"（\d+件）$", "", self.heads[s.name])
            migi = ""
            if k == "shiryo":
                nm = K.bun("gamen-r-shiryo")
                inner = self.ichiran_html() + self.generic(k, s, P)
                cnt = K.bun("gamen-kazu-kijutsu", n=s.count())
                mt = K.bun("gamen-kazu-shiryo-kasho", n=s.count())
            elif k == "gikai" and not self.count(k, s):
                # 質問が0件の論点（docs/design.md 4節の論点のページの6の「質問が0件の論点」。2026-12-13）：件数と、すべて開く・閉じるを出さない
                if ZERO_KATA == "B":
                    continue
                inner = self.gikai(s)
                cnt = ""
                mt = nm
            elif k == "gikai":
                inner = self.gikai(s)
                cnt = self.shitsumon_kazu(self.count(k, s))
                mt = K.bun("gamen-kazu-shurui", shu=nm, n=self.count(k, s))
                migi = gamen.tools(K, scope=f"s-{k}")
            elif k == "yosan":
                inner = self.generic(k, s, P)
                cnt = kazu_bun(K, k, self.count(k, s))
                mt = K.bun("gamen-kazu-yosan", n=self.count(k, s))
            else:
                inner = self.generic(k, s, P)
                cnt = kazu_bun(K, k, self.count(k, s))
                mt = K.bun("gamen-kazu-shurui", shu=nm, n=self.count(k, s))
            regions.append((k, nm))
            menu.append((f"s-{k}", mt))
            body.append(gamen.sec(f"s-{k}", nm, cnt, inner, migi=migi))
            ryoiki.append((f"s-{k}", nm, ryoiki_kazu(K, k, self.count(k, s)) if self.count(k, s) else ""))
        kh = self.kanren_html(P)
        if kh:
            regions.append(("kanren", K.bun("gamen-r-kanren")))
            menu.append(("s-kanren", K.bun("gamen-r-kanren")))
            body.append(gamen.sec("s-kanren", K.bun("gamen-r-kanren"), "", kh))
            ryoiki.append(("s-kanren", K.bun("gamen-r-kanren"), ""))
        notice += self.insatsu_basho(idgyo, *self.insatsu_html(ryoiki)) + self.prhead_html()
        menu.append(("s-about", K.bun("gamen-about")))
        body_text = re.sub(r"<[^>]+>", " ", "".join(body))
        self._body_html = "".join(body)
        about = self.about_html(all_text, P, body_text)
        crumb = gamen.crumb_html(self.bas, self.iid, K, self.F)
        zen = self.iid if self.yoten is not None and self.yoten.soto else None
        return gamen.page(K, name, "", f'<span class="namae">{E(name)}</span>', "".join(body) + about + self.owari_html(),
                          crumb=crumb, h1extra=h1extra, zen=zen, side=self.side_html(menu), notice=notice, body_cls="ln-rp")

    def zen_js(self):
        """「掲載している部分をすべて表示」の中身のファイル（gamen.zen_js）。中身が無い論点は None。"""
        if self.yoten is None or not self.yoten.soto:
            return None
        return gamen.zen_js(self.iid, self.yoten.soto)


def keika_wakeru(rows, n):
    """経過の表の行 [(年, 一般質問の行, {議案: (質問の数, カードの番号)})]（新しい順）を、新しいほうから質問の行（一般質問の質問項目と、
    議案への質疑の議案。どちらも1行）n 件の上の表と、残りに分ける → (上, 残り)。年の途中でも区切る。年の中の順はカードの番号の順
    （質問の一覧の順。新しい順）で、一般質問の行と議案の行はそれぞれ番号の順に並んでいるので、上は各欄の頭の部分になる。
    全部で n 件以下なら、残りは空。"""
    ue, shita, nokori = [], [], n
    for nen, a, b in rows:
        if nokori <= 0:
            shita.append((nen, a, b))
            continue
        bango = sorted([x[3] for x in a] + [v[1] for v in b.values()])
        if len(bango) <= nokori:
            ue.append((nen, a, b))
            nokori -= len(bango)
            continue
        kiri = bango[nokori - 1]
        ue.append((nen, [x for x in a if x[3] <= kiri], collections.OrderedDict((k, v) for k, v in b.items() if v[1] <= kiri)))
        shita.append((nen, [x for x in a if x[3] > kiri], collections.OrderedDict((k, v) for k, v in b.items() if v[1] > kiri)))
        nokori = 0
    return ue, shita


NENDO_RE = re.compile(r"^(\d{4})年(\d{1,2})月(\d{1,2})日$")


def nendo_of(date, K):
    """質問の日付（会議の日。「2025年3月10日」）→ その日が入る年度の字（4月から翌年の3月まで。docs/design.md 3節の nendo-kikan と
    同じ期間。字は nendo の行。例「2024年度」）。docs/design.md 4節の「これまでの経過の年度」（2026-12-04）。形が違えば止める。"""
    m = NENDO_RE.match(date)
    if not m:
        raise SystemExit(f"止めた：質問の日付の形が違う：{date}")
    nen, tsuki = int(m.group(1)), int(m.group(2))
    if not 1 <= tsuki <= 12:
        raise SystemExit(f"止めた：質問の日付の月が違う：{date}")
    return K.bun("nendo", nendo=nen if tsuki >= 4 else nen - 1)


def keika_hiduke(date, K):
    """経過の表の行の日付（docs/design.md 4節の「これまでの経過の年度」）：会議の日が4月〜12月なら月日の字（「12月13日」）、1月〜3月なら
    年度の数の翌年の日付なので、年を付けた字（nengappi の行。「2025年3月10日」）。形が違えば止める。"""
    m = NENDO_RE.match(date)
    if not m:
        raise SystemExit(f"止めた：質問の日付の形が違う：{date}")
    nen, tsuki, hi = (int(x) for x in m.groups())
    if tsuki <= 3:
        return K.bun("nengappi", nen=nen, tsuki=tsuki, hi=hi)
    return date[len(m.group(1)) + 1:]  # 質問のカードの日付の、年のあとの字（前と同じ）


DATE_RE = re.compile(r"^(.*)（([^（）]*)）$")


def split_date(name, nashi):
    """資料の名前（応答の字）→ (名前, 版の表記と日付)。名前の終わりの括弧に、年（「2024年」の形）があるか、
    日付が無いことの字（docs/design.md の「資料の一覧の表 hiduke が空」）があるときだけ分ける。
    「（第9期）」のように、名前の一部の括弧は分けない。分けても、字は応答のまま（並べ替えも、書き換えもしない）。"""
    m = DATE_RE.match(name)
    if m and (re.search(r"\d{4}年", m.group(2)) or m.group(2) == nashi):
        return m.group(1), m.group(2)
    return name, ""


def fb_html(D, iid=None, tag="h2"):
    K = D.K
    idp = f"<p>{E(K.bun("gamen-id", id=iid))}</p>" if iid else ""
    return (f'<div class="ln-calm ln-fb"><{tag}>{E(K.bun("gamen-fb"))}</{tag}><p>{E(K.bun("gamen-fb-bun"))}</p><ul>'
            f'<li>{E(K.bun("gamen-fb-1"))}</li><li>{E(K.bun("gamen-fb-2"))}</li><li>{E(K.bun("gamen-fb-3"))}</li></ul>{idp}'
            f'<p><a href="{gamen.ABOUT}#s-renraku">{E(K.bun("gamen-fb-saki"))}</a></p></div>')


def file_name(iid):
    return f"ronten-{iid}.html"
