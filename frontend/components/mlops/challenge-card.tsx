"use client";

import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  Loader2,
  Download,
  Copy,
  Clock,
  Lock,
  Play,
  CheckCircle2,
  XCircle,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Progress } from "@/components/ui/progress";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { cn } from "@/lib/utils";
import { createClient } from "@/lib/supabase/client";
import { useMlopsStream } from "@/hooks/use-mlops-stream";
import { GradeMetrics } from "@/components/mlops/grade-metrics";
import { challengeIcon } from "@/lib/mlops/icons";
import { Countdown } from "@/components/mlops/countdown";
import type { ChallengeMeta, VisibleState } from "@/lib/mlops/types";
import {
  launchVm,
  getVm,
  submitMlops,
  getMlopsRemaining,
  getMyMlopsSubmissions,
} from "@/lib/actions/mlops";

export type VmStatus =
  | "none"
  | "provisioning"
  | "running"
  | "terminated"
  | "error";

// Single source of truth for how a VM status reads across the rail and the card.
export const VM_STATUS: Record<
  VmStatus,
  { label: string; dot: string; pulse: boolean }
> = {
  none: { label: "Not launched", dot: "bg-muted-foreground/40", pulse: false },
  provisioning: { label: "Provisioning", dot: "bg-amber-500", pulse: true },
  running: { label: "Running", dot: "bg-green-500", pulse: true },
  terminated: { label: "Terminated", dot: "bg-destructive", pulse: false },
  error: { label: "Error", dot: "bg-destructive", pulse: false },
};

export function StatusLed({ status }: { status: VmStatus }) {
  const { dot, pulse } = VM_STATUS[status] ?? VM_STATUS.none;
  return (
    <span className="relative flex h-2.5 w-2.5 shrink-0">
      {pulse && (
        <span
          className={`absolute inline-flex h-full w-full animate-ping rounded-full opacity-60 ${dot}`}
        />
      )}
      <span className={`relative inline-flex h-2.5 w-2.5 rounded-full ${dot}`} />
    </span>
  );
}

const INFLIGHT_SUB = new Set(["pending", "grading"]);

// A failed provision is reclaimed by the backend, but the delete can lag the error frame
// (or fail), leaving the row stuck at "provisioning" while Redis replays the error on every
// reconnect. We remember the dead vm id client-side so the card lets go of it for good:
// button back, no reconnect — keyed by id so a fresh launch isn't suppressed.
const failKey = (slug: string) => `mlops:failed-vm:${slug}`;
function readFailedVm(slug: string): string | null {
  if (typeof window === "undefined") return null;
  try {
    return localStorage.getItem(failKey(slug));
  } catch {
    return null;
  }
}
function markFailedVm(slug: string, vmId: string | null) {
  if (typeof window === "undefined") return;
  try {
    if (vmId) localStorage.setItem(failKey(slug), vmId);
    else localStorage.removeItem(failKey(slug));
  } catch {
    /* storage unavailable — degrade to in-session only */
  }
}

async function getToken(): Promise<string> {
  const supabase = createClient();
  const { data } = await supabase.auth.getSession();
  const token = data.session?.access_token;
  if (!token) throw new Error("Not authenticated");
  return token;
}

function copy(text: string, label: string) {
  navigator.clipboard.writeText(text);
  toast.success(`${label} copied`);
}

