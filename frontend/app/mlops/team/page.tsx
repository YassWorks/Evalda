import { createClient } from "@/lib/supabase/server";
import { redirect } from "next/navigation";
import { MlopsTeamInfo } from "@/components/mlops/mlops-team-info";
import { NoTeamState } from "@/components/team/no-team-state";

export default async function MlopsTeamPage() {
  const supabase = await createClient();

  const {
    data: { user },
  } = await supabase.auth.getUser();

  if (!user) {
    return redirect("/auth/login");
  }

  const { data: profile } = await supabase
    .from("profiles")
    .select("team_id")
    .eq("id", user.id)
    .single();

  if (profile?.team_id) {
    const { data: team } = await supabase
      .from("mlops_teams")
      .select("*")
      .eq("id", profile.team_id)
      .single();

    const { data: members } = await supabase
      .from("profiles")
      .select("id, email, role, created_at")
      .eq("team_id", profile.team_id)
      .order("created_at", { ascending: true });

    return (
      <div className="pb-24">
        <MlopsTeamInfo team={team} members={members || []} currentUserId={user.id} />
      </div>
    );
  }

  return (
    <div className="pb-24">
      <NoTeamState />
    </div>
  );
}
