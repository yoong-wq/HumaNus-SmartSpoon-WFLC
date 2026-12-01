# 데이터 · Data

## 로컬 압축 파일 · Archive structure

로컬 `humannus_tremor_all.zip`에는 하위 디렉터리 없이 CSV 140개가 있다. 파일은 UTF-8로 읽을 수 있으며 일부 파일에 BOM이 있다. 아래 표의 `*` 위치에는 기록 날짜와 시각이 들어간다.

| 파일 패턴 | 개수 | 내용 |
| --- | ---: | --- |
| `bno_live_tremor_*.csv` | 133 | BNO085 단일 IMU의 손떨림 자세 기록 |
| `imu_real_stationary_*.csv` | 3 | 두 BNO085의 정지 조건 기록 |
| `imu_real_dual_rate_check_*.csv` | 1 | 두 BNO085의 수집 속도 점검 기록 |
| `imu_real_intentional_*.csv` | 1 | 두 BNO085의 의도 동작 조건 기록 |
| `imu_real_tremor_*.csv` | 1 | 두 BNO085의 떨림 조건 원본 기록 |
| `imu_real_tremor_*_pitch_processed.csv` | 1 | Pitch 측정값, 저역통과 결과와 떨림 잔차를 담은 파생 파일 |

CSV는 자세를 **Roll·Pitch 각도**로 기록한다. 이중 IMU 기록에 저장된 보고 유형은 BNO085의 `game`(Game Rotation Vector)이고, CSV에는 자세 변환 결과가 담겨 있다.

## 변수와 단위 · Variables and units

| 열 | 형식·단위 | 의미 |
| --- | --- | --- |
| `time_s` | 실수, 초(s) | 수집 시작 기준 상대 시각. 이중 IMU 파일에서는 첫 번째 센서의 읽기 시각 `t1_s`와 같다. |
| `bno1_roll_deg`, `bno1_pitch_deg` | 실수, 도(°) | 첫 번째 IMU의 Roll·Pitch 자세각 |
| `is_new` | 0 또는 1 | 단일 IMU 기록의 새 표본 표시. 1이면 새 관측, 0이면 이전 값의 반복이다. |
| `bno2_roll_deg`, `bno2_pitch_deg` | 실수, 도(°) | 이중 IMU 기록의 두 번째 IMU 자세각 |
| `bno1_is_new`, `bno2_is_new` | 0 또는 1 | 이중 IMU 기록의 센서별 새 표본 표시 |
| `t1_s`, `t2_s`, `dt_s` | 실수, 초(s) | 이중 IMU의 각 읽기 시각과 연속한 첫 번째 IMU 표본 행 사이의 시간 간격 |
| `timestamp_utc` | UTC 날짜·시각 문자열 | 이중 IMU 기록의 절대 시각 |
| `data_type`, `condition`, `report` | 문자열 | 데이터 유형, 실험 조건, 센서 보고 유형. 이중 IMU 원본에서는 `data_type`이 `real`이다. 합성 예제에서는 `data_type`을 `synthetic`으로 표시했다. |
| `measured_angle_deg`, `intent_lowpass_deg`, `estimated_tremor_deg` | 실수, 도(°) | Pitch 파생 파일의 측정 자세각, 저역통과로 추정한 의도 성분, 떨림 잔차 |

## 품질 점검과 연구 활용 · Data quality and use

- 단일 IMU CSV 133개에는 빈 필드, NaN·무한대, 중복 시각, 시간 역행이 없었다. `is_new=0`인 반복 관측은 133개 파일 모두에서 발견됐다. `is_new=1`만 남기면 29개 파일에서 0.10초를 초과하는 간격이 총 111회 발생했다. 새 관측의 평균 간격으로 구한 파일별 실효 취득률은 약 85.6–98.3 Hz였다.
- 단일 IMU 기록의 자세각은 Roll ±180°, Pitch ±90° 범위에 있었다. 인접한 새 관측 간 각 변화를 최단 원호로 계산했을 때 45°를 초과한 경우는 없었다.
- 이중 IMU CSV 6개에서는 모든 파일의 첫 행 `dt_s`가 비어 있다. 첫 행에는 직전 시각이 없다. 센서별 반복 관측은 존재했다. 가공 CSV 1개에서는 빈 값과 비유한 수치가 발견되지 않았다.
- 공개된 `wflc_predict.py`는 호환 열과 길이 조건으로 133개 단일 IMU CSV를 처리할 수 있다. 연구 원고가 보고하는 **품질검사 통과 기록 111개**는 연구용 제어 평가에 선별된 별도 집합이다. 7개는 모델별 예측 시간 교정에, 104개는 성능평가에 사용했다. 이 집계 단위는 모사 손떨림 **기록**이다. 이 저장소에는 선별된 파일 목록과 교정·평가 배정표가 포함되어 있지 않다.

## 입력 규약 · Input format

세 스크립트는 CSV를 **ZIP 안에서** 읽는다. 필요한 열은 `time_s`, `bno1_roll_deg`, `bno1_pitch_deg`, `is_new`이며, 각 데이터 행은 쉼표로 구분한다. 추가 열은 예측에 사용되지 않는다. 자세각 단위는 도, 상대 시각 단위는 초다.

| 스크립트 | 파일 선택 및 기록 조건 |
| --- | --- |
| `separate_motion.py` | 현재 작업 폴더의 `humannus_tremor_all.zip`에서 경로에 `bno_live_tremor_`가 포함된 CSV 중 정렬상 첫 파일을 읽는다. 유효 시각 차이의 중앙값으로 샘플링 주파수를 추정한다. |
| `step9_wflc_compare.py` | 같은 ZIP과 첫 파일을 사용한다. 8–28.5초의 평가 구간과 23–27초의 파형을 모두 확인하려면 약 30초의 기록이 적합하다. |
| `wflc_predict.py` | 인자로 받은 ZIP 내의 호환 CSV를 순회한다. 유효 표본 사이 간격이 0.10초를 넘으면 구간을 나누고, 표본이 3개 이상이며 길이가 5초 이상인 구간을 사용한다. |

[합성 예제](synthetic_sample.csv)는 0–30초에 걸친 100 Hz 표본 3,001행이다. Roll의 0.35 Hz, Pitch의 0.25 Hz 정현파에 순간 주파수가 3.8–4.6 Hz인 모사 떨림을 더했다. 모든 행에 `is_new=1`과 `data_type=synthetic`을 지정했다. 실제 센서 기록이나 개인의 움직임을 사용하지 않고 수식으로 생성했다. 실행 예시는 [프로젝트 README](../README.md#합성-예제로-실행--run-with-the-synthetic-sample)에 있다.

## 공개 범위 · Data access

CSV에서 이름, 연락처, 학번 또는 명시적인 참가자 ID 열은 발견되지 않았다. 파일명에는 수집 날짜와 시각이 들어가고 이중 IMU 원본 6개에는 UTC 절대 시각이 있다. 활동 시각과 자세 시계열은 다른 정보와 결합될 수 있다.

원본 ZIP과 실측·파생 CSV의 외부 공개에는 수집 당시 동의 범위, 연구윤리 및 기관 절차, 시간 식별자 처리, 재식별 위험, 데이터 이용조건 확인이 필요하다. 이 저장소에서 배포하는 예제 데이터는 위 합성 CSV다.
