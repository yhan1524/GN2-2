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
| **CLI** | `argparse` | `ArgumentParser` 등 | cli | 명령과 옵션 해석, `-help` 출력 |
| | `sys` | `exit`, `stderr` | `__main__`, decorators | 종료 코드 전달, 오류를 stderr로 출력 |
| **출력** | `unicodedata` | `east_asian_width` | formatter | 한글을 2칸으로 세서 표 정렬 |
| **코드 구조** | `functools` | `wraps` | decorators | 데코레이터로 감싸도 원래 함수 이름 유지 |
| | `typing` | `Iterator`, `Iterable`, `Callable`, `TypeVar` | cli, decorators, service, storage | 타입 힌트 |

**파일별 사용 라이브러리**

| 파일 | 사용 라이브러리 |
| --- | --- |
| `__main__.py` | sys |
| `models.py` | dataclasses, datetime, pathlib |
| `storage.py` | json, os, shutil, pathlib, typing |
| `service.py` | csv, heapq, itertools, shutil, collections, datetime, pathlib, typing |
| `decorators.py` | sys, time, functools, typing |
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

## 3. 프로젝트 구조

```
budget_app/
├── models.py      # 모델: Transaction, MonthSummary, ImportResult (dataclass) + 입력 검증 함수
├── storage.py     # 저장소: JSONL 파일 읽기/쓰기 (TransactionRepository, CategoryStore, BudgetStore)
├── service.py     # 서비스: 기능 규칙 (추가/검색/요약/예산/카테고리/CSV)
├── cli.py         # CLI: 옵션 해석, 대화형 입력, 화면 출력
├── formatter.py   # 출력 포맷: 표 정렬 (한글 폭 고려)
├── decorators.py  # 데코레이터: @handle_errors (예외 처리), @timer (시간 측정)
└── __main__.py    # 진입점: python -m budget_app
```

흐름은 **CLI → Service → Storage → 파일** 순서입니다. 각 계층은 바로 아래 계층만 사용합니다.

## 4. 저장 파일 위치와 형식

- 기본 위치는 `./data`이고, `-data-dir`로 바꿀 수 있습니다. 이 옵션은 **명령 앞에** 씁니다.
  `python -m budget_app -data-dir ./mydata list`
- 저장 형식은 **JSONL**(한 줄에 JSON 객체 하나)입니다.

| 파일 | 한 줄 예시 |
| --- | --- |
| `transactions.jsonl` | `{"id": 1, "date": "2026-12-01", "type": "income", "category": "salary", "amount": 3000000, "memo": "월급", "tags": ["고정"]}` |
| `categories.jsonl` | `{"name": "food"}` |
| `budgets.jsonl` | `{"month": "2026-12", "amount": 1000000}` |

### JSONL vs CSV

| 기준 | JSONL (선택) | CSV |
| --- | --- | --- |
| 목록형 데이터 (`tags`) | `["점심", "회식"]` 리스트를 그대로 저장 | 한 칸에 `"점심,회식"`처럼 문자열로 넣고 다시 쪼개야 함 |
| 자료형 | 숫자는 숫자로 저장됨 (`amount: 4500`) | 모두 문자열이라 읽을 때마다 변환 필요 |
| 필드 추가 | 새 키를 넣어도 기존 줄을 그대로 읽을 수 있음 | 헤더와 모든 행의 열 개수를 맞춰야 함 |
| 줄 단위 처리 | 한 줄 = 한 건이라 append와 스트리밍이 쉬움 | 같음. 단, 메모에 줄바꿈이 있으면 한 건이 여러 줄로 나뉨 |
| 손상 범위 | 깨진 줄만 찾아서 고치면 됨 (줄 번호로 알려줌) | 따옴표 하나가 어긋나면 그 뒤 행 전체가 밀림 |
| 파일 크기 | 매 줄마다 키 이름이 반복돼서 더 큼 (약 1.5~2배) | 작음 |
| 사람이 보기/엑셀 | 엑셀로 바로 열 수 없음 | 엑셀로 바로 열림 |
 
**결론:** 앱 내부 저장은 **구조를 안전하게 지키는 것**이 중요해서 JSONL을 선택했습니다.
사람이 보거나 다른 프로그램과 주고받는 용도에는 CSV가 편하므로 `import`/`export`는 CSV로 제공합니다.
 
