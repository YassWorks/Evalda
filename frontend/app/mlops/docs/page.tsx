import Link from "next/link";
import type { TocItem } from "@/components/docs/docs-on-this-page";
import { DocsShell } from "@/components/docs/docs-shell";
import { H2, H3, DocsProse, DocsDivider } from "@/components/docs/blocks/headings";
import { Callout } from "@/components/docs/blocks/callout";
import { CodeBlock } from "@/components/docs/blocks/code-block";
import { StepList } from "@/components/docs/blocks/step-list";
import { Badge } from "@/components/ui/badge";

export const metadata = {
  title: "Documentation - MLOps Challenge",
  description: "Full platform documentation for the MLOps Challenge.",
};

const TOC: TocItem[] = [
  { id: "introduction", text: "Introduction", level: 2 },
  { id: "what-is-mlops-challenge", text: "What is the MLOps Challenge?", level: 3 },
  { id: "challenge-format", text: "Challenge Format", level: 3 },
  { id: "quick-start", text: "Quick Start", level: 2 },
  { id: "platform-overview", text: "Platform Overview", level: 2 },
  { id: "how-grading-works", text: "How Grading Works", level: 2 },
  { id: "your-vm", text: "Your VM", level: 3 },
  { id: "black-box-grading", text: "Black-Box Grading", level: 3 },
  { id: "fresh-inputs", text: "Fresh Inputs", level: 3 },
  { id: "scoring", text: "Scoring", level: 2 },
  { id: "attempts", text: "Attempts", level: 2 },
  { id: "leaderboard", text: "Leaderboard", level: 3 },
  { id: "your-team", text: "Your Team", level: 2 },
  { id: "competition-rules", text: "Competition Rules", level: 2 },
];

const AREAS = [
  {
    title: "Challenges",
    href: "/mlops/submit",
    description: "Open the live challenge, launch your VM, and submit to be graded.",
  },
  {
    title: "Team",
    href: "/mlops/team",
    description: "See your team, members, and your submission history per challenge.",
  },
  {
    title: "Leaderboard",
    href: "/mlops/leaderboard",
    description:
      "Anonymous rankings updated after every accepted submission. Your team name is only visible to you.",
  },
  {
    title: "Docs",
    href: "/mlops/docs",
    description: "You are here. Everything you need to know about the competition.",
  },
];

