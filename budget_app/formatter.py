"""출력 포맷 담당: 외부 라이브러리 없이 표 형태로 정렬한다."""
import unicodedata

from .models import MonthSummary, RecurringRule, Transaction

# (제목, 폭, 오른쪽정렬 여부)
COLUMNS = [("ID", 4, True), ("날짜", 10, False), ("타입", 7, False),
           ("카테고리", 10, False), ("금액", 12, True), ("메모 [태그]", 0, False)]


def text_width(text: str) -> int:
    """한글처럼 넓은 글자는 화면에서 2칸을 차지하므로 2로 센다."""
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)


def pad(text: str, width: int, right: bool = False) -> str:
    space = " " * max(width - text_width(text), 0)
    return space + text if right else text + space


def won(amount: int) -> str:
    return f"{amount:,}원"


def make_row(values: list[str]) -> str:
    return "  ".join(pad(v, w, r) for v, (_, w, r) in zip(values, COLUMNS))


def print_transactions(txs: list[Transaction]) -> None:
    if not txs:
        print("조회된 거래가 없습니다.")
        return
    header = make_row([title for title, _, _ in COLUMNS])
    print(header)
    print("-" * (text_width(header) + 10))
    for tx in txs:
        tags = f" [{', '.join(tx.tags)}]" if tx.tags else ""
        print(make_row([str(tx.id), tx.date, tx.type, tx.category, won(tx.amount), tx.memo + tags]))
    print(f"총 {len(txs)}건")


def print_summary(s: MonthSummary) -> None:
    print(f"===== {s.month} 요약 =====")
    if s.count == 0:
        print("데이터 없음")
        return
    print(f"총 수입 : {won(s.income):>15}")
    print(f"총 지출 : {won(s.expense):>15}")
    print(f"잔액    : {won(s.balance):>15}")

    print(f"\n[카테고리별 지출 TOP {len(s.top_categories)}]")
    if not s.top_categories:
        print("  지출 없음")
    for rank, (category, amount) in enumerate(s.top_categories, start=1):
        print(f"  {rank}. {pad(category, 12)} {won(amount):>12}")

    if s.budget:
        rate = s.expense / s.budget * 100
        print(f"\n[예산] {won(s.budget)} 중 {won(s.expense)} 사용 ({rate:.1f}%)")
        if s.expense > s.budget:
            print(f"[경고] 예산을 {won(s.expense - s.budget)} 초과했습니다!")


def print_rules(rules: list[RecurringRule]) -> None:
    if not rules:
        print("등록된 반복 내역이 없습니다. (recurring add 로 등록)")
        return
    print(f"{pad('ID', 4, True)}  {pad('매월', 6)}  {pad('타입', 7)}  {pad('카테고리', 10)}  {pad('금액', 12, True)}  메모 [태그]")
    print("-" * 70)
    for r in rules:
        tags = f" [{', '.join(r.tags)}]" if r.tags else ""
        print(f"{pad(str(r.id), 4, True)}  {pad(f'{r.day}일', 6)}  {pad(r.type, 7)}  "
              f"{pad(r.category, 10)}  {pad(won(r.amount), 12, True)}  {r.memo}{tags}")
    print(f"총 {len(rules)}개")
