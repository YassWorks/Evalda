import { AppLayoutWrapper } from "@/components/layout/app-layout-wrapper";

export default function MlopsFaqLayout({ children }: { children: React.ReactNode }) {
  return <AppLayoutWrapper competition="mlops">{children}</AppLayoutWrapper>;
}
