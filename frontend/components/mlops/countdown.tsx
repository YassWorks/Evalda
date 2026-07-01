"use client";

import { useEffect, useState } from "react";

// Counts down to an absolute epoch-ms target, ticking every second. Renders "Hh Mm Ss"
// (hours dropped once they hit zero). Calls onDone once when it reaches the target.
export function Countdown({
  to,
  className,
  onDone,
}: {
  to: number;
  className?: string;
  onDone?: () => void;
}) {
  const [left, setLeft] = useState(() => to - Date.now());

  useEffect(() => {
    setLeft(to - Date.now());
    const t = setInterval(() => {
      const next = to - Date.now();
      setLeft(next);
      if (next <= 0) onDone?.();
    }, 1000);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [to]);

  const ms = Math.max(0, left);
  const h = Math.floor(ms / 3.6e6);
  const m = Math.floor((ms % 3.6e6) / 6e4);
  const s = Math.floor((ms % 6e4) / 1000);

  return (
    <span className={className ?? "tabular-nums"}>
      {h > 0 ? `${h}h ` : ""}
      {m}m {s}s
    </span>
  );
}
