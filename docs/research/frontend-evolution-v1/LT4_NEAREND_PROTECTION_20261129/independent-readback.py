#!/usr/bin/env python3
"""Independent stdlib-only byte/metric readback, no import of study or native code."""
import array
import hashlib
import json
import math
from pathlib import Path
import sys
import tarfile

BASE = Path(__file__).resolve().parent
ROOT = BASE / 'actual'
N = 256000
RATE = 16000
DELAY = 128
SOURCE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path('/mnt/data/lt4-development-only-source-20261129.tar.gz')


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def unpack(raw, code):
    a = array.array(code)
    a.frombytes(raw)
    if sys.byteorder != 'little':
        a.byteswap()
    return a


def pack(a):
    if sys.byteorder != 'little':
        a.byteswap()
    return a.tobytes()


def q(x):
    v = x*32768
    n = math.floor(v+.5) if v>=0 else math.ceil(v-.5)
    need(-32768 <= n <= 32767, 'input endpoint overflow')
    return n


def normalize(x):
    a = [v/32768 for v in x]
    g = .04 / math.sqrt(math.fsum(v*v for v in a)/len(a))
    return [v*g for v in a]


def metric(t, e, y):
    near=[]
    for start, end in ((64000,128000),(128000,192000)):
        a,b=start+1600,end-1600
        count=b-a
        tt=math.fsum(t[i]**2 for i in range(a,b))
        cross=math.fsum(t[i]*y[i+DELAY]/32768 for i in range(a,b))
        g=cross/tt
        p=math.fsum((g*t[i])**2 for i in range(a,b))
        err=math.fsum((y[i+DELAY]/32768-g*t[i])**2 for i in range(a,b))
        near.append({'si_sdr_db':10*math.log10((p+1e-12)/(err+1e-12)), 'nmse':math.fsum((y[i+DELAY]/32768-t[i])**2 for i in range(a,b))/tt})
    far=[]
    for start,end in ((16000,64000),(208000,240000)):
        a,b=start+1600,end-1600
        far.append(10*math.log10((math.fsum(e[i]**2 for i in range(a,b))+1e-12)/(math.fsum((y[i+DELAY]/32768)**2 for i in range(a,b))+1e-12)))
    return {'near_only':near[0], 'double_talk':near[1], 'far_attenuation_db':far,'endpoint_samples':sum(v in (-32768,32767) for v in y),'peak':max(abs(v) for v in y)/32768}


def compare(actual, declared, path=''):
    global maximum, checks
    if isinstance(actual, dict):
        need(set(actual)==set(declared),'keys '+path)
        for k in actual: compare(actual[k],declared[k],path+'/'+k)
    elif isinstance(actual,list):
        need(len(actual)==len(declared),'list '+path)
        for i,(a,b) in enumerate(zip(actual,declared)): compare(a,b,path+'/'+str(i))
    else:
        if isinstance(actual,float):
            delta=abs(actual-declared);maximum=max(maximum,delta)
            need(math.isfinite(actual) and delta<=1e-9,'metric '+path)
        else: need(actual==declared,'value '+path)
        checks+=1


need(file_sha(SOURCE)=='2cb08ccd9a3144b268e3a0bf301e5890143b070074420bbd254ba10b5e0428ea','source digest')
with tarfile.open(SOURCE) as t:
    names=t.getnames();need(len(names)==len(set(names))==45,'archive members')
    m=json.load(t.extractfile('manifest.json'))
    need(m['f05_audio_members']==m['confirmation_audio_members']==0,'role')
    for name,row in m['files'].items():
        item=t.getmember(name);raw=t.extractfile(item).read()
        need(item.isfile() and len(raw)==row['bytes'] and sha(raw)==row['sha256'],'source hash')
    windows={speaker:normalize(unpack(t.extractfile(f'development/speaker-{speaker}.s16').read(),'h')) for speaker in (1673,1919,1988,1993)}
