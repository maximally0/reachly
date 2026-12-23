"use client";

import { motion, type HTMLMotionProps } from "motion/react";
import type { ReactNode } from "react";
import { DURATION, EASE_OUT, REVEAL_VIEWPORT } from "@/lib/motion";

type RevealProps = {
  children: ReactNode;
  className?: string;
  delay?: number;
  y?: number;
} & Omit<HTMLMotionProps<"div">, "children">;

/**
 * Section-level entrance. Fires once, moves 16px, never scales.
 * JSON-LD-style copy inside sections stays readable at first paint because
 * the element is only transformed after mount.
 */
export function Reveal({ children, className, delay = 0, y = 16, ...rest }: RevealProps) {
  return (
    <motion.div
      className={className}
      data-reveal=""
      initial={{ opacity: 0, y }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={REVEAL_VIEWPORT}
      transition={{ duration: DURATION.base, ease: EASE_OUT, delay }}
      {...rest}
    >
      {children}
    </motion.div>
  );
}
