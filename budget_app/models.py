"""모델 계층: 데이터 구조(dataclass)와 입력 검증 함수."""
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

TYPES = ("income", "expense")


class AppError(Exception):
    """사용자에게 보여줄 오류. message = 원인, hint = 해결 방법."""

    def __init__(self, message: str, hint: str = "") -> None:
        super().__init__(message)
        self.hint = hint


@dataclass
class Transaction:
    """거래 1건."""
    id: int
    date: str          # YYYY-MM-DD
    type: str          # income / expense
    category: str
    amount: int        # 양수 정수
    memo: str = ""
    tags: list[str] = field(default_factory=list)
    rule_id: int | None = None   # 반복 규칙으로 만든 거래면 그 규칙의 id

    def to_dict(self) -> dict:
        data = asdict(self)
        if data["rule_id"] is None:       # 일반 거래는 rule_id 를 저장하지 않음
            del data["rule_id"]
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "Transaction":
        return cls(**data)


@dataclass
class RecurringRule:
    """반복 내역 규칙 1개 (예: 매월 25일 월급)."""
    id: int
    day: int           # 매월 며칠 (1~31)
    type: str
    category: str
    amount: int
    memo: str = ""
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "RecurringRule":
        return cls(**data)


@dataclass
class MonthSummary:
    """월별 요약 결과."""
    month: str
    count: int
    income: int
    expense: int
    top_categories: list[tuple[str, int]]
    budget: int | None

    @property
    def balance(self) -> int:
        return self.income - self.expense


@dataclass
class ImportResult:
    """CSV 가져오기 결과."""
    total: int                          # CSV 데이터 행 수
    saved: int                          # 저장된 건수
    errors: list[str]                   # "3행: 원인" 목록
    aborted: bool = False               # True 면 아무것도 저장하지 않음
    rejected_file: Path | None = None   # 건너뛴 행을 모아 둔 CSV


@dataclass
class ApplyResult:
    """반복 내역 적용 결과."""
    month: str
    created: list[Transaction]          # 새로 만든 거래
    skipped: list[str]                  # 건너뛴 규칙과 이유
    adjusted: list[str]                 # 날짜를 그 달 마지막 날로 맞춘 규칙


# ---------- 입력 검증: 잘못된 값이면 ValueError 를 발생시킨다 ----------

def check_date(text: str) -> str:
    try:
        return datetime.strptime(text.strip(), "%Y-%m-%d").strftime("%Y-%m-%d")
    except ValueError:
        raise ValueError(f"날짜 형식이 잘못되었습니다: '{text}' (예: 2026-12-09)") from None


def check_month(text: str) -> str:
    try:
        return datetime.strptime(text.strip(), "%Y-%m").strftime("%Y-%m")
    except ValueError:
        raise ValueError(f"월 형식이 잘못되었습니다: '{text}' (예: 2026-12)") from None


def check_type(text: str) -> str:
    text = text.strip().lower()
    if text not in TYPES:
        raise ValueError(f"타입은 income 또는 expense 만 가능합니다: '{text}'")
    return text


def check_amount(text: str | int) -> int:
    try:
        amount = int(str(text).replace(",", "").strip())
    except ValueError:
        raise ValueError(f"금액은 숫자여야 합니다: '{text}'") from None
    if amount <= 0:
        raise ValueError(f"금액은 0보다 커야 합니다: {amount}")
    return amount


def check_day(text: str | int) -> int:
    """매월 며칠: 1~31"""
    try:
        day = int(str(text).strip())
    except ValueError:
        raise ValueError(f"날짜(일)는 숫자여야 합니다: '{text}'") from None
    if not 1 <= day <= 31:
        raise ValueError(f"날짜(일)는 1~31 사이여야 합니다: {day}")
    return day


def parse_tags(text: str) -> list[str]:
    """'a, b,c' -> ['a', 'b', 'c']"""
    return [tag.strip() for tag in text.split(",") if tag.strip()]
