"use server";

import { createClient } from "@/lib/supabase/server";
import type {
  AdminOverviewAnalytics,
  DatascAdminAnalytics,
  DatascAdminTeamEntry,
  DatascScoreDistributionResponse,
  DatascSubmissionsOverTimeResponse,
  DatascSubmissionsResponse,
  MlopsAdminAnalytics,
  MlopsAdminTeamEntry,
  MlopsChallengeBreakdownResponse,
  MlopsSubmissionsOverTimeResponse,
  MlopsSubmissionsResponse,
  MlopsVmEntry,
} from "@/lib/types";

const BACKEND_URL = process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:8000";

async function getAdminHeaders(): Promise<Record<string, string>> {
  const supabase = await createClient();
  const {
    data: { session },
  } = await supabase.auth.getSession();

  if (!session?.access_token) {
    throw new Error("Not authenticated");
  }

  return { Authorization: `Bearer ${session.access_token}` };
}

async function adminFetch<T>(path: string): Promise<T> {
  const headers = await getAdminHeaders();
  const response = await fetch(`${BACKEND_URL}${path}`, {
    headers,
    cache: "no-store",
  });

  if (!response.ok) {
    const error = await response
      .json()
      .catch(() => ({ detail: `Failed to fetch ${path}` }));
    throw new Error(error.detail || `Failed to fetch ${path}`);
  }

  return (await response.json()) as T;
}

// ---------------------------------------------------------------------------
// Overview
// ---------------------------------------------------------------------------

export async function getAdminOverview(): Promise<AdminOverviewAnalytics> {
  return adminFetch<AdminOverviewAnalytics>("/admin/overview");
}

// ---------------------------------------------------------------------------
// Data Science
// ---------------------------------------------------------------------------

export async function getDatascAdminAnalytics(): Promise<DatascAdminAnalytics> {
  return adminFetch<DatascAdminAnalytics>("/admin/datasc/analytics");
}

export async function getDatascSubmissionsOverTime(): Promise<DatascSubmissionsOverTimeResponse> {
  return adminFetch<DatascSubmissionsOverTimeResponse>(
    "/admin/datasc/submissions-over-time",
  );
}

export async function getDatascScoreDistribution(): Promise<DatascScoreDistributionResponse> {
  return adminFetch<DatascScoreDistributionResponse>(
    "/admin/datasc/score-distribution",
  );
}

export async function getDatascAdminTeams(): Promise<DatascAdminTeamEntry[]> {
  return adminFetch<DatascAdminTeamEntry[]>("/admin/datasc/teams");
}

export async function getDatascAdminSubmissions(
  limit = 50,
  offset = 0,
): Promise<DatascSubmissionsResponse> {
  return adminFetch<DatascSubmissionsResponse>(
    `/admin/datasc/submissions?limit=${limit}&offset=${offset}`,
  );
}

// ---------------------------------------------------------------------------
// MLOps
// ---------------------------------------------------------------------------

export async function getMlopsAdminAnalytics(): Promise<MlopsAdminAnalytics> {
  return adminFetch<MlopsAdminAnalytics>("/admin/mlops/analytics");
}

export async function getMlopsSubmissionsOverTime(): Promise<MlopsSubmissionsOverTimeResponse> {
  return adminFetch<MlopsSubmissionsOverTimeResponse>(
    "/admin/mlops/submissions-over-time",
  );
}

export async function getMlopsChallengeBreakdown(): Promise<MlopsChallengeBreakdownResponse> {
  return adminFetch<MlopsChallengeBreakdownResponse>(
    "/admin/mlops/challenge-breakdown",
  );
}

export async function getMlopsAdminTeams(): Promise<MlopsAdminTeamEntry[]> {
  return adminFetch<MlopsAdminTeamEntry[]>("/admin/mlops/teams");
}

export async function getMlopsAdminVms(): Promise<MlopsVmEntry[]> {
  const response = await adminFetch<{ vms: MlopsVmEntry[] }>("/admin/mlops/vms");
  return response.vms;
}

export async function getMlopsAdminSubmissions(
  limit = 50,
  offset = 0,
): Promise<MlopsSubmissionsResponse> {
  return adminFetch<MlopsSubmissionsResponse>(
    `/admin/mlops/submissions?limit=${limit}&offset=${offset}`,
  );
}