**처음 실행할 때:** 파일이 없으면 자동으로 만듭니다. 카테고리가 비어 있으면 기본 카테고리
(`food, transport, rent, salary, etc`)를 자동으로 만들고 안내 메시지를 보여줍니다. (안 A)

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
![백업](images/백업.png)
```bash
# 백업 (data/backups/YYYYMMDD_HHMMSS/ 에 3개 파일을 복사합니다)
python -m budget_app backup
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

- 엑셀에서 저장한 UTF-8(BOM) 파일도 읽을 수 있습니다.
- 위에 없는 열(예: `error`)이 있어도 무시하고 읽습니다.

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
| 잘못 import한 것을 되돌리고 싶음 | import 전에 `backup`을 실행해 두고, 문제가 생기면 `data/backups/<시각>/`의 파일 3개를 `data/`로 복사 |

**rejected 파일 예시** (원래 열 + `error` 열)
```
date,type,category,amount,memo,tags,error
2026-12-08,expense,food,-500,잘못된 금액,,금액은 0보다 커야 합니다: -500
2026-12-09,expense,unknown,1000,없는 카테고리,,등록되지 않은 카테고리입니다: 'unknown' (먼저 category add unknown)
```

**⑤ 알려진 한계**
- **중복을 검사하지 않습니다.** 같은 CSV를 두 번 import하면 두 번 저장됩니다.
- 오류가 많으면 화면에는 처음 20건만 보여주고 나머지는 개수만 표시합니다. 전체 목록은 `-skip-errors`의 rejected 파일에서 확인할 수 있습니다.
- 행 번호는 "헤더를 1행으로 센 데이터 순서"입니다. 메모 안에 줄바꿈이 있는 행이 있으면 엑셀의 줄 번호와 다를 수 있습니다.

## 7. 설계 포인트

- **제너레이터 스트리밍**: `read_rows()`가 파일을 한 줄씩 `yield`하므로 큰 파일도 메모리에 전부 올리지 않습니다.
  `list -limit N`은 `heapq.nlargest`로 최신 N건만 메모리에 유지합니다.
- **원자적 저장**: update/delete/category remove/import는 `*.tmp` 임시 파일에 모두 쓴 뒤 `os.replace`로 한 번에 교체합니다.
  쓰는 도중에 오류가 나도 원본 파일은 손상되지 않습니다.
- **데코레이터**: `@handle_errors`는 모든 예외를 "원인 + 힌트"와 종료 코드로 바꿔 줍니다.
  `@timer`는 summary/import/export의 처리 시간을 보여줍니다.
- **타입 힌트**: 예를 들어 `def summary(self, month: str, top: int = 3) -> MonthSummary` 처럼
  무엇을 받고 무엇을 돌려주는지 함수 정의만 보고도 알 수 있습니다.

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
 
**우선순위:** 쉬운 방법부터 적용합니다. ② import 배치 처리는 이미 적용했고, 나머지 ① 문자열 사전 필터와 ③ 마지막 줄 id만 적용해도 효과가 큽니다.
기간 조건이 있는 명령(`summary`, `export`, 기간 `search`)과 `add`는 10만 건에서 **0.1초 안팎**으로 줄어들 것으로 예상합니다.
조건이 없는 `list`는 여전히 전체를 파싱해야 하므로 그대로입니다.
인덱스나 파일 분할은 100만 건 이상이 되어서 이 방법으로도 부족할 때 검토합니다.
 
### 현재 구조의 한계
- **동시 실행 불가:** 두 프로그램이 동시에 `update`하면 나중에 끝난 쪽이 먼저 끝난 쪽의 변경을 덮어씁니다.
  파일 잠금 기능이 없기 때문이며, 1인용 콘솔 앱이라는 전제에서만 안전합니다.
- **수정 비용이 데이터 크기에 비례:** 한 건만 고쳐도 전체 파일을 다시 쓰므로, 파일 크기만큼의 디스크 여유 공간이 필요합니다.
- **id 순서 가정:** "마지막 줄 = 최대 id" 개선안은 파일을 손으로 편집해 줄 순서를 바꾸지 않는다는 전제가 필요합니다.