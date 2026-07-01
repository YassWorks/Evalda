// Client-safe helpers only. The challenge CATALOG (titles, descriptions, briefs) lives
// server-side in catalog.server.ts + challenge-info.tsx and is gated by the schedule;
// nothing about a challenge is shipped to the client until its window opens.

// Pretty URLs use hyphens; the backend slug keeps its underscores.
export const challengePath = (slug: string) =>
  `/mlops/submit/${slug.replace(/_/g, "-")}`;

export const slugFromPath = (path: string) => path.replace(/-/g, "_");
