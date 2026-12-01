
import zipfile
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.signal import butter, sosfilt, sosfilt_zi, sosfiltfilt
from scipy.signal import butter, sosfilt, sosfilt_zi

# 1. ZIP에서 CSV 파일 하나 불러오기
zip_path = "humannus_tremor_all.zip"

with zipfile.ZipFile(zip_path, "r") as z:

    files = sorted([
        name for name in z.namelist()
        if name.endswith(".csv")
        and "bno_live_tremor_" in name
    ])

    file_name = files[0]

    with z.open(file_name) as f:
        data = pd.read_csv(f)

# 2. 실제 새로 측정된 값만 사용
data = data[data["is_new"] == 1].copy()

data = data.dropna(subset=[
    "time_s", "bno1_roll_deg", "bno1_pitch_deg"
])

data = data.sort_values("time_s")
data = data.drop_duplicates(subset="time_s")

# 3. 시간과 각도 데이터 추출
t = data["time_s"].to_numpy(dtype=float)
roll = data["bno1_roll_deg"].to_numpy(dtype=float)
pitch = data["bno1_pitch_deg"].to_numpy(dtype=float)

t = t - t[0]

print("분석 파일:", file_name)
print("샘플 수:", len(t))
print("측정 시간:", round(t[-1], 2), "초")
# 4. 샘플링 주파수 계산
dt = np.diff(t)
fs = 1.0 / np.median(dt)

print(f"Sampling frequency: {fs:.2f} Hz")

# 일정한 시간 간격으로 보간
t_uniform = np.arange(0, t[-1], 1 / fs)

roll = np.interp(t_uniform, t, roll)
pitch = np.interp(t_uniform, t, pitch)
# 5. Butterworth 필터 설계
fc = 2.0
order = 2

sos_lp = butter(
    order, fc,
    btype="lowpass",
    fs=fs,
    output="sos"
)

sos_hp = butter(
    order, fc,
    btype="highpass",
    fs=fs,
    output="sos"
)
# 5. Butterworth 필터 설계
fc = 2.0
order = 2

sos_lp = butter(
    order, fc,
    btype="lowpass",
    fs=fs,
    output="sos"
)

sos_hp = butter(
    order, fc,
    btype="highpass",
    fs=fs,
    output="sos"
)
# 6. 인과적 필터 함수
def causal_filter(signal, sos):
    zi = sosfilt_zi(sos) * signal[0]
    filtered, _ = sosfilt(sos, signal, zi=zi)
    return filtered


# 7. 방법 A: 원본 - LPF
roll_intent = causal_filter(roll, sos_lp)
pitch_intent = causal_filter(pitch, sos_lp)

roll_a = roll - roll_intent
pitch_a = pitch - pitch_intent


# 8. 방법 B: 직접 HPF
roll_b = causal_filter(roll, sos_hp)
pitch_b = causal_filter(pitch, sos_hp)

print("LPF residual Roll samples:", len(roll_a))
print("Direct HPF Roll samples:", len(roll_b))
print("LPF residual Pitch samples:", len(pitch_a))
print("Direct HPF Pitch samples:", len(pitch_b))

# 9. WFLC 모델 구현
class WFLC:
    def __init__(self, fs):
        self.fs = fs

        # 초기 주파수 4 Hz
        self.omega = 2 * np.pi * 4.0 / fs

        # 초기 위상
        self.phase = 0.0

        # Fourier 가중치
        self.W = np.zeros(2)

        # 학습률 (초기 실험 설정)
        self.mu0 = 0.0005
        self.mu1 = 0.02

    # 40 ms 후 손떨림 예측
    def predict_ahead(self, horizon=0.04):

        # 예측시간을 샘플 수로 변환
        h = horizon * self.fs

        # 미래 위상 계산
        future_phase = self.phase + self.omega * h

        # 미래 손떨림 예측
        prediction = (
            self.W[0] * np.sin(future_phase)
            + self.W[1] * np.cos(future_phase)
        )

        return prediction

    def update(self, sample):

        # 현재 위상 계산
        self.phase += self.omega

        # Fourier 기저 함수
        s = np.sin(self.phase)
        c = np.cos(self.phase)
        X = np.array([s, c])

        # 현재 떨림 추정
        estimated = np.dot(self.W, X)

        # 추정 오차
        error = sample - estimated

        # 주파수 갱신에 필요한 기울기
        gradient = self.W[0] * c - self.W[1] * s

        # WFLC 주파수 갱신
        self.omega += (
            2 * self.mu0 * error * gradient
        )

        # 주파수 범위 제한 (자체 설정)
        f_min = 3.0
        f_max = 6.0

        self.omega = np.clip(
            self.omega,
            2 * np.pi * f_min / self.fs,
            2 * np.pi * f_max / self.fs
        )

        # Fourier 가중치 갱신
        self.W += 2 * self.mu1 * error * X

        # 추정 주파수 (Hz)
        frequency = self.omega * self.fs / (2 * np.pi)

        return estimated, frequency
# 10. WFLC 객체 생성 확인
model = WFLC(fs)

