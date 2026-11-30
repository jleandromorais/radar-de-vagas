"use client";

import { Children, isValidElement, type CSSProperties, type ReactNode } from "react";
import { useInView } from "@/lib/useInView";

const LINE_DELAYS = ["delay-0", "delay-100", "delay-200", "delay-300"];

type RevealTextProps = {
  lines: string[];
  as?: "h1" | "h2";
  className?: string;
};

/** Título que sobe linha a linha, cada uma saindo de trás de uma máscara. */
export function RevealText({ lines, as: Tag = "h1", className = "" }: RevealTextProps) {
  const [ref, visible] = useInView<HTMLDivElement>();
  return (
    <div ref={ref} data-visible={visible} className="group/reveal">
      <Tag className={className}>
        {lines.map((line, index) => (
          <span key={line} className="block overflow-hidden pt-[0.14em] -mt-[0.14em] pb-[0.08em]">
            <span
              className={`block translate-y-[110%] transition-[translate] duration-700 ease-reveal group-data-[visible=true]/reveal:translate-y-0 ${LINE_DELAYS[index % LINE_DELAYS.length]}`}
            >
              {line}
            </span>
          </span>
        ))}
      </Tag>
    </div>
  );
}

/** Índice do item numa lista, lido pelo CSS como `--i` para escalonar animações. */
export function staggerIndex(index: number): CSSProperties {
  return { "--i": index } as CSSProperties;
}

type StaggerProps = {
  as?: "ul" | "div";
  className?: string;
  children: ReactNode;
};

/** Lista cujos itens entram um após o outro (50 ms de intervalo) quando ela aparece na tela. */
export function Stagger({ as: Tag = "ul", className = "", children }: StaggerProps) {
  const [ref, visible] = useInView<HTMLDivElement & HTMLUListElement>();
  const Item = Tag === "ul" ? "li" : "div";
  return (
    <Tag ref={ref} data-visible={visible} className={`group/stagger ${className}`}>
      {Children.toArray(children).map((child, index) => (
        <Item
          key={isValidElement(child) ? child.key : index}
          style={staggerIndex(index)}
          className="opacity-0 group-data-[visible=true]/stagger:animate-rise"
        >
          {child}
        </Item>
      ))}
    </Tag>
  );
}
