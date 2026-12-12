import { Gate } from "@/components/gate";
import { Ready } from "@/components/ready";
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <Ready>
      <Gate>{children}</Gate>
    </Ready>
  );
}
