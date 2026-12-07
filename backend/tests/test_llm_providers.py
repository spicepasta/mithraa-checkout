"""Contract tests: every adapter maps the same neutral conversation to its
vendor format and maps a canned vendor response back to the same
LLMResponse. SDK clients are faked; no network."""

from __future__ import annotations

from types import SimpleNamespace as NS

import pytest

from app.llm import ConfigError, Message, ProviderError, ToolCall, ToolSpec, create_provider
from app.llm import anthropic_provider as ap
from app.llm import google_provider as gp
from app.llm import openai_provider as op

TOOL = ToolSpec(
    "add_to_cart",
    "Add a product",
    {"type": "object", "properties": {"sku": {"type": "string"}}, "required": ["sku"]},
)
CALL = ToolCall(id="call_1", name="add_to_cart", arguments={"sku": "nc-headphones-x1"})
CONVO = (
    Message(role="user", text="add the headphones"),
    Message(role="assistant", text="Adding.", tool_calls=(CALL,)),
    Message(role="tool", text='{"ok": true}', tool_call_id="call_1", tool_name="add_to_cart"),
)


class FakeAsync:
    """Records kwargs and returns a canned response."""

    def __init__(self, response):
        self.response = response
        self.calls: list[dict] = []

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        return self.response

    async def generate_content(self, **kwargs):
        self.calls.append(kwargs)
        return self.response


def assert_tool_call_response(resp, provider: str) -> None:
    assert resp.provider == provider
    assert resp.stop == "tool_calls"
    assert resp.message.text == "Adding."
    assert [(c.name, c.arguments) for c in resp.message.tool_calls] == [
        ("add_to_cart", {"sku": "nc-headphones-x1"})
    ]
    assert resp.usage.input_tokens == 11
    assert resp.usage.output_tokens == 7


# ---------- Anthropic ----------

def _anthropic_response():
    return NS(
        content=[
            NS(type="thinking", thinking="", signature="sig"),
            NS(type="text", text="Adding."),
            NS(type="tool_use", id="call_1", name="add_to_cart",
               input={"sku": "nc-headphones-x1"}),
        ],
        stop_reason="tool_use",
        usage=NS(input_tokens=11, output_tokens=7),
        model="claude-opus-5-5",
    )


async def test_anthropic_roundtrip_uses_fallback_beta_for_opus():
    fake = FakeAsync(_anthropic_response())
    client = NS(beta=NS(messages=fake), messages=FakeAsync(None))
    provider = ap.AnthropicProvider(model="claude-opus-5-5", client=client)

    resp = await provider.complete("sys", CONVO, (TOOL,))

    assert_tool_call_response(resp, "anthropic")
    sent = fake.calls[0]
    assert sent["betas"] == [ap.FALLBACK_BETA] and sent["fallbacks"] == "default"
    assert sent["tools"][0]["input_schema"] == TOOL.parameters
    tool_turn = sent["messages"][-1]
    assert tool_turn["role"] == "user"
    assert tool_turn["content"][0]["type"] == "tool_result"
    assert tool_turn["content"][0]["tool_use_id"] == "call_1"


async def test_anthropic_plain_create_for_models_without_fallback():
    fake = FakeAsync(_anthropic_response())
    client = NS(beta=NS(messages=FakeAsync(None)), messages=fake)
    provider = ap.AnthropicProvider(model="claude-haiku-5-5", client=client)
    await provider.complete("sys", CONVO, (TOOL,))
    assert "betas" not in fake.calls[0]


def test_anthropic_replays_raw_content_verbatim():
    raw = [NS(type="thinking", thinking="", signature="sig")]
    msg = Message(role="assistant", text="x", raw=raw, raw_provider="anthropic")
    wire = ap.to_wire_messages((Message(role="user", text="hi"), msg))
    assert wire[1]["content"] is raw


def test_anthropic_tool_results_and_next_user_text_share_one_turn():
    convo = (*CONVO, Message(role="user", text="thanks"))
    wire = ap.to_wire_messages(convo)
    last = wire[-1]
    assert last["role"] == "user"
    assert [b["type"] for b in last["content"]] == ["tool_result", "text"]


