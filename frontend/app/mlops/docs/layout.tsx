import { AppNav } from "@/components/layout/app-nav";

export default function MlopsDocsLayout({ children }: { children: React.ReactNode }) {
  return (
    <main className="min-h-screen flex flex-col">
      <AppNav competition="mlops" />
      {children}
    </main>
  );
}