print("\nWFLC 초기 설정")
print("초기 주파수:", model.omega * fs / (2 * np.pi), "Hz")
print("초기 가중치:", model.W)


# 11. WFLC 학습 함수
def run_wflc(signal, fs):
    model = WFLC(fs)

    estimates = []
    frequencies = []

    for sample in signal:
        estimated, frequency = model.update(sample)

        estimates.append(estimated)
        frequencies.append(frequency)

    return np.array(estimates), np.array(frequencies)


# 12. Roll, Pitch 각각 독립적으로 WFLC 학습
roll_a_est, roll_a_freq = run_wflc(roll_a, fs)
roll_b_est, roll_b_freq = run_wflc(roll_b, fs)

pitch_a_est, pitch_a_freq = run_wflc(pitch_a, fs)
pitch_b_est, pitch_b_freq = run_wflc(pitch_b, fs)


# 13. 마지막 추정 주파수 출력
print("\nWFLC 학습 결과")

print(f"Roll LPF:  {roll_a_freq[-1]:.3f} Hz")
print(f"Roll HPF:  {roll_b_freq[-1]:.3f} Hz")
print(f"Pitch LPF: {pitch_a_freq[-1]:.3f} Hz")
print(f"Pitch HPF: {pitch_b_freq[-1]:.3f} Hz")

# 14. 주파수 추적 결과 시각화
fig, ax = plt.subplots(2, 1, figsize=(11, 7))

# Roll
ax[0].plot(t_uniform, roll_a_freq,
           label="LPF residual")
ax[0].plot(t_uniform, roll_b_freq,
           label="Direct HPF")

ax[0].set_title("Roll - WFLC Frequency Tracking")
ax[0].set_ylabel("Frequency (Hz)")
ax[0].set_ylim(2.5, 6.5)
ax[0].legend()
ax[0].grid(True)

# Pitch
ax[1].plot(t_uniform, pitch_a_freq,
           label="LPF residual")
ax[1].plot(t_uniform, pitch_b_freq,
           label="Direct HPF")

ax[1].set_title("Pitch - WFLC Frequency Tracking")
ax[1].set_xlabel("Time (s)")
ax[1].set_ylabel("Frequency (Hz)")
ax[1].set_ylim(2.5, 6.5)
ax[1].legend()
ax[1].grid(True)

plt.tight_layout()
plt.savefig("wflc_frequency_tracking.png", dpi=200)
# plt.show()

# 15. WFLC 미래 예측 실행 함수
def run_forecast(signal, fs):
    model = WFLC(fs)

    predictions = []

    for sample in signal:
        # 현재 측정값으로 WFLC 상태 갱신
        model.update(sample)

        # 갱신된 상태로 40 ms 미래 예측
        future = model.predict_ahead(0.04)

        predictions.append(future)

    return np.array(predictions)


# 16. 네 가지 신호를 각각 독립적으로 예측
roll_a_pred = run_forecast(roll_a, fs)
roll_b_pred = run_forecast(roll_b, fs)

pitch_a_pred = run_forecast(pitch_a, fs)
pitch_b_pred = run_forecast(pitch_b, fs)

print("\n40 ms 미래 예측 완료")
print("Roll LPF:", len(roll_a_pred))
print("Roll HPF:", len(roll_b_pred))
print("Pitch LPF:", len(pitch_a_pred))
print("Pitch HPF:", len(pitch_b_pred))

# 17. 공통 평가용 참고 신호 생성
sos_ref = butter(
    2, [3.0, 6.0],
    btype="bandpass",
    fs=fs,
    output="sos"
)

roll_ref = sosfiltfilt(sos_ref, roll)
pitch_ref = sosfiltfilt(sos_ref, pitch)

# 18. 40 ms 후 실제 기록 시점의 참고값
horizon = 0.04
target_time = t_uniform + horizon

roll_target = np.interp(
    target_time, t_uniform, roll_ref
)

pitch_target = np.interp(
    target_time, t_uniform, pitch_ref
)

# 19. 평가 구간 설정
valid = (
    (t_uniform >= 8.0)
    & (t_uniform <= 28.5)
    & (target_time <= t_uniform[-1])
)

# 20. RMSE 계산 함수
def rmse(prediction, target):
    error = prediction[valid] - target[valid]
    return np.sqrt(np.mean(error ** 2))


# 21. 예측 오차 비교
print("\n[40 ms Prediction RMSE]")

for name, target, pred_a, pred_b in [
    ("Roll", roll_target, roll_a_pred, roll_b_pred),
    ("Pitch", pitch_target, pitch_a_pred, pitch_b_pred)
]:
    error_a = rmse(pred_a, target)
    error_b = rmse(pred_b, target)

    # 예측값이 항상 0이라고 가정한 기준선
    error_zero = rmse(np.zeros_like(target), target)

    print(f"\n{name}")
    print(f"LPF + WFLC: {error_a:.4f} deg")
    print(f"HPF + WFLC: {error_b:.4f} deg")
    print(f"Zero baseline: {error_zero:.4f} deg")

    improvement = (error_a - error_b) / error_a * 100

    print(f"HPF relative improvement: {improvement:.2f}%")


