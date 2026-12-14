"""論点ノートの画面（docs/design.md 4節の「論点ノートの画面」）の共通の部分。

MCP の応答のデータ（mcp/data/outou.json.gz）を読み、応答の文（見出しと箇条書きの字）を HTML に読み替える。
字は応答の文のまま使う。画面のために足す言葉は、docs/design.md 3節の定型文の gamen- と sagasu- の行から読む。
応答の文のうち、MCP のツールの呼び方を述べた文（続きの番号、引数の ID）は、画面では使えないので外す。
外す文の形は docs/design.md の定型文の表から読む。

ページの枠（検索エンジンの設定、論点ノートの中の移動の帯、断り、上へ戻る、フッター）と、部品の HTML もここで作る。
hino-portal の共通の部品は使わない（docs/design.md 4節の「ページの枠」。2026-12-01）。基本の部品の CSS は tools/gamen_kihon.css で、
その前に docs/design.md 5節の「論点ノートの画面の値」の表を :root の変数（--ln-…）として入れる。
ページの CSS は tools/gamen.css。クラス名と変数の名前は ln- で始まる。
"""
import gzip
import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_note as bn  # noqa: E402
import build_suji as bs  # noqa: E402
import jiko  # noqa: E402
import yosan as ys  # noqa: E402

REPO = os.path.dirname(HERE)
OUTOU = os.path.join(REPO, "mcp", "data", "outou.json.gz")
CSS_PATH = os.path.join(HERE, "gamen.css")
KIHON_PATH = os.path.join(HERE, "gamen_kihon.css")
SAGASU_TPL = os.path.join(HERE, "gamen_sagasu.html")
DESIGN_MD = os.path.join(REPO, "docs", "design.md")
# 検索エンジンに表示させない設定（docs/design.md 4節の「検索エンジン」。全部のページの head に入れる）
ROBOTS = '<meta name="robots" content="noindex">'
CSS_NAME = "gamen.css"
E = html.escape


# ---- データ ----

class Kotoba:
    """docs/design.md 3節の2つ目の表（定型文）を、ID の字のままで引く。bun は {…} に字を入れた文、ji は文の字のまま
    （論点を探すの画面の側で字を入れる文と、文の形を作るのに使う文）。"""

    def __init__(self, design):
        self.h2 = design.h2

    def bun(self, key, **kw):
        if key not in self.h2:
            raise SystemExit(f"止めた：docs/design.md の定型文に無い ID：{key}")
        return self.h2[key].format(**kw)

    def ji(self, key):
        if key not in self.h2:
            raise SystemExit(f"止めた：docs/design.md の定型文に無い ID：{key}")
        return self.h2[key]


class Data:
    def __init__(self, outou=OUTOU):
        with gzip.open(outou) as f:
            self.d = json.load(f)
        self.design = bs.read_design()
        self.teikei = self.design.h2
        self.taio = {k: v[0] for k, v in self.design.h1.items()}
        self.K = Kotoba(self.design)
        self.hikisu = sorted({a["name"] for t in self.d["tools"] for a in t["args"]} | {t["name"] for t in self.d["tools"]})
        self.jiko = {r["id"]: r for r in jiko.read()}
        # 質問との対応の読み取りがまだの論点（SCHEMA.md 7.10 の taio/shudai-mada.tsv。2026-12-13）
        import yomi
        self.taio_mada = {r["jiko"] for r in yomi.read_mada()}

    def bun(self, tool, key):
        o = self.d["outou"][tool]
        return None if key not in o else self.d["bun"][o[key]]

    def pages(self, tool, base):
        """base（例 issue=teiin）の page=1, 2, … の文の並び。"""
        out = []
        p = 1
        while True:
            b = self.bun(tool, f"{base}&page={p}")
            if b is None:
                break
            out.append(b)
            p += 1
        if not out:
            b = self.bun(tool, base)
            if b is None:
                raise KeyError(f"{tool} {base} が応答のデータに無い")
            out.append(b)
        return out

    def themes_bun(self):
        """テーマの数と名前（theme の応答の一覧の行の字。並びは応答のまま）→ dict(n, themes)。定型文の {n} と {themes} に入れる
        （docs/design.md 3節の gamen-bunrui-ikkai-setsumei、sagasu-ichi-setsumei）。読めなければ止める。"""
        t = self.d["bun"][self.d["outou"]["theme"][""]]
        names = [m.group(1) for m in re.finditer(r"^- (.+?)（theme：[^（）]+）$", t, re.M)]
        if not names:
            raise SystemExit("止めた：theme の応答の一覧から、テーマの名前が読めない")
        return dict(n=len(names), themes="、".join(names))

    def gamen_ji(self, t):
        """応答の言葉 → 画面の言葉（docs/design.md 4節の「画面だけの言葉」のうち、文の中で替えるもの）：ronten-mada を gamen-mada に、
        ronten-nashi（「{keikaku}の章立てに該当しない論点」）を gamen-sonota-shou に。"""
        t = t.replace(self.K.ji("ronten-mada"), self.K.ji("gamen-mada"))
        a = self.K.ji("ronten-nashi").replace("{keikaku}", "")
        # 計画の名前は、終わりに版の括弧（「（第９期）」）が付くことがある
        return re.sub("[^　、。「」『』（）\\s]+(?:（[^（）]*）)?" + re.escape(a), self.K.ji("gamen-sonota-shou"), t)

    def jiko_row(self, iid):
        if iid not in self.jiko:
            raise SystemExit(f"止めた：事項の表に無い論点：{iid}")
        return self.jiko[iid]

    @property
    def kei(self):
        """論点の ID → 添える計画の名前（tools/build_note.py の keikaku_mei_of。docs/design.md 4節の
        「論点の名前に添える計画の名前」）。計画の章立てに該当しない論点は入らない。"""
        if not hasattr(self, "_kei"):
            import inputs
            self._kei = bn.keikaku_mei_of(inputs.Inputs(), list(self.jiko.values()))
        return self._kei

    def kei_soe(self, iid):
        """論点の名前のあとに添える計画の名前（ronten-keikaku の文。HTML。tools/build_note.py の keikaku_soe）。添えない論点は空。"""
        # build_note の資料からの文の目印（私用領域の字）は、画面では使わないので外す（docs/design.md 4節の「検査」。2026-12-01）
        return bn.keikaku_soe(self.design, self.kei, iid).replace(bn.A, "").replace(bn.B, "")

    def kei_soe_ji(self, iid):
        """kei_soe の字（HTML にしない。応答の字から外すときと、論点を探すのデータに使う）。"""
        return self.K.bun("ronten-keikaku", keikaku=self.kei[iid]) if iid in self.kei else ""


def tmpl_re(t):
    """定型文（{…} を含む）→ 正規表現。"""
    parts = re.split(r"\{[a-z_]+\}", t)
    return "".join(re.escape(p) + ("(.*?)" if i < len(parts) - 1 else "") for i, p in enumerate(parts))


# ---- 応答の文から外すもの ----

class Kesu:
    """MCP のツールの呼び方を述べた所を外す。"""

    def __init__(self, D):
        T = D.teikei
        self.lines = [re.compile("^" + tmpl_re(T[k]) + "$") for k in ("mcp-tsuzuki", "mcp-tsuzuki-dai")]
        # 文の途中から続きを指す定型文（あとに「（page：N）」が付く）
        self.bubun = [re.compile(tmpl_re(T[k]) + r"（page：\d+）") for k in
                      ("mcp-issue-shiryo-tsuzuki", "mcp-issue-yosan-tsuzuki")]
        self.bun_ = [re.compile(tmpl_re(T["mcp-issue-gikai-tsuzuki"]))]
        self.kagi = re.compile("（(?:" + "|".join(map(re.escape, D.hikisu)) + ")：[^（）]*(?:（[^（）]*）[^（）]*)*）")
        self.atama = T["mcp-atama"]

    def line(self, s, keep_issue=False):
        """1行 → 外したあとの行（行ごと外すときは None）。keep_issue のときは、論点の行（「- 」で始まる行）の
        issue の ID を残す（論点のページへのリンクに使い、HTML にするときに外す）。"""
        if s == self.atama:
            return None
        if any(r.match(s) for r in self.lines):
            return None
        for r in self.bubun + self.bun_:
            if r.fullmatch(s.strip()):
                return None
        if keep_issue and s.startswith("- "):
            s = self.kagi.sub(lambda m: m.group(0) if m.group(0).startswith("（issue：") else "", s)
        else:
            s = self.kagi.sub("", s)
        # ツールの引数で引くことを述べた文（「…を issue に付けると…」「…を、field の引数に付けて呼ぶと…」）
        bun = re.split(r"(?<=。)", s)
        keep = [b for b in bun if not re.search(r"(引数|issue に付け|issue に指定|issue で返|issue では返|ID を添えています|この応答|指定して呼ぶ)", b)]
        if len(keep) != len(bun):
            s = "".join(keep)
            if not s.strip():
                return None
        return s


# ---- 箇条書きの読み取り ----

class Item:
    def __init__(self, text):
        self.text = text
        self.kids = []

    def walk(self):
        yield self
        for k in self.kids:
            yield from k.walk()

    def all_text(self):
        return "\n".join(i.text for i in self.walk())


def parse_blocks(lines):
    """行の並び → [('h3', 字) | ('h4', 字) | ('p', 字) | ('ul', [Item])]。"""
    out = []
    stack = []  # (indent, Item)
    open_q = None

    def cur_ul():
        if not out or out[-1][0] != "ul":
            out.append(("ul", []))
        return out[-1][1]

    for raw in lines:
        if not raw.strip():
            stack = []
            open_q = None
            continue
        ind = len(raw) - len(raw.lstrip(" "))
        s = raw.strip()
        if open_q is not None and ind > 0:
            open_q.text += "\n" + s
            if s.endswith("」"):
                open_q = None
            continue
        if s.startswith("- "):
            it = Item(s[2:])
            while stack and stack[-1][0] >= ind:
                stack.pop()
            if stack:
                stack[-1][1].kids.append(it)
            else:
                if ind:
                    raise ValueError(f"字下げの親が無い行：{raw}")
                cur_ul().append(it)
            stack.append((ind, it))
            if it.text.startswith("「") and not it.text.endswith("」") and it.text.count("「") > it.text.count("」"):
                open_q = it
            continue
        if ind and stack:
            stack[-1][1].text += "\n" + s
            continue
        stack = []
        if s.startswith("#### "):
            out.append(("h4", s[5:]))
        elif s.startswith("### "):
            out.append(("h3", s[4:]))
        else:
            out.append(("p", s))
    return out


class Group:
    def __init__(self, head):
        self.head = head
        self.pre = []
        self.items = []
        self.post = []
        self.sub = None  # #### の見出し（ある群だけ）


class Section:
    def __init__(self, name):
        self.name = name
        self.groups = {"": Group("")}
        self.blocks = []

    def group(self, head):
        if head not in self.groups:
            self.groups[head] = Group(head)
        return self.groups[head]

    def add(self, blocks):
        g = self.groups[""]
        # 応答の節1つ分（## の見出しの下）の、頭の文と項目（同じグループの論点の節で、グループごとに分けて表示するため）。
        # 頭の文が前の節と同じもの（続きの応答）は、前の節に足す
        blk = None
        for kind, v in blocks:
            if kind in ("h3", "h4"):
                g = self.group(v)
                g.level = kind
            elif kind == "p":
                if g is self.groups[""] and blk is None:
                    blk = next((b for b in self.blocks if v in b[0]), None)
                    if blk is None:
                        blk = ([], [])
                        self.blocks.append(blk)
                if g is self.groups[""] and v not in blk[0] and not blk[1]:
                    blk[0].append(v)
                if v in g.pre:  # 続きの応答で、同じ質問の頭の行がくり返される
                    continue
                (g.post if g.items else g.pre).append(v)
            else:
                if g is self.groups[""]:
                    if blk is None:
                        blk = ([], [])
                        self.blocks.append(blk)
                    blk[1].extend(v)
                g.items.extend(v)

    def count(self):
        return sum(len(g.items) for g in self.groups.values())


def base_name(h):
    """節の見出し → 合わせる名前（「（続き）」と「（N件）」を除く）。"""
    return re.sub(r"（(?:続き|新しい順|資料ごと|\d+件)）$", "", h)


def read_issue(D, iid, keep_issue=()):
    """論点の応答（続きの全部）→ (題, 頭の文の並び, {節の名前: Section}, 節の見出しの字)。
    keep_issue の節の論点の行は、issue の ID を残す。"""
    K = Kesu(D)
    title, lead, secs, heads = None, [], {}, {}
    for b in D.pages("issue", f"issue={iid}"):
        lines = []
        sec = None
        for l in b.split("\n"):
            if l.startswith("## "):
                sec = base_name(l[3:].strip())
            x = K.line(l, keep_issue=sec in keep_issue)
            if x is not None:
                lines.append(x)
        cur = None
        buf = []

        def flush():
            if cur is not None:
                secs.setdefault(base_name(cur), Section(base_name(cur))).add(parse_blocks(buf))

        for l in lines:
            if l.startswith("# "):
                t = l[2:].strip()
                if title is None:
                    title = t
                elif t != title:
                    raise ValueError(f"題が続きで違う：{t}")
                continue
            if l.startswith("## "):
                flush()
                cur = l[3:].strip()
                if base_name(cur) == cur or base_name(cur) not in heads:
                    heads[base_name(cur)] = cur
                buf = []
                continue
            if cur is None:
                if l.strip() and title is not None:
                    lead.append(l.strip())
                continue
            buf.append(l)
        flush()
    return title, lead, secs, heads


# ---- 総合計画の体系とテーマの中の位置 ----

KAGI_ISSUE = re.compile(r"^(.*?)（issue：([^　]+?)）((?:　.*)?)$")


