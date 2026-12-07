import { useEffect, useRef, useState } from "react";
import type { StreamStatus } from "../hooks/useEventStream";
import { LANES, LANE_HINTS, LANE_LABELS } from "../lib/humanize";
import type { LogEvent } from "../lib/types";
import { EventRow } from "./EventRow";
import { CloseIcon } from "./icons";
import { NarrativeLog } from "./NarrativeLog";

interface Props {
  events: LogEvent[];
  status: StreamStatus;
  onClose: () => void;
}

const STATUS_LABEL: Record<StreamStatus, string> = {
  connecting: "Connecting",
  live: "Live",
  reconnecting: "Reconnecting",
};

export function LogPane({ events, status, onClose }: Props) {
  const [raw, setRaw] = useState(false);
  const listRef = useRef<HTMLDivElement>(null);
  const startTs = events[0]?.ts ?? 0;

  useEffect(() => {
    const el = listRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [events.length, raw]);

  return (
    <section className="pane log-pane" aria-label="Under the hood">
      <header className="pane-head">
        <div>
          <h2>Under the hood</h2>
          <p className="muted">Who did what, step by step.</p>
        </div>
        <div className="head-actions">
          <span className={`status status-${status}`}>{STATUS_LABEL[status]}</span>
          <div className="seg" role="group" aria-label="Log detail">
            <button type="button" aria-pressed={!raw} onClick={() => setRaw(false)}>
              Narrative
            </button>
            <button type="button" aria-pressed={raw} onClick={() => setRaw(true)}>
              Raw
            </button>
          </div>
          <button type="button" className="log-close" onClick={onClose}>
            <CloseIcon width={16} height={16} />
            <span className="sr-only">Close technical view</span>
          </button>
        </div>
      </header>

      {raw && (
      <div className="lane-legend">
        {LANES.map((lane) => (
          <div key={lane} className="legend-item" data-lane={lane} title={LANE_HINTS[lane]}>
            <span className="dot" />
            {LANE_LABELS[lane]}
          </div>
        ))}
        <div className="legend-key">
          <span className="chip chip-agentic">AI decision</span>
          <span className="chip chip-deterministic">Cryptographic check</span>
        </div>
      </div>
      )}

      {events.length === 0 ? (
        <div className="empty">Start chatting on the left. Each step will appear here.</div>
      ) : (
        <div className="log-scroll" ref={listRef}>
          {raw ? (
            <ol className="ev-list">
              {events.map((e) => (
                <EventRow key={e.seq} event={e} raw startTs={startTs} />
              ))}
            </ol>
          ) : (
            <NarrativeLog events={events} />
          )}
        </div>
      )}
    </section>
  );
}
