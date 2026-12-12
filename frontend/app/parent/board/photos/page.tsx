"use client";
import { useState } from "react";
import { PhotoView, usePhoto } from "@/components/photo-view";
import { PicturePicker } from "@/components/picture-picker";
import { Btn, Field, IconBtn, Note, Page } from "@/components/ui";
import { Icon } from "@/components/icon";
import { dropFile, putFile, shrink } from "@/lib/files";
import { uid, update, useApp, type PhotoBoard } from "@/lib/store";

export default function Photos() {
  const { photos } = useApp();
  const [open, setOpen] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [sure, setSure] = useState<string | null>(null);
  const board = photos.find((p) => p.id === open);
  if (board) return <Editor key={board.id} board={board} onClose={() => setOpen(null)} />;
  return (
    <Page title="تصاور الدار" back="/parent/board">
      <p className="text-lg leading-relaxed text-soft">صوّر بلاصة يعرفها، وحطّ الكلمات فوق الحاجات. التصاور تقعد في التليفون هذا.</p>
      {photos.length > 0 && (
        <ul className="divide-y-2 divide-ink/15">
          {photos.map((p) => (
            <li key={p.id} className="flex items-center gap-1 py-1">
              <button type="button" onClick={() => setOpen(p.id)} className="flex min-h-14 flex-1 items-center gap-3 text-start text-lg font-semibold">
                <Icon name="camera" /> {p.title}
              </button>
              <button
                type="button"
                className="flex min-h-12 items-center gap-2 px-2 font-semibold"
                aria-label={`امسح ${p.title}`}
                onClick={async () => {
                  if (sure !== p.id) return setSure(p.id);
                  await dropFile("photos", p.id).catch(() => undefined);
                  update({ photos: photos.filter((x) => x.id !== p.id) });
                }}
              >
                {sure === p.id && "متأكّد؟"}
                <Icon name="trash" />
              </button>
            </li>
          ))}
        </ul>
      )}
      {error && <Note tone="coral">{error}</Note>}
      <label className="press flex min-h-14 cursor-pointer items-center justify-center gap-2.5 rounded-2xl border-3 border-ink bg-teal px-5 text-lg font-bold shadow-hard-sm focus-within:outline-4 focus-within:outline-offset-3 focus-within:outline-[#2f6fd0]">
        <Icon name="camera" /> زيد تصويرة
        <input
          type="file"
          accept="image/*"
          className="sr-only"
          onChange={async (e) => {
            const file = e.target.files?.[0];
            e.target.value = "";
            if (!file) return;
            setError("");
            try {
              const id = uid();
              await putFile("photos", id, await shrink(file));
              update((s) => ({ photos: [...s.photos, { id, title: "الكوجينة", spots: [] }] }));
              setOpen(id);
            } catch {
              setError("ما نجمناش نحلّو التصويرة هاذي. جرّب وحدة أخرى.");
            }
          }}
        />
      </label>
    </Page>
  );
}

function Editor({ board, onClose }: { board: PhotoBoard; onClose: () => void }) {
  const { child } = useApp();
  const url = usePhoto(board.id);
  const [at, setAt] = useState<{ x: number; y: number } | null>(null);
  const [picked, setPicked] = useState<string | null>(null);
  const save = (change: Partial<PhotoBoard>) => update((s) => ({ photos: s.photos.map((p) => (p.id === board.id ? { ...p, ...change } : p)) }));
  const clamp = (n: number) => Math.min(90, Math.max(10, n));
  return (
    <main className="mx-auto flex min-h-[calc(100dvh-5rem)] max-w-xl flex-col gap-5 px-5 pt-5 pb-8">
      <header className="flex items-center gap-2">
        <IconBtn icon="back" label="ارجع" onClick={onClose} className="-ms-3" />
        <h1 className="flex-1 text-2xl font-bold">حطّ الكلمات</h1>
      </header>
      <Field label="شنوة البلاصة؟" value={board.title} maxLength={30} onChange={(e) => save({ title: e.target.value })} />
      <p className="text-lg text-soft">{at ? "اختار الكلمة" : "اضغط على حاجة في التصويرة."}</p>
      {url && (
        <div className="flex justify-center">
          <PhotoView url={url} spots={board.spots} gender={child!.gender} on={picked} onPlace={(x, y) => { setPicked(null); setAt({ x: clamp(x), y: clamp(y) }); }} onSpot={(s) => { setAt(null); setPicked(s.id); }} />
        </div>
      )}
      {at && (
        <PicturePicker
          gender={child!.gender}
          onPick={(word) => {
            save({ spots: [...board.spots, { id: uid(), word, ...at }] });
            setAt(null);
          }}
        />
      )}
      {picked && (
        <Btn
          tone="danger"
          icon="trash"
          onClick={() => {
            save({ spots: board.spots.filter((s) => s.id !== picked) });
            setPicked(null);
          }}
        >
          نحّي الكلمة هاذي
        </Btn>
      )}
      <div className="flex-1" />
      <Btn onClick={onClose}>حاضرة</Btn>
    </main>
  );
}
