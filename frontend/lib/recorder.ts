"use client";

// Stop a hands-free turn after speech trails off. Only the recorder produces
// audio for the server. The level meter stays in this tab and is optional.
function watchSilence(stream: MediaStream, stop: () => void) {
  if (!window.AudioContext) return;
  const context = new AudioContext();
  const meter = context.createAnalyser();
  context.createMediaStreamSource(stream).connect(meter);
  const samples = new Float32Array(meter.fftSize);
  let voiced = 0;
  let lastVoice = 0;
  const timer = window.setInterval(() => {
    meter.getFloatTimeDomainData(samples);
    let energy = 0;
    for (const v of samples) energy += v * v;
    if (Math.sqrt(energy / samples.length) > 0.012) {
      voiced++;
      lastVoice = performance.now();
    } else if (voiced >= 3 && performance.now() - lastVoice >= 800) stop();
  }, 50);
  return () => {
    window.clearInterval(timer);
    void context.close();
  };
}

export async function record(maxMs = 5000, handsFree = false) {
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: false },
  });
  let unwatch: (() => void) | undefined;
  let timer: number;
  function release() {
    window.clearTimeout(timer);
    unwatch?.();
    stream.getTracks().forEach(track => track.stop());
  }
  try {
    const rec = new MediaRecorder(stream);
    const chunks: Blob[] = [];
    rec.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
    const stop = () => {
      if (rec.state !== "inactive") rec.stop();
    };
    const result = new Promise<Blob>((resolve, reject) => {
      rec.onerror = () => { release(); reject(new Error("Recording failed")); };
      rec.onstop = () => {
        release();
        resolve(new Blob(chunks, { type: rec.mimeType || "audio/webm" }));
      };
    });
    rec.start();
    timer = window.setTimeout(stop, maxMs);
    if (handsFree) {
      try { unwatch = watchSilence(stream, stop); } catch { /* The five-second limit still applies. */ }
    }
    return { stop, result };
  } catch (error) {
    release();
    throw error;
  }
}
