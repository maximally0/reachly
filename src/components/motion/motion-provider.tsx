"use client";

import Lenis from "lenis";
import { MotionConfig } from "motion/react";
import { useEffect, useRef, type ReactNode } from "react";
import { DURATION, EASE_OUT } from "@/lib/motion";

/**
 * Global motion layer:
 * - MotionConfig honours prefers-reduced-motion for every motion component.
 * - Lenis replaces wheel scrolling with a weighted glide; skipped entirely
 *   when the visitor asks for reduced motion.
 * - Anchor links are handed to Lenis so the floating nav offset is respected.
 */
export function MotionProvider({ children }: { children: ReactNode }) {
  const lenis = useRef<Lenis | null>(null);

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      return;
    }

    const instance = new Lenis({
      autoRaf: true,
      duration: 1.05,
      // Lenis owns the fixed-nav offset for anchor clicks; CSS scroll-margin is
      // only used when Lenis is skipped (reduced motion / no JavaScript).
      anchors: { offset: -108 },
      syncTouch: false,
      touchMultiplier: 1.4,
      wheelMultiplier: 1,
    });
    lenis.current = instance;

    return () => {
      instance.destroy();
      lenis.current = null;
    };
  }, []);

  return (
    <MotionConfig
      reducedMotion="user"
      transition={{ duration: DURATION.base, ease: EASE_OUT }}
    >
      {children}
    </MotionConfig>
  );
}
