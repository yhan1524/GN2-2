# 파일 기반 가계부 (budget_app)

표준 라이브러리만 사용하는 콘솔 가계부입니다. (Python 3.10 이상)

## 1. 사용 라이브러리

**모두 파이썬 표준 라이브러리**입니다. `pip install` 없이 Python 3.10 이상이면 바로 실행됩니다.

| 분류 | 라이브러리 | 가져온 것 | 사용 파일 | 하는 일 |
| --- | --- | --- | --- | --- |
| **파일 저장** | `json` | `dumps`, `loads` | storage | dict와 JSONL 한 줄 사이 변환 |
| | `csv` | `DictReader`, `writer`, `DictWriter` | service | import/export, rejected 파일 쓰기 |
| | `os` | `replace` | storage | 임시 파일로 원본을 한 번에 교체 (원자적 저장) |
| | `shutil` | `copyfile`, `copy2` | storage, service | import 전 원본 복사, backup |
| | `pathlib` | `Path` | cli, models, service, storage | 경로 이어 붙이기 (`data / "transactions.jsonl"`), 폴더/파일 생성 |
| **데이터 구조** | `dataclasses` | `dataclass`, `field`, `asdict` | models | `Transaction`, `MonthSummary`, `ImportResult` 정의 |
| | `collections` | `Counter` | service | 카테고리별 지출 합계, TOP N (`most_common`) |
| | `heapq` | `nlargest` | service | 최신 N건만 메모리에 두고 고르기 |
| | `itertools` | `count` | service | import할 때 id를 1, 2, 3… 순서대로 발급 |
| **날짜/시간** | `datetime` | `datetime`, `date` | models, service, cli | 날짜 형식 검증 (`strptime`), 오늘 날짜, 백업 폴더 이름 |
| | `time` | `perf_counter` | decorators | `@timer` 처리 시간 측정 |
| | `calendar` | `monthrange` | service | 반복 내역을 만들 때 그 달의 마지막 날(28~31일) 계산 |
| **CLI** | `argparse` | `ArgumentParser` 등 | cli | 명령과 옵션 해석, `-help` 출력 |
| | `sys` | `exit`, `stderr` | `__main__`, decorators | 종료 코드 전달, 오류를 stderr로 출력 |
| | `errno` | `ENOSPC` | decorators | 디스크 공간 부족 오류를 구분해 안내 |
| **출력** | `unicodedata` | `east_asian_width` | formatter | 한글을 2칸으로 세서 표 정렬 |
| **코드 구조** | `functools` | `wraps` | decorators | 데코레이터로 감싸도 원래 함수 이름 유지 |
| | `typing` | `Iterator`, `Iterable`, `Callable`, `NoReturn`, `TypeVar` | cli, decorators, service, storage | 타입 힌트 |

**파일별 사용 라이브러리**

| 파일 | 사용 라이브러리 |
| --- | --- |
| `__main__.py` | sys |
| `models.py` | dataclasses, datetime, pathlib |
| `storage.py` | json, os, shutil, pathlib, typing |
| `service.py` | csv, calendar, heapq, itertools, shutil, collections, datetime, pathlib, typing |
| `decorators.py` | errno, sys, time, functools, typing |
| `formatter.py` | unicodedata |
| `cli.py` | argparse, datetime, pathlib, typing |

표 출력도 `tabulate`, `rich` 같은 외부 라이브러리 없이 `unicodedata`와 문자열 정렬만으로 구현했습니다.

## 2. 실행 방법

이 README가 있는 폴더에서 실행합니다. 설치할 패키지는 없습니다.

```bash
python -m budget_app -help            # 전체 명령 보기
python -m budget_app <command> -help  # 명령별 사용법 보기
```
![명령어](images/명령어.png)

- 옵션은 모두 `-` 한 개로 씁니다. (예: `-limit`, `-from`, `-month`)
- 정상 종료는 exit code `0`, 오류는 `1`, 옵션 오류는 `2`, 입력 취소(Ctrl+C)는 `130`입니다.
- 오류가 나면 스택트레이스 대신 `[오류] 원인`과 `[힌트] 해결 방법`을 보여줍니다.

### 종료 코드 확인 예시

명령 실행 직후 `echo $?`(macOS/Linux) 또는 `echo $LASTEXITCODE`(Windows PowerShell)로 확인합니다.

```bash
$ python -m budget_app list -limit 1
$ echo $?
0                                   # 정상

$ python -m budget_app delete -id 999
[오류] id 999 인 거래가 없습니다.
[힌트] list 또는 search 로 id 를 확인하세요.
$ echo $?
1                                   # 실행 중 오류

$ python -m budget_app list -limit abc
[오류] argument -limit: 양의 정수여야 합니다: 'abc'
[힌트] python -m budget_app list -help 로 사용법을 확인하세요.
$ echo $?
2                                   # 옵션 오류

$ python -m budget_app add          # 입력 도중 Ctrl+C
입력이 취소되었습니다.
$ echo $?
130                                 # 사용자 취소
```

### 오류 유형별 안내 문구

| 유형 | 상황 예 | `[오류]` | `[힌트]` | 코드 |
| --- | --- | --- | --- | --- |
| 없는 데이터 | `delete -id 999` | id 999 인 거래가 없습니다. | list 또는 search 로 id 를 확인하세요. | 1 |
| 입력 형식 | `-from 2026/12/01` | 날짜 형식이 잘못되었습니다: '2026/12/01' (예: 2026-12-09) | 입력 형식을 확인하세요. 사용법은 -help 로 볼 수 있습니다. | 1 |
| 규칙 위반 | 사용 중인 카테고리 삭제 | 'food' 을(를) 사용하는 거래가 3건 있어 삭제할 수 없습니다. | 대체 카테고리를 지정하세요: category remove food -replace etc | 1 |
| 조건 누락 | `export -out x.csv` | 내보낼 기간 조건이 없습니다. | -month 2026-12 또는 -from ... -to ... 을 지정하세요. | 1 |
| 데이터 파일 손상 | JSONL 한 줄이 깨짐 | transactions.jsonl 의 1번째 줄이 손상되었습니다. | 해당 줄을 고치거나 backups 폴더에서 복구하세요. | 1 |
| 파일 권한 | 엑셀이 파일을 열고 있음 | 파일 권한이 없습니다: (파일명) | 엑셀 등 다른 프로그램에서 파일을 닫거나, 쓰기 권한이 있는 폴더를 -data-dir 로 지정하세요. | 1 |
| 폴더를 파일로 지정 | `export -out ./data` | 파일 이름 대신 폴더를 지정했습니다: ./data | 파일 이름까지 적으세요. 예: -out ./dec.csv | 1 |
| 파일을 폴더로 지정 | `-data-dir ./sample.csv/data` | 폴더 자리에 파일이 있습니다: (경로) | -data-dir 에는 폴더 경로를 지정하세요. | 1 |
| 디스크 부족 | 저장 중 공간 없음 | 디스크 공간이 부족해 저장하지 못했습니다. | 공간을 확보한 뒤 다시 실행하세요. 기존 데이터는 바뀌지 않았습니다. | 1 |
| CSV 파일 | UTF-8 아님, 헤더 누락 | 6장 import 정책 표 참고 | | 1 |
| 옵션 | 없는 명령, 잘못된 옵션 값 | argparse 메시지 | (해당 명령) -help 로 사용법을 확인하세요. | 2 |
| 입력 취소 | Ctrl+C, Ctrl+D | 입력이 취소되었습니다. | | 130 |

## 3. 프로젝트 구조

```
budget_app/
├── models.py      # 모델: Transaction, RecurringRule, MonthSummary, ImportResult, ApplyResult (dataclass) + 입력 검증 함수
├── storage.py     # 저장소: JSONL 파일 읽기/쓰기 (TransactionRepository, CategoryStore, BudgetStore, RecurringStore)
├── service.py     # 서비스: 기능 규칙 (추가/검색/요약/예산/카테고리/CSV)
├── cli.py         # CLI: 옵션 해석, 대화형 입력, 화면 출력
├── formatter.py   # 출력 포맷: 표 정렬 (한글 폭 고려)
├── decorators.py  # 데코레이터: @handle_errors (예외 처리), @timer (시간 측정)
└── __main__.py    # 진입점: python -m budget_app
```