# 22. WFLC 후반부 예측 그래프

# 23~27초 구간 선택
mask = (target_time >= 23.0) & (target_time <= 27.0)

print("그래프에 사용할 데이터 개수:", np.sum(mask))

# 새로운 그래프 생성
fig_pred, ax_pred = plt.subplots(2, 1, figsize=(12, 8))

# Roll
ax_pred[0].plot(target_time[mask], roll_target[mask],
                "k-", label="Reference")
ax_pred[0].plot(target_time[mask], roll_a_pred[mask],
                "b--", label="LPF + WFLC")
ax_pred[0].plot(target_time[mask], roll_b_pred[mask],
                color="orange", linestyle="--",
                label="HPF + WFLC")

ax_pred[0].set_title("Roll - 40 ms Prediction")
ax_pred[0].set_ylabel("Angle (deg)")
ax_pred[0].legend()
ax_pred[0].grid(True)

# Pitch
ax_pred[1].plot(target_time[mask], pitch_target[mask],
                "k-", label="Reference")
ax_pred[1].plot(target_time[mask], pitch_a_pred[mask],
                "b--", label="LPF + WFLC")
ax_pred[1].plot(target_time[mask], pitch_b_pred[mask],
                color="orange", linestyle="--",
                label="HPF + WFLC")

ax_pred[1].set_title("Pitch - 40 ms Prediction")
ax_pred[1].set_xlabel("Target Time (s)")
ax_pred[1].set_ylabel("Angle (deg)")
ax_pred[1].legend()
ax_pred[1].grid(True)

# 그래프 저장
fig_pred.tight_layout()
fig_pred.savefig("wflc_prediction_late.png", dpi=200)
plt.close(fig_pred)

print("후반부 예측 그래프 저장 완료!")


# 23. 구간별 WFLC 예측 오차 비교

time_ranges = [
    (8, 12),
    (12, 20),
    (20, 28.5)
]

for start, end in time_ranges:

    mask = (
        (t_uniform >= start) &
        (t_uniform < end)
    )

    print(f"\n[{start}~{end}초]")

    for name, target, pred_a, pred_b in [
        ("Roll", roll_target, roll_a_pred, roll_b_pred),
        ("Pitch", pitch_target, pitch_a_pred, pitch_b_pred)
    ]:

        rmse_a = np.sqrt(
            np.mean((pred_a[mask] - target[mask])**2)
        )

        rmse_b = np.sqrt(
            np.mean((pred_b[mask] - target[mask])**2)
        )

        print(f"{name}")
        print(f"  LPF + WFLC: {rmse_a:.4f} deg")
        print(f"  HPF + WFLC: {rmse_b:.4f} deg")


# 24. 1초 구간별 WFLC 예측 오차 분석

starts = np.arange(8.0, 28.0, 1.0)

fig, ax = plt.subplots(2, 1, figsize=(11, 7))

for i, (name, target, pred_a, pred_b) in enumerate([
    ("Roll", roll_target, roll_a_pred, roll_b_pred),
    ("Pitch", pitch_target, pitch_a_pred, pitch_b_pred)
]):

    errors_a = []
    errors_b = []

    for start in starts:
        mask = (
            (t_uniform >= start)
            & (t_uniform < start + 1.0)
            & (target_time <= t_uniform[-1])
        )

        error_a = np.sqrt(
            np.mean((pred_a[mask] - target[mask])**2)
        )

        error_b = np.sqrt(
            np.mean((pred_b[mask] - target[mask])**2)
        )

        errors_a.append(error_a)
        errors_b.append(error_b)

    ax[i].plot(starts, errors_a,
               marker="o", label="LPF + WFLC")
    ax[i].plot(starts, errors_b,
               marker="o", label="HPF + WFLC")

    ax[i].set_title(name + " - Prediction RMSE")
    ax[i].set_ylabel("RMSE (deg)")
    ax[i].set_xlabel("Window start time (s)")
    ax[i].legend()
    ax[i].grid(True)

plt.tight_layout()
plt.savefig("wflc_error_by_time.png", dpi=200)
# plt.show()


# 25. 구간별 정규화 예측 오차 분석

time_ranges = [(8, 12), (12, 20), (20, 28.5)]

for start, end in time_ranges:

    mask = (
        (t_uniform >= start)
        & (t_uniform < end)
        & (target_time <= t_uniform[-1])
    )

    print(f"\n[{start}~{end}초]")

    for name, target, pred in [
        ("Roll", roll_target, roll_a_pred),
        ("Pitch", pitch_target, pitch_a_pred)
    ]:

        error = pred[mask] - target[mask]

        prediction_rmse = np.sqrt(
            np.mean(error ** 2)
        )

        reference_rms = np.sqrt(
            np.mean(target[mask] ** 2)
        )

        nrmse = prediction_rmse / reference_rms

        print(f"{name}")
        print(f"  Reference RMS: {reference_rms:.4f} deg")
        print(f"  Prediction RMSE: {prediction_rmse:.4f} deg")
        print(f"  NRMSE: {nrmse:.4f}")
