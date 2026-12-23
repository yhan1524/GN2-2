"""저장소 계층: JSONL 파일 읽기/쓰기만 담당한다."""
import json
import os
import shutil
from pathlib import Path
from typing import Iterable, Iterator

from .models import AppError, RecurringRule, Transaction

DEFAULT_CATEGORIES = ["food", "transport", "rent", "salary", "etc"]


class JsonlFile:
    """JSONL 파일 하나(한 줄 = JSON 객체 하나)를 다루는 기본 클래스."""

    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch(exist_ok=True)  # 파일이 없으면 빈 파일을 만든다

    def read_rows(self) -> Iterator[dict]:
        """한 줄씩 읽어서 yield 한다 → 파일 전체를 메모리에 올리지 않는다."""
        with open(self.path, encoding="utf-8") as f:
            for line_no, line in enumerate(f, start=1):
                if not line.strip():
                    continue
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    raise AppError(
                        f"{self.path.name} 의 {line_no}번째 줄이 손상되었습니다.",
                        "해당 줄을 고치거나 backups 폴더에서 복구하세요.",
                    ) from None

    def append_row(self, row: dict) -> None:
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    def write_rows(self, rows: Iterable[dict], keep_existing: bool = False) -> None:
        """임시 파일에 모두 쓴 뒤 os.replace 로 한 번에 교체한다(원자적 저장).
        중간에 오류가 나도 원본 파일은 그대로 남는다.
        keep_existing=True 면 기존 내용 뒤에 rows 를 덧붙인다(일괄 추가용)."""
        tmp = self.path.with_suffix(".tmp")
        try:
            if keep_existing:
                shutil.copyfile(self.path, tmp)
            with open(tmp, "a" if keep_existing else "w", encoding="utf-8") as f:
                for row in rows:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
            os.replace(tmp, self.path)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise


class TransactionRepository(JsonlFile):
    """transactions.jsonl"""

    def read_all(self) -> Iterator[Transaction]:
        for row in self.read_rows():
            yield Transaction.from_dict(row)

    def append(self, tx: Transaction) -> None:
        self.append_row(tx.to_dict())

    def save_all(self, txs: Iterable[Transaction]) -> None:
        self.write_rows(tx.to_dict() for tx in txs)

    def append_many(self, txs: Iterable[Transaction]) -> None:
        """여러 건을 한 번에 추가한다. 전부 저장되거나, 하나도 저장되지 않는다."""
        self.write_rows((tx.to_dict() for tx in txs), keep_existing=True)

    def next_id(self) -> int:
        return max((tx.id for tx in self.read_all()), default=0) + 1

    def replace(self, tx_id: int, new: Transaction | None) -> None:
        """tx_id 거래를 new 로 바꾼다. new 가 None 이면 삭제한다."""
        def rows() -> Iterator[Transaction]:
            for tx in self.read_all():
                if tx.id != tx_id:
                    yield tx
                elif new is not None:
                    yield new

        self.save_all(rows())


class CategoryStore(JsonlFile):
    """categories.jsonl  (예: {"name": "food"})"""

    def names(self) -> list[str]:
        return [row["name"] for row in self.read_rows()]

    def ensure_defaults(self) -> bool:
        """비어 있으면 기본 카테고리를 만든다. 만들었으면 True."""
        if self.names():
            return False
        self.write_rows({"name": name} for name in DEFAULT_CATEGORIES)
        return True

    def add(self, name: str) -> None:
        self.append_row({"name": name})

    def remove(self, name: str) -> None:
        self.write_rows({"name": n} for n in self.names() if n != name)


class BudgetStore(JsonlFile):
    """budgets.jsonl  (예: {"month": "2026-12", "amount": 1000000})"""

    def load(self) -> dict[str, int]:
        return {row["month"]: row["amount"] for row in self.read_rows()}

    def get(self, month: str) -> int | None:
        return self.load().get(month)

    def set(self, month: str, amount: int) -> None:
        budgets = self.load()
        budgets[month] = amount
        self.write_rows({"month": m, "amount": a} for m, a in sorted(budgets.items()))


class RecurringStore(JsonlFile):
    """recurring.jsonl  (예: {"id": 1, "day": 25, "type": "income", "category": "salary", ...})"""

    def load(self) -> list[RecurringRule]:
        return [RecurringRule.from_dict(row) for row in self.read_rows()]

    def next_id(self) -> int:
        return max((rule.id for rule in self.load()), default=0) + 1

    def add(self, rule: RecurringRule) -> None:
        self.append_row(rule.to_dict())

    def remove(self, rule_id: int) -> None:
        self.write_rows(r.to_dict() for r in self.load() if r.id != rule_id)
