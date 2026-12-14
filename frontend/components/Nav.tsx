"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Suspense, type ReactNode } from "react";
import { ButtonLink } from "@/components/Button";
import { IconBriefcase, IconDashboard, IconFile, IconSend, IconTag } from "@/components/icons";
import { LogoMark } from "@/components/Logo";
import { useScrolled } from "@/lib/useScrolled";

type NavItem = { href: string; label: string; icon: ReactNode };

const NAV_ITEMS: NavItem[] = [
  { href: "/", label: "Painel", icon: <IconDashboard /> },
  { href: "/curriculos", label: "Currículos", icon: <IconFile /> },
  { href: "/vagas", label: "Vagas", icon: <IconBriefcase /> },
  { href: "/habilidades", label: "Habilidades", icon: <IconTag /> },
  { href: "/candidaturas", label: "Candidaturas", icon: <IconSend /> },
];

function isActive(href: string, pathname: string | null): boolean {
  if (!pathname) return false;
  return href === "/" ? pathname === "/" : pathname.startsWith(href);
}

function NavLinks({ pathname }: { pathname: string | null }) {
  return (
    <ul className="flex items-center gap-1.5">
      {NAV_ITEMS.map((item) => {
        const active = isActive(item.href, pathname);
        return (
          <li key={item.href}>
            <ButtonLink
              href={item.href}
              icon={item.icon}
              collapsible
              open={active}
              variant={active ? "primary" : "default"}
              aria-current={active ? "page" : undefined}
              aria-label={item.label}
              title={item.label}
            >
              {item.label}
            </ButtonLink>
          </li>
        );
      })}
    </ul>
  );
}

function ActiveNavLinks() {
  return <NavLinks pathname={usePathname()} />;
}

export function Nav() {
  const scrolled = useScrolled();
  return (
    <header
      className={`fixed inset-x-0 top-0 z-40 border-b-[1.5px] backdrop-blur-md transition-[background-color,border-color] duration-300 ${scrolled ? "border-border bg-main/85" : "border-transparent bg-main/20"}`}
    >
      <nav
        aria-label="Principal"
        className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8"
      >
        <Link
          href="/"
          className="group flex items-center gap-2.5 font-display text-xl uppercase leading-none tracking-wider transition-colors hover:text-primary focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-on-main sm:text-2xl"
        >
          <LogoMark className="size-8 transition-transform duration-300 ease-reveal group-hover:scale-105" />
          <span>
            Job<span className="text-primary">Pilot</span>
          </span>
        </Link>
        {/* usePathname precisa de Suspense em rotas dinâmicas (cacheComponents) */}
        <Suspense fallback={<NavLinks pathname={null} />}>
          <ActiveNavLinks />
        </Suspense>
      </nav>
    </header>
  );
}
