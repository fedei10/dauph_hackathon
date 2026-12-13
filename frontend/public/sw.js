// Keeps the app, its pictures and its voices usable without internet.
const CACHE = "fahm-4";
self.addEventListener("install", (e) => e.waitUntil(self.skipWaiting()));
self.addEventListener("activate", (e) =>
  e.waitUntil(
    caches.keys().then((k) => Promise.all(k.filter((x) => x.startsWith("fahm-") && x !== CACHE).map((x) => caches.delete(x)))).then(() => self.clients.claim()),
  ),
);
// The page sends the list of files to keep once the child is set up.
self.addEventListener("message", (e) => {
  if (!Array.isArray(e.data)) return;
  e.waitUntil(
    caches.open(CACHE).then(async (c) => {
      for (const url of e.data) {
        if (await c.match(url)) continue;
        await c.add(url).catch(() => undefined);
        // A page also needs its scripts and styles.
        const page = await c.match(url);
        if (!page?.headers.get("content-type")?.includes("text/html")) continue;
        const files = new Set((await page.text()).match(/\/_next\/static\/[^"'\\\s<>)]+/g) ?? []);
        for (const f of files) if (!(await c.match(f.split("?")[0]))) await c.add(f.split("?")[0]).catch(() => undefined);
      }
    }),
  );
});
const save = (req, res) => {
  if (res.ok && res.status === 200) {
    const copy = res.clone();
    caches.open(CACHE).then((c) => c.put(req, copy));
  }
  return res;
};
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.headers.has("Authorization") || url.pathname.startsWith("/api/")) return;
  if (e.request.method !== "GET" || url.origin !== location.origin) return;
  if (/^\/(assets|audio|_next\/static)\//.test(url.pathname)) {
    // Audio elements ask for byte ranges: always answer with the whole file.
    e.respondWith(caches.match(url.pathname).then((hit) => hit ?? fetch(url.pathname).then((r) => save(url.pathname, r))));
    return;
  }
  // Pages: network first, then the last copy seen.
  e.respondWith(fetch(e.request).then((r) => save(e.request, r)).catch(async () => {
    const cached = await caches.match(e.request, { ignoreVary: true });
    if (cached) return cached;
    // Next prefetches include a build-specific RSC query. A cached HTML
    // response lets Next fall back to a document navigation while offline.
    if (url.searchParams.has("_rsc") && /^\/child(\/|$)/.test(url.pathname)) {
      const html = await caches.match(url.pathname, { ignoreVary: true });
      if (html?.headers.get("content-type")?.includes("text/html")) return html;
    }
    return Response.error();
  }));
});
