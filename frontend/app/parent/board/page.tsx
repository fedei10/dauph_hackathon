"use client";
import { MiniPic, Page, Row } from "@/components/ui";
import { count } from "@/lib/report";
import { useApp } from "@/lib/store";
import { word } from "@/lib/words";

export default function Board() {
  const { child, hidden, custom, photos, routines } = useApp();
  const g = child!.gender;
  const pic = (id: string) => <MiniPic src={word(id, g).img} />;
  return (
    <Page title="اللوحة">
      <div className="flex flex-col divide-y-2 divide-ink/15">
        <Row href="/parent/board/words" lead={pic("hello")} title="الكلمات الظاهرة" sub={hidden.length ? `${hidden.length} مخبّيين` : "الكلّ ظاهرين"} />
        <Row href="/parent/board/mine" lead={pic("more")} title="كلمات من عندي" sub={custom.length ? count(custom.length, "كلمة وحدة", "زوز كلمات", "كلمات") : "زيد أسامي وحاجات يحبّهم"} />
        <Row href="/parent/board/photos" lead={pic("home")} title="تصاور الدار" sub={photos.length ? count(photos.length, "تصويرة وحدة", "زوز تصاور", "تصاور") : "صوّر الكوجينة وحطّ عليها الكلمات"} />
        <Row href="/parent/board/routines" lead={pic("wake")} title="النهار خطوة بخطوة" sub={routines.map((r) => r.title).join("، ")} />
      </div>
    </Page>
  );
}
