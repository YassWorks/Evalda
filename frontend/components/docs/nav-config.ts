import type { CompetitionSlug } from "@/lib/competition";

export interface NavItem {
  id: string;
  title: string;
  href: string;
  badge?: string;
}

export interface NavGroup {
  label: string;
  items: NavItem[];
}

function docsBase(slug: CompetitionSlug): string {
  return `/${slug}/docs`;
}

export function getDocsNav(slug: CompetitionSlug): NavGroup[] {
  const base = docsBase(slug);

  const datascConfig: NavGroup[] = [
    {
      label: "Getting Started",
      items: [
        { id: "introduction", title: "Introduction", href: `${base}#introduction` },
        { id: "quick-start", title: "Quick Start", href: `${base}#quick-start` },
        { id: "platform-overview", title: "Platform Overview", href: `${base}#platform-overview` },
      ],
    },
    {
      label: "Building Your Model",
      items: [
        { id: "the-dataset", title: "The Dataset", href: `${base}#the-dataset` },
        { id: "solution-template", title: "solution.py Template", href: `${base}#solution-template` },
        { id: "the-environment", title: "The Environment", href: `${base}#the-environment` },
        { id: "submission-format", title: "Packaging", href: `${base}#submission-format` },
      ],
    },
    {
      label: "Scoring & Limits",
      items: [
        { id: "scoring-system", title: "Scoring System", href: `${base}#scoring-system` },
        { id: "submission-limits", title: "Submission Limits", href: `${base}#submission-limits` },
        { id: "leaderboard", title: "Leaderboard", href: `${base}#leaderboard` },
      ],
    },
    {
      label: "Teams & Rules",
      items: [
        { id: "your-team", title: "Your Team", href: `${base}#your-team` },
        { id: "competition-rules", title: "Competition Rules", href: `${base}#competition-rules` },
        { id: "academic-integrity", title: "Academic Integrity", href: `${base}#academic-integrity` },
      ],
    },
    {
      label: "Reference",
      items: [
        { id: "allowed-model-formats", title: "Model Formats", href: `${base}#allowed-model-formats` },
        { id: "submission-constraints", title: "Constraints", href: `${base}#submission-constraints` },
      ],
    },
  ];

  const mlopsConfig: NavGroup[] = [
    {
      label: "Getting Started",
      items: [
        { id: "introduction", title: "Introduction", href: `${base}#introduction` },
        { id: "quick-start", title: "Quick Start", href: `${base}#quick-start` },
        { id: "platform-overview", title: "Platform Overview", href: `${base}#platform-overview` },
      ],
    },
    {
      label: "How Grading Works",
      items: [
        { id: "your-vm", title: "Your VM", href: `${base}#your-vm` },
        { id: "black-box-grading", title: "Black-Box Grading", href: `${base}#black-box-grading` },
        { id: "fresh-inputs", title: "Fresh Inputs", href: `${base}#fresh-inputs` },
      ],
    },
    {
      label: "Scoring & Attempts",
      items: [
        { id: "scoring", title: "Scoring", href: `${base}#scoring` },
        { id: "attempts", title: "Attempts", href: `${base}#attempts` },
        { id: "leaderboard", title: "Leaderboard", href: `${base}#leaderboard` },
      ],
    },
    {
      label: "Teams & Rules",
      items: [
        { id: "your-team", title: "Your Team", href: `${base}#your-team` },
        { id: "competition-rules", title: "Competition Rules", href: `${base}#competition-rules` },
      ],
    },
  ];

  if (slug === "mlops") return mlopsConfig;
  return datascConfig;
}
