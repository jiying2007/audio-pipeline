#!/usr/bin/env python3
"""LT10 finite measured-RIR envelope transfer; research only."""
import argparse, hashlib, io, json, math, tarfile, time
from pathlib import Path
import numpy as np
import h5py
from scipy.signal import fftconvolve


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(p):
    with open(p, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def save(p, value):
    with open(p, 'x') as f:
        json.dump(value, f, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n')


def read_exact(tar, members, name, digest, size=None):
    m = members[name]
    need(m.isreg() and (size is None or m.size == size), 'member identity ' + name)
    data = tar.extractfile(m).read()
    need(len(data) == m.size and sha(data) == digest, 'member bytes ' + name)
    return data


def inventory(tar):
    ls = tar.getmembers()
    need(len(ls) == len({m.name for m in ls}), 'duplicate tar members')
    return {m.name: m for m in ls}


def load_inputs(plan, rir_archive, speech_archive):
    for file, key in [(rir_archive, 'rir_archive'), (speech_archive, 'speech_archive')]:
        p = plan[key]
        need(file.is_file() and file.stat().st_size == p['bytes'] and file_sha(file) == p['sha256'], key + ' exact archive')
    h, x = {}, {}
    with tarfile.open(rir_archive, 'r:gz') as t:
        members = inventory(t)
        for row in plan['rir_objects']:
            raw = read_exact(t, members, row['member'], row['sha256'], row['bytes'])
            with h5py.File(io.BytesIO(raw), 'r') as f:
                a = f['Data.IR']
                need(a.shape == (1,5,48000) and a.dtype.kind == 'f' and a.dtype.itemsize == 8, 'IR shape/type')
                need(np.array_equal(np.asarray(f['Data.SamplingRate']).ravel(), [48000]), 'native sample rate')
                need(np.all(np.asarray(f['Data.Delay']) == 0), 'raw coordinate metadata')
                need(np.array_equal(np.asarray(f['SourcePosition']).ravel(), plan['source_position']), 'source coordinates')
                need(np.array_equal(np.asarray(f['ReceiverPosition']).reshape(5,3), plan['receiver_positions']), 'receiver coordinates')
                a = np.asarray(a[0,:2,:], dtype=np.float64)
                need(a.shape == (2,48000) and np.isfinite(a).all(), 'selected IR finite')
                h[row['state']] = a
    with tarfile.open(speech_archive, 'r:gz') as t:
        members = inventory(t)
        receipt = json.loads(read_exact(t, members, 'prepared/result.json', plan['speech_receipt_sha256']))
        need(receipt['role'] == 'DEVELOPMENT_ONLY_SCOPE_SEPARATED_NOT_BLIND' and receipt['global_unseen_or_blind'] is False, 'speech role')
        need(receipt['promotion_allowed'] is False and receipt['acoustic_execution_allowed'] is False, 'source-only authority')
        for row in plan['speech_windows']:
            raw = read_exact(t, members, row['member'], row['sha256'], 128000)
            x[row['speaker']] = np.repeat(np.frombuffer(raw, dtype='<i2').astype(np.float64)/32768.0, 3)
    return h,x


def coeff_rows(d, g, states, cal):
    rows=[]
    for s in states:
        for i,name in enumerate(('common','differential')):
            excess = np.abs(d[s][i]) - g[i]
            row = dict(state=s,component=name,role='calibration' if s in cal else 'transfer',
                       exceed_taps=int(np.count_nonzero(excess>0)),max_excess=float(max(0.,np.max(excess))),
                       delta_l1=float(np.sum(np.abs(d[s][i]))),envelope_l1=float(np.sum(g[i])))
            if s in cal:
                need(row['exceed_taps']==0,'calibration coefficient dominance')
            rows.append(row)
    return rows


def energy(v):
    return np.sum(np.square(v.reshape(400,480)),axis=1,dtype=np.float64)


def aggregate(rows, coefficient):
    out=[]
    for c in coefficient:
        group=[r for r in rows if r['state']==c['state'] and r['component']==c['component']]
        need(len(group)==1600,'group cardinality')
        ratios=[r['ratio'] for r in group if r['ratio'] is not None]
        out.append(dict(**c,frames=len(group),violations=sum(r['violation'] for r in group),
                        zero_bounds=sum(r['ratio'] is None for r in group),
                        max_ratio=max(ratios) if ratios else None,
                        total_actual=math.fsum(r['actual_energy'] for r in group),
                        total_upper=math.fsum(r['upper_energy'] for r in group)))
    return out


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--plan',type=Path,required=True);ap.add_argument('--plan-sha256',required=True);ap.add_argument('--method',required=True);ap.add_argument('--rir',type=Path,required=True);ap.add_argument('--speech',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);args=ap.parse_args()
    need(file_sha(args.plan)==args.plan_sha256 and len(args.method)==40,'method contract identity')
    plan=json.loads(args.plan.read_text());need(file_sha(Path(__file__))==plan['sources']['producer']['sha256'],'producer identity')
    args.output.mkdir(exist_ok=False,parents=True)
    start=time.monotonic();h,x=load_inputs(plan,args.rir,args.speech)
    cal=plan['calibration_states'];states=cal+plan['transfer_states'];ref=h[plan['reference_state']]
    d={s: np.stack(((h[s][0]+h[s][1])/2-(ref[0]+ref[1])/2,
                       (h[s][0]-h[s][1])/2-(ref[0]-ref[1])/2)) for s in states}
    g=np.maximum(np.abs(d[cal[0]]),np.abs(d[cal[1]]));coeff=coeff_rows(d,g,states,cal)
    rows=[]
    for speaker,render in x.items():
        for i,name in enumerate(('common','differential')):
            b=fftconvolve(np.abs(render),g[i],mode='full')[:192000]
            need(np.isfinite(b).all() and np.min(b)>=-1e-11,'positive upper convolution')
            upper=energy(np.maximum(b,0.))
            for state in states:
                actual=energy(fftconvolve(render,d[state][i],mode='full')[:192000])
                need(np.isfinite(actual).all() and np.isfinite(upper).all(),'finite frame energy')
                for frame,(a,u) in enumerate(zip(actual,upper)):
                    a,u=float(a),float(u);violate=a>u+1e-12+1e-9*u
                    row=dict(speaker=speaker,state=state,component=name,frame=frame,
                             actual_energy=a,upper_energy=u,ratio=a/u if u>0 else None,violation=violate)
                    if state in cal: need(not violate,'calibration frame violation')
                    rows.append(row)
    need(len(rows)==32000 and len(coeff)==20,'fixed cardinality')
    with (args.output/'frames.jsonl').open('x') as f:
        for row in rows:f.write(json.dumps(row,separators=(',',':'),allow_nan=False)+'\n')
    ag=aggregate(rows,coeff)
    receipt=dict(status='PASS_FINITE_DESCRIPTIVE_ENVELOPE_TRANSFER',decision=plan['decision'],method=args.method,plan_sha256=args.plan_sha256,
                 frames=len(rows),coefficient_rows=coeff,aggregates=ag,calibration_frames=6400,transfer_frames=25600,
                 calibration_violations=sum(a['violations'] for a in ag if a['role']=='calibration'),
                 transfer_violations=sum(a['violations'] for a in ag if a['role']=='transfer'),
                 transfer_coeff_rows_exceeded=sum(a['exceed_taps']>0 for a in ag if a['role']=='transfer'),
                 raw_frames_sha256=file_sha(args.output/'frames.jsonl'),rir_archive_sha256=plan['rir_archive']['sha256'],speech_archive_sha256=plan['speech_archive']['sha256'],
                 physical_room_count=1,correlated_states=11,absolute_t0='UNKNOWN',independent_room=False,blind=False,
                 promotion_allowed=False,physical_certificate=False,restoration_implemented=False,new_aec3_calls=0,product_dsp_calls=0,asr_calls=0,retries=0,parameter_searches=0,
                 wall_seconds=time.monotonic()-start)
    save(args.output/'result.json',receipt)
    print(json.dumps({k:receipt[k] for k in ('status','frames','calibration_violations','transfer_violations','transfer_coeff_rows_exceeded','wall_seconds')},sort_keys=True))

if __name__=='__main__':main()
