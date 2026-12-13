"use client";
import { Icon, type IconName } from "@/components/icon";
import { Page, Row } from "@/components/ui";
import { useApp } from "@/lib/store";

export default function Settings() {
  const { child, show } = useApp();
  const rows: [string, IconName, string, string?][] = [
    ["child", "user", child!.name, "الاسم، العمر، كيفاش يتواصل"],
    ["health", "help", "الصحّة والصعوبات", "تقعد في التليفون هذا"],
    ["screen", "grid", "الشاشة واللعب", `${child!.grid} تصويرة`],
    ["speech", "mic", "نحكي مع فهم", "الموافقة على الحوار المباشر"],
    ["camera", "camera", "لعبة الكاميرا", show.on ? "محلولة" : "مسكّرة"],
    ["sounds", "sound", "الأصوات", "أصوات اللعب والموسيقى"],
    ["pin", "lock", "الكود"],
    ["account", "user", "الحساب"],
    ["privacy", "eye", "المعلومات متاعكم"],
    ["help", "help", "المعاونة"],
  ];
  return (
    <Page title="الإعدادات">
      <div className="flex flex-col divide-y-2 divide-ink/15">
        {rows.map(([href, icon, title, sub]) => (
          <Row key={href} href={href === "speech" ? "/parent/speech" : `/parent/settings/${href}`} title={title} sub={sub} lead={<Icon name={icon} />} />
        ))}
      </div>
    </Page>
  );
}
