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

## 7. 대용량 데이터(10만 건) 성능 분석
 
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
| `import` (10만 건) | **4.44초** | 17.6 MB | 행마다 카테고리 파일 읽기 + 파일 열고 1줄 쓰기 |
 
**잘 된 점:** 제너레이터 덕분에 파일이 13 MB여도 대부분의 명령에서 메모리 증가가 **1 MB 안팎**입니다.
데이터가 10배(100만 건)로 늘어도 메모리는 거의 그대로이고, 시간만 약 10배 늘어납니다.
 
### 병목 분석
 
| # | 병목 | 원인 | 영향 |
| --- | --- | --- | --- |
| 1 | 모든 명령이 **파일 전체를 읽음** | 날짜나 id로 바로 찾아갈 방법(인덱스)이 없음 | 건수에 비례해 느려짐 (O(n)) |
| 2 | 읽기 시간의 대부분이 **JSON 파싱** | 모든 줄을 `json.loads` 함 | 줄 읽기만 하면 0.02초, 파싱까지 하면 0.28초 (**약 14배**) |
| 3 | `import`가 가장 느림 | 행마다 ① `categories.jsonl`을 다시 읽고 ② 파일을 열고 닫으며 1줄씩 씀 | 10만 건에 4.4초 |
| 4 | `add`가 매번 전체를 읽음 | `next_id()`가 가장 큰 id를 찾으려고 전체를 읽음 | 1건 추가에 0.27초 |
| 5 | `update`/`delete`는 전체를 다시 씀 | JSONL은 중간 한 줄만 고칠 수 없음. 게다가 `find` 때문에 전체를 2번 읽음 | 1건 수정에 약 1초 |
| 6 | 결과가 많은 `search`는 메모리 증가 | `-limit`이 없으면 최신순 정렬을 위해 결과 전체를 리스트로 만듦 | 9만 건이면 약 52 MB 증가 |
 
### 개선 방안
 
| 병목 | 개선 방안 | 기대 효과 (근거) | 난이도 |
| --- | --- | --- | --- |
| 2 | **문자열 사전 필터:** 기간 조건이 있으면 `'"date": "2026-06-' in line`처럼 문자열로 먼저 거르고, 통과한 줄만 `json.loads` | 6월 요약 기준 0.28초 → **0.06초** (실험으로 확인) | 쉬움 |
| 3 | **배치 처리:** 카테고리 목록은 시작할 때 1번만 읽고 `set`으로 검사, 파일은 1번만 열어서 한꺼번에 씀 | 행마다 반복하던 파일 열기와 읽기가 1번으로 줄어듦 | 쉬움 |
| 4 | **마지막 줄에서 id 읽기:** id는 항상 증가하는 순서로 append되므로 파일 끝 몇 KB만 읽음 | 0.27초 → **0.06ms** (실험으로 확인) | 쉬움 |
| 5 | `find` 없이 다시 쓰면서 찾았는지만 표시 → 읽기 2회를 1회로. 여러 건 수정은 한 번의 재작성으로 묶음 | update/delete 시간 약 30% 감소 예상 | 보통 |
| 6 | `search` 기본 `-limit` 값 지정, 또는 결과를 파일 순서대로 바로 출력하는 옵션 추가 | 메모리를 항상 N건 수준으로 유지 | 쉬움 |
| 1 | **인덱스 파일:** `{월: 시작 바이트 위치}`, `{id: 바이트 위치}`를 별도 파일에 저장하고 `f.seek()`로 바로 이동 | 월 요약은 그 달 데이터만 읽음 (약 1/12), id 찾기는 거의 즉시 | 어려움 (수정할 때마다 인덱스도 갱신해야 함) |
| 1 | **월별 파일 분할:** `transactions/2026-06.jsonl`처럼 나눠 저장 | 월 단위 명령은 한 파일만 읽고, 수정해도 그 달 파일만 다시 씀 | 보통 |
| - | **병렬 처리:** `multiprocessing`으로 파일을 구간별로 나눠 집계 | 2코어 환경에서 이론상 최대 약 2배. 프로세스를 띄우는 비용이 있어 10만 건 규모에서는 효과가 작음 | 어려움 |
| - | **SQLite (`sqlite3`, 표준 라이브러리):** 인덱스, 부분 수정, 트랜잭션을 DB가 대신 처리 | 100만 건 이상이면 가장 현실적인 선택 | 보통 (과제의 "JSONL/CSV 저장" 조건 밖) |
 
**우선순위:** 쉬운 방법부터 적용합니다. ① 문자열 사전 필터, ② import 배치 처리, ③ 마지막 줄 id만 적용해도 효과가 큽니다.
기간 조건이 있는 명령(`summary`, `export`, 기간 `search`)과 `add`는 10만 건에서 **0.1초 안팎**으로 줄어들 것으로 예상합니다.
조건이 없는 `list`는 여전히 전체를 파싱해야 하므로 그대로입니다.
인덱스나 파일 분할은 100만 건 이상이 되어서 이 방법으로도 부족할 때 검토합니다.
 
### 현재 구조의 한계
- **동시 실행 불가:** 두 프로그램이 동시에 `update`하면 나중에 끝난 쪽이 먼저 끝난 쪽의 변경을 덮어씁니다.
  파일 잠금 기능이 없기 때문이며, 1인용 콘솔 앱이라는 전제에서만 안전합니다.
- **수정 비용이 데이터 크기에 비례:** 한 건만 고쳐도 전체 파일을 다시 쓰므로, 파일 크기만큼의 디스크 여유 공간이 필요합니다.
- **id 순서 가정:** "마지막 줄 = 최대 id" 개선안은 파일을 손으로 편집해 줄 순서를 바꾸지 않는다는 전제가 필요합니다.