흐름은 **CLI → Service → Storage → 파일** 순서입니다. 각 계층은 바로 아래 계층만 사용합니다.

### 계층별 책임

| 계층 | 파일 | 책임 | 하지 않는 일 | 예: `category remove food` |
| --- | --- | --- | --- | --- |
| CLI | `cli.py`, `formatter.py` | 옵션 해석, 대화형 입력, 화면 출력 | 계산, 파일 접근 | `name="food"`를 꺼내고 결과 메시지 출력 |
| 서비스 | `service.py` | 기능 규칙 (검색 조건, 요약 계산, 삭제 제한, import 정책) | `print`, `input` | 사용 중인 거래가 있는지 확인, 있으면 막거나 대체 카테고리로 이동 |
| 저장소 | `storage.py` | 파일 읽기/쓰기, 원자적 교체 | 규칙 판단 | `categories.jsonl` 다시 쓰기 |
| 모델 | `models.py` | 데이터 모양 정의, 값 검증 | 파일 접근, 출력 | 카테고리 이름 검증에 쓰이는 공통 타입 제공 |
| 공통 | `decorators.py` | 예외 → 원인 + 힌트 + 종료 코드, 시간 측정 | 기능 로직 | 오류가 나면 `[오류]`/`[힌트]` 출력, exit 1 |

### 저장소 클래스별 책임

| 클래스 | 파일 | 주요 메서드 | 책임 |
| --- | --- | --- | --- |
| `JsonlFile` (부모) | - | `read_rows()`, `append_row()`, `write_rows()` | JSONL 공통 기능: 한 줄씩 읽기(`yield`), 1줄 추가, 임시 파일 + `os.replace` 원자적 쓰기 |
| `TransactionRepository` | `transactions.jsonl` | `read_all()`, `append()`, `append_many()`, `replace()`, `next_id()` | 거래를 `Transaction` 객체로 변환해 읽기/추가/수정/삭제, 새 id 계산 |
| `CategoryStore` | `categories.jsonl` | `names()`, `add()`, `remove()`, `ensure_defaults()` | 카테고리 목록 관리, 비어 있으면 기본 카테고리 생성 |
| `BudgetStore` | `budgets.jsonl` | `load()`, `get()`, `set()` | 월별 예산 저장, 같은 달은 덮어쓰기 |
| `RecurringStore` | `recurring.jsonl` | `load()`, `add()`, `remove()`, `next_id()` | 반복 내역 규칙 관리 (보너스) |

네 클래스 모두 `JsonlFile`을 상속하므로, 파일을 여는 방법이나 원자적 저장 방식은 부모 클래스 한 곳에만 있습니다.

## 4. 저장 파일 위치와 형식

- 기본 위치는 `./data`이고, `-data-dir`로 바꿀 수 있습니다. 이 옵션은 **명령 앞에** 씁니다.
  `python -m budget_app -data-dir ./mydata list`
- 저장 형식은 **JSONL**(한 줄에 JSON 객체 하나)입니다.

| 파일 | 한 줄 예시 |
| --- | --- |
| `transactions.jsonl` | `{"id": 1, "date": "2026-12-01", "type": "income", "category": "salary", "amount": 3000000, "memo": "월급", "tags": ["고정"]}` |
| `categories.jsonl` | `{"name": "food"}` |
| `budgets.jsonl` | `{"month": "2026-12", "amount": 1000000}` |
| `recurring.jsonl` | `{"id": 1, "day": 25, "type": "income", "category": "salary", "amount": 3000000, "memo": "월급", "tags": []}` |

- `recurring.jsonl`은 보너스 과제인 반복 내역 규칙을 저장합니다 (9장).
- 반복 규칙으로 만든 거래에는 `"rule_id": 1`처럼 어느 규칙에서 나왔는지가 함께 저장됩니다. 일반 거래에는 이 필드가 없습니다.

### JSONL vs CSV

| 기준 | JSONL (선택) | CSV |
| --- | --- | --- |
| 목록형 데이터 (`tags`) | `["점심", "회식"]` 리스트를 그대로 저장 | 한 칸에 `"점심,회식"`처럼 문자열로 넣고 다시 쪼개야 함 |
| 자료형 | 숫자는 숫자로 저장됨 (`amount: 4500`) | 모두 문자열이라 읽을 때마다 변환 필요 |
| 필드 추가 | 새 키를 넣어도 기존 줄을 그대로 읽을 수 있음 | 헤더와 모든 행의 열 개수를 맞춰야 함 |
| 줄 단위 처리 | 한 줄 = 한 건이라 append와 스트리밍이 쉬움 | 같음. 단, 메모에 줄바꿈이 있으면 한 건이 여러 줄로 나뉨 |
| 손상 범위 | 깨진 줄만 찾아서 고치면 됨 (줄 번호로 알려줌) | 따옴표 하나가 어긋나면 그 뒤 행 전체가 밀림 |
| 파일 크기 (10만 건 실측) | **13.2 MB** (매 줄마다 키 이름이 반복됨) | **4.8 MB** (약 2.7배 작음) |
| 전체 읽기 속도 (10만 건 실측) | 0.23초 (`json.loads`) | 0.14초 (`csv.DictReader`) |
| 사람이 보기/엑셀 | 엑셀로 바로 열 수 없음 | 엑셀로 바로 열림 |
 
**결론:** 크기와 읽기 속도는 CSV가 유리합니다. 하지만 10만 건에서도 차이가 0.1초, 8 MB 수준이라
1인용 가계부에서는 체감하기 어렵습니다. 그보다 **구조를 안전하게 지키는 것**(태그 리스트, 숫자 자료형, 손상 범위)이 중요해서 JSONL을 선택했습니다.
사람이 보거나 다른 프로그램과 주고받는 용도에는 CSV가 편하므로 `import`/`export`는 CSV로 제공합니다.

> 측정 방법: 10만 건을 JSONL로 저장하고 같은 데이터를 `export`로 CSV로 내보낸 뒤, 각 파일을 처음부터 끝까지 파싱하는 시간을 쟀습니다.
> (2코어 Linux, Python 3.13)
 
**처음 실행할 때:** 파일이 없으면 자동으로 만듭니다. 카테고리가 비어 있으면 기본 카테고리
(`food, transport, rent, salary, etc`)를 자동으로 만들고 안내 메시지를 보여줍니다. (안 A)

### 재실행 후에도 데이터가 유지되는 예

프로그램은 명령 하나를 실행하고 끝납니다. 그래도 다음 실행에서 같은 데이터가 그대로 보입니다.

```bash
# 1) 첫 실행: 데이터 폴더가 없음 → 자동 생성 후 가져오기
$ python -m budget_app import -from sample.csv -skip-errors
[안내] 카테고리가 없어 기본 카테고리를 만들었습니다: food, transport, rent, salary, etc
  ... (잘못된 행 안내 생략)
[완료] 전체 8행 중 6건 저장, 2건 건너뜀

# 2) 프로그램이 종료된 뒤 다시 실행 → 같은 데이터가 보임 (기본 카테고리 안내도 다시 나오지 않음)
$ python -m budget_app list -limit 3
  ID  날짜        타입     카테고리            금액  메모 [태그]
--------------------------------------------------------------------------
   5  2026-12-07  expense  food            48,000원  친구 저녁 [저녁, 모임]
   4  2026-12-05  expense  transport       55,000원  교통카드 충전
   3  2026-12-03  expense  food            12,000원  점심 김치찌개 [점심]
총 3건

# 3) 실제로 파일에 저장된 내용
$ head -2 data/transactions.jsonl
{"id": 1, "date": "2026-12-01", "type": "income", "category": "salary", "amount": 3000000, "memo": "12월 월급", "tags": []}
{"id": 2, "date": "2026-12-02", "type": "expense", "category": "rent", "amount": 700000, "memo": "월세", "tags": ["고정비", "필수"]}
```

## 5. 주요 명령 예시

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
```
$ python -m budget_app search -type expense -q 저녁
  ID  날짜        타입     카테고리            금액  메모 [태그]
--------------------------------------------------------------------------
   5  2026-12-07  expense  food            48,000원  친구 저녁 [저녁, 모임]
총 1건

$ python -m budget_app search -from 2026/12/01
[오류] 날짜 형식이 잘못되었습니다: '2026/12/01' (예: 2026-12-09)
[힌트] 입력 형식을 확인하세요. 사용법은 -help 로 볼 수 있습니다.
```

