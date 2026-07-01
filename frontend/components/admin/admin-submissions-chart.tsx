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
  type ChartConfig,
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
} from "@/components/ui/chart";

interface AdminSubmissionsChartProps {
  title: string;
  description: string;
  data: Record<string, string | number>[];
  config: ChartConfig;
  dataKeys: string[];
  xDataKey: string;
  stacked?: boolean;
}

export function AdminSubmissionsChart({
  title,
  description,
  data,
  config,
  dataKeys,
  xDataKey,
  stacked = true,
}: AdminSubmissionsChartProps) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg font-bold">{title}</CardTitle>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
      <CardContent>
        {data.length === 0 ? (
          <div className="flex items-center justify-center py-12 text-muted-foreground text-sm">
            No submission data yet
          </div>
        ) : (
          <ChartContainer config={config} className="h-[300px] w-full">
            <BarChart
              data={data}
              margin={{ top: 5, right: 10, left: 0, bottom: 0 }}
            >
              <CartesianGrid vertical={false} strokeDasharray="3 3" />
              <XAxis
                dataKey={xDataKey}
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
              {dataKeys.map((key, index) => (
                <Bar
                  key={key}
                  dataKey={key}
                  stackId={stacked ? "a" : undefined}
                  fill={`var(--color-${key})`}
                  radius={
                    index === dataKeys.length - 1 && stacked
                      ? [4, 4, 0, 0]
                      : [0, 0, 0, 0]
                  }
                />
              ))}
            </BarChart>
          </ChartContainer>
        )}
      </CardContent>
    </Card>
  );
}
