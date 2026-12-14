import type { SVGProps } from "react";

type LogoMarkProps = SVGProps<SVGSVGElement>;

/** Marca geométrica: anel de compatibilidade ATS + folha de currículo + faísca de IA. */
export function LogoMark({ className = "size-8", ...props }: LogoMarkProps) {
  return (
    <svg
      viewBox="0 0 36 36"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
      className={`shrink-0 ${className}`}
      {...props}
    >
      <circle cx="18" cy="18" r="13.5" className="stroke-primary/20" strokeWidth="2.2" />
      <path
        d="M31 14.5A13.5 13.5 0 1 1 21.5 5"
        className="stroke-primary"
        strokeWidth="2.4"
        strokeLinecap="round"
      />
      <rect
        x="12.5"
        y="11"
        width="11"
        height="14.5"
        rx="2"
        className="fill-primary/15 stroke-on-main"
        strokeWidth="1.7"
      />
      <path
        d="M15.2 15.2h5.6M15.2 18.4h5.6M15.2 21.6h3.4"
        className="stroke-on-main/85"
        strokeWidth="1.5"
        strokeLinecap="round"
      />
      <path
        d="M27.5 4.5 28.6 7.4 31.5 8.5 28.6 9.6 27.5 12.5 26.4 9.6 23.5 8.5 26.4 7.4Z"
        className="fill-score-high"
      />
    </svg>
  );
}
