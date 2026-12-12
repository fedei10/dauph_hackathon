"use client";
import { useState } from "react";
import { makePin } from "@/lib/pin";
import type { Pin } from "@/lib/store";
import { cx } from "./ui";
import { Icon } from "./icon";

export function PinPad({ value, onChange, onFull, error, disabled }: { value: string; onChange: (v: string) => void; onFull: (v: string) => void; error?: string; disabled?: boolean }) {
  const press = (d: string) => {
    if (disabled || value.length >= 4) return;
    const next = value + d;
    onChange(next);
    if (next.length === 4) onFull(next);
  };
  const key = "press flex h-16 items-center justify-center rounded-2xl border-3 border-ink bg-white text-2xl font-bold shadow-hard-sm disabled:opacity-40";
  return (
    <div
      className="mx-auto w-full max-w-72 outline-none"
      tabIndex={-1}
      ref={(el) => el?.focus({ preventScroll: true })}
      onKeyDown={(e) => {
        if (/^\d$/.test(e.key)) press(e.key);
        else if (e.key === "Backspace") onChange(value.slice(0, -1));
      }}
    >
      <div className="flex justify-center gap-4" dir="ltr" role="status" aria-label={`${value.length} / 4`}>
        {[0, 1, 2, 3].map((i) => (
          <span key={i} className={cx("size-6 rounded-full border-3 border-ink", value.length > i && (error ? "bg-coral" : "bg-ink"))} />
        ))}
      </div>
      <p role="alert" className="flex min-h-12 items-center justify-center text-center text-[15px] font-semibold">
        {error}
      </p>
      <div className="grid grid-cols-3 gap-3" dir="ltr">
        {["1", "2", "3", "4", "5", "6", "7", "8", "9"].map((d) => (
          <button key={d} type="button" className={key} disabled={disabled} onClick={() => press(d)}>
            {d}
          </button>
        ))}
        <span />
        <button type="button" className={key} disabled={disabled} onClick={() => press("0")}>
          0
        </button>
        <button type="button" aria-label="امسح رقم" className="flex h-16 items-center justify-center" disabled={disabled} onClick={() => onChange(value.slice(0, -1))}>
          <Icon name="erase" size={28} />
        </button>
      </div>
    </div>
  );
}
/** Two entries of the same new PIN. */
export function NewPin({ onDone }: { onDone: (p: Pin) => void }) {
  const [first, setFirst] = useState("");
  const [value, setValue] = useState("");
  const [error, setError] = useState("");
  const full = async (v: string) => {
    if (!first) {
      if (/^(\d)\1{3}$/.test(v) || "0123456789".includes(v)) {
        setError("هذا ساهل برشا. اختار كود آخر.");
        setValue("");
        return;
      }
      setFirst(v);
      setError("");
      setValue("");
    } else if (v === first) onDone(await makePin(v));
    else {
      setFirst("");
      setValue("");
      setError("الزوز ما يتشابهوش. عاود من الأول.");
    }
  };
  return (
    <div className="flex flex-col gap-5">
      <p className="text-center text-lg font-semibold">{first ? "عاود اكتب نفس الكود" : "اكتب 4 أرقام"}</p>
      <PinPad value={value} error={error} onChange={(v) => (setValue(v), v && setError(""))} onFull={full} />
    </div>
  );
}
