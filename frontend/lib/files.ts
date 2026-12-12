"use client";
/** Photos and downloaded voices, in IndexedDB on this device. */
function db(): Promise<IDBDatabase> {
  return new Promise((ok, no) => {
    const r = indexedDB.open("fahm", 1);
    r.onupgradeneeded = () => {
      r.result.createObjectStore("photos");
      r.result.createObjectStore("audio");
    };
    r.onsuccess = () => ok(r.result);
    r.onerror = () => no(r.error);
  });
}
type Box = "photos" | "audio";
async function run<T>(box: Box, mode: IDBTransactionMode, f: (s: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  const d = await db();
  try {
    return await new Promise<T>((ok, no) => {
      const r = f(d.transaction(box, mode).objectStore(box));
      r.onsuccess = () => ok(r.result);
      r.onerror = () => no(r.error);
    });
  } finally {
    d.close();
  }
}
export const putFile = (box: Box, key: string, blob: Blob) => run(box, "readwrite", (s) => s.put(blob, key));
export const getFile = (box: Box, key: string) => run<Blob | undefined>(box, "readonly", (s) => s.get(key));
export const dropFile = (box: Box, key: string) => run(box, "readwrite", (s) => s.delete(key));
export const clearFiles = async () => {
  await run("photos", "readwrite", (s) => s.clear());
  await run("audio", "readwrite", (s) => s.clear());
};

/** Makes a camera photo small enough to keep, and drops its location data. */
export async function shrink(file: File, max = 1400): Promise<Blob> {
  const bmp = await createImageBitmap(file);
  const k = Math.min(1, max / Math.max(bmp.width, bmp.height));
  const c = document.createElement("canvas");
  c.width = Math.round(bmp.width * k);
  c.height = Math.round(bmp.height * k);
  c.getContext("2d")!.drawImage(bmp, 0, 0, c.width, c.height);
  bmp.close();
  return new Promise((ok, no) => c.toBlob((b) => (b ? ok(b) : no(new Error("photo"))), "image/jpeg", 0.82));
}
