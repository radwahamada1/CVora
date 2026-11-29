"""Anthropic Claude provider (official SDK).

* structured output via client.beta.messages.parse(output_format=...)
* server-side refusal fallbacks enabled (fallbacks="default")
* automatic prompt caching (the large profile block repeats across jobs)
* timeouts, SDK retries with backoff, token and cost tracking
* typed errors mapped to plain-language messages"""
from __future__ import annotations

import logging
from typing import Any

import anthropic

from ..core.models import JobAnalysis, MasterProfile, TailorDraft
from .base import AIError, CallOptions, Cancelled, Usage
from .schemas import AIImportedProfile, AIJobAnalysis, AITailorDraft

log = logging.getLogger("cvora.ai.anthropic")

# USD per million tokens: (input, output, cache read). Cache writes bill at 1.25x input.
PRICES = {
    "claude-opus-5-5": (4.00, 20.00, 0.20),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10),
    "claude-haiku-5-5": (0.10, 0.50, 0.01),
}
FALLBACK_BETA = "server-side-fallback-2026-07-01"


def estimate_cost(model: str, usage) -> float:
    pin, pout, pread = PRICES.get(model, PRICES["claude-opus-5-5"])
    i = getattr(usage, "input_tokens", 0) or 0
    o = getattr(usage, "output_tokens", 0) or 0
    r = getattr(usage, "cache_read_input_tokens", 0) or 0
    w = getattr(usage, "cache_creation_input_tokens", 0) or 0
    return round((i * pin + o * pout + r * pread + w * pin * 1.25) / 1_000_000, 6)


class AnthropicProvider:
    name = "anthropic"
    sends_data_externally = True

    def __init__(self, api_key: str, model: str = "claude-opus-5-5", client: Any = None):
        self.model = model
        self.client = client or anthropic.Anthropic(api_key=api_key, timeout=120.0, max_retries=2)

    # ------------------------------------------------------------------ calls
    def generate(self, task, system, user, schema, options: CallOptions, context=None):
        ai_schema = {JobAnalysis: AIJobAnalysis, TailorDraft: AITailorDraft,
                     MasterProfile: AIImportedProfile}.get(schema)
        if ai_schema is None:
            raise ValueError(f"unsupported schema {schema}")
        if options.cancel_check():
            raise Cancelled()
        content = self._content(task, user)
        try:
            resp = self.client.with_options(timeout=options.timeout_s, max_retries=options.max_retries).beta.messages.parse(
                model=self.model,
                max_tokens=16000,
                system=system,
                messages=[{"role": "user", "content": content}],
                output_format=ai_schema,
                cache_control={"type": "ephemeral"},
                betas=[FALLBACK_BETA],
                fallbacks="default",
            )
        except anthropic.AuthenticationError as e:
            raise AIError("the API key was rejected. Check it in Settings") from e
        except anthropic.PermissionDeniedError as e:
            raise AIError("this API key can't use that model") from e
        except anthropic.NotFoundError as e:
            raise AIError(f"model {self.model} isn't available to this key") from e
        except anthropic.RateLimitError as e:
            raise AIError("the provider is rate-limiting requests. Try again in a minute") from e
        except anthropic.BadRequestError as e:
            raise AIError(f"the provider rejected the request ({getattr(e, 'message', 'bad request')[:120]})") from e
        except anthropic.APITimeoutError as e:
            raise AIError("the request timed out") from e
        except anthropic.APIConnectionError as e:
            raise AIError("couldn't reach the provider. Check your internet connection") from e
        except anthropic.APIStatusError as e:
            raise AIError(f"provider error {e.status_code}") from e
        if options.cancel_check():
            raise Cancelled()
        served_by = getattr(resp, "model", None) or self.model
        usage = Usage(provider=self.name, model=served_by,
                      input_tokens=getattr(resp.usage, "input_tokens", 0) or 0,
                      output_tokens=getattr(resp.usage, "output_tokens", 0) or 0,
                      cache_read_tokens=getattr(resp.usage, "cache_read_input_tokens", 0) or 0,
                      cost_usd=estimate_cost(served_by, resp.usage))
        if resp.stop_reason == "refusal":
            raise AIError("the model declined this request")
        if resp.stop_reason == "max_tokens":
            raise AIError("the response was cut off before it finished")
        parsed = getattr(resp, "parsed_output", None)
        if parsed is None:
            raise AIError("the response didn't match the expected format")
        if ai_schema is AIJobAnalysis:
            out = parsed.to_internal()
        elif ai_schema is AIImportedProfile:
            try:
                out = parsed.to_internal((context or {}).get("contact", {}))
            except ValueError as e:
                raise AIError("the extracted profile wasn't valid") from e
        else:
            out = parsed.to_internal(self.name)
        return out, usage

    @staticmethod
    def _content(task: str, user: str) -> list[dict]:
        """For tailoring, put the profile (identical across jobs) in its own leading
        block so the automatic cache can reuse it between job postings."""
        if task == "tailor" and user.startswith("<profile>") and "</profile>" in user:
            head, tail = user.split("</profile>", 1)
            return [{"type": "text", "text": head + "</profile>"}, {"type": "text", "text": tail.lstrip()}]
        return [{"type": "text", "text": user}]

    # ------------------------------------------------------------------ settings test
    def test(self) -> tuple[bool, str]:
        """Checks the key and model access without generating tokens (no cost)."""
        try:
            m = self.client.with_options(timeout=10.0, max_retries=0).models.retrieve(self.model)
            return True, f"Connected. {getattr(m, 'display_name', self.model)} is available."
        except anthropic.AuthenticationError:
            return False, "The API key was rejected."
        except anthropic.NotFoundError:
            return False, f"{self.model} isn't available to this key."
        except anthropic.APIConnectionError:
            return False, "Couldn't reach Anthropic. Check your internet connection."
        except anthropic.APIStatusError as e:
            return False, f"Anthropic returned an error ({e.status_code})."
