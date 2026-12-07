import { KeyboardEvent, PointerEvent, ReactNode, useCallback, useRef, useState } from "react";

type Orientation = "vertical" | "horizontal";

interface Props {
  first: ReactNode;
  /** null renders the first panel alone, keeping it mounted. */
  second: ReactNode | null;
  /** "vertical": panels stacked, horizontal bar. "horizontal": side by side, vertical bar. */
  orientation?: Orientation;
  storageKey: string;
  initial?: number; // fraction given to the first panel
  min?: number;
  max?: number;
  label: string;
  className?: string;
}

function readRatio(key: string, fallback: number): number {
  try {
    const v = Number(window.localStorage.getItem(key));
    return Number.isFinite(v) && v > 0 && v < 1 ? v : fallback;
  } catch {
    return fallback;
  }
}

function saveRatio(key: string, value: number): void {
  try {
    window.localStorage.setItem(key, value.toFixed(3));
  } catch {
    /* storage unavailable: the ratio just isn't remembered */
  }
}

/** Two independently scrolling panels with a draggable, keyboard-adjustable bar. */
export function ResizableSplit({
  first,
  second,
  orientation = "vertical",
  storageKey,
  initial = 0.55,
  min = 0.2,
  max = 0.8,
  label,
  className = "",
}: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const isRow = orientation === "horizontal";
  const key = `${storageKey}:${orientation}`;
  const [ratios, setRatios] = useState<Record<string, number>>({});
  const ratio = ratios[key] ?? readRatio(key, initial);
  const setRatio = useCallback((v: number) => setRatios((prev) => ({ ...prev, [key]: v })), [key]);
  const [dragging, setDragging] = useState(false);
  const clamp = useCallback((v: number) => Math.min(max, Math.max(min, v)), [min, max]);

  const onPointerDown = (e: PointerEvent<HTMLDivElement>) => {
    e.currentTarget.setPointerCapture(e.pointerId);
    setDragging(true);
  };

  const onPointerMove = (e: PointerEvent<HTMLDivElement>) => {
    if (!dragging || !containerRef.current) return;
    const r = containerRef.current.getBoundingClientRect();
    setRatio(clamp(isRow ? (e.clientX - r.left) / r.width : (e.clientY - r.top) / r.height));
  };

  const onPointerUp = (e: PointerEvent<HTMLDivElement>) => {
    e.currentTarget.releasePointerCapture(e.pointerId);
    setDragging(false);
    saveRatio(key, ratio);
  };

  const onKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    const keys = isRow ? ["ArrowLeft", "ArrowRight"] : ["ArrowUp", "ArrowDown"];
    if (!keys.includes(e.key)) return;
    e.preventDefault();
    const step = e.shiftKey ? 0.1 : 0.03;
    const next = clamp(ratio + (e.key === keys[1] ? step : -step));
    setRatio(next);
    saveRatio(key, next);
  };

  const solo = second === null;
  const template = solo ? "minmax(0, 1fr)" : `minmax(0, ${ratio}fr) auto minmax(0, ${1 - ratio}fr)`;
  return (
    <div
      ref={containerRef}
      className={`split split-${orientation}${dragging ? " is-dragging" : ""} ${className}`}
      style={isRow ? { gridTemplateColumns: template } : { gridTemplateRows: template }}
    >
      <div key="first" className="split-panel">
        {first}
      </div>
      {!solo && (
      <div
        key="handle"
        className="split-handle"
        role="separator"
        aria-orientation={isRow ? "vertical" : "horizontal"}
        aria-label={label}
        aria-valuemin={Math.round(min * 100)}
        aria-valuemax={Math.round(max * 100)}
        aria-valuenow={Math.round(ratio * 100)}
        tabIndex={0}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onKeyDown={onKeyDown}
      >
        <span className="split-grip" />
      </div>
      )}
      {!solo && (
        <div key="second" className="split-panel split-second">
          {second}
        </div>
      )}
    </div>
  );
}
