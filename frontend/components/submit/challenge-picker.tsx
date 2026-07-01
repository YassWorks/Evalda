"use client";

import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Rocket, Terminal, Gauge, Clock, Hourglass } from "lucide-react";
import { getVm, getMlopsCatalog } from "@/lib/actions/mlops";
import { challengePath } from "@/lib/mlops/challenges";
import { challengeIcon } from "@/lib/mlops/icons";
import type { GatedCatalog, GatedChallenge, VisibleState } from "@/lib/mlops/types";
import { Countdown } from "@/components/mlops/countdown";
import {
  StatusLed,
  VM_STATUS,
  type VmStatus,
} from "@/components/mlops/challenge-card";

const STEPS = [
  {
    icon: Rocket,
    title: "Launch",
    body: "Spin up a dedicated VM provisioned just for the challenge.",
  },
  {
    icon: Terminal,
    title: "Build",
    body: "SSH in and build your serving solution however you like.",
  },
  {
    icon: Gauge,
    title: "Submit",
    body: "Benchmark your endpoint live and score points.",
  },
];

function WindowBadge({ state }: { state: VisibleState }) {
  if (state === "active")
    return (
      <span className="font-mono text-[10px] uppercase tracking-wider text-evalda-teal">
        Live now
      </span>
    );
  if (state === "closed")
    return (
      <span className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
        Window closed
      </span>
    );
  return null;
}

function ChallengeTile({ entry }: { entry: GatedChallenge }) {
  const { meta, state, closesAt } = entry;
  const { slug, title, description, points, tag, iconName } = meta;
  const Icon = challengeIcon(iconName);
  const { data: vm } = useQuery({
    queryKey: ["mlops-vm", slug],
    queryFn: () => getVm(slug),
  });
  const status = (vm?.status ?? "none") as VmStatus;

  return (
    <Link
      href={challengePath(slug)}
      className="group flex flex-col gap-4 rounded-xl border border-border bg-card p-5 transition-all duration-200 hover:-translate-y-0.5 hover:border-evalda-teal/50"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex h-10 w-10 items-center justify-center rounded-lg border border-evalda-teal/30 bg-evalda-teal/[0.06] text-evalda-teal">
          <Icon className="h-5 w-5" />
        </div>
        <span className="flex items-center gap-1.5 font-mono text-[11px] uppercase tracking-wider text-muted-foreground">
          <StatusLed status={status} />
          {VM_STATUS[status]?.label ?? VM_STATUS.none.label}
        </span>
      </div>

      <div className="space-y-1.5">
        <div className="flex items-center gap-2">
          {tag && (
            <span className="font-mono text-[10px] uppercase tracking-[0.2em] text-evalda-teal">
              {tag}
            </span>
          )}
          <WindowBadge state={state} />
        </div>
        <h3 className="text-lg font-bold leading-tight tracking-tight">{title}</h3>
        <p className="text-sm leading-relaxed text-muted-foreground">{description}</p>
      </div>

      <div className="mt-auto flex items-center justify-between border-t border-border pt-4">
        <span className="font-mono text-sm font-semibold tabular-nums">
          {points}
          <span className="ml-1 text-xs font-normal text-muted-foreground">pts</span>
        </span>
        {state === "active" && closesAt !== null ? (
          <span className="inline-flex items-center gap-1.5 font-mono text-xs text-muted-foreground">
            <Clock className="h-3.5 w-3.5" />
            <Countdown to={closesAt} className="tabular-nums text-foreground" />
          </span>
        ) : (
          <span className="inline-flex items-center gap-1 text-sm font-medium text-evalda-teal">
            Open
            <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-1" />
          </span>
        )}
      </div>
    </Link>
  );
}

// Shown during a grace gap (or before the first window) when no challenge is open yet.
// Carries only a timestamp — never the next challenge's identity.
function NextChallengeBanner({ at, onUnlock }: { at: number; onUnlock: () => void }) {
  return (
    <div className="mt-10 flex flex-col items-center gap-3 rounded-xl border border-dashed border-border bg-card/50 px-6 py-10 text-center">
      <div className="flex h-12 w-12 items-center justify-center rounded-full border border-evalda-teal/30 bg-evalda-teal/[0.06] text-evalda-teal">
        <Hourglass className="h-5 w-5" />
      </div>
      <p className="font-mono text-xs uppercase tracking-[0.2em] text-muted-foreground">
        Next challenge unlocks in
      </p>
      <Countdown
        to={at}
        onDone={onUnlock}
        className="text-3xl font-bold tabular-nums tracking-tight text-foreground sm:text-4xl"
      />
      <p className="flex items-center gap-1.5 text-sm text-muted-foreground">
        <Clock className="h-3.5 w-3.5" />
        Sit tight, the next challenge appears here automatically.
      </p>
    </div>
  );
}

export function ChallengePicker({ initial }: { initial: GatedCatalog }) {
  const queryClient = useQueryClient();
  // Server-gated: the query only ever returns visible challenges. initialData is the
  // server-rendered gate result, so the first paint is already correct (no leak, no blink),
  // and the poll picks up window flips. When the countdown hits zero we refetch so the
  // freshly-opened challenge appears.
  const { data } = useQuery({
    queryKey: ["mlops-catalog"],
    queryFn: getMlopsCatalog,
    initialData: initial,
    refetchInterval: 20_000,
  });

  const showCountdown = !data.active && data.nextOpensAt !== null;

  return (
    <div className="mx-auto w-full max-w-3xl pb-32">
      <header className="space-y-2">
        <p className="font-mono text-xs uppercase tracking-[0.2em] text-evalda-teal">
          MLOps Challenge
        </p>
        <h1 className="text-4xl font-bold tracking-tight sm:text-5xl">Challenges</h1>
        <p className="max-w-xl text-base leading-relaxed text-muted-foreground">
          Challenges unlock one at a time. Spin up a dedicated VM for the open challenge,
          build your solution over SSH, and submit when you&apos;re ready to be benchmarked
          in real time.
        </p>
      </header>

      <ol className="mt-8 grid gap-px overflow-hidden rounded-xl border border-border bg-border sm:grid-cols-3">
        {STEPS.map((s, i) => (
          <li key={s.title} className="flex flex-col gap-2 bg-card p-5">
            <div className="flex items-center gap-2">
              <span className="font-mono text-xs text-muted-foreground">
                {String(i + 1).padStart(2, "0")}
              </span>
              <s.icon className="h-4 w-4 text-evalda-teal" />
            </div>
            <h2 className="text-sm font-semibold">{s.title}</h2>
            <p className="text-xs leading-relaxed text-muted-foreground">{s.body}</p>
          </li>
        ))}
      </ol>

      {showCountdown && data.nextOpensAt !== null && (
        <NextChallengeBanner
          at={data.nextOpensAt}
          onUnlock={() =>
            queryClient.invalidateQueries({ queryKey: ["mlops-catalog"] })
          }
        />
      )}

      {data.challenges.length > 0 && (
        <div className="mt-10 grid gap-4 sm:grid-cols-2">
          {data.challenges.map((entry) => (
            <ChallengeTile key={entry.meta.slug} entry={entry} />
          ))}
        </div>
      )}
    </div>
  );
}
