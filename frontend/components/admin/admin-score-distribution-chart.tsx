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
import type { DatascScoreBucket } from "@/lib/types";

interface AdminScoreDistributionChartProps {
  buckets: DatascScoreBucket[];
}

export function AdminScoreDistributionChart({
  buckets,
}: AdminScoreDistributionChartProps) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg font-bold">Score Distribution</CardTitle>
        <CardDescription>Accepted submission scores</CardDescription>
      </CardHeader>
      <CardContent>
        {buckets.length === 0 ? (
          <div className="flex items-center justify-center py-12 text-muted-foreground text-sm">
            No accepted submissions yet
          </div>
        ) : (
          <ChartContainer
            config={{
              count: {
                label: "Submissions",
                color: "hsl(217 90% 60%)",
              },
            }}
            className="h-[300px] w-full"
          >
            <BarChart
              data={buckets}
              margin={{ top: 5, right: 10, left: 0, bottom: 0 }}
            >
              <CartesianGrid vertical={false} strokeDasharray="3 3" />
              <XAxis
                dataKey="range"
                tickLine={false}
                axisLine={false}
                fontSize={10}
                tickMargin={8}
                interval={0}
                angle={-30}
                textAnchor="end"
                height={60}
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
                    formatter={(value) => (
                      <div className="flex items-center justify-between gap-4">
                        <span className="text-muted-foreground">Submissions</span>
                        <span className="font-mono font-medium">
                          {String(value)}
                        </span>
                      </div>
                    )}
                  />
                }
              />
              <Bar
                dataKey="count"
                fill="var(--color-count)"
                radius={[4, 4, 0, 0]}
              />
            </BarChart>
          </ChartContainer>
        )}
      </CardContent>
    </Card>
  );
}
