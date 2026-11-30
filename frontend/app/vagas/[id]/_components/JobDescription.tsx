export function JobDescription({ description }: { description: string }) {
  return (
    <details className="group/details rounded-xl border-[1.5px] border-border bg-low-alpha backdrop-blur-sm">
      <summary className="flex cursor-pointer list-none items-center justify-between gap-4 p-5 font-display text-2xl uppercase tracking-wide focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-on-main [&::-webkit-details-marker]:hidden">
        Descrição completa da vaga
        <span
          aria-hidden="true"
          className="text-primary transition-[rotate] duration-300 ease-reveal group-open/details:rotate-45"
        >
          +
        </span>
      </summary>
      <p className="animate-rise whitespace-pre-line border-t-[1.5px] border-border p-5 text-sm font-light leading-relaxed text-on-main/80">
        {description}
      </p>
    </details>
  );
}
