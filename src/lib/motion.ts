/** One easing and three durations for the whole page. Nothing bounces. */
export const EASE_OUT = [0.16, 0.84, 0.28, 1] as const;

export const DURATION = {
  quick: 0.32,
  base: 0.62,
  slow: 0.95,
} as const;

export const STAGGER = 0.08;

/** Shared viewport trigger so every reveal starts at the same place. */
export const REVEAL_VIEWPORT = { once: true, margin: "0px 0px -12% 0px" } as const;
