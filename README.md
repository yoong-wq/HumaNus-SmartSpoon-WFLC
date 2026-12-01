# HumaNus Smart Spoon

**2축 스마트 스푼의 설계 및 구동계 응답을 고려한 WFLC 기반 손떨림 보정**

*Design of a Two-Axis Smart Spoon and WFLC-Based Tremor Compensation Considering Actuator Response*

## 프로젝트 소개 · Project overview

손떨림은 음식을 숟가락에 담아 입으로 옮기는 동작을 어렵게 한다. 이화여자대학교 휴머너스(HumaNus) 팀은 사용자의 의도적인 식사 동작을 유지하면서 반복적인 떨림을 줄이는 2축 능동형 스마트 스푼 시제품을 설계·제작했다. 연구에서는 3–6 Hz를 주요 보정 대상으로 삼아, 구동계의 응답 속도에 따라 미래 떨림을 얼마나 앞서 예측해야 하는지 분석했다.

국내외 연구자의 손떨림 보조기기 후속 연구와 기술 개발을 지원하기 위해 기존 오프라인 신호처리·떨림 예측 소스코드와 연구 자료를 공유한다. 합성 입력으로 공개 코드의 실행 절차를 재현할 수 있다. 논문은 실측 손잡이 기록을 **가상 구동 모델**에 입력해 스푼 헤드의 보정 성능을 평가했다. [공개 코드와 논문 평가의 차이](#공개-코드와-논문-평가의-차이--released-code-and-paper-evaluation)에서 각각 실행 가능한 범위를 확인할 수 있다.

## 시스템과 제어 · System and control

| 구성 | 역할 |
| --- | --- |
| 2축 기구부 | SolidWorks 설계 및 3D 프린팅으로 제작한 손잡이 하우징, 짐벌 브래킷, 스푼 헤드 연결부와 교체형 헤드 |
| BNO085 IMU 2개 | 손잡이와 스푼 헤드의 Roll·Pitch 자세 계측 |
| Raspberry Pi 4 | I2C로 IMU 데이터를 읽고 U2D2를 통해 모터와 통신 |
| Dynamixel XL330-M288-T 2개 | 서로 직교하는 두 축 구동 |

1. **Butterworth 저역통과 필터와 PD 제어.** 손잡이의 Roll·Pitch 각도에 차단 주파수 2 Hz의 2차 인과적 저역통과 필터를 적용해 의도 자세를 추정한다. 측정 각도에서 의도 자세를 뺀 잔차를 떨림 예측에 사용한다. 기본 PD 제어는 의도 자세와 가상 헤드 자세의 오차 및 가상 헤드 각속도를 사용한다.
2. **WFLC 기반 예측 보정.** Weighted-Frequency Fourier Linear Combiner(WFLC)는 잔차의 단일 조화파를 추정하고 Fourier 가중치와 주파수를 순차적으로 갱신한다. 추정 위상을 미래 시점으로 진행시켜 얻은 떨림 예측을 의도 자세에서 차감해 PD 목표를 구한다.
3. **구동 응답별 예측 시간 교정.** 시간 지연과 1차 응답을 함께 모델링한 뒤, 교정 기록 7개의 3–6 Hz 대역 떨림 감소율 중앙값을 기준으로 예측 시간을 선택했다. 명목 모델은 50 ms, 느린 응답 모델은 80 ms가 선택되었다.

가상 구동계의 가정, 프레임 유효성 검사와 평가 지표는 [제어 및 연구 방법](docs/README.md)에 정리했다.

## 저장소 구조 · Repository layout

```text
.
├── README.md
├── CITATION.cff
├── requirements.txt
├── .gitignore
├── src/
│   ├── separate_motion.py
│   ├── step9_wflc_compare.py
│   └── wflc_predict.py
├── data/
│   ├── README.md
│   └── synthetic_sample.csv
├── results/
│   ├── frequency_tracking.png
│   └── prediction_compare.png
└── docs/
    └── README.md
```

| 파일 | 역할과 출력 |
| --- | --- |
| [separate_motion.py](src/separate_motion.py) | ZIP에서 지정 접두사의 첫 CSV를 읽어 의도 동작과 떨림 잔차를 분리한다. 현재 작업 폴더에 `separated_motion.png`를 저장한다. |
| [step9_wflc_compare.py](src/step9_wflc_compare.py) | 같은 방식으로 CSV 하나를 선택한다. 저역통과 잔차와 고역통과 필터의 40 ms WFLC 예측을 비교한다. RMSE를 터미널에 출력하고 `wflc_frequency_tracking.png`, `wflc_prediction_late.png`, `wflc_error_by_time.png`를 현재 작업 폴더에 저장한다. |
| [wflc_predict.py](src/wflc_predict.py) | ZIP의 호환 기록을 순회하며 Roll·Pitch별 미래 잔차 예측을 평가한다. `--out` 경로에 `prediction_summary.csv`, `example_prediction.csv`, `prediction_compare.png`, `frequency_tracking.png`를 저장한다. |

세 스크립트는 독립 실행된다. 서로의 모듈이나 실행 산출물을 입력으로 참조하지 않는다.

## 공개 코드와 논문 평가의 차이 · Released code and paper evaluation

| 항목 | 이 저장소의 Python 코드 | KRoC 원고의 최종 제어 평가 |
| --- | --- | --- |
| 평가 대상 | `separate_motion.py`는 신호 성분을 분리한다. `step9_wflc_compare.py`와 `wflc_predict.py`는 손잡이 각도에서 얻은 미래 떨림을 예측한다. | Roll·Pitch별 PD 폐루프와 가상 구동계로 스푼 헤드의 자세를 계산한다. |
| 입력 기록 | 앞의 두 스크립트는 ZIP에서 지정 접두사의 첫 CSV를 사용한다. `wflc_predict.py`는 호환 기록을 순회한다. | 품질검사를 통과한 111개 기록을 교정 7개와 성능평가 104개로 나눴다. |
| 예측 시간과 비교 조건 | `step9_wflc_compare.py`는 40 ms에서 두 필터 방식의 WFLC 예측을 비교한다. `wflc_predict.py`는 실행당 하나의 고정 예측 시간을 사용하며 기본값은 40 ms다. | 후보 8개를 비교해 명목 모델은 50 ms, 느린 응답 모델은 80 ms로 교정했다. 기본 PD, 고정 30 ms WFLC, 프레임 검사를 적용한 교정 WFLC, 주파수 적응형 WFLC를 비교했다. |
| 표본 처리 | 파일 입력에서 새 표본을 선별하고 결측과 중복 시각을 정리한다. `wflc_predict.py`는 유효 관측 사이 간격이 100 ms를 초과하면 구간을 나눈다. | 무효 관측이나 마지막 유효 관측 이후 50 ms 초과 시 제어의 예측항을 차단한다. 연속 0.5초 동안 유효 관측이 확보되면 재개한다. |
| 지표 | `step9_wflc_compare.py`는 3–6 Hz 양방향 대역통과 참조 신호와의 각도 RMSE를 계산한다. `wflc_predict.py`는 미래 잔차 대비 각도 RMSE를 지속성 및 영 예측과 비교한다. | Welch PSD로 구한 손잡이와 가상 헤드의 3–6 Hz 대역 RMS로 떨림 감소율(%)을 계산한다. |

합성 예제로 신호 분리, 두 필터 방식의 예측 비교, 두 축의 예측 RMSE 산출을 실행할 수 있다. 이 절차는 아래 두 PNG와 같은 유형의 예측 그래프를 만든다. `--horizon-ms`에 50 또는 80을 지정하면 해당 시간의 잔차 예측 오차를 계산한다. 모델별 후보 선정에는 논문의 가상 구동계와 감소율 계산이 필요하다.

논문 **Table 2**는 평가용 104개 기록의 제어기별 감소율, **Fig. 3**은 교정용 7개 기록의 가상 모델별 후보 비교, **Fig. 4**는 합성 4 Hz 신호에 240 ms 프레임 누락을 넣은 예측항 차단·재개 실험을 보여준다.

이 저장소에서 Table 2와 Fig. 3을 다시 만들려면 최종 제어 평가 코드, 정확한 7개·104개 배정 목록, 사용 승인을 받은 입력 기록이 필요하다. Fig. 4에는 실측 기록이 필요 없으며, 원래 프레임 검사와 결측 주입 설정, 그림 생성 코드가 있어야 한다. 현재 저장소에는 이 평가용 코드와 배정 목록이 포함되어 있지 않다. [제어 모델 및 평가 조건](docs/README.md)

## 데이터 · Data

연구에는 품질검사를 통과한 **모사 손떨림 기록 111개**를 사용했다. 참가자 수와 별개인 기록 수다. 7개 기록으로 모델별 예측 시간을 교정하고, 나머지 104개 기록으로 제어 방법을 평가했다.

저장소의 [합성 예제](data/synthetic_sample.csv)는 느린 각도 변화와 3.8–4.6 Hz의 모사 떨림을 수식으로 생성한 30초 분량의 입력이다. 원본 기록 없이 세 스크립트의 입출력을 확인할 수 있다. 압축 파일의 구성, 센서 열과 단위, 누락 및 시간 간격 점검은 [데이터 설명](data/README.md)에 있다.

## 설치와 실행 · Installation and reproduction

Python 3.12에서 실행을 검증했다. 예제 실행에는 센서나 모터 연결이 필요 없다. 저장소 루트에서 가상환경을 만들고 활성화한다.

```sh
python -m venv .venv
```

- Windows PowerShell에서는 `.\.venv\Scripts\Activate.ps1`을 실행한다.
- macOS와 Linux에서는 `source .venv/bin/activate`를 실행한다.

```sh
python -m pip install -r requirements.txt
```

### 합성 예제로 실행 · Run with the synthetic sample

저장소 루트에서 다음 명령을 순서대로 실행한다. `runs/synthetic/`는 로컬 합성 예제 실행 폴더다. ZIP 이름과 내부 CSV 이름의 접두사는 기존 스크립트의 입력 규약을 따른다.

```sh
python -c "from pathlib import Path; Path('runs/synthetic').mkdir(parents=True, exist_ok=True)"
cd runs/synthetic
python -c "from zipfile import ZipFile; z = ZipFile('humannus_tremor_all.zip', 'x'); z.write('../../data/synthetic_sample.csv', 'bno_live_tremor_example.csv'); z.close()"
python ../../src/separate_motion.py
python ../../src/step9_wflc_compare.py
python ../../src/wflc_predict.py humannus_tremor_all.zip --horizon-ms 40 --out wflc_results
```

`runs/synthetic/humannus_tremor_all.zip`은 위 명령으로 만든 합성 예제 ZIP이다. 다시 실행할 때는 이 ZIP을 재사용하고 ZIP 생성 명령을 생략한다. `separate_motion.py`는 그래프 저장 후 창을 열며, 창을 닫으면 다음 명령을 실행할 수 있다.

`wflc_predict.py`는 100 Hz 처리 그리드에서 3–6 Hz 범위의 주파수를 추정하고, 기본 40 ms 후의 잔차를 예측한다. 100 Hz는 센서 취득률과 별개인 처리 주파수이며, 40 ms는 이 예측 스크립트의 실험 설정이다. `prediction_summary.csv`에서 WFLC, 현재 값을 유지하는 지속성 기준선, 영 예측의 RMSE를 도(°) 단위로 비교할 수 있다.

### 호환 ZIP으로 실행 · Run with a compatible ZIP

`wflc_predict.py`에는 사용 권한이 있는 외부 ZIP의 경로를 첫 인자로 전달할 수 있다. `separate_motion.py`와 `step9_wflc_compare.py`는 현재 작업 폴더의 `humannus_tremor_all.zip`을 찾으므로, 해당 ZIP이 있는 별도 폴더에서 스크립트 경로를 지정해 호출한다. 두 스크립트는 ZIP 안에서 경로에 `bno_live_tremor_`가 포함된 CSV 중 정렬상 첫 파일을 사용한다. 필요한 입력 열과 기록 길이는 [데이터 입력 규약](data/README.md#입력-규약--input-format)을 참고한다.

`wflc_predict.py`는 `bno_live_tremor_example.csv`의 Roll을 예시 그래프와 예시 CSV에 사용한다. 다른 기록을 표시하려면 `--example CSV_NAME`에 ZIP 내부 파일의 이름만 전달한다. 지정된 파일에 평가 가능한 구간이 없거나 파일이 없으면 정렬상 첫 평가 가능 기록을 사용한다. 이 옵션은 예시 출력의 기록 선택에만 영향을 주며 전체 기록의 예측 오차 요약은 동일하다.

## 기존 결과 · Existing results

### 예제 기록의 오프라인 예측 · Offline forecast example

**주파수 추적.** 예제를 처리할 때 WFLC가 추정한 떨림 주파수.

![시간에 따른 WFLC 추정 주파수](results/frequency_tracking.png)

**파형 비교.** Roll 떨림 잔차와 40 ms 전 발행한 WFLC 예측을 동일한 목표 시각에 표시했다.

![Roll 잔차와 40 ms 앞 WFLC 예측 비교](results/prediction_compare.png)

### 가상 구동계 평가 · Virtual-actuator evaluation

기존 README에 기재된 세 제어 방식의 **3–6 Hz 대역 RMS 떨림 감소율 중앙값(%)**이다. 104개 기록에서 계산했으며, 논문 Table 2에는 주파수 적응형 WFLC도 포함되어 있다. 음수는 보정을 적용하지 않은 경우보다 가상 헤드의 떨림이 더 커졌음을 뜻한다.

| 응답 모델 | 축 | 기본 PD | 고정 30 ms WFLC | 교정 WFLC |
| --- | --- | ---: | ---: | ---: |
| 명목 응답 | Roll | 20.17 | 31.36 | 33.40 |
| 명목 응답 | Pitch | 20.17 | 32.27 | 34.38 |
| 느린 응답 | Roll | −3.88 | −2.48 | 7.84 |
| 느린 응답 | Pitch | −4.17 | −3.40 | 7.40 |

같은 기록에서 고정 30 ms 대비 교정 후 감소율의 차이를 계산한 뒤 중앙값을 구했다. 명목 응답은 Roll **+2.28%p**, Pitch **+2.23%p**였고, 느린 응답은 Roll **+10.47%p**, Pitch **+11.25%p**였다.

기존 평가에서 정상 입력 416쌍(104개 기록 × 2축 × 2모델)의 프레임 검사 적용 전후 감소율 차이는 최대 **1.06 × 10⁻⁹%p**였다. 누락, NaN, 중복, 급격한 각도 변화, 지연과 시간 역행 조건에서 예측항의 차단 및 재개도 소프트웨어로 검토했다.

## 연구 한계와 후속 과제 · Limitations and future work

- 보정 감소율은 가상 헤드에서 계산했다. 실물 2축 보정의 성능, 장시간 안정성과 파킨슨병 환자 대상 임상 효능은 추가 검증이 필요하다.
- 건강인의 모사 손떨림 기록을 사용했고 일부 평가 자료는 앞선 개발 과정에도 사용됐다. 독립적인 참가자 집단에서 일반화 성능을 확인할 필요가 있다.
- 가상 모델은 실제 기구의 축간 결합, 유격, 마찰 및 음식물 하중을 충분히 반영하지 못한다. 후속 연구에서는 실물 모터 응답과 관절축을 식별하고, 이중 IMU로 보정 후 자세와 음식물 유출량을 평가할 수 있다.

## 연구팀과 지원 · Team and support

**휴머너스(HumaNus)** · 차소정(Sojeong Cha), 이윤희(Yunhui Lee), 김경민(Kyeongmin Kim). 연구 수행 영역은 신호처리 및 제어, 기구 설계 및 제작, 임베디드 시스템 통합이다.

연구팀의 산출물은 SolidWorks 설계 파일과 3D 프린팅 시제품, 이중 IMU 수집·저장 프로그램, 모터 통신·구동 방향 확인 프로그램, WFLC 예측 및 오프라인 성능평가 코드, 응답 모델별 그래프와 연구 원고다.

본 연구는 **이화여자대학교 미래혁신센터의 도전학기제** 지원을 받아 수행되었다.

*This work was supported by the Future Innovation Center at Ewha Womans University through the Challenge Semester Program.*

## 인용 · Citation

차소정, 이윤희, 김경민. *2축 스마트 스푼의 설계 및 구동계 응답을 고려한 WFLC 기반 손떨림 보정*. HumaNus 연구 소프트웨어 저장소.

연구에 사용한 저장소의 커밋 해시를 인용에 함께 기재하면 실행 버전을 특정할 수 있다. 기계 판독용 인용 정보는 [CITATION.cff](CITATION.cff)에 있다.

## 라이선스 · License

MIT License 적용은 팀원과 저작권자의 동의를 확인한 뒤 결정한다. 현재 소프트웨어 라이선스는 미적용 상태다. 원본 센서 기록의 공개 동의와 이용 조건은 소프트웨어와 별도로 확인한다. [MIT License 표준](https://opensource.org/license/mit) · [데이터 공개 범위](data/README.md#공개-범위--data-access)
