// Recognises objects in the camera picture, away from the screen's own work.
// next.config.ts sends this file with a policy that only allows our own address: MediaPipe reports
// usage to Google and has no switch for it, so the browser refuses. Nothing leaves the phone.
const open = self.fetch.bind(self);
self.fetch = (url, init) => (new URL(url.url ?? url, location.href).origin === location.origin ? open(url, init) : Promise.reject(new TypeError("blocked")));
importScripts("/assets/vision/vision_bundle.js");

const detector = Vision.FilesetResolver.forVisionTasks("/assets/vision").then((files) =>
  Vision.ObjectDetector.createFromOptions(files, {
    baseOptions: { modelAssetPath: "/assets/vision/efficientdet_lite0.tflite" },
    runningMode: "IMAGE",
    scoreThreshold: 0.3,
    maxResults: 8,
  }),
);
// A child holds things very close, and the model misses what fills the picture: it also gets a smaller view.
const canvas = new OffscreenCanvas(640, 640);
const pen = canvas.getContext("2d", { willReadFrequently: true });
function view(picture, part) {
  const k = (640 * part) / Math.max(picture.width, picture.height);
  const [w, h] = [picture.width * k, picture.height * k];
  pen.fillStyle = "#808080";
  pen.fillRect(0, 0, 640, 640);
  pen.drawImage(picture, (640 - w) / 2, (640 - h) / 2, w, h);
  return canvas;
}
self.onmessage = async ({ data: { n, picture } }) => {
  try {
    const d = await detector;
    const seen = picture ? [1, 0.4].flatMap((part) => d.detect(view(picture, part)).detections.map((x) => ({ name: x.categories[0].categoryName, score: x.categories[0].score }))) : [];
    postMessage({ n, seen });
  } catch (e) {
    postMessage({ n, error: String(e) });
  } finally {
    picture?.close();
  }
};
