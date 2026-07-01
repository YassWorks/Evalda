-- recompute teams.best_score from accepted submissions.
create or replace function public.datasc_update_best_score(p_team_id uuid)
returns void
language sql
security definer
set search_path = public
as $$
    update public.datasc_teams
    set best_score = coalesce(
        (select max(final_score)
         from public.datasc_submissions
         where team_id = p_team_id
           and status = 'accepted'),
        0.0
    )
    where id = p_team_id;
$$;


grant execute on function public.datasc_update_best_score(uuid) to service_role;
