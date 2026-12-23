# 용돈 장부

수입과 지출을 터미널에서 관리하는 Python 파일 기반 가계부입니다. Python 3.10 이상과 표준 라이브러리만 사용합니다.

## 실행

저장소 루트에서 실행합니다. 별도 설치 과정은 없습니다.

~~~bash
python -m budget_app -help
python -m budget_app add
python -m budget_app list -limit 10
python -m unittest discover -v
python -m scripts.demo
~~~

add는 날짜, 타입, 카테고리, 금액, 메모, 태그를 차례로 입력받습니다. 날짜는 YYYY-MM-DD, 타입은 income 또는 expense, 금액은 양수 정수입니다. 기본 카테고리는 food, transport, rent, salary, other입니다. 한글 입력이나 출력 인코딩이 맞지 않으면 Python을 UTF-8 모드로 실행합니다.

~~~bash
python -X utf8 -m budget_app add
python -m budget_app search -help
python -m budget_app -data-dir my-ledger category list
~~~

기본 저장 위치는 실행 폴더의 data입니다. -data-dir은 명령 앞이나 뒤에 지정할 수 있습니다. 옵션은 -month처럼 표기하며 --month 형태도 지원합니다. -verbose를 지정하면 시간 측정 로그를 표준 오류로 출력합니다.

## 주요 명령

~~~bash
python -m budget_app category add -name coffee
python -m budget_app category list
python -m budget_app category remove -name coffee
python -m budget_app list -limit 5
python -m budget_app search -from 2024-01-01 -to 2024-01-31 -category food -type expense -q 점심 -tag meal
python -m budget_app update -id TX-거래ID -amount 17000 -memo 점심
python -m budget_app delete -id TX-거래ID
python -m budget_app budget set -month 2024-01 -amount 500000
python -m budget_app budget get -month 2024-01
python -m budget_app summary -month 2024-01 -top 3
python -m budget_app import -from examples/import.csv
python -m budget_app export -out january.csv -month 2024-01
python -m budget_app export -out period.csv -from 2024-01-01 -to 2024-01-31
python -m budget_app backup
~~~

update는 옵션 방식입니다. ID와 바꿀 필드만 지정합니다. 검색 기간의 양 끝은 포함됩니다. list 기본 한도는 20건이며 검색은 한도를 생략하면 모든 일치 결과를 순차 출력합니다. 사용 중인 카테고리는 삭제할 수 없습니다. summary는 예산 사용률, 남은 예산과 초과 경고를 표시합니다.

## 실행 흐름 예시

거래를 추가하면 표시된 ID로 수정하거나 삭제할 수 있습니다. 다음 예시는 임시 폴더에서 전체 흐름을 실행합니다.

~~~bash
python -m scripts.demo
~~~

예산 10,000원에 지출 17,000원이 있는 달의 요약 예시입니다.

~~~text
총 수입: 0원
총 지출: 17000원
잔액: -17000원
예산: 10000원 (사용률 170.0%)
남은 예산: -7000원
[경고] 예산을 7000원 초과했습니다.
1. food 17000원
~~~

프로그램을 다시 실행하면 같은 data 폴더의 JSONL을 읽습니다. 예를 들어 add 후 터미널을 종료하고 list를 실행하면 저장한 거래 ID가 다시 표시됩니다. 다른 폴더를 지정하면 별도 장부를 사용합니다. 사용 중인 카테고리를 remove하면 거래를 보존하고 오류와 수정 안내를 출력합니다.

## 저장 파일과 안전성

