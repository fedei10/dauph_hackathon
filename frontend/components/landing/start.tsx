"use client";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { LinkBtn } from "@/components/ui";
import { useAppOrNull } from "@/lib/store";

/** Opens the parent's questions, where they stopped if they had begun. */
export function Start({ label, resume, tone, className }: { label: string; resume: string; tone?: "main" | "sun" | "plain"; className?: string }) {
  const app = useAppOrNull();
  const begun = !app?.child && (app?.draft?.step ?? 0) > 0;
  return (
    <LinkBtn href="/setup" tone={tone} className={className}>
      {begun ? resume : label}
    </LinkBtn>
  );
}

/**
 * A family that has set the app up goes straight to the child's home: "/" is what the installed app opens.
 * The script does it before anything is drawn. A link to a section ("/#top", "/#questions") still shows the page.
 */
const SKIP = `try{if(!location.hash&&JSON.parse(localStorage.getItem("fahm.v1")||"{}").child)location.replace("/child")}catch{}`;
export function SkipForFamilies() {
  const app = useAppOrNull();
  const router = useRouter();
  const ready = !!app?.child;
  useEffect(() => {
    if (ready && !window.location.hash) router.replace("/child");
  }, [ready, router]);
  // Only the copy sent by the server has to run. On a move inside the site the effect above does the work.
  return <script type={typeof window === "undefined" ? "text/javascript" : "text/plain"} suppressHydrationWarning dangerouslySetInnerHTML={{ __html: SKIP }} />;
}