class Ichi:
    """field と theme の応答の「論点の一覧」の節を全部読み、論点ごとの位置とグループの説明の文を持つ。
    - field：柱と政策の行、分野（応答の題）、### の見出し（基本施策など）、#### の見出し（グループ）
    - theme：テーマ（応答の題）、### の見出し（章立て）、#### の見出し（グループ）
    ### の見出しに issue の ID があるものは、グループとして読む。
    節の見出しや柱の行が読めないときは、黙って位置を落とさずに止まる。"""

    def __init__(self, D, yomu=True):
        T = D.teikei
        self.midashi = T["mcp-midashi-ronten"]
        self.kihon_jishin = T["ronten-kihon-jishin"]
        self.yomanai_bun = T["mcp-ronten-bunya-yomanai"]
        self.tsuzuki = T["mcp-midashi-tsuzuki"]
        self.places = {}   # 論点の ID → [位置]
        self.groups = {}   # グループの ID → (名前, 説明の文)
        self.kihon = {}    # (tool, base, ### の見出し) → 基本施策の論点の ID
        self.names = {}    # 論点の ID → 名前
        if not yomu:
            return
        bad = []
        for tool in ("field", "theme"):
            bases = sorted({re.sub(r"(^|&)page=\d+$", "", k) for k in D.d["outou"][tool]})
            for base in bases:
                if base == "":
                    continue
                n_before = sum(len(v) for v in self.places.values())
                found, hashira = self.read(D, tool, base)
                if tool == "field" and not base.startswith("field=wadai"):
                    if not found:
                        bad.append(f"{tool} {base}：節「{self.midashi}」が無い")
                    if hashira is None:
                        bad.append(f"{tool} {base}：柱と政策の行が無い")
                if found and sum(len(v) for v in self.places.values()) == n_before:
                    bad.append(f"{tool} {base}：節「{self.midashi}」に論点の行が無い")
        if bad:
            raise SystemExit("止めた：field と theme の応答の、論点の並び（mcp-midashi-ronten の節）が読めない\n" + "\n".join(bad))

    def read(self, D, tool, base, pages=None):
        """pages を渡すと、D.pages(tool, base) の代わりに、その応答の並びを読む（検査で、つないだ応答を読むため）。"""
        dai = hashira = sec = h3 = h3_gid = h4_gid = None
        last = None
        yomanai = False  # 論点に分ける作業をしていない分野（### の見出しはテーマの名前）
        found = False
        for b in (D.pages(tool, base) if pages is None else pages):
            for l in b.split("\n"):
                if l.startswith("# ") and dai is None:
                    dai = re.sub(r"（(field|theme)：[^（）]*）$", "", l[2:])
                elif l.startswith("- 柱") and sec is None and hashira is None:
                    hashira = l[2:]
                elif l.startswith("## "):
                    if sec is not None and l[3:] == self.tsuzuki.format(midashi=sec):
                        # 続きの応答の頭の、前の節の続きの見出し（mcp-midashi-tsuzuki）。節は前の応答から続いているので、
                        # ### と #### の見出しを引き継ぐ（docs/design.md 4節の論点のページの6「テーマでの位置」。2026-12-14）
                        last = None
                        continue
                    sec = base_name(l[3:])
                    if sec == self.midashi:
                        found = True
                    h3 = h3_gid = h4_gid = None
                elif sec == self.midashi:
                    if l.startswith("### "):
                        h3, h4_gid = l[4:], None
                        m = KAGI_ISSUE.match(h3)
                        h3_gid = None
                        if m and not m.group(3):
                            h3_gid = m.group(2)
                            self.groups.setdefault(h3_gid, [m.group(1), None])
                        last = "h3"
                    elif l.startswith("#### "):
                        m = KAGI_ISSUE.match(l[5:])
                        if not m or m.group(3):
                            # グループに入れていない論点の見出し（ID が無い。2026-11-30 の段階1 から）
                            h4_gid, last = None, None
                            continue
                        h4_gid = m.group(2)
                        self.groups.setdefault(h4_gid, [m.group(1), None])
                        last = "h4"
                    elif l.startswith("- "):
                        m = KAGI_ISSUE.match(l[2:])
                        if not m:
                            continue  # ID の無い論点（準備中の論点など）
                        iid = m.group(2)
                        self.names.setdefault(iid, m.group(1))
                        if self.kihon_jishin in m.group(3):
                            self.kihon[(tool, base, h3)] = iid
                        p = {"tool": tool, "base": base, "dai": dai, "hashira": hashira, "h3": h3,
                             "gid": h4_gid or h3_gid, "yomanai": yomanai}
                        if h3_gid:
                            p["h3"] = None
                        lst = self.places.setdefault(iid, [])
                        if p not in lst:
                            lst.append(p)
                    elif l.strip():
                        if h3 is None and l == self.yomanai_bun:
                            yomanai = True
                        g = h4_gid if last == "h4" else h3_gid if last == "h3" else None
                        if g and self.groups[g][1] is None:
                            self.groups[g][1] = l
                        last = None
        return found, hashira

    def of(self, iid):
        if iid not in self.places:
            raise SystemExit(f"止めた：{iid} が、field と theme の応答の mcp-midashi-ronten の節のどこにも無い")
        return self.places[iid]

    def kihon_id(self, p):
        if p["h3"] is None:
            return None
        return self.kihon.get((p["tool"], p["base"], p["h3"]))


def ichi(D):
    if not hasattr(D, "_ichi"):
        D._ichi = Ichi(D)
    return D._ichi


def yosan_ari(D):
    """予算の事業の節がある論点の ID の集まり。"""
    if not hasattr(D, "_yosan"):
        h = "## " + D.teikei["mcp-midashi-issue-yosan"]
        out = set()
        for k, v in D.d["outou"]["issue"].items():
            if h + "\n" in D.d["bun"][v] or D.d["bun"][v].endswith(h):
                out.add(re.sub(r"^issue=|&page=\d+$", "", k))
        D._yosan = out
    return D._yosan


class Page:
    """1つのページの中の状態：リンクを付けられる論点のファイル、説明の文を出したグループ。"""

    def __init__(self, D, cur, files, bas=None):
        self.D = D
        self.cur = cur
        self.files = files
        self.bas = bas
        self.group_shown = set()

    def ronten(self, name, iid):
        fn = self.files.get(iid)
        if fn and iid != self.cur:
            return f'<a class="namae" href="{E(fn)}">{E(name)}</a>'
        return f'<span class="namae">{E(name)}</span>'

    def group_name(self, gid):
        name = ichi(self.D).groups[gid][0] if gid in ichi(self.D).groups else gid.split(":", 1)[-1]
        K = self.D.K
        t = K.bun("mcp-matome-mei", matome="\0")
        a, z = t.split("\0")
        return E(a) + f'<span class="namae">{E(name)}</span>' + E(z)

    def group_setsumei(self, gid, only_first=False):
        """グループの説明の文（初めて出る所だけ）。only_first のときは、ページでまだどのグループの説明も出していない
        ときだけ出す。"""
        if gid in self.group_shown or (only_first and self.group_shown):
            return ""
        g = ichi(self.D).groups.get(gid)
        if not g or not g[1]:
            raise SystemExit(f"止めた：{gid} の説明の文が、field と theme の応答に無い")
        self.group_shown.add(gid)
        return f'<p class="ln-pathnote">{E(g[1])}</p>'

    def theme_html(self, iid, setsumei=True):
        """テーマでの位置（theme の応答の論点の一覧）と、グループの説明の文（setsumei が偽なら置かない）。"""
        D = self.D
        K = D.K
        I = ichi(D)
        out = []
        for p in I.of(iid):
            if p["tool"] != "theme":
                continue
            a, z = K.bun("gamen-theme-mei", theme="\0").split("\0")
            crumbs = [E(a) + f'<span class="namae">{E(p["dai"])}</span>' + E(z)]
            if p["h3"]:
                crumbs.append(f'<span class="namae">{E(self.D.gamen_ji(p["h3"]))}</span>')
            if p["gid"]:
                crumbs.append(self.group_name(p["gid"]))
            li = '<ol class="ln-mcrumb">' + "".join(f"<li><span>{c}</span></li>" for c in crumbs) + "</ol>"
            if p["gid"] and setsumei:
                li += self.group_setsumei(p["gid"])
            out.append(li)
        return "".join(out)

    def group_link(self, gid, row_iid):
        """グループの名前。行の論点が、論点を探すの分野の表示のそのグループにあれば、そこへのリンクにする。"""
        name = ichi(self.D).groups[gid][0] if gid in ichi(self.D).groups else gid.split(":", 1)[-1]
        for p in ((self.bas or {}).get(row_iid) or {}).get("p", []):
            if p["g"] == gid:
                k = kihon_code(p["k"])
                return f'<a class="namae" href="{E(_q(b=p["b"], k=k, g=k + "." + gid))}">{E(name)}</a>'
        return f'<span class="namae">{E(name)}</span>'

    def ronten_item(self, text):
        """論点の一覧の行（「名前（issue：ID）　…　グループ：名前（issue：ID）　（テーマ：名前）」）→ HTML。
        1つめに論点の名前（その論点のページへのリンク）、続けて補足の文字で、数、グループ、テーマを、左から詰めて並べる
        （docs/design.md 4節の論点のページの6「関連する論点」。2026-12-01）。"""
        m = KAGI_ISSUE.match(text)
        if not m:
            # ID の無い論点（議会での質問と町の資料の記述を、まだ載せていない論点）は、名前だけを出す
            name, _, rest = text.partition("　")
            rest = self.D.gamen_ji(rest)
            return f'<span class="namae">{E(name)}</span>' + (f'<span class="ln-hosoku">{E(rest)}</span>' if rest else "")
        name, iid, rest = m.groups()
        rest = self.D.gamen_ji(rest)
        out = self.ronten(name, iid)
        gpre = self.D.K.bun("mcp-matome-mei", matome="\0").split("\0")[0]
        kazu, groups, theme = [], [], []
        for seg in rest.split("　"):
            if not seg:
                continue
            g = KAGI_ISSUE.match(seg)
            if seg.startswith(gpre) and g:
                groups.append(self.group_link(g.group(2), iid))
            elif seg.startswith("（") and seg.endswith("）") and "：" in seg:
                a, b = seg[1:-1].split("：", 1)
                theme.append(E(a + "：") + f'<span class="namae">{E(b)}</span>')
            else:
                kazu.append(E(seg))
        hs = kazu + ([E(gpre) + "、".join(groups)] if groups else []) + theme
        return out + (f'<span class="ln-hosoku">{"　".join(hs)}</span>' if hs else "")


# ---- HTML（部品とページの枠は、このファイルの終わり） ----

URL = re.compile(r"https?://[^\s　]+")
COUNCIL = "kken78.github.io/hino-council-search"
NEWTAB = ""  # 新しいタブで開くリンクの読み上げの字（Fuda を作ったときに docs/design.md から入れる）
MOTO = ""    # もとの資料の行の頭の字（同じ）


class Fuda:
    """生成AIの判断などの目印にする言葉（docs/design.md 3節の対応の表から読む）。目印は、色を使わず線の種類で分ける
    （2回とも＝実線、2回のうち1回＝破線、人は未確認＝点線、人が内容を確認した質問＝二重線と太字）。"""

    def __init__(self, D):
        global NEWTAB, MOTO
        NEWTAB = D.K.bun("gamen-shintab")
        MOTO = D.taio["資料の一覧の表 namae と、shiryo のページ"]
        self.chu = D.teikei["mcp-issue-chu"].split("{")[0]
        self.shihyo_setsumei = D.teikei["kisai-shihyo-setsumei"]
        # 指標の表組の下の、説明の文の2文目から（docs/design.md 4節の「計画の指標の表の段落」の5。2026-12-14）
        self.shihyo_ato = self.shihyo_setsumei.partition("。")[2]
        T = D.taio
        keys = [k for k in T if re.match(r"^(質問と事項の対応の表|資料の段落と事項の対応の表|予算の事業と事項の対応の表|"
                                         r"質問の題と分野の対応の表) (question|yomi|chushin)", k)]
        self.words = sorted({T[k] for k in keys if not T[k].startswith("（")}, key=len, reverse=True)
        self.words.append(D.teikei["shitsumon-kakutei"])
        # テーマの論点の分類の、2回のうち1回だけの判断の目印（論点を探すの yomi-2 と同じ言葉）
        self.ichi_ikkai = T["テーマの論点と分野の対応の表 yomi が「1回だけ」"]
        # 表示しない印（2回とも同じ判断だったもの、生成AIが選んだ質問）
        self.kakusu = {T[k] for k in T if re.match(r"^(質問と事項の対応の表|資料の段落と事項の対応の表|予算の事業と事項の対応の表) yomi が「一致」$", k)}
        self.kakusu.add(T["質問と事項の対応の表 question"])

    def kind(self, w):
        if "のうち1回" in w:
            return "ikkai"
        if "未確認" in w:
            return "mikakunin"
        if w.startswith("人が"):
            return "hito"
        return ""

    def mark(self, w):
        """印の HTML。「生成AIの判断：2回とも」と「生成AIが選んだ質問（人は未確認）」は表示しない（docs/design.md 4節の
        「生成AIの判断の目印」。2026-12-01）。"""
        if w in self.kakusu:
            return ""
        k = self.kind(w)
        return f'<span class="ln-j{(" " + k) if k else ""}">{E(w)}</span>'


def a_ext(url, inner, cls=""):
    c = f' class="{cls}"' if cls else ""
    return (f'<a href="{E(url)}"{c} target="_blank" rel="noopener">{inner}'
            f'<span class="ln-nt" aria-hidden="true"></span><span class="ln-sr">{E(NEWTAB)}</span></a>')


def link_html(text, kaigiroku_word="会議録"):
    """字の中の URL をリンクにする。URL の前の「ラベル：名前」の名前をリンクの字にする（字は応答のまま）。"""
    m = URL.search(text)
    if not m:
        return E(text)
    url = m.group(0)
    before, after = text[:m.start()], text[m.end():]
    label, name = "", before
    if "：" in before:
        i = before.index("：")
        label, name = before[:i + 1], before[i + 1:]
    name = name.strip("　 ")
    cls = "namae"  # 資料の名前（字の確認では名前として除く）
    if not name:
        cls = ""
        name = kaigiroku_word if COUNCIL in url else url.split("/")[2]
        if label and not label.startswith(MOTO):
            name, label = label.rstrip("："), ""
    return E(label) + a_ext(url, E(name), cls) + link_html(after)


def inline(text, F):
    """1行の字 → HTML（目印とリンク）。"""
    segs = text.split("　")
    if any(s in F.words for s in segs):
        out = []
        for s in segs:
            out.append(F.mark(s) if s in F.words else link_html(s))
        return " ".join(out)
    if text.startswith(F.chu):
        return f'<span class="ln-chu">{E(text)}</span>'
    return link_html(text)


def gazo_src(path):
    """入力の画像のパス（data/hyo_gazo/<計画>/<名前>.png）→ 画面の中の場所（hyo/<計画>/<名前>.png。tools/build_gamen.py が写す）。"""
    return "hyo/" + path.split("data/hyo_gazo/", 1)[1]


