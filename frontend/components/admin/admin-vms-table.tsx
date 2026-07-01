"use client";

import { useState } from "react";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Search } from "lucide-react";
import type { MlopsVmEntry } from "@/lib/types";

interface AdminVmsTableProps {
  vms: MlopsVmEntry[];
}

const statusVariant = (status: string) => {
  switch (status) {
    case "running":
      return "default";
    case "provisioning":
      return "secondary";
    case "error":
      return "destructive";
    default:
      return "outline";
  }
};

export function AdminVmsTable({ vms }: AdminVmsTableProps) {
  const [searchQuery, setSearchQuery] = useState("");

  const filtered = vms.filter((vm) =>
    (vm.team_name ?? "").toLowerCase().includes(searchQuery.toLowerCase()),
  );

  return (
    <Card className="flex flex-col h-full">
      <CardHeader>
        <CardTitle>VM Inventory</CardTitle>
        <CardDescription>{vms.length} VMs provisioned</CardDescription>
        <div className="relative mt-2">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            placeholder="Search by team name..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="pl-9"
          />
        </div>
      </CardHeader>
      <CardContent className="flex-1 flex flex-col">
        {filtered.length === 0 ? (
          <div className="flex items-center justify-center py-8 text-muted-foreground text-sm">
            No VMs found
          </div>
        ) : (
          <div className="border rounded-lg overflow-x-auto flex-1">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Team</TableHead>
                  <TableHead>Challenge</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="hidden sm:table-cell">IP</TableHead>
                  <TableHead className="hidden md:table-cell">Endpoint</TableHead>
                  <TableHead className="hidden lg:table-cell">Expires</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {filtered.map((vm) => (
                  <TableRow key={vm.id}>
                    <TableCell className="font-medium">
                      {vm.team_name ?? "Unknown"}
                    </TableCell>
                    <TableCell>
                      <Badge variant="outline">
                        {vm.challenge.replace("_", " ")}
                      </Badge>
                    </TableCell>
                    <TableCell>
                      <Badge variant={statusVariant(vm.status)}>{vm.status}</Badge>
                    </TableCell>
                    <TableCell className="hidden sm:table-cell text-muted-foreground text-sm">
                      {vm.public_ip ?? "—"}
                    </TableCell>
                    <TableCell className="hidden md:table-cell">
                      {vm.endpoint_url ? (
                        <a
                          href={vm.endpoint_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="text-sm text-primary hover:underline truncate max-w-[160px] inline-block"
                        >
                          {vm.endpoint_url.replace(/^https?:\/\//, "")}
                        </a>
                      ) : (
                        <span className="text-muted-foreground text-sm">—</span>
                      )}
                    </TableCell>
                    <TableCell className="hidden lg:table-cell text-muted-foreground text-sm">
                      {vm.expires_at
                        ? new Date(vm.expires_at).toLocaleString()
                        : "—"}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
