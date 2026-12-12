import { Ready } from "@/components/ready";
export default function Layout({ children }: { children: React.ReactNode }) {
  return <Ready>{children}</Ready>;
}
