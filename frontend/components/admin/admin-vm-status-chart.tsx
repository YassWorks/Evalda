"use client";

import { Pie, PieChart, Cell } from "recharts";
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

interface AdminVmStatusChartProps {
  counts: {
    provisioning: number;
    running: number;
    terminated: number;
    error: number;
  };
}

const STATUS_COLORS: Record<string, string> = {
  provisioning: "hsl(38 92% 50%)",
  running: "hsl(174 70% 45%)",
  terminated: "hsl(215 20% 65%)",
  error: "hsl(0 84% 60%)",
};

export function AdminVmStatusChart({ counts }: AdminVmStatusChartProps) {
  const data = [
    { name: "Provisioning", value: counts.provisioning, key: "provisioning" },
    { name: "Running", value: counts.running, key: "running" },
    { name: "Terminated", value: counts.terminated, key: "terminated" },
    { name: "Error", value: counts.error, key: "error" },
  ].filter((d) => d.value > 0);

  const config = Object.fromEntries(
    data.map((d) => [
      d.key,
      { label: d.name, color: STATUS_COLORS[d.key] },
    ]),
  );

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg font-bold">VM Status</CardTitle>
        <CardDescription>Current VM inventory</CardDescription>
      </CardHeader>
      <CardContent>
        {data.length === 0 ? (
          <div className="flex items-center justify-center py-12 text-muted-foreground text-sm">
            No VMs yet
          </div>
        ) : (
          <ChartContainer config={config} className="h-[260px] w-full">
            <PieChart>
              <ChartTooltip
                content={
                  <ChartTooltipContent
                    formatter={(value, name) => (
                      <div className="flex items-center justify-between gap-4">
                        <span className="text-muted-foreground">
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
              <Pie
                data={data}
                dataKey="value"
                nameKey="name"
                cx="50%"
                cy="50%"
                innerRadius={60}
                outerRadius={90}
                paddingAngle={2}
              >
                {data.map((entry) => (
                  <Cell key={entry.key} fill={`var(--color-${entry.key})`} />
                ))}
              </Pie>
            </PieChart>
          </ChartContainer>
        )}
      </CardContent>
    </Card>
  );
}
