// search の引き方（docs/mcp.md 7.3）。同じ決まりが tools/ronten_mcp.py の Sagasu にあり、tools/test_ronten_mcp.py で、2つの答えが同じになることを確認する。
// 索引（字をそろえた名前と説明の文、結果の1件の文）と、応答の言葉は、JSON の sagasu にある。ここには書かない。
export type Gyo = [id: string, name: string, setsumei: string, bun: string];
export type Sakuin = { v: Record<string, string>; s: string[][]; kazu: number; bun: Record<string, string>; gyo: Gyo[] };

const KUGIRI = /[\s、。・「」『』（）()［］\[\]?？!！,，.．:：;；〜～\-/／"'“”]+/u;
const JI = new Map<string, string>();
const onajiOf = new WeakMap<Sakuin, Map<string, string[]>>();

// 字をそろえる：異体字の表、NFKC、小文字。空白は除く。1字ずつ行う。
function soroe(J: Sakuin, s: string): string {
  let out = "";
  for (const c of s) {
    let x = JI.get(c);
    if (x === undefined) {
      x = (Object.hasOwn(J.v, c) ? J.v[c] : c).normalize("NFKC").toLowerCase().replace(/\s+/gu, "");
      JI.set(c, x);
    }
    out += x;
  }
  return out;
}

function onaji(J: Sakuin): Map<string, string[]> {
  let m = onajiOf.get(J);
  if (!m) {
    m = new Map();
    for (const g of J.s) for (const w of g) m.set(w, g);
    onajiOf.set(J, m);
  }
  return m;
}

// 言葉（か同じ意味の言葉）が、行のどこにあるか。2 は名前、1 は説明の文、0 は無い。
function aru(ws: string[], x: Gyo): number {
  return ws.some((w) => x[1].includes(w)) ? 2 : ws.some((w) => x[2].includes(w)) ? 1 : 0;
}

// 入力 → 言葉ごとの、同じ意味の言葉の並び。
function kotoba(J: Sakuin, q: string): string[][] {
  const out: string[] = [], m = onaji(J), narabi = (w: string) => m.get(w) ?? [w];
  for (const k of q.split(KUGIRI)) {
    const w = soroe(J, k);
    if ([...w].length < 2) continue;
    let ws = [w];
    if (!J.gyo.some((x) => aru(narabi(w), x))) {
      ws = w.split(/[ぁ-ゟ]+/u).filter((y) => [...y].length >= 2);
      if (!ws.length) ws = [w];
    }
    for (const y of ws) if (!out.includes(y)) out.push(y);
  }
  return out.map(narabi);
}

// → 応答の文。その番号の応答が無いときは undefined。
export function sagasu(J: Sakuin, nyuryoku: string, page = 1): string | undefined {
  const q = nyuryoku.trim(), b = J.bun, n = J.kazu;
  let ns = J.gyo.flatMap((x, i) => (x[0] === q ? [i] : [])), zenbu = true, kazu = 1;
  if (!ns.length) {
    const ws = kotoba(J, q), zen = soroe(J, q.split(KUGIRI).join("")), ten: [number[], number][] = [];
    J.gyo.forEach((x, i) => {
      const a = ws.map((w) => aru(w, x));
      if (!a.some(Boolean)) return;
      ten.push([[+(x[1] === zen), +a.every(Boolean), a.filter((v) => v === 2).length, a.filter(Boolean).length, +([...zen].length > 1 && x[1].includes(zen))], i]);
    });
    ten.sort((a, c) => {
      for (let k = 0; k < a[0].length; k++) if (a[0][k] !== c[0][k]) return c[0][k] - a[0][k];
      return a[1] - c[1];
    });
    ns = ten.map((t) => t[1]);
    zenbu = ten.some((t) => t[0][1]);
    kazu = ws.length;
  }
  const ireru = (t: string, o: Record<string, string>) => t.replace(/\{(\w+)\}/gu, (m, k) => o[k] ?? m);
  const atama = [b.atama, "# " + ireru(b.dai, { q })];
  if (!ns.length) return page === 1 ? [...atama, kazu ? b.nashi : b.ji1].join("\n") : undefined;
  const m = Math.ceil(ns.length / n);
  if (!(page >= 1 && page <= m)) return undefined;
  return [
    ...atama,
    ...(m > 1 ? [ireru(b.bango, { n: String(page), m: String(m) })] : []),
    b.setsu,
    ...(zenbu ? [] : [b.ichibu]),
    "",
    "## " + b.midashi,
    ...ns.slice((page - 1) * n, page * n).map((i) => J.gyo[i][3]),
    ...(page < m ? ["", ireru(b.tsuzuki, { n: String(page + 1) })] : []),
  ].join("\n");
}
