import { memo, useMemo } from "react";
import { buildNarrative, type NarrativeBlock } from "../lib/narrative";
import type { LogEvent } from "../lib/types";

const TONE_LABEL: Record<NarrativeBlock["tone"], string | null> = {
  human: "Human",
  ai: "AI decision",
  verified: "Cryptographic check",
  error: "Rejected",
  neutral: null,
};

function Block({ block, startTs }: { block: NarrativeBlock; startTs: number }) {
  const tone = TONE_LABEL[block.tone];
  return (
    <li className="nb" data-actor={block.actor} data-tone={block.tone}>
      <span className="nb-node" aria-hidden="true" />
      <article className="nb-card">
        <header className="nb-head">
          <div>
            <h3 className="nb-title">{block.title}</h3>
            {block.subtitle && <span className="nb-sub">{block.subtitle}</span>}
          </div>
          <div className="nb-meta">
            {tone && <span className={`nb-tone nb-tone-${block.tone}`}>{tone}</span>}
            <span className="nb-time">+{Math.max(0, block.startTs - startTs).toFixed(1)}s</span>
          </div>
        </header>
        <dl className="nb-steps">
          {block.steps.map((s) => (
            <div key={s.key} className="nb-step">
              <dt>
                {s.label}
                {s.count > 1 && <span className="nb-count">×{s.count}</span>}
              </dt>
              {s.detail && <dd className={s.quote ? "is-quote" : ""}>{s.quote ? `“${s.detail}”` : s.detail}</dd>}
            </div>
          ))}
        </dl>
      </article>
    </li>
  );
}

function NarrativeLogImpl({ events }: { events: LogEvent[] }) {
  const blocks = useMemo(() => buildNarrative(events), [events]);
  const startTs = events[0]?.ts ?? 0;
  return (
    <ol className="nb-list">
      {blocks.map((b) => (
        <Block key={b.id} block={b} startTs={startTs} />
      ))}
    </ol>
  );
}

export const NarrativeLog = memo(NarrativeLogImpl);
