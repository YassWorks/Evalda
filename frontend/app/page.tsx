import { Suspense } from "react";
import Link from "next/link";
import { redirect } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Logo } from "@/components/layout/logo";
import { ThemeSwitcher } from "@/components/theme-switcher";
import { AuthLogoutButton } from "@/components/auth-button";
import { createClient } from "@/lib/supabase/server";
import { ArrowRight } from "lucide-react";

async function RedirectIfEnrolled() {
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

    if (profile?.role === "admin") {
      redirect("/admin");
    }

    if (profile?.competition) {
      redirect(`/${profile.competition}`);
    }
  }

  return null;
}

async function AuthButtons() {
  const supabase = await createClient();
  const { data } = await supabase.auth.getClaims();
  const user = data?.claims;

  if (!user) {
    return (
      <>
        <Button asChild size="sm" variant="outline">
          <Link href="/auth/login">Sign in</Link>
        </Button>
        <Button asChild size="sm">
          <Link href="/auth/sign-up">Sign up</Link>
        </Button>
      </>
    );
  }

  return (
    <Suspense fallback={null}>
      <AuthLogoutButton />
    </Suspense>
  );
}

export default function Home() {
  return (
    <>
      <Suspense fallback={null}>
        <RedirectIfEnrolled />
      </Suspense>

      <main className="flex-1 w-full flex flex-col items-center">
        <header className="w-full border-b sticky top-0 z-40 bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60">
          <div className="w-full max-w-5xl mx-auto flex items-center justify-between h-14 px-5">
            <Link href="/" className="flex items-center shrink-0">
              <Logo />
            </Link>
            <div className="flex items-center gap-1.5">
              <ThemeSwitcher />
              <Suspense>
                <AuthButtons />
              </Suspense>
            </div>
          </div>
        </header>

        <section className="relative w-full flex-1 flex flex-col items-center justify-center px-5 py-24 sm:py-32">
          <div className="perspective-grid" />

          <div className="relative z-10 max-w-2xl mx-auto text-center space-y-6">
            <h1 className="text-4xl sm:text-5xl md:text-6xl font-bold tracking-tight leading-[1.1]">
              Welcome to{" "}
              <span className="text-gradient-teal">Evalda</span>
            </h1>
            <div className="flex flex-col sm:flex-row items-center justify-center gap-3 pt-2">
              <Button asChild size="lg" className="px-6">
                <Link href="/auth/sign-up">
                  Get Started
                  <ArrowRight className="ml-2 h-4 w-4" />
                </Link>
              </Button>
              <Button asChild size="lg" variant="outline" className="px-6">
                <Link href="/auth/login">Sign in</Link>
              </Button>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t bg-muted/30">
        <div className="max-w-5xl mx-auto px-5 py-6 text-center">
          <p className="text-xs text-muted-foreground">
            © 2026 Platform. All rights reserved.
          </p>
        </div>
      </footer>
    </>
  );
}
