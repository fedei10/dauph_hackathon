import type { Metadata, Viewport } from "next";
import { Readex_Pro } from "next/font/google";
import { ClerkProvider } from "@clerk/nextjs";
import { Suspense } from "react";
import { Services } from "@/components/services";
import { TelemetryReporter } from "@/components/telemetry-reporter";
import { derja } from "@/lib/clerk-derja";
import "./globals.css";

const readex = Readex_Pro({ variable: "--font-readex", subsets: ["arabic", "latin"], weight: ["400", "600", "700"] });

export const metadata: Metadata = {
  title: "فهم",
  description: "لوحة كلام بالدارجة التونسية للصغار اللي يتكلّمو شويّة ولا ما يتكلّموش",
  appleWebApp: { capable: true, title: "فهم", statusBarStyle: "default" },
};
export const viewport: Viewport = { themeColor: "#FAF5EE", width: "device-width", initialScale: 1, viewportFit: "cover" };

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="aeb" dir="rtl" className={readex.variable}>
      <body>
        <TelemetryReporter />
        <ClerkProvider
          localization={derja}
          appearance={{ variables: { colorPrimary: "#1F2933", colorForeground: "#1F2933", borderRadius: "0.9rem", fontFamily: "var(--font-readex)" } }}
        >
          <Suspense>
            <Services />
          </Suspense>
          {/* Cuts the fennec at the edge of the screen. */}
          <div className="overflow-x-clip">{children}</div>
        </ClerkProvider>
      </body>
    </html>
  );
}
