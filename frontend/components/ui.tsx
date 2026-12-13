"use client";
import { useAuth } from "@clerk/nextjs";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { playTap } from "@/lib/activity-audio";
import Link from "next/link";
import type { ComponentProps, ReactNode } from "react";
import { Icon, type IconName } from "./icon";
import { TILE, type Word, type WordClass } from "@/lib/words";

export const cx = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(" ");

const TONE = { main: "bg-teal", sun: "bg-sun", plain: "bg-white", danger: "bg-coral-soft" };
type BtnProps = { tone?: keyof typeof TONE; icon?: IconName; children: ReactNode; className?: string };
const btn = (tone: keyof typeof TONE, className?: string) =>
  cx(
    "press inline-flex min-h-14 items-center justify-center gap-2.5 rounded-2xl border-3 border-ink px-5 text-center text-lg font-bold text-ink shadow-hard-sm",
    "disabled:border-dashed disabled:bg-transparent disabled:text-soft disabled:shadow-none",
    TONE[tone],
    className,
  );
export function Btn({ tone = "main", icon, children, className, ...p }: BtnProps & Omit<ComponentProps<"button">, "children">) {
  return (
    <button type="button" {...p} className={btn(tone, className)}>
      {icon && <Icon name={icon} />}
      {children}
    </button>
  );
}
export function LinkBtn({ tone = "main", icon, children, className, href, sound }: BtnProps & { href: string; sound?: "tap" | "select" }) {
  return (
    <Link href={href} onClick={sound ? () => playTap(sound) : undefined} className={btn(tone, className)}>
      {icon && <Icon name={icon} />}
      {children}
    </Link>
  );
}
/** Square button with only an icon. The label is read by screen readers. */
export function IconBtn({ icon, label, className, ...p }: { icon: IconName; label: string } & ComponentProps<"button">) {
  return (
    <button type="button" aria-label={label} title={label} {...p} className={cx("inline-flex size-12 shrink-0 items-center justify-center rounded-xl text-ink", className)}>
      <Icon name={icon} />
    </button>
  );
}
export function IconLink({ icon, label, href, className, sound }: { icon: IconName; label: string; href: string; className?: string; sound?: "tap" | "select" }) {
  return (
    <Link aria-label={label} title={label} href={href} onClick={sound ? () => playTap(sound) : undefined} className={cx("inline-flex size-12 shrink-0 items-center justify-center rounded-xl text-ink", className)}>
      <Icon name={icon} />
    </Link>
  );
}

type PicProps = { src: string; size?: number; className?: string; pictogramId?: string };

function PrivatePic({ id, ...props }: PicProps & { id: string }) {
  const { getToken, userId } = useAuth();
  const [image, setImage] = useState<{ owner: string; url: string }>();
  useEffect(() => {
    if (!userId) return;
    let live = true;
    let url: string | undefined;
    void api<Blob>(getToken, `/pictograms/${id}/image`).then((blob) => {
      if (!live) return;
      url = URL.createObjectURL(blob);
      setImage({ owner: userId, url });
    }).catch(() => undefined);
    return () => {
      live = false;
      if (url) URL.revokeObjectURL(url);
    };
  }, [getToken, id, userId]);
  return <Pic {...props} src={image && image.owner === userId ? image.url : props.src} />;
}

export function Pic({ src, size, className, pictogramId }: PicProps) {
  if (pictogramId) return <PrivatePic key={pictogramId} id={pictogramId} src={src} size={size} className={className} />;
  // eslint-disable-next-line @next/next/no-img-element
  return <img src={src} alt="" width={size} height={size} draggable={false} className={cx("pointer-events-none select-none object-contain", className)} />;
}

/** A word: picture and text on the colour of its kind. */
export function Tile({ word, on, size = "md", className, ...p }: { word: Word; on?: boolean; size?: "sm" | "md" | "lg" } & ComponentProps<"button">) {
  return (
    <button
      type="button"
      {...p}
      className={cx(
        "flex min-h-0 min-w-0 flex-col items-center justify-center overflow-hidden rounded-2xl border-3 border-ink p-1.5 text-ink transition-[scale] active:scale-95",
        on ? "bg-sun" : TILE[word.cls],
        className,
      )}
    >
      <Pic pictogramId={word.pictogramId} src={word.img} className="min-h-0 w-full flex-1" />
      <span className={cx("w-full shrink-0 truncate text-center font-bold leading-[1.600]", size === "lg" ? "text-2xl" : size === "sm" ? "text-[13px]" : "text-[17px] md:text-xl")}>
        {word.text}
      </span>
    </button>
  );
}
export function MiniPic({ src, cls, pictogramId, size = 52 }: PicProps & { cls?: WordClass }) {
  return (
    <span className={cx("inline-flex shrink-0 items-center justify-center rounded-xl", cls ? TILE[cls] : "bg-sun-soft")} style={{ width: size, height: size }}>
      <Pic pictogramId={pictogramId} src={src} size={size - 10} />
    </span>
  );
}

