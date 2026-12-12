import type { MetadataRoute } from "next";
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "فهم",
    short_name: "فهم",
    description: "لوحة كلام بالدارجة التونسية للصغار اللي يتكلّمو شويّة ولا ما يتكلّموش",
    lang: "aeb",
    dir: "rtl",
    start_url: "/",
    display: "standalone",
    background_color: "#FAF5EE",
    theme_color: "#FAF5EE",
    icons: [
      { src: "/icon.svg", sizes: "any", type: "image/svg+xml" },
      { src: "/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
      { src: "/icon-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
