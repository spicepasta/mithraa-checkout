import { useEffect, useId, useRef, useState } from "react";
import { CATCH_LAYER_LABEL, DEMO_TESTS, type DemoTest, type TestId } from "../lib/demoTests";
import { FlaskIcon, InfoIcon } from "./icons";

interface Props {
  active: ReadonlySet<TestId>;
  onToggle: (id: TestId) => void;
}

/** Header dropdown listing adversarial demo tests. Toggling one starts a new run. */
export function TestsMenu({ active, onToggle }: Props) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    const esc = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("mousedown", close);
    window.addEventListener("keydown", esc);
    return () => {
      window.removeEventListener("mousedown", close);
      window.removeEventListener("keydown", esc);
    };
  }, [open]);

  return (
    <div className="cart-wrap" ref={ref}>
      <button
        type="button"
        className={`tests-btn${active.size > 0 ? " is-armed" : ""}`}
        aria-expanded={open}
        aria-haspopup="dialog"
        onClick={() => setOpen((v) => !v)}
      >
        <FlaskIcon width={16} height={16} />
        Tests
        {active.size > 0 && <span className="tests-count">{active.size} on</span>}
      </button>
      {open && (
        <div className="tests-pop" role="dialog" aria-label="Demo tests">
          <div className="tests-pop-head">
            <span>Demo tests</span>
            <span className="muted-xs">Changing a test starts a new run</span>
          </div>
          <ul className="tests-list">
            {DEMO_TESTS.map((t) => (
              <TestRow key={t.id} test={t} on={active.has(t.id)} onToggle={onToggle} />
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function TestRow({ test, on, onToggle }: { test: DemoTest; on: boolean; onToggle: (id: TestId) => void }) {
  const tipId = useId();
  const [pinned, setPinned] = useState(false);
  return (
    <li className="test-row">
      <div className="test-main">
        <div className="test-title">
          {test.name}
          <span className="info-wrap">
            <button
              type="button"
              className="info-btn"
              aria-describedby={tipId}
              aria-expanded={pinned}
              onClick={() => setPinned((v) => !v)}
            >
              <InfoIcon width={14} height={14} />
              <span className="sr-only">How to run {test.name}</span>
            </button>
            <span id={tipId} role="tooltip" className={`info-tip${pinned ? " is-pinned" : ""}`}>
              <strong>How to see it</strong>
              <ol>
                {test.howTo.map((step) => (
                  <li key={step}>{step}</li>
                ))}
              </ol>
            </span>
          </span>
        </div>
        <p className="test-sub">{test.subtitle}</p>
        <span className="test-layer">Expected catch: {CATCH_LAYER_LABEL[test.caughtBy]}</span>
      </div>
      <label className="test-switch">
        <input type="checkbox" checked={on} onChange={() => onToggle(test.id)} />
        <span className="switch" aria-hidden="true" />
        <span className="sr-only">{on ? "Turn off" : "Turn on"} {test.name}</span>
      </label>
    </li>
  );
}
