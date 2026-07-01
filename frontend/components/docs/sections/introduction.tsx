import { H2, H3, DocsProse, DocsDivider } from "@/components/docs/blocks/headings";
import { Callout } from "@/components/docs/blocks/callout";

export function IntroductionSection() {
  return (
    <>
      <H2 id="introduction">Introduction</H2>

      <H3 id="what-is-evalda">What is Evalda?</H3>
      <DocsProse>
        Evalda is the automated judge platform for AINS Data Science, organized by
        the IEEE INSAT Computer Society Chapter as part of the AINS (Artificial Intelligence
        National Summit) event. You train a machine learning model, submit it, and Evalda runs
        it against a hidden validation set, returning your score in real time.
      </DocsProse>

      <H3 id="competition-format">Competition Format</H3>
      <DocsProse>
        AINS Data Science is an <strong>8-hour</strong> competition. You train a machine learning model
        on the provided dataset, write the 3 required functions in{" "}
        <code className="relative rounded bg-muted px-[0.35em] py-[0.15em] font-mono text-[0.875em] font-medium">solution.py</code>,
        package it with your model file and{" "}
        <code className="relative rounded bg-muted px-[0.35em] py-[0.15em] font-mono text-[0.875em] font-medium">requirements.txt</code>,
        then zip and submit. Evalda runs your code against a hidden validation set and scores it
        automatically.
      </DocsProse>

      <Callout variant="info" title="Fully automated judging">
        Every submission is evaluated automatically, no human review.
        Your code is executed in a sandboxed container and results stream to your browser in real time.
      </Callout>

      <DocsDivider />
    </>
  );
}
