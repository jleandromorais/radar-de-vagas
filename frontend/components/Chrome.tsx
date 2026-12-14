import { Spinner } from "@/components/Loader";
import { LogoMark } from "@/components/Logo";

/** Tela de carregamento inicial: só CSS, some com fade logo após a primeira pintura. */
export function SplashScreen() {
  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-50 grid animate-splash-out place-items-center bg-main"
    >
      <div className="flex items-center gap-3">
        <LogoMark className="size-9" />
        <span className="font-display text-3xl uppercase tracking-[0.2em]">Carregando</span>
        <span className="grid size-9 place-items-center rounded-md border-[1.5px] border-border bg-low-alpha">
          <Spinner className="size-4" />
        </span>
      </div>
    </div>
  );
}

/** Brilho de fundo violeta e azul-marinho, feito só com gradientes. */
export function Atmosphere() {
  return (
    <div aria-hidden="true" className="pointer-events-none fixed inset-0 -z-10">
      <div className="absolute inset-0 bg-radial-[at_85%_-10%] from-primary-darken/35 to-transparent to-55%" />
      <div className="absolute inset-0 bg-radial-[at_0%_110%] from-secondary to-transparent to-50%" />
    </div>
  );
}
