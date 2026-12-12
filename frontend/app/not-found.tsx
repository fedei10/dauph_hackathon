import { LinkBtn } from "@/components/ui";
export default function NotFound() {
  return (
    <main className="mx-auto flex min-h-dvh max-w-xl flex-col justify-center gap-5 px-6">
      <h1 className="text-2xl font-bold">الصفحة هاذي ما فمّاش</h1>
      <LinkBtn href="/">ارجع للدار</LinkBtn>
    </main>
  );
}
