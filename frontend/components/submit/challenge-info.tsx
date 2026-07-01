import "server-only";

import {
  Database,
  CheckCircle2,
  RotateCcw,
  Gauge,
  Layers,
  Zap,
  Timer,
  Target,
  ShieldCheck,
  Workflow,
  PieChart,
  FileInput,
  Filter,
  type LucideIcon,
} from "lucide-react";
import { cn } from "@/lib/utils";

// ── shared primitives ──────────────────────────────────────────────────────

function Eyebrow({ children }: { children: React.ReactNode }) {
  return (
    <span className="font-mono text-[10px] uppercase tracking-[0.15em] text-evalda-teal">
      {children}
    </span>
  );
}

function Section({
  icon: Icon,
  eyebrow,
  title,
  children,
}: {
  icon: LucideIcon;
  eyebrow: string;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <section className="space-y-4">
      <div className="flex items-center gap-2.5">
        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-evalda-teal/30 bg-evalda-teal/[0.06] text-evalda-teal">
          <Icon className="h-4 w-4" />
        </div>
        <div className="space-y-0.5">
          <Eyebrow>{eyebrow}</Eyebrow>
          <h3 className="text-sm font-semibold leading-none">{title}</h3>
        </div>
      </div>
      {children}
    </section>
  );
}

function FactRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-baseline justify-between gap-3 py-2">
      <span className="font-mono text-[10px] uppercase tracking-[0.15em] text-muted-foreground">
        {label}
      </span>
      <span className="text-right text-sm font-medium">{value}</span>
    </div>
  );
}

function Pipeline({ steps }: { steps: { icon: LucideIcon; label: string; sub: string }[] }) {
  return (
    <ol className="relative space-y-3 pl-1">
      {steps.map((s, i) => (
        <li key={s.label} className="relative flex gap-3">
          {i < steps.length - 1 && (
            <span className="absolute left-[15px] top-8 h-[calc(100%-12px)] w-px bg-border" />
          )}
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-border bg-card text-muted-foreground">
            <s.icon className="h-3.5 w-3.5" />
          </div>
          <div className="pt-1">
            <p className="text-sm font-medium leading-none">{s.label}</p>
            <p className="mt-1 text-xs leading-relaxed text-muted-foreground">{s.sub}</p>
          </div>
        </li>
      ))}
    </ol>
  );
}

function Formula({ children }: { children: React.ReactNode }) {
  return (
    <div className="rounded-lg border border-evalda-teal/20 bg-evalda-teal/[0.04] p-3">
      <p className="font-mono text-xs leading-relaxed text-foreground">{children}</p>
    </div>
  );
}

function Tile({
  icon: Icon,
  label,
  desc,
}: {
  icon: LucideIcon;
  label: string;
  desc: string;
}) {
  return (
    <div className="rounded-lg border border-border bg-card p-3">
      <Icon className="h-4 w-4 text-evalda-teal" />
      <p className="mt-2 text-sm font-semibold leading-none">{label}</p>
      <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">{desc}</p>
    </div>
  );
}

// Escalating-load ladder: each bar a phase, load roughly doubling. Illustrative —
// the real ladder is seeded + identical for every team.
function PhaseLadder() {
  const phases = [1, 2, 3, 4, 5, 6];
  return (
    <div className="rounded-lg border border-border bg-card p-4">
      <div className="flex items-end justify-between gap-1.5">
        {phases.map((p) => (
          <div key={p} className="flex flex-1 flex-col items-center gap-1.5">
            <div
              className="w-full rounded-t bg-gradient-to-t from-evalda-teal/30 to-evalda-teal/70"
              style={{ height: `${16 + p * 16}px` }}
            />
            <span className="font-mono text-[10px] text-muted-foreground">{p}</span>
          </div>
        ))}
      </div>
      <p className="mt-3 text-xs leading-relaxed text-muted-foreground">
        Six escalating burst phases. Each wave fires more concurrent requests than the
        last, your score is the highest phase your stack clears, plus how far into the
        next one you get.
      </p>
    </div>
  );
}

// ── per-challenge content ───────────────────────────────────────────────────

function ServeSlaInfo() {
  return (
    <>
      <Section icon={Database} eyebrow="The model" title="HCT survival risk">
        <p className="text-sm leading-relaxed text-muted-foreground">
          You&apos;re handed a trained risk model for hematopoietic stem-cell transplant
          outcomes, a CatBoost + LightGBM blend that scores a patient&apos;s event-free
          survival risk from donor/recipient features. The modelling is done. Your job is
          to <span className="text-foreground">serve it</span>.
        </p>
        <div className="divide-y divide-border rounded-lg border border-border bg-card px-3">
          <FactRow label="Task" value="Per-row risk regression" />
          <FactRow label="Model" value="CatBoost cls × LightGBM reg" />
          <FactRow label="Input" value="~60 patient features" />
          <FactRow label="Output" value="One float risk score / row" />
        </div>
      </Section>

      <Section icon={Gauge} eyebrow="How it's scored" title="Correct first, then fast">
        <Pipeline
          steps={[
            {
              icon: CheckCircle2,
              label: "Readiness",
              sub: "The grader waits for /health to come up.",
            },
            {
              icon: Target,
              label: "Correctness gate",
              sub: "A batch is checked against exact ground truth. Wrong answers score zero, speed can't buy them back.",
            },
            {
              icon: Zap,
              label: "Sustained load",
              sub: "A window of concurrent traffic measures throughput, tail latency, and error rate.",
            },
          ]}
        />
        <div className="grid grid-cols-2 gap-2">
          <Tile icon={ShieldCheck} label="Correctness" desc="Every response must match the oracle." />
          <Tile icon={Zap} label="Throughput" desc="Requests served per second under load." />
          <Tile icon={Timer} label="Tail latency" desc="p99 latency, keep the slow tail short." />
          <Tile icon={Target} label="Reliability" desc="Errors and drops pull your score down." />
        </div>
        <Formula>
          score = correctness × throughput × latency × reliability × 1000
        </Formula>
      </Section>
    </>
  );
}

