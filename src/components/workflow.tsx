"use client";

import { motion } from "motion/react";
import { Sparkles } from "lucide-react";
import { useId, useRef, useState } from "react";
import { Reveal } from "@/components/motion/reveal";
import {
  defaultStageId,
  drafts,
  modelAlternatives,
  stages,
  type StageId,
} from "@/lib/data";
import { DURATION, EASE_OUT } from "@/lib/motion";

const PANEL_ID = "workflow-panel";

export function Workflow() {
  const [activeId, setActiveId] = useState<StageId>(defaultStageId);
  const tabRefs = useRef<(HTMLButtonElement | null)[]>([]);
  const baseId = useId();
  const active = stages.find((stage) => stage.id === activeId) ?? stages[0];

  const move = (direction: 1 | -1) => {
    const index = stages.findIndex((stage) => stage.id === activeId);
    const next = (index + direction + stages.length) % stages.length;
    setActiveId(stages[next].id);
    tabRefs.current[next]?.focus();
  };

  return (
    <section className="workflow" id="workflow">
      <div className="wrap">
        <Reveal>
          <h2 className="h2">The outbound workflow.</h2>
          <p className="wf-lede">Six stages, one record. Explore a sample campaign.</p>
        </Reveal>

        <div
          className="rail"
          role="tablist"
          aria-label="Outbound stages"
          onKeyDown={(event) => {
            if (event.key === "ArrowRight") {
              event.preventDefault();
              move(1);
            }
            if (event.key === "ArrowLeft") {
              event.preventDefault();
              move(-1);
            }
          }}
        >
          {stages.map((stage, index) => {
            const Icon = stage.icon;
            const isActive = stage.id === activeId;
            return (
              <button
                key={stage.id}
                ref={(node) => {
                  tabRefs.current[index] = node;
                }}
                type="button"
                role="tab"
                id={`${baseId}-tab-${stage.id}`}
                aria-selected={isActive}
                aria-controls={PANEL_ID}
                tabIndex={isActive ? 0 : -1}
                className={`stage${isActive ? " is-on" : ""}`}
                onClick={() => setActiveId(stage.id)}
              >
                <span className="stage-ic">
                  <Icon size={17} strokeWidth={1.8} aria-hidden="true" />
                </span>
                <span className="stage-label">{stage.label}</span>
                <span className="stage-count">{stage.count}</span>
              </button>
            );
          })}
        </div>

        <motion.div
          key={active.id}
          className="wf-panel"
          id={PANEL_ID}
          role="tabpanel"
          aria-labelledby={`${baseId}-tab-${active.id}`}
          tabIndex={0}
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: DURATION.quick, ease: EASE_OUT }}
        >
          {active.draftView ? (
            <>
              <div className="wf-col">
                <div className="wf-label">Model</div>
                <div className="wf-model">
                  <span className="model-current">
                    <Sparkles size={14} aria-hidden="true" />
                    {drafts.provider}
                  </span>
                  <div className="model-alts">
                    {modelAlternatives.map((model) => (
                      <span className="model-alt" key={model}>
                        {model}
                      </span>
                    ))}
                  </div>
                </div>
              </div>
              <div className="wf-col">
                <div className="wf-label">Context used</div>
                <ul className="ctx">
                  <li>O-1 and EB-1A petitions for founders and researchers</li>
                  <li>Weekly visa bulletin published on site</li>
                </ul>
              </div>
              <div className="wf-col">
                <div className="wf-label">Draft</div>
                <div className="draft">
                  <div className="draft-sub">{drafts.subject}</div>
                  <p className="draft-body">
                    Hi Priya — I read that Amara handles O-1 and EB-1A petitions
                    for founders. We help early-stage teams build outbound
                    pipelines.
                  </p>
                  <div className="draft-to">
                    <span>To {drafts.to}</span>
                    <span>1 of 3</span>
                  </div>
                </div>
              </div>
            </>
          ) : (
            active.columns.map((column) => (
              <div className="wf-col" key={column.label}>
                <div className="wf-label">{column.label}</div>
                <div className="ctx">
                  {column.rows.map((row, index) =>
                    row.label ? (
                      <div className="wf-row" key={`${row.label}-${index}`}>
                        <span>{row.label}</span>
                        <b>{row.value}</b>
                      </div>
                    ) : (
                      <div className="wf-row" key={`${row.value}-${index}`}>
                        <span>{row.value}</span>
                      </div>
                    ),
                  )}
                </div>
              </div>
            ))
          )}
        </motion.div>
      </div>
    </section>
  );
}
