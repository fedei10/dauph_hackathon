// The larger model (SigLIP): says how well the middle of the camera picture matches a word of ours.
// Needs the phone's graphics chip. Without it, or when it is slow, worker.js does the work.
// words.bin holds one vector per row of words.json, then one per dish learned from example photos.
// Like worker.js, next.config.ts only lets this file talk to our own address.
importScripts("/assets/vision/ort.webgpu.min.js");
const SIDE = 224;
const SURE = 0.4;
ort.env.wasm.wasmPaths = "/assets/vision/";
ort.env.wasm.numThreads = 1;
ort.env.logLevel = "error";

const file = async (name) => {
  const r = await fetch(`/assets/vision/${name}`);
  if (!r.ok) throw new Error(`${name}: ${r.status}`);
  return r;
};
async function open() {
  const chip = await self.navigator.gpu?.requestAdapter();
  if (!chip?.features.has("shader-f16")) return null;
  const [words, vectors, model] = await Promise.all([file("words.json").then((r) => r.json()), file("words.bin").then((r) => r.arrayBuffer()), file("siglip_q4f16.onnx").then((r) => r.arrayBuffer())]);
  // From here on only the phone itself can fail. See tryWide in lib/show.ts.
  postMessage({ n: 0, loaded: true });
  const session = await ort.InferenceSession.create(model, { executionProviders: ["webgpu"] });
  const names = [...words.rows, ...Object.keys(words.examples)];
  const all = new Float32Array(vectors);
  const size = all.length / names.length;
  return { words, session, vector: (i) => all.subarray(i * size, (i + 1) * size) };
}
const ready = open();

const canvas = new OffscreenCanvas(SIDE, SIDE);
const pen = canvas.getContext("2d", { willReadFrequently: true });
pen.imageSmoothingQuality = "high";
async function read(session, picture) {
  if (picture) pen.drawImage(picture, 0, 0, SIDE, SIDE);
  const { data } = pen.getImageData(0, 0, SIDE, SIDE);
  const n = SIDE * SIDE;
  const input = new Float32Array(3 * n);
  for (let i = 0; i < n; i++) for (let c = 0; c < 3; c++) input[c * n + i] = data[i * 4 + c] / 127.5 - 1;
  const out = await session.run({ pixel_values: new ort.Tensor("float32", input, [1, 3, SIDE, SIDE]) }, ["pooler_output"]);
  const v = Float32Array.from(await out.pooler_output.getData());
  const length = Math.hypot(...v);
  return v.map((x) => x / length);
}
const alike = (a, b) => a.reduce((sum, x, i) => sum + x * b[i], 0);
/** Is it this word, rather than any other word we know, a hand, a person or a room? */
function matches({ words, vector }, seen, ask) {
  const learned = Object.keys(words.examples).indexOf(ask);
  if (learned >= 0) return alike(seen, vector(words.rows.length + learned)) >= words.examples[ask];
  // A glass of tea is also a glass: these do not compete.
  const same = words.alike.find((g) => g.includes(ask)) ?? [];
  const mine = words.rows.indexOf(ask);
  if (mine < 0) return false;
  const score = words.rows.map((w, i) => (w !== ask && same.includes(w) ? -Infinity : words.scale * alike(seen, vector(i))));
  return 1 / score.reduce((sum, x) => sum + Math.exp(x - score[mine]), 0) >= SURE;
}
// One at a time: two runs together freeze the engine without any error.
let line = Promise.resolve();
self.onmessage = ({ data }) => (line = line.then(() => answer(data)));
async function answer({ n, picture, ask, test }) {
  try {
    const eyes = await ready;
    if (!eyes) return postMessage({ n, error: "no graphics chip", unable: true });
    // The first runs prepare the chip: only the last one tells the real speed.
    let ms = 0;
    for (let i = 0; i < (test ? 3 : 1); i++) {
      const t = performance.now();
      const seen = await read(eyes.session, picture);
      ms = performance.now() - t;
      if (ask) return postMessage({ n, yes: matches(eyes, seen, ask), ms });
    }
    postMessage({ n, ms });
  } catch (e) {
    postMessage({ n, error: String(e) });
  } finally {
    picture?.close();
  }
}