function ScaleOutInfo() {
  return (
    <>
      <Section icon={Database} eyebrow="The model" title="Pit-next-lap predictor">
        <p className="text-sm leading-relaxed text-muted-foreground">
          You get a deliberately <span className="text-foreground">naive</span> inference
          service for an F1 model that predicts whether a car pits on the next lap, it
          reloads the model every request and serves single-threaded. The model is given.
          The challenge is turning it into a stack that survives heavy, escalating load.
        </p>
        <div className="divide-y divide-border rounded-lg border border-border bg-card px-3">
          <FactRow label="Task" value="Optimize & scale serving" />
          <FactRow label="Model" value="5-fold bagged XGBoost" />
          <FactRow label="Goal" value="Batch · async · replicate" />
          <FactRow label="Ingress" value="One port, behind a balancer" />
        </div>
      </Section>

      <Section icon={Layers} eyebrow="How it's scored" title="Hold the ladder, stay consistent">
        <Pipeline
          steps={[
            {
              icon: RotateCcw,
              label: "Reset",
              sub: "Each grade starts from an empty shared ledger, all replicas must agree.",
            },
            {
              icon: Target,
              label: "Correctness gate",
              sub: "Predictions are checked against exact ground truth before load starts.",
            },
            {
              icon: Zap,
              label: "Escalating bursts",
              sub: "Waves of rising concurrency. A phase passes only if loss stays low AND the ledger stays consistent.",
            },
          ]}
        />
        <PhaseLadder />
        <div className="rounded-lg border border-border bg-card p-3">
          <p className="text-sm font-semibold leading-none">Shared ledger consistency</p>
          <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">
            Every request carries a versioned write. After each phase the grader queries
            for the merged state, last-writer-wins per key, and it must match exactly
            across however many replicas you ran. Scale out, but stay correct.
          </p>
        </div>
        <Formula>
          score = (highest phase passed + margin) ÷ 6 phases × 1000
        </Formula>
      </Section>
    </>
  );
}

function ToxicPieInfo() {
  return (
    <>
      <Section icon={Database} eyebrow="The model" title="Comment toxicity classifier">
        <p className="text-sm leading-relaxed text-muted-foreground">
          You&apos;re handed a trained <span className="text-foreground">NB-SVM</span>{" "}
          toxicity model, tf-idf features feeding six per-label classifiers, plus a
          half-built Airflow pipeline that&apos;s meant to score a batch of comments and roll
          them into a single toxicity distribution. The model is done. The pipeline is
          broken, and that&apos;s the job.
        </p>
        <div className="divide-y divide-border rounded-lg border border-border bg-card px-3">
          <FactRow label="Task" value="Fix & complete the pipeline" />
          <FactRow label="Model" value="tf-idf + 6× NB-SVM" />
          <FactRow label="Input" value="A batch of raw comments" />
          <FactRow label="Output" value="Class distribution (a pie)" />
        </div>
      </Section>

      <Section icon={Workflow} eyebrow="What you build" title="Make it run, and make it right">
        <p className="text-sm leading-relaxed text-muted-foreground">
          Airflow is already running on the VM. Debug the DAG until a run produces the correct
          distribution, then stand up{" "}
          <span className="text-foreground">one reverse proxy on port 8080</span> in front of
          your ingest endpoint and the Airflow API.
        </p>
        <Pipeline
          steps={[
            {
              icon: FileInput,
              label: "Ingest the batch",
              sub: "Pull in the comments the grader landed for this run.",
            },
            {
              icon: Filter,
              label: "Preprocess & score",
              sub: "Clean the text and score every comment with the shipped model.",
            },
            {
              icon: PieChart,
              label: "Aggregate",
              sub: "Reduce each comment to one category and emit the batch's class distribution.",
            },
          ]}
        />
        <div className="grid grid-cols-2 gap-2">
          <Tile
            icon={Target}
            label="Correctness"
            desc="Your distribution must match the reference within tolerance."
          />
          <Tile
            icon={Layers}
            label="Progress"
            desc="Partial credit for how far the run gets, task by task."
          />
        </div>
        <Formula>score = (0.6 × correctness + 0.4 × progress) × 1000</Formula>
      </Section>
    </>
  );
}

const INFO: Record<string, () => React.ReactNode> = {
  serve_sla: ServeSlaInfo,
  scale_out: ScaleOutInfo,
  toxic_pie: ToxicPieInfo,
};

export function ChallengeInfo({ slug, className }: { slug: string; className?: string }) {
  const Body = INFO[slug];
  if (!Body) return null;
  return (
    <div className={cn("space-y-8", className)}>
      <Body />
      <p className="rounded-lg border border-dashed border-border bg-muted/30 p-3 text-xs leading-relaxed text-muted-foreground">
        <span className="font-medium text-foreground">Attempts:</span> a run that produces
        your own verdict, even a failed one, uses an attempt. Failures on our side
        (provisioning, grader errors) are free and never count against you.
      </p>
    </div>
  );
}
