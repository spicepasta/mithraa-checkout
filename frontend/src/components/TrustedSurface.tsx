import { useEffect, useState } from "react";
import { formatRupees, shortHash } from "../lib/humanize";
import type { Approval } from "../lib/types";

interface Props {
  approval: Approval;
  busy: boolean;
  error: string | null;
  onApprove: (instrumentId: string) => void;
  onDecline: () => void;
}

const PASSKEY_MS = 900;

/** The non-agentic consent screen. Deliberately styled like an OS sheet,
 *  not like the chat: nothing in here comes from the LLM. It renders the
 *  merchant-signed checkout, not the agent's description of it. */
export function TrustedSurface({ approval, busy, error, onApprove, onDecline }: Props) {
  const [instrumentId, setInstrumentId] = useState(approval.instruments[0]?.id ?? "");
  const [verifying, setVerifying] = useState(false);

  useEffect(() => {
    if (!verifying) return;
    const t = window.setTimeout(() => {
      setVerifying(false);
      onApprove(instrumentId);
    }, PASSKEY_MS);
    return () => window.clearTimeout(t);
  }, [verifying, instrumentId, onApprove]);

  const working = busy || verifying;

  return (
    <div className="ts-backdrop" role="dialog" aria-modal="true" aria-labelledby="ts-title">
      <div className="ts-sheet">
        <div className="ts-badge">
          <LockIcon />
          <span>Approval screen</span>
          <span className="ts-badge-note">Not controlled by the AI agent</span>
        </div>

        <h2 id="ts-title" className="ts-title">
          Pay {approval.merchant ?? "merchant"}
        </h2>
        <div className="ts-amount">{formatRupees(approval.total_minor)}</div>

        <ul className="ts-lines">
          {approval.lines.map((l) => (
            <li key={l.name}>
              <span>
                {l.quantity} &times; {l.name}
              </span>
              <span>{formatRupees(l.total_minor)}</span>
            </li>
          ))}
        </ul>
        <p className="ts-fineprint">
          Cart signed by the merchant &middot; fingerprint{" "}
          <code>{shortHash(approval.checkout_hash)}</code>
        </p>

        <fieldset className="ts-methods" disabled={working}>
          <legend>Pay with</legend>
          {approval.instruments.map((i) => (
            <label key={i.id} className={instrumentId === i.id ? "selected" : ""}>
              <input
                type="radio"
                name="instrument"
                value={i.id}
                checked={instrumentId === i.id}
                onChange={() => setInstrumentId(i.id)}
              />
              {i.description}
            </label>
          ))}
        </fieldset>

        {error && <div className="ts-error">Payment rejected: {error}</div>}

        <button
          type="button"
          className="ts-approve"
          disabled={working || !instrumentId}
          onClick={() => setVerifying(true)}
        >
          {verifying ? "Verifying passkey…" : busy ? "Signing and paying…" : "Approve with passkey"}
        </button>
        <button type="button" className="ts-decline" disabled={working} onClick={onDecline}>
          Decline
        </button>
        <p className="ts-fineprint center">
          Approving signs a Checkout Mandate and a Payment Mandate with your key.
        </p>
      </div>
    </div>
  );
}

function LockIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" aria-hidden="true">
      <path
        fill="currentColor"
        d="M12 2a5 5 0 0 0-5 5v3H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8a2 2 0 0 0-2-2h-1V7a5 5 0 0 0-5-5Zm-3 8V7a3 3 0 1 1 6 0v3H9Z"
      />
    </svg>
  );
}
