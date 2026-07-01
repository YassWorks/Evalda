import { AppNav } from "@/components/layout/app-nav";
import { HeroSection } from "@/components/landing/hero-section";
import { StatsStrip } from "@/components/landing/stats-strip";
import { FeatureCards } from "@/components/landing/feature-cards";
import { PhaseTimeline } from "@/components/landing/phase-timeline";
import { CTASection } from "@/components/landing/cta-section";
import { Footer } from "@/components/footer";
import { DATASC_CONFIG } from "@/lib/competition";

export default function Home() {
  return (
    <>
      <main className="flex-1 w-full flex flex-col items-center">
        <AppNav showHomeLink={false} competition="datasc" />
        <HeroSection config={DATASC_CONFIG} />
        <StatsStrip config={DATASC_CONFIG} />
        <FeatureCards config={DATASC_CONFIG} />
        <PhaseTimeline config={DATASC_CONFIG} />
        <CTASection config={DATASC_CONFIG} />
      </main>
      <Footer competition="datasc" />
    </>
  );
}
