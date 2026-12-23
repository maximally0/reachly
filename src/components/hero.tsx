"use client";

import Image from "next/image";
import { motion, useReducedMotion } from "motion/react";
import { ArrowRight, Github } from "lucide-react";
import { DashboardPreview } from "@/components/dashboard-preview";
import { DURATION, EASE_OUT } from "@/lib/motion";
import { githubHref, primaryCtaHref } from "@/lib/site";

export function Hero() {
  const reduced = useReducedMotion();
  const rise = (delay: number) => ({
    initial: reduced ? false : { opacity: 0, y: 14 },
    animate: { opacity: 1, y: 0 },
    transition: { duration: DURATION.base, ease: EASE_OUT, delay },
  });

  return (
    <section className="hero" id="top">
      <div className="hero-sky">
        <Image
          src="/images/sky-hero.jpg"
          alt="Painted blue sky with white cumulus clouds above distant green hills and a lake"
          fill
          priority
          sizes="100vw"
        />
      </div>
      <div className="hero-wash" aria-hidden="true" />

      <div className="hero-copy">
        <motion.h1 data-reveal="" {...rise(0.05)}>
          Your entire outbound engine.
          <br />
          In one place.
        </motion.h1>
        <motion.p className="hero-lede" data-reveal="" {...rise(0.14)}>
          Find prospects, understand their businesses, verify contacts and launch
          personalized outreach with AI. One open-source, self-hosted platform.
        </motion.p>
        <motion.div className="hero-cta" data-reveal="" {...rise(0.22)}>
          <a className="btn btn-white" href={primaryCtaHref}>
            Get started
            <ArrowRight size={16} aria-hidden="true" />
          </a>
          <a
            className="hero-ghost"
            href={githubHref}
            target="_blank"
            rel="noreferrer noopener"
          >
            <Github size={17} aria-hidden="true" />
            Explore on GitHub
          </a>
        </motion.div>
      </div>

      <motion.div
        className="hero-plate"
        data-reveal=""
        initial={reduced ? false : { opacity: 0, y: 34 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: DURATION.slow, ease: EASE_OUT, delay: 0.3 }}
      >
        <DashboardPreview />
      </motion.div>
    </section>
  );
}
