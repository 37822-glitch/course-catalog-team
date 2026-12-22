"""All external model calls. Never log prompts, responses, errors or credentials."""

import json
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter

from openai import OpenAI, OpenAIError
from pydantic import BaseModel

from config import settings
from services import ServiceError

log = logging.getLogger(__name__)
PROMPTS = Path(__file__).with_name("prompts")


def unavailable() -> ServiceError:
    return ServiceError(
        "AI_UNAVAILABLE",
        "The course assistant is temporarily unavailable. Try again later.",
    )


def require_provider() -> None:
    if settings.ai_mode == "live" and not settings.openai_api_key:
        raise unavailable()


@contextmanager
def model_call(model: str) -> Iterator[dict]:
    usage = {"tokens": 0}
    start = perf_counter()
    try:
        yield usage
    except OpenAIError:
        raise unavailable() from None
    finally:
        log.info(
            "AI model=%s duration_ms=%.1f tokens=%d",
            model,
            (perf_counter() - start) * 1000,
            usage["tokens"],
        )


def client() -> OpenAI:
    require_provider()
    # The only retry is the explicit JSON validation retry in ai.py.
    return OpenAI(api_key=settings.openai_api_key, timeout=18.0, max_retries=0)


def complete(
    prompt: str, text: str, courses: list[dict], response_type: type[BaseModel]
) -> str:
    messages = [
        {"role": "system", "content": (PROMPTS / prompt).read_text(encoding="utf-8")},
        {
            "role": "user",
            "content": json.dumps({"courses": courses}, ensure_ascii=False),
        },
        {"role": "user", "content": text},
    ]
    with model_call(settings.openai_model) as usage, client() as api:
        response = api.responses.create(
            model=settings.openai_model,
            input=messages,
            max_output_tokens=800,
            text={
                "format": {
                    "type": "json_schema",
                    "name": response_type.__name__,
                    "schema": response_type.model_json_schema(),
                    "strict": True,
                }
            },
            store=False,
        )
        if response.usage:
            usage["tokens"] = response.usage.total_tokens
        return response.output_text
