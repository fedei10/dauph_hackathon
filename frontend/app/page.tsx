import { Landing, landingMetadata } from "@/components/landing/landing";
import { SkipForFamilies } from "@/components/landing/start";

export const metadata = landingMetadata("ar");

export default function Page() {
  return (
    <>
      <SkipForFamilies />
      <Landing lang="ar" />
    </>
  );
}
