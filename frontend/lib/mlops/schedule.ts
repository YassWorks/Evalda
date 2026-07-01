// Frontend mirror of the backend schedule (mlops_challenge_windows). Challenges unlock
// sequentially behind a clock: only the current challenge and the ones whose window has
// already closed are shown; upcoming ones stay hidden until their window opens.
//
// Empty schedule => dev/unscheduled: everything is "open" (always shown, always
// launchable), matching the backend gate's dev fallback.

export type ChallengeWindow = {
  challenge: string;
  opens_at: string;
  closes_at: string;
  sort_order: number;
};

export type WindowState = "open" | "active" | "closed" | "upcoming";

export function windowState(
  windows: ChallengeWindow[],
  slug: string,
  now: number = Date.now(),
): WindowState {
  if (!windows || windows.length === 0) return "open";
  const w = windows.find((x) => x.challenge === slug);
  if (!w) return "upcoming"; // scheduled event, but this challenge has no window yet
  const opens = +new Date(w.opens_at);
  const closes = +new Date(w.closes_at);
  if (now < opens) return "upcoming";
  if (now >= closes) return "closed";
  return "active";
}

// Current challenge + already-played ones are visible; future ones are not.
export const isVisible = (s: WindowState) => s !== "upcoming";

// You can only launch the currently-open challenge (or anything in dev mode).
export const isLaunchable = (s: WindowState) => s === "open" || s === "active";

// True if some challenge's window is open right now.
export function anyActive(
  windows: ChallengeWindow[],
  now: number = Date.now(),
): boolean {
  return (windows ?? []).some((w) => {
    const opens = +new Date(w.opens_at);
    const closes = +new Date(w.closes_at);
    return now >= opens && now < closes;
  });
}

// The soonest window that hasn't opened yet — drives the grace / pre-start countdown.
export function nextOpensAt(
  windows: ChallengeWindow[],
  now: number = Date.now(),
): number | null {
  const upcoming = (windows ?? [])
    .map((w) => +new Date(w.opens_at))
    .filter((t) => t > now)
    .sort((a, b) => a - b);
  return upcoming.length ? upcoming[0] : null;
}

// When this challenge's window opens (for the locked detail view's countdown).
export function opensAt(
  windows: ChallengeWindow[],
  slug: string,
): number | null {
  const w = (windows ?? []).find((x) => x.challenge === slug);
  return w ? +new Date(w.opens_at) : null;
}

// When this challenge's window closes — the "time left" countdown shown whether or not a
// VM was launched. Null when unscheduled (dev).
export function closesAt(
  windows: ChallengeWindow[],
  slug: string,
): number | null {
  const w = (windows ?? []).find((x) => x.challenge === slug);
  return w ? +new Date(w.closes_at) : null;
}
