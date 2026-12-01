
import zipfile
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.signal import butter, sosfilt, sosfilt_zi

# 1. 원본 CSV 파일 읽기
zip_path = "humannus_tremor_all.zip"

with zipfile.ZipFile(zip_path, "r") as z:
    csv_files = sorted([
        name for name in z.namelist()
        if name.endswith(".csv")
        and "bno_live_tremor_" in name
    ])

    file_name = csv_files[0]

    with z.open(file_name) as f:
        data = pd.read_csv(f)

print("분석 파일:", file_name)

# 2. 유효한 측정값 선택
data = data[data["is_new"] == 1].copy()

columns = [
    "time_s", "bno1_roll_deg", "bno1_pitch_deg"
]
data = data.dropna(subset=columns)
data = data.sort_values("time_s")
data = data.drop_duplicates(subset="time_s")

t = data["time_s"].to_numpy(dtype=float)
roll = data["bno1_roll_deg"].to_numpy(dtype=float)
pitch = data["bno1_pitch_deg"].to_numpy(dtype=float)

t = t - t[0]

# 3. 실제 측정 시간으로 샘플링 주파수 계산
dt = np.diff(t)
fs = 1.0 / np.median(dt)

print(f"추정 샘플링 주파수: {fs:.2f} Hz")
print(f"시간 간격 5~95백분위: "
      f"{np.percentile(dt, 5):.4f} ~ "
      f"{np.percentile(dt, 95):.4f} s")

# 4. Butterworth Low-Pass Filter 설계
fc = 2.0       # 차단주파수 2 Hz
order = 2      # 2차 필터

sos = butter(
    order,
    fc,
    btype="lowpass",
    fs=fs,
    output="sos"
)

# 5. Roll과 Pitch에 각각 필터 적용
def lowpass_filter(signal):
    zi = sosfilt_zi(sos) * signal[0]
    filtered, _ = sosfilt(sos, signal, zi=zi)
    return filtered

roll_intent = lowpass_filter(roll)
pitch_intent = lowpass_filter(pitch)

# 6. 원본에서 의도 동작을 빼서 떨림 추정
roll_tremor = roll - roll_intent
pitch_tremor = pitch - pitch_intent

# 7. 그래프 그리기
fig, ax = plt.subplots(2, 2, figsize=(13, 8))

ax[0, 0].plot(t, roll, color="gray",
              alpha=0.7, label="Original")
ax[0, 0].plot(t, roll_intent, color="blue",
              linewidth=2, label="Intent")
ax[0, 0].set_title("Roll: Original vs Intent")
ax[0, 0].legend()

ax[0, 1].plot(t, pitch, color="gray",
              alpha=0.7, label="Original")
ax[0, 1].plot(t, pitch_intent, color="red",
              linewidth=2, label="Intent")
ax[0, 1].set_title("Pitch: Original vs Intent")
ax[0, 1].legend()

ax[1, 0].plot(t, roll_tremor, color="blue")
ax[1, 0].set_title("Estimated Roll Tremor")

ax[1, 1].plot(t, pitch_tremor, color="red")
ax[1, 1].set_title("Estimated Pitch Tremor")

for a in ax.flat:
    a.set_xlabel("Time (s)")
    a.set_ylabel("Angle (deg)")
    a.grid(True)

plt.tight_layout()
plt.savefig("separated_motion.png", dpi=200)
plt.show()