![요약](images/월별요약.png)
```bash
# 월별 요약 + 예산 사용률
python -m budget_app budget set -month 2026-12 -amount 1000000
python -m budget_app budget show
python -m budget_app summary -month 2026-12 -top 3
```
**예산 설정과 조회 결과**
```
$ python -m budget_app budget set -month 2026-11 -amount 300000
[완료] 2026-11 예산을 300,000원(으)로 저장했습니다.

$ python -m budget_app budget set -month 2026-12 -amount 1000000
[완료] 2026-12 예산을 1,000,000원(으)로 저장했습니다.

$ python -m budget_app budget show                  # 전체 조회
2026-11  300,000원
2026-12  1,000,000원

$ python -m budget_app budget show -month 2026-12   # 특정 월 조회
2026-12  1,000,000원

$ python -m budget_app budget show -month 2027-01   # 설정하지 않은 달
설정된 예산이 없습니다. (budget set -month YYYY-MM -amount 금액)
```
같은 달을 다시 `set`하면 새 금액으로 덮어씁니다.
![카테고리](images/카테고리.png)
```bash
# 카테고리
python -m budget_app category list
python -m budget_app category add cafe
python -m budget_app category remove food                 # 사용 중이면 삭제를 막습니다
python -m budget_app category remove food -replace etc    # 사용 중인 거래를 etc로 옮기고 삭제합니다
```
**대체 카테고리(`-replace`) 적용 전후**
```
# 적용 전: food 를 쓰는 거래 3건
$ python -m budget_app search -category food
  ID  날짜        타입     카테고리            금액  메모 [태그]
--------------------------------------------------------------------------
   5  2026-12-07  expense  food            48,000원  친구 저녁 [저녁, 모임]
   3  2026-12-03  expense  food            12,000원  점심 김치찌개 [점심]
   6  2026-11-28  expense  food             9,000원  편의점
총 3건

$ python -m budget_app category add cafe
[완료] 카테고리 'cafe' 을(를) 추가했습니다.

$ python -m budget_app category remove food                # 대체 카테고리 없이 삭제 → 막힘
[오류] 'food' 을(를) 사용하는 거래가 3건 있어 삭제할 수 없습니다.
[힌트] 대체 카테고리를 지정하세요: category remove food -replace etc

$ python -m budget_app category remove food -replace cafe
거래 3건의 카테고리를 'cafe'(으)로 변경했습니다.
[완료] 카테고리 'food' 을(를) 삭제했습니다.

# 적용 후: 같은 3건이 cafe 로 바뀜 (id, 금액, 메모는 그대로)
$ python -m budget_app search -category cafe
  ID  날짜        타입     카테고리            금액  메모 [태그]
--------------------------------------------------------------------------
   5  2026-12-07  expense  cafe            48,000원  친구 저녁 [저녁, 모임]
   3  2026-12-03  expense  cafe            12,000원  점심 김치찌개 [점심]
   6  2026-11-28  expense  cafe             9,000원  편의점
총 3건

$ python -m budget_app category list
- transport
- rent
- salary
- etc
- cafe
```
![수정](images/수정.png)
```bash
# 수정 (옵션 방식으로 고정, 지정한 항목만 바뀝니다)
python -m budget_app update -id 3 -amount 15000 -memo "점심 순두부"
```
```
$ python -m budget_app update -id 3 -amount 15000 -memo "점심 순두부" -tags "점심,회사"
[완료] id 3 거래를 수정했습니다.
  ID  날짜        타입     카테고리            금액  메모 [태그]
--------------------------------------------------------------------------
   3  2026-12-03  expense  cafe            15,000원  점심 순두부 [점심, 회사]
총 1건

$ python -m budget_app update -id 99 -amount 1000          # 없는 id
[오류] id 99 인 거래가 없습니다.
[힌트] list 또는 search 로 id 를 확인하세요.

$ python -m budget_app update -id 3 -date 2026/12/03       # 잘못된 값 → 아무것도 바뀌지 않음
[오류] 날짜 형식이 잘못되었습니다: '2026/12/03' (예: 2026-12-09)
[힌트] 입력 형식을 확인하세요. 사용법은 -help 로 볼 수 있습니다.
```

![삭제](images/삭제.png)
```bash
# 삭제
python -m budget_app delete -id 3
```
```
$ python -m budget_app delete -id 4
[완료] id 4 거래를 삭제했습니다.

$ python -m budget_app delete -id 4                        # 이미 삭제된 id
[오류] id 4 인 거래가 없습니다.
[힌트] list 또는 search 로 id 를 확인하세요.
```
| python | csv |
| --- | --- |
| ![가져오기](images/가져오기.png) | ![가져온파일](images/csv내용.png) |

```bash
# CSV 가져오기 (정책은 6장 참고)
python -m budget_app import -from sample.csv                # 잘못된 행이 하나라도 있으면 전체 취소
python -m budget_app import -from sample.csv -skip-errors   # 올바른 행만 저장
```
![내보내기](images/내보내기.png)
```bash
# CSV 내보내기 (-month 또는 -from/-to 중 하나가 꼭 필요합니다)
python -m budget_app export -out dec.csv -month 2026-12
python -m budget_app export -out q4.csv -from 2026-10-01 -to 2026-12-31
```
**내보내기 결과**
```
$ python -m budget_app export -out dec.csv -month 2026-12
[완료] 4건을 dec.csv 에 저장했습니다.
(처리 시간: 0.002초)

$ cat dec.csv
date,type,category,amount,memo,tags
2026-12-01,income,salary,3000000,12월 월급,
2026-12-02,expense,rent,700000,월세,"고정비,필수"
2026-12-03,expense,cafe,15000,점심 순두부,"점심,회사"
2026-12-07,expense,cafe,48000,친구 저녁,"저녁,모임"

$ python -m budget_app export -out x.csv                   # 기간 조건 없음
[오류] 내보낼 기간 조건이 없습니다.
[힌트] -month 2026-12 또는 -from 2026-12-01 -to 2026-12-31 을 지정하세요.
```
![백업](images/백업.png)
```bash
# 백업 (data/backups/YYYYMMDD_HHMMSS/ 에 데이터 파일 4개를 복사합니다)
python -m budget_app backup
```

**백업에서 복원하는 방법**

복원은 백업 폴더의 파일 4개를 `data/`에 다시 복사하면 됩니다. 아래는 실수로 삭제한 거래를 되살리는 예입니다.
```
# 1) 백업
$ python -m budget_app backup
[완료] 백업 폴더: data/backups/20261218_114215
$ ls data/backups/20261218_114215
budgets.jsonl  categories.jsonl  recurring.jsonl  transactions.jsonl

# 2) 실수로 월급 거래를 삭제
$ python -m budget_app delete -id 1
[완료] id 1 거래를 삭제했습니다.

# 3) 복원: 백업 파일로 덮어쓰기
#    macOS/Linux
$ cp data/backups/20261218_114215/*.jsonl data/
#    Windows PowerShell
> Copy-Item data\backups\20261218_114215\*.jsonl data\

# 4) 확인: 삭제했던 거래가 돌아옴
$ python -m budget_app search -category salary
   1  2026-12-01  income   salary       3,000,000원  12월 월급
```
- 복원하면 **백업 이후에 바꾼 내용은 모두 사라집니다.** 복원 직전에 `backup`을 한 번 더 해 두면, 복원을 되돌릴 수도 있습니다.
- 백업 폴더 이름의 시각(`YYYYMMDD_HHMMSS`)을 보고 되돌아갈 시점을 고릅니다.

```bash
# 반복 내역 (보너스, 9장 참고)
python -m budget_app recurring add                    # 대화형: 매월 며칠 → 타입 → 카테고리 → 금액 → 메모 → 태그
python -m budget_app recurring list
python -m budget_app recurring apply -month 2027-02   # 그 달의 거래로 생성
python -m budget_app recurring remove -id 3           # 규칙만 삭제 (이미 만든 거래는 남음)
```
```
$ python -m budget_app recurring list
  ID  매월    타입     카테고리            금액  메모 [태그]
----------------------------------------------------------------------
   3  10일    expense  transport       55,000원  교통카드
   1  25일    income   salary       3,000,000원  월급 [고정]
   2  31일    expense  rent           700,000원  월세 [고정비, 필수]
총 3개

$ python -m budget_app recurring apply -month 2027-02
  [날짜 조정] 규칙 2 (월세): 31일 → 2027-02-28 (그 달의 마지막 날)
  ID  날짜        타입     카테고리            금액  메모 [태그]
--------------------------------------------------------------------------
   7  2027-02-10  expense  transport       55,000원  교통카드
   8  2027-02-25  income   salary       3,000,000원  월급 [고정]
   9  2027-02-28  expense  rent           700,000원  월세 [고정비, 필수]
총 3건
[완료] 2027-02: 3건 생성, 0건 건너뜀
```

