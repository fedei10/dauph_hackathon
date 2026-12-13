// Lists every built-in word and sentence the app says, and what Yasmin still has to record.
// Run it after changing a word or a story: node scripts/audio-list.mjs
import { createHash } from "node:crypto";
import { existsSync, readFileSync, writeFileSync } from "node:fs";

const index = JSON.parse(readFileSync("public/assets/pictograms/index.json", "utf8"));
const strings = (file, re) => [...readFileSync(file, "utf8").matchAll(re)].map((m) => m[1]);
const texts = [...new Set([
  ...index.map((e) => e.derja),
  ...strings("lib/words.ts", /^ {2}\w+: "([^"a-z]+)",$/gm),
  ...strings("lib/stories.ts", /text: "([^"]+)"/g),
  ...strings("lib/copy.ts", /: "([^"]+)"/g),
  "كان نخاف، نقول: خايفة.",
])];
const manifest = Object.fromEntries(texts.map((t) => [t, createHash("sha1").update(t).digest("hex").slice(0, 10)]));
writeFileSync("lib/audio-manifest.json", JSON.stringify(manifest, null, 1));

const missing = texts.filter((t) => !existsSync(`public/audio/yasmin/${manifest[t]}.mp3`));
console.log(`${texts.length} texts, ${missing.length} to record.`);
// ElevenLabs, voice Yasmin, model Eleven v4. Then cut the recording with scripts/cut-audio.py.
for (let i = 0; i < missing.length; i += 12) {
  const list = missing.slice(i, i + 12);
  console.log("\n[warmly] " + list.map((t) => (/[.!؟:]$/.test(t) ? t : `${t}.`)).join(" [pause] "));
  console.log("python3 scripts/cut-audio.py recording.mp3 " + list.map((t) => `"${t}"`).join(" "));
}