function downloadKey(key: string, slug: string) {
  const blob = new Blob([key], { type: "application/x-pem-file" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${slug}-key.pem`;
  a.click();
  URL.revokeObjectURL(url);
}

function TtlCountdown({ expiresAt }: { expiresAt: string }) {
  const [left, setLeft] = useState(() => +new Date(expiresAt) - Date.now());
  useEffect(() => {
    const t = setInterval(() => setLeft(+new Date(expiresAt) - Date.now()), 1000);
    return () => clearInterval(t);
  }, [expiresAt]);

  if (left <= 0) return <span className="text-destructive">expired</span>;
  const h = Math.floor(left / 3.6e6);
  const m = Math.floor((left % 3.6e6) / 6e4);
  const s = Math.floor((left % 6e4) / 1000);
  return (
    <span className="tabular-nums">
      {h}h {m}m {s}s
    </span>
  );
}

// Small uppercase mono label that anchors the editorial / control-panel hierarchy.
function Eyebrow({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <span
      className={cn(
        "font-mono text-[10px] uppercase tracking-[0.15em] text-muted-foreground",
        className,
      )}
    >
      {children}
    </span>
  );
}

function CredRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-3 py-2">
      <Eyebrow className="shrink-0">{label}</Eyebrow>
      <div className="flex min-w-0 items-center gap-1.5">
        <code className="truncate font-mono text-xs text-foreground">{value}</code>
        <Button
          variant="ghost"
          size="icon"
          className="h-7 w-7 shrink-0 text-muted-foreground hover:text-foreground"
          onClick={() => copy(value, label)}
          aria-label={`Copy ${label}`}
        >
          <Copy className="h-3.5 w-3.5" />
        </Button>
      </div>
    </div>
  );
}

export function ChallengeCard({
  challenge,
  windowState = "open",
  closesAt = null,
}: {
  challenge: ChallengeMeta;
  windowState?: VisibleState;
  closesAt?: number | null;
}) {
  const { slug, title, description, points, tag } = challenge;
  const Icon = challengeIcon(challenge.iconName);
  const launchable = windowState === "open" || windowState === "active";
  const queryClient = useQueryClient();
  const vmStream = useMlopsStream("vm");
  const gradeStream = useMlopsStream("verdict");
  const resumedRef = useRef(false);

  const vmQuery = useQuery({
    queryKey: ["mlops-vm", slug],
    queryFn: () => getVm(slug),
  });
  const vm = vmQuery.data ?? null;
  const [failedVmId, setFailedVmId] = useState<string | null>(null);
  useEffect(() => setFailedVmId(readFailedVm(slug)), [slug]);
  const provisionFailed =
    !!vm && vm.status === "provisioning" && failedVmId === vm.id;
  // Treat a reclaimed/dead provision as "not launched" so the launch button returns.
  const status: VmStatus = provisionFailed ? "none" : vm?.status ?? "none";

  const remainingQuery = useQuery({
    queryKey: ["mlops-remaining", slug],
    queryFn: () => getMlopsRemaining(slug),
    enabled: status === "running",
  });
  const remaining = remainingQuery.data?.remaining ?? 0;

  // Resume the live provisioning / grading streams after a page reload — no polling.
  useEffect(() => {
    if (resumedRef.current || vmQuery.isPending) return;
    resumedRef.current = true;
    (async () => {
      if (vm?.status === "provisioning" && readFailedVm(slug) !== vm.id) {
        vmStream.connect(vm.id, await getToken());
      }
      const subs = await getMyMlopsSubmissions().catch(() => []);
      const inflight = subs.find(
        (s) => s.challenge === slug && INFLIGHT_SUB.has(s.status),
      );
      if (inflight) gradeStream.connect(inflight.id, await getToken());
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [vmQuery.isPending]);

  // VM stream reached a terminal state → refetch the row (running brings the SSH key;
  // error means the row was reclaimed and the slot freed for a relaunch).
  const vmStreamStatus = vmStream.data?.status;
  useEffect(() => {
    if (!vmStreamStatus || vmStream.isStreaming) return;
    if (vmStreamStatus === "running") {
      queryClient.invalidateQueries({ queryKey: ["mlops-vm", slug] });
    } else if (vmStreamStatus === "error") {
      // mark the vm dead so we stop reconnecting/refetching it across reloads.
      markFailedVm(slug, vm?.id ?? null);
      setFailedVmId(vm?.id ?? null);
      toast.error("Provisioning failed", {
        description: "Something broke on our side, you can launch again.",
      });
      queryClient.invalidateQueries({ queryKey: ["mlops-vm", slug] });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [vmStreamStatus, vmStream.isStreaming]);

  // Grade stream reached a terminal state → refresh quota + history.
  const gradeStatus = gradeStream.data?.status;
  useEffect(() => {
    if (!gradeStatus || gradeStream.isStreaming) return;
    queryClient.invalidateQueries({ queryKey: ["mlops-remaining", slug] });
    queryClient.invalidateQueries({ queryKey: ["mlops-team-submissions"] });
    if (gradeStatus === "graded") {
      toast.success(`Graded: ${gradeStream.data?.score ?? "?"} pts`);
    } else if (gradeStatus === "error" || gradeStatus === "grader_error") {
      toast.error("Grading failed on our side, this attempt is free.");
    } else {
      toast.warning(`Submission scored 0 (${gradeStatus}).`);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [gradeStatus, gradeStream.isStreaming]);

  const launch = useMutation({
    mutationFn: async () => {
      markFailedVm(slug, null);
      setFailedVmId(null);
      const res = await launchVm(slug);
      vmStream.connect(res.vm_id, await getToken());
      return res;
    },
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: ["mlops-vm", slug] }),
    onError: (e: Error) => toast.error("Launch failed", { description: e.message }),
  });

  const submit = useMutation({
    mutationFn: async () => {
      const res = await submitMlops(slug);
      gradeStream.connect(res.submission_id, await getToken());
      return res;
    },
    onError: (e: Error) => toast.error("Submit failed", { description: e.message }),
  });

  const isProvisioning =
    status === "provisioning" || vmStream.isStreaming || launch.isPending;
  const isGrading = gradeStream.isStreaming || submit.isPending;

  return (
    <section className="overflow-hidden rounded-xl border border-border bg-card">
      {/* ── title bar ── */}
      <div className="flex items-center gap-3 border-b border-border px-5 py-3.5">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md border border-evalda-teal/30 bg-evalda-teal/[0.06] text-evalda-teal">
          <Icon className="h-4 w-4" />
        </div>
        <div className="min-w-0 flex-1">
          {tag && (
            <span className="font-mono text-[10px] uppercase tracking-[0.2em] text-evalda-teal">
              {tag}
            </span>
          )}
          <h2 className="truncate text-base font-bold leading-tight tracking-tight sm:text-lg">
            {title}
          </h2>
        </div>
        <span className="shrink-0 font-mono text-sm font-semibold tabular-nums">
          {points}
          <span className="ml-1 text-xs font-normal text-muted-foreground">pts</span>
        </span>
      </div>

      {/* ── time left in the challenge window (independent of any VM) ── */}
      {windowState === "active" && closesAt !== null && (
        <div className="flex items-center justify-between gap-2 border-b border-border bg-evalda-teal/[0.04] px-5 py-2">
          <span className="flex items-center gap-1.5 font-mono text-[11px] uppercase tracking-wider text-muted-foreground">
            <Clock className="h-3.5 w-3.5" />
            Challenge ends in
          </span>
          <Countdown
            to={closesAt}
            className="font-mono text-sm font-semibold tabular-nums text-foreground"
          />
        </div>
      )}

      {/* ── state body ── */}
      <div className="space-y-3 p-5">
        <p className="text-sm leading-relaxed text-muted-foreground">{description}</p>

        {/* ---- not launched, window closed: can't launch anymore ---- */}
        {status === "none" && !launchable && (
          <Alert>
            <Clock className="h-4 w-4" />
            <AlertDescription>
              This challenge&apos;s window has closed, so its VM can no longer be launched.
            </AlertDescription>
          </Alert>
        )}

        {/* ---- not launched ---- */}
        {status === "none" && launchable && (
          <AlertDialog>
            <AlertDialogTrigger asChild>
              <Button disabled={isProvisioning} className="ml-auto flex gap-2 text-white">
                {isProvisioning ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Play className="h-4 w-4" />
                )}
                Launch VM
              </Button>
            </AlertDialogTrigger>
            <AlertDialogContent>
              <AlertDialogHeader>
                <AlertDialogTitle>Launch this VM?</AlertDialogTitle>
                <AlertDialogDescription>
                  Read this before you commit, it only happens once.
                </AlertDialogDescription>
              </AlertDialogHeader>
              <ul className="divide-y divide-border rounded-lg border border-border">
                {[
                  {
                    k: "Dedicated VM",
                    v: "Provisioned just for this challenge, yours over SSH.",
                  },
                  {
                    k: "Runs this window",
                    v: "Your VM stays up until this challenge's window closes, then it's torn down.",
                  },
                  {
                    k: "One shot",
                    v: "It can't be regenerated. Make sure not to lose the original content.",
                    warn: true,
                  },
                ].map((row) => (
                  <li
                    key={row.k}
                    className="flex flex-col gap-1 px-4 py-3 sm:flex-row sm:items-baseline sm:gap-5"
                  >
                    <span
                      className={cn(
                        "font-mono text-[11px] uppercase tracking-[0.15em] sm:w-32 sm:shrink-0",
                        row.warn ? "text-destructive" : "text-foreground",
                      )}
                    >
                      {row.k}
                    </span>
                    <span className="text-sm leading-relaxed text-muted-foreground">
                      {row.v}
                    </span>
                  </li>
                ))}
              </ul>
              <AlertDialogFooter>
                <AlertDialogCancel>Cancel</AlertDialogCancel>
                <AlertDialogAction
                  onClick={() => launch.mutate()}
                  className="text-white"
                >
                  Launch VM
                </AlertDialogAction>
              </AlertDialogFooter>
            </AlertDialogContent>
          </AlertDialog>
        )}

        {/* ---- provisioning ---- */}
        {status === "provisioning" && (
          <div className="space-y-3">
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin text-evalda-teal" />
              {vmStream.data?.message ?? "Provisioning your VM..."}
            </div>
            <Progress value={parseInt(vmStream.data?.progress ?? "20") || 20} />
          </div>
        )}

        {/* ---- running ---- */}
        {status === "running" && vm && (
          <div className="space-y-3">
            {/* telemetry — one dense line */}
            <div className="flex flex-wrap items-center gap-x-5 gap-y-2 border-y border-border py-2 font-mono text-xs">
              <span className="inline-flex items-center gap-1.5 uppercase tracking-wider text-green-600 dark:text-green-400">
                <StatusLed status="running" /> Running
              </span>
              {vm.expires_at && (
                <span className="inline-flex items-center gap-1.5 text-muted-foreground">
                  <Clock className="h-3.5 w-3.5" />
                  <TtlCountdown expiresAt={vm.expires_at} />
                </span>
              )}
              {remainingQuery.data && (
                <span className="text-muted-foreground">
                  <span className="uppercase tracking-wider">Attempts </span>
                  <span className="text-foreground">{remaining}</span>/{remainingQuery.data.max}
                </span>
              )}
            </div>

            {/* credentials manifest — key folded in as a row */}
            <div className="divide-y divide-border rounded-lg border border-border px-4">
              {vm.endpoint_url && <CredRow label="Endpoint" value={vm.endpoint_url} />}
              {vm.ssh_command && <CredRow label="SSH" value={vm.ssh_command} />}
              {vm.ssh_private_key && (
                <div className="flex items-center justify-between gap-3 py-2">
                  <Eyebrow className="shrink-0">Key</Eyebrow>
                  <Button
                    variant="ghost"
                    size="sm"
                    className="h-7 gap-1.5 px-2 text-xs text-muted-foreground hover:text-foreground"
                    onClick={() => downloadKey(vm.ssh_private_key!, slug)}
                  >
                    <Download className="h-3.5 w-3.5" /> key.pem
                  </Button>
                </div>
              )}
            </div>

            {/* action */}
            {isGrading ? (
              <div className="space-y-3">
                <div className="flex items-center gap-2 text-sm text-muted-foreground">
                  <Loader2 className="h-4 w-4 animate-spin text-evalda-teal" />
                  {gradeStream.data?.message ?? "Grading your endpoint..."}
                </div>
                <Progress value={parseInt(gradeStream.data?.progress ?? "10") || 10} />
              </div>
            ) : (
              <div className="flex items-center justify-between gap-3">
                {gradeStream.data ? (
                  <p
                    className={cn(
                      "flex items-center gap-2 text-sm font-semibold",
                      gradeStatus === "graded"
                        ? "text-green-600 dark:text-green-400"
                        : "text-destructive",
                    )}
                  >
                    {gradeStatus === "graded" ? (
                      <CheckCircle2 className="h-4 w-4" />
                    ) : (
                      <XCircle className="h-4 w-4" />
                    )}
                    {gradeStatus === "graded"
                      ? `Scored ${gradeStream.data.score} pts`
                      : `No score (${gradeStatus})`}
                  </p>
                ) : (
                  <span />
                )}
                <Button
                  onClick={() => submit.mutate()}
                  disabled={remaining === 0}
                  className="text-white"
                >
                  Submit for grading
                </Button>
              </div>
            )}

            {!isGrading && gradeStream.data && (
              <GradeMetrics m={gradeStream.data} challenge={slug} />
            )}
          </div>
        )}

        {/* ---- terminated ---- */}
        {status === "terminated" && (
          <Alert>
            <Lock className="h-4 w-4" />
            <AlertDescription>
              This challenge VM has been terminated and cannot be relaunched.
            </AlertDescription>
          </Alert>
        )}

        {status === "error" && (
          <Alert variant="destructive">
            <XCircle className="h-4 w-4" />
            <AlertDescription>
              This VM hit an error. Refresh to try launching again.
            </AlertDescription>
          </Alert>
        )}
      </div>
    </section>
  );
}
