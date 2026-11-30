"use client";

import { useEffect, useState } from "react";

const DURATION_MS = 1000;

const easeOutCubic = (t: number) => 1 - (1 - t) ** 3;

/** Conta de 0 até `target` em ~1 s quando `active` vira true. */
export function useCountUp(target: number, active: boolean): number {
  const [value, setValue] = useState(0);

  useEffect(() => {
    if (!active) return;
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let frame = 0;
    let start: number | null = null;

    const step = (now: number) => {
      start ??= now;
      const progress = reduceMotion ? 1 : Math.min((now - start) / DURATION_MS, 1);
      setValue(target * easeOutCubic(progress));
      if (progress < 1) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [target, active]);

  return value;
}
