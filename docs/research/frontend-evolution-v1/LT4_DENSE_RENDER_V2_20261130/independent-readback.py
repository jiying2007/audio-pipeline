#!/usr/bin/env python3
"""Independent byte/metric readback of the single frozen LT4 V2 run. No DSP."""
import argparse
from array import array
import hashlib
import json
import math
from pathlib import Path
import sys
import tarfile

PAIRS = ((1673, 1919, 0), (1673, 1919, 2), (1988, 1993, 0), (1988, 1993, 2))
NAMES = ('mic2.s16', 'beam.s16', 'render.s16', 'target.f64', 'echo.f64', 'baseline.s16', 'linear.f32')
# Original V1 published result at protected main 7ea6faea; exact 28 shared input/control hashes.
V1 = (
('6ca08c5e9c3d3c82e1b43a4bc37d5edb2927c95256e1bd4a9e517fd32c8bd648','a3a46c7831383dbc8e62838736062ff9ae044099195b53700440594522ce5dfe','ec5f3e272d4d3e06b0c8afd24a9f2dddeaec7df7ba4d2e74a8833d9e5e61758b','4d9d2e17edc8a72c39e17b195cbfa6d23b11fe026a00f676380e0d735c18a5f1','2a3033a93be9e5135b272f057ddd168367458aab89b7d8f36ea8a7fa2faef1ac','d87265b521aa84bedf3cca5461aeccdff535f77843eca138c2dade1f07017b30','d7784d0115a547993c6f339068eca8b78dcd9b4fb2d68e1311dfe0342ce65219'),
('33b0aa221c5463a88bcd38acd5b8c31bb8911fed34e23e7feda7b29e10fbbec6','65f0f8e13fc8162e754ecd2e196ea5b1e148ca8cba467f4da2ffe501d9b5c145','ec5f3e272d4d3e06b0c8afd24a9f2dddeaec7df7ba4d2e74a8833d9e5e61758b','38376e1abe2d97ae2bd28e2d009d1d22abd2693c0406d200986350d370481a24','2a3033a93be9e5135b272f057ddd168367458aab89b7d8f36ea8a7fa2faef1ac','2daa591bdfe05d61cec189ada42684537ee322b66c618cdf0e173205492fbb16','762c7fb87ab0dd53a6387fd3ad09cec81c29a88387945516f149077853acd4b8'),
('b533c9165621ceadf6520237cdf756e6385674e42e7dfbd50405b565fad354a1','83945dc7d3954075a6a0128e7f8a7825192f53b15eb0faa7fac01c7cdadde667','8436b3756cc62d7b67ab58b914e2354290ce5da2e34695278a3403cbf7a70cd4','7c8ee0c14dd03e0dc3e7cf6e43987401550b205a36c893a403732c6fce0c7914','5f37476c617de2db1f5c85d3baefa8b9f7b2479a63c6082c5f2c097242a5df91','b819658420be212b69ad78a354b5efc41abf329b5a7dbfac21234d891e2732fb','f1b4afe676e6c4d592704c509060ac6a3d031a3119527ccd93492b168d637a66'),
('e7038a88ffb4206b120c99a0491cc52cf5b72f09e37e4b67ccec96ce7f9d24a4','03fd8f9c295a4bd7f89b6d51112481c0924e877c037ae59fca48857100d80c3e','8436b3756cc62d7b67ab58b914e2354290ce5da2e34695278a3403cbf7a70cd4','2fe42bc101f0ebf39d906960c8c4ebd7a80373dec462b3e87443d1057e7dffb8','5f37476c617de2db1f5c85d3baefa8b9f7b2479a63c6082c5f2c097242a5df91','18b62b8432f2969680a8c680d1fc47f31c3aae4292874c8f9411a8243615d1f2','7bf61f6a29de08334d9cd196025eb150b777c108afb6b9e6d8508a4727f66e49'))
SOURCE = '2cb08ccd9a3144b268e3a0bf301e5890143b070074420bbd254ba10b5e0428ea'
METHOD = '6cb41ca6b9514156887ea7923ea952a91e07738d'

def check(ok, label):
    if not ok:
        raise ValueError(label)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load(p, kind):
    values = array(kind)
    values.frombytes(p.read_bytes())
    if sys.byteorder != 'little':
        values.byteswap()
    return values


