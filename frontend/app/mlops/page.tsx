import { AppNav } from "@/components/layout/app-nav";
import { HeroSection } from "@/components/landing/hero-section";
import { StatsStrip } from "@/components/landing/stats-strip";
import { FeatureCards } from "@/components/landing/feature-cards";
import { PhaseTimeline } from "@/components/landing/phase-timeline";
import { CTASection } from "@/components/landing/cta-section";
import { Footer } from "@/components/footer";
import { MLOPS_CONFIG } from "@/lib/competition";

export default function MlopsHome() {
  return (
    <>
      <main className="flex-1 w-full flex flex-col items-center">
        <AppNav showHomeLink={false} competition="mlops" />
        <HeroSection config={MLOPS_CONFIG} />
        <StatsStrip config={MLOPS_CONFIG} />
        <FeatureCards config={MLOPS_CONFIG} />
        <PhaseTimeline config={MLOPS_CONFIG} />
        <CTASection config={MLOPS_CONFIG} />
      </main>
      <Footer competition="mlops" />
    </>
  );
}