def gazo_of(t):
    import kisai_hyo as kh
    return kh.gazo_jouhou(t)


def is_quote(t):
    return t.startswith("「") and t.endswith("」")


LABEL_Q = re.compile(r"^([^「」：]{1,20})：「(.*)」$", re.S)


class HyoShirushi:
    """資料の段落の記述の中の、表とグラフの字の並びを替えた印（docs/design.md 3節の kisai-hyo-。SCHEMA.md 7.13。2026-12-01）。
    応答の印を見分け、画面では、表の印の所で引用を区切って表を置き、もとの資料のページへの文をリンクにする。"""

    def __init__(self, D):
        T = D.teikei
        # 題（{dai}）は、印の終わりの字（{dai} のあとの字）をまたがない（題に〔〕を含む表があるため、字の種類では区切らない）
        owari = [T[k].split("{dai}")[1] for k in ("kisai-hyo-kumi-shirushi", "kisai-hyo-kumi-shirushi-mae",
                                                    "kisai-sou-shirushi-graph")]
        dai = "((?:(?!" + "|".join(map(re.escape, owari)) + ").)+?)"

        def kumi(a, nashi):
            return tmpl_re(a).replace("(.*?)", dai) + "|" + re.escape(nashi)
        hajime = kumi(T["kisai-hyo-kumi-shirushi"], T["kisai-hyo-kumi-shirushi-nashi"])
        mae = kumi(T["kisai-hyo-kumi-shirushi-mae"], T["kisai-hyo-kumi-shirushi-mae-nashi"])
        # 資料の表の層のグラフの印（kisai-sou-shirushi-graph。SCHEMA.md 7.13 の「資料の表の層」。2026-12-01）
        graph = kumi(T["kisai-sou-shirushi-graph"], T["kisai-sou-shirushi-graph-nashi"])
        self.kumi = re.compile(hajime + "|" + mae + "|" + graph)
        lk = tmpl_re(T["kisai-hyo-link-mcp"]).replace("(.*?)", "([^〔〕]+?)", 1).replace("(.*?)", r"(https?://[^\s　]+)", 1)
        self.link = re.compile(lk)
        # グループ：1 表の印（2 題）、3 2回目からの表の印（4 題）、5 ページへの文（6 文、7 URL）、8 グラフの印（9 題）
        self.zen = re.compile("(" + hajime + ")|(" + mae + ")|(" + lk + ")|(" + graph + ")")
        self.dai = re.compile("^" + tmpl_re(T["kisai-hyo-kumi"]).replace("(.*?)", "(.+)") + "$")
        self.dai_nashi = T["kisai-hyo-kumi-nashi"]
        self.dai_graph = re.compile("^" + tmpl_re(T["kisai-sou-graph"]).replace("(.*?)", "(.+)") + "$")
        self.dai_graph_nashi = T["kisai-sou-graph-nashi"]
        self.gamen = T["kisai-hyo-link-gamen"]

    def is_hyo(self, k):
        """記述の子の行が、表組の行（表の題の行と Markdown の表）か。"""
        head, _, rest = k.text.partition("\n")
        return bool(rest.startswith("|") and self.dai_of(head) is not None)

    def dai_of(self, head):
        """表組の題の行 → 題の字（題の無い表は空）。表組の題の行でなければ None。"""
        for r, nashi in ((self.dai, self.dai_nashi), (self.dai_graph, self.dai_graph_nashi)):
            m = r.match(head)
            if m:
                return m.group(1)
            if head == nashi:
                return ""
        return None

    def nozoku(self, t):
        """引用の字から、表の印を除き、もとの資料のページへの文を、画面の形（URL を除いた形）にする（検査と検索の本文）。"""
        t = self.kumi.sub("", t)
        return self.link.sub(lambda m: self.gamen.format(link=m.group(1)), t)


class SouGamen:
    """資料の表の層の表と画像の、画面だけで使う情報（SCHEMA.md 7.13 の「資料の表の層」、docs/design.md 4節。2026-12-01）。
    応答の記述は、表の結合と画像を持たないので、記述（もとの資料の URL と、印を除いた字）から、tools/kisai_hyo.py の替え方の
    印の順の情報（("hyo", 層の表か None)、("mae",)、("link", 画像の並び)）を引く。層のファイルの無いページの記述は、引かない。"""

    def __init__(self, D):
        self.D = D
        self._idx = None
        self.tsukatta = set()     # 画面で使った画像のパス（入力の data/hyo_gazo/…）

    def idx(self):
        if self._idx is None:
            import inputs
            import keys
            import kisai as ks
            import kisai_hyo as kh
            import shogo
            inp = inputs.Inputs()
            out, _ = ks.kijutsu(inp, ks.read(), ks.bunsho_hiduke(), ks.wariate_set())
            mitei = self.D.K.bun("kisai-sou-mitei")
            idx = {}
            for x in out:
                b = kh.bunkatsu(inp, x)
                if b is None or not b.sou or not b.kawatta:
                    continue
                segs, ji = [], []
                for p in b.paras:
                    for g in p:
                        if isinstance(g, str):
                            ji += [q for q in shogo.kuzure(g)[0] if q is not None]
                        elif g[0] == "hyo":
                            t = b.hyo[g[1]]
                            segs.append(("hyo", t if t.get("kind") == "sou" else None) if g[2] else ("mae",))
                        else:
                            segs.append(("link", g[1]))
                hyo_sig = []
                for t in b.hyo:
                    if t.get("kind") == "sou":
                        head, rows, _ = kh.midashi_hitotsu(t, mitei)
                    else:
                        n = max([len(t["head"])] + [len(r) for r in t["rows"]])
                        head, rows = t["head"] + [""] * (n - len(t["head"])), [r + [""] * (n - len(r)) for r in t["rows"]]
                    hyo_sig.append(hyo_kagi(head, rows))
                k = (keys.source_url(inp, x["source"]), kh.sou_ji("".join(ji)), tuple(hyo_sig), tuple(a[0] for a in segs))
                if k in idx:
                    # 同じ字の記述で、もとの資料のページへの文に添える画像だけが違うときは、画像を合わせる（docs/design.md 4節。2026-12-11）
                    katachi = lambda ss: [(a[0], a[1]["key"] if a[0] == "hyo" and a[1] else None if a[0] == "link" else a[1:]) for a in ss]
                    if katachi(idx[k]) != katachi(segs):
                        raise SystemExit(f"止めた：資料の表の層の、同じ字の記述に、違う替え方がある：{x['source']} {x['hani']}")
                    segs = [("link", a[1] + tuple(g for g in b_[1] if g["key"] not in {h["key"] for h in a[1]})) if a[0] == "link" else a
                            for a, b_ in zip(idx[k], segs)]
                idx[k] = segs
            self._idx = idx
        return self._idx

    def get(self, url, q, H, kuzure, hyo):
        """記述の URL と引用の字（応答の字）と表組の子の行 → 印の順の情報の並び（層のファイルの無いページは None）。"""
        import kisai_hyo as kh
        t = H.zen.sub("", q).replace(kuzure, "")
        sig = []
        for k in hyo:
            head, _, rows = md_hyo(k.text.split("\n")[1:])
            sig.append(hyo_kagi(head, rows))
        shu = tuple("hyo" if m.group(1) is not None or m.group(8) is not None else "mae" if m.group(3) is not None else "link"
                    for m in H.zen.finditer(q))
        return self.idx().get((url, kh.sou_ji(t), tuple(sig), shu))


def hyo_kagi(head, rows):
    """表組の見出しと行 → 照合のかぎ（欄の字を NFKC にし、空白を除いたもの）。"""
    import kisai_hyo as kh
    return (tuple(kh.sou_ji(c) for c in head),) + tuple(tuple(kh.sou_ji(c) for c in r) for r in rows)


def sou_gamen(D):
    if not hasattr(D, "_sou_gamen"):
        D._sou_gamen = SouGamen(D)
    return D._sou_gamen


class ShihyoSou:
    """計画の指標の表の段落の記述で、資料の表の層の表を出したもの（SCHEMA.md 7.22。層のファイルのあるページ）の、画面だけで使う
    情報。応答の表組（もとの資料の URL と、欄の字）から、層の表（結合した欄と画像）を引く。"""

    def __init__(self, D):
        self.D = D
        self._idx = None

    def idx(self):
        if self._idx is None:
            import inputs
            import keys
            import kisai as ks
            import kisai_hyo as kh
            import kisai_shihyo as ksh
            inp = inputs.Inputs()
            out, _ = ks.kijutsu(inp, ks.read(), ks.bunsho_hiduke(), ks.wariate_set())
            mitei = self.D.K.bun("kisai-sou-mitei")
            idx = {}
            for x in out:
                d = ksh.dasu(inp, x) if x["hyo"] else None
                for t in (d or {}).get("hyo", []):
                    if t.get("kind") == "sou":
                        head, rows, _ = kh.midashi_hitotsu(t, mitei)
                        idx[(keys.source_url(inp, x["source"]), hyo_kagi(head, rows))] = t
            self._idx = idx
        return self._idx

    def get(self, url, k):
        head, _, rows = md_hyo(k.text.split("\n")[1:])
        t = self.idx().get((url, hyo_kagi(head, rows)))
        if t is None:
            raise SystemExit(f"止めた：指標の表の段落の記述の、資料の表の層の表を引けない：{url} {k.text[:40]}")
        return t


def shihyo_sou(D):
    if not hasattr(D, "_shihyo_sou"):
        D._shihyo_sou = ShihyoSou(D)
    return D._shihyo_sou


RE_MOTO_URL = re.compile(r"(https?://\S+#page=[0-9]+)")


def md_hyo(lines):
    """Markdown の表の行 → (見出しの並び, 右寄せの並び, 行の並び)。セルの「\\|」は「|」に戻す。"""
    def sp(l):
        return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", l.strip()[1:-1])]
    head, al, rows = sp(lines[0]), sp(lines[1]), [sp(l) for l in lines[2:]]
    if any(len(r) != len(head) for r in rows) or len(al) != len(head) or any(not re.fullmatch(r"-+:?", a) for a in al):
        raise SystemExit(f"止めた：表組の Markdown の形が違う：{lines[:2]}")
    return head, [a.endswith(":") for a in al], rows


