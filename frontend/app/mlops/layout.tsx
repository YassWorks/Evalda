import { Suspense } from "react";
import { createClient } from "@/lib/supabase/server";
import { redirect } from "next/navigation";

async function MlopsGuard({ children }: { children: React.ReactNode }) {
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();

  // Logged-in participants are locked to their own competition. Anonymous
  // visitors fall through to public pages (docs/leaderboard/faq); the nested
  // submit/team/admin layouts enforce auth for the protected sections.
  if (user) {
    const { data: profile } = await supabase
      .from("profiles")
      .select("competition, role")
      .eq("id", user.id)
      .single();

    if (profile?.role === "admin") return <>{children}</>;

    if (profile?.competition && profile.competition !== "mlops") {
      redirect(`/${profile.competition}`);
    }
  }

  return <>{children}</>;
}

export default function MlopsLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <Suspense fallback={null}>
      <MlopsGuard>{children}</MlopsGuard>
    </Suspense>
  );
}