| 파일 | 형식과 내용 |
| --- | --- |
| data/transactions.jsonl | 거래당 한 줄, ID·날짜·타입·카테고리·금액·메모·태그·생성 시각 |
| data/categories.jsonl | 한 줄에 카테고리 이름 |
| data/budgets.jsonl | 한 줄에 월과 양수 예산 |
| data/backups/*.zip | backup 명령으로 만든 세 파일의 시각별 사본 |

처음 실행하면 세 파일을 생성합니다. 거래는 날짜와 생성 시각, ID 기준 오름차순으로 저장합니다. 조회는 파일 끝부터 블록을 읽어 최신순으로 반환합니다. 수정과 삭제는 같은 폴더의 임시 파일에 완전히 쓴 뒤 동기화하고 교체합니다. 쓰기 중에는 잠금 파일을 사용합니다. 비정상 종료 후 잠금이 남았다면 다른 프로세스가 실행 중인지 확인한 뒤 .write.lock을 정리하세요.

## CSV 가져오기와 내보내기

UTF-8 헤더를 사용합니다. 가져오기는 UTF-8 BOM도 허용합니다. 필수 열은 date, type, category, amount이며 memo와 tags는 선택입니다. 내보내기는 항상 아래 여섯 열을 출력합니다.

| 열 | 필수 | 값 |
| --- | --- | --- |
| date | 예 | YYYY-MM-DD |
| type | 예 | income 또는 expense |
| category | 예 | 등록된 이름 |
| amount | 예 | 양수 정수 |
| memo | 아니요 | 문자열 |
| tags | 아니요 | 쉼표로 구분한 문자열, CSV 규칙에 따라 인용 |

examples/import.csv에 예제가 있습니다. 잘못된 행이 있으면 행 번호와 해결 힌트를 표시하고 기존 거래 파일은 보존합니다. 내보내기는 월 또는 시작일과 종료일이 필요하며 저장소 파일을 덮어쓰지 못합니다.

내보내기 CSV 예시입니다.

~~~csv
date,type,category,amount,memo,tags
2024-01-15,expense,food,17000,점심,meal
~~~

## 구조와 데이터 흐름

| 모듈 | 책임 |
| --- | --- |
| model.py | Entry 데이터 클래스, 날짜·금액·타입 검증 |
| storage.py | JSONL 입출력, 역방향 블록 읽기, 잠금과 원자적 교체 |
| ledger.py | 거래·카테고리·예산 업무 규칙, 검색과 CSV, 월별 집계 |
| cli.py | 명령 파싱, 대화형 입력과 결과 표시 |
| decorators.py | 공통 인자 검증, CLI 오류 변환과 실행 시간 측정 |
| errors.py | 원인과 해결 힌트를 담는 오류 |

CLI가 입력을 읽고 Ledger가 검증과 저장을 조율합니다. Entry는 날짜와 금액 등 필드 계약을 생성 시 검증합니다. search는 Selection으로 조건을 표현하고 제너레이터가 한 건씩 반환합니다. 예를 들어 list -limit 20은 끝에서 읽다가 20건을 반환하면 중단합니다. summary는 최신순으로 읽으며 대상 월의 카테고리별 합계를 유지하고 이전 월에 도달하면 중단합니다. CLI 오류 데코레이터는 원인과 힌트를 출력합니다. 시간 측정 데코레이터는 summary와 CSV 작업에 적용합니다.

입력과 저장 흐름은 다음과 같습니다.

~~~text
CLI 입력 → validate_params 인자 검증 → Ledger 업무 규칙
         → Entry 필드 검증 → LedgerFiles 임시 파일 작성·교체 → 결과 출력
~~~

Entry는 거래 한 건의 값과 형식을 관리합니다. Ledger는 등록된 카테고리인지 확인하고 거래를 추가하며, LedgerFiles는 파일 읽기와 잠금 및 교체를 담당합니다. 예를 들어 없는 카테고리의 거래는 Ledger에서 거부하고, 파일 교체 실패는 저장 계층에서 오류로 전달합니다.

validate_params는 add, category 변경, budget 설정, summary에 적용됩니다. 예를 들어 budget set의 문자열 금액을 money로 양수 정수로 바꾸고 월을 검사한 다음 쓰기 잠금을 얻습니다. 잘못된 값이면 함수 본문을 실행하지 않습니다. cli_errors는 오류를 사용자 메시지로 바꾸고 timed는 -verbose에서 시간을 출력합니다.

## 타입힌트와 오류 처리

Entry.amount의 int와 Entry.type의 Literal은 호출 코드와 IDE에서 기대하는 값을 확인하는 데 쓰입니다. 예를 들어 문자열 금액은 money를 거쳐 int로 바뀐 뒤 Entry에 전달됩니다. Ledger.search의 반환형 Iterator[Entry]는 호출자가 거래 한 건씩 순회할 수 있음을 알려줍니다. MonthlyReport.usage는 Decimal 또는 None이므로 예산이 없을 때를 먼저 확인해야 합니다. 타입힌트는 정적 검사와 자동 완성에 도움을 주며 입력값의 실행 시 검증은 model과 validate_params가 담당합니다.

| 종료 코드 | 의미 |
| --- | --- |
| 0 | 정상 실행 또는 도움말 |
| 1 | 파일 접근·인코딩·CSV 파싱 오류, 입력 중단 |
| 2 | 명령 사용 오류, 날짜·금액·카테고리·ID 검증 오류, 손상된 JSONL |

오류는 표준 오류에 원인과 힌트로 출력합니다. tests/test_cli.py는 오류 코드와 traceback 미출력을 확인하고, tests/test_decorators.py는 잘못된 값이 저장 함수 실행 전에 차단되는지 확인합니다. 복구와 충돌 처리 방법은 [설계 및 복구 안내](docs/design-and-recovery.md)에 정리했습니다.

## 저장 형식 선택

| 기준 | JSONL | CSV |
| --- | --- | --- |
| 구조 | 거래 한 건을 객체로 표현해 태그 목록과 ID를 보존 | 표 형태에 적합하며 목록 값은 별도 규칙 필요 |
| 스트리밍 | 줄 단위로 읽고 쓰기 쉬움 | 행 단위 처리 가능, 인용된 여러 줄은 파서 필요 |
| 활용 | 내부 거래·예산·카테고리 저장에 사용 | 스프레드시트 교환용 import/export에 사용 |
| 비용 | 필드 이름 반복으로 파일 크기가 커질 수 있음 | 컬럼 구조가 고정되어 확장 시 호환 관리 필요 |

내부 저장은 필드와 태그를 자연스럽게 보존하는 JSONL을 선택했습니다. 거래 ID와 생성 시각은 내부 JSONL에 남습니다. 월별 내역을 스프레드시트에 전달할 때는 export로 필요한 기간의 CSV를 만들고, 외부에서 작성한 표는 import로 등록합니다.

## 대용량 처리

10만 건에서는 전체 거래를 리스트로 만들 때 객체가 메모리에 쌓입니다. 목록은 역방향 블록 읽기와 제너레이터를 사용하고, 월별 요약은 순차 집계합니다. 정렬된 파일에 대한 추가·수정·삭제는 임시 파일을 통해 순차 재작성하므로 쓰기 시간과 임시 디스크 사용량은 전체 거래 크기에 비례합니다. 대량 CSV는 2,048건씩 정렬 파일을 만들고 최대 16개씩 병합합니다. 이 과정에서 입력 검증이 끝나기 전 원본은 교체하지 않습니다.

측정은 다음 명령으로 재현합니다.

~~~bash
python -m scripts.benchmark --size 100000
~~~

측정 방식과 결과는 [대용량 측정 기록](docs/scale.md)을 참고하세요. tracemalloc은 Python 할당량을 측정하며 운영체제 파일 캐시는 포함하지 않습니다.

## 타입힌트 코드 예제

[scripts/type_example.py](scripts/type_example.py)는 실제 Entry와 money를 사용합니다. 다음 함수는 Entry를 받고 int를 반환합니다.

~~~python
from budget_app.model import Entry, money

def expense_amount(entry: Entry) -> int:
    return entry.amount if entry.type == "expense" else 0

entry = Entry(date="2024-01-15", type="expense", category="food", amount=money("15000"))
print(expense_amount(entry))  # 15000
# expense_amount("15000")  # 정적 검사에서 Entry 인자 타입 오류
~~~

적용 전 서명은 `def expense_amount(entry)`이며 인자가 보통 Any로 취급됩니다. 적용 후 서명은 `def expense_amount(entry: Entry) -> int`이며 문자열 호출을 정적 검사에서 탐지할 수 있습니다. Entry의 amount에 문자열을 직접 전달하는 경우도 정적 검사 대상입니다. money는 문자열을 검증하고 int로 변환합니다. 실제 조회의 반환형은 Ledger.search의 Iterator[Entry]이며, 반복문에서 각 항목의 필드 자동 완성을 지원합니다. Python 실행 시 입력값 검증은 validate_params와 Entry가 담당합니다.

~~~bash
python -m scripts.type_example
~~~

## 명령과 결과 빠른 확인

| 입력 예 | 확인할 결과 |
| --- | --- |
| add | 날짜와 금액 등을 입력한 뒤 저장 완료와 ID 표시 |
| list -limit 5 | 최신 거래 최대 5건 |
| search -category food -type expense | food 지출만 최신순 표시 |
| update -id 실제ID -amount 17000 | 수정 완료와 ID 표시 |
| delete -id 실제ID | 삭제 완료와 ID 표시 |
| category add -name coffee | 카테고리 저장 |
| category remove -name coffee | 사용하지 않으면 삭제, 거래가 있으면 수정 안내 |
| budget set -month 2024-01 -amount 10000 | 해당 월 예산 저장 |
| budget get -month 2024-01 | 저장된 예산 조회 |
| summary -month 2024-01 -top 3 | 수입·지출·잔액과 예산 사용률 및 초과 경고 |
| import -from examples/import.csv | 검증 후 가져온 건수 표시 |
| export -out january.csv -month 2024-01 | 고정된 6개 열과 내보낸 건수 표시 |
| backup | data/backups 아래 ZIP 경로 표시 |

예를 들어 budget set으로 10,000원을 저장하고 budget get으로 확인한 뒤 summary를 실행하면 지출 17,000원인 달에 170.0%와 초과 경고가 표시됩니다. 프로그램을 다시 시작해도 data/transactions.jsonl, data/categories.jsonl, data/budgets.jsonl을 다시 읽습니다. 백업은 data/backups에 저장됩니다.

카테고리 삭제가 거부되면 해당 거래를 update -id 실제ID -category other로 옮기거나 거래를 삭제한 뒤 다시 시도합니다. 다른 거래도 같은 카테고리를 사용하는지 list 또는 search로 확인하세요.

가져오기 필수 열은 date, type, category, amount입니다. 내보내기는 date, type, category, amount, memo, tags 순서로 고정합니다. 내부 JSONL은 ID와 태그 목록을 보존하고 CSV는 외부 표와 교환할 때 사용합니다.

## 오류와 종료 코드 예시

| 상황 | 메시지 예 | 종료 코드 |
| --- | --- | --- |
| 날짜 오류 | 날짜가 올바르지 않습니다. YYYY-MM-DD 형식 안내 | 2 |
| 금액 0 | 금액은 0보다 커야 합니다. 양수 정수 안내 | 2 |
| 없는 거래 ID | 거래를 찾을 수 없습니다. list에서 ID 확인 안내 | 2 |
| 사용 중인 카테고리 | 거래에서 사용 중인 카테고리입니다. 거래 수정 안내 | 2 |
| CSV 파일 접근 실패 | 파일을 처리하지 못했습니다. 경로와 권한 확인 안내 | 1 |
| 정상 실행 | 저장·조회 등 요청 결과 출력 | 0 |

CSV의 세 번째 행에 잘못된 날짜가 있으면 다음과 같이 첫 오류를 보고합니다.

~~~text
[오류] CSV 3행에서 실패했습니다. 날짜가 올바르지 않습니다.
[힌트] YYYY-MM-DD 형식으로 입력하세요.
~~~

이 경우 거래 파일은 교체되지 않습니다. 원본을 확인한 후 CSV를 수정해 다시 실행하세요. 오류 출력은 표준 오류로 전달됩니다.

## 데코레이터와 저장 순서

validate_params는 add와 budget set 등에서 날짜·월·금액 검증을 재사용합니다. cli_errors는 CLI의 도메인 오류와 파일 오류를 종료 코드 및 힌트로 바꿉니다. timed는 summary와 CSV 작업 시간을 -verbose 로그에 기록합니다.

~~~text
CLI → validate_params → LedgerFiles 잠금 → Ledger 카테고리 확인
    → Entry 검증 → 임시 파일 작성·동기화 → 원자 교체 → 잠금 해제
backup → 잠금 → 세 JSONL 파일 ZIP 작성 → 백업 교체 → 잠금 해제
~~~

add는 입력 검증 후 잠금을 얻고 잠금 안에서 카테고리를 확인합니다. 다른 쓰기가 잠금을 보유하면 재시도 안내를 출력합니다. 실패와 복구 절차는 [설계 및 복구 안내](docs/design-and-recovery.md)에 있습니다.

## 병목과 측정 결과 요약

| 병목 | 처리 방식 | 100,000건 측정 |
| --- | --- | --- |
| 전체 목록 객체 누적 | 제너레이터로 한 건씩 순회 | 전체 list 54.855 MiB, 순회 0.057 MiB |
| 최신 목록의 전체 읽기 | 끝에서 64 KiB 블록으로 읽고 limit에서 중단 | 최신 20건 0.002초, 0.150 MiB |
| 기간 검색과 월 집계 | 정렬된 날짜를 이용해 시작일 이전에 중단 | 별도 시간 측정 없음 |
| 수정과 삭제 | 임시 파일로 전체 거래를 재작성 | 쓰기 시간과 임시 공간이 파일 크기에 비례 |

수치는 [측정 기록](docs/scale.md)의 Windows Python 3.12.10 tracemalloc 결과입니다. 환경에 따라 달라집니다. 목록과 월 집계는 날짜 정렬을 활용하며 별도의 데이터베이스 색인은 없습니다.
