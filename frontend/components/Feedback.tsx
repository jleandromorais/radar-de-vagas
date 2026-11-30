import type { ReactNode } from "react";
import { Button } from "@/components/Button";
import { IconAlert, IconRefresh } from "@/components/icons";

type ErrorMessageProps = {
  message: string;
  onRetry?: () => void;
  /** Dica extra embaixo da mensagem (ex.: alternativa quando o LinkedIn bloqueia). */
  children?: ReactNode;
};

export function ErrorMessage({ message, onRetry, children }: ErrorMessageProps) {
  return (
    <div
      role="alert"
      className="flex animate-rise flex-col gap-3 rounded-lg border-[1.5px] border-score-low/40 bg-score-low/5 p-4 sm:flex-row sm:items-start"
    >
      <IconAlert className="size-5 text-score-low" />
      <div className="flex-1 space-y-1 text-sm">
        <p className="text-on-main">{message}</p>
        {children && <div className="text-medium">{children}</div>}
      </div>
      {onRetry && (
        <Button icon={<IconRefresh />} onClick={onRetry}>
          Tentar de novo
        </Button>
      )}
    </div>
  );
}

type EmptyStateProps = {
  title: string;
  description?: string;
  action?: ReactNode;
};

export function EmptyState({ title, description, action }: EmptyStateProps) {
  return (
    <div className="flex animate-rise flex-col items-center gap-3 rounded-xl border-[1.5px] border-dashed border-border px-6 py-14 text-center">
      <p className="font-display text-3xl uppercase tracking-wide">{title}</p>
      {description && <p className="max-w-md text-sm font-light text-medium">{description}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}
