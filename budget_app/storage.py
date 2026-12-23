from collections.abc import Iterable, Iterator
from contextlib import contextmanager
import json
import os
from pathlib import Path
import tempfile
from typing import TextIO

from .errors import LedgerError
from .model import Entry

DEFAULT_CATEGORIES = ("food", "transport", "rent", "salary", "other")


@contextmanager
def atomic_file(path: Path, *, newline: str | None = None) -> Iterator[TextIO]:
    """같은 디렉터리에 완성한 파일만 원본과 교체한다."""
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline=newline,
                                         dir=path.parent, prefix="." + path.name + ".",
                                         suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
            yield stream
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def decode(line: str | bytes, path: Path) -> dict:
    try:
        value = json.loads(line)
        if not isinstance(value, dict):
            raise ValueError
        return value
    except (ValueError, UnicodeError):
        raise LedgerError(f"{path.name}의 JSONL 형식이 잘못되었습니다.",
                          "원본을 보존하고 백업 파일을 확인하세요.") from None


def read_rows(path: Path) -> Iterator[dict]:
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                yield decode(line, path)


def write_rows(path: Path, rows: Iterable[dict]) -> None:
    with atomic_file(path, newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")


def reverse_lines(path: Path, block: int = 65536) -> Iterator[bytes]:
    """끝에서 블록을 읽고 블록 경계에 걸친 줄을 이어 붙인다."""
    if block < 1:
        raise ValueError("block must be positive")
    with path.open("rb") as stream:
        position = stream.seek(0, os.SEEK_END)
        remainder = b""
        while position:
            size = min(position, block)
            position -= size
            stream.seek(position)
            lines = (stream.read(size) + remainder).split(b"\n")
            remainder = lines[0]
            for line in reversed(lines[1:]):
                if line.strip():
                    yield line.rstrip(b"\r")
        if remainder.strip():
            yield remainder.rstrip(b"\r")


class LedgerFiles:
    def __init__(self, root: Path) -> None:
        self.root = root.expanduser().resolve()
        self.entries = self.root / "transactions.jsonl"
        self.categories = self.root / "categories.jsonl"
        self.budgets = self.root / "budgets.jsonl"
        self.lock = self.root / ".write.lock"

    @contextmanager
    def exclusive(self) -> Iterator[None]:
        self.root.mkdir(parents=True, exist_ok=True)
        try:
            fd = os.open(self.lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            raise LedgerError("다른 쓰기 작업이 진행 중입니다.",
                              "잠시 후 다시 시도하세요. 중단된 작업이 없다면 .write.lock을 확인하세요.") from None
        try:
            os.close(fd)
            yield
        finally:
            self.lock.unlink(missing_ok=True)

    def initialize(self) -> None:
        if all(p.exists() for p in (self.entries, self.categories, self.budgets)):
            return
        with self.exclusive():
            if not self.entries.exists():
                write_rows(self.entries, ())
            if not self.categories.exists():
                write_rows(self.categories, ({"name": name} for name in DEFAULT_CATEGORIES))
            if not self.budgets.exists():
                write_rows(self.budgets, ())

    def rows(self, *, newest: bool = False) -> Iterator[Entry]:
        source = (decode(line, self.entries) for line in reverse_lines(self.entries)) if newest else read_rows(self.entries)
        previous = None
        for record in source:
            item = Entry.restore(record)
            if previous is not None and (item.order >= previous if newest else item.order <= previous):
                raise LedgerError("거래 파일 정렬이 올바르지 않습니다.", "백업 파일을 확인하세요.")
            previous = item.order
            yield item

    def save_entries(self, items: Iterable[Entry]) -> None:
        write_rows(self.entries, (item.record() for item in items))
