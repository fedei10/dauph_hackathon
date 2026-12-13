"use client";
import { IconLink } from "./ui";
/** Top of a child's screen: way back, and nothing else to read. */
export function ChildBar({ back = "/child", label = "الدار", children }: { back?: string; label?: string; children?: React.ReactNode }) {
  return (
    <header className="flex h-16 shrink-0 items-center gap-3">
      <IconLink href={back} icon={back === "/child" ? "home" : "back"} label={label} sound="tap" className="size-14 border-3 border-ink bg-white" />
      <div className="flex-1">{children}</div>
    </header>
  );
}
