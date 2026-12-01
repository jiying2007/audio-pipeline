#!/usr/bin/env python3
"""One fixed, speaker-disjoint development comparison; research only."""
import argparse
import ctypes as C
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import tarfile
import time
import numpy as np

ARCHIVE = '2cb08ccd9a3144b268e3a0bf301e5890143b070074420bbd254ba10b5e0428ea'
SOURCE_ARCHIVE = '7069cabd592baefe6df7ff06b7499124afbb4390e7598a2eea917386d0fda0f9'
BIN = 'da0b8d18cbb52fe569e077b2c096918fd10c68a2d67d71e626309ccf0ea7b8b2'
LIB = '34ec6f84a33e7e6f315a262246c11163dd659946868a14428f9440d14b3d040f'
PROTECTOR_SHA = 'b4d09d661f5b1060fcbf778525ebec092750d3f52efd2880b96c71e96c2dfecc'
RECEIPT = '3f685297e8f173ef017c8bc8b06a20c02ebd26c756ab2d5670bbc1e6eba84795'
PAIRS = ((1673, 1919), (1988, 1993))
GEOMETRIES = (0, 2)  # broadside, fixed two-sample target mismatch
RATE = 16000
N = 16*RATE
DELAY = 128
HOP = 160
# Fixed schedule; labels are used only in the generator and scorer.
NEAR_SPANS = ((4*RATE, 8*RATE), (8*RATE, 12*RATE))
FAR_SPANS = ((1*RATE, 4*RATE), (13*RATE, 15*RATE))
# One fixed candidate and one unmodified baseline; four native AEC calls total.


