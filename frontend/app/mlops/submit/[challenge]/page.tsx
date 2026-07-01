import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { slugFromPath } from "@/lib/mlops/challenges";
import { getMlopsChallengeView } from "@/lib/actions/mlops";
import { ChallengeInfo } from "@/components/submit/challenge-info";
import { ChallengeCard } from "@/components/mlops/challenge-card";
import { LockedChallenge } from "@/components/submit/locked-challenge";

// Server-gated detail. The brief (ChallengeInfo) is a server component rendered ONLY when
// the challenge's window is open — an upcoming challenge's brief never reaches the client.
export default async function ChallengeDetailPage({
  params,
}: {
  params: Promise<{ challenge: string }>;
}) {
  const { challenge } = await params;
  const view = await getMlopsChallengeView(slugFromPath(challenge));
  if (view.kind === "notfound") notFound();

  return (
    <div className="mx-auto w-full max-w-6xl pb-32">
      <Link
        href="/mlops/submit"
        className="mb-6 inline-flex items-center gap-1.5 text-sm text-muted-foreground transition-colors hover:text-foreground"
      >
        <ArrowLeft className="h-4 w-4" /> All challenges
      </Link>

      {view.kind === "locked" ? (
        <LockedChallenge opensAt={view.opensAt} />
      ) : (
        <div className="grid gap-8 lg:grid-cols-2 lg:gap-12">
          <ChallengeInfo slug={view.meta.slug} />
          <div className="lg:sticky lg:top-6 lg:self-start">
            <ChallengeCard
              challenge={view.meta}
              windowState={view.state}
              closesAt={view.closesAt}
            />
          </div>
        </div>
      )}
    </div>
  );
}
