from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from budget_app.decorators import validate_params
from budget_app.errors import LedgerError
from budget_app.ledger import Ledger
from budget_app.model import money, month


class ValidationDecoratorTests(unittest.TestCase):
    def test_normalizes_positional_keyword_and_default_arguments(self):
        @validate_params(period=month, amount=money)
        def operation(period: str, amount: str | int = "12") -> tuple[str, int]:
            return period, amount

        self.assertEqual(operation("2024-01"), ("2024-01", 12))
        self.assertEqual(operation(amount="42", period="2024-02"), ("2024-02", 42))
        self.assertEqual(operation.__name__, "operation")

    def test_invalid_value_never_calls_wrapped_function(self):
        calls = []

        @validate_params(amount=money)
        def operation(amount: str | int) -> None:
            calls.append(amount)

        with self.assertRaises(LedgerError):
            operation("0")
        self.assertEqual(calls, [])

    def test_unknown_parameter_is_reported_at_definition(self):
        with self.assertRaises(ValueError):
            @validate_params(missing=money)
            def operation(amount: int) -> int:
                return amount

    def test_invalid_budget_is_rejected_before_write_lock(self):
        with TemporaryDirectory() as folder:
            ledger = Ledger(Path(folder))
            before = ledger.files.budgets.read_bytes()
            with patch.object(ledger.files, "exclusive", side_effect=AssertionError("unexpected write")):
                with self.assertRaises(LedgerError):
                    ledger.set_budget("2024-13", 100)
                with self.assertRaises(LedgerError):
                    ledger.set_budget("2024-01", 0)
            self.assertEqual(ledger.files.budgets.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
