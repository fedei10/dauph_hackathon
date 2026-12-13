import { Landing, landingMetadata } from "@/components/landing/landing";

export const metadata = landingMetadata("fr");

export default function Page() {
  return <Landing lang="fr" />;
}
