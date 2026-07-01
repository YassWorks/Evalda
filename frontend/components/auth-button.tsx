import { createClient } from "@/lib/supabase/server";
import { LogoutButton } from "./logout-button";

async function AuthLogoutButton() {
  const supabase = await createClient();
  const { data } = await supabase.auth.getClaims();
  const user = data?.claims;

  if (!user) return null;

  return <LogoutButton />;
}

export { AuthLogoutButton };
