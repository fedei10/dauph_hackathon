"use client";
import { useAuth } from "@clerk/nextjs";
import { useEffect } from "react";
import manifest from "@/lib/audio-manifest.json";
import pictograms from "@/public/assets/pictograms/index.json";
import { activityAudioFiles } from "@/lib/activity-audio";
import { tryWide, visionFiles } from "@/lib/show";
import { setSpeechToken, VOICE } from "@/lib/speech";
import { sync } from "@/lib/sync";
import { getApp, update, useAppOrNull } from "@/lib/store";

/** Everything the child needs without internet. */
const offlineFiles = (camera: boolean, wide: boolean) => [
  "/",
  ...["", "/talk", "/day", "/play", "/stories", "/photos", "/speech-practice", "/live-coach"].map((p) => `/child${p}`),
  "/parent",
  ...["hello", "well-done", "love", "listen", "speak"].map((m) => `/assets/mascots/fahm/${m}.svg`),
  ...pictograms.flatMap((e) => e.files.map((f) => `/assets/pictograms/colour/${f}.svg`)),
  ...Object.values(manifest).map((f) => `/audio/${VOICE}/${f}.mp3`),
  ...(camera ? visionFiles(wide) : []),
  ...activityAudioFiles,
];

/** Background work: server sync when signed in and online, and the offline cache. */
export function Services() {
  const { isSignedIn, userId, getToken } = useAuth();
  const app = useAppOrNull();
  const hasChild = !!app?.child;
  const ownerId = app?.ownerId;
  // Someone else's account must never receive this child's data.
  const mine = !!userId && ownerId === userId;
  useEffect(() => setSpeechToken(getToken), [getToken]);
  useEffect(() => {
    if (userId && hasChild && !ownerId) update({ ownerId: userId });
  }, [userId, hasChild, ownerId]);
  useEffect(() => {
    if (!isSignedIn || !hasChild || !mine) return;
    const go = () => void (navigator.onLine && sync(getToken));
    go();
    const t = setInterval(go, 60_000);
    window.addEventListener("online", go);
    return () => {
      clearInterval(t);
      window.removeEventListener("online", go);
    };
  }, [isSignedIn, hasChild, mine, getToken]);
  const camera = !!app?.show.on;
  const wide = app?.show.wide;
  // Once, after the parent allows the camera: can this phone recognise more objects?
  useEffect(() => {
    if (!camera || getApp().show.wide !== undefined) return;
    return tryWide((able) => update((s) => ({ show: { ...s.show, wide: able } })));
  }, [camera]);
  useEffect(() => {
    if (process.env.NODE_ENV !== "production" || !hasChild || !("serviceWorker" in navigator)) return;
    navigator.serviceWorker
      .register("/sw.js")
      .then(() => navigator.serviceWorker.ready)
      .then((r) => r.active?.postMessage(offlineFiles(camera, !!wide)))
      .catch(() => undefined);
  }, [hasChild, camera, wide]);
  return null;
}
