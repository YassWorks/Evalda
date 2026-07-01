import { H2, DocsProse, DocsDivider } from "@/components/docs/blocks/headings";

export function TeamManagementSection() {
  return (
    <>
      <H2 id="your-team">Your Team</H2>
      <DocsProse>
        Teams are <strong>pre-assigned</strong> based on the registration form you filled
        out before the competition. When you sign up on Evalda with the same email, you’ll
        be placed into your team automatically.
      </DocsProse>
      <DocsProse>
        There is nothing to create or join. Just register and verify on the{" "}
        <a href="/datasc/team" className="text-foreground underline underline-offset-4">Team Dashboard</a>{" "}
        that everything looks correct. If there’s an issue, contact the organizers immediately.
      </DocsProse>

      <DocsDivider />
    </>
  );
}
