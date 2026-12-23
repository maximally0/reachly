"use client";

import { AnimatePresence, motion, useMotionValueEvent, useScroll } from "motion/react";
import { Github, Menu, X } from "lucide-react";
import { useEffect, useState } from "react";
import { BrandLockup } from "@/components/brand";
import { DURATION, EASE_OUT } from "@/lib/motion";
import { githubHref, navLinks, primaryCtaHref } from "@/lib/site";

const MENU_ID = "reachly-mobile-menu";

export function SiteNav() {
  const { scrollY } = useScroll();
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);

  useMotionValueEvent(scrollY, "change", (latest) => {
    setScrolled(latest > 48);
  });

  useEffect(() => {
    if (!open) return;

    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open]);

  return (
    <motion.header
      className={`nav${scrolled ? " is-scrolled" : ""}`}
      data-reveal=""
      initial={{ opacity: 0, y: -18 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: DURATION.slow, ease: EASE_OUT, delay: 0.1 }}
    >
      <a className="brand" href="#top" aria-label="Reachly home">
        <BrandLockup />
      </a>

      <nav className="nav-links" aria-label="Main">
        {navLinks.map((link) => (
          <a key={link.href} className="nav-link" href={link.href}>
            {link.label}
          </a>
        ))}
      </nav>

      <div className="nav-right">
        <a
          className="nav-gh"
          href={githubHref}
          target="_blank"
          rel="noreferrer noopener"
        >
          <Github size={16} aria-hidden="true" />
          GitHub
        </a>
        <a className="nav-cta" href={primaryCtaHref}>
          Get started
        </a>
        <button
          type="button"
          className="nav-menu"
          aria-label={open ? "Close menu" : "Open menu"}
          aria-expanded={open}
          aria-controls={MENU_ID}
          onClick={() => setOpen((value) => !value)}
        >
          {open ? (
            <X size={18} aria-hidden="true" />
          ) : (
            <Menu size={18} aria-hidden="true" />
          )}
        </button>
      </div>

      <AnimatePresence>
        {open ? (
          <motion.nav
            id={MENU_ID}
            className="nav-sheet"
            aria-label="Mobile"
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            transition={{ duration: DURATION.quick, ease: EASE_OUT }}
          >
            {navLinks.map((link) => (
              <a key={link.href} href={link.href} onClick={() => setOpen(false)}>
                {link.label}
              </a>
            ))}
            <a href={githubHref} target="_blank" rel="noreferrer noopener">
              GitHub ↗
            </a>
          </motion.nav>
        ) : null}
      </AnimatePresence>
    </motion.header>
  );
}