## 6. import / export CSV 스키마

인코딩은 UTF-8이며 첫 줄은 헤더입니다.

| column | required | 설명 |
| --- | --- | --- |
| date | Y | YYYY-MM-DD |
| type | Y | income / expense |
| category | Y | 등록된 카테고리 |
| amount | Y | 양의 정수 |
| memo | N | 문자열 |
| tags | N | 쉼표(,)로 구분한 문자열 (예: `"점심,회사"`) |

- 위에 없는 열(예: `error`)이 있어도 무시하고 읽습니다.

### UTF-8(BOM) 파일 처리

엑셀에서 **"CSV UTF-8"**로 저장하면 파일 맨 앞에 눈에 보이지 않는 3바이트(BOM, `EF BB BF`)가 붙습니다.
이 상태로 읽으면 첫 열 이름이 `date`가 아니라 `\ufeffdate`가 되어 "필수 컬럼 없음" 오류가 납니다.
그래서 `encoding="utf-8-sig"`로 열어 BOM이 있으면 자동으로 제거합니다. BOM이 없는 일반 UTF-8 파일도 그대로 읽힙니다.

```python
with open(path, encoding="utf-8-sig", newline="") as f:   # service.py > read_csv()
```
```
# 파일 맨 앞에 BOM 이 있는 CSV (엑셀에서 "CSV UTF-8" 로 저장)
$ printf '\xef\xbb\xbfdate,type,category,amount,memo,tags\n2026-12-10,expense,cafe,4500,아메리카노,커피\n' > bom.csv
$ python -m budget_app import -from bom.csv
[완료] 전체 1행 중 1건 저장, 0건 건너뜀
```

| 엑셀 저장 형식 | 인코딩 | 결과 |
| --- | --- | --- |
| CSV UTF-8 (쉼표로 분리) | UTF-8 + BOM | 정상 (BOM 자동 제거) |
| CSV (쉼표로 분리) — 한국어 Windows | CP949 | `[오류] CSV 파일이 UTF-8 인코딩이 아닙니다.` → "CSV UTF-8"로 다시 저장 |

`export`는 BOM 없는 UTF-8로 저장합니다. 엑셀에서 한글이 깨져 보이면 엑셀의 **데이터 → 텍스트/CSV 가져오기**에서 인코딩을 UTF-8로 골라 여세요.

### import 오류 처리 정책 (부분 저장 / 롤백 / 복구 기준)

import는 **"먼저 전부 검사하고, 저장은 한 번에"** 합니다.

```
1단계  모든 행 검증 (저장하지 않음)
         ├ 파일 자체 오류 → 즉시 중단, 아무것도 저장 안 함
         └ 잘못된 행 발견 → 목록에 기록하고 계속 검사
2단계  저장 여부 결정
         ├ 잘못된 행 있음 + 기본       → 전체 취소 (0건 저장, exit 1)
         └ 잘못된 행 없음 또는 -skip-errors → 올바른 행을 한 번에 저장 (원자적)
3단계  -skip-errors 로 건너뛴 행이 있으면 <원본이름>.rejected.csv 생성
```

**① 오류 종류별 처리 기준**

| 종류 | 예시 | 처리 | 저장 결과 |
| --- | --- | --- | --- |
| 파일 자체 오류 | 파일 없음, 필수 컬럼(헤더) 누락, 빈 파일, UTF-8 아님, 따옴표가 깨진 CSV | **즉시 중단** | 0건 (exit 1) |
| 행 단위 오류 (기본) | 날짜 형식, 0 이하 금액, 잘못된 type, 없는 카테고리 | 끝까지 검사해 **모든 오류를 보여준 뒤 전체 취소** | 0건 (exit 1) |
| 행 단위 오류 (`-skip-errors`) | 위와 같음 | 잘못된 행만 건너뛰고 나머지 저장 | 올바른 행만 (exit 0) |
| 저장 도중 중단 | Ctrl+C, 디스크 가득 참 | **롤백**: 임시 파일을 지우고 원본 유지 | 0건 |

**② 왜 기본값이 "전체 취소"인가**
- 일부만 저장되면 사용자가 **어디까지 들어갔는지** 알기 어렵습니다. 그 상태에서 고친 파일을 다시 넣으면 앞부분이 **중복 저장**됩니다.
- 전체 취소 상태에서는 데이터가 import 전과 똑같으므로, **원본 CSV를 고쳐서 그대로 다시 실행**하면 됩니다.
- 대량 이관처럼 "되는 것부터 넣고 싶을 때"만 `-skip-errors`로 부분 저장을 선택합니다.

**③ 롤백 방식**
저장할 때는 기존 `transactions.jsonl`을 임시 파일(`.tmp`)로 복사하고, 새 행을 덧붙인 뒤 `os.replace`로 원본과 바꿉니다.
교체 전에 오류가 나면 임시 파일만 지웁니다. 그래서 결과는 **전부 저장되거나 하나도 저장되지 않거나** 둘 중 하나입니다.
(테스트: 3번째 행을 저장하던 중 Ctrl+C를 발생시켜도 원본은 바이트 단위로 그대로였고, 임시 파일도 남지 않았습니다.)

**④ 복구 방법**

| 상황 | 할 일 |
| --- | --- |
| 기본 모드에서 취소됨 | 화면에 나온 행 번호(예: `8행`)를 원본 CSV에서 고치고 **같은 명령을 다시 실행** |
| `-skip-errors`로 일부 저장됨 | `sample.rejected.csv`를 열어 `error` 열을 보고 값을 고친 뒤 **이 파일만** import. 원본을 다시 넣으면 중복됨 |
| 잘못 import한 것을 되돌리고 싶음 | import 전에 `backup`을 실행해 두고, 문제가 생기면 `data/backups/<시각>/`의 파일 4개를 `data/`로 복사 |

**rejected 파일로 깨진 행 복구하기 (전체 과정)**
```
# 1) 올바른 행만 먼저 저장
$ python -m budget_app import -from sample.csv -skip-errors
  [잘못된 행] 8행: 금액은 0보다 커야 합니다: -500
  [잘못된 행] 9행: 등록되지 않은 카테고리입니다: 'unknown' (먼저 category add unknown)
[완료] 전체 8행 중 6건 저장, 2건 건너뜀
[안내] 건너뛴 행은 sample.rejected.csv 에 저장했습니다. 고친 뒤 이 파일만 다시 import 하세요. (원본을 다시 넣으면 중복됩니다)

# 2) 건너뛴 행 확인 (원래 열 + error 열)
$ cat sample.rejected.csv
date,type,category,amount,memo,tags,error
2026-12-08,expense,food,-500,잘못된 금액,,금액은 0보다 커야 합니다: -500
2026-12-09,expense,unknown,1000,없는 카테고리,,등록되지 않은 카테고리입니다: 'unknown' (먼저 category add unknown)

# 3) error 열을 보고 값 고치기: -500 → 500, unknown → etc
#    (카테고리가 정말 필요하면 category add unknown 으로 등록해도 됨)
#    error 열은 지우지 않아도 됩니다. import 할 때 무시합니다.

# 4) 고친 rejected 파일만 import
$ python -m budget_app import -from sample.rejected.csv
[완료] 전체 2행 중 2건 저장, 0건 건너뜀
```
결과적으로 8행이 모두 한 번씩만 저장됩니다. 4)에서 원본 `sample.csv`를 다시 넣으면 1)에서 저장한 6건이 중복되니 주의하세요.

