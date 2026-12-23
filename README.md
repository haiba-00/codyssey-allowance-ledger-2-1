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

## 구조와 데이터 흐름

| 모듈 | 책임 |
| --- | --- |
| model.py | Entry 데이터 클래스, 날짜·금액·타입 검증 |
| storage.py | JSONL 입출력, 역방향 블록 읽기, 잠금과 원자적 교체 |
| ledger.py | 거래·카테고리·예산 업무 규칙, 검색과 CSV, 월별 집계 |
| cli.py | 명령 파싱, 대화형 입력과 결과 표시 |
| decorators.py | CLI 오류 변환과 실행 시간 측정 |
| errors.py | 원인과 해결 힌트를 담는 오류 |

CLI가 입력을 읽고 Ledger가 검증과 저장을 조율합니다. Entry는 날짜와 금액 등 필드 계약을 생성 시 검증합니다. search는 Selection으로 조건을 표현하고 제너레이터가 한 건씩 반환합니다. 예를 들어 list -limit 20은 끝에서 읽다가 20건을 반환하면 중단합니다. summary는 전체를 순회하되 카테고리별 합계만 유지합니다. CLI 오류 데코레이터는 원인과 힌트를 출력합니다. 시간 측정 데코레이터는 summary와 CSV 작업에 적용합니다.

| 종료 코드 | 의미 |
| --- | --- |
| 0 | 정상 실행 또는 도움말 |
| 1 | 파일 입출력 오류 또는 입력 중단 |
| 2 | 잘못된 명령, 입력값, 거래 ID 등 검증 오류 |

## 저장 형식 선택

| 기준 | JSONL | CSV |
| --- | --- | --- |
| 구조 | 거래 한 건을 객체로 표현해 태그 목록과 ID를 보존 | 표 형태에 적합하며 목록 값은 별도 규칙 필요 |
| 스트리밍 | 줄 단위로 읽고 쓰기 쉬움 | 행 단위 처리 가능, 인용된 여러 줄은 파서 필요 |
| 활용 | 내부 거래·예산·카테고리 저장에 사용 | 스프레드시트 교환용 import/export에 사용 |
| 비용 | 필드 이름 반복으로 파일 크기가 커질 수 있음 | 컬럼 구조가 고정되어 확장 시 호환 관리 필요 |

내부 저장은 필드와 태그를 자연스럽게 보존하는 JSONL을 선택했습니다. 사용자가 표 계산 도구로 가져갈 수 있도록 CSV 교환도 지원합니다.

## 대용량 처리

10만 건에서는 전체 거래를 리스트로 만들 때 객체가 메모리에 쌓입니다. 목록은 역방향 블록 읽기와 제너레이터를 사용하고, 월별 요약은 순차 집계합니다. 정렬된 파일에 대한 추가·수정·삭제는 임시 파일을 통해 순차 재작성하므로 쓰기 시간과 임시 디스크 사용량은 전체 거래 크기에 비례합니다. 대량 CSV는 2,048건씩 정렬 파일을 만들고 최대 16개씩 병합합니다. 이 과정에서 입력 검증이 끝나기 전 원본은 교체하지 않습니다.

측정은 다음 명령으로 재현합니다.

~~~bash
python -m scripts.benchmark --size 100000
~~~

측정 방식과 결과는 [대용량 측정 기록](docs/scale.md)을 참고하세요. tracemalloc은 Python 할당량을 측정하며 운영체제 파일 캐시는 포함하지 않습니다.
