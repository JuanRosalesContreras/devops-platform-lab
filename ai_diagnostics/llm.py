"""Controlled OpenAI Responses API client."""

import json
import urllib.request
import urllib.error

from time import monotonic
from decimal import Decimal
from dataclasses import dataclass

MODEL = "gpt-6-luna"

API_URL = "https://api.openai.com/v1/responses"

MAX_OUTPUT_TOKENS = 500
MAX_PAYLOAD_BYTES = 10000

ALLOWED_FIELDS = {
    "model",
    "instructions",
    "input",
    "text",
    "reasoning",
    "service_tier",
    "max_output_tokens",
    "store",
    "tools",
    "tool_choice",
    "parallel_tool_calls"
}


class LLMError(RuntimeError):
    """Controlled LLM operation failure."""


class NoRedirect(
    urllib.request.HTTPRedirectHandler
):

    def redirect_request(
        self, req, fp, code,
        msg, headers, newurl
    ):
        return None


@dataclass
class LLMResult:

    response: dict
    cost: Decimal
    elapsed: float
    input_tokens: int
    output_tokens: int


def validate_payload(payload):

    if not isinstance(payload, dict):
        raise LLMError("Invalid payload")

    if set(payload) - ALLOWED_FIELDS:
        raise LLMError(
            "Unexpected payload fields"
        )

    if payload.get("model") != MODEL:
        raise LLMError("Model not authorized")

    if payload.get("store") is not False:
        raise LLMError(
            "Response storage must be disabled"
        )

    if payload.get("service_tier") != "default":
        raise LLMError(
            "Unexpected service tier"
        )

    if payload.get("reasoning") != {
        "effort": "none"
    }:
        raise LLMError(
            "Unexpected reasoning settings"
        )

    limit = payload.get("max_output_tokens")

    if (
        type(limit) is not int
        or not 1 <= limit <= MAX_OUTPUT_TOKENS
    ):
        raise LLMError(
            "Output token limit rejected"
        )

    if "input" not in payload:
        raise LLMError("Missing input")

    tools = payload.get("tools", [])

    if not isinstance(tools, list):
        raise LLMError("Invalid tools")

    if len(tools) > 5:
        raise LLMError("Too many tools")

    for tool in tools:

        if (
            not isinstance(tool, dict)
            or tool.get("type") != "function"
            or tool.get("strict") is not True
        ):
            raise LLMError(
                "Only strict custom functions allowed"
            )

    if tools and payload.get(
        "parallel_tool_calls"
    ) is not False:

        raise LLMError(
            "Parallel tools not authorized"
        )

    body = json.dumps(
        payload,
        allow_nan=False
    ).encode("utf-8")

    if len(body) > MAX_PAYLOAD_BYTES:
        raise LLMError("Payload too large")

    return body


def post_json(body, api_key):

    request = urllib.request.Request(
        API_URL,
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        },
        method="POST"
    )

    opener = urllib.request.build_opener(
        NoRedirect()
    )

    try:

        with opener.open(
            request,
            timeout=60
        ) as response:

            return json.load(response)

    except urllib.error.HTTPError as error:

        raise LLMError(
            f"HTTP_STATUS={error.code}"
        ) from None

    except (
        urllib.error.URLError,
        TimeoutError,
        OSError
    ):

        raise LLMError(
            "API connection failed"
        ) from None


def extract_text(response):

    texts = []

    for item in response.get("output", []):

        if item.get("type") == "function_call":
            raise LLMError(
                "Unexpected function call"
            )

        if item.get("type") == "message":

            for content in item.get(
                "content", []
            ):

                if content.get("type") == "refusal":
                    raise LLMError(
                        "Model refused request"
                    )

                if content.get("type") == "output_text":

                    texts.append(
                        content.get("text", "")
                    )

    answer = "\n".join(texts).strip()

    if not answer:
        raise LLMError("Empty model response")

    return answer


class LLMClient:

    def __init__(
        self,
        api_key,
        budget,
        transport=None
    ):

        if (
            not isinstance(api_key, str)
            or not api_key.strip()
        ):
            raise LLMError("Empty API key")

        self._api_key = api_key.strip()
        self.budget = budget

        self.transport = (
            transport
            if transport is not None
            else post_json
        )

    def close(self):
        self._api_key = None

    def call(self, payload):

        if self._api_key is None:
            raise LLMError("Client closed")

        body = validate_payload(payload)

        self.budget.reserve()

        started = monotonic()

        # Una sola solicitud.
        # No existe mecanismo de reintentos.

        result = self.transport(
            body,
            self._api_key
        )

        elapsed = monotonic() - started

        if not isinstance(result, dict):
            raise LLMError(
                "Unexpected API response"
            )

        if result.get("model") != MODEL:
            raise LLMError(
                "Unexpected response model"
            )

        tier = result.get("service_tier")

        if tier not in (None, "default", "standard"):
            raise LLMError(
                "Unexpected response service tier"
            )

        usage = result.get("usage") or {}

        input_tokens = usage.get("input_tokens")
        output_tokens = usage.get("output_tokens")

        cost = self.budget.settle(
            input_tokens,
            output_tokens
        )

        if result.get("status") != "completed":
            raise LLMError(
                "Incomplete model response"
            )

        return LLMResult(
            response=result,
            cost=cost,
            elapsed=elapsed,
            input_tokens=input_tokens,
            output_tokens=output_tokens
        )
