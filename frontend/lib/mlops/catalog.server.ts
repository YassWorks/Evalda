import "server-only";

import type { ChallengeMeta } from "./types";

// Full challenge catalog — SERVER ONLY. `import "server-only"` makes the build fail if a
// client component ever imports this, so upcoming challenges' titles/descriptions can
// never reach the browser. The schedule gate (lib/actions/mlops) decides which of these
// are exposed; everything here stays server-side until then.
const CHALLENGES: ChallengeMeta[] = [
  {
    slug: "serve_sla",
    title: "Model Serving under SLA",
    description:
      "Serve a model behind an HTTP API on your VM that answers correctly and stays fast under concurrent load.",
    points: 1000,
    tag: "Serving",
    iconName: "server",
  },
  {
    slug: "scale_out",
    title: "Inference Engine: Scale-Out",
    description:
      "Serve the model across multiple replicas behind one ingress, hold latency under bursty concurrent load, and keep a shared ledger consistent across every node.",
    points: 1000,
    tag: "Scaling",
    iconName: "boxes",
  },
  {
    slug: "toxic_pie",
    title: "The Toxicity Pipeline",
    description:
      "Debug a broken, half-built Airflow pipeline so it scores a batch of comments with the shipped model and rolls them into the right toxicity distribution, all reached through one reverse proxy you stand up.",
    points: 1000,
    tag: "Pipelines",
    iconName: "workflow",
  },
];

export function allChallenges(): ChallengeMeta[] {
  return CHALLENGES;
}

export function getChallenge(slug: string): ChallengeMeta | null {
  return CHALLENGES.find((c) => c.slug === slug) ?? null;
}