class Kiji:
    """記述・発言の項目（応答の箇条書き）を HTML にする。会議録の行（docs/design.md の kaigiroku-toben・kaigiroku-giin の文）が
    ある項目は、質問と答弁の形（ln-turn）、ほかは引用の形（ln-q）にする。"""

    def __init__(self, D, F):
        T = D.teikei
        self.D, self.F, self.K = D, F, D.K
        self.toben = re.compile("^" + tmpl_re(T["kaigiroku-toben"]) + "(　|$)")
        self.giin = re.compile("^" + tmpl_re(T["kaigiroku-giin"]) + "(　|$)")
        self.H = HyoShirushi(D)
        self.S = sou_gamen(D)
        self.gazo = True     # 資料の表の層の画像を添えるか（質問項目のページ〔1つのファイルで読む〕では添えない）
        self.kuzure = T["moji-kuzure"]

    def kind(self, it):
        for k in it.kids:
            if self.toben.match(k.text):
                return "kotae"
            if self.giin.match(k.text):
                return "toi"
        return None

    def sub(self, k):
        """子の行1つ → HTML。"""
        t = k.text
        if t in self.F.words:
            h = self.F.mark(t)
        else:
            m = LABEL_Q.match(t)
            if m and len(t) > 30:
                h = (f'<div class="ln-q ln-qsub"><p class="ln-qlbl">{E(m.group(1))}</p>'
                     f'<blockquote>{E("「" + m.group(2) + "」").replace(chr(10), "<br>")}</blockquote></div>')
            elif is_quote(t) and len(t) > 30:
                h = f'<div class="ln-q ln-qsub"><blockquote>{E(t).replace(chr(10), "<br>")}</blockquote></div>'
            else:
                h = f"<span>{inline(t, self.F)}</span>".replace("\n", "<br>")
        if k.kids:
            h += '<div class="ln-subs">' + "".join(self.sub(x) for x in k.kids) + "</div>"
        return h

    def src(self, kids):
        """もとの資料の行（日付、リンク、目印を1行に。長い行と入れ子のある行は、その下に）。"""
        line, rest = [], []
        for k in kids:
            t = k.text
            if not k.kids and (t in self.F.words or URL.search(t) or len(t) <= 40) and not LABEL_Q.match(t):
                line.append(self.sub(k))
            else:
                rest.append(self.sub(k))
        h = f'<p class="ln-src">{"".join(line)}</p>' if line else ""
        return h + "".join(f'<div class="ln-srcx">{r}</div>' for r in rest)

    def inyo(self, q, kids):
        """記述の引用の字 → HTML。表とグラフの字の並びを替えた印（SCHEMA.md 7.13。2026-12-01）は、表の印の所で引用を区切って
        表を置き（同じ表の2回目からの印は除く）、もとの資料のページへの文を、そのページへのリンクにする。
        資料の表の層のページの記述は、SouGamen の情報で、層の表を結合した欄のある表にし、表とグラフの画像を添える。"""
        H = self.H
        hyo = [k for k in kids if H.is_hyo(k)]
        url = next((m.group(1) for k in kids for m in [RE_MOTO_URL.search(k.text)] if m), "")
        segs = self.S.get(url, q, H, self.kuzure, hyo) if url else None
        segs = list(segs) if segs is not None else None
        out, cur, deta, p = [], "", set(), 0

        def seg(shu):
            if segs is None:
                return None
            if not segs or segs[0][0] != shu:
                raise SystemExit(f"止めた：資料の表の層の情報と、応答の印の並びが合わない：{url} {shu} {segs[:1]}")
            return segs.pop(0)

        def tojiru():
            nonlocal cur
            cur = re.sub(r"^(?:<br>)+|(?:<br>)+$", "", cur)
            if cur:
                out.append(f"<blockquote>{cur}</blockquote>")
            cur = ""
        for m in H.zen.finditer(q):
            cur += E(q[p:m.start()]).replace("\n", "<br>")
            p = m.end()
            if m.group(1) is not None or m.group(8) is not None:
                dai = (m.group(2) if m.group(1) is not None else m.group(9)) or ""
                if not hyo:
                    raise SystemExit(f"止めた：表の印に当たる表の行が無い：{m.group(0)}")
                k = hyo.pop(0)
                head = k.text.split("\n")[0]
                if H.dai_of(head) != dai:
                    raise SystemExit(f"止めた：表の印と表の題が合わない：{m.group(0)} / {head}")
                deta.add(dai)
                tojiru()
                sg = seg("hyo")
                out.append(self.hyo_html(k, sg[1] if sg else None))
            elif m.group(3) is not None:
                # 同じ記述で前に出した表の、2回目からの並びの印は、表示しない
                if (m.group(4) or "") not in deta:
                    raise SystemExit(f"止めた：前に出した表が無い表の印：{m.group(0)}")
                seg("mae")
            else:
                cur += E(H.gamen.split("{link}")[0]) + a_ext(m.group(7), E(m.group(6))) + E(H.gamen.split("{link}")[1])
                sg = seg("link")
                if sg and sg[1] and self.gazo:
                    # 表組にしなかった表とグラフの画像は、もとの資料のページへの文の下（docs/design.md 4節）
                    tojiru()
                    out += [self.gazo_html(g) for g in sg[1]]
        cur += E(q[p:]).replace("\n", "<br>")
        tojiru()
        if hyo:
            raise SystemExit(f"止めた：表の印の無い表の行がある：{hyo[0].text[:40]}")
        if segs:
            raise SystemExit(f"止めた：資料の表の層の情報が、応答の印より多い：{url} {segs[:1]}")
        return "".join(out)

    def gazo_html(self, g):
        """資料の表の層の画像（gazo_jouhou の dict）→ figure（docs/design.md 4節。2026-12-01）。"""
        K = self.D.K
        self.S.tsukatta.add(g["path"])
        src = gazo_src(g["path"])
        alt = K.bun("gamen-hyo-gazo-alt", dai=g["dai"], page=g["page"]) if g["dai"] else \
            K.bun("gamen-hyo-gazo-alt-nashi", page=g["page"])
        cap = K.bun("gamen-hyo-gazo-graph") if g["shurui"] == "graph" else K.bun("gamen-hyo-gazo")
        return (f'<figure class="ln-gazo"><figcaption>{E(cap)}</figcaption><a href="{E(src)}" target="_blank" rel="noopener">'
                f'<img src="{E(src)}" loading="lazy" alt="{E(alt)}"><span class="ln-sr">{E(NEWTAB)}</span></a></figure>')

    def sou_table(self, t, head, migi):
        """資料の表の層の表 → table 要素（結合した欄は rowspan・colspan、見出しの行は thead、見出しの列は行の見出し）。"""
        import kisai_hyo as kh
        mitei = self.D.K.bun("kisai-sou-mitei")
        masu = t["masu"]
        n = len(masu[0])
        mg = max(0, min(t["mg"], len(masu)))
        span, ooi = {}, set()
        for r0, c0, nr, nc in t["ketsugo"]:
            span[(r0, c0)] = (nr, nc)
            ooi.update((r, c) for r in range(r0, r0 + nr) for c in range(c0, c0 + nc) if (r, c) != (r0, c0))

        def cell(r, c):
            if (r, c) in ooi:
                return ""
            v = mitei if (r, c) in t["mitei"] else masu[r][c]
            nr, nc = span.get((r, c), (1, 1))
            a = (f' rowspan="{nr}"' if nr > 1 else "") + (f' colspan="{nc}"' if nc > 1 else "")
            if r < mg:
                return f'<th scope="col"{a}>{E(v)}</th>'
            if c < t["mr"]:
                return f'<th scope="row"{a}>{E(v)}</th>'
            return f'<td{a}{" class=\"r\"" if migi[c] else ""}>{E(v)}</td>'
        th = "".join("<tr>" + "".join(cell(r, c) for c in range(n)) + "</tr>" for r in range(mg))
        tb = "".join("<tr>" + "".join(cell(r, c) for c in range(n)) + "</tr>" for r in range(mg, len(masu)))
        _ = kh
        return f'<table>{"<thead>" + th + "</thead>" if th else ""}<tbody>{tb}</tbody></table>'

    def hyo_html(self, k, t=None):
        """表組の行（表の題の行、Markdown の表、kisai-hyo-setsumei の子の行）→ figure（docs/design.md 4節。2026-12-01）。
        t は資料の表の層の表（SouGamen の情報）。層の表は、応答の Markdown の字が層の欄の字と同じことを確認してから、結合した欄の
        ある表にし、表の下の行（単位、注、未確定の欄の文、続きの文、読みの文）を補足で出し、画像を添える。"""
        L = k.text.split("\n")
        head, migi, rows = md_hyo(L[1:])
        if t is not None:
            import kisai_hyo as kh
            h2, r2, m2 = kh.midashi_hitotsu(t, self.D.K.bun("kisai-sou-mitei"))
            if (h2, r2, m2) != (head, rows, migi):
                raise SystemExit(f"止めた：応答の表と、資料の表の層の欄の字が合わない：{L[0]}")
            chu = "".join(f'<p class="ln-hyo-chu">{E(x.text)}</p>' for x in k.kids)
            g = self.gazo_html(gazo_of(t)) if t["gazo"] and self.gazo else ""
            return (f'<figure class="ln-hyo"><figcaption>{E(L[0])}</figcaption><div class="ln-hyo-w" tabindex="0">'
                    f'{self.sou_table(t, head, migi)}</div>{chu}{g}</figure>')
        sita = [x.text for x in k.kids]
        if sita not in ([self.D.teikei["kisai-hyo-setsumei"]], [self.D.teikei["kisai-hyo-ichibu"], self.D.teikei["kisai-hyo-setsumei"]]):
            raise SystemExit(f"止めた：表の下の行の形が違う：{L[0]}")

        def td(v, j):
            c = ' class="r"' if migi[j] else ""
            return f"<th scope=\"row\">{E(v)}</th>" if j == 0 else f"<td{c}>{E(v)}</td>"
        th = "".join(f'<th scope="col"{" class=\"r\"" if migi[j] else ""}>{E(h)}</th>' for j, h in enumerate(head))
        tb = "".join("<tr>" + "".join(td(v, j) for j, v in enumerate(r)) + "</tr>" for r in rows)
        return (f'<figure class="ln-hyo"><figcaption>{E(L[0])}</figcaption><div class="ln-hyo-w" tabindex="0">'
                f'<table><thead><tr>{th}</tr></thead><tbody>{tb}</tbody></table></div>'
                + "".join(f'<p class="ln-hyo-chu">{E(x)}</p>' for x in sita) + '</figure>')

    def is_shihyo(self, k):
        """記述の子の行が、計画の指標の表組（題の行が無く、Markdown の表の見出しの行から始まる。SCHEMA.md 7.22）か。"""
        return k.text.startswith("|") and "\n|" in k.text

    def shihyo_kiji(self, q, kids, tabs):
        """計画の指標の表の段落の記述（SCHEMA.md 7.22、docs/design.md 4節の「計画の指標の表の段落」。2026-12-14）：引用（行ごとに
        改行。ページを示す文は引用の終わり）、表の形の表組、指標の表組の順。指標の表組の下に、確認の記録の文と表のもとの資料の場所、
        その下に gamen-shihyo-chui の開け閉め（説明の文の2文目から）。引用に残す行が無く、ページを示す文も無い記述は、引用の枠を出さない。"""
        rest = [k for k in kids if k not in tabs]
        url = next((m.group(1) for k in rest for m in [RE_MOTO_URL.search(k.text)] if m), "")
        out = self.inyo(q, rest)
        for k in tabs:
            if self.is_shihyo(k):
                out += self.shihyo_hyo(k)
            else:
                t = shihyo_sou(self.D).get(url, k) if [x.text for x in k.kids][-1:] != [self.D.teikei["kisai-hyo-setsumei"]] else None
                out += self.hyo_html(k, t)
        return f'<div class="ln-q">{out}{self.src(rest)}</div>'

    def shihyo_hyo(self, k):
        """指標の表組の行（Markdown の表と、下の文の子の行）→ figure と、gamen-shihyo-chui の開け閉め。"""
        head, migi, rows = md_hyo(k.text.split("\n"))
        sita = [x.text for x in k.kids]
        if sita and sita[-1] != self.F.shihyo_ato:
            raise SystemExit(f"止めた：指標の表組の下の行の形が違う：{sita[-1][:40]}")

        def td(v, j):
            return f'<th scope="row">{E(v)}</th>' if j == 0 else f'<td{" class=\"r\"" if migi[j] else ""}>{E(v)}</td>'
        th = "".join(f'<th scope="col"{" class=\"r\"" if migi[j] else ""}>{E(h)}</th>' for j, h in enumerate(head))
        tb = "".join("<tr>" + "".join(td(v, j) for j, v in enumerate(r)) + "</tr>" for r in rows)
        chu = "".join(f'<p class="ln-hyo-chu">{inline(x, self.F)}</p>' for x in sita[:-1])
        h = (f'<figure class="ln-hyo ln-shihyo-hyo"><div class="ln-hyo-w" tabindex="0"><table><thead><tr>{th}</tr></thead>'
             f'<tbody>{tb}</tbody></table></div>{chu}</figure>')
        if sita:
            h += (f'<details class="ln-more ln-shihyo"><summary>{E(self.K.bun("gamen-shihyo-chui"))}</summary>'
                  f'<p class="ln-imei">{E(sita[-1])}</p></details>')
        return h

    def html(self, it):
        t = it.text
        kd = self.kind(it)
        if kd:
            spk = [k for k in it.kids if self.toben.match(k.text) or self.giin.match(k.text)][0]
            others = [k for k in it.kids if k is not spk]
            role = self.K.bun("gamen-role-kotae") if kd == "kotae" else self.K.bun("gamen-role-toi")
            q = E(t[1:-1] if is_quote(t) else t).replace("\n", "<br>")
            return (f'<div class="ln-turn {kd}"><p class="spk"><span class="role">{E(role)}</span>'
                    f'<span class="namae">{E(spk.text)}</span></p><blockquote>{q}</blockquote>{self.src(others)}</div>')
        if is_quote(t):
            tabs = [k for k in it.kids if self.is_shihyo(k) or self.H.is_hyo(k)]
            if tabs and not self.H.kumi.search(t):
                return self.shihyo_kiji(t[1:-1], it.kids, tabs)
            return f'<div class="ln-q">{self.inyo(t[1:-1], it.kids)}{self.src([k for k in it.kids if not self.H.is_hyo(k)])}</div>'
        return f'<div class="ln-item"><p class="ln-imei">{inline(t, self.F)}</p>{self.src(it.kids)}</div>'


def items_html(items, KJ, show, rest_word):
    """記述の並び。頭の show 件を出し、残りを開け閉めにする。"""
    out = "".join(KJ.html(i) for i in items[:show])
    if len(items) > show:
        out += (f'<details class="ln-more"><summary>{E(rest_word(len(items) - show))}</summary>'
                + "".join(KJ.html(i) for i in items[show:]) + "</details>")
    return out



# ---- 予算の事業（docs/design.md 4節の issue の13。2026-11-30 の依頼者の決定） ----

def ronten_kotoba(D, iid):
    """論点の名前と別名（事項の表の name と betsumei）。"""
    r = D.jiko_row(iid)
    return [r["name"]] + [b for b in r["betsumei"].split(";") if b]


class Yosan:
    """予算の事業の項目（応答の箇条書き）を、欄ごとの HTML にする。欄は、docs/design.md の定型文の形で見分ける。
    知らない形の行があれば止まる（黙って落とさない）。"""

    KIHON = ("yosan-nendo-fuhyo", "yosan-nendo-kai", "yosan-nendo-jisshi", "yosan-gaku", "yosan-gaku-ran",
             "yosan-gaku-yosangaku", "yosan-gaku-nashi", "yosan-kan")
    GAKU = ("yosan-gaku", "yosan-gaku-ran", "yosan-gaku-yosangaku")

    def __init__(self, D, F, iid):
        T = D.teikei
        self.D, self.F, self.T = D, F, T
        r = lambda k: re.compile("^" + tmpl_re(T[k]) + "$")  # noqa: E731
        self.kubun = r("yosan-kubun")
        self.kihon = [r(k) for k in self.KIHON]
        self.gaku = [r(k) for k in self.GAKU]
        self.tantou = r("yosan-tantou")
        self.gaiyo = [r("yosan-gaiyo-fuhyo"), r("yosan-gaiyo-jisshi")]
        self.moto = D.taio["資料の一覧の表 namae と、shiryo のページ"] + "："
        self.words = ronten_kotoba(D, iid)

    @staticmethod
    def dtdd(t, gaku=False):
        if "：" not in t:
            return f'<dt></dt><dd>{E(t)}</dd>'
        a, b = t.split("：", 1)
        v = f'<span class="gaku">{E(b)}</span>' if gaku else E(b)
        return f"<dt>{E(a)}</dt><dd>{v}</dd>"

    def html(self, it):
        T = self.T
        kubun, rows, chu, gaiyo, uchi, sue = [], [], [], "", None, []
        for c in it.kids:
            t = c.text
            m = self.kubun.match(t)
            if m:
                kubun = m.group(1).split("・")
            elif any(x.match(t) for x in self.kihon):
                rows.append(self.dtdd(t, any(x.match(t) for x in self.gaku)))
            elif t in (T["yosan-kakunin-nashi"], T["yosan-shogo-nashi"]):
                chu.append(t)
            elif self.tantou.match(t):
                rows.append(self.dtdd(t))
            elif any(x.match(t) for x in self.gaiyo) or is_quote(t):
                gaiyo = t
            elif t == T["yosan-uchiwake"]:
                uchi = c.kids
            elif t in self.F.words or t.startswith(self.moto):
                sue.append(t)
            else:
                raise SystemExit(f"止めた：mcp-midashi-issue-yosan の節の、知らない形の行：{it.text} / {t}")
            if c.kids and t != T["yosan-uchiwake"]:
                raise SystemExit(f"止めた：mcp-midashi-issue-yosan の節の、yosan-uchiwake のほかの行に入れ子がある：{t}")
        h = [f'<h3><span class="namae">{E(it.text)}</span></h3>'
             + (f'<p class="ln-hosoku">{"　".join(E(k) for k in kubun)}</p>' if kubun else "")]
        if rows:
            h.append(f'<dl>{"".join(rows)}</dl>')
        h += [f'<p class="ln-ychu">{E(t)}</p>' for t in chu if t == T["yosan-kakunin-nashi"]]
        if gaiyo:
            # 事業の概要の「」の中は、もとの資料の字（引用）
            m = LABEL_Q.match(gaiyo)
            g = (E(m.group(1) + "：") + f'<span class="inyo">{E("「" + m.group(2) + "」")}</span>' if m
                 else f'<span class="inyo">{E(gaiyo)}</span>' if is_quote(gaiyo) else E(gaiyo))
            h.append(f'<p class="gai">{g}</p>')
        if uchi:
            gyo = []
            for k in uchi:
                gyo.append((k.text, False))
                for kk in k.kids:
                    if kk.kids:
                        raise SystemExit(f"止めた：内訳の行の入れ子が深い：{kk.text}")
                    gyo.append((kk.text, True))
            texts = [t for t, _ in gyo]
            dan = bn.uchiwake_dan(texts)
            if [d == "sageru" for d in dan] != [n for _, n in gyo]:
                raise SystemExit(f"止めた：内訳の入れ子と、字下げの決まりが合わない：{it.text}")
            iro = ys.iro_of(dict(setsumei=[("details", t) for t in texts]), self.words)
            h.append(self.uchiwake(dan, texts, iro))
        h += [f'<p class="ln-ychu">{E(t)}</p>' for t in chu if t == T["yosan-shogo-nashi"]]
        h.append('<p class="ln-src">' + "".join(f"<span>{inline(t, self.F)}</span>" for t in sue) + "</p>")
        return '<div class="ln-y">' + "".join(h) + "</div>"

    def uchiwake(self, dan, texts, iro):
        K = self.D.K

        def ul(idx, cls):
            li = []
            for i in idx:
                c = " ".join(([f"u-{dan[i]}"] if dan[i] else []) + (["iro"] if i in iro else []))
                t = f'<span class="inyo">{E(texts[i])}</span>'   # 内訳の行は、もとの資料の字（引用）
                li.append(f'<li class="{c}">{t}</li>' if c else f"<li>{t}</li>")
            return f'<ul class="{cls}">' + "".join(li) + "</ul>"
        zen = ul(range(len(texts)), "ln-uchi")
        if bn.tatamu(dan):
            # 初めは、小見出しと見出しの行と、色のある行（字下げのまま）だけを出す（2026-11-30 の依頼者の決定）
            mi = ul([i for i, d in enumerate(dan) if d in ("ko", "midashi") or i in iro], "ln-uchi mi")
            zen = (f'<details class="ln-uchiz"><summary>{E(K.bun("yosan-uchiwake-zenbu", n=len(texts)))}</summary>{zen}</details>'
                   + mi)
        s = f'<p class="ln-ymidashi">{E(K.bun("yosan-uchiwake"))}</p>' + zen
        if iro:
            s += f'<p class="ln-yiro">{E(K.bun("yosan-iro"))}</p>'
        return f'<div class="ln-yuchi">{s}</div>'


