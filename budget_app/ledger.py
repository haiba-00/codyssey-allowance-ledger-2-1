from collections.abc import Iterable, Iterator
from contextlib import closing
import csv
from dataclasses import dataclass, replace
from decimal import Decimal
from heapq import merge
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime, timezone
import os
import tempfile
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile

from .decorators import timed, validate_params
from .errors import LedgerError
from .model import Entry, category_name, day, kind, money, month, tags
from .storage import LedgerFiles, atomic_file, read_rows, write_rows

CSV_COLUMNS = ("date", "type", "category", "amount", "memo", "tags")
REQUIRED = frozenset(CSV_COLUMNS[:4])


def ordered(items: Iterable[Entry], root: Path) -> Iterator[Entry]:
    """가져오기 크기에 관계없이 제한된 크기의 정렬 파일을 병합한다."""
    with TemporaryDirectory(prefix=".sort-", dir=root) as temp:
        folder = Path(temp)
        paths: list[Path] = []
        buffer: list[Entry] = []
        serial = 0

        def write_run(records: Iterable[Entry]) -> Path:
            nonlocal serial
            path = folder / (str(serial) + ".jsonl")
            serial += 1
            write_rows(path, (entry.record() for entry in records))
            return path

        def read_run(path: Path) -> Iterator[Entry]:
            for record in read_rows(path):
                yield Entry.restore(record)

        for item in items:
            buffer.append(item)
            if len(buffer) == 2048:
                paths.append(write_run(sorted(buffer, key=lambda e: e.order)))
                buffer.clear()
        if buffer:
            paths.append(write_run(sorted(buffer, key=lambda e: e.order)))
        while len(paths) > 16:
            paths = [write_run(merge(*(read_run(p) for p in paths[i:i + 16]), key=lambda e: e.order))
                     for i in range(0, len(paths), 16)]
        yield from merge(*(read_run(path) for path in paths), key=lambda e: e.order)


@dataclass(frozen=True)
class Selection:
    start: str | None = None
    end: str | None = None
    category: str | None = None
    type: str | None = None
    query: str | None = None
    tag: str | None = None

    def __post_init__(self) -> None:
        if self.start is not None:
            day(self.start)
        if self.end is not None:
            day(self.end)
        if self.start and self.end and self.start > self.end:
            raise LedgerError("시작일이 종료일보다 늦습니다.", "기간을 확인하세요.")
        if self.type is not None:
            kind(self.type)

    def accepts(self, entry: Entry) -> bool:
        return ((not self.start or entry.date >= self.start)
                and (not self.end or entry.date <= self.end)
                and (self.category is None or self.category == entry.category)
                and (self.type is None or self.type == entry.type)
                and (not self.query or self.query.casefold() in entry.memo.casefold())
                and (not self.tag or self.tag.casefold() in {t.casefold() for t in entry.tags}))


@dataclass(frozen=True)
class MonthlyReport:
    month: str
    count: int
    income: int
    expense: int
    budget: int | None
    ranking: tuple[tuple[str, int], ...]

    @property
    def balance(self) -> int:
        return self.income - self.expense

    @property
    def usage(self) -> Decimal | None:
        return Decimal(self.expense) * 100 / Decimal(self.budget) if self.budget else None


