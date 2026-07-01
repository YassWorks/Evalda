import { Server, Boxes, Workflow, type LucideIcon } from "lucide-react";

// iconName -> lucide component. Neutral icon names only; this map carries nothing that
// identifies a challenge's content, so it's safe to ship to the client.
const ICONS: Record<string, LucideIcon> = {
  server: Server,
  boxes: Boxes,
  workflow: Workflow,
};

export function challengeIcon(name: string): LucideIcon {
  return ICONS[name] ?? Server;
}
