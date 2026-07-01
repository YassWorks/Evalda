"use client";

import {
  Users,
  Trophy,
  Send,
  Loader2,
  Server,
  Activity,
  AlertCircle,
  Zap,
} from "lucide-react";
import { AdminAnalyticsCards } from "@/components/admin/admin-analytics-cards";
import { AdminSubmissionsChart } from "@/components/admin/admin-submissions-chart";
import { AdminChallengeBreakdownChart } from "@/components/admin/admin-challenge-breakdown-chart";
import { AdminVmStatusChart } from "@/components/admin/admin-vm-status-chart";
import { AdminTeamsTable } from "@/components/admin/admin-teams-table";
import { AdminMlopsSubmissionsTable } from "@/components/admin/admin-mlops-submissions-table";
import { AdminVmsTable } from "@/components/admin/admin-vms-table";
import { AdminUsersPanel } from "@/components/admin/admin-users-panel";
import type {
  MlopsAdminAnalytics,
  MlopsAdminTeamEntry,
  MlopsChallengeBreakdownEntry,
  MlopsSubmissionBucket,
  MlopsSubmissionEntry,
  MlopsVmEntry,
} from "@/lib/types";

interface AdminMlopsTabProps {
  analytics: MlopsAdminAnalytics;
  buckets: MlopsSubmissionBucket[];
  challengeBreakdown: MlopsChallengeBreakdownEntry[];
  teams: MlopsAdminTeamEntry[];
  submissions: MlopsSubmissionEntry[];
  submissionsTotal: number;
  vms: MlopsVmEntry[];
}

const CHALLENGE_COLORS: Record<string, string> = {
  serve_sla: "hsl(217 90% 60%)",
  scale_out: "hsl(174 70% 45%)",
  toxic_pie: "hsl(38 92% 50%)",
};

export function AdminMlopsTab({
  analytics,
  buckets,
  challengeBreakdown,
  teams,
  submissions,
  submissionsTotal,
  vms,
}: AdminMlopsTabProps) {
  const hours = Array.from(new Set(buckets.map((b) => b.hour))).sort();
  const challenges = Array.from(new Set(buckets.map((b) => b.challenge)));

  const chartData = hours.map((hour) => {
    const point: Record<string, string | number> = {
      hour: new Date(hour).toLocaleString(undefined, {
        month: "short",
        day: "numeric",
        hour: "2-digit",
      }),
    };
    for (const challenge of challenges) {
      const bucket = buckets.find(
        (b) => b.hour === hour && b.challenge === challenge,
      );
      point[challenge] = bucket?.total ?? 0;
    }
    return point;
  });

  const chartConfig = Object.fromEntries(
    challenges.map((challenge) => [
      challenge,
      {
        label: challenge.replace("_", " "),
        color: CHALLENGE_COLORS[challenge] ?? "hsl(215 20% 65%)",
      },
    ]),
  );

  const analyticsItems = [
    { label: "Users", value: analytics.total_users, icon: Users },
    { label: "Teams", value: analytics.total_teams, icon: Trophy },
    {
      label: "Submissions",
      value: analytics.total_submissions,
      icon: Send,
      sub: `${analytics.graded_submissions} graded, ${analytics.failed_submissions} failed`,
    },
    {
      label: "In Flight",
      value: analytics.pending_submissions + analytics.grading_submissions,
      icon: Loader2,
    },
    {
      label: "Active VMs",
      value: analytics.vm_running,
      icon: Server,
      sub: `${analytics.vm_provisioning} provisioning`,
    },
    {
      label: "Active Challenge",
      value: analytics.active_challenge?.replace("_", " ") ?? "None",
      icon: Zap,
    },
    {
      label: "Total Points",
      value: analytics.total_score_awarded.toFixed(0),
      icon: Activity,
    },
    {
      label: "VM Errors",
      value: analytics.vm_error,
      icon: AlertCircle,
      className: analytics.vm_error > 0 ? "text-destructive" : undefined,
    },
  ];

  return (
    <div className="flex flex-col gap-6">
      <AdminAnalyticsCards items={analyticsItems} columns={4} />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <AdminSubmissionsChart
          title="Submissions Over Time"
          description="Hourly volume by challenge"
          data={chartData}
          config={chartConfig}
          dataKeys={challenges}
          xDataKey="hour"
          stacked={false}
        />
        <AdminChallengeBreakdownChart challenges={challengeBreakdown} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2">
          <AdminVmsTable vms={vms} />
        </div>
        <AdminVmStatusChart
          counts={{
            provisioning: analytics.vm_provisioning,
            running: analytics.vm_running,
            terminated: analytics.vm_terminated,
            error: analytics.vm_error,
          }}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <AdminTeamsTable teams={teams} title="MLOps Teams" />
        <AdminMlopsSubmissionsTable
          initialSubmissions={submissions}
          total={submissionsTotal}
        />
      </div>

      <AdminUsersPanel competition="mlops" title="MLOps Users" />
    </div>
  );
}
