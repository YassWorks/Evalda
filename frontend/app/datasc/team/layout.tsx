import { AppLayoutWrapper } from "@/components/layout/app-layout-wrapper";

export default function TeamLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <AppLayoutWrapper competition="datasc">{children}</AppLayoutWrapper>;
}