**⑤ 알려진 한계**
- **중복을 검사하지 않습니다.** 같은 CSV를 두 번 import하면 두 번 저장됩니다.
- 오류가 많으면 화면에는 처음 20건만 보여주고 나머지는 개수만 표시합니다. 전체 목록은 `-skip-errors`의 rejected 파일에서 확인할 수 있습니다.
- 행 번호는 "헤더를 1행으로 센 데이터 순서"입니다. 메모 안에 줄바꿈이 있는 행이 있으면 엑셀의 줄 번호와 다를 수 있습니다.

## 7. 설계 포인트

### 제너레이터 스트리밍

파일을 한 줄씩 `yield`하므로 큰 파일도 메모리에 전부 올리지 않습니다. (10만 건에서 메모리 증가 약 1 MB, 8장 참고)

**`yield`를 쓰는 곳**

| 파일 | 함수 | 한 번에 넘겨주는 것 | 쓰는 곳 |
| --- | --- | --- | --- |
| `storage.py` | `JsonlFile.read_rows()` | JSONL 한 줄 → `dict` | 모든 읽기의 출발점 |
| `storage.py` | `TransactionRepository.read_all()` | `dict` → `Transaction` | list, search, summary, find |
| `storage.py` | `replace()` 안의 `rows()` | 수정/삭제를 반영한 거래 | update, delete |
| `service.py` | `filter()` | 조건을 통과한 거래 | search, summary, export, category remove |
| `service.py` | `_rename_category()` | 카테고리를 바꾼 거래 | category remove -replace |
| `service.py` | `read_csv()` | CSV 한 행 → `(행 번호, dict)` | import 검증, import 저장 |
| `service.py` | `import_csv()` 안의 `valid_transactions()` | 검증을 통과한 거래 | import 저장 |

이 함수들은 서로 이어져서, 데이터가 한 건씩 흘러갑니다.
```
read_rows() → read_all() → filter() → heapq.nlargest(10)   # list -limit 10: 메모리에 10건만
read_rows() → read_all() → filter() → csv.writer           # export: 읽는 대로 바로 씀
read_rows() → read_all() → rows()   → write_rows()          # update/delete: 읽는 대로 임시 파일에 씀
```
예외: `search`에 `-limit`이 없으면 최신순 정렬을 위해 결과를 리스트로 모읍니다 (8장 병목 6).

**리스트 + return과 비교**

같은 파일을 두 방식으로 읽는 코드입니다.
```python
# 리스트 + return: 전부 모은 뒤 한 번에 돌려줌
def read_all_list(path):
    result = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            result.append(Transaction.from_dict(json.loads(line)))
    return result                         # 10만 건이 모두 메모리에 있는 상태

# yield: 하나 만들 때마다 바로 넘겨줌 (이 앱의 방식)
def read_all(self):
    for row in self.read_rows():
        yield Transaction.from_dict(row)  # 하나 넘기고 여기서 멈춤
```

| 기준 | 리스트 + return | yield (제너레이터) |
| --- | --- | --- |
| 돌려주는 시점 | 파일을 끝까지 읽어 리스트를 다 채운 뒤 한 번에 | 한 건 만들 때마다 바로 하나씩 |
| 메모리에 있는 것 | 전체 건수만큼의 객체 | 지금 처리 중인 한 건 |
| 최대 메모리 (10만 건 실측) | **46.4 MB** (건수에 비례해 늘어남) | **약 0.04 MB** (건수가 늘어도 거의 그대로) |
| 첫 결과가 나오기까지 | **1,261 ms** (전부 읽어야 시작) | **0.3 ms** (첫 줄을 읽자마자) |
| 앞 10건만 필요할 때 | 1,363 ms · 46.4 MB (필요 없는 99,990건도 다 읽음) | 0.5 ms · 0.04 MB (`break`하면 10줄만 읽고 끝) |
| 전체를 다 처리하는 시간 | 1.32초 | 1.15초 (거의 같음. 차이는 시간이 아니라 메모리) |
| 다시 쓰기 | 여러 번 반복, `len()`, `[0]`, 정렬 가능 | 한 번 순회하면 끝. `len()`, `[0]` 불가 |
| 어울리는 경우 | 작은 데이터, 여러 번 읽거나 정렬해야 할 때 | 큰 파일을 한 번 훑으며 거르거나 합계를 낼 때 |

> 측정: 10만 건(13 MB) `transactions.jsonl`을 두 방식으로 읽어 금액을 더하며 `tracemalloc`으로 최대 메모리를, `time.perf_counter`로 시간을 쟀습니다.
> 메모리 측정 도구를 켠 상태라 시간은 실제보다 조금 느리게 나오며, 두 방식을 비교하는 용도입니다.

이 앱도 둘을 구분해서 씁니다. 커질 수 있는 거래 파일은 `yield`로 읽고, 몇 줄뿐인 카테고리 목록은 `names()`가 리스트로 돌려줍니다.

### 원자적 저장

update/delete/category remove/import는 `*.tmp` 임시 파일에 모두 쓴 뒤 `os.replace`로 한 번에 교체합니다.
쓰는 도중에 오류가 나도 원본 파일은 손상되지 않습니다.

### 데코레이터로 공통 관심사 분리

| 데코레이터 | 역할 | 적용 대상 |
| --- | --- | --- |
| `@handle_errors` | 모든 예외를 "원인 + 힌트"와 종료 코드(0/1/130)로 바꿈 | `main()` |
| `@timer` | 처리 시간 출력 | `summary`, `import`, `export` |

**분리한 이유**
- **중복 제거:** 예외 처리와 시간 측정은 기능과 상관없이 여러 명령에 똑같이 필요합니다. 명령 함수마다 `try/except`와 시간 계산을 쓰면 같은 코드가 반복됩니다.
- **빠뜨림 방지:** `@handle_errors`를 `main()` 한 곳에 붙이면 어느 계층에서 난 예외든 위로 올라와 여기서 잡힙니다. 명령을 새로 추가해도 스택트레이스가 노출될 일이 없습니다.
- **계층 책임 유지:** 서비스와 저장소는 문제가 생기면 `raise AppError(원인, 힌트)`만 하면 됩니다. 출력(`print`)과 종료 코드는 몰라도 됩니다.
- **한 곳에서 수정:** 오류 출력 형식이나 종료 코드 규칙을 바꿀 때 `decorators.py`만 고칩니다.

**`@wraps(func)`를 붙이는 이유**

데코레이터를 붙이면 원래 함수 자리에 `wrapper`가 들어갑니다. 그냥 두면 함수 이름이 `wrapper`로 바뀌고 설명(docstring)도 사라집니다.
`functools.wraps`는 원래 함수의 이름, 설명, 모듈 정보를 `wrapper`에 복사해 주는 데코레이터입니다. 그래서 감싼 뒤에도 겉으로는 원래 함수처럼 보이고, 원래 함수는 `__wrapped__`로 꺼낼 수 있습니다.

```python
def timer(func):
    @wraps(func)                   # func 의 정보를 wrapper 에 복사
    def wrapper(*args, **kwargs):
        ...
    return wrapper
```

| 확인한 값 | `@wraps` 없음 | `@wraps` 있음 |
| --- | --- | --- |
| `함수.__name__` | `wrapper` | `cmd_import` |
| `함수.__doc__` (설명) | `None` | CSV 거래를 일괄 등록한다. |
| `함수.__wrapped__` | 없음 | 원래 함수 |

(같은 데코레이터를 `@wraps` 없이/있이 만들어 실제로 실행한 결과입니다.)
이름이 바뀌면 오류 메시지, 로그, `help()`, 디버거에서 어떤 함수인지 알기 어렵고, 데코레이터가 여러 개면 전부 `wrapper`로 보입니다. 그래서 `handle_errors`와 `timer` 모두 `@wraps(func)`를 붙였습니다.

> 과제 문구의 공통 관심사(로그/예외/시간 측정) 중 **예외 처리와 시간 측정**을 데코레이터로 구현했습니다. 로그는 따로 구현하지 않았습니다.
> 필요하면 같은 모양의 `@log` 데코레이터를 만들어 `main()`에 붙이면, 실행한 명령과 종료 코드를 파일에 남길 수 있습니다.

```python
# 데코레이터가 없다면: 명령마다 반복
def cmd_export(svc, args):
    start = time.perf_counter()
    try:
        ...                                # 실제 기능
    except ValueError as e:
        print(f"[오류] {e}")
        return 1
    print(f"(처리 시간: {time.perf_counter() - start:.3f}초)")

# 지금: 기능 코드만 남음
@timer
def cmd_export(svc, args):
    count = svc.export_csv(Path(args.out), args.month, args.start, args.end)
    print(f"[완료] {count}건을 {args.out} 에 저장했습니다.")
```

