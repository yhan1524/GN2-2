# 파일 기반 가계부 (budget_app)

표준 라이브러리만 사용하는 콘솔 가계부입니다. (Python 3.10 이상)

## 1. 실행 방법

이 README가 있는 폴더에서 실행합니다. 설치할 패키지는 없습니다.

```bash
python -m budget_app -help            # 전체 명령 보기
python -m budget_app <command> -help  # 명령별 사용법 보기
```
![명령어](images/명령어.png)

- 옵션은 모두 `-` 한 개로 씁니다. (예: `-limit`, `-from`, `-month`)
- 정상 종료는 exit code `0`, 오류는 `1`, 옵션 오류는 `2`, 입력 취소(Ctrl+C)는 `130`입니다.
- 오류가 나면 스택트레이스 대신 `[오류] 원인`과 `[힌트] 해결 방법`을 보여줍니다.

## 2. 프로젝트 구조

```
budget_app/
├── models.py      # 모델: Transaction, MonthSummary (dataclass) + 입력 검증 함수
├── storage.py     # 저장소: JSONL 파일 읽기/쓰기 (TransactionRepository, CategoryStore, BudgetStore)
├── service.py     # 서비스: 기능 규칙 (추가/검색/요약/예산/카테고리/CSV)
├── cli.py         # CLI: 옵션 해석, 대화형 입력, 화면 출력
├── formatter.py   # 출력 포맷: 표 정렬 (한글 폭 고려)
├── decorators.py  # 데코레이터: @handle_errors (예외 처리), @timer (시간 측정)
└── __main__.py    # 진입점: python -m budget_app
```

흐름은 **CLI → Service → Storage → 파일** 순서입니다. 각 계층은 바로 아래 계층만 사용합니다.

## 3. 저장 파일 위치와 형식

- 기본 위치는 `./data`이고, `-data-dir`로 바꿀 수 있습니다. 이 옵션은 **명령 앞에** 씁니다.
  `python -m budget_app -data-dir ./mydata list`
- 저장 형식은 **JSONL**(한 줄에 JSON 객체 하나)입니다.

| 파일 | 한 줄 예시 |
| --- | --- |
| `transactions.jsonl` | `{"id": 1, "date": "2026-12-01", "type": "income", "category": "salary", "amount": 3000000, "memo": "월급", "tags": ["고정"]}` |
| `categories.jsonl` | `{"name": "food"}` |
| `budgets.jsonl` | `{"month": "2026-12", "amount": 1000000}` |

**처음 실행할 때:** 파일이 없으면 자동으로 만듭니다. 카테고리가 비어 있으면 기본 카테고리
(`food, transport, rent, salary, etc`)를 자동으로 만들고 안내 메시지를 보여줍니다. (안 A)

## 4. 주요 명령 예시

![등록](images/등록.png)
```bash
# 거래 추가 (대화형: 날짜 → 타입 → 카테고리 → 금액 → 메모 → 태그)
python -m budget_app add
```

![목록 확인](images/목록.png)
```bash
# 목록 (최신순, 기본 10건)
python -m budget_app list -limit 5
```

![검색](images/검색.png)
```bash
# 검색 (조건은 자유롭게 조합할 수 있습니다)
python -m budget_app search -from 2026-12-01 -to 2026-12-31 -category food
python -m budget_app search -type expense -q 점심 -tag 회식
```

![요약](images/월별요약.png)
```bash
# 월별 요약 + 예산 사용률
python -m budget_app budget set -month 2026-12 -amount 1000000
python -m budget_app budget show
python -m budget_app summary -month 2026-12 -top 3
```
![카테고리](images/카테고리.png)
```bash
# 카테고리
python -m budget_app category list
python -m budget_app category add cafe
python -m budget_app category remove food                 # 사용 중이면 삭제를 막습니다
python -m budget_app category remove food -replace etc    # 사용 중인 거래를 etc로 옮기고 삭제합니다
```
![수정](images/수정.png)
```bash
# 수정 (옵션 방식으로 고정, 지정한 항목만 바뀝니다)
python -m budget_app update -id 3 -amount 15000 -memo "점심 순두부"
```

![삭제](images/삭제.png)
```bash
# 삭제
python -m budget_app delete -id 3
```
| python | csv |
| --- | --- |
| ![가져오기](images/가져오기.png) | ![가져온파일](images/csv내용.png) |

```bash
# CSV 가져오기 / 내보내기 (export는 -month 또는 -from/-to 중 하나가 꼭 필요합니다)
python -m budget_app import -from sample.csv
python -m budget_app export -out dec.csv -month 2026-12
python -m budget_app export -out q4.csv -from 2026-10-01 -to 2026-12-31
```
![백업](images/백업.png)
```bash
# 백업 (data/backups/YYYYMMDD_HHMMSS/ 에 3개 파일을 복사합니다)
python -m budget_app backup
```

## 5. import / export CSV 스키마

인코딩은 UTF-8이며 첫 줄은 헤더입니다.

| column | required | 설명 |
| --- | --- | --- |
| date | Y | YYYY-MM-DD |
| type | Y | income / expense |
| category | Y | 등록된 카테고리 |
| amount | Y | 양의 정수 |
| memo | N | 문자열 |
| tags | N | 쉼표(,)로 구분한 문자열 (예: `"점심,회사"`) |

- import는 잘못된 행(날짜 형식, 음수 금액, 없는 카테고리 등)을 건너뛰고, 그 행 번호와 이유를 보여줍니다.
- 엑셀에서 저장한 UTF-8(BOM) 파일도 읽을 수 있습니다.

## 6. 설계 포인트

- **제너레이터 스트리밍**: `read_rows()`가 파일을 한 줄씩 `yield`하므로 큰 파일도 메모리에 전부 올리지 않습니다.
  `list -limit N`은 `heapq.nlargest`로 최신 N건만 메모리에 유지합니다.
- **원자적 저장**: update/delete/category remove는 `*.tmp` 임시 파일에 모두 쓴 뒤 `os.replace`로 한 번에 교체합니다.
  쓰는 도중에 오류가 나도 원본 파일은 손상되지 않습니다.
- **데코레이터**: `@handle_errors`는 모든 예외를 "원인 + 힌트"와 종료 코드로 바꿔 줍니다.
  `@timer`는 summary/import/export의 처리 시간을 보여줍니다.
- **타입 힌트**: 예를 들어 `def summary(self, month: str, top: int = 3) -> MonthSummary` 처럼
  무엇을 받고 무엇을 돌려주는지 함수 정의만 보고도 알 수 있습니다.
