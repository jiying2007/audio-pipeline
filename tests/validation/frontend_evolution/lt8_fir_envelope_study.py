#!/usr/bin/env python3
"""Finite FIR-box envelope on four already disclosed development Render windows.
No real microphone, restoration, parameter fit, threshold search or promotion.
"""
from __future__ import annotations
import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
import tarfile
import numpy as np

ARCHIVE = '2cb08ccd9a3144b268e3a0bf301e5890143b070074420bbd254ba10b5e0428ea'
ADMISSION = 'f77a897bf9681af2c09f57515b99fb2d7ca072dc93371d438e872579e39f801e'
WINDOWS = {
    1673: '0a31d8351163780c076cf008900cb752d61e1331b495cd7c334aa5b2893ba6c3',
    1919: '6b17455c1f95a98c4a3a2e8367dd83ad86cbebb075d3e2860903dc7f34b00877',
    1988: '4474af34396e386218daca165f4a04ce08dc07b8c104647e70135dbde0084d0e',
    1993: '7f4427fa0934e6eb7fbaac81b8331c742762d7b6ad85e23771bc75dc3f038fa7',
}
LAGS = (0, 32, 47, 128)
BOXES = {'common': (8, 4, 2, 2), 'differential': (3, 2, 2, 1)}
Q, N, SAMPLES = 256, 160, 64000
DECISION = 'FINITE_MODEL_ENVELOPE_ONLY_NO_PHYSICAL_CERTIFICATE_NO_RESTORATION_NO_PROMOTION'

def need(ok, reason):
    if not ok:
        raise ValueError(reason)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def file_sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def write(path, obj):
    with path.open('x', encoding='utf-8') as f:
        json.dump(obj, f, sort_keys=True, indent=2, allow_nan=False)
        f.write('\n')

def read_source(path):
    need(path.is_file() and not path.is_symlink() and path.stat().st_size == 6178772
         and file_sha(path) == ARCHIVE, 'admitted source archive identity')
    windows, accesses = {}, []
    with tarfile.open(path, 'r:gz') as t:
        members = t.getmembers()
        need(len(members) == 45 and all(x.isfile() for x in members)
             and len(set(t.getnames())) == 45, 'source member inventory')
        def read(name):
            m = t.getmember(name)
            need(m.isfile() and m.size <= 1000000, 'selected member contract')
            accesses.append(name)
            return t.extractfile(m).read()
        manifest = json.loads(read('manifest.json'))
        files = manifest['files']
        need(len(files) == 44 and set(t.getnames()) == set(files) | {'manifest.json'}
             and manifest['confirmation_audio_members'] == manifest['f05_audio_members'] == 0
             and manifest['promotion_allowed'] is False, 'source role inventory')
        def admitted(name):
            raw = read(name)
            need(len(raw) == files[name]['bytes'] and sha(raw) == files[name]['sha256'], 'member hash ' + name)
            return raw
        receipt = json.loads(admitted('development/receipt.json'))
        need(receipt['status'] == 'PASS_FIXED_DEVELOPMENT_SOURCE_ONLY'
             and receipt['source_admission_digest'] == ADMISSION
             and receipt['speakers'] == list(WINDOWS) and receipt['confirmation_audio_reads'] == receipt['f05_audio_reads'] == 0
             and receipt['globally_unseen_or_blind'] is False
             and receipt['previously_used_for_spatial_development'] is True
             and receipt['promotion_allowed'] is False, 'source authority')
        for row in receipt['selected_source_rows']:
            speaker = row['speaker']; name = 'speaker-' + str(speaker) + '.s16'
            need(speaker in WINDOWS and speaker not in windows and row['role'] == 'fresh-fixed-development'
                 and row['window_file'] == name and row['window_sha256'] == WINDOWS[speaker]
                 and row['window_frames'] == SAMPLES, 'window role')
            raw = admitted('development/' + name)
            need(len(raw) == 2*SAMPLES and sha(raw) == WINDOWS[speaker], 'window identity')
            windows[speaker] = np.frombuffer(raw, dtype='<i2').astype(np.int64)
    need(list(windows) == list(WINDOWS) and len(accesses) == 6, 'fixed payload access')
    return windows, accesses

def ceil_norm(numerator_energy):
    n = math.isqrt(numerator_energy)
    return (n + int(n*n < numerator_energy) + Q - 1)//Q