def yosan_items_html(items, Y, show, rest_word):
    """予算の事業の並び。頭の show 件を出し、残りを開け閉めにする（items_html と同じ形）。"""
    out = "".join(Y.html(i) for i in items[:show])
    if len(items) > show:
        out += (f'<details class="ln-more"><summary>{E(rest_word(len(items) - show))}</summary>'
                + "".join(Y.html(i) for i in items[show:]) + "</details>")
    return out


def p_html(ps, F, cls="ln-lead"):
    c = f' class="{cls}"' if cls else ""
    return "".join(f'<p{c}>{inline(p, F)}</p>' for p in ps if p)


# ---- 総合計画の分野の中の位置（パンくず）。置き先は gamen_sagasu.py の keisan の basho（論点を探すと同じ計算） ----

SAGASU = "sagasu.html"


def _q(**o):
    from urllib.parse import quote
    s = "&".join(f"{k}={quote(v, safe='')}" for k, v in o.items() if v)
    return SAGASU + ("#" + s if s else "")


def crumb_items(pl, K):
    """置き先1つを、論点を探す（sagasu.html）の絞り込みの状態へのリンクの並びにする。[(href, HTML, 柱の番号か None)]"""
    it = [(None, "", None),
          (_q(h=str(pl["hi"])), f'<span class="no">{E(pl["h"])}</span><span class="namae">{E(pl["hn"])}</span>', pl["hi"]),
          (None, f'<span class="namae">{E(pl["s"])}</span>', None),  # 政策（論点を探すに、政策で絞り込む状態は無いので、リンクにしない）
          (_q(b=pl["b"]), f'<span class="no">{E(pl["b"])}</span><span class="namae">{E(pl["bn"])}</span>', pl["hi"]),
          (_q(b=pl["b"], k=pl["k"]), f'<span class="namae">{E(pl["kn"])}</span>', None)]
    if pl["g"]:
        it.append((_q(b=pl["b"], k=pl["k"], g=pl["k"] + "." + pl["g"]), f'<span class="namae">{E(pl["gn"])}</span>', None))
    return it


SONOTA = ("x", "t", "h")  # 基本施策を特定していない論点の節の記号（論点を探すでは「そのほか」にまとめる。docs/design.md 4節）


def kihon_code(k):
    """論点を探すの URL の k の値（基本施策の番号。基本施策を特定していない論点の節は x にまとめる）。"""
    return "x" if k in SONOTA else k


KEI_G = "@"  # 分野の表示の計画の見出しを開く # の g の値の頭（g=<基本施策>.@<計画の名前>。論点を探すの型と、論点のページの左のメニューが使う）


def kei_g(keikaku):
    """計画の見出しの、# の g の値の「.」のあと（docs/design.md 4節の「基本施策の中の順」）。"""
    return KEI_G + keikaku


def kihon_narabi(fields, pg, kei):
    """分野の表示の、基本施策ごとの表示の並び（docs/design.md 4節の「基本施策の中の順」。2026-12-03。tools/gamen_sagasu.html の
    分野の表示を作る所と同じ決まり。論点のページの左のメニューと、tools/gamen_kensa.py・tools/gamen_browser.py の検査が使う）。
    fields は [dict(no=分野, sec=[[節の記号, 名前, [[グループの ID か None, [[論点, 読み], …]], …]], …], j={節の記号: 基本施策そのものの
    論点の並び（事項の表の順）})]、pg(論点) はページがあるか、kei(論点) は計画の章立ての計画の名前か None。基本施策を特定していない節（x・t・h）は x にまとめる。
    → {(分野, 節の記号): dict(ids=[論点], bloc=[(種類, 名前, [論点])])}。種類は j＝基本施策そのもの（名前は空）、k＝計画（名前は
    計画の名前）、g＝グループ（名前はグループの ID）、s＝そのほか（名前は空）。"""
    out = {}
    for b in fields:
        j = b.get("j") or {}
        for code0, _, segs in b["sec"]:
            code = kihon_code(code0)
            x = out.setdefault((b["no"], code), dict(ids=[], jishin=[], groups={}, jjun=[]))
            x["jjun"] += [i for i in (j.get(code0) or []) if i not in x["jjun"]]
            for mk, xs in segs:
                g = x["groups"].setdefault(mk or "-", [])
                for i, *_y in xs:
                    if not pg(i):
                        continue
                    if not mk and (i in (j.get(code0) or []) or i in x["jishin"]):
                        if i not in x["jishin"]:
                            x["jishin"].append(i)
                    elif i not in g:
                        g.append(i)
                    if i not in x["ids"]:
                        x["ids"].append(i)
    for k, x in out.items():
        rest = x["groups"].pop("-", [])
        ks = {}
        nokori = []
        for i in rest:
            n = kei(i)
            if n:
                ks.setdefault(n, []).append(i)
            else:
                nokori.append(i)
        jishin = [i for i in x["jjun"] if i in x["jishin"]]   # 事項の表の順（データの j の並び）
        bloc = [("j", "", jishin)] if jishin else []
        bloc += [("k", n, v) for n, v in sorted(ks.items(), key=lambda t: (-len(t[1]), t[0]))]
        bloc += [("g", mk, v) for mk, v in x["groups"].items() if v]
        bloc += [("s", "", nokori)] if nokori else []
        out[k] = dict(ids=x["ids"], bloc=bloc)
    return out


def bloc_g(bloc):
    """並びの見出し1つ → # の g の値の「.」のあと（グループは ID、計画は kei_g、そのほかは「-」。基本施策そのものは None）。"""
    t, n, _ = bloc
    return {"j": None, "k": kei_g(n) if t == "k" else None, "g": n, "s": "-"}[t]


def kihon_mei(pl, K):
    """基本施策の所の字。基本施策を特定していない論点の節は sagasu-sonota-bunya（docs/design.md 4節）。"""
    return K.bun("sagasu-sonota-bunya") if pl["k"] in SONOTA else pl["kn"]


def bunya_lis(pl, K, F):
    """分類1つの、分野と基本施策の li（論点を探すの分野の表示のその場所へのリンク）。2回のうち1回の判断には印を添える。"""
    b = (f'<li><a class="pm p{pl["hi"]}" href="{E(_q(b=pl["b"]))}"><span class="no">{E(pl["b"])}</span>'
         f'<span class="namae">{E(pl["bn"])}</span></a></li>')
    k = f'<li><a href="{E(_q(b=pl["b"], k=kihon_code(pl["k"])))}"><span class="namae">{E(kihon_mei(pl, K))}</span></a></li>'
    m = f"<li>{F.mark(F.ichi_ikkai)}</li>" if pl["y"] == 2 else ""
    return b + k + m


def crumb_html(bas, iid, K, F):
    """論点のページのパンくず（docs/design.md 4節の論点のページの1）：論点ノート（入口）、主な分野、基本施策。
    ほかの分野での分類は、関連する論点の領域に置く（hoka_bunrui_html）。"""
    ps = bas[iid]["p"] if iid in bas else []
    top = f'<li><a href="index.html">{E(K.bun("gamen-app"))}</a></li>'
    return (f'<nav class="ln-crumb" aria-label="{E(K.bun("gamen-crumb-aria"))}"><ol>{top}'
            + (bunya_lis(ps[0], K, F) if ps else "") + "</ol></nav>")


def hoka_bunrui_html(bas, iid, K, F):
    """2つめからの分類（分野と基本施策）。無ければ空。"""
    ps = bas[iid]["p"] if iid in bas else []
    if len(ps) < 2:
        return ""
    return "".join(f'<div class="ln-crumb ln-hokab"><ol>{bunya_lis(p, K, F)}</ol></div>' for p in ps[1:])


def mini_crumb(bas, iid, K, F):
    """質問項目のページの論点の見出しに添える置き先（リンクにしない。押すと折りたたみが開くため）。"""
    out = []
    for pl in (bas[iid]["p"] if iid in bas else []):
        lis = "".join(f'<li><span{(" class=\"pm p%d\"" % hi) if hi else ""}>{t}</span></li>'
                      for _, t, hi in crumb_items(pl, K)[3:])
        if pl["y"] == 2:
            lis += f"<li>{F.mark(F.ichi_ikkai)}</li>"
        out.append(f'<ol class="ln-mcrumb" aria-label="{E(K.bun("gamen-taikei"))}">{lis}</ol>')
    return "".join(out)


def bunya_ichiran(K, kk, per):
    """総合計画の分野の一覧（入口と、論点を探すの初めの表示で同じ形。docs/design.md 4節）：h2「総合計画の分野」の下に、
    政策の柱ごとの h3 と分野のリンク（論点を探すの、その分野の表示へ）。per は分野ごとの論点の数（ページのある論点）。"""
    hashira = []
    for hi, h in enumerate(kk["hashira"], 1):
        bl = "".join(f'<li><a class="pm p{hi}" href="{E(_q(b=x["no"]))}"><span class="namae">{E(x["no"])} {E(x["name"])}</span>'
                     f'<span class="ln-hosoku">{E(K.bun("gamen-kazu", n=per.get(x["no"], 0)))}</span></a></li>'
                     for x in h["bunya"])
        hashira.append(f'<div class="ln-ihashira p{hi}"><h3><span class="no">{E(str(h["no"]))}</span>'
                       f'<span class="namae">{E(h["name"])}</span></h3><ul class="ln-ibunya">{bl}</ul></div>')
    # 見出しの行の右の端に、トップページの印刷のリンク（docs/design.md 4節の「トップページの印刷」。2026-12-04）
    return (f'<section class="ln-sec" id="s-bunya" aria-labelledby="s-bunya-h"><div class="ln-ibh"><h2 id="s-bunya-h">{E(K.bun("gamen-i-bunya"))}</h2>'
            f'{top_btn(K)}</div><div class="ln-secb"><p class="ln-lead">{E(K.bun("gamen-i-bunya-setsumei"))}</p>' + "".join(hashira) + "</div></section>")


def top_btn(K):
    """トップページの印刷のリンク（gamen-insatsu-btn。窓は出さない。スクリプトが動くときだけ出すので、初めは hidden）。"""
    return f'<button type="button" class="ln-plink" id="ln-itopbtn" hidden>{E(K.bun("gamen-insatsu-btn"))}</button>'


def top_hako_css(K):
    """トップページの印刷の用紙と余白（PAPER。名前付きのページ ln-ip）と、各ページの上の欄（左に gamen-app、右に gamen-insatsu-ue-hi。
    1枚なので下の欄は置かない）。スクリプトが動かないときも出るように、ページの head の style に書く。"""
    P = PAPER

    def q(s):
        return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'
    fs = ";font-family:var(--ln-font);font-size:var(--ln-pfs-sub);color:var(--ln-muted)"
    return (f"<style>@media print{{@page ln-ip{{size:A4 portrait;margin:{P['ue']}mm {P['hidari']}mm;"
            f"@top-left{{content:{q(K.bun('gamen-app'))}{fs}}}@top-right{{content:{q(K.bun('gamen-insatsu-ue-hi', hi=han()['hi']))}{fs}}}}}}}</style>")


# ---- ページの枠（検索エンジンの設定、基本の部品の CSS、論点ノートの中の移動の帯、フッター） ----

ATAI_RE = re.compile(r"^\| (--ln-[a-z0-9-]+) \| (.+?) \| [^|]*\|$")


def atai():
    """docs/design.md 5節の「論点ノートの画面の値」の表 → [(変数, 値)]。表が無い、同じ変数が2行、は止める。"""
    with open(DESIGN_MD, encoding="utf-8") as f:
        L = f.read().split("\n")
    s = next((k for k, x in enumerate(L) if x.startswith("## 5.")), None)
    if s is None:
        raise SystemExit("止めた：docs/design.md に5節が無い")
    e = next((k for k in range(s + 1, len(L)) if L[k].startswith("## ")), len(L))
    out, seen = [], set()
    for x in L[s:e]:
        m = ATAI_RE.match(x)
        if m:
            if m.group(1) in seen:
                raise SystemExit(f"止めた：docs/design.md 5節の値の表に、同じ変数が2行：{m.group(1)}")
            seen.add(m.group(1))
            out.append((m.group(1), m.group(2)))
    if not out:
        raise SystemExit("止めた：docs/design.md 5節に、画面の値の表（--ln- の行）が無い")
    return out


