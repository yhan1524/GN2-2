"""CLI 계층: 명령행 옵션을 해석하고, 서비스를 호출하고, 결과를 출력한다."""
import argparse
from datetime import date
from pathlib import Path
from typing import Callable, NoReturn, TypeVar

from . import formatter
from .decorators import handle_errors, timer
from .models import AppError, check_amount, check_date, check_day, check_type
from .service import BudgetService

T = TypeVar("T")


# ---------- 대화형 입력 도우미 ----------
def ask(label: str, check: Callable[[str], T]) -> T:
    """올바른 값이 입력될 때까지 다시 묻는다."""
    while True:
        try:
            return check(input(f"{label}: ").strip())
        except ValueError as e:
            print(f"  -> {e} 다시 입력하세요.")


# ---------- 명령별 처리 함수 ----------
def cmd_add(svc: BudgetService, args: argparse.Namespace) -> None:
    today = date.today().isoformat()
    print("새 거래를 입력하세요. (취소: Ctrl+C)")
    print("등록된 카테고리:", ", ".join(svc.categories.names()))
    tx = svc.add(
        date=ask(f"날짜 YYYY-MM-DD [엔터={today}]", lambda s: check_date(s or today)),
        type=ask("타입 (income/expense)", check_type),
        category=ask("카테고리", svc.check_category),
        amount=ask("금액 (양수)", check_amount),
        memo=input("메모 (선택): "),
        tags=input("태그 (선택, 쉼표로 구분): "),
    )
    print(f"[완료] 저장되었습니다. 거래 id = {tx.id}")


def cmd_list(svc: BudgetService, args: argparse.Namespace) -> None:
    formatter.print_transactions(svc.recent(args.limit))


def cmd_search(svc: BudgetService, args: argparse.Namespace) -> None:
    formatter.print_transactions(svc.search(
        start=args.start, end=args.end, category=args.category,
        type=args.type, q=args.q, tag=args.tag, limit=args.limit))


@timer
def cmd_summary(svc: BudgetService, args: argparse.Namespace) -> None:
    formatter.print_summary(svc.summary(args.month, args.top))


def cmd_budget_set(svc: BudgetService, args: argparse.Namespace) -> None:
    month, amount = svc.set_budget(args.month, args.amount)
    print(f"[완료] {month} 예산을 {formatter.won(amount)}(으)로 저장했습니다.")


def cmd_budget_show(svc: BudgetService, args: argparse.Namespace) -> None:
    budgets = svc.get_budgets(args.month)
    if not budgets:
        print("설정된 예산이 없습니다. (budget set -month YYYY-MM -amount 금액)")
    for month, amount in budgets.items():
        print(f"{month}  {formatter.won(amount)}")


def cmd_category_add(svc: BudgetService, args: argparse.Namespace) -> None:
    print(f"[완료] 카테고리 '{svc.add_category(args.name)}' 을(를) 추가했습니다.")


def cmd_category_list(svc: BudgetService, args: argparse.Namespace) -> None:
    for name in svc.categories.names():
        print(f"- {name}")


def cmd_category_remove(svc: BudgetService, args: argparse.Namespace) -> None:
    moved = svc.remove_category(args.name, args.replace)
    if moved:
        print(f"거래 {moved}건의 카테고리를 '{args.replace}'(으)로 변경했습니다.")
    print(f"[완료] 카테고리 '{args.name}' 을(를) 삭제했습니다.")


def cmd_update(svc: BudgetService, args: argparse.Namespace) -> None:
    fields = ("date", "type", "category", "amount", "memo", "tags")
    changes = {f: getattr(args, f) for f in fields if getattr(args, f) is not None}
    tx = svc.update(args.id, changes)
    print(f"[완료] id {tx.id} 거래를 수정했습니다.")
    formatter.print_transactions([tx])


def cmd_delete(svc: BudgetService, args: argparse.Namespace) -> None:
    svc.delete(args.id)
    print(f"[완료] id {args.id} 거래를 삭제했습니다.")


MAX_SHOWN_ERRORS = 20  # 오류가 많을 때 화면에 보여줄 최대 개수


