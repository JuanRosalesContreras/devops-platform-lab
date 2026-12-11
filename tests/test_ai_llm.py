import json

import pytest

from decimal import Decimal

from ai_diagnostics.budget import (
    MINIMUM_COST,
    RESERVATION,
    BudgetError,
    budget_session
)

from ai_diagnostics.llm import (
    MODEL,
    LLMClient,
    LLMError,
    extract_text,
    validate_payload
)


def payload():

    return {
        "model": MODEL,
        "input": "Synthetic test",
        "reasoning": {
            "effort": "none"
        },
        "service_tier": "default",
        "max_output_tokens": 250,
        "store": False
    }


def response(status="completed"):

    return {
        "model": MODEL,
        "status": status,
        "usage": {
            "input_tokens": 100,
            "output_tokens": 100
        },
        "output": [{
            "type": "message",
            "content": [{
                "type": "output_text",
                "text": "Test diagnosis"
            }]
        }]
    }


@pytest.fixture
def ledger(tmp_path):

    path = tmp_path / "ai-budget.txt"

    path.write_text(str(MINIMUM_COST))

    return path


def test_successful_api_call(ledger):

    calls = []

    def transport(body, key):

        calls.append(json.loads(body))

        assert key == "FAKE_TEST_KEY"

        return response()

    with budget_session(
        ledger=ledger
    ) as budget:

        client = LLMClient(
            "FAKE_TEST_KEY",
            budget,
            transport=transport
        )

        result = client.call(payload())

        client.close()

        assert result.cost == Decimal("0.000060")

        assert extract_text(
            result.response
        ) == "Test diagnosis"

        assert len(calls) == 1
        assert budget.requests == 1


@pytest.mark.parametrize(
    "field,value",
    [
        ("model", "unauthorized-model"),
        ("store", True),
        ("max_output_tokens", 501),
        ("service_tier", "priority"),
        ("reasoning", {"effort": "high"})
    ]
)
def test_unsafe_payload_rejected(field, value):

    request = payload()
    request[field] = value

    with pytest.raises(LLMError):
        validate_payload(request)


def test_paid_builtin_tools_blocked():

    request = payload()

    request["tools"] = [{
        "type": "web_search"
    }]

    with pytest.raises(LLMError):
        validate_payload(request)


def test_unknown_parameter_blocked():

    request = payload()
    request["background"] = True

    with pytest.raises(LLMError):
        validate_payload(request)


def test_payload_size_limit():

    request = payload()
    request["input"] = "x" * 20000

    with pytest.raises(LLMError):
        validate_payload(request)


def test_failure_without_retry(ledger):

    calls = []

    def transport(body, key):

        calls.append(body)

        raise LLMError("Simulated connection failure")

    with budget_session(
        ledger=ledger,
        max_requests=2
    ) as budget:

        client = LLMClient(
            "FAKE_TEST_KEY",
            budget,
            transport=transport
        )

        with pytest.raises(LLMError):
            client.call(payload())

        assert len(calls) == 1

        assert Decimal(
            ledger.read_text()
        ) == MINIMUM_COST + RESERVATION

        with pytest.raises(BudgetError):
            client.call(payload())

        assert len(calls) == 1


def test_incomplete_response_cost_recorded(ledger):

    with budget_session(
        ledger=ledger
    ) as budget:

        client = LLMClient(
            "FAKE_TEST_KEY",
            budget,
            transport=lambda body, key: response(
                "incomplete"
            )
        )

        with pytest.raises(LLMError):
            client.call(payload())

        assert Decimal(
            ledger.read_text()
        ) == MINIMUM_COST + Decimal("0.000060")


def test_missing_usage_preserves_reservation(ledger):

    incomplete_usage = response()
    incomplete_usage.pop("usage")

    with budget_session(
        ledger=ledger
    ) as budget:

        client = LLMClient(
            "FAKE_TEST_KEY",
            budget,
            transport=lambda body, key: incomplete_usage
        )

        with pytest.raises(ValueError):
            client.call(payload())

        assert Decimal(
            ledger.read_text()
        ) == MINIMUM_COST + RESERVATION


def test_refusal_rejected():

    result = {
        "output": [{
            "type": "message",
            "content": [{
                "type": "refusal",
                "refusal": "Test refusal"
            }]
        }]
    }

    with pytest.raises(LLMError):
        extract_text(result)


def test_empty_response_rejected():

    with pytest.raises(LLMError):
        extract_text({"output": []})


def test_unexpected_function_call_rejected():

    with pytest.raises(LLMError):

        extract_text({
            "output": [{
                "type": "function_call",
                "name": "unauthorized"
            }]
        })


def test_closed_client_cannot_call(ledger):

    with budget_session(
        ledger=ledger
    ) as budget:

        client = LLMClient(
            "FAKE_TEST_KEY",
            budget
        )

        client.close()

        with pytest.raises(LLMError):
            client.call(payload())

        assert budget.requests == 0
