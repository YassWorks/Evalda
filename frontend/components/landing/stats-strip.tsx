import type { CompetitionConfig } from "@/lib/competition";

export function StatsStrip({ config }: { config: CompetitionConfig }) {
  const STATS = config.landing.stats;
  return (
    <section className="w-full border-y bg-muted/30">
      <div className="max-w-5xl mx-auto px-5 py-6 grid grid-cols-3 gap-4">
        {STATS.map((s) => (
          <div key={s.label} className="flex flex-col items-center gap-1.5 text-center">
            <s.icon className="h-4 w-4 text-evalda-teal" />
            <span className="text-lg sm:text-xl font-bold tracking-tight">{s.value}</span>
            <span className="text-[11px] sm:text-xs text-muted-foreground uppercase tracking-wider">{s.label}</span>
          </div>
        ))}
      </div>
    </section>
  );
}
