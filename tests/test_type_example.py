from typing import get_type_hints
import unittest

from budget_app.errors import LedgerError
from budget_app.model import Entry, money
from scripts.type_example import expense_amount


class TypeExampleTests(unittest.TestCase):
    def test_example_contract_and_normalization(self):
        self.assertEqual(get_type_hints(expense_amount), {"entry": Entry, "return": int})
        expense = Entry("2024-01-15", "expense", "food", money("15000"))
        income = Entry("2024-01-15", "income", "salary", money("30000"))
        self.assertEqual(expense_amount(expense), 15000)
        self.assertEqual(expense_amount(income), 0)
        with self.assertRaises(LedgerError):
            Entry("2024-01-15", "expense", "food", "15000")
