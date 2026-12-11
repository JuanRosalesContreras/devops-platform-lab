"""Persistent financial controls for AI requests."""

import os
import fcntl
import tempfile

from pathlib import Path
from decimal import Decimal
from contextlib import contextmanager

INITIAL_BALANCE = Decimal("5.00")
MINIMUM_COST = Decimal("0.00107460")

BUDGET = Decimal("3.00")
RESERVATION = Decimal("0.001")

INPUT_RATE = Decimal("0.10")
OUTPUT_RATE = Decimal("0.50")

MAX_REQUESTS = 5

STATE_DIR = (
    Path.home()
    / ".local/state/devops-platform-lab"
)

LEDGER = STATE_DIR / "ai-budget.txt"


class BudgetError(RuntimeError):
    """Financial control rejected the operation."""


def estimate_cost(input_tokens, output_tokens):

    if (
        type(input_tokens) is not int
        or type(output_tokens) is not int
        or input_tokens < 0
        or output_tokens < 0
    ):
        raise ValueError("Invalid token usage")

    return (
        Decimal(input_tokens) * INPUT_RATE
        + Decimal(output_tokens) * OUTPUT_RATE
    ) / Decimal("1000000")


def check_budget(total, requests):

    if (
        not isinstance(total, Decimal)
        or not total.is_finite()
        or total < MINIMUM_COST
    ):
        raise ValueError("Invalid financial ledger")

    if (
        type(requests) is not int
        or not 1 <= requests <= MAX_REQUESTS
    ):
        raise ValueError("Invalid request limit")

    if total + RESERVATION * requests > BUDGET:
        raise BudgetError("BUDGET_EXCEEDED")


def read_total(ledger):

    if not ledger.is_file():
        raise BudgetError("Financial ledger unavailable")

    try:
        total = Decimal(
            ledger.read_text(
                encoding="utf-8"
            ).strip()
        )

    except Exception:
        raise BudgetError(
            "Invalid financial ledger"
        ) from None

    if (
        not total.is_finite()
        or total < MINIMUM_COST
    ):
        raise BudgetError(
            "Invalid financial ledger"
        )

    return total


def save_total(ledger, amount):

    temporary = None

    try:

        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=ledger.parent,
            prefix=".ai-budget-",
            delete=False
        ) as file:

            temporary = Path(file.name)

            file.write(format(amount, "f"))

            file.flush()
            os.fsync(file.fileno())

        temporary.chmod(0o600)

        os.replace(temporary, ledger)

    finally:

        if temporary is not None:
            temporary.unlink(missing_ok=True)


class BudgetSession:

    def __init__(
        self,
        ledger,
        total,
        max_requests
    ):

        self.ledger = ledger
        self.total = total
        self.initial_total = total

        self.max_requests = max_requests
        self.requests = 0

        self.pending = False
        self.active = True

    @property
    def execution_cost(self):
        return self.total - self.initial_total

    @property
    def remaining_balance(self):
        return INITIAL_BALANCE - self.total

    @property
    def remaining_budget(self):
        return BUDGET - self.total

    def reserve(self):

        if not self.active:
            raise BudgetError("Session closed")

        if self.pending:
            raise BudgetError(
                "Previous reservation unresolved"
            )

        if self.requests >= self.max_requests:
            raise BudgetError(
                "Request limit exceeded"
            )

        check_budget(self.total, 1)

        save_total(
            self.ledger,
            self.total + RESERVATION
        )

        self.requests += 1
        self.pending = True

    def settle(
        self,
        input_tokens,
        output_tokens
    ):

        if not self.active or not self.pending:
            raise BudgetError(
                "No active reservation"
            )

        cost = estimate_cost(
            input_tokens,
            output_tokens
        )

        updated = self.total + cost

        save_total(
            self.ledger,
            updated
        )

        self.total = updated
        self.pending = False

        if (
            cost > RESERVATION
            or self.total >= BUDGET
        ):

            self.active = False

            raise BudgetError(
                "Financial threshold exceeded"
            )

        return cost


@contextmanager
def budget_session(
    max_requests=1,
    ledger=LEDGER
):

    ledger = Path(ledger)

    if not ledger.is_file():
        raise BudgetError(
            "Financial ledger not found"
        )

    lock = ledger.with_suffix(".lock")

    with lock.open("a") as lock_file:

        fcntl.flock(
            lock_file,
            fcntl.LOCK_EX
        )

        total = read_total(ledger)

        check_budget(total, max_requests)

        session = BudgetSession(
            ledger,
            total,
            max_requests
        )

        try:
            yield session

        finally:
            session.active = False

            # Si existe una solicitud pendiente,
            # la reserva permanece en disco.
            fcntl.flock(
                lock_file,
                fcntl.LOCK_UN
            )
