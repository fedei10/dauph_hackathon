import { Landing, landingMetadata } from "@/components/landing/landing";

export const metadata = landingMetadata("en");

export default function Page() {
  return <Landing lang="en" />;
}
