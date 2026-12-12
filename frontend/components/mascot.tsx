import { cx, Pic } from "./ui";

/**
 * The fennec peeks from an edge of the screen. `within` is the width of the centred column it sits in,
 * so that on a tablet it still comes from the edge of the screen and not of the column.
 * It never goes on the talking board, next to a question, or over a button.
 */
export function Peek({ side, className, size = 190, within = 576 }: { side: "start" | "end"; className?: string; size?: number; within?: number }) {
  const inset = `calc(min(0px, (${within}px - 100vw) / 2) - ${Math.round(size * 0.42)}px)`;
  return (
    <div
      aria-hidden
      className={cx("pointer-events-none absolute", side === "start" ? "animate-peek-start" : "animate-peek-end", className)}
      style={side === "start" ? { insetInlineStart: inset } : { insetInlineEnd: inset }}
    >
      {/* Page is right-to-left: start = right edge. */}
      <Pic src="/assets/mascots/fahm/hello.svg" size={size} className={side === "start" ? "-rotate-12 -scale-x-100" : "rotate-12"} />
    </div>
  );
}
export function Cheer({ size = 210, mood = "well-done" }: { size?: number; mood?: "well-done" | "love" }) {
  return <Pic src={`/assets/mascots/fahm/${mood}.svg`} size={size} />;
}
