"""타입힌트와 입력 정규화 예제."""
from budget_app.model import Entry, money


def expense_amount(entry: Entry) -> int:
    return entry.amount if entry.type == "expense" else 0


def main() -> None:
    entry = Entry(date="2024-01-15", type="expense", category="food", amount=money("15000"))
    print(expense_amount(entry))


if __name__ == "__main__":
    main()
