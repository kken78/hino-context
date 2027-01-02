"""tools/ronten_mcp.py と mcp/src-ronten/ のテスト（docs/mcp.md 7節、docs/design.md 4節の「新しい版の MCP の応答」。2027-01-02）。"""
import copy
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest

import build_mcp as bm
import hiku
import ronten_gamen as rg
import ronten_mcp as rm

MCP = os.path.join(rm.REPO, "mcp")
KENSAKU = ("公民館", "チョイソコ", "ちょいそこ", "公共交通 財源", "公共交通の利用者数について", "高齢者のサロン", "ＰＴＡ", "r00009", "b25-23", "kaigo21", "r03027",
           "あ", "", "　", "日野町", "存在しない言葉のならび", "ぷぺぽぴ", "学校・給食", "{n}$&", "自治会　担い手　不足", "constructor", "𠮷")

# プログラム（mcp/src-ronten/index.ts）を、外のパッケージの代わりの短い物で動かす。要求は [ツール, 引数] の並び
UGOKASU = """
import { registerHooks } from "node:module";
import { readFileSync } from "node:fs";
const kawari = {
  "@modelcontextprotocol/server": "export class McpServer{constructor(a,b){this.a=a;this.b=b;this.t={}}registerTool(n,o,f){this.t[n]=[o,f]}}",
  "agents/mcp/server": "export const createMcpHandler=(f,o)=>async(r)=>{const s=f(),out=[];for(const [n,a] of await r.json())out.push((await s.t[n][1](a)).content[0].text);return Response.json({tools:Object.keys(s.t),instructions:s.b.instructions,readOnly:Object.values(s.t).every(x=>x[0].annotations.readOnlyHint),out,route:o.route})}",
  zod: "const s=()=>({int:s,describe:s,optional:s});export const z={number:s,string:s,object:s}",
};
registerHooks({
  resolve: (n, c, t) => (n in kawari ? { url: "kawari:" + n, shortCircuit: true } : t(n, c)),
  load: (u, c, t) => u.startsWith("kawari:") ? { format: "module", source: kawari[u.slice(7)], shortCircuit: true }
    : u.endsWith(".json") ? { format: "module", source: "export default " + readFileSync(new URL(u), "utf8"), shortCircuit: true } : t(u, c),
});
const w = (await import(process.argv[2] + "/mcp/src-ronten/index.ts")).default;
const env = { ASSETS: { fetch: async (r) => new Response(readFileSync(process.argv[2] + "/build/mcp-ronten/public" + new URL(r.url).pathname, "utf8")) } };
const r = await w.fetch(new Request("https://x/mcp", { method: "POST", body: readFileSync(0, "utf8") }), env, {});
const top = await (await w.fetch(new Request("https://x/"), env, {})).text();
console.log(JSON.stringify({ ...(await r.json()), top }));
"""


def node_ari():
    """.ts をそのまま動かせる node（22.18 から）があるか。"""
    if not shutil.which("node"):
        return False
    v = subprocess.run(["node", "--version"], capture_output=True, text=True).stdout.strip().lstrip("v").split(".")
    return len(v) == 3 and tuple(map(int, v[:2])) >= (22, 18)


