import { RefObject, useEffect, useState } from "react";

export type StoreLayout = "side" | "stack";

// Side by side only when the store area is clearly landscape and wide enough
// for a usable catalogue grid next to the chat.
const MIN_RATIO = 1.25;
const MIN_WIDTH = 880;

export function useAspectLayout(ref: RefObject<HTMLElement>): StoreLayout {
  const [layout, setLayout] = useState<StoreLayout>("stack");
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([entry]) => {
      const { width, height } = entry.contentRect;
      setLayout(width >= MIN_WIDTH && width / Math.max(height, 1) >= MIN_RATIO ? "side" : "stack");
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, [ref]);
  return layout;
}
