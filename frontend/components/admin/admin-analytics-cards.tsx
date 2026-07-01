"use client";

import { Card, CardContent } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import type { LucideIcon } from "lucide-react";

export interface AnalyticsCardItem {
  label: string;
  value: string | number;
  sub?: string;
  icon?: LucideIcon;
  className?: string;
}

interface AdminAnalyticsCardsProps {
  items: AnalyticsCardItem[];
  columns?: 2 | 3 | 4;
}

export function AdminAnalyticsCards({
  items,
  columns = 4,
}: AdminAnalyticsCardsProps) {
  const gridCols = {
    2: "grid-cols-2",
    3: "grid-cols-2 lg:grid-cols-3",
    4: "grid-cols-2 lg:grid-cols-4",
  };

  return (
    <div className={cn("grid gap-3", gridCols[columns])}>
      {items.map((item) => (
        <Card key={item.label} className="py-3 px-4">
          <CardContent className="p-0">
            <div className="flex items-start justify-between gap-2">
              <p className="text-xs text-muted-foreground font-medium">
                {item.label}
              </p>
              {item.icon && (
                <item.icon className="h-4 w-4 text-muted-foreground shrink-0" />
              )}
            </div>
            <p
              className={cn(
                "text-2xl font-bold tracking-tight mt-0.5",
                item.className,
              )}
            >
              {item.value}
            </p>
            {item.sub && (
              <p className="text-[11px] text-muted-foreground mt-0.5">
                {item.sub}
              </p>
            )}
          </CardContent>
        </Card>
      ))}
    </div>
  );
}
