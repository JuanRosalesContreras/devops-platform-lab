import pytest

from decimal import Decimal

from ai_diagnostics.budget import (
    BUDGET,
    RESERVATION,
    MINIMUM_COST,
    BudgetError,
    budget_session,
    estimate_cost
)


@pytest.fixture
def ledger(tmp_path):

    path = tmp_path / "ai-budget.txt"

    path.write_text(
        str(MINIMUM_COST)
    )

    return path


def test_cost_calculation():

    assert estimate_cost(
        95, 400
    ) == Decimal("0.00020950")


def test_negative_tokens_rejected():

    with pytest.raises(ValueError):
        estimate_cost(-1, 100)


def test_persistent_reservation(ledger):

    with budget_session(
        ledger=ledger
    ) as session:

        session.reserve()

        assert Decimal(
            ledger.read_text()
        ) == MINIMUM_COST + RESERVATION


def test_settlement(ledger):

    with budget_session(
        ledger=ledger
    ) as session:

        session.reserve()

        cost = session.settle(100, 100)

        assert cost == Decimal("0.000060")

        assert Decimal(
            ledger.read_text()
        ) == MINIMUM_COST + cost


def test_unresolved_reservation_preserved(ledger):

    with pytest.raises(RuntimeError):

        with budget_session(
            ledger=ledger
        ) as session:

            session.reserve()

            raise RuntimeError("Simulated failure")

    assert Decimal(
        ledger.read_text()
    ) == MINIMUM_COST + RESERVATION


def test_budget_blocks_requests(ledger):

    ledger.write_text(str(BUDGET))

    with pytest.raises(BudgetError):

        with budget_session(
            ledger=ledger
        ):
            pass


def test_request_limit(ledger):

    with budget_session(
        ledger=ledger,
        max_requests=1
    ) as session:

        session.reserve()
        session.settle(100, 100)

        with pytest.raises(BudgetError):
            session.reserve()


def test_pending_request_blocks_next(ledger):

    with budget_session(
        ledger=ledger,
        max_requests=2
    ) as session:

        session.reserve()

        with pytest.raises(BudgetError):
            session.reserve()


def test_corrupt_ledger(ledger):

    ledger.write_text("invalid")

    with pytest.raises(BudgetError):

        with budget_session(
            ledger=ledger
        ):
            pass


def test_missing_ledger(tmp_path):

    with pytest.raises(BudgetError):

        with budget_session(
            ledger=tmp_path / "missing.txt"
        ):
            pass


def test_nan_ledger_rejected(ledger):

    ledger.write_text("NaN")

    with pytest.raises(BudgetError):

        with budget_session(
            ledger=ledger
        ):
            pass


def test_reservation_exceeded(ledger):

    with budget_session(
        ledger=ledger
    ) as session:

        session.reserve()

        with pytest.raises(BudgetError):
            session.settle(100000, 500)

        assert session.active is False

        assert Decimal(
            ledger.read_text()
        ) > MINIMUM_COST + RESERVATION
