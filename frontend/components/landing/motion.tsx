"use client";
import { useEffect, useRef } from "react";

/**
 * Starts the movements of the landing page as it scrolls. Without JavaScript, or when the phone asks for less movement,
 * nothing is hidden and nothing moves: the page is complete as the server sends it.
 */
export function Motion() {
  const me = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    const page = me.current?.parentElement;
    if (!page || matchMedia("(prefers-reduced-motion: reduce)").matches || document.querySelector("[data-motion=off]")) return;
    const all = (name: string) => page.querySelectorAll<HTMLElement>(`[data-${name}]`);
    const below = (e: Element) => e.getBoundingClientRect().top > innerHeight * 0.9;

    // Once: text, cards, and the two small scenes (camera, AI plan).
    const once = new IntersectionObserver(
      (seen) =>
        seen.forEach((x) => {
          // Also what a jump to a section has already passed.
          if (!x.isIntersecting && x.boundingClientRect.top > 0) return;
          (x.target as HTMLElement).dataset.state = "in";
          once.unobserve(x.target);
        }),
      { rootMargin: "0px 0px -12% 0px" },
    );
    for (const e of [...all("rise"), ...all("play")]) {
      if (!below(e)) continue;
      e.dataset.state = "out";
      once.observe(e);
    }

    // Again and again: the fennec comes out when its edge is well in view, and hides when it nears the top or the bottom.
    const peek = (rootMargin: string) =>
      new IntersectionObserver((seen) => seen.forEach((x) => ((x.target as HTMLElement).dataset.state = x.isIntersecting ? "in" : "out")), { rootMargin });
    const low = peek("-18% 0px -14% 0px");
    const hero = peek("-38% 0px 0px 0px");
    all("peek").forEach((e) => ("early" in e.dataset ? hero : low).observe(e));
    return () => [once, low, hero].forEach((o) => o.disconnect());
  }, []);
  return <span ref={me} hidden />;
}
