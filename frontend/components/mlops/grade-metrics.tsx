"use client";

// The grade metrics that explain a score. Works for both the live WS payload (string
// values, flat) and the stored metrics JSONB (numbers, plus scale_out's nested
// `phases` array); missing fields are skipped so it renders for graded, their-fault,
// and our-fault results alike.
//
// The metric set AND the scoring formula are per-challenge on purpose — the two
// challenges score completely differently, so showing one formula everywhere would
// mislead. Dispatch on the challenge slug; default to serve_sla for back-compat.
type Vals = Record<string, unknown> | null | undefined;

function n(v: unknown): number | null {
  if (v === null || v === undefined || v === "") return null;
  const x = Number(v);
  return Number.isFinite(x) ? x : null;
}

const pct = (x: number) => `${(x * 100).toFixed(1)}%`;

interface Row {
  label: string;
  value: string;
  bad?: boolean;
}

function Panel({ rows, formula }: { rows: Row[]; formula: string }) {
  if (rows.length === 0) return null;
  return (
    <div className="rounded-lg border p-3 space-y-1.5 text-sm">
      {rows.map((r) => (
        <div key={r.label} className="flex items-center justify-between gap-2">
          <span className="text-muted-foreground">{r.label}</span>
          <span className={`font-mono ${r.bad ? "text-destructive" : ""}`}>{r.value}</span>
        </div>
      ))}
      <p className="text-xs text-muted-foreground pt-1.5 border-t">
        <code>{formula}</code>
      </p>
    </div>
  );
}

// --------------------------------------------------------------- serve_sla
function ServeSla({ m }: { m: Record<string, unknown> }) {
  const correctness = n(m.correctness);
  const errorRate = n(m.error_rate);
  const rps = n(m.throughput_rps);
  const p99 = n(m.p99_ms);
  const p50 = n(m.p50_ms);
  const requests = n(m.requests);
  const errors = n(m.errors);

  const rows: Row[] = [];
  if (correctness !== null)
    rows.push({ label: "Correctness", value: pct(correctness), bad: correctness < 0.999 });
  if (rps !== null) rows.push({ label: "Throughput", value: `${rps.toFixed(1)} req/s` });
  if (p99 !== null)
    rows.push({
      label: "Latency p99",
      value: `${Math.round(p99)} ms${p50 !== null ? ` (p50 ${Math.round(p50)})` : ""}`,
    });
  if (errorRate !== null)
    rows.push({ label: "Error rate", value: pct(errorRate), bad: errorRate > 0.02 });
  if (requests !== null)
    rows.push({
      label: "Requests",
      value: `${requests}${errors !== null ? ` (${errors} failed)` : ""}`,
    });

  return <Panel rows={rows} formula="Score = correctness × throughput × latency × (1 − errors)" />;
}

