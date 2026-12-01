"""HumaNus: causal offline WFLC prediction replay. No motor commands.
Run: python wflc_predict.py humannus_tremor_all.zip
"""
import argparse
from pathlib import Path
from zipfile import ZipFile
import numpy as np
import pandas as pd
from scipy.signal import butter, sosfilt, sosfilt_zi
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

FS = 100.0
FC = 2.0
F0 = 4.0
FMIN, FMAX = 3.0, 6.0
MU_W = 0.06
MU_F = 0.001
WARMUP = 2.0
MAX_GAP = 0.10
EXAMPLE = 'bno_live_tremor_example.csv'

class WFLC:
    """One-harmonic WFLC with normalized frequency update and bounds.
    omega is radians/sample; weights are in degrees. Only current/past input used.
    """
    def __init__(self):
        self.phase = 0.0
        self.omega = 2*np.pi*F0/FS
        self.a = self.b = 0.0

    def update(self, sample, horizon):
        self.phase = (self.phase + self.omega) % (2*np.pi)
        s, c = np.sin(self.phase), np.cos(self.phase)
        error = sample - (self.a*s + self.b*c)
        gradient = self.a*c - self.b*s
        self.omega = float(np.clip(self.omega + MU_F*error*gradient / max(self.a**2 + self.b**2, 1.0),
                                  2*np.pi*FMIN/FS, 2*np.pi*FMAX/FS))
        self.a += MU_W*error*s
        self.b += MU_W*error*c
        phase_future = self.phase + self.omega*horizon
        pred = self.a*np.sin(phase_future) + self.b*np.cos(phase_future)
        return pred, self.omega*FS/(2*np.pi)


def replay(t, y, h):
    # Causal zero-order hold: no linear interpolation with future samples.
    grid = t[0] + np.arange(int(np.floor((t[-1]-t[0])*FS))+1)/FS
    idx = np.searchsorted(t, grid, side='right')-1
    signal = y[idx]
    sos = butter(2, FC, fs=FS, output='sos')
    low, _ = sosfilt(sos, signal, zi=sosfilt_zi(sos)*signal[0])
    residual = signal-low
    model = WFLC()
    pred, freq = np.array([model.update(float(x),h) for x in residual]).T
    # Forecast made at k is compared to reference at k+h, not at k.
    k = np.arange(int(WARMUP*FS), len(grid)-h)
    target = residual[k+h]
    future = pred[k]
    persistence = residual[k]
    return dict(time=grid[k+h], actual=target, prediction=future,
                persistence=persistence, frequency=freq[k], issue_time=grid[k])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('zipfile',type=Path)
    parser.add_argument('--horizon-ms',type=float,default=40.0)
    parser.add_argument('--out',type=Path,default=Path('wflc_results'))
    parser.add_argument('--example', default=EXAMPLE, metavar='CSV_NAME',
                        help='ZIP member basename for the Roll example (default: %(default)s).')
    args=parser.parse_args()
    h=int(round(args.horizon_ms*FS/1000))
    if not 1 <= h <= 20:
        parser.error('Use a horizon from 10 to 200 ms (rounded to 10 ms).')
    args.out.mkdir(parents=True,exist_ok=True)
    rows=[]; example=None; fallback=None
    with ZipFile(args.zipfile) as z:
        for name in sorted(z.namelist()):
            if not name.endswith('.csv') or '__MACOSX' in name: continue
            d=pd.read_csv(z.open(name))
            cols=['time_s','bno1_roll_deg','bno1_pitch_deg','is_new']
            if not set(cols).issubset(d.columns): continue
            d=d.loc[d['is_new'].eq(1),cols[:3]].dropna().sort_values('time_s').drop_duplicates('time_s')
            arr=d.to_numpy(dtype=float,copy=True)
            arr=arr[np.isfinite(arr).all(axis=1)]
            if len(arr)<2: continue
            arr[:,0]-=arr[0,0]
            cuts=np.where(np.diff(arr[:,0])>MAX_GAP)[0]+1
            segments=[s for s in np.split(arr,cuts) if len(s)>2 and s[-1,0]-s[0,0]>=5]
            for j,axis in [(1,'Roll'),(2,'Pitch')]:
                chunks=[]
                for seg in segments:
                    y=np.rad2deg(np.unwrap(np.deg2rad(seg[:,j])))
                    chunks.append(replay(seg[:,0],y,h))
                if not chunks: continue
                combined={key:np.concatenate([c[key] for c in chunks]) for key in chunks[0]}
                a=combined['actual']; p=combined['prediction']; b=combined['persistence']
                rmse=lambda e: float(np.sqrt(np.mean(e**2)))
                m,base,zero=rmse(a-p),rmse(a-b),rmse(a)
                rows.append(dict(file=name,axis=axis,segments=len(chunks),evaluated_samples=len(a),
                                 horizon_ms=h*1000/FS,wflc_rmse_deg=m,persistence_rmse_deg=base,
                                 zero_rmse_deg=zero,frequency_median_hz=float(np.median(combined['frequency'])),
                                 wflc_better_than_persistence=m<base))
                longest=max(chunks,key=lambda c: len(c['time']))
                if fallback is None: fallback=(name,axis,longest)
                if Path(name).name==args.example and axis=='Roll': example=(name,axis,longest)
    if not rows: raise ValueError('No eligible single-IMU data found.')
    df=pd.DataFrame(rows); df.to_csv(args.out/'prediction_summary.csv',index=False)
    name,axis,c=example or fallback
    pd.DataFrame(c).to_csv(args.out/'example_prediction.csv',index=False)
    start=5.0 if c['time'][0]<=5 and c['time'][-1]>=8 else c['time'][0]
    sl=(c['time']>=start)&(c['time']<=start+3)
    fig,ax=plt.subplots(figsize=(7,3.3))
    ax.plot(c['time'][sl],c['actual'][sl],color='black',lw=1.1,label='Measured residual')
    ax.plot(c['time'][sl],c['prediction'][sl],color='#246c42',lw=1.1,ls='--',label=f'WFLC ({h*1000/FS:.0f} ms ahead)')
    ax.set(xlabel='Target time (s)',ylabel=f'{axis} residual (deg)')
    ax.legend(frameon=False,fontsize=9); fig.tight_layout()
    fig.savefig(args.out/'prediction_compare.png',dpi=300); plt.close(fig)
    fig,ax=plt.subplots(figsize=(7,2.7))
    ax.plot(c['issue_time'],c['frequency'],color='#246c42',lw=1)
    ax.set(xlabel='Time (s)',ylabel='Estimated frequency (Hz)',ylim=(2.8,6.2))
    fig.tight_layout(); fig.savefig(args.out/'frequency_tracking.png',dpi=300); plt.close(fig)
    print(f'Files evaluated: {df.file.nunique()} / axis records: {len(df)}')
    print(f'Prediction horizon: {h*1000/FS:.0f} ms (experimental setting, not measured hardware delay)')
    print(f'Example: {name} ({axis})')
    print(f'Mean per-file-axis RMSE: WFLC={df.wflc_rmse_deg.mean():.3f} deg, persistence={df.persistence_rmse_deg.mean():.3f} deg, zero={df.zero_rmse_deg.mean():.3f} deg')
    print(f'WFLC beats persistence: {df.wflc_better_than_persistence.sum()}/{len(df)} file-axis records')
    print(f'Saved: {args.out.resolve()}')
    print('Offline forecast evaluation only; no actual motor compensation measured.')

if __name__=='__main__':
    main()
