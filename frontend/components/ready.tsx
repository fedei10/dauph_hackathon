"use client";
import { useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";
import { useAppOrNull } from "@/lib/store";

/** Shows a screen only once the saved data is read, and only when a child is set up. */
export function Ready({ children }: { children: ReactNode }) {
  const app = useAppOrNull();
  const router = useRouter();
  const missing = app !== null && !app.child;
  useEffect(() => {
    if (missing) router.replace("/");
  }, [missing, router]);
  if (!app?.child) return <div className="min-h-dvh" />;
  return <div data-motion={app.child.motion ? "on" : "off"}>{children}</div>;
}
