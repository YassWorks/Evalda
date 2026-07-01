import Link from "next/link";
import Image from "next/image";
import {
  getFooterResourceLinks,
  getFooterQuickLinks,
  ORGANIZER,
  type CompetitionSlug,
} from "@/lib/competition";

export function Footer({ competition = "datasc" }: { competition?: CompetitionSlug }) {
  const resourceLinks = getFooterResourceLinks(competition);
  const quickLinks = getFooterQuickLinks(competition);
  return (
    <footer className="border-t bg-muted/30">
      <div className="max-w-5xl mx-auto px-5 py-8">
        <div className="flex flex-col sm:flex-row gap-8 sm:gap-12 mb-8">
          <div className="min-w-[120px]">
            <h4 className="text-xs font-semibold uppercase tracking-wider mb-3">Resources</h4>
            <ul className="space-y-2">
              {resourceLinks.map((link) => (
                <li key={link.href}>
                  <Link
                    href={link.href}
                    className="text-sm text-muted-foreground hover:text-foreground transition-colors"
                  >
                    {link.label}
                  </Link>
                </li>
              ))}
            </ul>
          </div>

          <div className="min-w-[120px]">
            <h4 className="text-xs font-semibold uppercase tracking-wider mb-3">Navigate</h4>
            <ul className="space-y-2">
              {quickLinks.map((link) => (
                <li key={link.href}>
                  <Link
                    href={link.href}
                    className="text-sm text-muted-foreground hover:text-foreground transition-colors"
                  >
                    {link.label}
                  </Link>
                </li>
              ))}
            </ul>
          </div>

          <div className="sm:ml-auto">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground/60 mb-3">
              Brought to you by
            </h4>
            <div className="flex flex-wrap items-center gap-3">
              <Image
                src={ORGANIZER.logoLight}
                alt={ORGANIZER.name}
                width={48}
                height={48}
                className="h-8 w-auto block dark:hidden object-contain"
              />
              <Image
                src={ORGANIZER.logoDark}
                alt={ORGANIZER.name}
                width={48}
                height={48}
                className="h-8 w-auto hidden dark:block object-contain"
              />
            </div>
          </div>
        </div>

        <div className="border-t pt-5 flex justify-center">
          <p className="text-xs text-muted-foreground text-center">
            © 2026 Evalda. All rights reserved.
          </p>
        </div>
      </div>
    </footer>
  );
}
