import type {
  InputHTMLAttributes,
  ReactNode,
  SelectHTMLAttributes,
  TextareaHTMLAttributes,
} from "react";

export const CONTROL_CLASS =
  "w-full rounded-md border-[1.5px] border-border bg-low-alpha px-3 py-2 text-sm text-on-main placeholder:text-medium/70 transition-colors hover:border-on-main/40 focus:border-primary focus:outline-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary/60 disabled:opacity-50";

type FieldProps = {
  label: string;
  /** Texto de ajuda embaixo do campo. */
  hint?: string;
  required?: boolean;
  className?: string;
  children: ReactNode;
};

/** Rótulo + controle. O <label> envolve o controle, então não precisa de id. */
export function Field({ label, hint, required, className = "", children }: FieldProps) {
  return (
    <label className={`flex flex-col gap-1.5 ${className}`}>
      <span className="text-xs font-semibold uppercase tracking-widest text-medium">
        {label}
        {required && <span className="ml-1 text-primary">*</span>}
      </span>
      {children}
      {hint && <span className="text-xs font-light text-medium">{hint}</span>}
    </label>
  );
}

export function Input({ className = "", ...props }: InputHTMLAttributes<HTMLInputElement>) {
  return <input className={`${CONTROL_CLASS} h-10 ${className}`} {...props} />;
}

export function Textarea({ className = "", ...props }: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea className={`${CONTROL_CLASS} min-h-32 resize-y leading-relaxed ${className}`} {...props} />;
}

export function Select({ className = "", ...props }: SelectHTMLAttributes<HTMLSelectElement>) {
  return <select className={`${CONTROL_CLASS} h-10 bg-main ${className}`} {...props} />;
}

type CheckboxProps = Omit<InputHTMLAttributes<HTMLInputElement>, "type"> & { label: string };

export function Checkbox({ label, ...props }: CheckboxProps) {
  return (
    <label className="flex h-10 cursor-pointer items-center gap-2 text-sm">
      <input type="checkbox" className="size-4 accent-primary" {...props} />
      {label}
    </label>
  );
}