@timer
def cmd_import(svc: BudgetService, args: argparse.Namespace) -> None:
    result = svc.import_csv(Path(args.src), args.skip_errors)
    for error in result.errors[:MAX_SHOWN_ERRORS]:
        print(f"  [잘못된 행] {error}")
    if len(result.errors) > MAX_SHOWN_ERRORS:
        print(f"  ... 외 {len(result.errors) - MAX_SHOWN_ERRORS}건")

    if result.aborted:
        raise AppError(
            f"잘못된 행이 {len(result.errors)}건 있어 전체 {result.total}행을 하나도 저장하지 않았습니다.",
            "위 행을 고친 뒤 다시 실행하세요. 올바른 행만 먼저 넣으려면 -skip-errors 를 붙이세요.")

    print(f"[완료] 전체 {result.total}행 중 {result.saved}건 저장, {len(result.errors)}건 건너뜀")
    if result.rejected_file:
        print(f"[안내] 건너뛴 행은 {result.rejected_file} 에 저장했습니다. "
              "고친 뒤 이 파일만 다시 import 하세요. (원본을 다시 넣으면 중복됩니다)")


@timer
def cmd_export(svc: BudgetService, args: argparse.Namespace) -> None:
    count = svc.export_csv(Path(args.out), args.month, args.start, args.end)
    print(f"[완료] {count}건을 {args.out} 에 저장했습니다.")


def cmd_backup(svc: BudgetService, args: argparse.Namespace) -> None:
    print(f"[완료] 백업 폴더: {svc.backup()}")


def cmd_recurring_add(svc: BudgetService, args: argparse.Namespace) -> None:
    print("반복 내역을 등록합니다. (취소: Ctrl+C)")
    print("등록된 카테고리:", ", ".join(svc.categories.names()))
    rule = svc.add_rule(
        day=ask("매월 며칠 (1~31, 31이면 짧은 달은 마지막 날)", check_day),
        type=ask("타입 (income/expense)", check_type),
        category=ask("카테고리", svc.check_category),
        amount=ask("금액 (양수)", check_amount),
        memo=input("메모 (선택, 예: 월급): "),
        tags=input("태그 (선택, 쉼표로 구분): "),
    )
    print(f"[완료] 반복 내역을 등록했습니다. 규칙 id = {rule.id} (매월 {rule.day}일)")
    print("[안내] 거래로 만들려면: recurring apply -month YYYY-MM")


def cmd_recurring_list(svc: BudgetService, args: argparse.Namespace) -> None:
    formatter.print_rules(svc.list_rules())


def cmd_recurring_remove(svc: BudgetService, args: argparse.Namespace) -> None:
    rule = svc.remove_rule(args.id)
    print(f"[완료] 반복 내역 {rule.id} ({rule.memo or rule.category}) 을(를) 삭제했습니다.")
    print("[안내] 이미 만들어진 거래는 그대로 남습니다.")


def cmd_recurring_apply(svc: BudgetService, args: argparse.Namespace) -> None:
    result = svc.apply_rules(args.month)
    for note in result.adjusted:
        print(f"  [날짜 조정] {note}")
    for note in result.skipped:
        print(f"  [건너뜀] {note}")
    if result.created:
        formatter.print_transactions(result.created)
    print(f"[완료] {result.month}: {len(result.created)}건 생성, {len(result.skipped)}건 건너뜀")


# ---------- 옵션 정의 ----------
class Parser(argparse.ArgumentParser):
    """옵션 오류도 '원인 + 힌트' 형식으로 출력한다 (종료 코드 2)."""

    def error(self, message: str) -> NoReturn:
        self.exit(2, f"[오류] {message}\n[힌트] {self.prog} -help 로 사용법을 확인하세요.\n")


def positive_int(text: str) -> int:
    if not text.isdigit() or int(text) <= 0:
        raise argparse.ArgumentTypeError(f"양의 정수여야 합니다: '{text}'")
    return int(text)


def new_command(sub, name: str, help: str, func: Callable | None = None) -> Parser:
    """하위 명령을 만들고 -help 옵션을 붙인다."""
    p = sub.add_parser(name, help=help, description=help, add_help=False, allow_abbrev=False)
    p.add_argument("-help", action="help", help="사용법 보기")
    if func:
        p.set_defaults(func=func)
    return p


