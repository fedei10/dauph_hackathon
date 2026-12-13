"use client";
import data from "@/public/assets/vision/words.json";
import pictograms from "@/public/assets/pictograms/index.json";
import type { AppState } from "./store";
/**
 * «ورّيني»: the child shows a real object to the camera and the phone recognises it.
 * The pictures are never saved or sent, and the camera only runs during a question.
 */

/** The small model works on every phone: our words, with the names it gives to the same object. */
const SMALL: Record<string, string[]> = {
  cup: ["cup", "wine glass"],
  teddy: ["teddy bear"],
  ball: ["sports ball"],
  apple: ["apple"],
  banana: ["banana"],
  orange: ["orange"],
  sandwich: ["sandwich", "hot dog"],
  pizza: ["pizza"],
};
/** The larger model needs a good graphics chip. Only words that passed the photo tests are asked. */
const WIDE = new Set([...data.ask, ...Object.keys(data.examples)]);
const path = (f: string) => `/assets/vision/${f}`;
const SMALL_FILES = ["worker.js", "vision_bundle.js", "vision_wasm_internal.js", "vision_wasm_internal.wasm", "efficientdet_lite0.tflite"].map(path);
const WIDE_FILES = ["wide.js", "ort.webgpu.min.js", "ort-wasm-simd-threaded.asyncify.mjs", "ort-wasm-simd-threaded.asyncify.wasm", "words.json", "words.bin", "siglip_q4f16.onnx"].map(path);
export const visionFiles = (wide: boolean) => (wide ? [...SMALL_FILES, ...WIDE_FILES] : SMALL_FILES);

/** Every object this phone can recognise. */
export const canShow = (wide?: boolean) => [...new Set([...Object.keys(SMALL), ...(wide ? WIDE : [])])];
const KINDS = [
  ["لعب", ["Toys and play", "School"]],
  ["ماكلة", ["Drinks", "Food", "Treats"]],
  ["غلّة وخضرة", ["Fruit", "Vegetables"]],
] as const;
/** The same, sorted for the parent's list. */
export const showKinds = (wide?: boolean) =>
  KINDS.map(([label, groups]) => ({ label, ids: pictograms.filter((e) => (groups as readonly string[]).includes(e.group) && canShow(wide).includes(e.id)).map((e) => e.id) }));
/** The objects at home that this phone can recognise. */
export const atHome = ({ words, wide }: AppState["show"]) => words.filter((w) => canShow(wide).includes(w));

const SURE = 0.45;
/** The object must stay in view this long, so that a wrong flash is never praised. */
const HOLD = 900;
const PATIENCE = 20_000;
/** Same, when the phone has not answered at all: loading the model counts here. */
const SILENCE = 40_000;
/** Slower than this per look, the larger model would keep the child waiting. */
const SLOW = 900;
/** The child holds the object in this part of the shorter side. */
export const FRAME = 0.75;

const camera = () => navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment", width: { ideal: 640 } }, audio: false });
const release = (s?: MediaStream) => s?.getTracks().forEach((t) => t.stop());
/** Asked from the adult's settings, so the child never meets the phone's question. */
export async function allowCamera() {
  try {
    release(await camera());
    return true;
  } catch {
    return false;
  }
}

// Kept between questions: loading a model takes a few seconds.
let sent = 0;
const workers: { small?: Worker; wide?: Worker } = {};
function loadEyes(kind: "small" | "wide") {
  const old = workers[kind];
  if (old) return old;
  const worker = (workers[kind] = new Worker(path(kind === "wide" ? "wide.js" : "worker.js")));
  worker.postMessage({ n: 0 });
  return worker;
}
export function closeEyes() {
  workers.small?.terminate();
  workers.wide?.terminate();
  delete workers.small;
  delete workers.wide;
}
/**
 * Downloads the larger model and tries it once. The answer is "no" from the moment the phone starts working,
 * so a phone that cannot take it does not try again each time the app opens. Without internet there is no answer.
 */
export function tryWide(answer: (able: boolean) => void) {
  const worker = new Worker(path("wide.js"));
  worker.onerror = () => worker.terminate();
  worker.onmessage = ({ data }: MessageEvent<{ loaded?: boolean; ms?: number; unable?: boolean }>) => {
    if (data.loaded || data.unable) answer(false);
    else if (data.ms !== undefined && data.ms < SLOW) answer(true);
    if (!data.loaded) worker.terminate();
  };
  worker.postMessage({ n: 0, test: true });
  return () => worker.terminate();
}

/** The part of the camera picture inside the frame the child sees. The video fills its box and is cut to fit. */
function framed(video: HTMLVideoElement): [number, number, number, number] {
  const { videoWidth: w, videoHeight: h, clientWidth, clientHeight } = video;
  const side = Math.round((FRAME * Math.min(clientWidth, clientHeight)) / Math.max(clientWidth / w, clientHeight / h));
  return [Math.round((w - side) / 2), Math.round((h - side) / 2), side, side];
}
/** Does this phone look for this word inside the frame? */
export const inFrame = (id: string, wide?: boolean) => !!wide && WIDE.has(id);

type On = { live: (mirror: boolean) => void; near: (yes: boolean) => void; found: () => void; stop: () => void };
/** Looks for one object until it is found, or gives up. Returns what stops it. */
export function look(video: HTMLVideoElement, id: string, wide: boolean, on: On) {
  const names = SMALL[id] ?? [];
  const first = sent;
  let stream: MediaStream | undefined;
  let over = false;
  let timer = 0;
  let patience = window.setTimeout(() => end(on.stop), SILENCE);
  let looking = false;
  let held = 0;
  let last = 0;
  const end = (then?: () => void) => {
    if (over) return;
    over = true;
    clearTimeout(timer);
    clearTimeout(patience);
    document.removeEventListener("visibilitychange", hide);
    eyes.onmessage = eyes.onerror = null;
    video.pause();
    release(stream);
    then?.();
  };
  const hide = () => document.hidden && end(on.stop);
  const next = async () => {
    try {
      const picture = await (wide ? createImageBitmap(video, ...framed(video)) : createImageBitmap(video));
      if (over) return picture.close();
      eyes.postMessage({ n: ++sent, picture, ask: id }, [picture]);
    } catch {
      timer = window.setTimeout(next, 200);
    }
  };
  const eyes = loadEyes(wide ? "wide" : "small");
  eyes.onerror = () => {
    closeEyes();
    end(on.stop);
  };
  eyes.onmessage = ({ data }: MessageEvent<{ n: number; seen?: { name: string; score: number }[]; yes?: boolean; error?: string }>) => {
    if (data.error) {
      closeEyes();
      return end(on.stop);
    }
    // A late answer about an older picture, or the model getting ready.
    if (!data.n || data.n !== sent || data.n <= first) return;
    if (!looking) {
      looking = true;
      clearTimeout(patience);
      patience = window.setTimeout(() => end(on.stop), PATIENCE);
    }
    const now = performance.now();
    const gap = Math.min(now - (last || now), 400);
    last = now;
    const yes = data.yes ?? !!data.seen?.some((x) => x.score >= SURE && names.includes(x.name));
    held = Math.max(0, held + (yes ? gap : -gap));
    on.near(yes);
    if (held >= HOLD) return end(on.found);
    timer = window.setTimeout(next, 100);
  };
  document.addEventListener("visibilitychange", hide);
  camera()
    .then(async (s) => {
      if (over) return release(s);
      stream = s;
      video.srcObject = s;
      await video.play();
      on.live(s.getVideoTracks()[0].getSettings().facingMode !== "environment");
      void next();
    })
    .catch(() => end(on.stop));
  return () => end();
}