### 타입 힌트

**타입 힌트란** 변수, 매개변수, 반환값이 어떤 타입이어야 하는지 코드에 적어 두는 표시입니다.
콜론(`:`) 뒤에 타입을, 화살표(`->`) 뒤에 반환 타입을 씁니다.

```python
def summary(self, month: str, top: int = 3) -> MonthSummary:
#                   ↑ 매개변수: 타입   ↑ 기본값도 함께    ↑ -> 반환 타입
    income: int = 0                  # 변수: 타입 = 값
```

| 쓰는 법 | 뜻 | 이 앱의 예 |
| --- | --- | --- |
| `x: str` | 문자열 | `month: str` |
| `-> int` | 정수를 돌려줌 | `next_id() -> int` |
| `-> None` | 돌려주는 값이 없음 | `append(tx) -> None` |
| `list[str]`, `dict[str, int]` | 안에 든 것의 타입까지 | `tags: list[str]` |
| `int \| None` | 정수 또는 없음 (Python 3.10부터) | `budget: int \| None` |
| `tuple[str, int]` | 정해진 개수와 순서의 묶음 | `set_budget() -> tuple[str, int]` |
| `Iterator[X]` | 하나씩 내보내는 것 (제너레이터) | `read_rows() -> Iterator[dict]` |
| `Callable[[str], T]` | 문자열을 받아 T를 돌려주는 함수 | `ask(label, check)` |
| 클래스 이름 | 그 클래스의 객체 | `-> MonthSummary` |

**타입 힌트는 실행을 막지 않습니다.** 파이썬은 힌트와 다른 값이 들어와도 그대로 실행하고, 힌트는 함수의 `__annotations__`에 기록만 합니다.
계약을 지키는지는 편집기와 mypy 같은 검사 도구가 **실행 전에** 확인합니다. 그래서 "입출력 계약"이라고 부릅니다.

```python
def f(month: str, top: int = 3) -> dict:
    return {}

f(12, "x")            # str 자리에 12, int 자리에 "x" → 그래도 실행됨
f.__annotations__     # {'month': <class 'str'>, 'top': <class 'int'>, 'return': <class 'dict'>}
```

**이 앱에서 얻는 이점:** 함수 정의만 보고 무엇을 받고 무엇을 돌려주는지 알 수 있고, 편집기가 잘못된 사용을 미리 알려줍니다.

| 함수 | 타입 힌트로 알 수 있는 것 |
| --- | --- |
| `summary(self, month: str, top: int = 3) -> MonthSummary` | 결과에서 `.income`, `.expense`, `.balance`를 이름으로 꺼내 쓸 수 있음 |
| `BudgetStore.get(self, month: str) -> int \| None` | 예산이 없으면 `None` → 쓰기 전에 `if s.budget:` 확인이 필요함 |
| `import_csv(self, path: Path, skip_errors: bool = False) -> ImportResult` | 결과에 `total`, `saved`, `errors`, `aborted`, `rejected_file`이 있음 |
| `read_rows(self) -> Iterator[dict]` | 리스트가 아니라 하나씩 나옴 → `len()`이나 `[0]`을 쓸 수 없고 한 번만 순회 가능 |
| `replace(self, tx_id: int, new: Transaction \| None) -> None` | `None`을 넘기면 삭제, 객체를 넘기면 수정 |
| `ask(label: str, check: Callable[[str], T]) -> T` | "문자열을 받아 T를 돌려주는 검증 함수"를 넘기면 그 T가 반환됨 (`check_amount` → `int`) |

**실제로 도움이 된 예:** import 정책을 추가하면서 반환값이 2개에서 5개로 늘었습니다.
```python
# 이전: 순서를 외워야 함
def import_csv(self, path: Path) -> tuple[int, list[str]]: ...
ok, errors = svc.import_csv(path)

# 지금: 필드 이름이 곧 설명, 편집기 자동 완성 가능
def import_csv(self, path: Path, skip_errors: bool = False) -> ImportResult: ...
result = svc.import_csv(path, skip_errors)
if result.aborted: ...
```

**타입 검사 도구(mypy)로 확인**

타입 힌트를 적어 두면 `mypy` 같은 검사 도구가 코드를 실행하지 않고도 계약 위반을 찾아냅니다.
(검사용 도구라서 `pip install mypy`가 필요하지만, 앱 실행에는 필요 없습니다.)

① 일부러 틀린 코드를 검사하면 5가지 실수를 모두 찾습니다. 오타에는 고칠 이름까지 알려줍니다.
```python
s = svc.summary(12)                        # 월을 숫자로 넘김
print(s.incom)                             # 필드 이름 오타
total = svc.budgets.get("2026-12") + 1000  # None 일 수 있음
print(len(svc.transactions.read_rows()))   # 제너레이터에 len()
ok, errors = svc.import_csv(Path("a.csv")) # 예전 튜플처럼 사용
```
```
error: Argument 1 to "summary" of "BudgetService" has incompatible type "int"; expected "str"
error: "MonthSummary" has no attribute "incom"; maybe "income"?
error: Unsupported operand types for + ("None" and "int")
error: Argument 1 to "len" has incompatible type "Iterator[dict[Any, Any]]"; expected "Sized"
error: "ImportResult" object is not iterable
```

② 이 앱 코드를 검사했더니, 실행은 잘 되지만 약속(타입)과 실제가 다른 곳이 **4군데** 나와서 고쳤습니다.

| 위치 | 문제 | 고친 내용 |
| --- | --- | --- |
| `cli.py` → `service.add()` | 대화형 입력은 `check_amount`를 거친 **정수**를 넘기는데, `amount`는 `str`로만 약속됨 | `amount: str \| int` |
| `service.add()`, `update()` | `**fields`로 dict를 통째로 풀어 넘겨서, 어떤 값이 어느 매개변수로 가는지 보장되지 않음 (2곳) | 매개변수를 이름대로 하나씩 넘김 |
| `cli.py` `Parser.error()` | 항상 프로그램을 끝내는 함수인데 반환 타입이 `None` | `-> NoReturn` |

```
$ python -m mypy budget_app      # 고친 뒤
Success: no issues found in 8 source files
```

## 8. 대용량 데이터(10만 건) 성능 분석
 
### 측정 조건
- 거래 **100,000건** (`transactions.jsonl` 약 13 MB), 2026년 1~12월에 고르게 분포
- 2코어 Linux, Python 3.13. 시간은 프로그램 시작부터 끝까지, 메모리는 프로세스 최대 사용량
- 참고: 데이터가 없을 때도 파이썬 실행 자체에 **0.05초, 17.1 MB**가 듭니다.
 
### 측정 결과
 
| 명령 | 시간 | 최대 메모리 | 동작 |
| --- | --- | --- | --- |
| `list -limit 10` | 0.32초 | 17.5 MB | 전체 1회 읽기, 10건만 보관 |
| `search -category food -from ... -to ...` | 0.33초 | 18.5 MB | 전체 1회 읽기 |
| `summary -month 2026-06` | 0.32초 | 18.0 MB | 전체 1회 읽기, 합계만 보관 |
| `export -month 2026-06` | 0.32초 | 17.7 MB | 전체 1회 읽기, 바로 파일에 씀 |
| `search -type expense` (결과 약 9만 건) | 1.27초 | **69.8 MB** | 결과 전체를 정렬하려고 메모리에 올림 |
| `update` / `delete` | 0.93~0.96초 | 17.8 MB | id 찾기 1회 + 전체 다시 쓰기 1회 |
| `category remove -replace` | 1.12초 | 17.6 MB | 사용 건수 세기 1회 + 전체 다시 쓰기 1회 |
| `import` (10만 건) | 4.44초 → **2.22초** | 17.5 MB | 개선 전: 행마다 카테고리 파일 읽기 + 1줄씩 쓰기 / 개선 후: 검증 1회 + 저장 1회 (CSV 2번 읽음) |
 
**잘 된 점:** 제너레이터 덕분에 파일이 13 MB여도 대부분의 명령에서 메모리 증가가 **1 MB 안팎**입니다.
데이터가 10배(100만 건)로 늘어도 메모리는 거의 그대로이고, 시간만 약 10배 늘어납니다.
 