/** One answer in a list of choices. `multi` = several can be picked. */
export function Choice({ on, multi, children, sub, pic, onClick }: { on: boolean; multi?: boolean; children: ReactNode; sub?: ReactNode; pic?: ReactNode; onClick: () => void }) {
  return (
    <button
      type="button"
      role={multi ? "checkbox" : "radio"}
      aria-checked={on}
      onClick={onClick}
      className={cx("flex min-h-14 w-full items-center gap-3 rounded-2xl border-3 border-ink px-4 py-2 text-start", on ? "bg-sun" : "bg-white")}
    >
      {pic}
      <span className="flex-1">
        <span className="block text-lg font-semibold leading-relaxed">{children}</span>
        {sub && <span className={cx("block text-[15px] leading-relaxed", on ? "text-ink" : "text-soft")}>{sub}</span>}
      </span>
      <span className={cx("flex size-7 shrink-0 items-center justify-center border-3 border-ink", multi ? "rounded-lg" : "rounded-full", on ? "bg-ink text-white" : "bg-white")}>
        {on && <Icon name="check" size={18} />}
      </span>
    </button>
  );
}
export function Toggle({ on, onChange, label, sub }: { on: boolean; onChange: (v: boolean) => void; label: string; sub?: string }) {
  return (
    <button type="button" role="switch" aria-checked={on} onClick={() => onChange(!on)} className="flex min-h-14 w-full items-center gap-4 text-start">
      <span className="flex-1">
        <span className="block text-lg font-semibold leading-relaxed">{label}</span>
        {sub && <span className="block text-[15px] leading-relaxed text-soft">{sub}</span>}
      </span>
      <span className={cx("flex h-9 w-16 shrink-0 items-center rounded-full border-3 border-ink p-0.5", on ? "justify-end bg-teal" : "justify-start bg-white")}>
        <span className="size-6 rounded-full border-3 border-ink bg-white" />
      </span>
    </button>
  );
}
export function Field({ label, hint, ...p }: { label: string; hint?: string } & ComponentProps<"input">) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-lg font-semibold">{label}</span>
      <input {...p} className="h-14 w-full rounded-2xl border-3 border-ink bg-white px-4 text-lg placeholder:text-soft" />
      {hint && <span className="mt-1.5 block text-[15px] leading-relaxed text-soft">{hint}</span>}
    </label>
  );
}
export function Card({ children, className, tone = "bg-white" }: { children: ReactNode; className?: string; tone?: string }) {
  return <section className={cx("rounded-2xl border-3 border-ink p-4", tone, className)}>{children}</section>;
}
export function Note({ children, tone = "sky" }: { children: ReactNode; tone?: "sky" | "sun" | "coral" }) {
  return (
    <p role="status" className={cx("rounded-2xl px-4 py-3 text-[15px] leading-relaxed", { sky: "bg-sky-soft", sun: "bg-sun-soft", coral: "bg-coral-soft" }[tone])}>
      {children}
    </p>
  );
}
/** A row that opens another screen. */
export function Row({ href, title, sub, lead }: { href: string; title: string; sub?: string; lead?: ReactNode }) {
  return (
    <Link href={href} className="flex min-h-16 items-center gap-3 py-2">
      {lead}
      <span className="flex-1">
        <span className="block text-lg font-semibold leading-relaxed">{title}</span>
        {sub && <span className="block text-[15px] leading-relaxed text-soft">{sub}</span>}
      </span>
      <Icon name="go" />
    </Link>
  );
}

/** Adult page: title, scrolling content, action at the bottom. */
export function Page({ title, back, action, children }: { title: string; back?: string; action?: ReactNode; children: ReactNode }) {
  return (
    <main className="mx-auto flex min-h-[calc(100dvh-5rem)] w-full max-w-xl flex-col px-5">
      <header className="flex items-center gap-2 pt-5 pb-3">
        {back && <IconLink icon="back" label="ارجع" href={back} className="-ms-3" />}
        <h1 className="flex-1 text-2xl font-bold leading-normal">{title}</h1>
      </header>
      <div className="flex flex-1 flex-col gap-5 pb-6">{children}</div>
      {action && <div className="sticky bottom-0 flex flex-col gap-3 bg-paper pt-2 pb-6">{action}</div>}
    </main>
  );
}
export function H2({ children }: { children: ReactNode }) {
  return <h2 className="text-lg font-bold leading-relaxed">{children}</h2>;
}
