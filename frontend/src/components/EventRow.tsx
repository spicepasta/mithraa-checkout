import { memo, useState } from "react";
import { LANES, LANE_LABELS, eventDetail, humanizeKind, kindTone } from "../lib/humanize";
import type { LogEvent } from "../lib/types";

interface Props {
  event: LogEvent;
  raw: boolean;
  startTs: number;
}

function EventRowImpl({ event, raw, startTs }: Props) {
  const [open, setOpen] = useState(false);
  const laneIndex = Math.max(0, LANES.indexOf(event.lane));
  const tone = kindTone(event.kind);
  const detail = eventDetail(event);
  const elapsed = Math.max(0, event.ts - startTs).toFixed(1);
  const showRaw = raw || open;

  return (
    <li className="ev" data-lane={event.lane} data-tone={tone}>
      <div className="ev-tracks" aria-hidden="true">
        {LANES.map((lane, i) => (
          <span key={lane} className="track" data-lane={lane}>
            {i === laneIndex && <span className="node" />}
          </span>
        ))}
      </div>
      <button
        type="button"
        className="ev-card"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={showRaw}
      >
        <div className="ev-head">
          <span className="ev-lane">{LANE_LABELS[event.lane]}</span>
          <span className={`chip chip-${tone}`}>{humanizeKind(event.kind)}</span>
          <span className="ev-time">+{elapsed}s</span>
        </div>
        <div className="ev-summary">{event.summary}</div>
        {detail && <div className="ev-detail">{detail}</div>}
        {showRaw && <pre className="ev-raw">{JSON.stringify(event.data, null, 2)}</pre>}
      </button>
    </li>
  );
}

export const EventRow = memo(EventRowImpl);