def build_parser() -> Parser:
    parser = Parser(prog="python -m budget_app", description="파일 기반 가계부",
                    add_help=False, allow_abbrev=False)
    parser.add_argument("-help", action="help", help="사용법 보기")
    parser.add_argument("-data-dir", default="data", help="데이터 저장 폴더 (기본: ./data)")
    sub = parser.add_subparsers(dest="command", metavar="<command>")

    new_command(sub, "add", "거래 추가 (대화형 입력)", cmd_add)

    p = new_command(sub, "list", "거래 목록 (최신순)", cmd_list)
    p.add_argument("-limit", type=positive_int, default=10, help="출력 개수 (기본 10)")

    p = new_command(sub, "search", "조건으로 거래 검색 (최신순)", cmd_search)
    p.add_argument("-from", dest="start", metavar="YYYY-MM-DD", help="시작일")
    p.add_argument("-to", dest="end", metavar="YYYY-MM-DD", help="종료일")
    p.add_argument("-category", help="카테고리")
    p.add_argument("-type", choices=["income", "expense"], help="타입")
    p.add_argument("-q", help="메모 키워드")
    p.add_argument("-tag", help="태그")
    p.add_argument("-limit", type=positive_int, help="최대 출력 개수")

    p = new_command(sub, "summary", "월별 요약", cmd_summary)
    p.add_argument("-month", required=True, metavar="YYYY-MM", help="요약할 월")
    p.add_argument("-top", type=positive_int, default=3, help="지출 TOP N (기본 3)")

    budget = new_command(sub, "budget", "월 예산 설정/조회")
    budget_sub = budget.add_subparsers(dest="action", metavar="<set|show>", required=True)
    p = new_command(budget_sub, "set", "월 예산 설정", cmd_budget_set)
    p.add_argument("-month", required=True, metavar="YYYY-MM")
    p.add_argument("-amount", required=True, help="예산 금액")
    p = new_command(budget_sub, "show", "예산 조회", cmd_budget_show)
    p.add_argument("-month", metavar="YYYY-MM", help="생략하면 전체")

    category = new_command(sub, "category", "카테고리 관리")
    category_sub = category.add_subparsers(dest="action", metavar="<add|list|remove>", required=True)
    new_command(category_sub, "add", "카테고리 추가", cmd_category_add).add_argument("name")
    new_command(category_sub, "list", "카테고리 목록", cmd_category_list)
    p = new_command(category_sub, "remove", "카테고리 삭제", cmd_category_remove)
    p.add_argument("name")
    p.add_argument("-replace", help="사용 중인 거래를 옮길 대체 카테고리")

    p = new_command(sub, "update", "거래 수정 (옵션 방식)", cmd_update)
    p.add_argument("-id", type=int, required=True)
    p.add_argument("-date", metavar="YYYY-MM-DD")
    p.add_argument("-type", choices=["income", "expense"])
    p.add_argument("-category")
    p.add_argument("-amount")
    p.add_argument("-memo")
    p.add_argument("-tags", help="쉼표 구분 (기존 태그를 덮어씀)")

    p = new_command(sub, "delete", "거래 삭제", cmd_delete)
    p.add_argument("-id", type=int, required=True)

    p = new_command(sub, "import", "CSV 가져오기", cmd_import)
    p.add_argument("-from", dest="src", required=True, metavar="CSV", help="가져올 CSV 파일")
    p.add_argument("-skip-errors", action="store_true",
                   help="잘못된 행은 건너뛰고 올바른 행만 저장 (기본: 하나라도 잘못되면 전체 취소)")

    p = new_command(sub, "export", "CSV 내보내기", cmd_export)
    p.add_argument("-out", required=True, metavar="CSV", help="저장할 CSV 파일")
    p.add_argument("-month", metavar="YYYY-MM")
    p.add_argument("-from", dest="start", metavar="YYYY-MM-DD")
    p.add_argument("-to", dest="end", metavar="YYYY-MM-DD")

    new_command(sub, "backup", "데이터 백업 (보너스)", cmd_backup)

    recurring = new_command(sub, "recurring", "반복 내역 관리 (보너스)")
    rec_sub = recurring.add_subparsers(dest="action", metavar="<add|list|remove|apply>", required=True)
    new_command(rec_sub, "add", "반복 내역 등록 (대화형)", cmd_recurring_add)
    new_command(rec_sub, "list", "반복 내역 목록", cmd_recurring_list)
    p = new_command(rec_sub, "remove", "반복 내역 삭제", cmd_recurring_remove)
    p.add_argument("-id", type=int, required=True)
    p = new_command(rec_sub, "apply", "반복 내역을 그 달의 거래로 생성", cmd_recurring_apply)
    p.add_argument("-month", required=True, metavar="YYYY-MM", help="거래를 만들 월")
    return parser


@handle_errors
def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0

    svc = BudgetService(Path(args.data_dir))
    if svc.created_defaults:
        print("[안내] 카테고리가 없어 기본 카테고리를 만들었습니다:", ", ".join(svc.categories.names()))
    args.func(svc, args)
    return 0
