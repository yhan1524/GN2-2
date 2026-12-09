"""서비스 계층: 저장소를 조합해 실제 기능(규칙)을 구현한다. 출력(print)은 하지 않는다."""
import csv
import heapq
import shutil
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Iterable, Iterator

from .models import (AppError, MonthSummary, Transaction, check_amount,
                     check_date, check_month, check_type, parse_tags)
from .storage import BudgetStore, CategoryStore, TransactionRepository

CSV_COLUMNS = ["date", "type", "category", "amount", "memo", "tags"]
REQUIRED_COLUMNS = {"date", "type", "category", "amount"}


def newest_first(txs: Iterable[Transaction], limit: int | None = None) -> list[Transaction]:
    """최신순(날짜, 같은 날은 id 큰 순) 정렬.
    limit 이 있으면 heapq.nlargest 가 상위 N개만 메모리에 유지한다(스트리밍)."""
    def key(tx: Transaction) -> tuple[str, int]:
        return (tx.date, tx.id)

    if limit:
        return heapq.nlargest(limit, txs, key=key)
    return sorted(txs, key=key, reverse=True)


def month_range(month: str) -> tuple[str, str]:
    """'2026-12' -> ('2026-12-01', '2026-12-31')  (문자열 비교용)"""
    return f"{month}-01", f"{month}-31"


def check_range(start: str | None, end: str | None) -> tuple[str | None, str | None]:
    return (check_date(start) if start else None, check_date(end) if end else None)