def tsukau_hensu(text):
    """CSS の字の中で使っている変数（var(--ln-…)）。"""
    return set(re.findall(r"var\((--ln-[a-z0-9-]+)\)", text))


def hensu_mondai():
    """tools/gamen_kihon.css、tools/gamen.css、tools/gamen_sagasu.html が、5節の値の表に無い変数を使っていないか。→ 問題の並び"""
    have = {k for k, _ in atai()}
    out = []
    for p in (KIHON_PATH, CSS_PATH, SAGASU_TPL):
        with open(p, encoding="utf-8") as f:
            for v in sorted(tsukau_hensu(f.read()) - have):
                out.append(f"{os.path.basename(p)}：{v} が docs/design.md 5節の値の表に無い")
    return out


def kihon_css():
    """基本の部品の CSS（5節の値の :root と、tools/gamen_kihon.css）。各ページの中に写す。"""
    pr = hensu_mondai()
    if pr:
        raise SystemExit("止めた：\n" + "\n".join(pr))
    with open(KIHON_PATH, encoding="utf-8") as f:
        kihon = f.read()
    root = ":root{" + ";".join(f"{k}:{v}" for k, v in atai()) + "}"
    return f"<style>\n{root}\n{kihon}</style>"


ABOUT = "about.html"  # 使い方のページ（後半が論点ノートについて。docs/design.md 4節。2026-12-01、2026-12-02 に使い方のページにした）
ABOUT_ATO = "s-note"  # 使い方のページの後半「論点ノートについて」の領域の id（後半を指すリンクの行き先）


# ---- 論点ノートの版（作ったときのコミット、作った日、入力の版。docs/design.md 4節の「論点ノートについて」） ----

_HAN = {}


def han():
    """→ dict(commit, henko, hi, lock)。commit は環境変数 HINO_CONTEXT_COMMIT（tools/kokai.py が渡す）か、git の HEAD。
    henko は、git の作業ツリーにコミットしていない変更（build/ を除く）があるか。hi は日本時間の今日の日付。
    コミットが分からないときは止める。"""
    if _HAN:
        return _HAN
    import datetime
    import subprocess
    import inputs
    from zoneinfo import ZoneInfo
    commit, henko = os.environ.get("HINO_CONTEXT_COMMIT", ""), False
    if not commit:
        r = subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD"], capture_output=True, text=True)
        if r.returncode:
            raise SystemExit("止めた：このリポジトリのコミットが分からない（git の作業ツリーでなければ、環境変数 "
                             "HINO_CONTEXT_COMMIT に40桁のコミットを入れる）")
        commit = r.stdout.strip()
        st = subprocess.run(["git", "-C", REPO, "status", "--porcelain"], capture_output=True, text=True)
        if st.returncode:
            raise SystemExit("止めた：git status が失敗した")
        henko = any(not l[3:].startswith("build/") for l in st.stdout.splitlines() if l.strip())
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise SystemExit(f"止めた：このリポジトリのコミットが40桁の16進数でない（{commit!r}）")
    d = datetime.datetime.now(ZoneInfo("Asia/Tokyo")).date()
    lock = inputs.load_lock()
    _HAN.update(commit=commit, henko=henko, hi=f"{d.year}年{d.month}月{d.day}日",
                lock=[(r, lock[r]["sha"]) for r in inputs.GAMEN_REPOS])
    return _HAN


def github_base(K):
    """リポジトリの URL（gamen-foot-url）と、その持ち主の URL（入力のリポジトリへのリンクに使う）。"""
    url = K.bun("gamen-foot-url").rstrip("/")
    return url, url.rsplit("/", 1)[0]


def hikoshiki(K):
    """トップページの題の下の断りの1行（gamen-hikoshiki だけ。docs/design.md 4節の「共通の枠」の右の本文）。ほかのページには
    置かない（非公式であることは、どのページもフッターと title で示す。2026-12-02）。"""
    return f'<p class="ln-notice">{E(K.bun("gamen-hikoshiki"))}</p>'


def hikoshiki_ronten(K):
    """論点のページの題の下の1行（gamen-hikoshiki-ronten。docs/design.md 4節の論点のページの4）。非公式の表示は、title とフッター。"""
    return f'<p class="ln-notice">{E(K.bun("gamen-hikoshiki-ronten"))}</p>'



def footer(K):
    """フッター（docs/design.md 4節の「フッター」）：非公式であることと作成者、「使い方」と「論点ノートについて」（使い方のページの
    後半）と日野町データポータルへのリンク、作った日と版（hino-context のコミット）。"""
    H = han()
    url, _ = github_base(K)
    h = K.bun("gamen-foot-han", hi=H["hi"], commit="\0").split("\0")
    c = a_ext(f"{url}/commit/{H['commit']}", E(H["commit"][:12]))
    henko = E(K.bun("gamen-ab-han-henko")) if H["henko"] else ""
    li = (f'<li><a href="{ABOUT}">{E(K.bun("gamen-nav-tsukai"))}</a></li>'
          f'<li><a href="{ABOUT}#{ABOUT_ATO}">{E(K.bun("gamen-nav-about"))}</a></li>'
          f'<li>{a_ext(K.bun("gamen-foot-portal-url"), E(K.bun("gamen-foot-portal")))}</li>')
    return (f'<footer class="ln-foot"><div class="ln-wrap"><p>{E(K.bun("gamen-foot-sakusei"))}</p>'
            f'<ul>{li}</ul><p>{E(h[0])}{c}{E(h[1])}{henko}</p></div></footer>')


# 虫めがね（上の帯の検索のボタン。SVG の中に文字を置かない。docs/design.md 4節の「共通の枠」）
MUSHI = ('<svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true" focusable="false">'
         '<circle cx="8.5" cy="8.5" r="5.5" fill="none" stroke="currentColor" stroke-width="2"/>'
         '<path d="M12.6 12.6 17.5 17.5" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg>')


def rei(K):
    """検索の例（docs/design.md 4節のトップページと検索のページの初めの表示）の [(表示の字, 検索する字)]。
    sagasu-rei-4 は論点の ID の例で、表示の字と検索する字が違う（2026-12-03 の依頼者の決定）。"""
    r1, r2, r3 = K.bun("sagasu-rei-1"), K.bun("sagasu-rei-2"), K.bun("sagasu-rei-3")
    return [(r1, r1), (r2, r2), (r3, r3), (K.bun("sagasu-rei-4"), K.bun("sagasu-rei-4-q"))]


def rei_buttons(K):
    """検索のページの中の例のボタン（押すとページを移らずに検索する。検索する字は data-q）。"""
    return "".join(f'<button type="button" class="ln-lbtn" data-q="{E(q)}">{E(t)}</button>' for t, q in rei(K))


def kensaku_form(K, id_, q="", form_id=""):
    """検索の欄（docs/design.md 4節の「上の帯と検索の欄」）：欄（欄の中の薄い字と、見えない形の label）と「検索」のボタン
    （虫めがねの絵と字）。sagasu.html?q=… に移る。"""
    lbl = E(K.bun("sagasu-q-label"))
    fi = f' id="{form_id}"' if form_id else ""
    return (f'<form class="ln-kform"{fi} role="search" action="{SAGASU}" method="get">'
            f'<label class="ln-sr" for="{id_}">{lbl}</label>'
            f'<input id="{id_}" name="q" type="search" autocomplete="off" placeholder="{lbl}" value="{E(q)}">'
            f'<button class="ln-kgo" type="submit">{MUSHI}<span>{E(K.bun("sagasu-go"))}</span></button></form>')


def bar(K, current="", kensaku=True):
    """上の帯（docs/design.md 4節の「上の帯と検索の欄」）：「論点ノート」（トップページへ）、右に「検索」のボタンと「使い方」。
    kensaku が偽のページ（トップページ）は、検索のボタンを置かない。ボタンは検索のページへのリンクで、スクリプトが動くときは、
    帯のすぐ下に検索の欄（ln-bpanel）を開く。"""
    app = E(K.bun("gamen-app"))
    about = E(K.bun("gamen-nav-tsukai"))
    about_h = (f'<span class="ln-babout" aria-current="page">{about}</span>' if current == ABOUT
               else f'<a class="ln-babout" href="{ABOUT}">{about}</a>')
    btn = panel = ""
    if kensaku:
        btn = (f'<a class="ln-bbtn" href="{SAGASU}" aria-controls="ln-bpanel" aria-expanded="false">{MUSHI}'
               f'<span>{E(K.bun("sagasu-go"))}</span></a>')
        panel = f'<div class="ln-bpanel" id="ln-bpanel" hidden><div class="ln-bpanelin">{kensaku_form(K, "bq", form_id="ln-bform")}</div></div>'
    return (f'<header class="ln-bar" id="bar"><div class="ln-barin"><a class="ln-app" href="index.html">{app}</a>'
            f'<div class="ln-bmigi">{btn}{about_h}</div></div>{panel}</header>')


def side(K, blocks, midashi, ima):
    """左のメニュー（docs/design.md 4節の「共通の枠」）。blocks は [(見出しの字, 中身の HTML)]。幅の狭いときは、
    題の下のたたんだ欄（details）になり、見出しは gamen-side-sum の形（midashi：ima）。ima はスクリプトが、いまの項目に替える。"""
    a, z = K.bun("gamen-side-sum", midashi=midashi, ima="\0").split("\0")
    inner = "".join(f'<div class="ln-sideb"><p class="ln-sideh">{E(h)}</p>{c}</div>' for h, c in blocks)
    return (f'<details class="ln-side" open data-keep="1"><summary>{E(a)}<span class="ln-side-ima">{E(ima)}</span>{E(z)}</summary>'
            f'<nav aria-label="{E(K.bun("gamen-mokuji-aria"))}">{inner}</nav></details>')


ZEN_DIR = "zen"     # 「掲載している部分をすべて表示」の中身のファイルを置くフォルダ（build/gamen/ の下）
JS_NAME = "gamen.js"  # 論点のページと目次が読むスクリプト（中身は SCRIPT）

# SCRIPT の終わりの部分は、details[data-zen] を初めて開いたときに、中身を ZEN_DIR/ronten-<ID>.js から読む（zen_js の形）

# 上の帯と左のメニューの動き（docs/design.md 4節の「共通の枠」）。論点を探す（tools/gamen_sagasu.html）にも同じものを入れる。
# 幅の狭いときの虫めがねで検索の欄を開く。左のメニューは、幅 900px 以上で開き、狭いときはたたむ。左のメニューの
# data-spy のリンクのうち、画面の位置に当たるものに aria-current を付け、たたんだ欄の見出しの字（ln-side-ima）に写す
WAKU_SCRIPT = """
(function(){
 var bb=document.querySelector('.ln-bbtn'),bp=document.getElementById('ln-bpanel');
 function bset(o){if(!bp)return;bp.hidden=!o;bb.setAttribute('aria-expanded',o?'true':'false');if(o){var i=bp.querySelector('input');if(i)i.focus();}}
 if(bb&&bp){bb.setAttribute('role','button');bb.addEventListener('click',function(e){e.preventDefault();bset(bp.hidden);});
  document.addEventListener('keydown',function(e){if(e.key==='Escape'&&!bp.hidden){bset(false);bb.focus();}});}
 var sd=document.querySelector('details.ln-side');if(!sd)return;
 var mq=window.matchMedia('(min-width:900px)');var set=function(){sd.open=mq.matches;};set();
 if(mq.addEventListener)mq.addEventListener('change',set);
 sd.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a');if(a&&!mq.matches&&(a.getAttribute('href')||'').charAt(0)==='#')sd.open=false;});
 var ls=[].slice.call(sd.querySelectorAll('a[data-spy]'));if(!ls.length)return;
 var ima=sd.querySelector('.ln-side-ima'),tick=false;
 function upd(){tick=false;var a=ls[0];ls.forEach(function(l){var t=document.getElementById(l.getAttribute('href').slice(1));if(t&&t.getBoundingClientRect().top<=140)a=l;});
  ls.forEach(function(l){if(l===a)l.setAttribute('aria-current','location');else l.removeAttribute('aria-current');});if(ima)ima.textContent=a.textContent;}
 window.addEventListener('scroll',function(){if(!tick){tick=true;requestAnimationFrame(upd);}},{passive:true});upd();
})();
"""

# 論点のページの印刷（docs/design.md 4節の「論点のページの印刷」。2026-12-03）。用紙と余白は PAPER（gamen.css の @page と同じ値。
# tools/test_gamen.py が照合する）。欄（#ln-insp）の無いページでは何もしない。印刷する領域の選択、開け閉めを開くこと（LN_PR）、
# 表ごとの幅の調整（そのまま、(a) 欄の余白を詰めて字を下げる、(b) A4 の横のページ、(c) はみ出しを許す）を、「印刷する」を押したときと
# beforeprint で行い（junbi）、afterprint で戻す（modosu）。確認では window.print を呼ばずに window.LN_INSATSU.junbi を呼ぶ
PAPER = dict(tate=210, yoko=297, ue=16, hidari=15)  # A4 の幅と高さ（mm）、上下の余白と左右の余白（mm）


def ichizuke_gyo(K):
    """印刷の終わりの位置づけの行（gamen-insatsu-ichizuke。括弧つきの形のまま。2026-12-13 の依頼者の決定）→ (項目の字, 内容の HTML)。"""
    a, _, z = K.bun("gamen-insatsu-ichizuke").partition("｜")
    return (a, E(z))


def insatsu_owari(K, rows, hi=True):
    """印刷の終わりの「この印刷について」（docs/design.md 4節の「論点のページの印刷」の「印刷の終わり」。3つの印刷で同じ部品。
    2026-12-13）：見出し gamen-insatsu-owari と「項目｜内容」の行。rows（そのページに固有の行）のあとに、作成日と位置づけを足す。
    hi が偽のとき（トップページ。1枚で、上の欄に作成日があるため）は、作成日の行を置かない。印刷だけの欄（ln-pr）。"""
    a, _, z = K.bun("gamen-insatsu-hi", hi=han()["hi"]).partition("｜")
    rows = list(rows) + ([(a, E(z))] if hi else []) + [ichizuke_gyo(K)]
    return f'<div class="ln-pr ln-prowari"><p class="ln-prowari-h">{E(K.bun("gamen-insatsu-owari"))}</p>{dl(rows)}</div>'


