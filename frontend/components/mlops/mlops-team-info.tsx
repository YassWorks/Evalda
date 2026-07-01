"use client";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { TeamHeader } from "@/components/team/team-header";
import { TeamStats } from "@/components/team/team-stats";
import { TeamMembersTable } from "@/components/team/team-members-table";
import { MlopsTeamSubmissionsHistory } from "@/components/mlops/mlops-team-submissions-history";
import type { DatascTeam, DatascTeamMember } from "@/lib/types";

interface MlopsTeamInfoProps {
  team: DatascTeam | null;
  members: DatascTeamMember[];
  currentUserId: string;
}

// Mirrors TeamInfo but swaps in the MLOps submissions history (different schema +
// endpoint). The header/stats/members pieces are competition-agnostic.
export function MlopsTeamInfo({ team, members, currentUserId }: MlopsTeamInfoProps) {
  if (!team) {
    return (
      <Alert>
        <AlertDescription>Team information not available</AlertDescription>
      </Alert>
    );
  }

  return (
    <div className="space-y-6 relative">
      <TeamHeader teamName={team.name} />
      <TeamStats
        submissionsCount={team.submissions_count}
        bestScore={team.best_score}
        membersCount={members.length}
      />
      <TeamMembersTable
        members={members}
        currentUserId={currentUserId}
        creatorId={team.creator_id}
      />
      <div className="min-w-0">
        <MlopsTeamSubmissionsHistory />
      </div>
    </div>
  );
}
