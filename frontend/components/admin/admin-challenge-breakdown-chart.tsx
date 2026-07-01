"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  XAxis,
  YAxis,
} from "recharts";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
} from "@/components/ui/chart";
import type { MlopsChallengeBreakdownEntry } from "@/lib/types";

interface AdminChallengeBreakdownChartProps {
  challenges: MlopsChallengeBreakdownEntry[];
}

export function AdminChallengeBreakdownChart({
  challenges,
}: AdminChallengeBreakdownChartProps) {
  const data = challenges.map((c) => ({
    challenge: c.challenge.replace("_", " "),
    submissions: c.total_submissions,
    teams: c.teams_attempted,
    avg: Number(c.avg_score.toFixed(2)),
    max: Number(c.max_score.toFixed(2)),
  }));

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg font-bold">Challenge Breakdown</CardTitle>
        <CardDescription>Submissions and scores per challenge</CardDescription>
      </CardHeader>
      <CardContent>
        {data.length === 0 ? (
          <div className="flex items-center justify-center py-12 text-muted-foreground text-sm">
            No challenge data yet
          </div>
        ) : (
          <ChartContainer
            config={{
              submissions: {
                label: "Submissions",
                color: "hsl(217 90% 60%)",
              },
              teams: {
                label: "Teams",
                color: "hsl(174 70% 45%)",
              },
            }}
            className="h-[300px] w-full"
          >
            <BarChart
              data={data}
              margin={{ top: 5, right: 10, left: 0, bottom: 0 }}
            >
              <CartesianGrid vertical={false} strokeDasharray="3 3" />
              <XAxis
                dataKey="challenge"
                tickLine={false}
                axisLine={false}
                fontSize={11}
                tickMargin={8}
              />
              <YAxis
                tickLine={false}
                axisLine={false}
                fontSize={11}
                allowDecimals={false}
              />
              <ChartTooltip
                content={
                  <ChartTooltipContent
                    formatter={(value, name) => (
                      <div className="flex items-center justify-between gap-4">
                        <span className="text-muted-foreground capitalize">
                          {String(name)}
                        </span>
                        <span className="font-mono font-medium">
                          {String(value)}
                        </span>
                      </div>
                    )}
                  />
                }
              />
              <Bar
                dataKey="submissions"
                fill="var(--color-submissions)"
                radius={[4, 4, 0, 0]}
              />
              <Bar
                dataKey="teams"
                fill="var(--color-teams)"
                radius={[4, 4, 0, 0]}
              />
            </BarChart>
          </ChartContainer>
        )}
      </CardContent>
    </Card>
  );
}