def coefficients(box):
    a = [tuple(s*b for s,b in zip(signs,box)) for signs in itertools.product((-1,1), repeat=4)]
    half = tuple(b//2 for b in box)
    a.extend(((0,0,0,0), half, tuple(v if i%2==0 else -v for i,v in enumerate(half))))
    return np.array(a, dtype=np.int64)

def witness():
    # Two valid adjacent lag-history rows, padded as a design matrix, not a
    # full render waveform continuation. Separate Q=1 algebraic example.
    a = np.zeros((N,2), dtype=np.int64)
    a[:2] = ((1,1),(-1,1))
    v = np.array(list(itertools.product((-1,1), repeat=2)), dtype=np.int64)
    gram = a.T @ a
    fixed = int(np.max(np.einsum('vi,ij,vj->v',v,gram,v)))
    vary = int(np.sum(np.sum(np.abs(a),axis=1)**2))
    need(fixed == 4 and vary == 8 and vary > math.isqrt(fixed)**2, 'fixed algebraic witness')
    return {'rows': [[1,1],[-1,1]], 'other_design_rows_zero': N-2, 'q':1,
            'box':[1,1], 'maximum_constant_numerator_energy':fixed,
            'maximum_varying_numerator_energy':vary, 'fixed_bound_violated':True}

def update(summary, row):
    summary['frames'] += 1
    summary['constant_evaluations'] += 19
    summary['varying_witnesses'] += 1
    summary['varying_exceeds_fixed_upper'] += int(row['varying_exceeds_fixed_upper'])
    summary['zero_fixed_upper_frames'] += int(row['u_fixed'] == 0)
    summary['sum_u_fixed'] += row['u_fixed']
    summary['sum_u_vary'] += row['u_vary']
    summary['max_u_fixed'] = max(summary['max_u_fixed'], row['u_fixed'])
    summary['max_u_vary'] = max(summary['max_u_vary'], row['u_vary'])
    summary['max_upper_gap'] = max(summary['max_upper_gap'], row['u_vary'] - row['u_fixed'])

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--source', type=Path, required=True)
    ap.add_argument('--method', required=True)
    ap.add_argument('--expected-source-sha256', required=True)
    ap.add_argument('--output', type=Path, required=True)
    a = ap.parse_args()
    need(len(a.method)==40 and all(x in '0123456789abcdef' for x in a.method), 'frozen method identity')
    need(file_sha(Path(__file__)) == a.expected_source_sha256, 'study source hash')
    a.output.mkdir(parents=True, exist_ok=False)
    windows, accesses = read_source(a.source)
    totals = []
    with (a.output/'frames.jsonl').open('x', encoding='utf-8') as output:
        for speaker, render in windows.items():
            design = np.column_stack([np.concatenate((np.zeros(lag,dtype=np.int64),render[:SAMPLES-lag])) for lag in LAGS])
            for component, box in BOXES.items():
                b = np.array(box,dtype=np.int64); coeff = coefficients(box)
                summary = dict(speaker=speaker, component=component, frames=0, constant_evaluations=0,
                               varying_witnesses=0, varying_exceeds_fixed_upper=0, zero_fixed_upper_frames=0,
                               sum_u_fixed=0, sum_u_vary=0, max_u_fixed=0, max_u_vary=0, max_upper_gap=0)
                for i in range(SAMPLES//N):
                    x = design[i*N:(i+1)*N]
                    # int64 safety: sum(B)<=16; |numerator|<=524288; N=160.
                    gram = x.T @ x
                    m_fixed = int(np.max(np.einsum('vi,ij,vj->v',coeff[:16],gram,coeff[:16])))
                    m = np.abs(x) @ b
                    m_vary = int(m @ m)
                    u_fixed, u_vary = ceil_norm(m_fixed), ceil_norm(m_vary)
                    numerator = x @ coeff.T
                    actual = np.sign(numerator)*(np.abs(numerator)//Q)
                    energies = np.sum(actual*actual,axis=0)
                    varying = m//Q
                    e_vary = int(varying @ varying)
                    need(0 <= m_fixed <= m_vary and 0 <= u_fixed <= u_vary, 'envelope order')
                    need(np.all(energies <= u_fixed*u_fixed), 'constant-box bound violated')
                    need(e_vary <= u_vary*u_vary, 'varying-box bound violated')
                    row = dict(speaker=speaker,component=component,frame=i,start_sample=i*N,
                               m_fixed=m_fixed,m_vary=m_vary,u_fixed=u_fixed,u_vary=u_vary,
                               constant_e_max=int(np.max(energies[:16])),interior_e_max=int(np.max(energies[16:])),
                               e_vary=e_vary,varying_exceeds_fixed_upper=e_vary>u_fixed*u_fixed)
                    output.write(json.dumps(row,sort_keys=True,separators=(',',':'))+'\n')
                    update(summary,row)
                totals.append(summary)
    n = sum(x['frames'] for x in totals)
    need(n == 3200 and sum(x['constant_evaluations'] for x in totals)==60800
         and sum(x['varying_witnesses'] for x in totals)==3200, 'fixed run counts')
    result = dict(schema_version=1,status='PASS_FINITE_FIR_BOX_ENVELOPE_CONTRACT',decision=DECISION,
                  method_commit=a.method,source_sha256=file_sha(Path(__file__)),source_archive_sha256=ARCHIVE,
                  source_admission_digest=ADMISSION,source_role='PREVIOUSLY_DISCLOSED_DEVELOPMENT_RENDER_ONLY',
                  source_payload_accesses=accesses,windows={str(k):v for k,v in WINDOWS.items()},
                  frame_samples=N,rate_hz=16000,lags=list(LAGS),q=Q,boxes={k:list(v) for k,v in BOXES.items()},
                  component_frames=n,constant_evaluations=60800,varying_witnesses=3200,
                  constant_box_violations=0,varying_box_violations=0,
                  varying_exceeds_fixed_upper=sum(x['varying_exceeds_fixed_upper'] for x in totals),
                  source_component_summaries=totals,algebraic_witness=witness(),
                  frames_sha256=file_sha(a.output/'frames.jsonl'),real_render_windows_read=4,
                  confirmation_audio_reads=0,f05_audio_reads=0,old_score_reads=0,real_microphone_reads=0,
                  new_native_dsp_calls=0,new_aec3_calls=0,new_speech_calls=0,parameter_searches=0,retries=0,
                  independent_blind=False,physical_target_measurement=False,physical_certificate=False,
                  restoration_implemented=False,promotion_allowed=False,
                  python=platform.python_version(),numpy=np.__version__,machine=platform.machine())
    write(a.output/'result.json',result)
    print(json.dumps({k:result[k] for k in ('status','component_frames','constant_evaluations','varying_witnesses','varying_exceeds_fixed_upper','frames_sha256')},sort_keys=True))

if __name__ == '__main__':
    main()
