// Serializable challenge metadata. Crosses the server -> client boundary, so it carries
// an iconName (resolved to a lucide component on the client) rather than a component.
export type ChallengeMeta = {
  slug: string;
  title: string;
  description: string;
  points: number;
  tag?: string;
  iconName: string;
};

// Only "visible" states are ever sent to the client; upcoming challenges are withheld
// entirely by the server gate.
export type VisibleState = "open" | "active" | "closed";

// closesAt: window end (epoch ms), for the "time left" countdown — independent of any VM.
export type GatedChallenge = {
  meta: ChallengeMeta;
  state: VisibleState;
  closesAt: number | null;
};

export type GatedCatalog = {
  challenges: GatedChallenge[];
  active: boolean; // is some challenge open right now
  nextOpensAt: number | null; // epoch ms of the next unlock (timestamp only, no identity)
};

export type ChallengeView =
  | { kind: "visible"; meta: ChallengeMeta; state: VisibleState; closesAt: number | null }
  | { kind: "locked"; opensAt: number | null }
  | { kind: "notfound" };
