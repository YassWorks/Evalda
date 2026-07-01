"use client";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { TeamHeader } from "@/components/team/team-header";
import { TeamStats } from "@/components/team/team-stats";
import { TeamMembersTable } from "@/components/team/team-members-table";
import { TeamSubmissionsHistory } from "@/components/team/team-submissions-history";
import type { DatascTeam, DatascTeamMember } from "@/lib/types";

interface TeamInfoProps {
  team: DatascTeam | null;
  members: DatascTeamMember[];
  currentUserId: string;
}

export function TeamInfo({ team, members, currentUserId }: TeamInfoProps) {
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
        <TeamSubmissionsHistory />
      </div>
    </div>
  );
}
