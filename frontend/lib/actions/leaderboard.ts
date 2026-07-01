"use server";

import { createClient } from "@/lib/supabase/server";
import type { DatascLeaderboardResponse } from "@/lib/types";

const BACKEND_URL = process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:8000";

async function fetchLeaderboard(
  path: string,
): Promise<DatascLeaderboardResponse> {
  const supabase = await createClient();
  const {
    data: { session },
  } = await supabase.auth.getSession();

  const headers: Record<string, string> = {};
  if (session?.access_token) {
    headers["Authorization"] = `Bearer ${session.access_token}`;
  }

  const response = await fetch(`${BACKEND_URL}${path}`, {
    headers,
    cache: "no-store",
  });

  if (!response.ok) {
    const error = await response
      .json()
      .catch(() => ({ detail: "Failed to fetch leaderboard" }));
    throw new Error(error.detail || "Failed to fetch leaderboard");
  }

  return (await response.json()) as DatascLeaderboardResponse;
}

export async function getLeaderboard(): Promise<DatascLeaderboardResponse> {
  return fetchLeaderboard("/datasc/leaderboard");
}

export async function getMlopsLeaderboard(): Promise<DatascLeaderboardResponse> {
  return fetchLeaderboard("/mlops/leaderboard");
}
