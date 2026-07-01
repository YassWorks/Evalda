"use client";

import { useState, useRef, useEffect } from "react";
import { Menu, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import Link from "next/link";
import { getNavLinks, type CompetitionSlug } from "@/lib/competition";

export function MobileNavMenu({
  children,
  competition = "datasc",
}: {
  children: React.ReactNode;
  competition?: CompetitionSlug;
}) {
  const NAV_LINKS = getNavLinks(competition);
  const [open, setOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    }
    if (open) {
      document.addEventListener("mousedown", handleClickOutside);
    }
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, [open]);

  return (
    <div ref={menuRef} className="relative">
      <Button
        variant="ghost"
        size="icon"
        className="h-8 w-8"
        onClick={() => setOpen(!open)}
        aria-label="Toggle menu"
      >
        {open ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
      </Button>

      {open && (
        <div
          className="absolute right-0 top-full mt-2 w-52 rounded-lg border bg-background shadow-md p-2 flex flex-col z-50"
          onClick={() => setOpen(false)}
        >
          <div className="flex flex-col gap-0.5 pb-2 mb-2 border-b">
            {NAV_LINKS.map((link) => (
              <Link
                key={link.href}
                href={link.href}
                className="px-3 py-2 text-sm rounded-md hover:bg-muted transition-colors text-muted-foreground hover:text-foreground"
              >
                {link.label}
              </Link>
            ))}
          </div>
          <div className="flex flex-col gap-0.5">{children}</div>
        </div>
      )}
    </div>
  );
}