def need(value, msg):
    if not value:
        raise ValueError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def hash_file(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def write_json(path, value):
    with path.open('x', encoding='utf-8') as f:
        json.dump(value, f, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n')


def read_member(t, name, max_bytes=16*1024*1024):
    m = [m for m in t.getmembers() if m.name == name]
    need(len(m) == 1 and m[0].isfile() and 0 <= m[0].size <= max_bytes, 'member ' + name)
    return t.extractfile(m[0]).read()


def sources(path):
    need(path.is_file() and not path.is_symlink() and path.stat().st_size == 6178772 and hash_file(path) == ARCHIVE, 'source archive identity')
    with tarfile.open(path) as t:
        manifest = json.loads(read_member(t, 'manifest.json'))
        files = manifest['files']
        need(len(files) == 44 and len(t.getmembers()) == 45 and set(t.getnames()) == set(files) | {'manifest.json'}, 'source membership')
        # Byte-only readback; this archive is already development-only.
        need(manifest['confirmation_audio_members'] == manifest['f05_audio_members'] == 0, 'reserved data')
        for name, row in files.items():
            raw = read_member(t, name)
            need(len(raw) == row['bytes'] and sha(raw) == row['sha256'], 'source byte drift ' + name)
        receipt = read_member(t, 'development/receipt.json')
        need(sha(receipt) == RECEIPT, 'admission receipt')
        receipt = json.loads(receipt)
        need(receipt['status'] == 'PASS_FIXED_DEVELOPMENT_SOURCE_ONLY' and receipt['speakers'] == [1673, 1919, 1988, 1993] and receipt['globally_unseen_or_blind'] is False and receipt['speaker_disjoint_from_F07'] is True, 'role changed')
        windows = {}
        for row in receipt['selected_source_rows']:
            need(row['role'] == 'fresh-fixed-development' and row['speaker'] in (1673,1919,1988,1993), 'not development')
            raw = read_member(t, 'development/' + row['window_file'])
            need(len(raw) == 128000 and sha(raw) == row['window_sha256'], 'window changed')
            windows[row['speaker']] = np.frombuffer(raw, dtype='<i2').astype(np.float64)/32768
        need(set(windows) == {1673,1919,1988,1993}, 'window set')
        return windows


def shifted(x, lag):
    y = np.zeros_like(x)
    if lag:
        y[lag:] = x[:-lag]
    else:
        y[:] = x
    return y


def quant(x):
    q = np.where(x >= 0, np.floor(x*32768+0.5), np.ceil(x*32768-0.5))
    need(np.all(np.isfinite(q)) and np.max(q) <= 32767 and np.min(q) >= -32768, 'input clipping')
    return q.astype('<i2')


def generate(near, far, mismatch):
    # Normalize each fixed window once using only its own RMS; fixed near and
    # render RMS = 0.04, common deterministic headroom, no metric optimization.
    near = near * (.04 / math.sqrt(float(np.mean(near*near))))
    far = far * (.04 / math.sqrt(float(np.mean(far*far))))
    target = np.concatenate((np.zeros(4*RATE), near, near, np.zeros(4*RATE)))
    render = np.concatenate((far, np.zeros(4*RATE), far, far))
    # Fixed synthetic multipath, deliberately different per microphone.
    e0 = .65*shifted(render, 80) + .23*shifted(render, 161) + .12*shifted(render, 303)
    e1 = .58*shifted(render, 83) + .30*shifted(render, 165) - .10*shifted(render, 299)
    near1 = shifted(target, mismatch)
    cap = np.column_stack((target+e0, near1+e1))
    # Same input to both methods: broadside two-mic average feeding mono AEC3.
    mic = quant(cap)
    beam = quant(mic.astype(np.float64).mean(axis=1)/32768)
    return mic, beam, quant(render), (target+near1)/2, (e0+e1)/2


class Protect:
    def __init__(self, path):
        self.lib = C.CDLL(str(path))
        self.lib.lt4_state_bytes.restype = C.c_size_t
        self.lib.lt4_reset.argtypes = [C.c_void_p]
        self.lib.lt4_reset.restype = None
        self.lib.lt4_stats.argtypes = [C.c_void_p, C.POINTER(C.c_uint64)]
        self.lib.lt4_stats.restype = None
        self.lib.lt4_process.argtypes = [C.c_void_p] + [C.c_void_p]*5 + [C.c_size_t]
        self.lib.lt4_process.restype = C.c_int
        self.bytes = self.lib.lt4_state_bytes()
        need(0 < self.bytes <= 16384, 'state bound')

    def process(self, mic, render, base, linear, cuts):
        n = len(base)
        need(mic.shape == (n,2) and len(render) == len(linear) == n and sum(cuts) == n, 'shape')
        state = C.create_string_buffer(self.bytes)
        self.lib.lt4_reset(state)
        out = np.empty(n, dtype='<i2')
        i = 0
        for k in cuts:
            arrays = [mic[i:i+k], render[i:i+k], base[i:i+k], linear[i:i+k], out[i:i+k]]
            rc = self.lib.lt4_process(state, *[a.ctypes.data for a in arrays], k)
            need(rc == 0, 'protection failure ' + str(rc))
            i += k
        stats = (C.c_uint64*4)()
        self.lib.lt4_stats(state, stats)
        return out, dict(zip(('samples','active','changed','clips'), map(int,stats)))


def self_test(p):
    rng = np.random.default_rng(1729)
    n = 4096
    mic = rng.integers(-3000,3000,(n,2),dtype=np.int16)
    base = rng.integers(-1500,1500,n,dtype=np.int16)
    render = rng.integers(-3000,3000,n,dtype=np.int16)
    linear = rng.uniform(-.08,.08,n).astype('<f4')
    a, sa = p.process(mic, render, base, linear, [n])
    b, sb = p.process(mic, render, base, linear, [160]*25+[96])
    need(np.array_equal(a,b) and sa == sb and sa['changed'] > 0, 'stream chunk parity / exposure')
    z, sz = p.process(mic, np.zeros_like(render), base, linear, [n])
    need(np.array_equal(z,base) and sz['changed']==sz['active']==0, 'silence pass-through')
    m2,r2,b2,l2 = [x.copy() for x in (mic,render,base,linear)]
    m2[2048:]*=-1; r2[2048:]*=-1; b2[2048:]*=-1; l2[2048:]*=-1
    v, _ = p.process(m2,r2,b2,l2,[n])
    need(np.array_equal(a[:2048],v[:2048]), 'future changed prefix')
    need(np.array_equal(a[:128],base[:128]), 'startup delay')
    l2[128] = np.nan
    try:
        p.process(m2,r2,b2,l2,[n])
    except ValueError as exc:
        need('protection failure -2' in str(exc), 'wrong nonfinite rejection')
    else:
        raise ValueError('nonfinite accepted')
    return {'status':'PASS_SYNTHETIC_ONLY','tests':5,'state_bytes':p.bytes,'sample_count':n,'changed_samples':sa['changed'],'chunk_exact':True,'future_prefix_exact':True,'zero_render_exact':True,'new_speech_calls':0}


def metrics(ref, output, echo):
    y = output.astype(np.float64)/32768
    def span(a,b):
        a += 1600; b -= 1600  # fixed 100ms exclusion at each segment edge
        return ref[a:b], y[a+DELAY:b+DELAY]
    near = []
    for a,b in NEAR_SPANS:
        t,v=span(a,b)
        tt=float(t@t); need(tt>1e-12, 'empty target')
        alpha=float(v@t)/tt
        proj=alpha*t; error=v-proj
        near.append({'si_sdr_db':10*math.log10((float(proj@proj)+1e-12)/(float(error@error)+1e-12)),
                     'nmse':float((v-t)@(v-t))/tt})
    far = []
    for a,b in FAR_SPANS:
        a+=1600; b-=1600; z=y[a+DELAY:b+DELAY]; e=echo[a:b]
        far.append(10*math.log10((float(e@e)+1e-12)/(float(z@z)+1e-12)))
    return {'near_only':near[0], 'double_talk':near[1], 'far_attenuation_db':far,
            'endpoint_samples':int(np.count_nonzero((output==-32768)|(output==32767))), 'peak':float(np.max(np.abs(y)))}


def run(a):
    start=time.monotonic()
    root=a.output.resolve(); need(not root.exists(), 'fresh result root'); root.mkdir()
    runner=a.runner.resolve(); library=runner.parent/'lib/libwebrtc-audio-processing-2.so.1'
    need(hash_file(runner)==BIN and hash_file(library)==LIB, 'native identity')
    need(hash_file(a.protector.resolve()) == PROTECTOR_SHA, 'protector binary identity')
    p=Protect(a.protector.resolve())
    write_json(root/'engineering.json', self_test(p))
    env={'PATH':'/usr/bin:/bin','LC_ALL':'C','LD_LIBRARY_PATH':str(library.parent)}
    runtime=subprocess.check_output(['ldd',str(runner)],env=env,text=True,timeout=10)
    paths={}
    for line in runtime.splitlines():
        words=line.split();
        if not words or words[0]=='linux-vdso.so.1': continue
        path=Path(words[2] if len(words)>2 and words[1]=='=>' else words[0]).resolve()
        need(path.is_file(),'runtime unresolved');paths[path.name]=hash_file(path)
    # Exact previously qualified local runtime dependencies, no new AEC build.
    expected={'libwebrtc-audio-processing-2.so.1':LIB,'libstdc++.so.6.0.33':'972bb2a18b71140dab0240f8a1f68ab3fb1d56bcd4c4f824a91b70888faf5a00','libgcc_s.so.1':'30c61ab012a4241bed033725a09b61f5fdd3bb7df95ee852d0b096520524c7af','libc.so.6':'fa430b8f298f817a266046af84a77533185ad6fc4406c7d3787b5a0a0c207826','libm.so.6':'6d567d53e895273ca14a1f9dc164fc6c8d39aed2f60aa46a733c2784228915f3','ld-linux-x86-64.so.2':'438c546d8e8cc48496bf3a95f753051afd9db66a629a74e31a9ded71586b56e0'}
    # Use digest set to accommodate only the symlink-resolved SONAME spelling.
    need(len(paths)==len(expected) and set(paths.values())==set(expected.values()), 'previous native host dependency drift')
    write_json(root/'execution.json',{'frozen_commit':a.commit,'runner_sha256':BIN,'library_sha256':LIB,'protector_sha256':hash_file(a.protector),'runtime_libraries':paths,'machine':platform.machine(),'os_release_sha256':hash_file(Path('/etc/os-release')),'numpy':np.__version__,'source_archive_sha256':ARCHIVE,'retry_budget':0,'call_budget':4,'wall_seconds_ceiling':120,'promotion_allowed':False})
    windows=sources(a.source); rows=[]
    for pair in PAIRS:
        for mismatch in GEOMETRIES:
            need(time.monotonic()-start<100,'experiment deadline')
            folder=root/f'{pair[0]}-{pair[1]}-delay{mismatch}';folder.mkdir()
            mic,beam,render,target,echo=generate(windows[pair[0]],windows[pair[1]],mismatch)
            for name,arr in [('mic2.s16',mic),('beam.s16',beam),('render.s16',render),('target.f64',target.astype('<f8')),('echo.f64',echo.astype('<f8'))]:
                (folder/name).write_bytes(arr.tobytes())
            cmd=[str(runner),'--mode','aec3','--mic-channels','1','--channel-map','0','--mic',str(folder/'beam.s16'),'--render',str(folder/'render.s16'),'--output',str(folder/'baseline.s16'),'--metadata',str(folder/'metadata.json'),'--frame-times',str(folder/'frames.jsonl'),'--aec3-export-mode','factory-on','--linear-output',str(folder/'linear.f32'),'--aec3-synthesis-selection','observe']
            write_json(folder/'invocation-start.json',{'command':cmd,'started_monotonic_ns':time.monotonic_ns(),'attempt':1,'capture_samples':N})
            with (folder/'stdout.log').open('xb') as stdout,(folder/'stderr.log').open('xb') as stderr:
                rc=subprocess.run(cmd,stdout=stdout,stderr=stderr,env=env,timeout=min(20,120-(time.monotonic()-start)),check=False)
            write_json(folder/'invocation-end.json',{'returncode':rc.returncode,'finished_monotonic_ns':time.monotonic_ns()})
            need(rc.returncode==0,'native process failure')
            meta=json.loads((folder/'metadata.json').read_text());need(meta['status']=='OK' and meta['completed_frames']==N//HOP and meta['output_sample_frames']==N and meta['algorithmic_latency_samples']==128 and meta['aec3_linear_observation']['tap_signal_delay_samples']==64 and meta['aec3_linear_observation']['output_samples']==N,'native identity or frame continuity')
            frames=[json.loads(s) for s in (folder/'frames.jsonl').read_text().splitlines()]
            need(len(frames)==N//HOP and all(x['frame_index']==i and x['output_sample_frames_emitted']==(i+1)*HOP for i,x in enumerate(frames)),'frame sequence')
            base=np.fromfile(folder/'baseline.s16',dtype='<i2');linear=np.fromfile(folder/'linear.f32',dtype='<f4')
            need(len(base)==len(linear)==N and np.isfinite(linear).all(),'output length')
            begin=time.monotonic_ns(); y,stats=p.process(mic,render,base,linear,[HOP]*(N//HOP));elapsed=time.monotonic_ns()-begin
            (folder/'candidate.s16').write_bytes(y.tobytes())
            m0,m1=metrics(target,base,echo),metrics(target,y,echo)
            d={'double_si_sdr_db':m1['double_talk']['si_sdr_db']-m0['double_talk']['si_sdr_db'],'double_nmse':m1['double_talk']['nmse']-m0['double_talk']['nmse'],'near_si_sdr_db':m1['near_only']['si_sdr_db']-m0['near_only']['si_sdr_db'],'far_attenuation_db':[a-b for a,b in zip(m1['far_attenuation_db'],m0['far_attenuation_db'])],'endpoints':m1['endpoint_samples']-m0['endpoint_samples']}
            guard=stats['changed']>0 and d['double_si_sdr_db']>=.5 and d['double_nmse']<=0 and d['near_si_sdr_db']>=-.1 and min(d['far_attenuation_db'])>=-.5 and d['endpoints']<=0 and stats['clips']==0
            row={'pair':list(pair),'mismatch_samples':mismatch,'baseline':m0,'candidate':m1,'delta':d,'guards_pass':bool(guard),'protector_stats':stats,'protector_host_elapsed_ns':elapsed,'raw_hashes':{f.name:hash_file(f) for f in sorted(folder.iterdir())}}
            write_json(folder/'comparison.json',row);rows.append(row)
    need(len(rows)==4 and time.monotonic()-start<=120 and hash_file(runner)==BIN and hash_file(library)==LIB,'budget or identity')
    write_json(root/'result.json',{'status':'COMPLETE_FIXED_DEVELOPMENT_DIAGNOSTIC','decision':'DEVELOPMENT_DIRECTION_ONLY_NO_PROMOTION' if all(r['guards_pass'] for r in rows) else 'CANDIDATE_REJECTED_BY_FIXED_GUARDS_NO_PROMOTION','rows':rows,'speech_calls':4,'capture_seconds':64,'candidate_calls':4,'retries':0,'parameter_searches':0,'promotion_allowed':False,'physical_target_measurement':False,'independent_blind':False,'wall_seconds':time.monotonic()-start})

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--protector',type=Path,required=True);p.add_argument('--self-test',action='store_true');p.add_argument('--source',type=Path);p.add_argument('--runner',type=Path);p.add_argument('--output',type=Path);p.add_argument('--commit')
    a=p.parse_args()
    if a.self_test:
        need(a.source is a.runner is a.output is a.commit is None,'self-test only');print(json.dumps(self_test(Protect(a.protector.resolve())),sort_keys=True))
    else:
        need(a.source is not None and a.runner is not None and a.output is not None and a.commit is not None and len(a.commit)==40,'explicit frozen source')
        try:run(a)
        except Exception as exc:
            if a.output.is_dir() and not (a.output/'failure.json').exists(): write_json(a.output/'failure.json',{'status':'FAILED_CLOSED','reason':str(exc),'promotion_allowed':False})
            raise