# ---------- OpenAI ----------

def _openai_response(arguments: str = '{"sku": "nc-headphones-x1"}'):
    call = NS(id="call_1", function=NS(name="add_to_cart", arguments=arguments))
    return NS(
        choices=[NS(message=NS(content="Adding.", tool_calls=[call]),
                    finish_reason="tool_calls")],
        usage=NS(prompt_tokens=11, completion_tokens=7),
        model="test-model",
    )


async def test_openai_roundtrip():
    fake = FakeAsync(_openai_response())
    provider = op.OpenAIProvider(model="test-model",
                                 client=NS(chat=NS(completions=fake)))
    resp = await provider.complete("sys", CONVO, (TOOL,))

    assert_tool_call_response(resp, "openai")
    sent = fake.calls[0]["messages"]
    assert sent[0] == {"role": "system", "content": "sys"}
    assert sent[2]["tool_calls"][0]["function"]["name"] == "add_to_cart"
    assert sent[3] == {"role": "tool", "tool_call_id": "call_1", "content": '{"ok": true}'}


async def test_openai_invalid_tool_json_raises():
    fake = FakeAsync(_openai_response(arguments="{not json"))
    provider = op.OpenAIProvider(model="m", client=NS(chat=NS(completions=fake)))
    with pytest.raises(ProviderError):
        await provider.complete("sys", CONVO, (TOOL,))


# ---------- Google ----------

def _google_response():
    content = NS(role="model", parts=[
        NS(text="Adding.", function_call=None),
        NS(text=None, function_call=NS(id=None, name="add_to_cart",
                                       args={"sku": "nc-headphones-x1"})),
    ])
    return NS(
        candidates=[NS(content=content, finish_reason=NS(name="STOP"))],
        usage_metadata=NS(prompt_token_count=11, candidates_token_count=7),
    )


async def test_google_roundtrip():
    fake = FakeAsync(_google_response())
    provider = gp.GoogleProvider(model="test-gemini",
                                 client=NS(aio=NS(models=fake)))
    resp = await provider.complete("sys", CONVO, (TOOL,))

    assert_tool_call_response(resp, "google")
    sent = fake.calls[0]
    assert sent["config"]["automatic_function_calling"] == {"disable": True}
    decl = sent["config"]["tools"][0]["function_declarations"][0]
    assert decl["parameters_json_schema"] == TOOL.parameters
    fn_resp = sent["contents"][-1]["parts"][0]["function_response"]
    assert fn_resp == {"name": "add_to_cart", "response": {"result": '{"ok": true}'}}


def test_google_missing_usage_is_none_not_zero():
    resp = _google_response()
    resp.usage_metadata = None
    out = gp.from_wire_response(resp, "m")
    assert out.usage.input_tokens is None and out.usage.output_tokens is None


# ---------- factory ----------

def test_factory_defaults_to_anthropic_opus():
    p = create_provider({"ANTHROPIC_API_KEY": "x"})
    assert (p.name, p.model) == ("anthropic", "claude-opus-5-5")


@pytest.mark.parametrize("env, msg", [
    ({"LLM_PROVIDER": "mistral"}, "must be one of"),
    ({"LLM_PROVIDER": "openai", "OPENAI_API_KEY": "x"}, "LLM_MODEL is required"),
    ({"LLM_PROVIDER": "google", "LLM_MODEL": "g"}, "GOOGLE_API_KEY"),
])
def test_factory_rejects_bad_config(env, msg):
    with pytest.raises(ConfigError, match=msg):
        create_provider(env)


def test_factory_builds_openai_and_google():
    o = create_provider({"LLM_PROVIDER": "openai", "LLM_MODEL": "m", "OPENAI_API_KEY": "k"})
    g = create_provider({"LLM_PROVIDER": "google", "LLM_MODEL": "g", "GOOGLE_API_KEY": "k"})
    assert (o.name, g.name) == ("openai", "google")
