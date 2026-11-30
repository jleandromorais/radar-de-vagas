"use client";

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { IconAlert, IconCheck, IconX } from "@/components/icons";

type ToastKind = "success" | "error";
type ToastData = { id: number; kind: ToastKind; message: string };
type Notify = (kind: ToastKind, message: string) => void;

const VISIBLE_MS = 4200;
const EXIT_MS = 300;

const ToastContext = createContext<Notify>(() => {});

/** Mostra um aviso que entra pela lateral e some sozinho: `toast("success", "Salvo!")`. */
export function useToast(): Notify {
  return useContext(ToastContext);
}

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastData[]>([]);

  const notify = useCallback<Notify>((kind, message) => {
    setToasts((current) => [...current, { id: Date.now() + Math.random(), kind, message }]);
  }, []);

  const dismiss = useCallback((id: number) => {
    setToasts((current) => current.filter((toast) => toast.id !== id));
  }, []);

  return (
    <ToastContext.Provider value={notify}>
      {children}
      <div
        aria-live="polite"
        className="pointer-events-none fixed inset-x-4 bottom-4 z-50 flex flex-col items-end gap-2 sm:inset-x-auto sm:right-6 sm:bottom-6"
      >
        {toasts.map((toast) => (
          <ToastItem key={toast.id} toast={toast} onDismiss={dismiss} />
        ))}
      </div>
    </ToastContext.Provider>
  );
}

const KIND_STYLE: Record<ToastKind, { border: string; icon: ReactNode }> = {
  success: { border: "border-score-high/40", icon: <IconCheck className="size-4 text-score-high" /> },
  error: { border: "border-score-low/50", icon: <IconAlert className="size-4 text-score-low" /> },
};

function ToastItem({ toast, onDismiss }: { toast: ToastData; onDismiss: (id: number) => void }) {
  const [leaving, setLeaving] = useState(false);

  useEffect(() => {
    const leave = setTimeout(() => setLeaving(true), VISIBLE_MS);
    return () => clearTimeout(leave);
  }, []);

  useEffect(() => {
    if (!leaving) return;
    const remove = setTimeout(() => onDismiss(toast.id), EXIT_MS);
    return () => clearTimeout(remove);
  }, [leaving, onDismiss, toast.id]);

  const style = KIND_STYLE[toast.kind];
  return (
    <div
      role={toast.kind === "error" ? "alert" : "status"}
      className={`pointer-events-auto flex w-full max-w-sm items-start gap-3 rounded-lg border-[1.5px] bg-main/90 p-3 pr-2 text-sm shadow-[0_18px_50px_-20px_var(--color-primary)] backdrop-blur-md sm:w-96 ${style.border} ${leaving ? "animate-toast-out" : "animate-toast-in"}`}
    >
      <span className="mt-0.5">{style.icon}</span>
      <p className="flex-1">{toast.message}</p>
      <button
        type="button"
        onClick={() => setLeaving(true)}
        aria-label="Fechar aviso"
        className="rounded p-1 text-medium transition-colors hover:text-on-main focus-visible:outline-2 focus-visible:outline-on-main"
      >
        <IconX className="size-3.5" />
      </button>
    </div>
  );
}
