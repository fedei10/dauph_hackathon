import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  /* config options here */
  cacheComponents: true,
  partialPrefetching: true,
  // The camera workers may only talk to this address. See public/assets/vision/worker.js.
  headers: async () => [{ source: "/assets/vision/:file(worker|wide).js", headers: [{ key: "Content-Security-Policy", value: "connect-src 'self'" }] }],
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
