import { AppLayoutWrapper } from "@/components/layout/app-layout-wrapper";

export default function MlopsLeaderboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <AppLayoutWrapper competition="mlops">{children}</AppLayoutWrapper>;
}
