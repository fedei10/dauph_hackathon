import type { Metadata } from "next";
import { Setup } from "./setup";
export const metadata: Metadata = { title: "نحضّرو التطبيق · فهم" };
export default function Page() {
  return <Setup />;
}
