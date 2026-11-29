"""Provider-neutral AI interface.

A provider turns (system, user, output schema) into a validated pydantic object.
Real providers ignore `context`; the fake provider uses it to compute a
deterministic answer from the structured inputs (tests, offline demo)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class AIError(RuntimeError):
    """Raised for provider failures the user should see in plain words."""


class Cancelled(RuntimeError):
    pass


@dataclass
class Usage:
    provider: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cost_usd: float = 0.0
    cached: bool = False          # served from CVora's local response cache
    attempts: int = 1


@dataclass
class CallOptions:
    timeout_s: float = 120.0
    max_retries: int = 2
    cancel_check: Callable[[], bool] = field(default=lambda: False)


class AIProvider(Protocol):
    name: str
    model: str
    sends_data_externally: bool

    def generate(self, task: str, system: str, user: str, schema: type[T],
                 options: CallOptions, context: dict[str, Any] | None = None) -> tuple[T, Usage]:
        ...
