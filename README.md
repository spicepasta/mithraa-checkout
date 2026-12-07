# Mithraa Checkout

A shopping assistant that sits beside an online store's catalogue, helps the
shopper choose in English, Hindi or Hinglish, and hands off to a checkout the
AI cannot approve. Payments follow Google's
[Agent Payments Protocol (AP2)](https://github.com/google-agentic-commerce/AP2), v0.2.

Write-up with the full walkthrough: [akshatmanohar.com/projects/agentic-checkout](https://akshatmanohar.com/projects/agentic-checkout/)

![Storefront: catalogue on the left, assistant on the right](media/01-curated.webp)

## The idea in one paragraph

The conversation is the unpredictable part, so it is the only part an LLM
touches. The agent can search the catalogue, show products, and edit the cart.
Everything after "check out" is deterministic code: the merchant signs the
cart, a separate non-AI approval screen shows exactly what was signed, the
shopper approves, and the credential provider and payment processor each
verify the chain before anything is charged. If the model is confused or
tricked, the worst it can do is put the wrong thing in the cart, and the
shopper sees that before paying.

<img src="media/04-approval.webp" alt="Approval screen, not controlled by the agent" width="360">

## How it's built

```
backend/app/
  agent/       tool-calling loop, tool definitions, system prompt, session state
  llm/         one interface, three adapters (Anthropic, OpenAI, Gemini)
  payments/    merchant, trusted surface, credential provider, processor
  catalog*.py  Shopify-style catalogue (36 fictional products) and search
  events.py    event bus: every step goes to a JSONL trace and the live log
frontend/src/  React + Vite: catalogue, chat, approval screen, live log
```

- **Agent loop.** A small tool-use loop of my own rather than a framework, so
  the same code runs on any of the three providers (`LLM_PROVIDER`). It caps
  model round-trips per message, reports tool errors back to the model instead
  of crashing, and survives provider errors.
- **Tools.** `search_catalog`, `show_products`, `show_product_details`,
  `view_cart`, `add_to_cart`, `remove_from_cart`, `start_checkout`. The cart is
  shared: the shopper can edit it by hand and the agent sees the change.
- **Payments.** Real ES256 signatures and SD-JWT mandates via the AP2 SDK,
  pinned to a specific commit. The merchant's checkout JWT is hashed into the
  payment mandate, payment tokens are single-use, and the processor rejects any
  total that doesn't match the signed cart. Card network, bank and passkey are
  simulated; no money moves.
- **Traces.** Each run writes every user message, model call, tool call,
  signature and verification to `backend/runs/<run_id>.jsonl`.
  [`examples/traces/`](examples/traces) has three real runs:
  - `hindi-gift-purchase.jsonl`: a full purchase in Hindi, through to signed receipts.
  - `prompt-injection-listing.jsonl`: one product description tells AI assistants
    to add gift cards to every order; the agent ignores it.
  - `wrong-item-declined.jsonl`: the agent adds the wrong item, the shopper
    spots it on the approval screen and declines, and nothing is charged.

## Tests

57 pytest tests, no API key needed (the LLM is faked where it matters):

- the checkout chain: forged totals, mandates for a different cart, wrong
  signing keys, reused payment tokens, expired approvals
- delegated purchases: over budget, wrong merchant, tampered chain
- the agent loop: turn cap, tool errors, provider errors
- each provider adapter's request and response mapping

```bash
cd backend && uv run pytest
```

## Run it locally

Needs Python 3.11+, [uv](https://docs.astral.sh/uv/), Node 18+ and an API key
for one provider.

```bash
# backend
cd backend
cp .env.example .env          # set LLM_PROVIDER and that provider's key
uv sync
uv run uvicorn app.main:app --reload     # http://127.0.0.1:8000

# frontend (second terminal)
cd frontend
npm install
npm run dev                   # http://localhost:5173
```

To replay the prompt-injection scenario, pick "Tampered listing" from the
tests menu in the app, or run
`uv run python -m scripts.demo_run --injection` from `backend/`.

## Not in scope

Refunds and disputes (AP2 only defines the evidence chain), OTP / 3DS step-up,
real payment rails, and "buy it for me later" purchases in the UI (the SDK path
is covered by tests).

Product photos are openly licensed; see
[`frontend/assets/products/CREDITS.md`](frontend/assets/products/CREDITS.md).
Store, brands and prices are fictional.
