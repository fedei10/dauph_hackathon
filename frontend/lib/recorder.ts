"use client";
/** Microphone capture. The recording is uploaded as the browser made it (WebM/Opus, Ogg or
 *  MP4) and the server converts it with ffmpeg; the same blob plays back on the device. */
export type Recording = { audio: Blob; url: string };

export async function record(maxMs = 5000): Promise<{ stop: () => void; result: Promise<Recording> }> {
  // No auto gain: the server's too-quiet check should hear how loud the child really was.
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: false },
  });
  const rec = new MediaRecorder(stream);
  const chunks: Blob[] = [];
  rec.ondataavailable = (e) => {
    if (e.data.size) chunks.push(e.data);
  };
  const stop = () => {
    if (rec.state !== "inactive") rec.stop();
  };
  const timer = setTimeout(stop, maxMs);
  const result = new Promise<Recording>((resolve) => {
    rec.onstop = () => {
      clearTimeout(timer);
      stream.getTracks().forEach((t) => t.stop());
      const audio = new Blob(chunks, { type: rec.mimeType || "audio/webm" });
      resolve({ audio, url: URL.createObjectURL(audio) });
    };
  });
  rec.start();
  return { stop, result };
}
