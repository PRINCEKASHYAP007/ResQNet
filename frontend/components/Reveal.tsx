"use client";

import {
  useEffect,
  useRef,
  type CSSProperties,
  type ElementType,
  type ReactNode,
} from "react";

/**
 * Scroll-triggered reveal.
 *
 * - Server-rendered content is fully VISIBLE. Nothing is hidden until the
 *   client has mounted, so content never stays invisible if JavaScript or
 *   IntersectionObserver is unavailable or fails.
 * - Elements that are already in the viewport are left alone (no flash).
 * - Elements below the fold are hidden, then revealed ONCE when scrolled
 *   into view (the observer stops watching them afterwards).
 * - Animation is plain CSS (opacity + transform only) in globals.css.
 * - prefers-reduced-motion: elements are never hidden.
 */

type RevealProps = {
  children: ReactNode;
  /** Element to render. Defaults to "div". */
  as?: ElementType;
  className?: string;
  /** Stagger delay in milliseconds. */
  delay?: number;
  /** Direction the element travels from. */
  from?: "up" | "left" | "right" | "none";
};

type Callback = (entry: IntersectionObserverEntry) => void;

let sharedObserver: IntersectionObserver | null = null;
const callbacks = new WeakMap<Element, Callback>();

function getObserver(): IntersectionObserver | null {
  if (sharedObserver) return sharedObserver;
  if (typeof IntersectionObserver === "undefined") return null;
  try {
    sharedObserver = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (!entry.isIntersecting) continue;
          const cb = callbacks.get(entry.target);
          if (cb) cb(entry);
        }
      },
      { threshold: 0.12, rootMargin: "0px 0px -8% 0px" }
    );
  } catch {
    sharedObserver = null;
  }
  return sharedObserver;
}

export default function Reveal({
  children,
  as,
  className = "",
  delay = 0,
  from = "up",
}: RevealProps) {
  const Tag = (as ?? "div") as ElementType;
  const ref = useRef<HTMLElement | null>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;

    // Respect reduced motion: leave the element visible and static.
    if (
      typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches
    ) {
      return;
    }

    const observer = getObserver();
    if (!observer) return; // No IntersectionObserver: stay visible.

    // Already on screen at load: do not hide and re-animate it.
    const rect = el.getBoundingClientRect();
    if (rect.top < window.innerHeight * 0.92 && rect.bottom > 0) return;

    el.classList.add("rq-reveal-pending");

    callbacks.set(el, () => {
      el.classList.remove("rq-reveal-pending");
      el.classList.add("rq-reveal-in");
      observer.unobserve(el); // reveal only once
      callbacks.delete(el);
    });
    observer.observe(el);

    return () => {
      observer.unobserve(el);
      callbacks.delete(el);
    };
  }, []);

  const style = { "--rq-delay": `${delay}ms` } as CSSProperties;

  return (
    <Tag
      ref={ref}
      className={`rq-reveal rq-from-${from} ${className}`.trim()}
      style={style}
    >
      {children}
    </Tag>
  );
}

/**
 * Tiny progressive enhancement for the CSS-only mobile menu
 * (<details id="rq-menu">): closes it when a menu link is chosen,
 * when Escape is pressed, or when the viewport grows to desktop width.
 * Renders nothing. The menu still opens and closes without this.
 */
export function MobileMenuBehavior() {
  useEffect(() => {
    const menu = () =>
      document.getElementById("rq-menu") as HTMLDetailsElement | null;

    const onClick = (event: MouseEvent) => {
      const target = event.target as Element | null;
      if (target && target.closest("#rq-menu a")) {
        const m = menu();
        if (m) m.open = false;
      }
    };

    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      const m = menu();
      if (m && m.open) {
        m.open = false;
        m.querySelector("summary")?.focus();
      }
    };

    const onResize = () => {
      if (window.innerWidth >= 900) {
        const m = menu();
        if (m) m.open = false;
      }
    };

    document.addEventListener("click", onClick);
    document.addEventListener("keydown", onKey);
    window.addEventListener("resize", onResize);
    return () => {
      document.removeEventListener("click", onClick);
      document.removeEventListener("keydown", onKey);
      window.removeEventListener("resize", onResize);
    };
  }, []);

  return null;
}