// --------------------------------------------------------------- scale_out
function PhaseTable({ phases }: { phases: Record<string, unknown>[] }) {
  return (
    <div className="overflow-x-auto rounded-lg border">
      <table className="w-full text-xs">
        <thead>
          <tr className="border-b text-muted-foreground">
            <th className="px-2 py-1.5 text-left font-medium">Phase</th>
            <th className="px-2 py-1.5 text-right font-medium">Concurrency</th>
            <th className="px-2 py-1.5 text-right font-medium">Loss</th>
            <th className="px-2 py-1.5 text-right font-medium">p99</th>
            <th className="px-2 py-1.5 text-center font-medium">Ledger</th>
          </tr>
        </thead>
        <tbody className="font-mono">
          {phases.map((p, i) => {
            const passed = p.passed === true;
            const loss = n(p.loss);
            const p99 = n(p.p99_ms);
            const conc = n(p.concurrency);
            const ledger = p.ledger_ok;
            return (
              <tr
                key={i}
                className={`border-b last:border-0 ${passed ? "" : "bg-destructive/5"}`}
              >
                <td className="px-2 py-1.5">{n(p.phase) ?? i + 1}</td>
                <td className="px-2 py-1.5 text-right">{conc ?? "—"}</td>
                <td className="px-2 py-1.5 text-right">{loss !== null ? pct(loss) : "—"}</td>
                <td className="px-2 py-1.5 text-right">
                  {p99 !== null ? `${Math.round(p99)}ms` : "—"}
                </td>
                <td className="px-2 py-1.5 text-center">
                  {ledger === true ? "✓" : ledger === false ? "✗" : "—"}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function ScaleOut({ m }: { m: Record<string, unknown> }) {
  const correctness = n(m.correctness);
  const highest = n(m.highest_phase);
  const total = n(m.phases_total);
  const margin = n(m.tiebreak_margin);
  const phases = Array.isArray(m.phases) ? (m.phases as Record<string, unknown>[]) : null;

  const rows: Row[] = [];
  if (highest !== null && total !== null)
    rows.push({ label: "Phases cleared", value: `${highest} / ${total}` });
  if (correctness !== null)
    rows.push({ label: "Correctness", value: pct(correctness), bad: correctness < 0.999 });
  if (phases) {
    const peak = phases
      .filter((p) => p.passed === true)
      .reduce((mx, p) => Math.max(mx, n(p.concurrency) ?? 0), 0);
    if (peak > 0)
      rows.push({ label: "Peak concurrency", value: `${peak} simultaneous` });
  }
  if (margin !== null && margin > 0)
    rows.push({ label: "Tiebreak margin", value: pct(margin) });

  if (rows.length === 0 && !phases) return null;

  return (
    <div className="space-y-2">
      <Panel
        rows={rows}
        formula="Score = (phases cleared + margin) ÷ total phases × points"
      />
      {phases && phases.length > 0 && <PhaseTable phases={phases} />}
    </div>
  );
}

// --------------------------------------------------------------- toxic_pie
function DistTable({
  expected,
  got,
}: {
  expected: Record<string, unknown>;
  got: Record<string, unknown> | null;
}) {
  const cats = Object.keys(expected);
  if (cats.length === 0) return null;
  return (
    <div className="overflow-x-auto rounded-lg border">
      <table className="w-full text-xs">
        <thead>
          <tr className="border-b text-muted-foreground">
            <th className="px-2 py-1.5 text-left font-medium">Category</th>
            <th className="px-2 py-1.5 text-right font-medium">Reference</th>
            <th className="px-2 py-1.5 text-right font-medium">Yours</th>
          </tr>
        </thead>
        <tbody className="font-mono">
          {cats.map((c) => {
            const e = n(expected[c]);
            const g = got ? n(got[c]) : null;
            return (
              <tr key={c} className="border-b last:border-0">
                <td className="px-2 py-1.5">{c}</td>
                <td className="px-2 py-1.5 text-right">{e !== null ? pct(e) : "—"}</td>
                <td className="px-2 py-1.5 text-right">{g !== null ? pct(g) : "—"}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function ToxicPie({ m }: { m: Record<string, unknown> }) {
  const margin = n(m.margin);
  const depth = n(m.depth);
  const runState = typeof m.run_state === "string" ? m.run_state : null;
  const expected =
    m.expected_distribution && typeof m.expected_distribution === "object"
      ? (m.expected_distribution as Record<string, unknown>)
      : null;
  const got =
    m.participant_distribution && typeof m.participant_distribution === "object"
      ? (m.participant_distribution as Record<string, unknown>)
      : null;

  const rows: Row[] = [];
  if (margin !== null)
    rows.push({ label: "Correctness", value: pct(margin), bad: margin < 1 });
  if (depth !== null)
    rows.push({ label: "Pipeline progress", value: pct(depth), bad: depth < 1 });
  if (runState !== null)
    rows.push({ label: "Run state", value: runState, bad: runState !== "success" });

  if (rows.length === 0 && !expected) return null;

  return (
    <div className="space-y-2">
      <Panel rows={rows} formula="Score = (0.6 × correctness + 0.4 × progress) × points" />
      {expected && <DistTable expected={expected} got={got} />}
    </div>
  );
}

export function GradeMetrics({ m, challenge }: { m: Vals; challenge?: string }) {
  if (!m) return null;
  if (challenge === "scale_out") return <ScaleOut m={m} />;
  if (challenge === "toxic_pie") return <ToxicPie m={m} />;
  return <ServeSla m={m} />;
}
