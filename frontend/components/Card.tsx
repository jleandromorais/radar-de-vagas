"use client";

import type { ReactNode } from "react";
import { useInView } from "@/lib/useInView";

type CardProps = {
  title?: string;
  /** Texto curto ao lado do título (ex.: contagem). */
  aside?: ReactNode;
  /** "highlight" usa o degradê azul-marinho das seções de destaque. */
  tone?: "default" | "highlight" | "glow";
  className?: string;
  children: ReactNode;
};

const TONES = {
  default: "bg-low-alpha",
  highlight: "bg-linear-to-br from-secondary to-secondary-darken",
  glow: "bg-radial-[at_100%_0%] from-primary-darken/30 to-main to-70%",
} as const;

export function Card({ title, aside, tone = "default", className = "", children }: CardProps) {
  const [ref, visible] = useInView<HTMLElement>();
  return (
    <section
      ref={ref}
      data-visible={visible}
      className={`group/card relative overflow-hidden rounded-xl border-[1.5px] border-border p-5 backdrop-blur-sm sm:p-6 ${TONES[tone]} ${className}`}
    >
      {title && (
        <header className="mb-5 flex items-baseline justify-between gap-4">
          <h2 className="font-display text-2xl uppercase leading-[1.08] tracking-wide sm:text-3xl">
            {title}
          </h2>
          {aside && <span className="text-sm text-medium">{aside}</span>}
        </header>
      )}
      {children}
      {/* "Cortina" violeta que se recolhe para cima ao aparecer; atrasa conforme a posição numa lista (--i). */}
      <span
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 origin-top bg-primary transition-[scale] delay-[calc(var(--i,0)*55ms)] duration-700 ease-reveal group-data-[visible=true]/card:scale-y-0"
      />
    </section>
  );
}
