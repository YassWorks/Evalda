import { Suspense } from "react";
import { createClient } from "@/lib/supabase/server";
import { redirect } from "next/navigation";

async function DatascGuard({ children }: { children: React.ReactNode }) {
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();

  if (user) {
    const { data: profile } = await supabase
      .from("profiles")
      .select("competition, role")
      .eq("id", user.id)
      .single();

    if (profile?.role === "admin") return <>{children}</>;

    if (profile?.competition && profile.competition !== "datasc") {
      redirect(`/${profile.competition}`);
    }
  }

  return <>{children}</>;
}

export default function DatascLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <Suspense fallback={null}>
      <DatascGuard>{children}</DatascGuard>
    </Suspense>
  );
}
