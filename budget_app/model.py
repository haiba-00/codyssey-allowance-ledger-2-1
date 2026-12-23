from dataclasses import asdict, dataclass, field
from datetime import date as CalendarDate
import re
from time import time_ns
from typing import Any, Literal
from uuid import uuid4

from .errors import LedgerError

Kind = Literal["income", "expense"]


def day(value: str) -> str:
    try:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise ValueError
        CalendarDate.fromisoformat(value)
    except (TypeError, ValueError):
        raise LedgerError("날짜가 올바르지 않습니다.", "YYYY-MM-DD 형식으로 입력하세요.") from None
    return value


def month(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}", value):
        raise LedgerError("월이 올바르지 않습니다.", "YYYY-MM 형식으로 입력하세요.")
    day(value + "-01")
    return value


def money(value: str | int) -> int:
    if isinstance(value, bool) or not re.fullmatch(r"[0-9]+", str(value)):
        raise LedgerError("금액은 양수 정수여야 합니다.", "예를 들어 15000을 입력하세요.")
    try:
        result = int(value)
    except ValueError:
        raise LedgerError("금액을 읽을 수 없습니다.", "금액을 확인하세요.") from None
    if result <= 0:
        raise LedgerError("금액은 0보다 커야 합니다.", "양수 정수를 입력하세요.")
    return result


def kind(value: str) -> Kind:
    if value == "income":
        return "income"
    if value == "expense":
        return "expense"
    raise LedgerError("거래 타입이 올바르지 않습니다.", "income 또는 expense를 입력하세요.")


def category_name(value: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > 40 or any(
        ch == "," or ord(ch) < 32 for ch in value
    ):
        raise LedgerError("카테고리 이름이 올바르지 않습니다.", "쉼표와 줄바꿈 없이 1~40자로 입력하세요.")
    return value.strip()


def tags(value: str) -> tuple[str, ...]:
    return tuple(dict.fromkeys(part.strip() for part in value.split(",") if part.strip()))


@dataclass(frozen=True)
class Entry:
    date: str
    type: Kind
    category: str
    amount: int
    memo: str = ""
    tags: tuple[str, ...] = ()
    id: str = field(default_factory=lambda: "TX-" + uuid4().hex.upper())
    created_ns: int = field(default_factory=time_ns)

    def __post_init__(self) -> None:
        day(self.date)
        kind(self.type)
        if type(self.amount) is not int or money(self.amount) != self.amount:
            raise LedgerError("저장 금액 형식이 잘못되었습니다.", "양수 정수를 사용하세요.")
        if category_name(self.category) != self.category or not isinstance(self.memo, str):
            raise LedgerError("거래 필드가 잘못되었습니다.", "카테고리와 메모를 확인하세요.")
        if not isinstance(self.tags, tuple) or any(not isinstance(t, str) or not t for t in self.tags):
            raise LedgerError("태그 형식이 잘못되었습니다.", "문자열 태그 목록을 사용하세요.")
        if not isinstance(self.id, str) or not re.fullmatch(r"TX-[0-9A-F]{32}", self.id):
            raise LedgerError("거래 ID 형식이 잘못되었습니다.", "저장 파일을 확인하세요.")
        if type(self.created_ns) is not int or self.created_ns <= 0:
            raise LedgerError("거래 생성 시각이 잘못되었습니다.", "백업 파일을 확인하세요.")

    @property
    def order(self) -> tuple[str, int, str]:
        return self.date, self.created_ns, self.id

    def record(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def restore(cls, value: dict[str, Any]) -> "Entry":
        try:
            data = dict(value)
            if not isinstance(data.get("tags"), list):
                raise TypeError
            data["tags"] = tuple(data["tags"])
            return cls(**data)
        except (KeyError, TypeError, ValueError):
            raise LedgerError("거래 저장 형식이 잘못되었습니다.", "백업 파일을 확인하세요.") from None
