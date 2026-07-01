import { getMlopsCatalog } from "@/lib/actions/mlops";
import { ChallengePicker } from "@/components/submit/challenge-picker";

// Server-rendered + gated: only challenges whose window has opened reach the client.
export default async function MlopsChallengesPage() {
  const initial = await getMlopsCatalog();
  return <ChallengePicker initial={initial} />;
}