export default function MlopsDocsPage() {
  return (
    <DocsShell toc={TOC} competition="mlops">
      {/* Page header */}
      <div className="mb-10 space-y-2 pb-8 border-b">
        <Badge variant="secondary" className="text-xs">v1.0</Badge>
        <h1 className="text-3xl font-bold tracking-tight">Documentation</h1>
        <p className="text-muted-foreground text-base leading-relaxed max-w-2xl">
          Everything you need for the MLOps Challenge, how challenges work, how your VM is
          graded, and how scoring is calculated.
        </p>
      </div>

      {/* Introduction */}
      <H2 id="introduction">Introduction</H2>

      <H3 id="what-is-mlops-challenge">What is the MLOps Challenge?</H3>
      <DocsProse>
        The MLOps Challenge is a hands-on competition organized by the IEEE INSAT
        Computer Society Chapter, part of the AINS (Artificial Intelligence National
        Summit) event. You&apos;re
        handed a real cloud VM and a production ML problem, serving a trained model under
        load, scaling it across replicas, fixing a broken pipeline, and you build the
        working system yourself. A grader then benchmarks your solution live over the
        network.
      </DocsProse>

      <H3 id="challenge-format">Challenge Format</H3>
      <DocsProse>
        The competition is a series of independent challenges that{" "}
        unlock one at a time on a schedule. Each challenge gives your team
        a dedicated VM with a model that&apos;s already trained, asks you to build or fix the
        system around it, and is worth a fixed number of points. You can keep submitting for
        the open challenge until its window closes.
      </DocsProse>

      <Callout variant="info" title="Nothing to install locally">
        You work entirely on the VM we provision, over SSH. The grader talks to your VM,
        never to your laptop, so there&apos;s nothing to set up on your own machine.
      </Callout>

      <DocsDivider />

      {/* Quick Start */}
      <H2 id="quick-start">Quick Start</H2>
      <DocsProse>From sign-up to your first score in 5 steps.</DocsProse>

      <StepList
        steps={[
          {
            title: "Register",
            children: (
              <>
                Head to the{" "}
                <a href="/auth/sign-up" className="text-foreground underline underline-offset-4">
                  sign-up page
                </a>{" "}
                and register with the{" "}
                <strong>same email you used in the registration form</strong>. Your team is
                pre-assigned, you&apos;ll be placed automatically.
              </>
            ),
          },
          {
            title: "Check your team",
            children: (
              <>
                Go to the{" "}
                <a href="/mlops/team" className="text-foreground underline underline-offset-4">
                  Team Dashboard
                </a>{" "}
                and confirm your team and teammates are correct. If something&apos;s off,
                contact the organizers immediately.
              </>
            ),
          },
          {
            title: "Open the live challenge",
            children: (
              <>
                Go to the{" "}
                <Link href="/mlops/submit" className="text-foreground underline underline-offset-4">
                  Challenges page
                </Link>
                . Challenges unlock one at a time, only the open one is launchable.
              </>
            ),
          },
          {
            title: "Launch your VM",
            children: (
              <>
                Spin up your team&apos;s dedicated VM for the challenge, then SSH in using
                the connection details shown on the challenge page. The model is already on
                the box.
              </>
            ),
          },
          {
            title: "Build & submit",
            children: (
              <>
                Build or fix the system however you like, then hit Submit. The grader
                benchmarks your live endpoint and streams your score back in real time.
              </>
            ),
          },
        ]}
      />

      <DocsDivider />

      {/* Platform Overview */}
      <H2 id="platform-overview">Platform Overview</H2>
      <DocsProse>Evalda has four main areas, all accessible from the navigation bar.</DocsProse>

      <div className="grid sm:grid-cols-2 gap-3 my-5">
        {AREAS.map((item) => (
          <a
            key={item.href}
            href={item.href}
            className="group rounded-lg border bg-card p-4 hover:bg-muted/40 transition-colors"
          >
            <div className="flex items-center justify-between mb-1.5">
              <span className="text-sm font-semibold">{item.title}</span>
              <span className="text-muted-foreground/30 group-hover:text-muted-foreground/70 transition-colors text-xs">
                →
              </span>
            </div>
            <p className="text-xs text-muted-foreground leading-relaxed">
              {item.description}
            </p>
          </a>
        ))}
      </div>

      <DocsDivider />

      {/* How Grading Works */}
      <H2 id="how-grading-works">How Grading Works</H2>

      <H3 id="your-vm">Your VM</H3>
      <DocsProse>
        Every challenge gives your team a <strong>dedicated VM</strong>. You get full SSH
        and root access, open internet, and can install whatever tools you need, the VM is
        yours. The model you&apos;ll work with is already on it.
      </DocsProse>
      <Callout variant="warning" title="Keep your VM healthy">
        Grading starts with a health check. If your VM is unreachable, or you&apos;ve broken
        it yourself, the grade is <strong>0</strong>. Whatever you change on the box is your
        responsibility.
      </Callout>

      <H3 id="black-box-grading">Black-Box Grading</H3>
      <DocsProse>
        The grader only interacts with your <strong>endpoint over the network</strong>. It
        never reads, trusts, or runs anything on your VM, it sends inputs, reads your
        responses, and times them on its own side. Correctness is checked against a hidden
        reference; performance, throughput, tail latency, and reliability, is measured by
        the grader, not reported by your VM.
      </DocsProse>

      <H3 id="fresh-inputs">Fresh Inputs</H3>
      <DocsProse>
        Inputs are generated or perturbed <strong>fresh on every grade</strong>, and the
        expected answers are recomputed for the exact inputs sent. That means you can&apos;t
        hardcode results or replay a previous run, your solution has to genuinely work on
        whatever it&apos;s handed.
      </DocsProse>

      <DocsDivider />

      {/* Scoring */}
      <H2 id="scoring">Scoring</H2>
      <DocsProse>
        Each challenge has its own scoring shaped to its goal, and the exact formula is shown
        on the challenge&apos;s page. Two rules hold across all of them:
      </DocsProse>

      <div className="grid sm:grid-cols-2 gap-4 my-5">
        <div className="rounded-lg border bg-card p-4 space-y-1.5">
          <span className="text-sm font-semibold">Correctness first</span>
          <p className="text-xs text-muted-foreground leading-relaxed">
            Wrong answers score zero, speed can&apos;t buy them back. A working solution is
            the prerequisite for any points.
          </p>
        </div>
        <div className="rounded-lg border bg-card p-4 space-y-1.5">
          <span className="text-sm font-semibold">Then behavior</span>
          <p className="text-xs text-muted-foreground leading-relaxed">
            Once correct, how well you hold up under load (or how far you progress)
            determines the rest of your score.
          </p>
        </div>
      </div>

      <CodeBlock
        language="formula"
        code={`score = correctness × behavior × max_points

where:
  correctness  must pass a gate before behavior counts
  behavior     throughput / latency / reliability, or progress
  max_points   the challenge's point value (exact shape varies per challenge)`}
      />

      <DocsProse>
        Each challenge is worth up to its point value. Only your{" "}
        <strong>best accepted score per challenge</strong> counts, and your total is the sum
        across every challenge you complete.
      </DocsProse>

      <DocsDivider />

      {/* Attempts */}
      <H2 id="attempts">Attempts</H2>
      <DocsProse>
        Each team has a <strong>limited number of attempts per challenge</strong>. A grade
        that produces a verdict, even a failing one, uses an attempt. Failures on our side
        (provisioning or grader errors) are free and never count against you.
      </DocsProse>
      <DocsProse>
        Your remaining attempts are always visible on the{" "}
        <Link href="/mlops/submit" className="text-foreground underline underline-offset-4">
          challenge page
        </Link>
        .
      </DocsProse>

      <H3 id="leaderboard">Leaderboard</H3>
      <DocsProse>
        The leaderboard is <strong>anonymous by design</strong>, team names are hidden from
        everyone. You can only see your own team&apos;s name on the board. Your rank reflects
        your best accepted score on each challenge, summed.
      </DocsProse>

      <DocsDivider />

      {/* Your Team */}
      <H2 id="your-team">Your Team</H2>
      <DocsProse>
        Teams are pre-assigned based on the registration form you filled out
        before the competition. When you sign up on Evalda with the same email, you&apos;ll be
        placed into your team automatically.
      </DocsProse>
      <DocsProse>
        There is nothing to create or join. Just register and verify on the{" "}
        <a href="/mlops/team" className="text-foreground underline underline-offset-4">
          Team Dashboard
        </a>{" "}
        that everything looks correct. If there&apos;s an issue, contact the organizers
        immediately.
      </DocsProse>

      <DocsDivider />

      {/* Rules */}
      <H2 id="competition-rules">Competition Rules</H2>
      <DocsProse>
        By participating you agree to the following. Violations may result in
        disqualification.
      </DocsProse>
      <ul className="my-4 space-y-2 text-sm text-muted-foreground">
        {[
          "All work must be your team's own. Sharing solutions, scripts, or VM access between teams is prohibited.",
          "Don't attack the grader, the control plane, or other teams' VMs. Your VM is your sandbox, nothing beyond it is fair game.",
          "Probing the grader to reverse-engineer the hidden inputs or expected answers is not allowed.",
          "Any attempt to exploit or circumvent the grading system results in immediate disqualification.",
          "Attempts are limited per challenge. Use them wisely.",
        ].map((rule, i) => (
          <li key={i} className="flex gap-2.5">
            <span className="text-muted-foreground/30 shrink-0 mt-0.5">—</span>
            {rule}
          </li>
        ))}
      </ul>

      <Callout variant="danger" title="Zero-tolerance policy">
        Sharing solutions or VM access between teams, even as a &quot;reference&quot;, is a
        violation. Both the sharing and receiving teams will be disqualified.
      </Callout>

      {/* Page footer */}
      <div className="mt-16 pt-8 border-t flex items-center justify-between">
        <span className="text-xs text-muted-foreground">Last updated Jun 2026</span>
        <a
          href="/mlops/faq"
          target="_blank"
          className="text-xs text-muted-foreground hover:text-foreground transition-colors"
        >
          FAQ →
        </a>
      </div>
    </DocsShell>
  );
}
