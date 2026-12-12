// Records every built-in word and sentence with the Tunisian voice, so the app speaks offline.
// Reads the Azure key from ../backend/.env. Usage: node scripts/make-audio.mjs
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";

const env = Object.fromEntries(
  readFileSync("../backend/.env", "utf8").split("\n").filter((l) => /^[A-Z_]+=/.test(l))
    .map((l) => [l.slice(0, l.indexOf("=")), l.slice(l.indexOf("=") + 1).trim().replace(/^["']|["']$/g, "")]),
);
// Words are played one after the other: without this, each recording has over a second of silence around it.
const SHORT = '<mstts:silence type="Leading-exact" value="0ms"/><mstts:silence type="Tailing-exact" value="30ms"/>';
const VOICES = { reem: "ar-TN-ReemNeural" };
const index = JSON.parse(readFileSync("public/assets/pictograms/index.json", "utf8"));
const strings = (file, re) => [...readFileSync(file, "utf8").matchAll(re)].map((m) => m[1]);
const texts = [...new Set([
  ...index.map((e) => e.derja),
  ...strings("lib/words.ts", /^ {2}\w+: "([^"a-z]+)",$/gm),
  ...strings("lib/stories.ts", /text: "([^"]+)"/g),
  ...strings("lib/copy.ts", /: "([^"]+)"/g),
  "كان نخاف، نقول: خايفة.",
])];
const manifest = {};
for (const t of texts) manifest[t] = createHash("sha1").update(t).digest("hex").slice(0, 10);
let made = 0;
for (const [id, voice] of Object.entries(VOICES)) {
  mkdirSync(`public/audio/${id}`, { recursive: true });
  for (const [text, file] of Object.entries(manifest)) {
    const path = `public/audio/${id}/${file}.mp3`;
    if (existsSync(path)) continue;
    const body = `<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xmlns:mstts="http://www.w3.org/2001/mstts" xml:lang="ar-TN"><voice name="${voice}">${SHORT}<prosody rate="-8%">${text}</prosody></voice></speak>`;
    let r;
    for (let i = 0; i < 4; i++) {
      r = await fetch(`https://${env.AZURE_SPEECH_REGION}.tts.speech.microsoft.com/cognitiveservices/v1`, {
        method: "POST",
        headers: {
          "Ocp-Apim-Subscription-Key": env.AZURE_SPEECH_KEY,
          "Content-Type": "application/ssml+xml",
          "X-Microsoft-OutputFormat": "audio-24khz-48kbitrate-mono-mp3",
          "User-Agent": "Fahm",
        },
        body,
      });
      if (r.status !== 429 && r.status < 500) break;
      await new Promise((ok) => setTimeout(ok, 1500 * (i + 1)));
    }
    if (!r.ok) throw new Error(`Azure Speech answered ${r.status}`);
    writeFileSync(path, Buffer.from(await r.arrayBuffer()));
    made++;
  }
}
writeFileSync("lib/audio-manifest.json", JSON.stringify(manifest, null, 1));
console.log(texts.length, "texts,", made, "new files");
