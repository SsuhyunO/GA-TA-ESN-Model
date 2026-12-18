# 실험 설계와 결과 해석

## 실험 자료의 범위

- **본실험**에는 캡스톤 실험 노트에 기록된 미국 주식 10종목의 5개 구간별 수익률과 종목별 평균 MDD가 있습니다. [집계 기준과 보고서 대조](../results/capstone/README.md)를 참고하세요.
- **추가 실험**에는 INTC, NFLX, NVDA의 백테스트 HTML에서 집계한 15개 구간의 결과가 있습니다. [미청산 거래의 평가손익 정정 내역](../results/additional_experiments/README.md)을 함께 기록했습니다.

아래 세부 설정은 현재 공개된 GA-TA-ESN 코드 기준입니다. 과거 본실험의 종목별 실행 설정 전체와 XGBoost 학습 코드는 보존된 집계표에서 확인할 수 없습니다.

## 시간순 검증

학습 구간의 시작일을 고정하고 종료일을 한 테스트 구간씩 늦추는 확장 윈도우 워크포워드 검증입니다. 최초 50%는 학습과 검증의 합이며, 검증 길이는 기본 테스트 길이의 두 배입니다. 마지막 테스트는 나머지 관측치까지 포함합니다.

- 학습 구간에서 기술적 지표 설정을 고르고 표준화 통계와 ESN 출력 가중치를 추정합니다.
- 검증 구간의 적합도로 ESN 및 매매 설정을 선택합니다. 식은 `Return[%] × SQN / abs(MDD[%])**0.25`입니다. 수익률과 SQN이 모두 음수인 후보가 양수 점수를 얻을 수 있습니다.
- 테스트 구간에서 해당 설정을 평가합니다. 각 구간의 초기 자본은 10,000이고 주문당 수수료율은 0.2%입니다. 단순 보유 수익률은 첫 종가와 마지막 종가 기준입니다. 구간 수익률은 연환산하거나 복리로 연결하지 않았습니다.

## 정답 생성과 시간 경계

기존 코드에서 `CV_ESN.esn_rolling_forward`는 전체 가격으로 CPM을 적용한 후 구간을 분할합니다. 전환점 선별에는 5% 변동 기준 또는 달력상 5일 기준이 쓰입니다. `ESN_Signals.py`에서 학습 구간 내 정답을 한 행 당겨 다음 거래일의 전환점 유형을 예측합니다. 이 이동과 주문이 다음 거래일 시가에 체결되는 가정은 별개입니다.

CPM은 뒤따르는 극점을 확인하므로 경계 이후 가격이 일부 학습 레이블에 반영될 수 있습니다. 다음 실험에서는 분할 후 학습 구간 안에서만 정답을 만들고 끝점 처리에 따른 민감도를 확인해야 합니다.

## 신호와 주문

ESN 예측값이 −매수 임계값보다 작으면 매수, 매도 임계값보다 크면 매도, 나머지는 대기로 처리합니다. 현재 `PredictedSignalStrategy`는 첫 매수와 연속 두 번째 매수에서 각각 평가 자산의 33%를 기준으로 수량을 계산합니다. 보유 중 연속 세 번째부터는 남은 가용 자금으로 매수 주문을 냅니다. 대기 시 연속 횟수를 초기화하고, 매도 신호 시 보유분을 모두 청산합니다. 주문은 다음 거래일 시가 체결을 가정합니다.

## 실행 프로필

### 빠른 검증

코드와 의존성의 정상 동작을 확인하기 위한 설정입니다.

| 항목 | 값 |
|---|---:|
| Fold | 2 |
| 첫 학습·검증 합산 비율 | 0.7 |
| ESN Population / Generation | 4 / 2 |
| TA Population / Generation | 4 / 2 |

이 결과는 최종 성능 비교에 사용하지 않습니다.

### 전체 실험

| 항목 | 값 |
|---|---:|
| Fold | 5 |
| 첫 학습·검증 합산 비율 | 0.5 |
| ESN Population / Generation | 30 / 30 |
| TA Population / Generation | 50 / 50 |
| 초기 자금 | 10,000 |
| 거래 수수료 | 0.2% |
| ESN 및 ESN 설정 탐색 GA 시드 | 42 |

MA, RSI, ROC 탐색 함수의 기본 시드는 None입니다. 현재 호출부는 첫 탐색 전 난수 시드를 설정하지 않습니다.

## 결과 파일과 재집계

```text
results/
├── README.md
├── capstone/
│   ├── README.md
│   ├── fold_metrics.csv       # 입력 · 10종목 × 5개 구간의 수익률
│   ├── archived_mdd.csv       # 입력 · 종목별 평균 MDD
│   ├── ticker_summary.csv
│   ├── summary.json
│   └── figures/               # return_comparison.svg, drawdown_comparison.svg, market_condition.svg
└── additional_experiments/
    ├── README.md
    ├── fold_metrics.csv       # 3종목 × 5개 구간
    ├── summary.json
    ├── figures/               # return_comparison.svg, drawdown_comparison.svg
    ├── INTC/                  # 각 종목에 fold_metrics.csv와 summary.json
    ├── NFLX/
    └── NVDA/
```

[README의 설치 및 실행 안내](../README.md)에 따라 `python -m scripts.summarize_capstone`을 실행하면 본실험의 두 입력 CSV를 읽어 종목별 요약, 전체 및 구간별 통계와 SVG를 다시 만듭니다. 추가 실험의 HTML은 저장소에 포함되지 않습니다.

## 새 실험의 HTML 보관과 집계

[README](../README.md)의 NVDA 전체 실험을 저장소 루트에서 완료한 직후 아래 명령을 실행합니다. `--quick`에서는 HTML을 만들지 않습니다. `backtests/`는 집계기가 읽는 로컬 입력 폴더이며 Git에 포함되지 않습니다.

각 실험마다 `run01`을 새 이름으로 바꾸세요. 같은 실험의 다른 종목을 추가할 때는 실행 이름을 유지하고 `NVDA`를 해당 종목 코드로 바꿉니다. 명령은 폴드 1~5의 HTML을 보관한 다음 해당 실험의 CSV·JSON·SVG를 생성합니다. 공개된 `results/`는 변경하지 않습니다.

**Windows PowerShell**

```powershell
$run = "runs/run01"
$dest = "$run/NVDA/backtests"
$files = 1..5 | ForEach-Object { "test_df_backtest_results_fold_$_.html" }
foreach ($file in $files) {
    if (-not (Test-Path -LiteralPath $file)) { throw "Missing $file" }
}
New-Item -ItemType Directory -Path $dest -ErrorAction Stop | Out-Null
Move-Item -LiteralPath $files -Destination $dest -ErrorAction Stop
.\.venv\Scripts\python.exe -m scripts.summarize_backtests $run
```

**Bash (Linux / macOS)**

```bash
(
  set -e
  run="runs/run01"
  dest="$run/NVDA/backtests"
  for file in test_df_backtest_results_fold_{1..5}.html; do
    test -f "$file" || { echo "Missing $file" >&2; exit 1; }
  done
  mkdir -p "$run/NVDA"
  mkdir "$dest"
  mv test_df_backtest_results_fold_{1..5}.html "$dest/"
  .venv/bin/python -m scripts.summarize_backtests "$run"
)
```

HTML에 자산 곡선이 없으면 기본 집계는 중단됩니다. 저장된 일봉과 신호를 기존 전략 및 수수료로 재평가할 수 있는 경우에만 마지막 집계 명령 끝에 `--replay-missing`을 추가해 다시 실행합니다. 입력 신호까지 비어 있으면 계산할 수 없습니다.
