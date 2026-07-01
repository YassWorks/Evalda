"use client";

import { Brain, Cpu, Users, Trophy, Clock, Activity, type LucideIcon } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import type { AdminOverviewAnalytics } from "@/lib/types";
import { DATASC_CONFIG, MLOPS_CONFIG } from "@/lib/competition";

interface AdminOverviewTabProps {
  analytics: AdminOverviewAnalytics;
}

interface OverviewItem {
  label: string;
  value: number;
  icon?: LucideIcon;
  sub?: string;
}

interface OverviewSection {
  title: string;
  icon: LucideIcon;
  items: OverviewItem[];
}

export function AdminOverviewTab({ analytics }: AdminOverviewTabProps) {
  const sections: OverviewSection[] = [
    {
      title: "Platform",
      icon: Activity,
      items: [
        { label: "Total Users", value: analytics.total_users, icon: Users },
        { label: "Total Teams", value: analytics.total_teams, icon: Trophy },
        {
          label: "Jobs in Queue",
          value: analytics.jobs_in_queue,
          icon: Clock,
        },
      ],
    },
    {
      title: DATASC_CONFIG.name,
      icon: Brain,
      items: [
        { label: "Users", value: analytics.datasc_users },
        { label: "Teams", value: analytics.datasc_teams },
        { label: "Submissions", value: analytics.datasc_submissions },
        {
          label: "Accepted",
          value: analytics.datasc_accepted,
          sub: analytics.datasc_submissions
            ? `${Math.round(
                (analytics.datasc_accepted / analytics.datasc_submissions) * 100,
              )}% acceptance`
            : undefined,
        },
      ],
    },
    {
      title: MLOPS_CONFIG.name,
      icon: Cpu,
      items: [
        { label: "Users", value: analytics.mlops_users },
        { label: "Teams", value: analytics.mlops_teams },
        { label: "Submissions", value: analytics.mlops_submissions },
        {
          label: "Graded",
          value: analytics.mlops_graded,
          sub: analytics.mlops_submissions
            ? `${Math.round(
                (analytics.mlops_graded / analytics.mlops_submissions) * 100,
              )}% graded`
            : undefined,
        },
      ],
    }
  ];

  return (
    <div className="flex flex-col gap-6">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {sections.map((section) => (
          <Card key={section.title}>
            <CardContent className="p-5">
              <div className="flex items-center gap-2 mb-4">
                <section.icon className="h-5 w-5 text-primary" />
                <h3 className="font-semibold">{section.title}</h3>
              </div>
              <div className="grid grid-cols-2 gap-3">
                {section.items.map((item) => (
                  <div key={item.label} className="space-y-0.5">
                    <p className="text-xs text-muted-foreground">{item.label}</p>
                    <p className="text-xl font-bold tracking-tight">
                      {item.value}
                    </p>
                    {item.sub && (
                      <p className="text-[11px] text-muted-foreground">
                        {item.sub}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