result=json.loads((ROOT/'result.json').read_text());execution=json.loads((ROOT/'execution.json').read_text());engineering=json.loads((ROOT/'engineering.json').read_text())
need(result['speech_calls']==result['candidate_calls']==4 and result['capture_seconds']==64 and result['retries']==result['parameter_searches']==0 and result['promotion_allowed'] is False,'budget')
need(execution['frozen_commit']=='1ad5f1956cc62d4735581ff47b401c086320a09f','freeze')
need(engineering['status']=='PASS_SYNTHETIC_ONLY' and engineering['chunk_exact'] and engineering['future_prefix_exact'] and engineering['zero_render_exact'],'preflight')
need(file_sha(BASE/'lt4_nearend_protect.c')=='d021e08bc990e2b9d1d956bbb0689567b55ed89b75b75792e26d4ab6e7952467','C source')
need(file_sha(BASE/'lt4_nearend_study.py')=='ae681e001b0294235f72530f8881de9d67feecd1dec0fe0abf45a8b8ce6169de','study source')
need(file_sha(BASE/'liblt4_nearend_protect.so')==execution['protector_sha256'],'protector binary')
need(file_sha(BASE/'bin/webrtc-aec3-selection-runner')==execution['runner_sha256'] and file_sha(BASE/'bin/lib/libwebrtc-audio-processing-2.so.1')==execution['library_sha256'],'AEC3 identity')
need([(tuple(r['pair']),r['mismatch_samples']) for r in result['rows']]==[((1673,1919),0),((1673,1919),2),((1988,1993),0),((1988,1993),2)],'case schedule')
maximum=0.;checks=0;raw_files=0;rows=[]
for r in result['rows']:
    p0,p1=r['pair'];lag=r['mismatch_samples'];d=ROOT/f'{p0}-{p1}-delay{lag}'
    need(json.loads((d/'comparison.json').read_text())==r,'case receipt')
    need(set(x.name for x in d.iterdir())==set(r['raw_hashes'])|{'comparison.json'},'case file set')
    for name,digest in r['raw_hashes'].items():
        need(file_sha(d/name)==digest,'case member '+name);raw_files+=1
    near=[0.]*64000+windows[p0]+windows[p0]+[0.]*64000
    render=windows[p1]+[0.]*64000+windows[p1]+windows[p1]
    actual_mic=unpack((d/'mic2.s16').read_bytes(),'h');actual_beam=unpack((d/'beam.s16').read_bytes(),'h');actual_render=unpack((d/'render.s16').read_bytes(),'h');target=unpack((d/'target.f64').read_bytes(),'d');echo=unpack((d/'echo.f64').read_bytes(),'d')
    need(len(actual_mic)==2*N and len(actual_beam)==len(actual_render)==len(target)==len(echo)==N,'input sizes')
    def delay(a,i,k): return a[i-k] if i>=k else 0.
    max_in=0.
    for i in range(N):
        e0=.65*delay(render,i,80)+.23*delay(render,i,161)+.12*delay(render,i,303)
        e1=.58*delay(render,i,83)+.30*delay(render,i,165)-.10*delay(render,i,299)
        near1=delay(near,i,lag);m0=q(near[i]+e0);m1=q(near1+e1)
        need(actual_mic[2*i]==m0 and actual_mic[2*i+1]==m1 and actual_render[i]==q(render[i]),'input PCM regeneration')
        expected_beam=q((m0+m1)/65536)
        need(actual_beam[i]==expected_beam,'beam regeneration')
        max_in=max(max_in,abs(target[i]-(near[i]+near1)/2),abs(echo[i]-(e0+e1)/2))
    need(max_in<1e-12,'target/echo regeneration')
    y0=unpack((d/'baseline.s16').read_bytes(),'h');y1=unpack((d/'candidate.s16').read_bytes(),'h');lin=unpack((d/'linear.f32').read_bytes(),'f');need(len(y0)==len(y1)==len(lin)==N and all(math.isfinite(v) and -1<=v<=1 for v in lin),'output bytes')
    meta=json.loads((d/'metadata.json').read_text());frames=[json.loads(s) for s in (d/'frames.jsonl').read_text().splitlines()];need(meta['status']=='OK' and meta['algorithmic_latency_samples']==128 and meta['aec3_linear_observation']['tap_signal_delay_samples']==64 and meta['completed_frames']==1600 and len(frames)==1600,'AEC3 metadata')
    need(all(f['frame_index']==i and f['input_sample_frames_available']==f['output_sample_frames_emitted']==(i+1)*160 and f['algorithmic_latency_samples']==128 for i,f in enumerate(frames)),'frame continuity')
    cmd=json.loads((d/'invocation-start.json').read_text());end=json.loads((d/'invocation-end.json').read_text());need(cmd['attempt']==1 and cmd['capture_samples']==N and end['returncode']==0 and end['finished_monotonic_ns']>cmd['started_monotonic_ns'],'call receipt')
    m0,m1=metric(target,echo,y0),metric(target,echo,y1);compare(m0,r['baseline']);compare(m1,r['candidate'])
    delta={'double_si_sdr_db':m1['double_talk']['si_sdr_db']-m0['double_talk']['si_sdr_db'],'double_nmse':m1['double_talk']['nmse']-m0['double_talk']['nmse'],'near_si_sdr_db':m1['near_only']['si_sdr_db']-m0['near_only']['si_sdr_db'],'far_attenuation_db':[a-b for a,b in zip(m1['far_attenuation_db'],m0['far_attenuation_db'])],'endpoints':m1['endpoint_samples']-m0['endpoint_samples']};compare(delta,r['delta'])
    changed=sum(a!=b for a,b in zip(y0,y1));need(changed==r['protector_stats']['changed'] and y0[:128]==y1[:128] and y0[65600+128:126400+128]==y1[65600+128:126400+128],'changed / silent prefix')
    guard=changed>0 and delta['double_si_sdr_db']>=.5 and delta['double_nmse']<=0 and delta['near_si_sdr_db']>=-.1 and min(delta['far_attenuation_db'])>=-.5 and delta['endpoints']<=0 and r['protector_stats']['clips']==0
    need(guard==r['guards_pass'],'guard changed')
    rows.append({'pair':[p0,p1],'mismatch_samples':lag,'input_regenerated_sample_frames':N,'target_echo_max_abs_difference':max_in,'changed_samples':changed,'near_only_scored_pcm_exact':True,'guards_pass':guard,'delta':delta})
need(not any(r['guards_pass'] for r in rows) and result['decision']=='CANDIDATE_REJECTED_BY_FIXED_GUARDS_NO_PROMOTION','terminal decision')
receipt={'status':'PASS_INDEPENDENT_BYTE_AND_METRIC_READBACK_NO_NEW_DSP','source_archive_sha256':file_sha(SOURCE),'result_sha256':file_sha(ROOT/'result.json'),'execution_sha256':file_sha(ROOT/'execution.json'),'metric_scalar_comparisons':checks,'maximum_absolute_metric_difference':maximum,'raw_files_rehashed':raw_files,'source_files_rehashed':44,'frame_receipts_checked':6400,'cases':rows,'new_native_calls':0,'new_speech_calls':0,'promotion_allowed':False,'decision':result['decision']}
with (BASE/'independent-readback.json').open('x') as f:json.dump(receipt,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
print(json.dumps({k:v for k,v in receipt.items() if k!='cases'},sort_keys=True))
