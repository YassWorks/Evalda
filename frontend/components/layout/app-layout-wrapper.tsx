import { AppNav } from "@/components/layout/app-nav";
import type { CompetitionSlug } from "@/lib/competition";

export function AppLayoutWrapper({
  children,
  competition = "datasc",
}: {
  children: React.ReactNode;
  competition?: CompetitionSlug;
}) {
  return (
    <main className="flex flex-col items-center">
      <div className="flex-1 w-full flex flex-col gap-20 items-center">
        <AppNav competition={competition} />
        <div className="flex-1 flex flex-col gap-20 max-w-5xl p-5 w-full">
          {children}
        </div>
      </div>
    </main>
  );
}
