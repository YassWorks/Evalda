import { AppLayoutWrapper } from "@/components/layout/app-layout-wrapper";
import { createClient } from "@/lib/supabase/server";
import { redirect } from "next/navigation";
import { Suspense } from "react";

async function MlopsSubmitLayoutContent({
  children,
}: {
  children: React.ReactNode;
}) {
  const supabase = await createClient();

  const {
    data: { user },
  } = await supabase.auth.getUser();

  if (!user) {
    redirect("/auth/login");
  }

  const { data: profile } = await supabase
    .from("profiles")
    .select("team_id")
    .eq("id", user.id)
    .single();

  if (!profile?.team_id) {
    redirect("/mlops/team");
  }

  return <AppLayoutWrapper competition="mlops">{children}</AppLayoutWrapper>;
}

export default function MlopsSubmitLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <Suspense
      fallback={
        <AppLayoutWrapper competition="mlops">
          <div />
        </AppLayoutWrapper>
      }
    >
      <MlopsSubmitLayoutContent>{children}</MlopsSubmitLayoutContent>
    </Suspense>
  );
}
