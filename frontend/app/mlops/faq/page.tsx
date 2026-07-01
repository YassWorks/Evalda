"use client";

import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { ChevronDown } from "lucide-react";
import { useState } from "react";
import { cn } from "@/lib/utils";

const FAQS = [
  {
    question: "Where is my team? I don\u2019t see a way to create one.",
    answer:
      "Teams are pre-assigned based on the registration form you filled out. Just sign up on Evalda with the same email and you\u2019ll be placed in your team automatically.",
  },
  {
    question: "How do the challenges work?",
    answer:
      "Challenges unlock one at a time on a schedule. For the open challenge, you launch a dedicated VM, build your solution on it over SSH, and submit to have it graded live. Only the currently open challenge is launchable; once its window closes, it locks.",
  },
  {
    question: "Do I upload files or a repo?",
    answer:
      "No. There\u2019s nothing to zip or upload. You build your solution directly on the VM we give you, then hit Submit, and the grader benchmarks your live endpoint over the network.",
  },
  {
    question: "How do I access the VM?",
    answer:
      "Launch the VM from the challenge page, then SSH in using the connection details shown there. You get full root access, the model you\u2019ll work with is already on the box.",
  },
  {
    question: "Can I install my own tools or use any libraries?",
    answer:
      "Yes. The VM is yours, full root, open internet, install whatever you need. The grader only looks at how your endpoint behaves, not what\u2019s on the box.",
  },
  {
    question: "What counts as an attempt?",
    answer:
      "Any grade that produces a verdict, even a failing one, uses an attempt. Failures on our side (provisioning or grader errors) are free and never count against you. Your remaining attempts are shown on the challenge page.",
  },
  {
    question: "How is a challenge scored?",
    answer:
      "Correctness comes first, a wrong solution scores zero and speed can\u2019t buy it back. Once correct, your behavior under load (throughput, latency, reliability) or how far you progress determines the rest. Each challenge is worth up to its point value, and only your best accepted score per challenge counts. The exact formula is on each challenge\u2019s page.",
  },
  {
    question: "What if my VM is down or unreachable during grading?",
    answer:
      "Grading starts with a health check. If your VM doesn\u2019t respond, the grade is 0. Keep your stack up and stable, self-inflicted breakage isn\u2019t excused.",
  },
  {
    question: "Can I just hardcode the answers?",
    answer:
      "No. Inputs are generated fresh on every grade and the expected answers are recomputed for the exact inputs sent. Hardcoding or replaying a previous run scores nothing, your solution has to actually work.",
  },
  {
    question: "Can I keep submitting?",
    answer:
      "Yes, up to your attempt limit and while the challenge\u2019s window is still open. Only your best accepted score on each challenge counts toward the leaderboard.",
  },
  {
    question: "What happens when a challenge window closes?",
    answer:
      "It locks, you can no longer launch its VM or submit to it. The next challenge unlocks on schedule and appears on the Challenges page automatically.",
  },
  {
    question: "Why can\u2019t I see other team names on the leaderboard?",
    answer:
      "The leaderboard is anonymous by design. You can only see your own team\u2019s name, everyone else appears as a rank and score only.",
  },
  {
    question: "Do I need my own cloud account?",
    answer:
      "No. We provision the VM for you. There\u2019s nothing to set up on your own machine beyond an SSH client.",
  },
];

function FaqItem({ question, answer }: { question: string; answer: string }) {
  const [open, setOpen] = useState(false);

  return (
    <Collapsible open={open} onOpenChange={setOpen}>
      <CollapsibleTrigger className="flex w-full items-start justify-between gap-4 py-4 text-left group">
        <span className="text-sm font-medium leading-relaxed group-hover:text-foreground transition-colors">
          {question}
        </span>
        <ChevronDown
          className={cn(
            "h-4 w-4 shrink-0 text-muted-foreground transition-transform duration-200 mt-0.5",
            open && "rotate-180",
          )}
        />
      </CollapsibleTrigger>
      <CollapsibleContent className="pb-4">
        <p className="text-sm text-muted-foreground leading-relaxed">
          {answer}
        </p>
      </CollapsibleContent>
    </Collapsible>
  );
}

export default function MlopsFaqPage() {
  return (
    <div className="flex justify-center">
      <div className="max-w-3xl space-y-10 w-full pb-12">
        <div className="space-y-3">
          <h1 className="text-3xl font-bold tracking-tight">FAQ</h1>
          <p className="text-muted-foreground text-m leading-relaxed">
            Answers to common questions about the MLOps Challenge.
          </p>
        </div>

        <div className="rounded-lg border bg-muted/30 p-5 space-y-1">
          <p className="text-sm font-medium">Don&apos;t see your question?</p>
          <p className="text-sm text-muted-foreground">
            Check the{" "}
            <a
              href="/mlops/docs"
              target="_blank"
              className="text-foreground underline underline-offset-4"
            >
              documentation
            </a>{" "}
            or reach out to the organizers directly.
          </p>
        </div>

        <div className="divide-y">
          {FAQS.map((item) => (
            <FaqItem
              key={item.question}
              question={item.question}
              answer={item.answer}
            />
          ))}
        </div>
      </div>
    </div>
  );
}
