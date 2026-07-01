"use client";

import { useRouter } from "next/navigation";
import { Lock } from "lucide-react";
import { Countdown } from "@/components/mlops/countdown";

// Shown for a challenge whose window hasn't opened. Carries only the unlock timestamp,
// never any challenge content. When the countdown elapses we re-run the server gate
// (router.refresh), which then renders the real brief + VM controls.
export function LockedChallenge({ opensAt }: { opensAt: number | null }) {
  const router = useRouter();
  return (
    <div className="flex flex-col items-center gap-4 rounded-xl border border-dashed border-border bg-card/50 px-6 py-16 text-center">
      <div className="flex h-12 w-12 items-center justify-center rounded-full border border-border bg-muted/40 text-muted-foreground">
        <Lock className="h-5 w-5" />
      </div>
      <h2 className="text-xl font-bold tracking-tight">This challenge is locked</h2>
      <p className="max-w-md text-sm leading-relaxed text-muted-foreground">
        It unlocks when its window opens. The brief and your VM controls appear then.
      </p>
      {opensAt !== null && (
        <div className="mt-2 space-y-1">
          <p className="font-mono text-[10px] uppercase tracking-[0.2em] text-muted-foreground">
            Unlocks in
          </p>
          <Countdown
            to={opensAt}
            onDone={() => router.refresh()}
            className="text-3xl font-bold tabular-nums tracking-tight text-foreground"
          />
        </div>
      )}
    </div>
  );
}
