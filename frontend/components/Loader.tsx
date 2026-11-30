export function Spinner({ className = "size-3.5" }: { className?: string }) {
  return (
    <span
      aria-hidden="true"
      className={`inline-block shrink-0 animate-spin rounded-full border-[1.5px] border-on-main/25 border-t-primary ${className}`}
    />
  );
}

type LoaderProps = {
  label?: string;
  /** Texto menor embaixo, para esperas longas. */
  hint?: string;
};

export function Loader({ label = "Carregando", hint }: LoaderProps) {
  return (
    <div role="status" className="flex flex-col items-center gap-3 py-16 text-center">
      <div className="flex items-center gap-3">
        <span className="font-display text-2xl uppercase tracking-widest">{label}</span>
        <span className="grid size-8 place-items-center rounded-md border-[1.5px] border-border bg-low-alpha">
          <Spinner />
        </span>
      </div>
      {hint && <p className="max-w-sm text-sm font-light text-medium">{hint}</p>}
    </div>
  );
}