class TestBuhin(unittest.TestCase):
    def test_setsu(self):
        # 前と同じ見出しは、応答の頭から始まるときだけ、もう1度出す
        s = rm.Setsu()
        s.tasu(["## A", "### a"], ["- 1", "- 2"])
        s.tasu(["## A", "### b"], ["- 3"])
        s.tasu(["## B\n説明"], [])
        s.tasu(["## B\n説明"], ["- 4"], True)
        self.assertEqual([(b[0], b[1], b[3]) for b in s.blocks],
                         [(["## A", "### a"], ["- 1"], []), ([rm.TSUZUKU], ["- 2"], ["## A", "### a"]), (["### b"], ["- 3"], ["## A"]), (["## B\n説明"], ["- 4"], [])])
        self.assertTrue(s.blocks[-1][2])

    def test_inyo_ji(self):
        # 引用の中の、もとの資料の改行：1つはつなげ、2つ以上は改行にする。ほかの字は変えない
        self.assertEqual(rm.inyo_ji("あ\\nい\\n\\nう 1"), "あい\n    う 1")

    def test_kakko(self):
        # 引用の字の全体がかぎかっこで囲まれているときだけ、かぎかっこを重ねない
        self.assertEqual([rm.kakko(x) for x in ("あ", "「あ」", "「あ」と「い」", "「「あ」い」")], ["「あ」", "「あ」", "「「あ」と「い」」", "「「あ」い」"])

    def test_shiryo_id(self):
        self.assertEqual([rm.shiryo_id(x) for x in ("pt:koutsu/honpen/37", "doc:a/3", "plan:b", "fh:fuhyo-r5/e1", "node:jisshi/e1", "sp:x/1", "hj:k/1")],
                         ["pt:koutsu/honpen", "doc:a", "plan:b", "fh:fuhyo-r5", "plan:jisshi", "", ""])
        self.assertEqual([rm.page_no(x) for x in ("pt:koutsu/honpen/37", "doc:a/3", "plan:b")], ["37", "3", ""])

    def test_basho_matome(self):
        # 同じ資料の2つ以上のページは1行にまとめ、ページを小さい順に並べる
        t = object.__new__(rm.Tsukuru)
        t.moto_na, t.B = (lambda: "もと"), (lambda k, n: f"{n}ページ")
        t.kagi = lambda na, tool, i: f"{na}（{tool}：{i}）"
        t.D = type("D", (), dict(shiryo=lambda self, m: dict(name="N", page=m.split("/")[-1], url="https://u#page=" + m.split("/")[-1])))()
        self.assertEqual([x.replace(bm.bn.A, "").replace(bm.bn.B, "") for x in t.basho("pt:a/b/12,pt:a/b/3,doc:c/1")],
                         ["  - もと：N（document：pt:a/b）　3、12ページ　https://u", "  - もと：N（document：doc:c）　1ページ　https://u#page=1"])

    def test_setsu_wakeru(self):
        # 旧版の応答の節：続きの見出しは、もとの節に続ける。続きの案内の行は写さない
        d = rm.setsu_wakeru(["x\n# t\n（1／2）\n## A\n頭\n- 1\n  - 1a\n\n続きがあります。同じ", "x\n# t\n（2／2）\n\n## A（続き）\n- 2\n## B\n- 3"])
        self.assertEqual(dict(d), {"A": ["頭", "- 1", "  - 1a", "- 2"], "B": ["- 3"]})
        self.assertEqual(rm.koumoku_wakeru(d["A"]), (["頭"], ["- 1\n  - 1a", "- 2"]))

    def test_instructions(self):
        t, mae = rm.read_instructions(), bm.read_skill()
        self.assertEqual(len([x for x in mae.split("\n") if x not in t.split("\n")]), 3)
        self.assertIn("「行：」の ID が同じ行は、同じ行である", t)
        self.assertNotIn("使わない行", t)

    def test_program_onaji(self):
        # 引数の組の字の作り方と、応答の引き方は、公開しているプログラムと同じ
        ab = []
        for d in ("src", "src-ronten"):
            with open(os.path.join(MCP, d, "index.ts"), encoding="utf-8") as f:
                ab.append(f.read())
        a, b = ab
        for na in ("function kagi(", "function schema(", "function createServer("):
            f = lambda s: re.search(re.escape(na) + r".*?\n}\n", s, re.S).group(0)  # noqa: E731
            self.assertEqual(f(a), f(b))

    def test_basho(self):
        # 公開する設定とデータの場所に、新しい版のものが無い
        with open(os.path.join(MCP, "wrangler.jsonc"), encoding="utf-8") as f:
            self.assertNotIn("ronten", f.read())
        self.assertEqual(os.listdir(os.path.join(MCP, "data")), ["outou.json.gz"])
        self.assertEqual(rm.main(["--out", os.path.join(MCP, "data", "x.json.gz")]), 1)


