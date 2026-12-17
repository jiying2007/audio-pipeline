#!/usr/bin/env python3
"""Read the frozen source witness; independently check numeric parity and exposure."""
import hashlib, json, tarfile, pathlib, numpy as np
ROOT = pathlib.Path('/mnt/data/fe03-next-lt3')
A = pathlib.Path('/mnt/data/audio-pipeline-f07-lt2-science-20261128.tar.gz')
H = lambda b: hashlib.sha256(b).hexdigest()
assert A.stat().st_size == 95738949
with A.open('rb') as f: assert hashlib.file_digest(f,'sha256').hexdigest() == '7069cabd592baefe6df7ff06b7499124afbb4390e7598a2eea917386d0fda0f9'
with tarfile.open(A) as t:
    trace = t.extractfile('gain-observe/stderr.log').read()
assert H(trace) == '108028c34a74f8980978e1564104daed63f95f829b8c1c50e68e04a8effe8f33'
rows, observed = [], []
for line in trace.splitlines():
    if b'"kind":"aec3_joint_gain_control"' in line: rows.append(json.loads(line))
    elif b'"kind":"aec3_synthesis_selection"' in line: observed.append(json.loads(line))
assert len(rows) == len(observed) == 4000
assert [r['block_index'] for r in rows] == [r['block_index'] for r in observed] == list(range(4000))
expected = json.loads((ROOT/'result.json').read_text())
assert H((ROOT/'result.json').read_bytes()) == 'f253c132bdfca0421de77c910a2b76158180bc04ff3b6371f4edbf83bfdd851d'
assert expected['decision'] == 'NO_PRIMARY_STATE_CHANGE_ON_FROZEN_INPUT_NO_PROMOTION'
assert not expected['baseline_mismatch_indices'] and not expected['candidate']['changed_indices']
raw_b = np.array([r['residual_power'] for r in rows],dtype='<u4')
raw_u = np.array([r['unbounded_residual_power'] for r in rows],dtype='<u4')
assert raw_b.shape == raw_u.shape == (4000,65)
assert np.array_equal(raw_b,raw_u)
def sums(field):
    v = np.array([r[field] for r in rows],dtype='<u4').view('<f4')
    assert np.all(np.isfinite(v)) and np.all(v >= 0)
    return np.add.accumulate(v[:,1:16],axis=1,dtype=np.float32)[:,-1]
ne, echo, noise = [sums(field) for field in ('nearend_spectrum','unbounded_residual_power','cng_noise_spectrum')]
on = (echo < np.float32(.25)*ne) & (ne > np.float32(30)*noise)
off = (echo > np.float32(10)*ne) & (echo > np.float32(30)*noise)
trigger=hold=0
active=[];triggers=[]
for i in range(4000):
    trigger = min(12, trigger+1) if on[i] else max(0,trigger-1)
    hold = 50 if on[i] and trigger==12 else hold
    hold = max(0, hold-1) if not off[i] else 0
    active.append(hold>0); triggers.append(trigger)
assert active == [r['dominant_nearend_after_gain'] for r in observed]
assert sum(active)==790 and sum(active[1525:1976])==0
assert sum(on[1525:1976])==11 and max(triggers[1525:1976])==7
assert sum(off[1525:1976])==236
receipt={'status':'PASS_INDEPENDENT_STATE_AND_RAW_EXPOSURE_READBACK','method':'NumPy independent float32 prefix accumulation and scalar counter reconstruction; compare raw uint32 spectra before any float arithmetic','numpy_version':np.__version__,'trace_sha256':H(trace),'result_sha256':H((ROOT/'result.json').read_bytes()),'baseline_exact_state_matches':4000,'full_blocks':4000,'primary_blocks':451,'bounded_unbounded_full_vector_equal_blocks':4000,'bounded_unbounded_full_word_equal_count':int(np.sum(raw_b==raw_u)),'primary_equal_blocks':451,'primary_active_blocks':0,'primary_trigger_condition_blocks':int(np.sum(on[1525:1976])),'primary_max_trigger_counter':max(triggers[1525:1976]),'primary_exit_condition_blocks':int(np.sum(off[1525:1976])),'interpretation':'NO_RESIDUAL_SOURCE_EXPOSURE_IN_OBSERVED_TRACE; NO_PRIMARY_STATE_CHANGE is not evidence against the switch when bounded/unbounded spectra differ; fixed inputs do not model estimator feedback','new_native_calls':0,'new_speech_calls':0,'promotion_allowed':False}
with (ROOT/'independent-readback.json').open('x') as f: json.dump(receipt,f,indent=2,sort_keys=True,allow_nan=False); f.write('\n')
print(json.dumps(receipt,indent=2))
