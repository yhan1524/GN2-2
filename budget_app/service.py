"""서비스 계층: 저장소를 조합해 실제 기능(규칙)을 구현한다. 출력(print)은 하지 않는다."""
import calendar
import csv
import heapq
import itertools
import shutil
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Iterable, Iterator

from .models import (AppError, ApplyResult, ImportResult, MonthSummary, RecurringRule,
                     Transaction, check_amount, check_date, check_day, check_month,
                     check_type, parse_tags)
from .storage import BudgetStore, CategoryStore, RecurringStore, TransactionRepository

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
        self.recurring = RecurringStore(data_dir / "recurring.jsonl")
        self.created_defaults = self.categories.ensure_defaults()

    # ---------- 거래 ----------
    def check_category(self, name: str, known: set[str] | None = None) -> str:
        """known 을 넘기면 파일을 다시 읽지 않고 그 목록으로 검사한다(import 용)."""
        name = name.strip()
        if known is None:
            known = set(self.categories.names())
        if name not in known:
            raise ValueError(f"등록되지 않은 카테고리입니다: '{name}' (먼저 category add {name})")
        return name

    def make_transaction(self, tx_id: int, date: str, type: str, category: str,
                         amount: str | int, memo: str = "", tags: str = "",
                         known_categories: set[str] | None = None) -> Transaction:
        """모든 필드를 검증한 뒤 Transaction 을 만든다 (add/update/import 공통)."""
        return Transaction(
            id=tx_id,
            date=check_date(date),
            type=check_type(type),
            category=self.check_category(category, known_categories),
            amount=check_amount(amount),
            memo=(memo or "").strip(),
            tags=parse_tags(tags or ""),
        )

    def add(self, date: str, type: str, category: str, amount: str | int,
            memo: str = "", tags: str = "") -> Transaction:
        tx = self.make_transaction(self.transactions.next_id(),
                                   date, type, category, amount, memo, tags)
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
        new = self.make_transaction(tx_id, fields["date"], fields["type"], fields["category"],
                                    fields["amount"], fields["memo"], fields["tags"])
        new.rule_id = old.rule_id          # 반복 규칙으로 만든 거래라는 표시는 유지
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
    def read_csv(self, path: Path) -> Iterator[tuple[int, dict[str, str]]]:
        """CSV 를 한 행씩 (행 번호, {컬럼: 값}) 으로 돌려준다.
        파일 자체가 잘못된 경우(없음, 헤더 누락, 인코딩, 형식)는 AppError → import 전체 중단."""
        if not path.exists():
            raise AppError(f"CSV 파일이 없습니다: {path}", "파일 경로를 확인하세요.")
        try:
            with open(path, encoding="utf-8-sig", newline="") as f:  # -sig: 엑셀 BOM 대응
                reader = csv.DictReader(f)
                missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
                if missing:
                    raise AppError(f"필수 컬럼이 없습니다: {', '.join(sorted(missing))}",
                                   f"첫 줄(헤더)을 확인하세요: {','.join(CSV_COLUMNS)}")
                for line_no, row in enumerate(reader, start=2):  # 1행은 헤더
                    yield line_no, {c: row.get(c) or "" for c in CSV_COLUMNS}
        except UnicodeDecodeError:
            raise AppError("CSV 파일이 UTF-8 인코딩이 아닙니다.",
                           "엑셀에서 '다른 이름으로 저장 → CSV UTF-8' 로 다시 저장하세요.") from None
        except csv.Error as e:
            raise AppError(f"CSV 형식이 깨졌습니다: {e}", "따옴표 짝 등 파일 내용을 확인하세요.") from None

    def import_csv(self, path: Path, skip_errors: bool = False) -> ImportResult:
        """[정책] 1단계에서 모든 행을 검증하고, 2단계에서 한 번에 저장한다.
        - 기본: 잘못된 행이 하나라도 있으면 전부 취소한다 (아무것도 저장하지 않음)
        - skip_errors=True: 올바른 행만 저장하고, 잘못된 행은 <이름>.rejected.csv 로 남긴다
        - 저장은 원자적이라 중간에 실패(Ctrl+C 포함)해도 기존 데이터는 그대로다"""
        known = set(self.categories.names())

        # 1단계: 검증만 한다. 이 단계에서는 아무것도 저장하지 않는다.
        total, errors, rejected = 0, [], []
        for line_no, row in self.read_csv(path):
            total += 1
            try:
                self.make_transaction(0, **row, known_categories=known)
            except ValueError as e:
                errors.append(f"{line_no}행: {e}")
                rejected.append({**row, "error": str(e)})
        if errors and not skip_errors:
            return ImportResult(total, 0, errors, aborted=True)

        # 2단계: 올바른 행만 한 번에 저장한다.
        ids = itertools.count(self.transactions.next_id())   # 1, 2, 3 ... 순서대로 발급

        def valid_transactions() -> Iterator[Transaction]:
            for _, row in self.read_csv(path):
                try:
                    tx = self.make_transaction(0, **row, known_categories=known)
                except ValueError:
                    continue
                tx.id = next(ids)
                yield tx

        self.transactions.append_many(valid_transactions())

        # 3단계: 건너뛴 행은 고쳐서 다시 넣을 수 있도록 파일로 남긴다.
        rejected_file = None
        if rejected:
            rejected_file = path.with_name(f"{path.stem}.rejected.csv")
            with open(rejected_file, "w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS + ["error"])
                writer.writeheader()
                writer.writerows(rejected)
        return ImportResult(total, total - len(errors), errors, rejected_file=rejected_file)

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
        for store in (self.transactions, self.categories, self.budgets, self.recurring):
            shutil.copy2(store.path, folder)
        return folder

    # ---------- 반복 내역 (보너스) ----------
    def add_rule(self, day: str | int, type: str, category: str, amount: str | int,
                 memo: str = "", tags: str = "") -> RecurringRule:
        rule = RecurringRule(
            id=self.recurring.next_id(),
            day=check_day(day),
            type=check_type(type),
            category=self.check_category(category),
            amount=check_amount(amount),
            memo=(memo or "").strip(),
            tags=parse_tags(tags or ""),
        )
        self.recurring.add(rule)
        return rule

    def list_rules(self) -> list[RecurringRule]:
        return sorted(self.recurring.load(), key=lambda r: (r.day, r.id))

    def remove_rule(self, rule_id: int) -> RecurringRule:
        for rule in self.recurring.load():
            if rule.id == rule_id:
                self.recurring.remove(rule_id)
                return rule
        raise AppError(f"id {rule_id} 인 반복 내역이 없습니다.", "recurring list 로 id 를 확인하세요.")

    def apply_rules(self, month: str) -> ApplyResult:
        """[규칙] 그 달에 아직 만들지 않은 규칙만 거래로 만들어 한 번에 저장한다.
        - 31일 규칙을 30일까지인 달에 적용하면 그 달의 마지막 날로 맞춘다
        - 같은 달에 이미 만든 규칙은 건너뛴다 (거래의 rule_id 로 확인)
        - 카테고리가 삭제된 규칙은 건너뛰고 이유를 남긴다"""
        month = check_month(month)
        rules = self.list_rules()
        if not rules:
            raise AppError("등록된 반복 내역이 없습니다.", "먼저 recurring add 로 규칙을 등록하세요.")

        year, mon = int(month[:4]), int(month[5:7])
        last_day = calendar.monthrange(year, mon)[1]          # 그 달의 마지막 날 (28~31)
        done = {tx.rule_id for tx in self.filter(*month_range(month)) if tx.rule_id is not None}
        known = set(self.categories.names())
        ids = itertools.count(self.transactions.next_id())

        created: list[Transaction] = []
        skipped: list[str] = []
        adjusted: list[str] = []
        for rule in rules:
            if rule.id in done:
                skipped.append(f"규칙 {rule.id} ({rule.memo or rule.category}): {month}에 이미 생성됨")
                continue
            if rule.category not in known:
                skipped.append(f"규칙 {rule.id} ({rule.memo or rule.category}): "
                               f"카테고리 '{rule.category}' 가 삭제되어 만들 수 없음")
                continue
            day = min(rule.day, last_day)
            if day != rule.day:
                adjusted.append(f"규칙 {rule.id} ({rule.memo or rule.category}): "
                                f"{rule.day}일 → {month}-{day:02d} (그 달의 마지막 날)")
            tx = self.make_transaction(next(ids), f"{month}-{day:02d}", rule.type, rule.category,
                                       rule.amount, rule.memo, ",".join(rule.tags), known)
            tx.rule_id = rule.id
            created.append(tx)

        if created:
            self.transactions.append_many(created)            # 원자적으로 한 번에 저장
        return ApplyResult(month, created, skipped, adjusted)
