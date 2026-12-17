#!/usr/bin/env python3
"""Read-only LT4 energy-accounting diagnostic, not an acoustic candidate.

Use the already-disclosed development result and its exact retained raw bytes.
No DSP, no new prediction, no parameter search, no lag fitting, no reserved data.
Target and echo are read only for offline metric accounting, never as controls.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import struct
import tarfile
from pathlib import Path, PurePosixPath

ARCHIVE_BYTES = 27871851
ARCHIVE_SHA = 'ab40876c9d5777734cbe53ac9928ba9e83d2e472a75dee0204d6d30879041f13'
MANIFEST_SHA = '9522e394fd6de462d240abbbef600c007939120e5de45c3070ca0a4562552190'
RESULT_SHA = 'a1ca5157549a2656ea26d8d1ec3c2dcdf87234e2945b66f55a01ac3868f22d7c'
PLAN_BLOB = 'f4261448007b5f686d69b8d66ca5eb7bdd66f029'
CASES = ((1673, 1919, 0), (1673, 1919, 2), (1988, 1993, 0), (1988, 1993, 2))
# Same frozen scoring windows; no alternative alignment or selection.
SPANS = (('far1', 16000, 64000), ('near', 64000, 128000),
         ('double', 128000, 192000), ('far2', 208000, 240000))
RATE, DELAY, EDGE, N = 16000, 128, 1600, 256000
EPS = 1e-12
TOL = 1e-10
FAR_GUARD_DB = -0.5


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def dot(a, b):
    need(len(a) == len(b), 'shape')
    return math.fsum(x*y for x, y in zip(a, b))


def energy_decomposition(base, candidate, target):
    need(len(base) == len(candidate) == len(target) > 0, 'invalid shape')
    d = [y-x for x, y in zip(base, candidate)]
    e0 = [x-t for x, t in zip(base, target)]
    e1 = [y-t for y, t in zip(candidate, target)]
    b0, b1, q, cross = dot(e0,e0), dot(e1,e1), dot(d,d), 2*dot(e0,d)
    need(all(math.isfinite(v) for v in (b0,b1,q,cross)), 'nonfinite energy')
    residual = (b1-b0) - (q+cross)
    need(abs(residual) <= TOL*max(1.,b0,b1,q,abs(cross)), 'energy identity')
    return {'baseline_error_energy':b0, 'candidate_error_energy':b1,
            'correction_energy':q,'twice_error_correction_inner_product':cross,
            'net_error_energy_change':b1-b0,'identity_residual':residual,
            'correction_rms':math.sqrt(q/len(d)),
            'changed_samples_in_span':sum(x!=y for x,y in zip(base,candidate))}


def self_test():
    for b,c,t,want in [([1.,2.],[2.,3.],[0.,0.],(2.,6.,8.)),
                       ([1.,0.],[0.,1.],[0.,0.],(2.,-2.,0.)),
                       ([1.,2.],[1.,2.],[1.,2.],(0.,0.,0.))]:
        j=energy_decomposition(b,c,t)
        need(tuple(j[x] for x in ('correction_energy','twice_error_correction_inner_product','net_error_energy_change'))==want,'synthetic identity')
    for args in (([1.],[1.,2.],[0.]),([float('nan')],[0.],[0.]),([],[],[])):
        try: energy_decomposition(*args)
        except ValueError: pass
        else: raise ValueError('invalid input accepted')


def read_archive(path):
    need(path.is_file() and not path.is_symlink() and path.stat().st_size == ARCHIVE_BYTES,'archive identity')
    with path.open('rb') as stream:
        need(hashlib.file_digest(stream,'sha256').hexdigest()==ARCHIVE_SHA,'archive digest')
    with tarfile.open(path,'r:gz') as tar:
        items=tar.getmembers(); names=[m.name for m in items]
        need(len(items)==75==len(set(names)) and all(m.isfile() and not PurePosixPath(m.name).is_absolute() and '..' not in PurePosixPath(m.name).parts for m in items),'member set')
        manifest=tar.extractfile('archive-manifest.json').read()
        need(sha(manifest)==MANIFEST_SHA,'manifest identity')
        rows=json.loads(manifest)['files']
        need(set(rows)==set(names)-{'archive-manifest.json'},'manifest coverage')
        def get(name):
            need(name in rows,'unlisted payload')
            member=tar.getmember(name); row=rows[name]
            need(member.size==row['bytes'] and member.size<=4*1024*1024,'payload bound')
            data=tar.extractfile(member).read()
            need(len(data)==row['bytes'] and sha(data)==row['sha256'],'member digest '+name)
            return data
        raw=get('actual/result.json'); need(sha(raw)==RESULT_SHA,'prior result identity')
        prior=json.loads(raw)
        need(prior['decision']=='CANDIDATE_REJECTED_BY_FIXED_GUARDS_NO_PROMOTION' and len(prior['rows'])==4 and prior['speech_calls']==4,'prior study state')
        output=[]
        for (a,b,delay),old in zip(CASES,prior['rows']):
            need(old['pair']==[a,b] and old['mismatch_samples']==delay and old['guards_pass'] is False,'fixed case order')
            prefix=f'actual/{a}-{b}-delay{delay}/'
            data={name:get(prefix+name) for name in ('baseline.s16','candidate.s16','target.f64','echo.f64')}
            for name,raw in data.items():
                need(sha(raw)==old['raw_hashes'][name],'prior case hash')
                need(len(raw)==N*(2 if name.endswith('s16') else 8),'payload samples')
            base=struct.unpack(f'<{N}h',data['baseline.s16']); cand=struct.unpack(f'<{N}h',data['candidate.s16'])
            target=struct.unpack(f'<{N}d',data['target.f64']); echo=struct.unpack(f'<{N}d',data['echo.f64'])
            windows=[]
            for label,l,r in SPANS:
                l+=EDGE; r-=EDGE; x=base[l+DELAY:r+DELAY]; y=cand[l+DELAY:r+DELAY]; t=target[l:r]
                q=energy_decomposition([v/32768. for v in x],[v/32768. for v in y],t)
                row={'span':label,'reference_sample_range':[l,r],'output_sample_range':[l+DELAY,r+DELAY],**q}
                if label.startswith('far'):
                    need(all(v==0 for v in t),'far target must be zero')
                    # Exact S16 integer numerator proof: no rounding in energy identity.
                    d=[v-u for u,v in zip(x,y)]
                    b0=sum(u*u for u in x); b1=sum(v*v for v in y); dd=sum(v*v for v in d); cross=2*sum(u*v for u,v in zip(x,d))
                    need(b1-b0==dd+cross,'integer far identity')
                    e=dot(echo[l:r],echo[l:r]); den0=q['baseline_error_energy']+EPS; den1=q['candidate_error_energy']+EPS
                    far0=10*math.log10((e+EPS)/den0); far1=10*math.log10((e+EPS)/den1); change=far1-far0
                    i=0 if label=='far1' else 1
                    need(abs(change-old['delta']['far_attenuation_db'][i])<=TOL,'prior attenuation reconciliation')
                    budget=den0*(10**(-FAR_GUARD_DB/10)-1.)
                    row.update({'integer_energy_numerators':{'baseline':b0,'candidate':b1,'correction':dd,'cross':cross,'delta':b1-b0},
                                'far_attenuation_delta_db':change,'far_guard_db':FAR_GUARD_DB,
                                'allowed_net_energy_increase':budget,
                                'excess_over_energy_budget':q['net_error_energy_change']-budget,
                                'cross_term_sign':'positive' if cross>0 else 'negative' if cross<0 else 'zero',
                                'guard_failed':change<FAR_GUARD_DB,
                                'self_energy_exceeds_budget':q['correction_energy']>budget})
                else:
                    norm=dot(t,t); need(norm>0,'empty target')
                    delta_nmse=q['net_error_energy_change']/norm
                    want=old['delta']['double_nmse'] if label=='double' else old['candidate']['near_only']['nmse']-old['baseline']['near_only']['nmse']
                    need(abs(delta_nmse-want)<=TOL,'prior NMSE reconciliation')
                    row.update({'target_energy':norm,'nmse_delta':delta_nmse})
                windows.append(row)
            output.append({'pair':[a,b],'mismatch_samples':delay,'windows':windows})
    return output


def run(path):
    self_test(); rows=read_archive(path)
    far=[w for row in rows for w in row['windows'] if w['span'].startswith('far')]
    double=[w for row in rows for w in row['windows'] if w['span']=='double']
    failed=[w for w in far if w['guard_failed']]
    return {'status':'COMPLETE_DISCLOSED_DEVELOPMENT_ENERGY_ACCOUNTING_ONLY','archive_sha256':ARCHIVE_SHA,'prior_result_sha256':RESULT_SHA,'plan_git_blob':PLAN_BLOB,'cases':rows,
            'summary':{'far_windows':len(far),'failed_far_windows':len(failed),
                       'failed_with_positive_cross_term':sum(w['cross_term_sign']=='positive' for w in failed),
                       'failed_with_nonpositive_cross_term':sum(w['cross_term_sign']!='positive' for w in failed),
                       'failed_with_correction_self_energy_over_budget':sum(w['self_energy_exceeds_budget'] for w in failed),
                       'double_windows':len(double),'double_windows_with_negative_cross_term':sum(w['twice_error_correction_inner_product']<0 for w in double),
                       'double_windows_with_lower_error_energy':sum(w['net_error_energy_change']<0 for w in double)},
            'decision':'DESCRIPTIVE_ERROR_ENERGY_ACCOUNTING_NO_NEW_CANDIDATE_NO_PROMOTION',
            'new_dsp_calls':0,'new_speech_calls':0,'parameter_searches':0,'reserved_audio_reads':0,'promotion_allowed':False,
            'limits':'Exact accounting of previous outputs; no new acoustic result, deployment gate, near-end detector qualification, independent generalization or echo-cause attribution. Target/echo used only for read-only metric reconciliation.'}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--self-test',action='store_true');p.add_argument('--archive',type=Path);p.add_argument('--output',type=Path);a=p.parse_args()
    if a.self_test:
        need(a.archive is None and a.output is None,'self-test cannot read archive');self_test();print('PASS_LT5_ENERGY_ACCOUNTING_SYNTHETIC_ONLY')
    else:
        need(a.archive is not None and a.output is not None and not a.output.exists(),'explicit input and fresh output')
        with a.output.open('x',encoding='utf-8') as f:
            try: result=run(a.archive)
            except Exception as exc:
                json.dump({'status':'FAILED_CLOSED','error':str(exc),'new_dsp_calls':0,'promotion_allowed':False},f,indent=2,sort_keys=True);f.write('\n');raise
            json.dump(result,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
