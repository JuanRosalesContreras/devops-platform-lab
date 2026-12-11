import json

import pytest

from types import SimpleNamespace
from decimal import Decimal

from ai_diagnostics import agent as a

from ai_diagnostics.budget import (
    MINIMUM_COST,
    budget_session
)

from ai_diagnostics.llm import (
    MODEL,
    LLMClient,
    LLMError
)


def evidence():

    return {
        "namespace": a.NAMESPACE,
        "workload": a.WORKLOAD,
        "deployment": {
            "desired_replicas": 1,
            "ready_replicas": 1,
            "available_replicas": 1,
            "updated_replicas": 1
        },
        "pods": [{
            "phase": "Running",
            "ready": True,
            "containers_ready": True,
            "terminating": False
        }]
    }


def diagnosis():

    return {
        "health": "healthy",
        "cause_code": "NONE",
        "evidence_refs": [
            "deployment",
            "pods"
        ],
        "explanation": "No observed failures",
        "recommendation": "Continue monitoring"
    }


def tool_call():

    return {
        "type": "function_call",
        "name": a.TOOL_NAME,
        "call_id": "call_test",
        "arguments": json.dumps({
            "namespace": a.NAMESPACE,
            "workload": a.WORKLOAD
        })
    }


def model_response(output):

    return {
        "model": MODEL,
        "status": "completed",
        "usage": {
            "input_tokens": 100,
            "output_tokens": 100
        },
        "output": output
    }


def diagnosis_response(text=None):

    return model_response([{
        "type": "message",
        "content": [{
            "type": "output_text",
            "text": (
                json.dumps(diagnosis())
                if text is None
                else text
            )
        }]
    }])


class FakeClient:

    def __init__(self, responses):

        self.responses = iter(responses)
        self.calls = []

    def call(self, payload):

        self.calls.append(payload)

        return SimpleNamespace(
            response=next(self.responses),
            input_tokens=100,
            output_tokens=100,
            elapsed=0.1
        )


def test_agent_full_integration(tmp_path):

    ledger = tmp_path / "ai-budget.txt"

    ledger.write_text(
        str(MINIMUM_COST)
    )

    responses = iter([
        model_response([tool_call()]),
        diagnosis_response()
    ])

    requests = []
    collected = []

    def transport(body, key):

        assert key == "FAKE_TEST_KEY"

        requests.append(
            json.loads(body)
        )

        return next(responses)

    def collect():

        collected.append(True)

        return evidence()

    with budget_session(
        ledger=ledger,
        max_requests=2
    ) as budget:

        client = LLMClient(
            "FAKE_TEST_KEY",
            budget,
            transport=transport
        )

        result = a.run_agent(
            client,
            collect
        )

        client.close()

        assert result["diagnosis"]["health"] == "healthy"
        assert result["tools_executed"] == 1
        assert budget.requests == 2

        assert (
            budget.execution_cost
            == Decimal("0.000120")
        )

    assert len(requests) == 2
    assert len(collected) == 1

    assert requests[0]["tool_choice"] == "required"
    assert requests[1]["tool_choice"] == "none"

    returned = requests[1]["input"][-1]

    assert returned["type"] == "function_call_output"
    assert returned["call_id"] == "call_test"

    assert json.loads(
        returned["output"]
    ) == evidence()


@pytest.mark.parametrize(
    "change",
    [
        {"name": "delete_pod"},
        {"call_id": ""},
        {"arguments": "invalid-json"},
        {"arguments": '{"namespace":"helm-prod"}'},
        {"arguments": '{"namespace":"helm-dev","workload":"other"}'}
    ]
)
def test_invalid_tool_call_blocked(change):

    call = tool_call()
    call.update(change)

    client = FakeClient([
        model_response([call])
    ])

    collected = []

    with pytest.raises(a.AgentError):

        a.run_agent(
            client,
            lambda: collected.append(True)
        )

    assert len(collected) == 0
    assert len(client.calls) == 1


def test_multiple_tools_blocked():

    client = FakeClient([
        model_response([
            tool_call(),
            tool_call()
        ])
    ])

    with pytest.raises(a.AgentError):

        a.run_agent(
            client,
            evidence
        )

    assert len(client.calls) == 1


def test_collection_failure_stops_agent():

    client = FakeClient([
        model_response([tool_call()])
    ])

    def failed_collection():

        raise a.collector.KubernetesError(
            "Test collection failure"
        )

    with pytest.raises(
        a.collector.KubernetesError
    ):

        a.run_agent(
            client,
            failed_collection
        )

    assert len(client.calls) == 1


def test_invalid_final_json():

    client = FakeClient([
        model_response([tool_call()]),
        diagnosis_response("not-json")
    ])

    with pytest.raises(a.AgentError):

        a.run_agent(
            client,
            evidence
        )


def test_invalid_health():

    result = diagnosis()
    result["health"] = "invented"

    with pytest.raises(a.AgentError):

        a.validate_diagnosis(
            result,
            evidence()
        )


def test_invalid_evidence_reference():

    result = diagnosis()
    result["evidence_refs"] = ["secrets"]

    with pytest.raises(a.AgentError):

        a.validate_diagnosis(
            result,
            evidence()
        )


def test_extra_command_rejected():

    result = diagnosis()
    result["command"] = "unauthorized"

    with pytest.raises(a.AgentError):

        a.validate_diagnosis(
            result,
            evidence()
        )


def test_additional_tool_call_rejected():

    client = FakeClient([
        model_response([tool_call()]),
        model_response([tool_call()])
    ])

    with pytest.raises(LLMError):

        a.run_agent(
            client,
            evidence
        )

    assert len(client.calls) == 2


def test_false_healthy_diagnosis_rejected():

    data = evidence()
    data["pods"][0]["ready"] = False

    with pytest.raises(a.AgentError):

        a.validate_diagnosis(
            diagnosis(),
            data
        )


def test_no_pods_cannot_be_healthy():

    data = evidence()
    data["pods"] = []

    with pytest.raises(a.AgentError):

        a.validate_diagnosis(
            diagnosis(),
            data
        )
