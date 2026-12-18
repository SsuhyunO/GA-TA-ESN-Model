# GA-TA-ESN을 활용한 주가 추세 전환 예측과 매매 전략 평가

주가의 고점과 저점을 예측해 매매하면 하락 구간의 손실을 얼마나 줄일 수 있을까? 상승 구간에서는 어떤 기회를 놓칠까? 학부 캡스톤디자인에서 미국 주식 10종목을 대상으로 이 두 질문을 살펴봤습니다.

[실험 설계](docs/EXPERIMENT.md) · [본실험 결과](results/capstone/README.md) · [추가 실험](results/additional_experiments/README.md) · [원본 팀 저장소](https://github.com/PKNU-Capstone-Design/GA-TA-ESN-Model)

## 본실험 결과

AAPL, AMD, CAT, JNJ, JPM, KO, MU, NKE, TSLA, XOM의 2015년 7월부터 2025년 7월까지 일봉을 사용했습니다. 확장 윈도우 워크포워드 검증으로 종목마다 5개 구간을 평가했습니다. 아래 수치는 캡스톤 실험 노트에 기록된 50개 종목·구간의 수익률을 같은 비중으로 평균한 값입니다.

| 전략 | 전체 평균 수익률 | 단순 보유 손실 구간 평균 (14개) | 단순 보유 수익 구간 평균 (36개) | 평균 최대 낙폭 (MDD) |
|---|---:|---:|---:|---:|
| **GA-TA-ESN** | **6.53%** | **0.47%** | **8.88%** | **−12.30%** |
| XGBoost | 4.91% | −2.15% | 7.66% | −9.87% |
| 단순 보유 | 19.42% | −12.76% | 31.94% | 기록 없음 |

- 단순 보유가 손실을 낸 14개 구간에서 ESN은 모두 단순 보유를 웃돌았습니다. 그중 5개 구간에서 수익을 냈고 9개 구간에서 손실 폭을 줄였습니다.
- 단순 보유가 수익을 낸 36개 구간 중 ESN이 단순 보유를 웃돈 구간은 4개였습니다. 전체 평균 수익률도 단순 보유보다 낮았습니다.
- ESN은 XGBoost보다 평균 수익률이 높았지만 평균 최대 낙폭의 절댓값도 컸습니다.

![단순 보유 수익률 부호에 따라 나눈 세 전략의 평균 수익률](results/capstone/figures/market_condition.svg)

**집계 기준**  종목별 평균 MDD는 노트에 남은 값을 사용했습니다. 결과보고서 4.1절의 평균과 폴드별 기록을 재집계한 평균에 차이가 있습니다. [수치 대조와 한계](results/capstone/README.md)에서 집계 근거를 확인할 수 있습니다.

**추가 실험**  INTC·NFLX·NVDA의 저장된 매매 신호로 평가한 15개 구간은 [별도 표와 그래프](results/additional_experiments/README.md)에 정리했습니다. 본실험 평균에는 포함하지 않았습니다.

## 구현 범위와 실험 절차

담당 교수님이 제시한 기본 절차에 따라 팀원들이 각자 모델을 구현했습니다. 저는 주가 전처리, 지표 및 ESN 설정 탐색, 매매 조건 설정, 백테스트와 결과 비교를 진행했습니다.

1. CPM으로 주가 전환점을 찾아 고점(+1), 저점(-1), 그 외(0)를 사후 판별합니다. 학습 시 당일 입력에 다음 거래일의 정답을 대응시킵니다.
2. 학습 구간에서 유전 알고리즘(GA)으로 MA, RSI, ROC 설정을 탐색합니다. 세 기술적 지표의 신호, 장·단기 주가 기울기, 종가 변화율을 합친 6개 입력을 표준화해 Echo State Network(ESN)를 학습합니다.
3. 검증 구간에서 수익률, SQN, 최대 낙폭을 반영한 적합도로 ESN 설정과 매매 임계값을 선택합니다.
4. 예측값이 음의 매수 기준보다 낮으면 분할 매수하고, 양의 매도 기준보다 높으면 보유분을 매도합니다. 그 외에는 대기합니다. 주문은 다음 거래일 시가에 체결한다고 가정합니다.
5. 학습 시작일을 고정하고 학습 구간을 늘리며 다섯 번 평가합니다.

## 한계와 후속 질문

공개 코드에서는 전체 기간에 CPM을 적용한 뒤 데이터를 나눕니다. 학습 구간 끝의 정답에 이후 가격이 영향을 줄 수 있어 결과 해석에 주의가 필요합니다. 종목별 테스트 기간도 겹치므로 50개 결과를 서로 독립적인 표본으로 보기 어렵습니다.


- 학습 범위 안에서만 CPM을 생성하고, 이후 가격을 바꿔도 학습 정답이 유지되는지 검증할 계획입니다.
- 기존 적합도는 수익률과 SQN이 모두 음수이면 곱이 양수가 됩니다. 후보 순위에 미치는 영향과 대체 기준을 비교할 필요가 있습니다.
- 지표 탐색 GA에는 초기 시드를 명시하지 않았습니다. 동일 종목·기간에서 시드별 수익률과 최대 낙폭의 편차를 확인해야 합니다.
- 상승 구간의 성과 차이를 특정 임계값 탓으로 단정하기 어렵습니다. 매매 조건을 고정하고 예측 전에 공개된 실적·계약 뉴스의 정보를 추가해 매수 신호 지연이 달라지는지 살펴보고자 합니다.

## 기술 스택

| 구분 | 기술 |
|---|---|
| 언어 | Python 3.11 |
| 데이터 | pandas, NumPy, yfinance |
| 기술적 분석 | TA-Lib |
| 최적화 | DEAP Genetic Algorithm |
| 모델링 | Echo State Network, scikit-learn |
| 검증 | 확장 윈도우 워크포워드 검증, Backtesting.py |
| 테스트 | unittest |

## 실행 방법

저장소 루트에서 시작합니다. Windows x64와 CPython 3.11.3에서 단위 테스트와 저장된 신호 재평가에 사용한 주요 패키지 버전을 [requirements.txt](requirements.txt)에 고정했습니다. HTML 형식에 영향을 주는 Bokeh도 포함했습니다. 간접 의존성 전체와 과거 학습 환경의 버전은 고정하지 않았습니다.

### 설치와 단위 테스트

**Windows PowerShell**

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

**Bash (Linux / macOS)**

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
```

설치 후 단위 테스트는 오프라인에서 실행할 수 있습니다. 환경에 따라 TA-Lib의 시스템 라이브러리가 필요할 수 있습니다.

### 본실험 표와 그래프 다시 만들기

저장소에 포함된 [폴드별 수익률](results/capstone/fold_metrics.csv)과 [종목별 평균 MDD](results/capstone/archived_mdd.csv)로 집계표와 SVG 세 개를 생성합니다. 인터넷 연결이나 재학습 없이 실행할 수 있습니다.

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe -m scripts.summarize_capstone
```

**Bash (Linux / macOS)**

```bash
.venv/bin/python -m scripts.summarize_capstone
```

### 새 주가 데이터로 ESN 학습하기

현재 저장소의 실행 코드는 GA-TA-ESN을 다룹니다. XGBoost는 당시의 비교 결과만 포함합니다. 과거 학습의 난수와 입력 데이터를 모두 보존하지 않아 새 실험에서 동일한 수치를 보장할 수 없습니다.

`example.py`는 yfinance로 일봉을 내려받으므로 인터넷 연결이 필요합니다. 첫 줄은 2개 구간의 빠른 동작 확인용이고 두 번째 줄은 5개 구간의 전체 실험용입니다. 원하는 명령 하나를 선택합니다.

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe example.py --quick --ticker JNJ
.\.venv\Scripts\python.exe example.py --ticker NVDA --start 2015-07-22 --end 2025-07-22
```

**Bash (Linux / macOS)**

```bash
.venv/bin/python example.py --quick --ticker JNJ
.venv/bin/python example.py --ticker NVDA --start 2015-07-22 --end 2025-07-22
```

전체 실험은 실행 폴더에 `test_df_backtest_results_fold_N.html`을 저장합니다. 파일명에 종목명이 없어 재실행하면 이전 결과가 덮어써질 수 있습니다. [종목별 보관과 CSV·SVG 집계 방법](docs/EXPERIMENT.md)을 참고하세요.

## 프로젝트 구조

```text
GA-TA-ESN-Model/
├─ CPM.py                  # 주요 변곡점 추출
├─ MovingAverage.py        # MA 신호 및 GA 최적화
├─ RSI.py                  # RSI 신호 및 GA 최적화
├─ ROC.py                  # ROC 신호 및 GA 최적화
├─ ESN_Signals.py          # ESN 학습과 매매 신호 생성
├─ pyESN.py                # ESN 구현
├─ CV_ESN.py               # 확장 윈도우 워크포워드 검증과 백테스트
├─ eval_signal.py          # 신호 기반 전략 평가
├─ example.py              # 실행 진입점
├─ docs/                   # 실험 및 공개 문서
├─ scripts/                # 본실험 재집계 및 추가 실험 HTML 분석
├─ results/                # 본실험 10종목과 추가 실험 3종목
└─ tests/                  # 회귀 테스트
```

## 참고 연구

- D. Bao, “A generalized model for financial time series representation and prediction,” *Applied Intelligence*, 29, 1-11, 2008.
- X. Lin, Z. Yang and Y. Song, “Intelligent stock trading system based on improved technical analysis and Echo State Network,” *Expert Systems with Applications*, 38, 11347-11354, 2011. [DOI](https://doi.org/10.1016/j.eswa.2011.03.001)
- T. Chen and C. Guestrin, “XGBoost: A Scalable Tree Boosting System,” *KDD*, 2016. [DOI](https://doi.org/10.1145/2939672.2939785)

## 코드 출처와 라이선스

이 저장소는 [캡스톤디자인 팀 프로젝트](https://github.com/PKNU-Capstone-Design/GA-TA-ESN-Model)를 바탕으로 정리했습니다. 팀 코드 전체에 적용되는 라이선스는 지정되어 있지 않습니다.

[pyESN.py](pyESN.py)는 Clemens Korndörfer의 [pyESN](https://github.com/cknd/pyESN/blob/de294b637450abc072d1e0f49fcca7355450482d/pyESN.py)에서 일부 설명을 생략한 코드입니다. 해당 코드의 [MIT 라이선스와 저작권 고지](LICENSES/pyESN-MIT.txt)를 별도로 제공합니다.

## 안내

이 저장소는 연구와 교육을 목적으로 제작되었습니다. 제공되는 모델과 백테스트 결과는 투자 권유가 아니며 실제 투자 성과를 보장하지 않습니다.
