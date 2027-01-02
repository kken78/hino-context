// 新しい版の論点ノートの MCP の応答（tools/ronten_mcp.py が作る build/mcp-ronten/outou.json.gz）を展開し、応答の文（bun）と、それ以外（目次）に分ける
// （docs/mcp.md 7.2）。分け方は scripts/bunkatsu.mjs と同じで、読む場所と書く場所だけが違う。書くのは build/mcp-ronten/ の中だけ。
// 手元での確認（npx wrangler dev -c wrangler-ronten.jsonc）のときに、wrangler-ronten.jsonc の build の command で動く。
import { mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { gunzipSync } from "node:zlib";

const moto = new URL("../../build/mcp-ronten/outou.json.gz", import.meta.url);
const pub = new URL("../../build/mcp-ronten/public/", import.meta.url);
const dist = new URL("../../build/mcp-ronten/dist/", import.meta.url);
const data = JSON.parse(gunzipSync(readFileSync(moto)).toString("utf8"));
if (!Array.isArray(data.bun) || data.bun.length === 0) {
  throw new Error("build/mcp-ronten/outou.json.gz に、応答の文（bun）が無い");
}
rmSync(pub, { recursive: true, force: true });
rmSync(dist, { recursive: true, force: true });
mkdirSync(new URL("o/", pub), { recursive: true });
mkdirSync(dist, { recursive: true });
data.bun.forEach((t, i) => writeFileSync(new URL(`o/${i}.txt`, pub), t));
const { bun, ...mokuji } = data;
writeFileSync(new URL("mokuji.json", dist), JSON.stringify({ ...mokuji, kazu: bun.length }));
console.log(`応答の文 ${bun.length} を build/mcp-ronten/public/o/ に、目次を build/mcp-ronten/dist/mokuji.json に書いた`);
