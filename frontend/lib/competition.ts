import {
  Clock,
  Layers,
  Send,
  Brain,
  Zap,
  Shield,
  BarChart3,
  Code2,
  Box,
  Activity,
  Server,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

export type CompetitionSlug = "datasc" | "mlops";

// Event branding shown in the footer. Swap this out for your own organizer
// when adapting Evalda for a new event.
export const ORGANIZER = {
  name: "IEEE",
  logoLight: "/ieee_logo.svg",
  logoDark: "/ieee_logo_dark.svg",
};

export interface NavLink {
  href: string;
  label: string;
}

export interface StatItem {
  icon: LucideIcon;
  label: string;
  value: string;
}

export interface FeatureItem {
  icon: LucideIcon;
  title: string;
  description: string;
}

export interface PhaseItem {
  icon: LucideIcon;
  title: string;
  duration: string;
  steps: { icon: LucideIcon; text: string }[];
}

export interface CompetitionConfig {
  slug: CompetitionSlug;
  name: string;
  navbarSubmitLabel: string;
  paths: {
    docs: string;
    leaderboard: string;
    faq: string;
    team: string;
    submit: string;
  };
  landing: {
    badge: string;
    headlineStart: string;
    headlineEnd: string;
    subheadline: string;
    stats: {
      icon: LucideIcon;
      label: string;
      value: string;
    }[];
    features: {
      icon: LucideIcon;
      title: string;
      description: string;
    }[];
    timelineTitle: string;
    timelineSubtitle: string;
    phases: {
      icon: LucideIcon;
      title: string;
      duration: string;
      steps: { icon: LucideIcon; text: string }[];
    }[];
    ctaTitle: string;
    ctaDescription: string;
  };
  metadata: {
    title: string;
    description: string;
  };
}

export const DATASC_CONFIG: CompetitionConfig = {
  slug: "datasc",
  name: "AINS Data Science",
  navbarSubmitLabel: "Submit",
  paths: {
    docs: "/datasc/docs",
    leaderboard: "/datasc/leaderboard",
    faq: "/datasc/faq",
    team: "/datasc/team",
    submit: "/datasc/submit",
  },
  landing: {
    badge: "AINS Data Science",
    headlineStart: "Train. Submit.",
    headlineEnd: "Compete.",
    subheadline:
      "Build a machine learning model, submit it to the automated judge, and climb the leaderboard, all in 8 hours.",
    stats: [
      { icon: Clock, label: "Duration", value: "8 hours" },
      { icon: Zap, label: "Judging", value: "Real-time" },
      { icon: Send, label: "Submissions", value: "20 per team" },
    ],
    features: [
      {
        icon: Brain,
        title: "Any Framework",
        description:
          "scikit-learn, PyTorch, TensorFlow, XGBoost, LightGBM, use whatever fits your approach.",
      },
      {
        icon: Zap,
        title: "Real-Time Scoring",
        description:
          "Submit your model and watch the evaluation stream live. AUC-ROC, size, and latency, scored instantly.",
      },
      {
        icon: Shield,
        title: "Sandboxed Execution",
        description:
          "Every submission runs in an isolated container. Your code, your dependencies, zero interference.",
      },
      {
        icon: BarChart3,
        title: "Live Leaderboard",
        description:
          "Anonymous rankings that update after every accepted submission. Only you can see your team name.",
      },
    ],
    timelineTitle: "How it works",
    timelineSubtitle: "From dataset to leaderboard in 8 hours.",
    phases: [
      {
        icon: Code2,
        title: "Build your model",
        duration: "Train + 3 functions",
        steps: [
          { icon: Code2, text: "Train on the provided dataset with any Python ML framework" },
          { icon: Code2, text: "Implement preprocess, load_model, predict in solution.py" },
          { icon: Code2, text: "Iterate locally until you're happy with it" },
        ],
      },
      {
        icon: Send,
        title: "Submit & score",
        duration: "Real-time results",
        steps: [
          { icon: Send, text: "Zip your solution, model, and requirements" },
          { icon: Zap, text: "Upload on the Submit page" },
          { icon: BarChart3, text: "Watch the evaluation stream and climb the leaderboard" },
        ],
      },
    ],
    ctaTitle: "Ready to compete?",
    ctaDescription:
      "Register with the email you used in the signup form. Your team is already waiting.",
  },
  metadata: {
    title: "AINS Data Science - Evalda",
    description: "The AINS Data Science Online Judge Platform",
  },
};

export const MLOPS_CONFIG: CompetitionConfig = {
  slug: "mlops",
  name: "MLOps Challenge",
  navbarSubmitLabel: "Challenges",
  paths: {
    docs: "/mlops/docs",
    leaderboard: "/mlops/leaderboard",
    faq: "/mlops/faq",
    team: "/mlops/team",
    submit: "/mlops/submit",
  },
  landing: {
    badge: "MLOps Challenge",
    headlineStart: "Serve. Scale.",
    headlineEnd: "Ship.",
    subheadline:
      "Spin up a real cloud VM, build a production-grade ML system around a model that's already trained, and get it graded live, one challenge at a time.",
    stats: [
      { icon: Layers, label: "Challenges", value: "3" },
      { icon: BarChart3, label: "Total points", value: "3000" },
      { icon: Server, label: "Per team", value: "Dedicated VM" },
    ],
    features: [
      {
        icon: Server,
        title: "Real Cloud VMs",
        description:
          "Every challenge hands your team a dedicated VM. Full SSH, full root, open internet, build it however you want.",
      },
      {
        icon: Activity,
        title: "Live Black-Box Grading",
        description:
          "Hit Submit and the grader benchmarks your endpoint over the network. Correctness and performance, measured in real time.",
      },
      {
        icon: Shield,
        title: "Fresh Inputs Every Grade",
        description:
          "Inputs are generated fresh on every grade, so nothing can be hardcoded or replayed. Your solution has to actually work.",
      },
      {
        icon: Layers,
        title: "Unlocks One at a Time",
        description:
          "Challenges open on a schedule. Focus on the live one and submit before its window closes.",
      },
    ],
    timelineTitle: "How a challenge works",
    timelineSubtitle: "Launch a VM, build your solution, get graded live.",
    phases: [
      {
        icon: Box,
        title: "Launch",
        duration: "Dedicated VM",
        steps: [
          { icon: Box, text: "Open the live challenge and spin up your VM" },
          { icon: Server, text: "SSH in, the model is already on the box" },
        ],
      },
      {
        icon: Code2,
        title: "Build",
        duration: "Any tools",
        steps: [
          { icon: Code2, text: "Build or fix the system around the model" },
          { icon: Shield, text: "Install whatever you need, the VM is yours" },
        ],
      },
      {
        icon: Activity,
        title: "Submit",
        duration: "Real-time",
        steps: [
          { icon: Activity, text: "Submit to benchmark your live endpoint" },
          { icon: BarChart3, text: "Watch your score and climb the leaderboard" },
        ],
      },
    ],
    ctaTitle: "Ready to build?",
    ctaDescription:
      "Register with the email you used in the signup form. Your team is already waiting.",
  },
  metadata: {
    title: "MLOps Challenge - Evalda",
    description: "The MLOps Challenge Online Judge Platform",
  },
};

export const COMPETITIONS: Record<CompetitionSlug, CompetitionConfig> = {
  datasc: DATASC_CONFIG,
  mlops: MLOPS_CONFIG,
};

export function getCompetitionConfig(slug: CompetitionSlug): CompetitionConfig {
  return COMPETITIONS[slug];
}

export function getNavLinks(slug: CompetitionSlug): NavLink[] {
  const cfg = getCompetitionConfig(slug);
  return [
    { href: cfg.paths.docs, label: "Docs" },
    { href: cfg.paths.leaderboard, label: "Leaderboard" },
    { href: cfg.paths.faq, label: "FAQ" },
  ];
}

export function getFooterResourceLinks(slug: CompetitionSlug): NavLink[] {
  const cfg = getCompetitionConfig(slug);
  return [
    { label: "Docs", href: cfg.paths.docs },
    { label: "FAQ", href: cfg.paths.faq },
    { label: "Leaderboard", href: cfg.paths.leaderboard },
  ];
}

export function getFooterQuickLinks(slug: CompetitionSlug): NavLink[] {
  const cfg = getCompetitionConfig(slug);
  return [
    { label: "Home", href: "/" },
    { label: cfg.navbarSubmitLabel, href: cfg.paths.submit },
    { label: "Team", href: cfg.paths.team },
  ];
}
