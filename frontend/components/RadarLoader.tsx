type RadarLoaderProps = {
  label: string;
  hint?: string;
};

/** Espera longa: uma faixa de "radar" varre uma grade enquanto a busca roda. */
export function RadarLoader({ label, hint }: RadarLoaderProps) {
  return (
    <div
      role="status"
      className="relative animate-rise overflow-hidden rounded-xl border-[1.5px] border-primary/40 bg-[linear-gradient(to_right,var(--color-border)_1px,transparent_1px),linear-gradient(to_bottom,var(--color-border)_1px,transparent_1px)] bg-size-[28px_28px] px-6 py-10 text-center"
    >
      <span
        aria-hidden="true"
        className="absolute inset-y-0 left-0 w-1/4 animate-radar border-r-[1.5px] border-primary bg-linear-to-r from-transparent to-primary/30"
      />
      <div className="relative space-y-2">
        <p className="font-display text-3xl uppercase tracking-widest">
          {label}
          <span className="animate-blink text-primary">…</span>
        </p>
        {hint && <p className="mx-auto max-w-md text-sm font-light text-on-main/75">{hint}</p>}
      </div>
    </div>
  );
}
