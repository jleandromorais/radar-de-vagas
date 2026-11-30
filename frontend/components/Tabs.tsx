"use client";

import { useId, useRef, type CSSProperties, type KeyboardEvent, type ReactNode } from "react";

type TabItem<K extends string> = { key: K; label: string; content: ReactNode };

type TabsProps<K extends string> = {
  items: TabItem<K>[];
  active: K;
  onChange: (key: K) => void;
  label: string;
};

/** Abas acessíveis (setas do teclado trocam de aba) com sublinhado que desliza até a ativa. */
export function Tabs<K extends string>({ items, active, onChange, label }: TabsProps<K>) {
  const baseId = useId();
  const tabRefs = useRef<(HTMLButtonElement | null)[]>([]);
  const activeIndex = Math.max(0, items.findIndex((item) => item.key === active));
  const indicator = { "--count": items.length, "--index": activeIndex } as CSSProperties;

  function handleKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    const step = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
    if (!step) return;
    event.preventDefault();
    const next = (activeIndex + step + items.length) % items.length;
    onChange(items[next].key);
    tabRefs.current[next]?.focus();
  }

  return (
    <div>
      <div
        role="tablist"
        aria-label={label}
        onKeyDown={handleKeyDown}
        style={indicator}
        className="relative grid grid-flow-col auto-cols-fr border-b-[1.5px] border-border"
      >
        {items.map((item, index) => {
          const selected = item.key === active;
          return (
            <button
              key={item.key}
              ref={(element) => {
                tabRefs.current[index] = element;
              }}
              type="button"
              role="tab"
              id={`${baseId}-tab-${item.key}`}
              aria-selected={selected}
              aria-controls={`${baseId}-panel-${item.key}`}
              tabIndex={selected ? 0 : -1}
              onClick={() => onChange(item.key)}
              className={`px-2 pb-3 pt-1 font-display text-lg uppercase leading-none tracking-wider transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-on-main sm:text-xl ${selected ? "text-on-main" : "text-medium hover:text-on-main"}`}
            >
              {item.label}
            </button>
          );
        })}
        <span
          aria-hidden="true"
          className="absolute -bottom-[1.5px] left-0 h-0.5 w-[calc(100%/var(--count))] translate-x-[calc(var(--index)*100%)] bg-primary transition-[translate] duration-500 ease-reveal"
        />
      </div>
      {items.map((item) => (
        <div
          key={item.key}
          role="tabpanel"
          id={`${baseId}-panel-${item.key}`}
          aria-labelledby={`${baseId}-tab-${item.key}`}
          hidden={item.key !== active}
          className="animate-rise pt-6"
        >
          {item.key === active && item.content}
        </div>
      ))}
    </div>
  );
}
