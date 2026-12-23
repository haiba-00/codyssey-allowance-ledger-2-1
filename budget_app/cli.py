import argparse
from calendar import monthrange
import logging
from pathlib import Path

from .decorators import cli_errors
from .errors import LedgerError
from .ledger import Ledger, MonthlyReport, Selection
from .model import Entry, month


class Parser(argparse.ArgumentParser):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, add_help=False, allow_abbrev=False, **kwargs)
        self.add_argument("-help", "--help", "-h", action="help", help="사용 방법 표시")

    def error(self, message: str) -> None:
        raise LedgerError(message, self.prog + " -help를 확인하세요.")


def option(parser: Parser, name: str, **kwargs) -> None:
    parser.add_argument("-" + name, "--" + name, **kwargs)


def common(parser: Parser, *, root: bool = False) -> None:
    option(parser, "data-dir", type=Path, default=Path("data") if root else argparse.SUPPRESS,
           help="저장 폴더, 기본값 data")
    option(parser, "verbose", action="store_true", default=False if root else argparse.SUPPRESS,
           help="실행 시간 로그 표시")


def dates(parser: Parser) -> None:
    option(parser, "from", dest="start", help="시작일 YYYY-MM-DD")
    option(parser, "to", dest="end", help="종료일 YYYY-MM-DD")


def parser() -> Parser:
    root = Parser(prog="python -m budget_app", description="파일 기반 용돈 기입장")
    common(root, root=True)
    commands = root.add_subparsers(dest="command", required=True, parser_class=Parser)

    def command(name: str, help_text: str) -> Parser:
        child = commands.add_parser(name, help=help_text)
        common(child)
        return child

    command("add", "대화형 거래 추가")
    listing = command("list", "최신 거래 목록")
    option(listing, "limit", default="20", help="최대 건수, 기본값 20")
    search = command("search", "조건에 맞는 거래 검색")
    dates(search)
    for name in ("category", "type", "q", "tag", "limit"):
        option(search, name)
    summary = command("summary", "월별 수입과 지출 요약")
    option(summary, "month", required=True)
    option(summary, "top", default="3")
    update = command("update", "옵션으로 거래 수정")
    option(update, "id", required=True)
    for name in ("date", "type", "category", "amount", "memo", "tags"):
        option(update, name)
    delete = command("delete", "거래 삭제")
    option(delete, "id", required=True)
    importing = command("import", "CSV 거래 가져오기")
    option(importing, "from", dest="source", required=True, type=Path)
    exporting = command("export", "기간별 거래 CSV 내보내기")
    option(exporting, "out", required=True, type=Path)
    option(exporting, "month")
    dates(exporting)
    for name, actions in (("category", ("add", "list", "remove")), ("budget", ("set", "get"))):
        group = command(name, name + " 관리")
        sub = group.add_subparsers(dest="action", required=True, parser_class=Parser)
        for action in actions:
            child = sub.add_parser(action)
            common(child)
            if name == "category" and action != "list":
                option(child, "name", help="생략하면 대화형 입력")
            if name == "budget":
                option(child, "month", required=True)
                if action == "set":
                    option(child, "amount", required=True)
    command("backup", "현재 저장 파일을 ZIP으로 백업")
    return root


def display(entry: Entry) -> None:
    print(f"{entry.id} | {entry.date} | {entry.type:<7} | {entry.category} | "
          f"{entry.amount}원 | {entry.memo} | {','.join(entry.tags)}")


def report(result: MonthlyReport) -> None:
    if not result.count:
        print("[데이터 없음] 해당 월의 거래가 없습니다.")
    print(f"총 수입: {result.income}원\n총 지출: {result.expense}원\n잔액: {result.balance}원")
    if result.budget is not None:
        print(f"예산: {result.budget}원 (사용률 {result.usage:.1f}%)")
        print(f"남은 예산: {result.budget - result.expense}원")
        if result.expense > result.budget:
            print(f"[경고] 예산을 {result.expense - result.budget}원 초과했습니다.")
    for rank, (name, amount) in enumerate(result.ranking, 1):
        print(f"{rank}. {name} {amount}원")


def export_selection(args: argparse.Namespace) -> Selection:
    if args.month:
        if args.start or args.end:
            raise LedgerError("기간 지정 방식이 겹칩니다.", "month 또는 from/to 중 하나를 사용하세요.")
        period = month(args.month)
        year, number = map(int, period.split("-"))
        return Selection(period + "-01", f"{period}-{monthrange(year, number)[1]:02d}")
    if not args.start or not args.end:
        raise LedgerError("내보낼 기간이 필요합니다.", "month 또는 from과 to를 지정하세요.")
    return Selection(args.start, args.end)


@cli_errors
def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.verbose:
        logging.basicConfig(level=logging.DEBUG, format="[로그] %(message)s")
    ledger = Ledger(args.data_dir)
    if args.command == "add":
        date = input("날짜(YYYY-MM-DD): ").strip()
        type = input("타입(income/expense): ").strip()
        category = input("카테고리: ").strip()
        amount = input("금액(양수): ").strip()
        memo = input("메모(선택): ")
        tag_text = input("태그(쉼표로 구분, 없으면 엔터): ")
        entry = ledger.add(date=date, type=type, category=category, amount=amount, memo=memo, tag_text=tag_text)
        print(f"[저장 완료] id={entry.id}")
    elif args.command in ("list", "search"):
        if args.command == "list":
            selection = Selection()
        else:
            selection = Selection(args.start, args.end, args.category, args.type, args.q, args.tag)
        count = 0
        for entry in ledger.search(selection, args.limit):
            display(entry)
            count += 1
        if not count:
            print("[데이터 없음] 조건에 맞는 거래가 없습니다.")
    elif args.command == "update":
        changes = {name: getattr(args, name) for name in ("date", "type", "category", "amount", "memo", "tags")
                   if getattr(args, name) is not None}
        entry = ledger.update(args.id, changes)
        print(f"[수정 완료] id={entry.id}")
    elif args.command == "delete":
        ledger.delete(args.id)
        print(f"[삭제 완료] id={args.id}")
    elif args.command == "summary":
        report(ledger.summary(args.month, args.top))
    elif args.command == "category":
        if args.action == "list":
            for name in sorted(ledger.categories()):
                print("- " + name)
        else:
            name = args.name if args.name is not None else input("카테고리명: ").strip()
            ledger.change_category(name, remove=args.action == "remove")
            print(f"[{'삭제' if args.action == 'remove' else '저장'} 완료] category={name}")
    elif args.command == "budget":
        if args.action == "set":
            value = ledger.set_budget(args.month, args.amount)
            print(f"[저장 완료] {args.month} 예산 {value}원")
        else:
            period = month(args.month)
            value = ledger.budgets().get(period)
            print(f"{period} 예산 {value}원" if value is not None else "[데이터 없음] 설정된 예산이 없습니다.")
    elif args.command == "import":
        print(f"[가져오기 완료] {ledger.import_csv(args.source)}건")
    elif args.command == "export":
        count = ledger.export_csv(args.out, export_selection(args))
        print(f"[내보내기 완료] {count}건")
    elif args.command == "backup":
        print(f"[백업 완료] {ledger.backup()}")
    return 0