### 병목 분석
 
| # | 병목 | 원인 | 영향 |
| --- | --- | --- | --- |
| 1 | 모든 명령이 **파일 전체를 읽음** | 날짜나 id로 바로 찾아갈 방법(인덱스)이 없음 | 건수에 비례해 느려짐 (O(n)) |
| 2 | 읽기 시간의 대부분이 **JSON 파싱** | 모든 줄을 `json.loads` 함 | 줄 읽기만 하면 0.02초, 파싱까지 하면 0.28초 (**약 14배**) |
| 3 | `import`가 가장 느림 | 행마다 ① `categories.jsonl`을 다시 읽고 ② 파일을 열고 닫으며 1줄씩 씀 | 10만 건에 4.4초 (개선 전) |
| 4 | `add`가 매번 전체를 읽음 | `next_id()`가 가장 큰 id를 찾으려고 전체를 읽음 | 1건 추가에 0.27초 |
| 5 | `update`/`delete`는 전체를 다시 씀 | JSONL은 중간 한 줄만 고칠 수 없음. 게다가 `find` 때문에 전체를 2번 읽음 | 1건 수정에 약 1초 |
| 6 | 결과가 많은 `search`는 메모리 증가 | `-limit`이 없으면 최신순 정렬을 위해 결과 전체를 리스트로 만듦 | 9만 건이면 약 52 MB 증가 |
 
### 개선 방안
 
| 병목 | 개선 방안 | 기대 효과 (근거) | 난이도 |
| --- | --- | --- | --- |
| 2 | **문자열 사전 필터:** 기간 조건이 있으면 `'"date": "2026-06-' in line`처럼 문자열로 먼저 거르고, 통과한 줄만 `json.loads` | 6월 요약 기준 0.28초 → **0.06초** (실험으로 확인) | 쉬움 |
| 3 | **배치 처리 (적용 완료):** 카테고리 목록은 시작할 때 1번만 읽고 `set`으로 검사, 파일은 1번만 열어서 한꺼번에 씀 | 4.44초 → **2.22초** (검증 단계가 추가됐는데도 절반으로 줄어듦) | 쉬움 |
| 4 | **마지막 줄에서 id 읽기:** id는 항상 증가하는 순서로 append되므로 파일 끝 몇 KB만 읽음 | 0.27초 → **0.06ms** (실험으로 확인) | 쉬움 |
| 5 | `find` 없이 다시 쓰면서 찾았는지만 표시 → 읽기 2회를 1회로. 여러 건 수정은 한 번의 재작성으로 묶음 | update/delete 시간 약 30% 감소 예상 | 보통 |
| 6 | `search` 기본 `-limit` 값 지정, 또는 결과를 파일 순서대로 바로 출력하는 옵션 추가 | 메모리를 항상 N건 수준으로 유지 | 쉬움 |
| 1 | **인덱스 파일:** `{월: 시작 바이트 위치}`, `{id: 바이트 위치}`를 별도 파일에 저장하고 `f.seek()`로 바로 이동 | 월 요약은 그 달 데이터만 읽음 (약 1/12), id 찾기는 거의 즉시 | 어려움 (수정할 때마다 인덱스도 갱신해야 함) |
| 1 | **월별 파일 분할:** `transactions/2026-06.jsonl`처럼 나눠 저장 | 월 단위 명령은 한 파일만 읽고, 수정해도 그 달 파일만 다시 씀 | 보통 |
| - | **병렬 처리:** `multiprocessing`으로 파일을 구간별로 나눠 집계 | 2코어 환경에서 이론상 최대 약 2배. 프로세스를 띄우는 비용이 있어 10만 건 규모에서는 효과가 작음 | 어려움 |
| - | **SQLite (`sqlite3`, 표준 라이브러리):** 인덱스, 부분 수정, 트랜잭션을 DB가 대신 처리 | 100만 건 이상이면 가장 현실적인 선택 | 보통 (과제의 "JSONL/CSV 저장" 조건 밖) |
 
### 개선 우선순위와 실행 순서

기준: **① 효과가 크고 ② 코드 변경이 작고 ③ 데이터 형식을 바꾸지 않는 것**부터 합니다.

| 순서 | 개선 | 병목 | 대상 명령 | 왜 이 순서인가 | 상태 |
| --- | --- | --- | --- | --- | --- |
| 1 | import 배치 처리 | 3 | import | 가장 느린 명령 (4.4초) | **완료** (2.22초) |
| 2 | 마지막 줄에서 id 읽기 | 4 | add, import | 함수 하나(`next_id`)만 고치면 됨, 효과 0.27초 → 0.06ms | 다음 작업 |
| 3 | 문자열 사전 필터 | 2 | summary, export, 기간 search | `filter()` 한 곳만 고치면 됨, 6월 요약 0.28초 → 0.06초 (약 4.7배) | |
| 4 | search 기본 `-limit` | 6 | search | 옵션 기본값만 바꾸면 됨. 단, 출력 건수가 줄어드는 동작 변화라 사용자 안내 필요 | |
| 5 | update/delete 읽기 1회로 | 5 | update, delete, category remove | 효과(약 30%)에 비해 `find`/`replace` 구조를 바꿔야 함 | |
| 6 | 월별 파일 분할 또는 인덱스 | 1 | 전체 | 저장 형식이 바뀌어 기존 데이터 이전 작업이 필요 | 100만 건 이상일 때 검토 |
| 7 | SQLite 전환 | 1, 5 | 전체 | 과제 조건(JSONL/CSV 저장) 밖 | 과제 범위 밖 |

1~3까지 적용하면 기간 조건이 있는 명령(`summary`, `export`, 기간 `search`)과 `add`는 10만 건에서 **0.1초 안팎**이 될 것으로 예상합니다.
조건이 없는 `list`는 여전히 전체를 파싱해야 하므로 그대로입니다. 병렬 처리는 2코어 환경에서 효과가 작아 순서에 넣지 않았습니다.
 
### 현재 구조의 한계
- **동시 실행 불가:** 두 프로그램이 동시에 `update`하면 나중에 끝난 쪽이 먼저 끝난 쪽의 변경을 덮어씁니다.
  파일 잠금 기능이 없기 때문이며, 1인용 콘솔 앱이라는 전제에서만 안전합니다.
- **수정 비용이 데이터 크기에 비례:** 한 건만 고쳐도 전체 파일을 다시 쓰므로, 파일 크기만큼의 디스크 여유 공간이 필요합니다.
- **id 순서 가정:** "마지막 줄 = 최대 id" 개선안은 파일을 손으로 편집해 줄 순서를 바꾸지 않는다는 전제가 필요합니다.

## 9. 보너스 과제

| 보너스 과제 | 상태 | 구현 위치 |
| --- | --- | --- |
| 백업 기능 | **구현** | `backup` 명령 · `service.py` `backup()` |
| 반복 내역 기능 | **구현** | `recurring` 명령 · `service.py` `apply_rules()` |
| 출력 포맷 테이블 정렬 | **구현** | `formatter.py` |
| 저장 원자성 강화 | **구현** | `storage.py` `write_rows()` |

### 백업 기능 (구현)

`backup`을 실행하면 실행한 시각으로 폴더를 만들고, 데이터 파일 4개를 복사합니다.

```python
def backup(self) -> Path:
    folder = self.data_dir / "backups" / datetime.now().strftime("%Y%m%d_%H%M%S")
    folder.mkdir(parents=True, exist_ok=True)
    for store in (self.transactions, self.categories, self.budgets, self.recurring):
        shutil.copy2(store.path, folder)
    return folder
```
- **파일 처리:** `strftime`으로 `20261218_114215` 같은 이름을 만들고, `Path`로 폴더를 만들고, `shutil.copy2`로 내용과 수정 시각까지 복사합니다.
- **운영 안전장치:** 복원은 백업 폴더의 4개 파일을 `data/`로 다시 복사하면 됩니다 (5장 "백업에서 복원하는 방법").
  원자적 저장이 **한 번의 저장 실패**를 막는다면, 백업은 **사람의 실수**(잘못 삭제, 잘못 import)를 되돌리는 장치입니다.