def insatsu_btn(K):
    """「印刷・PDF に保存」のリンクの形のボタン（gamen-insatsu-btn。スクリプトが動くときだけ出すので、初めは hidden）。
    論点のページと分野の表示で同じもの（docs/design.md 4節の「論点のページの印刷」と「分野の表示の印刷」）。"""
    return (f'<button type="button" class="ln-plink" id="ln-insbtn" aria-haspopup="dialog" aria-controls="ln-insp" hidden>'
            f'{E(K.bun("gamen-insatsu-btn"))}</button>')


def insatsu_data(K, shita):
    """窓の data 属性：各ページの上と下の欄の字（上の左 gamen-app、上の右 gamen-insatsu-ue-hi、下の左 shita、下の右 gamen-insatsu-page
    を、ページの番号の前と間とあとの字に分けたもの）。lnHako（HAKO_SCRIPT）が読む。"""
    pa, rest = K.bun("gamen-insatsu-page", p="\x01", n="\x02").split("\x01")
    pb, pc = rest.split("\x02")
    return (f' data-ue="{E(K.bun("gamen-app"))}" data-hi="{E(K.bun("gamen-insatsu-ue-hi", hi=han()["hi"]))}"'
            f' data-shita="{E(shita)}" data-pa="{E(pa)}" data-pb="{E(pb)}" data-pc="{E(pc)}"')


def insatsu_mado(K, midashi, li, data):
    """印刷する範囲を選ぶ窓（dialog）：題 gamen-insatsu-btn、補足の字の midashi、選ぶ行 li（ul の中身）、「印刷する」「閉じる」、説明の1行。"""
    return (f'<dialog class="ln-insp" id="ln-insp" aria-labelledby="ln-insp-h"{data}><h2 id="ln-insp-h">{E(K.bun("gamen-insatsu-btn"))}</h2>'
            f'<fieldset><legend class="ln-hosoku">{E(midashi)}</legend><ul class="ln-insl">{li}</ul></fieldset>'
            f'<div class="ln-insb"><button type="button" class="ln-pbtn ln-pbtn-shu" data-ins="suru">{E(K.bun("gamen-insatsu-suru"))}</button>'
            f'<button type="button" class="ln-pbtn" data-ins="tojiru">{E(K.bun("gamen-insatsu-tojiru"))}</button></div>'
            f'<p class="ln-hosoku">{E(K.bun("gamen-insatsu-setsumei"))}</p></dialog>')


DS_CSS_KARA = "/* LN-DS-KARA"   # tools/gamen.css の、画面の組み方の CSS の始まりと終わりの印（分野の表示と検索結果に写す）
DS_CSS_MADE = "/* LN-DS-MADE */"
MADO_CSS_KARA = "/* LN-MADO-KARA"   # tools/gamen.css の、窓とリンクの CSS の始まりと終わりの印（分野の表示に写す）
MADO_CSS_MADE = "/* LN-MADO-MADE */"


def mado_css():
    """tools/gamen.css のうち、印刷のリンクと窓の CSS（LN-MADO-KARA から LN-MADO-MADE まで）。分野の表示（論点を探す）はページの
    CSS を読まないので、この部分を写す（同じ部品を使う。docs/design.md 4節の「分野の表示の印刷」）。"""
    with open(CSS_PATH, encoding="utf-8") as f:
        t = f.read()
    if t.count(MADO_CSS_KARA) != 1 or t.count(MADO_CSS_MADE) != 1:
        raise SystemExit("止めた：tools/gamen.css の窓の CSS の印（LN-MADO-KARA、LN-MADO-MADE）が1つずつでない")
    i = t.index(MADO_CSS_KARA)
    return t[t.index("*/", i) + 2:t.index(MADO_CSS_MADE)].strip() + "\n"


def ds_css():
    """tools/gamen.css のうち、画面の組み方の CSS（LN-DS-KARA から LN-DS-MADE まで。docs/design.md 4節の「画面の組み方の見直し」と
    5節の「画面の組み方」。2026-12-04 の案）。論点を探す（分野の表示と検索結果）はページの CSS を読まないので、この部分を写す。"""
    with open(CSS_PATH, encoding="utf-8") as f:
        t = f.read()
    if t.count(DS_CSS_KARA) != 1 or t.count(DS_CSS_MADE) != 1:
        raise SystemExit("止めた：tools/gamen.css の画面の組み方の CSS の印（LN-DS-KARA、LN-DS-MADE）が1つずつでない")
    i = t.index(DS_CSS_KARA)
    return t[t.index("*/", i) + 2:t.index(DS_CSS_MADE)].strip() + "\n"


HYO_DAN = 5  # 表の字を下げる段階の数（1 は欄の余白を詰めるだけ、2〜5 は --ln-pfs-hyo-1〜4）
# 各ページの上と下の欄（@page の余白の欄）の規則を作る関数 lnHako(窓の dataset, 下の左の字)。論点のページの印刷と、分野の表示の印刷
# （tools/gamen_sagasu.html。docs/design.md 4節の「分野の表示の印刷」）で同じものを使う。字は窓の data 属性（insatsu_data）から取る
HAKO_SCRIPT = """
function lnHako(d,shita){var cs=getComputedStyle(document.documentElement);
 function v(n){return cs.getPropertyValue(n).trim()}
 function q(s){return '"'+String(s||'').replace(/\\\\/g,'\\\\\\\\').replace(/"/g,'\\\\"').replace(/[\\r\\n]/g,' ')+'"'}
 var fs=';font-family:'+v('--ln-font')+';font-size:'+v('--ln-pfs-sub')+';color:'+v('--ln-muted');
 return '@top-left{content:'+q(d.ue)+fs+'}@top-right{content:'+q(d.hi)+fs+'}@bottom-left{content:'+q(shita)+fs+'}'
  +'@bottom-right{content:'+q(d.pa)+' counter(page) '+q(d.pb)+' counter(pages) '+q(d.pc)+fs+'}';}
"""
INSATSU_SCRIPT = """
(function(){
 var P=document.getElementById('ln-insp'),B=document.getElementById('ln-insbtn');if(!P||!B)return;
 var R=document.body,H=document.documentElement,MM=96/25.4;
 var d=P.dataset,mb=lnHako(d,d.shita);
 var st=document.createElement('style');st.textContent='@page ln-rp{'+mb+'}@page ln-yoko{'+mb+'}';document.head.appendChild(st);
 var u=document.querySelector('.ln-prurl');if(u&&/^https?:$/.test(location.protocol))u.textContent=location.href.split('#')[0];
 var cb=[].slice.call(P.querySelectorAll('input[data-ryoiki]')),ip=P.querySelector('input[data-ippan]');
 var S=P.querySelector('[data-ins="suru"]'),T=P.querySelector('[data-ins="tojiru"]');
 function chk(){S.disabled=!cb.some(function(c){return c.checked})}
 cb.forEach(function(c){c.addEventListener('change',chk)});chk();
 if(typeof P.showModal!=='function')return;
 function hiraku(o){if(o){if(!P.open)P.showModal();var f=P.querySelector('input');if(f)f.focus()}else if(P.open)P.close()}
 P.addEventListener('close',function(){B.focus()});
 B.hidden=false;
 B.addEventListener('click',function(){hiraku(true)});
 T.addEventListener('click',function(){hiraku(false)});
 var DAN=""" + str(HYO_DAN) + """,TATE=(""" + str(PAPER["tate"]) + """-2*""" + str(PAPER["hidari"]) + """)*MM,YOKO=(""" + str(PAPER["yoko"]) + """-2*""" + str(PAPER["hidari"]) + """)*MM;
 function dan(t,n){for(var i=1;i<=DAN;i++)t.classList.toggle('ln-dan'+i,i===n)}
 function haba(t){t.style.width='min-content';var w=t.getBoundingClientRect().width;t.style.width='';return w}
 function awase(){
  var n={sonomama:0,a:0,b:0,c:0},main=document.querySelector('main');if(!main)return n;
  var ts=[].slice.call(main.querySelectorAll('table'));
  H.classList.add('ln-sokutei');
  var ml=main.getBoundingClientRect().left;
  ts.forEach(function(t){
   var box=t.closest('figure')||t,i,w;dan(t,0);box.classList.remove('ln-yoko');t.removeAttribute('data-ln-fit');
   if(t.closest('.ln-pr-off')||(R.classList.contains('ln-pr-ippan')&&t.closest('[data-shitsugi]')))return;
   var sb=t.closest('.ln-secb'),adj=0;if(sb){var c=getComputedStyle(sb);adj=parseFloat(c.paddingLeft)+parseFloat(c.borderLeftWidth)}
   var ind=Math.max(0,(t.closest('.ln-hyo-w')||t).getBoundingClientRect().left-ml-adj)+2;
   for(i=0;i<=DAN;i++){dan(t,i);w=haba(t);if(w<=TATE-ind)break}
   if(i<=DAN){t.setAttribute('data-ln-fit',i?'a':'sonomama');n[i?'a':'sonomama']++;return}
   box.classList.add('ln-yoko');
   for(i=0;i<=DAN;i++){dan(t,i);w=haba(t);if(w<=YOKO-ind)break}
   if(i<=DAN){t.setAttribute('data-ln-fit','b');n.b++;return}
   dan(t,DAN);t.setAttribute('data-ln-fit','c');n.c++;});
  H.classList.remove('ln-sokutei');
  return n;}
 function junbi(){
  if(window.LN_PR)window.LN_PR.hiraku();
  cb.forEach(function(c){var s=document.getElementById(c.getAttribute('data-ryoiki'));if(s)s.classList.toggle('ln-pr-off',!c.checked)});
  R.classList.toggle('ln-pr-ippan',!!(ip&&ip.checked));
  var n=awase();window.LN_INSATSU.kekka=n;return n;}
 function modosu(){
  [].slice.call(document.querySelectorAll('.ln-pr-off')).forEach(function(s){s.classList.remove('ln-pr-off')});R.classList.remove('ln-pr-ippan');
  [].slice.call(document.querySelectorAll('main table')).forEach(function(t){dan(t,0);t.removeAttribute('data-ln-fit');(t.closest('figure')||t).classList.remove('ln-yoko')});
  if(window.LN_PR)window.LN_PR.modosu();}
 S.addEventListener('click',function(){if(S.disabled)return;hiraku(false);junbi();window.print()});
 window.LN_INSATSU={junbi:junbi,modosu:modosu,kekka:null};
 window.addEventListener('beforeprint',junbi);window.addEventListener('afterprint',modosu);
})();
"""

# トップページの印刷（docs/design.md 4節の「トップページの印刷」。2026-12-04）。リンク（#ln-itopbtn）と印刷だけの欄（#ln-ipr）の無い
# ページでは何もしない。窓は出さず、押すと準備（junbi）をして window.print を呼ぶ。準備は、http か https で開いたときに、URL の字
# （data-ln-url）を開いている場所に替えるだけで、印刷のあと（afterprint）に戻す（modosu）。確認では window.LN_INSATSU.junbi を呼ぶ
TOP_SCRIPT = """
(function(){
 var B=document.getElementById('ln-itopbtn'),P=document.getElementById('ln-ipr');if(!B||!P)return;
 var us=[].slice.call(P.querySelectorAll('[data-ln-url]')),mae=null;
 function junbi(){
  if(/^https?:$/.test(location.protocol)){
   if(!mae)mae=us.map(function(u){return u.textContent});
   var base=location.href.split('#')[0].split('?')[0].replace(/[^\\/]*$/,'');
   us.forEach(function(u){u.textContent=base+u.getAttribute('data-ln-url')});}
  var n={bunya:P.querySelectorAll('li[data-bunya]').length};window.LN_INSATSU.kekka=n;return n;}
 function modosu(){if(mae){us.forEach(function(u,i){u.textContent=mae[i]});mae=null;}}
 window.LN_INSATSU={junbi:junbi,modosu:modosu,kekka:null};
 window.addEventListener('beforeprint',junbi);window.addEventListener('afterprint',modosu);
 if(typeof window.print!=='function')return;
 B.hidden=false;B.addEventListener('click',function(){junbi();window.print()});
})();
"""

