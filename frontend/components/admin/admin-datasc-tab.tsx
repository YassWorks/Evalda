"use client";

import {
  Users,
  Trophy,
  Send,
  CheckCircle2,
  Clock,
  Loader2,
  Target,
  BarChart3,
} from "lucide-react";
import { AdminAnalyticsCards } from "@/components/admin/admin-analytics-cards";
import { AdminSubmissionsChart } from "@/components/admin/admin-submissions-chart";
import { AdminScoreDistributionChart } from "@/components/admin/admin-score-distribution-chart";
import { AdminTeamsTable } from "@/components/admin/admin-teams-table";
import { AdminDatascSubmissionsTable } from "@/components/admin/admin-datasc-submissions-table";
import { AdminUsersPanel } from "@/components/admin/admin-users-panel";
import type {
  DatascAdminAnalytics,
  DatascAdminTeamEntry,
  DatascScoreBucket,
  DatascSubmissionBucket,
  DatascSubmissionEntry,
} from "@/lib/types";

interface AdminDatascTabProps {
  analytics: DatascAdminAnalytics;
  buckets: DatascSubmissionBucket[];
  scoreBuckets: DatascScoreBucket[];
  teams: DatascAdminTeamEntry[];
  submissions: DatascSubmissionEntry[];
  submissionsTotal: number;
}

const chartConfig = {
  pending: {
    label: "Pending",
    color: "hsl(38 92% 50%)",
  },
  processing: {
    label: "Processing",
    color: "hsl(217 90% 60%)",
  },
  accepted: {
    label: "Accepted",
    color: "hsl(174 70% 45%)",
  },
  rejected: {
    label: "Rejected",
    color: "hsl(0 84% 60%)",
  },
};

export function AdminDatascTab({
  analytics,
  buckets,
  scoreBuckets,
  teams,
  submissions,
  submissionsTotal,
}: AdminDatascTabProps) {
  const chartData = buckets.map((b) => {
    const d = new Date(b.hour);
    return {
      hour: d.toLocaleString(undefined, {
        month: "short",
        day: "numeric",
        hour: "2-digit",
      }),
      pending: b.pending,
      processing: b.processing,
      accepted: b.accepted,
      rejected: b.rejected,
    };
  });

  const analyticsItems = [
    { label: "Users", value: analytics.total_users, icon: Users },
    { label: "Teams", value: analytics.total_teams, icon: Trophy },
    {
      label: "Submissions",
      value: analytics.total_submissions,
      icon: Send,
      sub: `${analytics.accepted_submissions} accepted, ${analytics.rejected_submissions} rejected`,
    },
    {
      label: "In Progress",
      value: analytics.pending_submissions + analytics.processing_submissions,
      icon: Loader2,
    },
    {
      label: "Acceptance Rate",
      value: analytics.total_submissions
        ? `${Math.round(
            (analytics.accepted_submissions / analytics.total_submissions) * 100,
          )}%`
        : "0%",
      icon: CheckCircle2,
    },
    {
      label: "Avg Accepted Score",
      value: analytics.avg_accepted_score.toFixed(2),
      icon: BarChart3,
    },
    {
      label: "Top Score",
      value: analytics.top_score.toFixed(2),
      icon: Target,
    },
    {
      label: "Jobs in Queue",
      value: analytics.jobs_in_queue,
      icon: Clock,
    },
  ];

  return (
    <div className="flex flex-col gap-6">
      <AdminAnalyticsCards items={analyticsItems} columns={4} />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <AdminSubmissionsChart
          title="Submissions Over Time"
          description="Hourly volume by status"
          data={chartData}
          config={chartConfig}
          dataKeys={["pending", "processing", "accepted", "rejected"]}
          xDataKey="hour"
          stacked
        />
        <AdminScoreDistributionChart buckets={scoreBuckets} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <AdminTeamsTable teams={teams} title="Data Science Teams" />
        <AdminDatascSubmissionsTable
          initialSubmissions={submissions}
          total={submissionsTotal}
        />
      </div>

      <AdminUsersPanel competition="datasc" title="Data Science Users" />
    </div>
  );
}
