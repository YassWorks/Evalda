"use server";

import { createClient } from "@/lib/supabase/server";
import { allChallenges, getChallenge } from "@/lib/mlops/catalog.server";
import {
  windowState,
  anyActive,
  nextOpensAt,
  opensAt,
  closesAt,
  type ChallengeWindow,
} from "@/lib/mlops/schedule";
import type {
  GatedCatalog,
  GatedChallenge,
  ChallengeView,
} from "@/lib/mlops/types";
import type {
  MlopsVm,
  MlopsSubmission,
  MlopsPaginatedSubmissions,
} from "@/lib/types";

const BACKEND_URL = process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:8000";

// ── schedule-gated catalog ────────────────────────────────────────────────────
// The server is the trust boundary: it reads the schedule and only ever returns data
// for challenges whose window has opened (active or closed). Upcoming challenges'
// metadata + briefs never cross to the client.

async function readWindows(): Promise<ChallengeWindow[]> {
  const supabase = await createClient();
  const { data } = await supabase
    .from("mlops_challenge_windows")
    .select("challenge, opens_at, closes_at, sort_order")
    .order("sort_order");
  return (data ?? []) as ChallengeWindow[];
}

export async function getMlopsCatalog(): Promise<GatedCatalog> {
  const windows = await readWindows();
  const now = Date.now();
  const challenges = allChallenges()
    .map((meta) => ({
      meta,
      state: windowState(windows, meta.slug, now),
      closesAt: closesAt(windows, meta.slug),
    }))
    .filter((c) => c.state !== "upcoming") as GatedChallenge[];
  return {
    challenges,
    active: anyActive(windows, now),
    nextOpensAt: nextOpensAt(windows, now),
  };
}

export async function getMlopsChallengeView(slug: string): Promise<ChallengeView> {
  const meta = getChallenge(slug);
  if (!meta) return { kind: "notfound" };
  const windows = await readWindows();
  const state = windowState(windows, slug, Date.now());
  if (state === "upcoming") {
    return { kind: "locked", opensAt: opensAt(windows, slug) };
  }
  return { kind: "visible", meta, state, closesAt: closesAt(windows, slug) };
}

async function authedFetch(path: string, init?: RequestInit) {
  const supabase = await createClient();
  const {
    data: { session },
  } = await supabase.auth.getSession();
  if (!session?.access_token) {
    throw new Error("Not authenticated");
  }

  const response = await fetch(`${BACKEND_URL}${path}`, {
    ...init,
    headers: {
      Authorization: `Bearer ${session.access_token}`,
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });

  const body = await response.text();
  if (!response.ok) {
    let detail = "Request failed";
    try {
      detail = JSON.parse(body).detail || detail;
    } catch {
      /* keep default */
    }
    throw new Error(detail);
  }
  return body ? JSON.parse(body) : null;
}

export async function launchVm(challenge: string) {
  return authedFetch(`/mlops/vm?challenge=${encodeURIComponent(challenge)}`, {
    method: "POST",
  }) as Promise<{ vm_id: string; challenge: string; status: string }>;
}

export async function getVm(challenge: string): Promise<MlopsVm | null> {
  try {
    return (await authedFetch(
      `/mlops/vm?challenge=${encodeURIComponent(challenge)}`,
    )) as MlopsVm;
  } catch (err) {
    // 404 = team never launched this challenge yet — a normal empty state.
    if (err instanceof Error && /no vm/i.test(err.message)) return null;
    throw err;
  }
}

export async function submitMlops(challenge: string) {
  return authedFetch(
    `/mlops/submissions?challenge=${encodeURIComponent(challenge)}`,
    { method: "POST" },
  ) as Promise<{ submission_id: string }>;
}

export async function getMyMlopsSubmissions(): Promise<MlopsSubmission[]> {
  return authedFetch(`/mlops/submissions`);
}

export async function getMlopsRemaining(challenge: string) {
  return authedFetch(
    `/mlops/submissions/remaining?challenge=${encodeURIComponent(challenge)}`,
  ) as Promise<{ remaining: number; max: number }>;
}

export async function getMlopsTeamSubmissions(
  page = 1,
  pageSize = 10,
): Promise<MlopsPaginatedSubmissions> {
  const params = new URLSearchParams({
    page: String(page),
    page_size: String(pageSize),
  });
  return authedFetch(`/mlops/submissions/team?${params}`);
}
