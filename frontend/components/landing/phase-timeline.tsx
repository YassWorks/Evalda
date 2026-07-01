import type { CompetitionConfig } from "@/lib/competition";

export function PhaseTimeline({ config }: { config: CompetitionConfig }) {
  const phases = config.landing.phases;
  const cols = phases.length === 3 ? "md:grid-cols-3" : "md:grid-cols-2";

  return (
    <section className="w-full border-y bg-muted/20">
      <div className="max-w-5xl mx-auto px-5 py-16 sm:py-20">
        <div className="text-center mb-12">
          <h2 className="text-2xl sm:text-3xl font-bold tracking-tight">
            {config.landing.timelineTitle}
          </h2>
          <p className="text-muted-foreground mt-2 text-sm sm:text-base">
            {config.landing.timelineSubtitle}
          </p>
        </div>

        <div className={`relative grid ${cols} gap-6 md:gap-8`}>
          {/* Connector line (desktop, two-up only) */}
          {phases.length === 2 && (
            <div className="hidden md:block absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-12 h-px border-t-2 border-dashed border-evalda-teal/30" />
          )}

          {phases.map((phase, idx) => (
            <div key={idx} className="relative rounded-xl border bg-card p-6 sm:p-8">
              <div className="flex items-center gap-3 mb-4">
                <div className="flex h-10 w-10 items-center justify-center rounded-full bg-evalda-teal/10 text-evalda-teal font-bold text-sm border border-evalda-teal/20">
                  {idx + 1}
                </div>
                <div>
                  <h3 className="font-semibold">{phase.title}</h3>
                  <span className="text-xs text-muted-foreground">{phase.duration}</span>
                </div>
              </div>
              <ul className="space-y-2.5 text-sm text-muted-foreground">
                {phase.steps.map((step, i) => (
                  <li key={i} className="flex gap-2">
                    <step.icon className="h-4 w-4 text-evalda-teal shrink-0 mt-0.5" />
                    {step.text}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
