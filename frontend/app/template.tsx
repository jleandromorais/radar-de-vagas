import { ViewTransition, type ReactNode } from "react";

/**
 * O template é recriado a cada navegação: a página antiga sai descendo com fade
 * e a nova entra subindo (animações `page-exit`/`page-enter` no globals.css).
 */
export default function Template({ children }: { children: ReactNode }) {
  return (
    <ViewTransition enter="page-enter" exit="page-exit" default="none">
      <div>{children}</div>
    </ViewTransition>
  );
}