class TestZenbu(unittest.TestCase):
    """コミット済みの表から作った応答。"""

    @classmethod
    def setUpClass(cls):
        cls.mae = json.loads(bm.yomu(rm.MAE_PATH))
        cls.data, cls.t, cls.shirushi = rm.tsukuru(mae=cls.mae)
        cls.dir = tempfile.mkdtemp()
        cls.addClassCleanup(shutil.rmtree, cls.dir)

    def hiku(self, tool, **a):
        return hiku.hiku(self.data, tool, a)

    def kensa(self, data):
        p, out = os.path.join(self.dir, "o.json"), io.StringIO()
        bm.kaku(p, bm.dumps(data))
        return rm.kensa(p, self.t, self.shirushi, self.mae, out), out.getvalue()

    def test_kensa(self):
        code, out = self.kensa(self.data)
        self.assertEqual(code, 0, out)

    def test_kensa_tomaru(self):
        # 応答の字と組を1か所ずつ変えると、当たる検査で止まる
        D = self.t.D
        k = D.keika["r00009"][0]
        d = copy.deepcopy(self.data)

        def naosu(tool, key, a, b):
            n = d["outou"][tool][key]
            self.assertIn(a, d["bun"][n])
            d["bun"][n] = d["bun"][n].replace(a, b, 1)
        kuru = next(f"issue=r00009&page={n}" for n in range(2, 20) if k["yoyaku"] in d["bun"][d["outou"]["issue"][f"issue=r00009&page={n}"]])
        naosu("issue", kuru, k["yoyaku"], k["yoyaku"][:-1] + "？")
        del d["outou"]["issue"]["issue=kaigo21"]
        naosu("issue", "issue=r00009", "経過（page：2）", "経過（page：9）")
        naosu("field", "field=㉕", "# ", "# （issue：r99999）")
        d["sagasu"]["gyo"][0][1] += "山田"
        naosu("review", "review=node:senryaku2/e001", "。", "")
        code, out = self.kensa(d)
        self.assertEqual(code, 1)
        for x in ("要約、数値などと、読みの状態が、表の字のまま出ている", "応答がある（前の ID）", "目次の番号の先に、その欄がある", "応答に出る ID に、応答がある",
                  "検索の索引が、名前と説明の文だけで、全部ある", "旧版から写した応答が、旧版の字と同じ"):
            self.assertIn(f"止めた：{x}", out)

    def test_jigyo(self):
        # 1回めに、説明、論点の一覧、目次。中身は新しい応答から
        a, b = self.hiku("issue", issue="r00009"), self.hiku("issue", issue="r00009", page=2)
        self.assertEqual(re.findall("(?m)^## (.*)$", a), ["説明", "論点の一覧", "目次"])
        self.assertTrue(b.split("\n")[4].startswith("## 論点："))
        # 論点の無い事業・制度は、論点の一覧と、論点の見出しを置かない
        p = next(p for p in self.t.D.page if not self.t.D.naka.get(p) and f"issue={p}&page=2" in self.data["outou"]["issue"])
        t = self.hiku("issue", issue=p) + self.hiku("issue", issue=p, page=2)
        self.assertNotIn("## 論点", t)
        self.assertIn("## 経過\n", t)

    def test_jigyo_hitotsu(self):
        # 全部が上限に収まる事業・制度は、1回で返す。目次と続きの番号を作らない。上限をちょうど超えると、分ける
        o = self.data["outou"]["issue"]
        p = next(p for p in self.t.D.page if self.t.D.naka.get(p) and self.t.D.keika.get(p) and f"issue={p}&page=2" not in o)
        t = self.hiku("issue", issue=p)
        self.assertEqual(re.findall("(?m)^## (.*)$", t)[:2], ["説明", "論点の一覧"])
        self.assertIn("\n## 論点：", t)
        self.assertNotRegex(t, r"(?m)^## 目次|page：|^（1／|^続きがあります")
        self.assertLessEqual(len(t), rm.JOGEN)
        self.assertEqual(t, self.hiku("issue", issue=p, page=1))
        b = [(["## A"], ["- 1"], False, []), ([rm.TSUZUKU], ["- 2"], False, ["## A"])]
        x = self.t.hitotsu("T", [], b)
        self.assertEqual([x], self.t.dasu("T", [], b))
        nokori = rm.JOGEN - len(x)
        self.assertEqual(len(self.t.hitotsu("T" + "あ" * nokori, [], b)), rm.JOGEN)
        self.assertIsNone(self.t.hitotsu("T" + "あ" * (nokori + 1), [], b))

    def test_kensa_hitotsu(self):
        # 1回に収まる事業・制度を2つに分けると、検査で止まる
        d = copy.deepcopy(self.data)
        o = d["outou"]["issue"]
        p = next(p for p in self.t.D.page if f"issue={p}&page=2" not in o)
        d["bun"].append(d["bun"][o[f"issue={p}"]])
        o[f"issue={p}&page=2"] = len(d["bun"]) - 1
        code, out = self.kensa(d)
        self.assertEqual(code, 1)
        self.assertIn("止めた：事業・制度は、上限に収まるときだけ、目次を作らずに1回で返す", out)

    def test_futatsu(self):
        # 2つ以上の事業・制度に出る論点は、事業・制度ごとに分け、どちらの名前も出す
        n, ps = next((n, ps) for n, ps in self.t.oya.items() if len(ps) > 1)
        t = self.hiku("issue", issue=n)
        for p in ps:
            self.assertIn(f"この論点を掲載している事業・制度：{self.t.D.name(p)}（issue：{p}）", t)

    def test_hikenai(self):
        # 資料の名前を引けない行は出さない
        for f, n, p, _ in self.t.D.hikenai:
            k = f"（行：{os.path.basename(f)[7:-4]}:{n}）"
            self.assertFalse([1 for x in self.data["bun"] if k in x])

    def test_jotai(self):
        # 状態の字は、画面の状態の行と同じ7つの値にあり、知らない値では止まる
        self.assertEqual(set(self.t.data["状態"]), set(self.t.K.data["状態"]))
        with self.assertRaises(rg.Tomeru):
            self.t.y("未定")

    def test_mae(self):
        D, wake = self.t.D, {}
        for m, xs in D.mae.items():
            wake.setdefault(xs[0]["wake"], m)
        self.assertEqual(set(wake), {"計画の記述", "分かれた", "まとめた", "使わない"})
        self.assertIn("「計画の記述」に掲載しています", self.hiku("issue", issue=wake["計画の記述"]))
        self.assertIn("理由：", self.hiku("issue", issue=wake["使わない"]))
        for w in ("分かれた", "まとめた"):
            self.assertIn(f"（issue：{D.mae[wake[w]][0]['saki']}）", self.hiku("issue", issue=wake[w]))
        # 前のグループ、前の出来事、知らない ID
        g = next(k for k in self.mae["outou"]["issue"] if ":" in k and "&" not in k)[6:]
        self.assertIn("グループの ID です", self.hiku("issue", issue=g))
        self.assertIn("出来事の ID です", self.hiku("event", event="b25-e01"))
        self.assertIn("指定した内容の応答がありません", self.hiku("issue", issue="r99999"))
        self.assertIn("（theme：r03027）", self.hiku("issue", issue="r03027"))

    def test_inyo_midashi(self):
        # 引用の見出しは、引用の字がある発言をした人で分ける。答弁した人が無い行には、そのことを書く
        D, b = self.t.D, lambda k: bm.owari(self.t.keika_gyo(self.t.keika[k]))  # noqa: E731
        a, z = b("k000133"), b("k018123")
        self.assertIn("\n  - 答弁した人：この行のもとの資料に示した発言は、議員の質問だけです。", a)
        self.assertIn("\n  - 質問の引用：「", a)
        self.assertIn("\n  - 引用：「", z)
        k = next(x["id"] for v in D.keika.values() for x in v if x["toi"].startswith("iq:") and x["inyo"] and D.inyo_midashi(x) == "rg-inyo-kotae")
        self.assertIn("\n  - 答弁の引用：「", b(k))
        k = next(x["id"] for v in D.keika.values() for x in v if x["toi"].startswith("sp:") and x["inyo"])
        self.assertIn("\n  - 委員長報告の引用：「", b(k))

    def test_suji_kankei(self):
        # 会議録をもとの場所とする数値に、「この資料に書かれた数値」と出さない。出さない行は、応答に無い
        D = self.t.D
        xs = [x for v in D.suji.values() for x in v if x["genten_kankei"] == rm.rh.KONO_SHIRYO]
        self.assertEqual({bool(D.kankei(x)) for x in xs if x["moto"].startswith("sp:")}, {False})
        self.assertEqual({D.kankei(x) for x in xs if not x["moto"].startswith("sp:")}, {"この資料に書かれた数値"})
        nai = [n for n, x in enumerate(rm.rh.read_tsv("taio/ronten-suji.tsv"), 1) if x["dasanai"]]
        self.assertTrue(nai)
        self.assertFalse([n for n in nai if any(f"（行：suji:{n}）" in x for x in self.data["bun"])])

    def test_kensa_atarashii(self):
        # 見出しを取り違える、会議録の数値に資料の数値の文を出す、ツールの注の字を引用に入れると、検査で止まる
        D, d = self.t.D, copy.deepcopy(self.data)
        suji = next(x for v in D.suji.values() for x in v if x["moto"].startswith("sp:") and x["inyo"])

        def naosu(gyo, a, b):
            for n, x in enumerate(d["bun"]):
                if f"（行：{gyo}）" in x:
                    i = x.index(f"（行：{gyo}）")
                    d["bun"][n] = x[:i] + x[i:].replace(a, b, 1)
        naosu("k000133", "質問の引用：", "答弁の引用：")
        naosu(suji["_q"], "\n  - もとの資料", "\n  - 数値のもとの資料：この資料に書かれた数値\n  - もとの資料")
        naosu("k018123", "引用：「", "引用：「〔表。この記述の下に表で示します〕")
        code, out = self.kensa(d)
        self.assertEqual(code, 1)
        for x in ("引用の見出しと、答弁した人が無いことの文が、発言した人のとおりである", "会議録をもとの資料とする数値に、「この資料に書かれた数値」と出ていない", "引用に、ツールの注の字が無い"):
            self.assertIn(f"止めた：{x}", out)

    def test_hi_naosu(self):
        h = lambda s: bm.owari(rm.S(self.t.hi_naosu(s)))  # noqa: E731
        self.assertEqual(h("2023-03-09 の一般質問で、"), "2023年3月9日（令和5年）の一般質問で、")
        self.assertEqual(h("（審査 2025-03-12）"), "（審査 2025年3月12日（令和7年））")

    def test_thema_annai(self):
        # 事業・制度、分野、質問項目の応答と、instructions に、テーマのまとめへの案内がある
        q = next(iter(self.t.D.shitsumon))
        for tool, a in (("issue", dict(issue="r00009")), ("field", {}), ("field", dict(field="㉕")), ("question", dict(question=f"iq:{q[0]}/{q[1]}"))):
            self.assertIn("（theme：r03027）", self.hiku(tool, **a))
        self.assertIn("theme を引数なしで呼び", self.data["instructions"])

    def test_sagasu(self):
        s = rm.Sagasu(self.data["sagasu"])
        gyo = self.data["sagasu"]["gyo"]
        na = lambda q: [gyo[n][0] for n in s.sagasu(q)[0]]  # noqa: E731
        self.assertEqual(na("チョイソコひの")[0], "r00009")          # 名前が入力と同じもの
        self.assertEqual(na("b25-23"), ["b25-23"])                   # ID
        self.assertTrue(all("公民館" in gyo[n][1] + gyo[n][2] for n in s.sagasu("公民館")[0]))
        self.assertIn("1字の言葉では検索しません", s.outou("あ"))
        self.assertIn("該当する名前と説明の文は、ありません", s.outou("ぷぺぽぴ"))
        self.assertIsNone(s.outou("公民館", 999))
        t = s.outou("公民館", 2)
        self.assertEqual((len(re.findall("(?m)^- ", t)), "（2／" in t), (rm.KENSAKU, True))

    @unittest.skipUnless(node_ari(), ".ts を動かせる node が無い")
    def test_program(self):
        # プログラムの答えが、tools/hiku.py と Sagasu の答えと同じ。分けるスクリプトも動かす
        d = self.dir
        for a in ("src-ronten", "scripts"):
            shutil.copytree(os.path.join(MCP, a), os.path.join(d, "mcp", a))
        os.makedirs(os.path.join(d, "build", "mcp-ronten"))
        bm.kaku(os.path.join(d, "build", "mcp-ronten", "outou.json.gz"), bm.dumps(self.data))
        subprocess.run(["node", os.path.join(d, "mcp", "scripts", "bunkatsu-ronten.mjs")], check=True, capture_output=True)
        self.assertEqual(len(os.listdir(os.path.join(d, "build", "mcp-ronten", "public", "o"))), len(self.data["bun"]))
        with open(os.path.join(d, "u.mjs"), "w", encoding="utf-8") as f:
            f.write(UGOKASU)
        s = rm.Sagasu(self.data["sagasu"])
        q = [["search", dict(search=x, page=p)] for x in KENSAKU for p in (1, 2, 99)] + [["search", dict(search="公民館")]]
        h = [["issue", dict(issue="r00009")], ["issue", dict(issue=" r00009 ", page=2)], ["issue", dict(issue="x")], ["field", {}], ["field", dict(field="㉕", page=3)], ["theme", {}],
             ["document", dict(document="doc:jigyo-shinkodomoen-kousou", table=4)], ["item", dict(item="taiki", breakdown=1)], ["question", dict(question="iq:0000008942_20260306_0003/1")]]
        r = subprocess.run(["node", "--no-warnings", os.path.join(d, "u.mjs"), d], input=json.dumps(q + h), capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        o = json.loads(r.stdout)
        want = [s.outou(a["search"], a.get("page", 1)) or self.data["nai"]["search"] for _, a in q] + [hiku.hiku(self.data, n, a) for n, a in h]
        for a, x, y in zip(q + h, o["out"], want):
            self.assertEqual(x, y, a)
        self.assertEqual(o["tools"], [n for n, _ in rm.TOOLS])
        self.assertEqual((o["instructions"], o["top"], o["readOnly"], o["route"]), (self.data["instructions"], self.data["top"], True, "/mcp"))

    def test_tools(self):
        # 旧版の8つの名前、引数、型、必須を変えない
        mae = {t["name"]: [(a["name"], a["type"], a["required"]) for a in t["args"]] for t in self.mae["tools"]}
        ima = {t["name"]: [(a["name"], a["type"], a["required"]) for a in t["args"]] for t in self.data["tools"]}
        self.assertEqual({k: ima[k] for k in mae}, mae)
        self.assertEqual(set(ima) - set(mae), {"question", "search"})


if __name__ == "__main__":
    unittest.main()
