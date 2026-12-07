"""The model call.

One function, one job: take a conversation, stream back the assistant's reply.

Everything provider-specific lives in environment variables, so switching from
OpenAI to Azure to a self-hosted model is a config change, not a code change.
That property matters more than it looks like it does right now -- see the
"Where does this live?" section of the README.
"""

import json
import os

from litellm import completion, cost_per_token, token_counter

# LiteLLM picks the provider from the model string:
#   "gpt-4.1-mini"                    -> OpenAI
#   "azure/my-deployment"             -> Azure OpenAI
#   "anthropic/claude-sonnet-5"       -> Anthropic
#   "ollama/llama3.2"                 -> a model running on your laptop
#   "openai/my-model" + LLM_API_BASE  -> any OpenAI-compatible server (vLLM, LM Studio, ...)
MODEL = os.getenv("LLM_MODEL", "gpt-4.1-mini")
API_BASE = os.getenv("LLM_API_BASE")  # only needed for self-hosted / gateway endpoints
EXTRA_HEADERS = json.loads(os.getenv("LLM_EXTRA_HEADERS") or "{}")
# The gateway turns thinking off with a value Sonnet 5.5 rejects; .env sends the one it accepts (between_tools).
# A plain word, not JSON, because uv and docker read quotes in .env differently.
THINKING = os.getenv("LLM_THINKING")
# Without it the gateway stops a reply at 4,096 tokens, which cuts a long assessment mid-JSON.
MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "16000"))
# A gateway hiccup (429, 5xx) should not fail a whole assessment. LiteLLM retries only those.
NUM_RETRIES = 2
# A model on this laptop's CPU needs minutes for one long assessment; the gateway never does.
TIMEOUT = int(os.getenv("LLM_TIMEOUT", "300"))
# Qwen3 in Ollama thinks before every answer unless told not to; LiteLLM sends "none" as think=false.
REASONING_EFFORT = os.getenv("LLM_REASONING_EFFORT")

SYSTEM_PROMPT = os.getenv(
    "SYSTEM_PROMPT",
    "You are a helpful assistant. Be concise and concrete.",
)


def stream_reply(message: str, history: list[dict] | None = None):
    """Yield the assistant's reply as it arrives, one growing string at a time.

    `history` is a list of {"role": ..., "content": ...} dicts. We rebuild the
    full message list on every turn -- the model is stateless, so the
    conversation only exists because we keep sending it.
    """
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend(history or [])
    messages.append({"role": "user", "content": message})

    kwargs = {"model": MODEL, "messages": messages, "stream": True, "max_tokens": MAX_TOKENS,
              "timeout": TIMEOUT, "num_retries": NUM_RETRIES}
    if API_BASE:
        kwargs["api_base"] = API_BASE
    if EXTRA_HEADERS:
        kwargs["extra_headers"] = EXTRA_HEADERS
    if THINKING:
        kwargs["extra_body"] = {"thinking": {"type": THINKING}}
    if REASONING_EFFORT:
        kwargs["reasoning_effort"] = REASONING_EFFORT

    reply = ""
    for chunk in completion(**kwargs):
        piece = chunk.choices[0].delta.content
        if piece:
            reply += piece
            yield reply


def estimate_prompt_cost(message: str, history: list[dict] | None = None) -> float | None:
    """Estimate the input cost in USD of sending `message` before sending it.

    Only the prompt side is priced -- the reply length is unknown until it
    arrives. Returns None when LiteLLM has no price for MODEL (self-hosted,
    ollama, a gateway alias), because a made-up zero would read as "free".
    """
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend(history or [])
    messages.append({"role": "user", "content": message})

    prompt_tokens = token_counter(model=MODEL, messages=messages)
    try:
        prompt_cost, _ = cost_per_token(model=MODEL, prompt_tokens=prompt_tokens, completion_tokens=0)
    except Exception:
        return None
    return prompt_cost


def chat_with_tools(messages: list[dict], tools: list[dict]):
    """One model turn with tools offered; returns the assistant message (text or tool calls).

    No temperature: newer models behind the gateway reject it, so every call runs at the
    provider's default.
    """
    kwargs = {"model": MODEL, "messages": messages, "tools": tools, "max_tokens": MAX_TOKENS,
              "timeout": TIMEOUT, "num_retries": NUM_RETRIES}
    if API_BASE:
        kwargs["api_base"] = API_BASE
    if EXTRA_HEADERS:
        kwargs["extra_headers"] = EXTRA_HEADERS
    if THINKING:
        kwargs["extra_body"] = {"thinking": {"type": THINKING}}
    if REASONING_EFFORT:
        kwargs["reasoning_effort"] = REASONING_EFFORT
    return completion(**kwargs).choices[0].message
