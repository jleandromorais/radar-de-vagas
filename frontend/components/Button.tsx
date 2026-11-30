import Link from "next/link";
import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Spinner } from "@/components/Loader";

export type ButtonVariant = "default" | "primary" | "danger";

type ButtonLookProps = {
  icon?: ReactNode;
  variant?: ButtonVariant;
  /** Esconde o rótulo, que se expande no hover/foco (botões de ícone do cabeçalho). */
  collapsible?: boolean;
  /** Mantém o rótulo aberto mesmo quando `collapsible` (ex.: link da página atual). */
  open?: boolean;
  className?: string;
  children: ReactNode;
};

// O `before:` é o brilho que atravessa o botão no hover.
const BASE =
  "group/button relative inline-flex h-8 w-fit shrink-0 select-none items-center overflow-hidden rounded-md before:pointer-events-none before:absolute before:inset-y-0 before:left-0 before:w-1/3 before:-translate-x-full before:-skew-x-12 before:bg-linear-to-r before:from-transparent before:via-on-main/20 before:to-transparent hover:before:animate-shine focus-visible:before:animate-shine border-[1.5px] bg-low-alpha px-2.5 font-display text-[1.05rem] uppercase leading-none tracking-wider backdrop-blur-sm transition-[scale,border-color,color] duration-150 ease-out hover:border-on-main active:scale-95 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-on-main disabled:pointer-events-none disabled:opacity-40 aria-disabled:pointer-events-none aria-disabled:opacity-40";

const VARIANTS: Record<ButtonVariant, string> = {
  default: "border-border text-on-main",
  primary: "border-primary text-on-main shadow-[0_0_28px_-10px_var(--color-primary)]",
  danger: "border-score-low/50 text-score-low hover:text-on-main",
};

export function buttonClass(variant: ButtonVariant = "default", className = ""): string {
  return `${BASE} ${VARIANTS[variant]} ${className}`;
}

function ButtonContent({ icon, collapsible, open, children }: ButtonLookProps) {
  if (!collapsible) {
    return (
      <span className="flex items-center gap-2 pt-0.5">
        {icon}
        <span className="whitespace-nowrap">{children}</span>
      </span>
    );
  }
  const columns = open
    ? "grid-cols-[auto_1fr] gap-2"
    : "grid-cols-[auto_0fr] gap-0 group-hover/button:grid-cols-[auto_1fr] group-hover/button:gap-2 group-focus-visible/button:grid-cols-[auto_1fr] group-focus-visible/button:gap-2";
  return (
    <span
      className={`grid items-center pt-0.5 transition-[grid-template-columns,gap] duration-200 ease-in-out ${columns}`}
    >
      {icon}
      <span className="min-w-0 overflow-hidden whitespace-nowrap">{children}</span>
    </span>
  );
}

type ButtonProps = ButtonLookProps &
  Omit<ButtonHTMLAttributes<HTMLButtonElement>, "children" | "className"> & {
    /** Mostra um spinner no lugar do ícone e desabilita o botão. */
    busy?: boolean;
  };

export function Button({
  icon,
  variant,
  collapsible,
  open,
  className,
  children,
  busy = false,
  type = "button",
  disabled,
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      disabled={disabled || busy}
      aria-busy={busy || undefined}
      className={buttonClass(variant, className)}
      {...props}
    >
      <ButtonContent icon={busy ? <Spinner /> : icon} collapsible={collapsible} open={open}>
        {children}
      </ButtonContent>
    </button>
  );
}

type ButtonLinkProps = ButtonLookProps & {
  href: string;
  external?: boolean;
  "aria-current"?: "page";
  "aria-label"?: string;
  title?: string;
};

export function ButtonLink({
  href,
  external = false,
  icon,
  variant,
  collapsible,
  open,
  className,
  children,
  ...aria
}: ButtonLinkProps) {
  const content = (
    <ButtonContent icon={icon} collapsible={collapsible} open={open}>
      {children}
    </ButtonContent>
  );
  if (external) {
    return (
      <a
        href={href}
        target="_blank"
        rel="noreferrer"
        className={buttonClass(variant, className)}
        {...aria}
      >
        {content}
      </a>
    );
  }
  return (
    <Link href={href} className={buttonClass(variant, className)} {...aria}>
      {content}
    </Link>
  );
}