def score(t, y_raw, e):
    y = [v / 32768.0 for v in y_raw]
    def score_near(left, right):
        left, right = left + 1600, right - 1600
        x, o = t[left:right], y[left+128:right+128]
        tt = math.fsum(a*a for a in x)
        a = math.fsum(u*v for u,v in zip(x,o))/tt
        ss = math.fsum((a*u)**2 for u in x)
        err = math.fsum((v-a*u)**2 for u,v in zip(x,o))
        return {'si_sdr_db':10*math.log10((ss+1e-12)/(err+1e-12)),
                'nmse':math.fsum((v-u)**2 for u,v in zip(x,o))/tt}
    far = []
    for left, right in ((16000,64000),(208000,240000)):
        left, right = left+1600, right-1600
        far.append(10*math.log10((math.fsum(v*v for v in e[left:right])+1e-12)/(math.fsum(v*v for v in y[left+128:right+128])+1e-12)))
    return {'near_only':score_near(64000,128000), 'double_talk':score_near(128000,192000),
            'far_attenuation_db':far,'endpoint_samples':sum(v in (-32768,32767) for v in y_raw),'peak':max(map(abs,y))}


def verify(root, source):
    check(sha(source)==SOURCE, 'source sha')
    with tarfile.open(source) as t:
        entries=t.getmembers(); check(len(entries)==45 and len({e.name for e in entries})==45 and all(e.isfile() for e in entries),'source archive membership')
        manifest=json.load(t.extractfile('manifest.json')); files=manifest['files']
        check(len(files)==44 and set(files)|{'manifest.json'}==set(e.name for e in entries),'manifest')
        check(manifest['confirmation_audio_members']==manifest['f05_audio_members']==0,'source role')
        for name,v in files.items():
            b=t.extractfile(name).read(); check(len(b)==v['bytes'] and hashlib.sha256(b).hexdigest()==v['sha256'],'source member '+name)
    result=json.loads((root/'result.json').read_text()); exec_info=json.loads((root/'execution.json').read_text()); eng=json.loads((root/'engineering.json').read_text())
    check(exec_info['frozen_commit']==METHOD and exec_info['source_archive_sha256']==SOURCE and eng['state_bytes']==12904 and eng['status']=='PASS_SYNTHETIC_ONLY','identity')
    check(result['speech_calls']==result['candidate_calls']==4 and result['capture_seconds']==64 and result['parameter_searches']==result['retries']==0 and result['wall_seconds']<=120,'budget')
    check(not any(result[k] for k in ('promotion_allowed','independent_blind','physical_target_measurement')),'authority')
    check(len(result['rows'])==4,'four cases')
    scalar_count=0; max_diff=0.; raw_count=0; frame_count=0; shared=0; summary=[]; case_rows=[]
    def compare(got,want):
        nonlocal scalar_count,max_diff
        if isinstance(want,dict):
            check(set(got)==set(want),'metric keys')
            for k in want: compare(got[k],want[k])
        elif isinstance(want,list):
            check(len(got)==len(want),'metric list length')
            for a,b in zip(got,want): compare(a,b)
        else:
            check(math.isfinite(got) and math.isfinite(want),'nonfinite')
            diff=abs(got-want); check(diff<=1e-10*max(1.,abs(got),abs(want)),'metric mismatch'); scalar_count+=1; max_diff=max(max_diff,diff)
    for ix,(a,b,d) in enumerate(PAIRS):
        row=result['rows'][ix]; check(row['pair']==[a,b] and row['mismatch_samples']==d,'pair')
        p=root/f'{a}-{b}-delay{d}'; hashes=row['raw_hashes']; check(set(hashes)|{'comparison.json'}=={f.name for f in p.iterdir()},'case file set')
        for k,v in hashes.items():
            check(sha(p/k)==v,'raw '+k); raw_count+=1
        for k,expected in zip(NAMES,V1[ix]):
            check(hashes[k]==expected,'V1 shared identity '+k); shared+=1
        check(json.loads((p/'comparison.json').read_text())==row,'comparison receipt')
        start=json.loads((p/'invocation-start.json').read_text()); end=json.loads((p/'invocation-end.json').read_text())
        check(start['attempt']==1 and start['capture_samples']==256000 and end['returncode']==0 and end['finished_monotonic_ns']>=start['started_monotonic_ns'],'invocation')
        meta=json.loads((p/'metadata.json').read_text()); check(meta['status']=='OK' and meta['completed_frames']==1600 and meta['output_sample_frames']==256000 and meta['algorithmic_latency_samples']==128 and meta['aec3_linear_observation']['tap_signal_delay_samples']==64,'native meta')
        frames=[json.loads(s) for s in (p/'frames.jsonl').read_text().splitlines()]
        check(len(frames)==1600 and all(f['frame_index']==i and f['output_sample_frames_emitted']==160*(i+1) for i,f in enumerate(frames)),'frames'); frame_count+=len(frames)
        mic=load(p/'mic2.s16','h'); target=load(p/'target.f64','d'); echo=load(p/'echo.f64','d'); baseline=load(p/'baseline.s16','h'); candidate=load(p/'candidate.s16','h'); linear=load(p/'linear.f32','f')
        check(len(mic)==512000 and all(len(x)==256000 for x in (target,echo,baseline,candidate,linear)) and all(math.isfinite(x) for x in linear),'array size/finite')
        bscore=score(target,baseline,echo); cscore=score(target,candidate,echo)
        compare(bscore,row['baseline']); compare(cscore,row['candidate'])
        delta={'double_si_sdr_db':cscore['double_talk']['si_sdr_db']-bscore['double_talk']['si_sdr_db'],'double_nmse':cscore['double_talk']['nmse']-bscore['double_talk']['nmse'],'near_si_sdr_db':cscore['near_only']['si_sdr_db']-bscore['near_only']['si_sdr_db'],'far_attenuation_db':[x-y for x,y in zip(cscore['far_attenuation_db'],bscore['far_attenuation_db'])],'endpoints':cscore['endpoint_samples']-bscore['endpoint_samples']}
        compare(delta,row['delta']); changed=sum(x!=y for x,y in zip(baseline,candidate)); stats=row['protector_stats']; check(changed==stats['changed'] and stats['samples']==256000,'candidate stats')
        guard=changed>0 and delta['double_si_sdr_db']>=0.5 and delta['double_nmse']<=0 and delta['near_si_sdr_db']>=-0.1 and min(delta['far_attenuation_db'])>=-0.5 and delta['endpoints']<=0 and stats['clips']==0
        check(guard==row['guards_pass'],'guard result'); summary.append(guard)
        case_rows.append({'pair':row['pair'],'mismatch_samples':d,'delta':row['delta'],'guards_pass':guard,'protector_stats':stats,'protector_host_elapsed_ns':row['protector_host_elapsed_ns'],'shared_input_hashes':{k:hashes[k] for k in NAMES},'candidate_sha256':hashes['candidate.s16']})
    check(scalar_count==88 and frame_count==6400 and shared==28 and raw_count==56 and not any(summary),'counts or disposition')
    check(result['decision']=='CANDIDATE_REJECTED_BY_FIXED_GUARDS_NO_PROMOTION','decision')
    return {'status':'PASS_INDEPENDENT_BYTE_AND_METRIC_READBACK_NO_NEW_DSP','frozen_method':METHOD,'raw_result_sha256':sha(root/'result.json'),'source_archive_sha256':SOURCE,'metric_scalar_comparisons':scalar_count,'maximum_absolute_metric_difference':max_diff,'frame_receipts_checked':frame_count,'raw_files_rehashed':raw_count,'source_files_rehashed':len(files),'v1_shared_hashes_equal':shared,'dual_mic_sample_frames':1024000,'new_native_calls':0,'new_speech_calls':0,'promotion_allowed':False},case_rows

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--actual',type=Path,required=True);p.add_argument('--source',type=Path,required=True);p.add_argument('--receipt',type=Path,required=True);p.add_argument('--public-summary',type=Path,required=True);a=p.parse_args();receipt,rows=verify(a.actual,a.source)
    result=json.loads((a.actual/'result.json').read_text()); public={k:v for k,v in result.items() if k!='rows'};public['rows']=rows;public['raw_result_sha256']=receipt['raw_result_sha256']; public['publication_scope']='derived-public-metric-and-hash-summary; original raw result and speech retained privately'
    for path,data in ((a.receipt,receipt),(a.public_summary,public)):
        with path.open('x') as f: json.dump(data,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
    print(json.dumps(receipt,sort_keys=True))
