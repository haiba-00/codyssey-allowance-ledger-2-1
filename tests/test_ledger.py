import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from budget_app.errors import LedgerError
from budget_app.ledger import Ledger, Selection
from budget_app.model import Entry, day, money, month
from budget_app.storage import reverse_lines


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "data"
        self.ledger = Ledger(self.root)

    def add(self, date="2024-01-15", type="expense", category="food", amount=15000, memo="점심", tag_text="meal"):
        return self.ledger.add(date=date, type=type, category=category, amount=amount, memo=memo, tag_text=tag_text)

    def test_initialize_persist_and_sort(self):
        self.assertTrue(all((self.root / name).exists() for name in
                            ("transactions.jsonl", "categories.jsonl", "budgets.jsonl")))
        newest = self.add("2024-02-01")
        oldest = self.add("2023-12-01")
        middle = self.add("2024-01-01")
        reopened = Ledger(self.root)
        self.assertEqual([e.id for e in reopened.search(Selection())], [newest.id, middle.id, oldest.id])
        self.assertEqual([e.id for e in reopened.search(Selection(), 1)], [newest.id])

    def test_update_delete_and_missing(self):
        first = self.add()
        second = self.add("2024-02-01")
        changed = self.ledger.update(first.id, {"date": "2024-03-01", "amount": "7", "memo": ""})
        self.assertEqual(changed.amount, 7)
        self.assertEqual(next(self.ledger.search(Selection())).id, first.id)
        self.ledger.delete(first.id)
        self.assertEqual([e.id for e in self.ledger.search(Selection())], [second.id])
        for operation in (lambda: self.ledger.delete(first.id),
                          lambda: self.ledger.update(first.id, {"memo": "x"})):
            with self.assertRaises(LedgerError):
                operation()

    def test_search_and_summary(self):
        self.add()
        self.add("2024-01-16", "income", "salary", 100000, "월급", "work")
        self.add("2024-01-20", "expense", "transport", 20000, "버스", "travel")
        self.add("2024-02-01")
        found = list(self.ledger.search(Selection("2024-01-01", "2024-01-31", "food", "expense", "점심", "MEAL")))
        self.assertEqual(len(found), 1)
        self.ledger.set_budget("2024-01", 30000)
        report = Ledger(self.root).summary("2024-01", 1)
        self.assertEqual((report.count, report.income, report.expense, report.balance), (3, 100000, 35000, 65000))
        self.assertEqual(report.ranking, (("transport", 20000),))
        self.assertGreater(report.usage, 100)
        self.assertEqual(self.ledger.summary("2023-01", 3).count, 0)

    def test_categories_and_validation(self):
        self.ledger.change_category("coffee")
        entry = self.add(category="coffee")
        with self.assertRaises(LedgerError):
            self.ledger.change_category("coffee", remove=True)
        self.ledger.delete(entry.id)
        self.ledger.change_category("coffee", remove=True)
        for action in (lambda: self.add(category="missing"), lambda: self.add(amount=0),
                       lambda: self.add(type="bad"), lambda: day("2024-02-30"),
                       lambda: month("2024-13"), lambda: money(True),
                       lambda: Selection("2024-02-01", "2024-01-01")):
            with self.assertRaises(LedgerError):
                action()

    def test_csv_roundtrip_and_atomic_failure(self):
        self.add(memo='쉼표, 그리고 "인용"\n다음 줄')
        out = Path(self.temp.name) / "out.csv"
        self.assertEqual(self.ledger.export_csv(out, Selection("2024-01-01", "2024-01-31")), 1)
        with out.open(encoding="utf-8", newline="") as stream:
            self.assertEqual(next(csv.DictReader(stream))["memo"], '쉼표, 그리고 "인용"\n다음 줄')
        other = Ledger(Path(self.temp.name) / "other")
        self.assertEqual(other.import_csv(out), 1)
        before = other.files.entries.read_bytes()
        bad = Path(self.temp.name) / "bad.csv"
        bad.write_text("date,type,category,amount,memo,tags\n2024-01-01,expense,food,1,,\n2024-02-30,expense,food,2,,\n", encoding="utf-8")
        with self.assertRaisesRegex(LedgerError, "3행"):
            other.import_csv(bad)
        self.assertEqual(other.files.entries.read_bytes(), before)
        with self.assertRaises(LedgerError):
            self.ledger.export_csv(self.ledger.files.entries, Selection("2024-01-01", "2024-01-31"))

    def test_reverse_block_boundaries(self):
        path = Path(self.temp.name) / "lines"
        path.write_bytes("첫째\r\n둘째 긴 줄\n셋째".encode())
        for block in (1, 2, 7, 65536):
            self.assertEqual([line.decode() for line in reverse_lines(path, block)], ["셋째", "둘째 긴 줄", "첫째"])

    def test_large_import_merges_runs_in_date_order(self):
        source = Path(self.temp.name) / "many.csv"
        with source.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["date", "type", "category", "amount", "memo", "tags"])
            for i in range(4200):
                writer.writerow([f"2024-01-{i % 28 + 1:02d}", "expense", "food", i + 1, str(i), ""])
        self.assertEqual(self.ledger.import_csv(source), 4200)
        entries = list(self.ledger.search(Selection()))
        self.assertEqual(len(entries), 4200)
        self.assertEqual([e.order for e in entries], sorted((e.order for e in entries), reverse=True))

    def test_backup_and_lock(self):
        self.add()
        backup = self.ledger.backup()
        with ZipFile(backup) as archive:
            self.assertEqual(set(archive.namelist()), {"transactions.jsonl", "categories.jsonl", "budgets.jsonl"})
        with self.ledger.files.exclusive():
            with self.assertRaises(LedgerError):
                self.ledger.set_budget("2024-01", 100)
        self.assertFalse(self.ledger.files.lock.exists())

    def test_corrupt_file_is_reported(self):
        self.ledger.files.entries.write_text("{broken}\n", encoding="utf-8")
        with self.assertRaises(LedgerError):
            list(self.ledger.search(Selection()))


if __name__ == "__main__":
    unittest.main()