class BudgetService:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.transactions = TransactionRepository(data_dir / "transactions.jsonl")
        self.categories = CategoryStore(data_dir / "categories.jsonl")
        self.budgets = BudgetStore(data_dir / "budgets.jsonl")
        self.created_defaults = self.categories.ensure_defaults()

    # ---------- 거래 ----------
    def check_category(self, name: str) -> str:
        name = name.strip()
        if name not in self.categories.names():
            raise ValueError(f"등록되지 않은 카테고리입니다: '{name}' (먼저 category add {name})")
        return name

    def make_transaction(self, tx_id: int, date: str, type: str, category: str,
                         amount: str, memo: str = "", tags: str = "") -> Transaction:
        """모든 필드를 검증한 뒤 Transaction 을 만든다 (add/update/import 공통)."""
        return Transaction(
            id=tx_id,
            date=check_date(date),
            type=check_type(type),
            category=self.check_category(category),
            amount=check_amount(amount),
            memo=(memo or "").strip(),
            tags=parse_tags(tags or ""),
        )

    def add(self, **fields: str) -> Transaction:
        tx = self.make_transaction(self.transactions.next_id(), **fields)
        self.transactions.append(tx)
        return tx

    def find(self, tx_id: int) -> Transaction:
        for tx in self.transactions.read_all():
            if tx.id == tx_id:
                return tx
        raise AppError(f"id {tx_id} 인 거래가 없습니다.", "list 또는 search 로 id 를 확인하세요.")

    def update(self, tx_id: int, changes: dict[str, str]) -> Transaction:
        if not changes:
            raise AppError("수정할 항목이 없습니다.", "예: update -id 3 -amount 5000 -memo 점심")
        old = self.find(tx_id)
        fields = {"date": old.date, "type": old.type, "category": old.category,
                  "amount": str(old.amount), "memo": old.memo, "tags": ",".join(old.tags)}
        fields.update(changes)
        new = self.make_transaction(tx_id, **fields)
        self.transactions.replace(tx_id, new)
        return new

    def delete(self, tx_id: int) -> None:
        self.find(tx_id)  # 없으면 AppError
        self.transactions.replace(tx_id, None)

    # ---------- 조회 ----------
    def filter(self, start: str | None = None, end: str | None = None,
               category: str | None = None, type: str | None = None,
               q: str | None = None, tag: str | None = None) -> Iterator[Transaction]:
        """조건에 맞는 거래만 하나씩 yield 한다."""
        for tx in self.transactions.read_all():
            if start and tx.date < start:
                continue
            if end and tx.date > end:
                continue
            if category and tx.category != category:
                continue
            if type and tx.type != type:
                continue
            if q and q.lower() not in tx.memo.lower():
                continue
            if tag and tag not in tx.tags:
                continue
            yield tx

    def recent(self, limit: int) -> list[Transaction]:
        return newest_first(self.transactions.read_all(), limit)

    def search(self, start: str | None = None, end: str | None = None,
               limit: int | None = None, **conditions: str | None) -> list[Transaction]:
        start, end = check_range(start, end)
        return newest_first(self.filter(start, end, **conditions), limit)

    def summary(self, month: str, top: int = 3) -> MonthSummary:
        month = check_month(month)
        income = expense = count = 0
        spent: Counter[str] = Counter()
        for tx in self.filter(*month_range(month)):
            count += 1
            if tx.type == "income":
                income += tx.amount
            else:
                expense += tx.amount
                spent[tx.category] += tx.amount
        return MonthSummary(month, count, income, expense,
                            spent.most_common(top), self.budgets.get(month))

    # ---------- 예산 ----------
    def set_budget(self, month: str, amount: str) -> tuple[str, int]:
        month, value = check_month(month), check_amount(amount)
        self.budgets.set(month, value)
        return month, value

    def get_budgets(self, month: str | None = None) -> dict[str, int]:
        budgets = self.budgets.load()
        if month:
            month = check_month(month)
            return {month: budgets[month]} if month in budgets else {}
        return budgets

    # ---------- 카테고리 ----------
    def add_category(self, name: str) -> str:
        name = name.strip()
        if not name:
            raise AppError("카테고리 이름이 비어 있습니다.", "예: category add cafe")
        if name in self.categories.names():
            raise AppError(f"이미 있는 카테고리입니다: '{name}'", "category list 로 목록을 확인하세요.")
        self.categories.add(name)
        return name

    def remove_category(self, name: str, replace: str | None = None) -> int:
        """삭제하고, 대체 카테고리로 옮긴 거래 수를 돌려준다."""
        if name not in self.categories.names():
            raise AppError(f"없는 카테고리입니다: '{name}'", "category list 로 목록을 확인하세요.")
        used = sum(1 for _ in self.filter(category=name))
        if used and not replace:
            raise AppError(f"'{name}' 을(를) 사용하는 거래가 {used}건 있어 삭제할 수 없습니다.",
                           f"대체 카테고리를 지정하세요: category remove {name} -replace etc")
        if used:
            replace = self.check_category(replace or "")
            if replace == name:
                raise AppError("대체 카테고리가 삭제할 카테고리와 같습니다.", "다른 카테고리를 지정하세요.")
            self.transactions.save_all(self._rename_category(name, replace))
        self.categories.remove(name)
        return used

    def _rename_category(self, old: str, new: str) -> Iterator[Transaction]:
        for tx in self.transactions.read_all():
            if tx.category == old:
                tx.category = new
            yield tx

    # ---------- CSV 가져오기/내보내기 ----------
    def import_csv(self, path: Path) -> tuple[int, list[str]]:
        """(성공 건수, 실패 메시지 목록) 을 돌려준다. 잘못된 행은 건너뛴다."""
        if not path.exists():
            raise AppError(f"CSV 파일이 없습니다: {path}", "파일 경로를 확인하세요.")
        next_id = self.transactions.next_id()
        ok, errors = 0, []
        with open(path, encoding="utf-8-sig", newline="") as f:  # -sig: 엑셀 BOM 대응
            reader = csv.DictReader(f)
            missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
            if missing:
                raise AppError(f"필수 컬럼이 없습니다: {', '.join(sorted(missing))}",
                               f"헤더를 확인하세요: {','.join(CSV_COLUMNS)}")
            for line_no, row in enumerate(reader, start=2):  # 1행은 헤더
                try:
                    tx = self.make_transaction(next_id, **{c: row.get(c) or "" for c in CSV_COLUMNS})
                except ValueError as e:
                    errors.append(f"{line_no}행: {e}")
                    continue
                self.transactions.append(tx)
                next_id += 1
                ok += 1
        return ok, errors

    def export_csv(self, out: Path, month: str | None = None,
                   start: str | None = None, end: str | None = None) -> int:
        if not (month or start or end):
            raise AppError("내보낼 기간 조건이 없습니다.",
                           "-month 2026-12 또는 -from 2026-12-01 -to 2026-12-31 을 지정하세요.")
        start, end = month_range(check_month(month)) if month else check_range(start, end)
        out.parent.mkdir(parents=True, exist_ok=True)
        count = 0
        with open(out, "w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(CSV_COLUMNS)
            for tx in self.filter(start, end):
                writer.writerow([tx.date, tx.type, tx.category, tx.amount, tx.memo, ",".join(tx.tags)])
                count += 1
        return count

    # ---------- 백업 (보너스) ----------
    def backup(self) -> Path:
        folder = self.data_dir / "backups" / datetime.now().strftime("%Y%m%d_%H%M%S")
        folder.mkdir(parents=True, exist_ok=True)
        for store in (self.transactions, self.categories, self.budgets):
            shutil.copy2(store.path, folder)
        return folder
