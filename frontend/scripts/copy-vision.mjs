// Puts the camera game's files next to the app, so it works offline. Runs before dev and build.
import { createHash } from "node:crypto";
import { copyFileSync, existsSync, readFileSync, writeFileSync } from "node:fs";
const to = "public/assets/vision/";
for (const f of [
  "@mediapipe/tasks-vision/vision_bundle.js",
  "@mediapipe/tasks-vision/wasm/vision_wasm_internal.js",
  "@mediapipe/tasks-vision/wasm/vision_wasm_internal.wasm",
  "onnxruntime-web/dist/ort.webgpu.min.js",
  "onnxruntime-web/dist/ort-wasm-simd-threaded.asyncify.mjs",
  "onnxruntime-web/dist/ort-wasm-simd-threaded.asyncify.wasm",
])
  copyFileSync(`node_modules/${f}`, to + f.split("/").pop());

// 55 MB, too big for git: downloaded once, always the same version.
const MODEL = `${to}siglip_q4f16.onnx`;
const URL = "https://huggingface.co/Xenova/siglip-base-patch16-224/resolve/4649052661e53c7000355844105f8a1792088239/onnx/vision_model_q4f16.onnx";
const HASH = "c9eb383bddf748212d240d90ca765415137d7994c60dd8be97bdb3adad30c682";
const good = (data) => createHash("sha256").update(data).digest("hex") === HASH;
if (!existsSync(MODEL) || !good(readFileSync(MODEL)))
  try {
    console.log("Downloading the camera model (55 MB)…");
    const r = await fetch(URL);
    const data = Buffer.from(await r.arrayBuffer());
    if (!r.ok || !good(data)) throw new Error(`unexpected file (${r.status})`);
    writeFileSync(MODEL, data);
  } catch (e) {
    // The app still works: the camera game then only knows the small model's objects.
    console.warn("Camera model not downloaded:", e.message);
  }