SCRIPT = WAKU_SCRIPT + """
(function(){
 var ds=function(){return document.querySelectorAll('details')};
 document.querySelectorAll('[data-akeru]').forEach(function(b){b.addEventListener('click',function(){var o=b.getAttribute('data-akeru')==='1',sc=b.getAttribute('data-scope'),r=sc?document.getElementById(sc):document;if(!r)return;r.querySelectorAll('details').forEach(function(d){if(!d.hasAttribute('data-keep'))d.open=o})})});
 function hiraku(id){var t=id&&document.getElementById(id),d=t&&t.hasAttribute('data-hiraku')&&t.querySelector('details');if(d)d.open=true;while(t){if(t.tagName==='DETAILS')t.open=true;t=t.parentElement;}}
 document.querySelectorAll('a[href^="#"]').forEach(function(a){a.addEventListener('click',function(){hiraku(decodeURIComponent(a.getAttribute('href').slice(1)));});});
 if(location.hash)hiraku(decodeURIComponent(location.hash.slice(1)));
 var kd=document.querySelector('details.ln-keikad');if(kd&&window.matchMedia){var km=window.matchMedia('(min-width:600px)');var kset=function(){kd.open=km.matches;};kset();if(km.addEventListener)km.addEventListener('change',kset);}
 var tt=document.querySelector('.ln-totop');if(tt)window.addEventListener('scroll',function(){tt.hidden=window.scrollY<window.innerHeight});
 var before=null;
 var km=document.querySelector('details.ln-keika-mae'),kmr=null;
 function nen(r){var h=r&&r.querySelector('th');return h?h.textContent:null}
 function kmatome(){if(!km||kmr)return;var t=document.querySelector('#s-keika table.ln-keika:not(.ln-keika-maet)>tbody'),rs=[].slice.call(km.querySelectorAll('tbody>tr')),z=t.lastElementChild;
  kmr={rows:[],ido:[],z:null,sg:false};
  if(z&&rs.length&&nen(z)===nen(rs[0])){var c1=z.querySelectorAll('td'),c2=rs[0].querySelectorAll('td');kmr.z=z;kmr.sg=z.classList.contains('ln-k-shitsugi');
   for(var i=0;i<c2.length;i++){var u2=c2[i].querySelector('ul');if(!u2)continue;var u1=c1[i].querySelector('ul'),moto=u1?u2:c2[i],ns=[].slice.call(moto.childNodes);
    ns.forEach(function(x){(u1||c1[i]).appendChild(x)});kmr.ido.push([moto,ns]);}
   if(kmr.sg&&z.querySelector('td:not(.ln-k-shitsugi) li'))z.removeAttribute('class');rs=rs.slice(1);}
  rs.forEach(function(r){t.appendChild(r)});kmr.rows=rs;km.hidden=true}
 function kwakeru(){if(!kmr)return;var t=km.querySelector('tbody');kmr.ido.forEach(function(m){m[1].forEach(function(x){m[0].appendChild(x)})});
  if(kmr.z&&kmr.sg)kmr.z.classList.add('ln-k-shitsugi');kmr.rows.forEach(function(r){t.appendChild(r)});kmr=null;km.hidden=false}
 function phiraku(){if(before)return;before=[];ds().forEach(function(d){before.push(d.open);if(!d.classList.contains('ln-yzen'))d.open=true});kmatome()}
 function pmodosu(){if(!before)return;kwakeru();ds().forEach(function(d,i){if(i<before.length)d.open=before[i]});before=null}
 window.LN_PR={hiraku:phiraku,modosu:pmodosu};
 window.addEventListener('beforeprint',phiraku);window.addEventListener('afterprint',pmodosu);
 var zb=document.body.getAttribute('data-zen'),zd=null,zw=null;
 function zload(){if(zw)return zw;zw=new Promise(function(res,rej){var Z=window.LN_ZEN;if(Z&&Z[zb])return res();
  var s=document.createElement('script');s.src='""" + ZEN_DIR + """/ronten-'+encodeURIComponent(zb)+'.js';s.onload=function(){(window.LN_ZEN&&window.LN_ZEN[zb])?res():rej()};s.onerror=rej;document.head.appendChild(s);})
  .then(function(){var b=atob(window.LN_ZEN[zb]),u=new Uint8Array(b.length);for(var i=0;i<b.length;i++)u[i]=b.charCodeAt(i);
   return new Response(new Blob([u]).stream().pipeThrough(new DecompressionStream('gzip'))).text();})
  .then(function(t){zd=JSON.parse(t);});return zw;}
 document.querySelectorAll('details[data-zen]').forEach(function(d){d.addEventListener('toggle',function(){
  var c=d.querySelector('.ln-zenin');if(!d.open||!c||(c.childNodes.length&&!c.hasAttribute('data-err')))return;
  zload().then(function(){c.removeAttribute('data-err');c.innerHTML=zd[+d.getAttribute('data-zen')];},
   function(){zw=null;c.setAttribute('data-err','1');c.textContent=document.body.getAttribute('data-zen-err');});});});
})();
""" + HAKO_SCRIPT + INSATSU_SCRIPT + TOP_SCRIPT


def page_css(inline=False):
    """ページの CSS。inline のときは、ページの中に写す（質問項目のページ。1つのファイルで開けるように）。"""
    if inline:
        with open(CSS_PATH, encoding="utf-8") as f:
            return f"<style>{f.read()}</style>"
    return f'<link rel="stylesheet" href="{CSS_NAME}">'


def page(K, title, area, h1, body, current="", lead="", crumb="", h1extra="", inline_css=False, zen=None, side="",
         notice=None, kensaku=True, body_cls="", head=""):
    """ページ全体（docs/design.md 4節の「共通の枠」）：上の帯、左のメニュー（side。無いページは1列）、右の本文（パンくず、題、
    h1extra、lead、断り、本文）。title は <title> の初めの部分。notice は題の下の断り（無ければ置かない。トップページは hikoshiki、
    論点のページは hikoshiki_ronten を渡す。docs/design.md 4節。2026-12-02）。
    inline_css のときは、ページの CSS とスクリプトもページの中に写す（質問項目のページ。1つのファイルで開けるように）。
    そうでないときは、ページの CSS（CSS_NAME）とスクリプト（JS_NAME）を外のファイルから読む。zen は、「掲載している部分を
    すべて表示」の中身を別のファイルに置いた論点の ID（body の data-zen。読めなかったときの文は data-zen-err）。body_cls は body の
    class（論点のページは ln-rp。印刷の CSS を論点のページだけに効かせるため。docs/design.md 4節の「論点のページの印刷」）。
    head は head の終わりに足す字（トップページの印刷の @page の規則。docs/design.md 4節の「トップページの印刷」）。"""
    lead_h = f'<p class="ln-plead">{lead}</p>' if lead else ""
    area_h = f'<p class="ln-area">{E(area)}</p>' if area else ""
    notice_h = notice or ""   # 題の下の断りの1行は、トップページ（gamen-hikoshiki）と論点のページ（gamen-hikoshiki-ronten）だけ（docs/design.md 4節。2026-12-02）
    ato = K.bun("gamen-title-ato")
    totop = K.bun("gamen-totop")
    zen_a = f' data-zen="{E(zen)}" data-zen-err="{E(K.bun("gamen-yo-zenbun-yomenai"))}"' if zen else ""
    cls_a = f' class="{E(body_cls)}"' if body_cls else ""
    script = f"<script>{SCRIPT}</script>" if inline_css else f'<script src="{JS_NAME}"></script>'
    shell = "ln-shell ln-has-side" if side else "ln-shell"
    return ("<!DOCTYPE html>\n<html lang=\"ja\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">\n"
            f"{ROBOTS}\n<title>{E(title)}｜{E(ato)}</title>\n"
            f"{kihon_css()}\n{page_css(inline_css)}\n{head + chr(10) if head else ''}</head>\n<body id=\"top\"{cls_a}{zen_a}>\n"
            f"{bar(K, current, kensaku)}\n"
            f'<div class="{shell}">\n<div class="ln-page">\n{crumb}{area_h}\n'
            f'<h1 class="ln-title">{h1}</h1>\n{h1extra}{lead_h}{notice_h}\n</div>\n{side}'
            f'<main class="ln-wrapmain">\n{body}\n</main>\n</div>\n'
            f'<a class="ln-totop" href="#top" hidden>{E(totop)}</a>\n'
            f"{footer(K)}\n{script}\n</body>\n</html>\n")


ZEN_LICENSE = ("/* ronten-{id}.html の details（data-zen）の中身（HTML の並びの JSON を gzip で縮めて\n"
               "   base64 にしたもの。data-zen の番号の順）。会議録の字は、町議会が公開している会議録の字で、このファイルの\n"
               "   ライセンスの対象外です。読むプログラムは gamen.js にあり、外のソフトウェアは使っていません。 */\n")
ZEN_RE = re.compile(r'^\(window\.LN_ZEN=window\.LN_ZEN\|\|\{\}\)\[("(?:[^"\\]|\\.)*")\]="([A-Za-z0-9+/=]*)";$', re.M)


def zen_js(iid, parts):
    """「掲載している部分をすべて表示」の中身のファイルの字（ZEN_DIR/ronten-<ID>.js）。"""
    import base64
    body = json.dumps(parts, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    z = base64.b64encode(gzip.compress(body, compresslevel=9, mtime=0)).decode("ascii")
    return ZEN_LICENSE.replace("{id}", iid) + f"(window.LN_ZEN=window.LN_ZEN||{{}})[{json.dumps(iid, ensure_ascii=False)}]=\"{z}\";\n"


def zen_yomu(js):
    """zen_js の字 → (論点の ID, 中身の並び)。形が違えば ValueError。"""
    import base64
    m = ZEN_RE.search(js)
    if not m:
        raise ValueError(f"{ZEN_DIR}/ronten-*.js の形が違う")
    return json.loads(m.group(1)), json.loads(gzip.decompress(base64.b64decode(m.group(2))).decode("utf-8"))


ZENIN_RE = re.compile(r'(<details class="ln-more ln-yzen" data-zen="(\d+)"><summary>.*?</summary><p class="ln-ynote">.*?</p><div class="ln-zenin">)(</div></details>)', re.S)


def zen_tenkai(h, parts):
    """論点のページの字に、「掲載している部分をすべて表示」の中身を入れた字（検査で、ページの中にあった形と同じに読むため）。
    番号が 0 から順にそろっていないか、中身の数と合わなければ ValueError。"""
    seen = []

    def rep(m):
        k = int(m.group(2))
        seen.append(k)
        if k >= len(parts):
            raise ValueError(f"data-zen の番号 {k} の中身が無い")
        return m.group(1) + parts[k] + m.group(3)
    out = ZENIN_RE.sub(rep, h)
    if seen != list(range(len(parts))):
        raise ValueError(f"data-zen の番号の並び（{len(seen)}）と、中身の数（{len(parts)}）が合わない")
    return out


# ---- 部品 ----

def tiles(items, aria):
    """数字の枠の並び。items は (見出し, 数, 単位, 補い, 移る先のID か None, 移る字)。数が 0 のときは押せない形にする。"""
    out = []
    for lbl, val, unit, sub, href, go in items:
        inner = (f'<span class="lbl">{E(lbl)}</span><span class="val">{E(str(val))}<span class="unit">{E(unit)}</span></span>'
                 + (f'<span class="sub">{E(sub)}</span>' if sub else ""))
        if href and val not in (0, "0"):
            out.append(f'<li><a class="ln-tile" href="#{E(href)}">{inner}<span class="go">{E(go)}</span></a></li>')
        else:
            z = " zero" if val in (0, "0") else ""
            out.append(f'<li><div class="ln-tile{z}">{inner}</div></li>')
    return f'<ul class="ln-tiles" aria-label="{E(aria)}">{"".join(out)}</ul>'


# ---- 説明の行（docs/design.md 4節の「説明の書き方」。小見出しと「項目｜内容」の行） ----

def gyo(K, key, naiyo=None, **kw):
    """「項目｜内容」の定型文 → (項目の字, 内容の HTML)。naiyo を渡すと、内容の所をその HTML にする（{…} に HTML を入れるときは、
    その名前に「\\0」を渡し、naiyo に入れたい HTML を渡す）。"""
    if key not in K.h2:
        raise SystemExit(f"止めた：docs/design.md の定型文に無い ID：{key}")
    t = K.h2[key].format(**kw)
    a, sep, z = t.partition("｜")
    if not sep:
        raise SystemExit(f"止めた：docs/design.md の {key} が「項目｜内容」の形でない")
    if naiyo is not None and "\0" in z:
        x, _, y = z.partition("\0")
        return a, E(x) + naiyo + E(y)
    return a, (naiyo if naiyo is not None else E(z))


def dl(rows):
    """「項目｜内容」の行の並び → dl（幅が狭いときは、項目を上、内容を下）。行は (項目の字, 内容の HTML) か、
    項目も HTML のときは (項目の HTML, 内容の HTML, True)。"""
    return '<dl class="ln-dl">' + "".join(f"<dt>{r[0] if len(r) > 2 else E(r[0])}</dt><dd>{r[1]}</dd>" for r in rows) + "</dl>"


KAZU_NA = ("n", "toi", "shitsugi", "toi_zumi", "shitsugi_zumi", "soto", "kikan", "basho")


def katachi_yomu(T, keys, line):
    """応答の文 line が、定型文 keys（3節の ID）のどの形か → (ID, {名前: 値}) か None。"""
    for k in keys:
        m = re.fullmatch(tmpl_re(T[k]), line)
        if m:
            return k, dict(zip(re.findall(r"\{([a-z_]+)\}", T[k]), m.groups()))
    return None


def gyo_kata(t, vals):
    """「項目｜内容」の定型文の字 t に、応答の文から読んだ値を入れた行 → (項目の HTML, 内容の HTML, True)。名前と引用の値は namae
    （検査で、使わない言葉と字の数の対象から外す）、数と期間とページは、そのままの字。"""
    def fill(x):
        return "".join(E(p) if not re.fullmatch(r"\{[a-z_]+\}", p) else
                       (E(vals[p[1:-1]]) if p[1:-1] in KAZU_NA else f'<span class="namae">{E(vals[p[1:-1]])}</span>')
                       for p in re.split(r"(\{[a-z_]+\})", x) if p)
    a, sep, z = t.partition("｜")
    if not sep:
        raise SystemExit(f"止めた：「項目｜内容」の形でない定型文：{t}")
    return fill(a), fill(z), True


def setsumei(K, kono=(), tsukuri=(), mikata=(), sonota=(), tag="h3"):
    """説明の4つの小見出し（このページ、作り方、表示の見方、そのほか）と行。行の無い小見出しは出さない。"""
    out = []
    for midashi, rows in ((K.bun("gamen-sx-h-kono"), kono), (K.bun("gamen-sx-h-tsukuri"), tsukuri),
                          (K.bun("gamen-sx-h-mikata"), mikata), (K.bun("gamen-sx-h-sonota"), sonota)):
        if rows:
            out.append(f'<{tag} class="ln-h3">{E(midashi)}</{tag}>' + dl(rows))
    return "".join(out)


def sec(id_, title, cnt, inner, cls="", migi=""):
    """領域。migi は見出しの行の右に置くもの（すべて開く・閉じる）。"""
    c = f'<span class="ln-hosoku">{E(cnt)}</span>' if cnt else ""
    return (f'<section class="ln-sec{(" " + cls) if cls else ""}" id="{id_}" aria-labelledby="{id_}-h">'
            f'<div class="ln-sech"><h2 id="{id_}-h">{E(title)}</h2>{c}{migi}</div><div class="ln-secb">{inner}</div></section>')


def tools(K, scope=""):
    """すべて開く・すべて閉じる。scope（領域の id）があれば、その領域の中だけに効く補足の大きさのリンクの形
    （docs/design.md 4節の論点のページの6）。無ければ、ページ全体に効くボタン（質問項目のページ）。"""
    a, t = K.bun("gamen-akeru"), K.bun("gamen-tojiru")
    if scope:
        return (f'<span class="ln-tools ln-tools-s"><button class="ln-lbtn" type="button" data-akeru="1" data-scope="{scope}">{E(a)}</button>'
                f'<button class="ln-lbtn" type="button" data-akeru="0" data-scope="{scope}">{E(t)}</button></span>')
    return (f'<div class="ln-tools"><button class="ln-btn" type="button" data-akeru="1">{E(a)}</button>'
            f'<button class="ln-btn" type="button" data-akeru="0">{E(t)}</button></div>')
