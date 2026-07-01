import { createClient } from "@/lib/supabase/server";
import { redirect } from "next/navigation";
import { Suspense } from "react";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { AdminOverviewTab } from "@/components/admin/admin-overview-tab";
import { AdminDatascTab } from "@/components/admin/admin-datasc-tab";
import { AdminMlopsTab } from "@/components/admin/admin-mlops-tab";
import { AdminPageSkeleton } from "@/components/admin/admin-page-skeleton";
import {
  getAdminOverview,
  getDatascAdminAnalytics,
  getDatascSubmissionsOverTime,
  getDatascScoreDistribution,
  getDatascAdminTeams,
  getDatascAdminSubmissions,
  getMlopsAdminAnalytics,
  getMlopsSubmissionsOverTime,
  getMlopsChallengeBreakdown,
  getMlopsAdminTeams,
  getMlopsAdminSubmissions,
  getMlopsAdminVms,
} from "@/lib/actions/admin";
import { Activity, Brain, Cpu } from "lucide-react";

async function AdminContent() {
  const supabase = await createClient();

  const {
    data: { user },
  } = await supabase.auth.getUser();

  if (!user) {
    return redirect("/auth/login");
  }

  const { data: profile } = await supabase
    .from("profiles")
    .select("role")
    .eq("id", user.id)
    .single();

  if (profile?.role !== "admin") {
    return redirect("/");
  }

  const [
    overview,
    datascAnalytics,
    datascSubmissionsOverTime,
    datascScoreDistribution,
    datascTeams,
    datascSubmissions,
    mlopsAnalytics,
    mlopsSubmissionsOverTime,
    mlopsChallengeBreakdown,
    mlopsTeams,
    mlopsSubmissions,
    mlopsVms,
  ] = await Promise.all([
    getAdminOverview(),
    getDatascAdminAnalytics(),
    getDatascSubmissionsOverTime(),
    getDatascScoreDistribution(),
    getDatascAdminTeams(),
    getDatascAdminSubmissions(),
    getMlopsAdminAnalytics(),
    getMlopsSubmissionsOverTime(),
    getMlopsChallengeBreakdown(),
    getMlopsAdminTeams(),
    getMlopsAdminSubmissions(),
    getMlopsAdminVms(),
  ]);

  return (
    <div className="flex-1 w-full flex flex-col gap-6 py-8">
      <div className="space-y-2">
        <h1 className="text-3xl font-bold tracking-tight">Admin Dashboard</h1>
        <p className="text-muted-foreground">
          Platform overview, Data Science, and MLOps in one place
        </p>
      </div>

      <Tabs defaultValue="overview" className="w-full">
        <TabsList className="w-full sm:w-auto grid grid-cols-3 sm:inline-flex">
          <TabsTrigger value="overview" className="gap-1.5">
            <Activity className="h-4 w-4" />
            <span className="hidden sm:inline">Overview</span>
            <span className="sm:hidden">Overview</span>
          </TabsTrigger>
          <TabsTrigger value="datasc" className="gap-1.5">
            <Brain className="h-4 w-4" />
            <span className="hidden sm:inline">Data Science</span>
            <span className="sm:hidden">Data Science</span>
          </TabsTrigger>
          <TabsTrigger value="mlops" className="gap-1.5">
            <Cpu className="h-4 w-4" />
            <span className="hidden sm:inline">MLOps</span>
            <span className="sm:hidden">MLOps</span>
          </TabsTrigger>
        </TabsList>

        <TabsContent value="overview" className="mt-6">
          <AdminOverviewTab analytics={overview} />
        </TabsContent>

        <TabsContent value="datasc" className="mt-6">
          <AdminDatascTab
            analytics={datascAnalytics}
            buckets={datascSubmissionsOverTime.buckets}
            scoreBuckets={datascScoreDistribution.buckets}
            teams={datascTeams}
            submissions={datascSubmissions.submissions}
            submissionsTotal={datascSubmissions.total}
          />
        </TabsContent>

        <TabsContent value="mlops" className="mt-6">
          <AdminMlopsTab
            analytics={mlopsAnalytics}
            buckets={mlopsSubmissionsOverTime.buckets}
            challengeBreakdown={mlopsChallengeBreakdown.challenges}
            teams={mlopsTeams}
            submissions={mlopsSubmissions.submissions}
            submissionsTotal={mlopsSubmissions.total}
            vms={mlopsVms}
          />
        </TabsContent>
      </Tabs>
    </div>
  );
}

export default function AdminPage() {
  return (
    <Suspense fallback={<AdminPageSkeleton />}>
      <AdminContent />
    </Suspense>
  );
}