- 과제 문구는 "타임스탬프가 포함된 백업 **파일**"이지만, 이 앱은 타임스탬프 **폴더** 안에 원래 이름 그대로 저장합니다. 복원할 때 이름을 바꾸지 않고 그대로 복사할 수 있게 하기 위해서입니다.

### 반복 내역 기능 (구현)

월급, 월세처럼 매달 반복되는 내역을 **규칙**으로 등록해 두고, `recurring apply -month YYYY-MM`으로 그 달의 거래를 한 번에 만듭니다.

| 명령 | 하는 일 |
| --- | --- |
| `recurring add` | 규칙 등록 (대화형: 매월 며칠, 타입, 카테고리, 금액, 메모, 태그) |
| `recurring list` | 규칙 목록 (날짜순) |
| `recurring remove -id N` | 규칙 삭제 (이미 만든 거래는 그대로 남음) |
| `recurring apply -month YYYY-MM` | 그 달의 거래 생성 |

**규칙 기반 데이터 생성 (service.py)**
```python
def apply_rules(self, month: str) -> ApplyResult:
    month = check_month(month)
    rules = self.list_rules()
    if not rules:
        raise AppError("등록된 반복 내역이 없습니다.", "먼저 recurring add 로 규칙을 등록하세요.")

    year, mon = int(month[:4]), int(month[5:7])
    last_day = calendar.monthrange(year, mon)[1]          # 그 달의 마지막 날 (28~31)
    done = {tx.rule_id for tx in self.filter(*month_range(month)) if tx.rule_id is not None}
    known = set(self.categories.names())
    ids = itertools.count(self.transactions.next_id())

    created, skipped, adjusted = [], [], []
    for rule in rules:
        if rule.id in done:                               # ② 이미 만든 달
            skipped.append(f"규칙 {rule.id} (...): {month}에 이미 생성됨")
            continue
        if rule.category not in known:                    # ③ 카테고리 삭제됨
            skipped.append(f"규칙 {rule.id} (...): 카테고리 '{rule.category}' 가 삭제되어 만들 수 없음")
            continue
        day = min(rule.day, last_day)                     # ① 31일 → 그 달 마지막 날
        if day != rule.day:
            adjusted.append(f"규칙 {rule.id} (...): {rule.day}일 → {month}-{day:02d} (그 달의 마지막 날)")
        tx = self.make_transaction(next(ids), f"{month}-{day:02d}", rule.type, rule.category,
                                   rule.amount, rule.memo, ",".join(rule.tags), known)
        tx.rule_id = rule.id                              # 어느 규칙에서 나왔는지 기록
        created.append(tx)

    if created:
        self.transactions.append_many(created)            # 원자적으로 한 번에 저장
    return ApplyResult(month, created, skipped, adjusted)
```
- 규칙(`RecurringRule`)과 결과(`ApplyResult`)는 다른 모델처럼 dataclass로 정의했습니다.
- 거래는 기존 `make_transaction()`을 거쳐 같은 검증을 받고, 기존 `append_many()`로 저장해서 **저장 원자성도 그대로** 적용됩니다.

**예외 처리 (직접 실행해 확인한 결과)**

| 상황 | 처리 | 실행 결과 |
| --- | --- | --- |
| ① 31일 규칙을 2월에 적용 | `calendar.monthrange`로 그 달의 마지막 날로 맞춤 | `[날짜 조정] 규칙 2 (월세): 31일 → 2027-02-28 (그 달의 마지막 날)` |
| ② 같은 달에 다시 적용 | 거래의 `rule_id`로 이미 만든 규칙을 찾아 건너뜀. 금액을 `update`로 고친 거래도 `rule_id`가 유지돼서 중복되지 않음 | `[건너뜀] 규칙 1 (월급): 2027-02에 이미 생성됨` |
| ③ 규칙의 카테고리가 삭제됨 | 그 규칙만 건너뛰고 나머지는 생성 | `[건너뜀] 규칙 3 (교통카드): 카테고리 'transport' 가 삭제되어 만들 수 없음` |
| 32일 등 없는 날짜로 등록 | `check_day()`가 1~31만 허용, 다시 입력 요구 | `-> 날짜(일)는 1~31 사이여야 합니다: 32 다시 입력하세요.` |
| 규칙 없이 apply | 오류 + 힌트, 종료 코드 1 | `[오류] 등록된 반복 내역이 없습니다.` / `[힌트] 먼저 recurring add 로 규칙을 등록하세요.` |
| 없는 규칙 삭제 | 오류 + 힌트, 종료 코드 1 | `[오류] id 99 인 반복 내역이 없습니다.` |

```
$ python -m budget_app recurring apply -month 2027-02      # 같은 달 두 번째 실행
  [건너뜀] 규칙 3 (교통카드): 2027-02에 이미 생성됨
  [건너뜀] 규칙 1 (월급): 2027-02에 이미 생성됨
  [건너뜀] 규칙 2 (월세): 2027-02에 이미 생성됨
[완료] 2027-02: 0건 생성, 3건 건너뜀
```

**한계:** 규칙을 수정하는 명령은 없습니다. 금액이 바뀌면 `remove` 후 다시 `add`하세요. 이미 만든 거래는 규칙을 지워도 남고, 거래를 지운 뒤 다시 `apply`하면 그 규칙의 거래가 다시 만들어집니다.

### 출력 포맷 테이블 정렬 (구현)

외부 라이브러리(`tabulate`, `rich`) 없이 `unicodedata`와 문자열 정렬만으로 표를 맞춥니다.

```python
def text_width(text: str) -> int:
    """한글처럼 넓은 글자는 화면에서 2칸을 차지하므로 2로 센다."""
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)

def pad(text: str, width: int, right: bool = False) -> str:
    space = " " * max(width - text_width(text), 0)
    return space + text if right else text + space
```
```
  ID  날짜        타입     카테고리            금액  메모 [태그]
--------------------------------------------------------------------------
   5  2026-12-07  expense  food            48,000원  친구 저녁 [저녁, 모임]
   1  2026-12-01  income   salary       3,000,000원  12월 월급
```
- **콘솔 UX:** `len("날짜")`는 2지만 화면에서는 4칸이라, 그냥 `ljust()`하면 한글이 있는 줄이 밀립니다. 넓은 글자를 2칸으로 세서 맞춥니다. 금액은 오른쪽 정렬과 천 단위 쉼표(`f"{n:,}원"`)를 씁니다.
- **포맷터 분리:** 서비스는 `Transaction` 목록과 `MonthSummary`만 돌려주고, 화면 모양은 `formatter.py`가 정합니다. 컬럼 폭은 `COLUMNS` 한 곳만 고치면 됩니다.

### 저장 원자성 강화 (구현)

update/delete를 포함해 파일을 다시 쓰는 모든 작업이 `write_rows()` 하나를 거칩니다.

```python
def write_rows(self, rows, keep_existing=False) -> None:
    tmp = self.path.with_suffix(".tmp")                 # ① 임시 파일
    try:
        if keep_existing:
            shutil.copyfile(self.path, tmp)
        with open(tmp, "a" if keep_existing else "w", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")    # ② 전부 쓰기
        os.replace(tmp, self.path)                      # ③ rename 으로 교체
    except BaseException:
        tmp.unlink(missing_ok=True)                     # 실패: 임시 파일만 삭제
        raise
```

| 중간에 멈춘 시점 | 원본 파일 |
| --- | --- |
| ① ~ ② 임시 파일을 쓰는 중 | 그대로 (임시 파일만 지워짐) |
| ③ 교체 순간 | 교체가 한 번에 일어나서, 반만 바뀐 상태가 없음 |
| ③ 이후 | 새 내용으로 완전히 바뀜 |

- **rename:** `os.replace`는 이름을 바꿔 옮기는 rename입니다. `os.rename`은 Windows에서 대상 파일이 이미 있으면 오류가 나지만, `os.replace`는 모든 운영체제에서 기존 파일을 덮어씁니다.
- **파일 기반 트랜잭션:** DB 트랜잭션처럼 전부 반영되거나 하나도 반영되지 않습니다.
- **적용 범위:** 과제가 요구한 update, delete에 더해 category remove, budget set, import까지 적용했습니다.
- **근거:** import 도중 3번째 행을 저장할 때 Ctrl+C를 발생시켰더니, 원본은 바이트 단위로 그대로였고 `.tmp` 파일도 남지 않았습니다.