class Ledger:
    def __init__(self, root: Path) -> None:
        self.files = LedgerFiles(root)
        self.files.initialize()

    def categories(self) -> set[str]:
        result = set()
        for row in read_rows(self.files.categories):
            if not isinstance(row.get("name"), str):
                raise LedgerError("카테고리 파일이 잘못되었습니다.", "백업을 확인하세요.")
            result.add(category_name(row["name"]))
        return result

    def require_category(self, name: str, available: set[str]) -> str:
        name = category_name(name)
        if name not in available:
            raise LedgerError(f"등록되지 않은 카테고리입니다. {name}", "category list 또는 category add를 사용하세요.")
        return name

    @validate_params(name=category_name)
    def change_category(self, name: str, *, remove: bool = False) -> None:
        with self.files.exclusive():
            names = self.categories()
            if remove:
                self.require_category(name, names)
                if any(entry.category == name for entry in self.files.rows()):
                    raise LedgerError("거래에서 사용 중인 카테고리입니다.", "거래의 카테고리를 먼저 수정하세요.")
                names.remove(name)
            else:
                if name in names:
                    raise LedgerError("이미 등록된 카테고리입니다.", "다른 이름을 입력하세요.")
                names.add(name)
            write_rows(self.files.categories, ({"name": value} for value in sorted(names)))

    @validate_params(date=day, type=kind, amount=money)
    def add(self, *, date: str, type: str, category: str, amount: str | int,
            memo: str = "", tag_text: str = "") -> Entry:
        with self.files.exclusive():
            name = self.require_category(category, self.categories())
            entry = Entry(day(date), kind(type), name, money(amount), memo, tags(tag_text))
            self.files.save_entries(merge(self.files.rows(), (entry,), key=lambda e: e.order))
        return entry

    def search(self, selection: Selection, limit: str | int | None = None) -> Iterator[Entry]:
        if limit is not None:
            limit = money(limit)
        count = 0
        with closing(self.files.rows(newest=True)) as entries:
            for entry in entries:
                if selection.start and entry.date < selection.start:
                    break
                if selection.accepts(entry):
                    yield entry
                    count += 1
                    if limit is not None and count >= limit:
                        break

    def find(self, identifier: str) -> Entry:
        with closing(self.files.rows()) as entries:
            for entry in entries:
                if entry.id == identifier:
                    return entry
        raise LedgerError(f"거래를 찾을 수 없습니다. {identifier}", "list에서 거래 ID를 확인하세요.")

    def update(self, identifier: str, changes: dict[str, str]) -> Entry:
        if not changes:
            raise LedgerError("수정할 필드가 없습니다.", "update -help에서 옵션을 확인하세요.")
        with self.files.exclusive():
            original = self.find(identifier)
            fields: dict = {}
            for key, value in changes.items():
                if key == "date":
                    fields[key] = day(value)
                elif key == "type":
                    fields[key] = kind(value)
                elif key == "category":
                    fields[key] = self.require_category(value, self.categories())
                elif key == "amount":
                    fields[key] = money(value)
                elif key == "tags":
                    fields[key] = tags(value)
                elif key == "memo":
                    fields[key] = value
                else:
                    raise LedgerError("지원하지 않는 수정 필드입니다.", "update -help를 확인하세요.")
            updated = replace(original, **fields)
            remaining = (e for e in self.files.rows() if e.id != identifier)
            self.files.save_entries(merge(remaining, (updated,), key=lambda e: e.order))
        return updated

    def delete(self, identifier: str) -> None:
        with self.files.exclusive():
            self.find(identifier)
            self.files.save_entries(e for e in self.files.rows() if e.id != identifier)

    def budgets(self) -> dict[str, int]:
        result = {}
        for row in read_rows(self.files.budgets):
            try:
                result[month(row["month"])] = money(row["amount"])
            except KeyError:
                raise LedgerError("예산 파일이 잘못되었습니다.", "백업을 확인하세요.") from None
        return result

    @validate_params(period=month, amount=money)
    def set_budget(self, period: str, amount: str | int) -> int:
        value = money(amount)
        with self.files.exclusive():
            budgets = self.budgets()
            budgets[period] = value
            write_rows(self.files.budgets, ({"month": k, "amount": v} for k, v in sorted(budgets.items())))
        return value

    @timed
    @validate_params(period=month, top=money)
    def summary(self, period: str, top: str | int) -> MonthlyReport:
        top = money(top)
        count = income = expense = 0
        amounts: dict[str, int] = {}
        with closing(self.files.rows(newest=True)) as entries:
            for entry in entries:
                entry_month = entry.date[:7]
                if entry_month < period:
                    break
                if entry_month > period:
                    continue
                count += 1
                if entry.type == "income":
                    income += entry.amount
                else:
                    expense += entry.amount
                    amounts[entry.category] = amounts.get(entry.category, 0) + entry.amount
        ranking = tuple(sorted(amounts.items(), key=lambda pair: (-pair[1], pair[0]))[:top])
        return MonthlyReport(period, count, income, expense, self.budgets().get(period), ranking)

    @timed
    def import_csv(self, source: Path) -> int:
        count = 0
        with self.files.exclusive():
            available = self.categories()

            def entries() -> Iterator[Entry]:
                nonlocal count
                with source.open(encoding="utf-8-sig", newline="") as stream:
                    reader = csv.DictReader(stream, strict=True)
                    header = reader.fieldnames or []
                    if len(header) != len(set(header)) or not REQUIRED.issubset(header) or set(header) - set(CSV_COLUMNS):
                        raise LedgerError("CSV 헤더가 올바르지 않습니다.", "date,type,category,amount 필드를 포함하세요.")
                    for row in reader:
                        try:
                            if None in row or any(row.get(key) is None for key in REQUIRED):
                                raise LedgerError("열 개수가 올바르지 않습니다.", "CSV 행의 열 개수를 확인하세요.")
                            entry = Entry(day(row["date"]), kind(row["type"]),
                                          self.require_category(row["category"], available), money(row["amount"]),
                                          row.get("memo") or "", tags(row.get("tags") or ""))
                        except LedgerError as error:
                            raise LedgerError(f"CSV {reader.line_num}행에서 실패했습니다. {error}", error.hint) from None
                        count += 1
                        yield entry

            with closing(ordered(entries(), self.files.root)) as sorted_entries:
                self.files.save_entries(merge(self.files.rows(), sorted_entries, key=lambda e: e.order))
        return count

    @timed
    def export_csv(self, destination: Path, selection: Selection) -> int:
        if not selection.start or not selection.end:
            raise LedgerError("내보낼 기간이 필요합니다.", "month 또는 시작일과 종료일을 지정하세요.")
        target = destination.expanduser().resolve()
        if target in {self.files.entries, self.files.categories, self.files.budgets, self.files.lock}:
            raise LedgerError("저장 파일에 내보낼 수 없습니다.", "다른 CSV 경로를 지정하세요.")
        count = 0
        with self.files.exclusive(), atomic_file(target, newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=CSV_COLUMNS)
            writer.writeheader()
            for entry in self.search(selection):
                writer.writerow({"date": entry.date, "type": entry.type, "category": entry.category,
                                 "amount": entry.amount, "memo": entry.memo, "tags": ",".join(entry.tags)})
                count += 1
        return count

    def backup(self) -> Path:
        folder = self.files.root / "backups"
        folder.mkdir(exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        target = folder / ("ledger-" + stamp + "-" + uuid4().hex[:8] + ".zip")
        temporary = None
        with self.files.exclusive():
            try:
                with tempfile.NamedTemporaryFile(dir=folder, suffix=".tmp", delete=False) as stream:
                    temporary = Path(stream.name)
                with ZipFile(temporary, "w", compression=ZIP_DEFLATED) as archive:
                    for path in (self.files.entries, self.files.categories, self.files.budgets):
                        archive.write(path, path.name)
                with temporary.open("rb+") as stream:
                    os.fsync(stream.fileno())
                os.replace(temporary, target)
            finally:
                if temporary is not None:
                    temporary.unlink(missing_ok=True)
        return target
