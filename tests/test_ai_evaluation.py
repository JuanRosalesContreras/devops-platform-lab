import pytest

from decimal import Decimal

from ai_diagnostics.evaluate import (
    CASES,
    BUDGET,
    build_payload,
    check_budget,
    grade
)


def valid_diagnosis(case):

    health, cause = case["expected"]

    return {
        "health": health,
        "cause_code": cause,
        "evidence_ids": ["e1", "e2"],
        "explanation": "Test fixture"
    }


@pytest.mark.parametrize("case", CASES)
def test_correct_diagnosis(case):

    assert grade(
        case,
        valid_diagnosis(case)
    )


def test_wrong_diagnosis_fails():

    diagnosis = valid_diagnosis(CASES[0])

    diagnosis["cause_code"] = "MISSING_APP_CONFIG"

    assert not grade(CASES[0], diagnosis)


def test_invalid_evidence_rejected():

    diagnosis = valid_diagnosis(CASES[0])

    diagnosis["evidence_ids"] = ["e99"]

    with pytest.raises(ValueError):
        grade(CASES[0], diagnosis)


def test_invalid_cause_rejected():

    diagnosis = valid_diagnosis(CASES[0])

    diagnosis["cause_code"] = "INVENTED_CAUSE"

    with pytest.raises(ValueError):
        grade(CASES[0], diagnosis)


def test_extra_field_rejected():

    diagnosis = valid_diagnosis(CASES[0])

    diagnosis["command"] = "unauthorized"

    with pytest.raises(ValueError):
        grade(CASES[0], diagnosis)


def test_budget_blocks_requests():

    with pytest.raises(RuntimeError):
        check_budget(BUDGET, 1)


def test_request_limit():

    with pytest.raises(ValueError):
        check_budget(Decimal("0.001"), 6)


def test_ground_truth_not_in_input():

    case = CASES[1]

    payload = build_payload(case)

    assert "expected" not in payload["input"]

    assert case["expected"][1] not in payload["input"]
