#!/usr/bin/env python3
"""Separate batch QR/SVD readback of the LT6 prior-frame observer. Synthetic only."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import numpy as np

N, H, START = 1280, 160, 640
DELAYS = [0,32,64,96,128,160,192,224]
IDS = ('modeled_far','common_near','unmodeled_far','coherent_near_alias',
       'differential_near','silent_render','rank_deficient')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def generator(seed, amplitude):
    values = np.empty(N, dtype=np.int64)
    for i in range(N):
        seed = ((seed << 13) ^ seed) & 0xffffffff
        seed = (seed >> 17) ^ seed
        seed = ((seed << 5) ^ seed) & 0xffffffff
        values[i] = (seed % (amplitude // 4))*8 - amplitude
    return values


def reconstruct():
    r = generator(0x6d2b79f5,4096)
    near = generator(0x9e3779b9,1024)
    def shift(d):
        return np.r_[np.zeros(d,dtype=np.int64),r[:N-d]] if d else r.copy()
    left = shift(32)//2 + shift(96)//4
    right = shift(32)//4 - shift(128)//8
    v = near.copy(); v[:START] = 0
    u = shift(47)//4; u[:START] = 0
    z = np.zeros(N,dtype=np.int64)
    return dict(zip(IDS,(
        np.column_stack((r,left,right)),
        np.column_stack((r,left+v,right+v)),
        np.column_stack((r,left+u,right+u)),
        np.column_stack((r,left+u,right+u)),
        np.column_stack((r,left+v,right-v)),
        np.column_stack((z,near,near)),
        np.column_stack((z+1024,z+512,z+256)),
    )))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--result',type=Path,required=True)
    parser.add_argument('--expected-result-sha256',required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    data=args.result.read_bytes()
    result_sha=hashlib.sha256(data).hexdigest()
    require(result_sha==args.expected_result_sha256,'result identity')
    j=json.loads(data)
    require(j['status']=='PASS_SYNTHETIC_CONTRACT_WITH_IDENTIFIABILITY_COUNTEREXAMPLE'
            and j['promotion_allowed'] is False and not j['restoration_implemented']
            and j['new_speech_calls']==j['new_native_dsp_calls']==j['real_audio_reads']==0,
            'result disposition')
    cases=reconstruct()
    require(tuple(row['id'] for row in j['cases'])==IDS,'case order')
    counters={'inputs':0,'frames':0,'statuses':0,'integer_energies':0,'floating_energies':0,'previous_fit_ids':0,'next_fit_flags':0}
    max_rel=0.;max_abs=0.
    ranks=[]
    for item in j['cases']:
        name=item['id'];a=cases[name];r=a[:,0];y=a[:,1:]
        require(hashlib.sha256(a.astype('<i2').tobytes()).hexdigest()==item['input_sha256'],'input digest '+name)
        counters['inputs']+=1
        reg=np.column_stack([np.r_[np.zeros(d,dtype=np.int64),r[:N-d]] if d else r for d in DELAYS])
        prior=None;prior_id=None
        for i,receipt in enumerate(item['frames']):
            require(receipt['frame']==i and receipt['sample_range']==[i*H,(i+1)*H],'frame order')
            ix=slice(i*H,(i+1)*H);x=reg[ix];t=y[ix]
            exposure=int(np.sum(x*x));render=int(r[ix]@r[ix]);mic=[int(t[:,k]@t[:,k]) for k in range(2)]
            require((receipt['basis_energy'],receipt['render_energy'],receipt['mic_energy'])==(exposure,render,mic),'integer energy')
            counters['integer_energies']+=4
            expected='NO_RENDER_REFERENCE' if exposure==0 else 'NO_PRIOR_FIT' if prior is None else 'OBSERVED'
            require(receipt['status']==expected,'status '+name+str(i));counters['statuses']+=1
            require(receipt['fit_source_frame']==(prior_id if expected=='OBSERVED' else None),'prior fit frame');counters['previous_fit_ids']+=1
            if expected=='OBSERVED':
                e=t.astype(np.float64)-x@prior
                vals=[float(e[:,0]@e[:,0]),float(e[:,1]@e[:,1]),
                      float(np.sum(((e[:,0]+e[:,1])/2)**2)),float(np.sum(((e[:,0]-e[:,1])/2)**2))]
                old=receipt['residual_energy']+[receipt['common_energy'],receipt['differential_energy']]
                for aa,bb in zip(vals,old):
                    d=abs(aa-bb);rel=d/max(1.,abs(aa),abs(bb));max_rel=max(max_rel,rel);max_abs=max(max_abs,d)
                    require(rel<=1e-10,'independent residual energy '+name+str(i));counters['floating_energies']+=1
            else:
                require(receipt['residual_energy'] is None and receipt['common_energy'] is None and receipt['differential_energy'] is None,'abstention')
            # Direct least squares on the raw design matrix rather than Gram elimination.
            w,_,rank,_=np.linalg.lstsq(x.astype(np.float64),t.astype(np.float64),rcond=1e-6)
            prior=w if rank==8 else None;prior_id=i if rank==8 else None
            require(receipt['next_fit_valid']==(rank==8),'independent fit rank '+name+str(i));counters['next_fit_flags']+=1
            ranks.append({'case':name,'frame':i,'rank':int(rank)})
            counters['frames']+=1
    a,b=j['cases'][2:4]
    require(np.array_equal(cases[a['id']],cases[b['id']]) and a['frames']==b['frames']
            and a['fixture_truth_not_observer_input']!=b['fixture_truth_not_observer_input'],'ambiguity')
    require(counters['inputs']==7 and counters['frames']==56 and j['distinct_observable_streams']==6
            and all(x['pass'] for x in j['checks']) and j['checks_passed']==len(j['checks']),'inventory')
    out={'status':'PASS_INDEPENDENT_BATCH_OBSERVABILITY_READBACK_NO_DSP',
         'frozen_method':j['method_commit'],'result_sha256':result_sha,'numpy_version':np.__version__,
         'counts':counters,'maximum_absolute_energy_difference_s16_squared':max_abs,
         'maximum_relative_energy_difference':max_rel,'ambiguity_byte_exact':True,
         'rank_receipts':ranks,'new_speech_calls':0,'new_native_dsp_calls':0,'real_audio_reads':0,
         'promotion_allowed':False}
    with args.output.open('x') as f:
        json.dump(out,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
    print(json.dumps({k:v for k,v in out.items() if k!='rank_receipts'},sort_keys=True))

if __name__=='__main__':
    main()
