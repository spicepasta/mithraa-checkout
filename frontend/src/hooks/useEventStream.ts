import { useEffect, useState } from "react";
import type { LogEvent } from "../lib/types";

export type StreamStatus = "connecting" | "live" | "reconnecting";

/** Subscribes to the backend SSE feed and keeps only this run's events.
 *  The server replays history on every (re)connect, so events are
 *  de-duplicated by seq. */
export function useEventStream(runId: string | null) {
  const [events, setEvents] = useState<LogEvent[]>([]);
  const [status, setStatus] = useState<StreamStatus>("connecting");

  useEffect(() => {
    setEvents([]);
    if (!runId) return;
    const seen = new Set<number>();
    const source = new EventSource("/api/events");

    source.onopen = () => setStatus("live");
    source.onerror = () => setStatus("reconnecting");
    source.onmessage = (msg) => {
      let event: LogEvent;
      try {
        event = JSON.parse(msg.data) as LogEvent;
      } catch {
        return;
      }
      if (event.run_id !== runId || seen.has(event.seq)) return;
      seen.add(event.seq);
      setEvents((prev) => [...prev, event]);
    };
    return () => source.close();
  }, [runId]);

  return { events, status };
}
