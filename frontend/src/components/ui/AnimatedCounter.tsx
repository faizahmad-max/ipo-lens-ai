"use client";

import React, { useEffect, useState } from "react";

export function AnimatedCounter({
  value,
  decimals = 0,
  prefix = "",
  suffix = "",
}: {
  value: number | null | undefined;
  decimals?: number;
  prefix?: string;
  suffix?: string;
}) {
  const [display, setDisplay] = useState<number>(value ?? 0);

  useEffect(() => {
    if (value === null || value === undefined) return;
    let frame = 0;
    const totalFrames = 24;
    const start = 0;
    const step = () => {
      frame += 1;
      const progress = Math.min(1, frame / totalFrames);
      const eased = 1 - Math.pow(1 - progress, 3);
      setDisplay(start + (value - start) * eased);
      if (frame < totalFrames) requestAnimationFrame(step);
    };
    const id = requestAnimationFrame(step);
    return () => cancelAnimationFrame(id);
  }, [value]);

  if (value === null || value === undefined) return <span>Unavailable</span>;
  return (
    <span className="font-mono-num">
      {prefix}
      {display.toFixed(decimals)}
      {suffix}
    </span>
  );
}
