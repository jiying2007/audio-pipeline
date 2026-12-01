#!/usr/bin/env python3
"""Independent byte-only composition replay: frozen tuple authority + integer bisection."""
import argparse,hashlib,json
from pathlib import Path
from lt11_lease_readback import Authority
from lt12_composition_fixture import streams,residual,malformed,N

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sqrt_bisect(x):
    lo,hi=0,1<<32
    while hi-lo>1:
        mid=(hi+lo)//2
        if mid*mid<=x:lo=mid
        else:hi=mid
    return lo

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,required=True);ap.add_argument('--plan',type=Path,required=True);ap.add_argument('--plan-sha256',required=True);ap.add_argument('--result',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);a=ap.parse_args()
    need(not a.output.exists() and sha(a.plan)==a.plan_sha256,'plan/output');p=json.loads(a.plan.read_text());r=json.loads((a.result/'result.json').read_text())
    for row in p['sources']:need(sha(a.root/Path(row['path']).name)==row['sha256'],'source')
    for k,v in r['raw_sha256'].items():need(sha(a.result/k)==v,'raw result hash')
    counts=dict(status_counts=dict.fromkeys(map(str,range(4)),0),bound_calls=0,unadmitted_bound_calls=0,nonvalid_positive=0,physical_or_restoration=0,valid_zero_bound_positive=0,invalid_zero_high_residual_abstentions=0,exact_fields=0)
    for bucket,stream in streams():
        cases=steps=0
        with (a.result/(bucket+'.jsonl')).open() as f:
            for name,ordinal,events in stream:
                auth=Authority();grant_proof=None;cases+=1
                for idx,event in enumerate(events):
                    req,op,sp,_,_=event;c,d,n,pattern=residual(event,ordinal,idx)
                    state_status,lease,state=auth.step((None if malformed(req,c,d,n) else req,op,sp))
                    if sp:
                        if state_status!=3:grant_proof=None
                        elif req['has_grant']==1:grant_proof=(req['grant']['serial'],req['grant']['issued'])
                    serial,issued=grant_proof or (0,0)
                    o=[0]*8
                    if state_status==3:
                        need(grant_proof and serial==auth.serial and issued<auth.lease[0],'grant proof')
                        vals=[max(0,sqrt_bisect(sum(int(x)**2 for x in v))-u)**2 for v,u in ((c,auth.lease[2]),(d,auth.lease[3]))]
                        o=[3 if max(vals)>0 else 2,3,1,4 if max(vals)>0 else 3,*vals,0,0]
                    elif state_status!=0:o[:2]=[1,state_status]
                    status=o[0];out=o if op else None
                    line=f.readline();need(bool(line),'missing row');need(json.loads(line)==[name,idx,pattern,status,out,state,serial,issued],(bucket,name,idx,'independent row mismatch'))
                    steps+=1;counts['status_counts'][str(status)]+=1
                    if out is not None:
                        counts['bound_calls']+=out[2];counts['unadmitted_bound_calls']+=int(out[2]!=0 and out[1]!=3);counts['nonvalid_positive']+=int(out[1]!=3 and bool(out[4] or out[5]));counts['physical_or_restoration']+=int(bool(out[6] or out[7]));counts['valid_zero_bound_positive']+=int(status==3 and state[9:]==[0,0]);counts['invalid_zero_high_residual_abstentions']+=int(out[1]!=3 and pattern==5 and c is not None and d is not None and n==N and out[2]==0)
                    counts['exact_fields']+=1+len(state)+2+(len(out) if out is not None else 0)
            need(not f.readline(),'extra row')
        counts[bucket+'_cases']=cases;counts[bucket+'_steps']=steps
    need(counts==r['counts'],'aggregate mismatch');need(all(counts[k]==0 for k in ('unadmitted_bound_calls','nonvalid_positive','physical_or_restoration')),'unsafe outputs')
    receipt=dict(status='PASS_INDEPENDENT_LEASE_BOUND_COMPOSITION_READBACK_NO_C',method_commit=r['method_commit'],result_sha256=sha(a.result/'result.json'),raw_sha256=r['raw_sha256'],plan_sha256=a.plan_sha256,counts=counts,rows_checked=sum(counts[b+'_steps'] for b in ('exhaustive','boundary','composition')),physical_authority=False,physical_certificate=False,promotion_allowed=False,new_c_calls=0,new_native_dsp_calls=0,new_aec3_calls=0,real_audio_reads=0)
    a.output.write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n');print(json.dumps(receipt,sort_keys=True))
if __name__=='__main__':main()
