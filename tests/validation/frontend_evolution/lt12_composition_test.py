#!/usr/bin/env python3
"""Actual C composition checked against frozen LT11 functional model + integer bound."""
import argparse, ctypes as C, hashlib, json, math
from pathlib import Path
from lt11_fixture import STATE_FIELDS,REQ_FIELDS,GRANT_FIELDS
from lt11_lease_test import Grant,Request,State,expected
from lt12_composition_fixture import streams,residual,malformed,OUT_FIELDS,N

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def need(ok,msg):
    if not ok:raise ValueError(msg)
class Composite(C.Structure):_fields_=[('lease',State),('accepted_serial',C.c_uint64),('accepted_issued',C.c_uint64)]
class Out(C.Structure):_fields_=[(x,C.c_uint64) for x in OUT_FIELDS]

def model(prior,serial,issued,event,a,b,n):
    r,op,sp,_,_=event
    # The wrapper rejects malformed sample contracts by issuing a null request
    # to the old authority. The original frozen reference supplies state semantics.
    invalid=malformed(r,a,b,n)
    s,o,new=expected(prior,(None if invalid else r,op,sp))
    out=[0]*len(OUT_FIELDS)
    if sp:
        if s!=3:serial=issued=0
        elif r['has_grant']==1:serial,issued=r['grant']['serial'],r['grant']['issued']
    if s==3:
        need(serial==new['highest_serial'] and issued<new['first'],'accepted grant provenance')
        lower=[max(0,math.isqrt(sum(x*x for x in v))-new[k])**2 for v,k in ((a,'common'),(b,'differential'))]
        out=[3 if any(lower) else 2,3,1,4 if any(lower) else 3,*lower,0,0]
    elif s!=0:out[0:2]=[1,s]
    return out[0],out if op else None,new,serial,issued

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,required=True);ap.add_argument('--plan',type=Path,required=True);ap.add_argument('--plan-sha256',required=True);ap.add_argument('--method',required=True);ap.add_argument('--library',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);a=ap.parse_args()
    need(sha(a.plan)==a.plan_sha256 and len(a.method)==40,'plan identity');p=json.loads(a.plan.read_text())
    for row in p['sources']:need(sha(a.root/Path(row['path']).name)==row['sha256'],'source identity')
    a.output.mkdir(parents=True,exist_ok=False)
    fn=C.CDLL(str(a.library.resolve())).lt12_step
    fn.argtypes=[C.POINTER(Composite),C.POINTER(Request),C.POINTER(C.c_int16),C.POINTER(C.c_int16),C.c_size_t,C.POINTER(Out)];fn.restype=C.c_int
    counts=dict(status_counts=dict.fromkeys(map(str,range(4)),0),bound_calls=0,unadmitted_bound_calls=0,nonvalid_positive=0,physical_or_restoration=0,valid_zero_bound_positive=0,invalid_zero_high_residual_abstentions=0,exact_fields=0)
    for bucket,stream in streams():
        cases=steps=0
        with (a.output/(bucket+'.jsonl')).open('x') as f:
            for name,ordinal,events in stream:
                s=Composite();prior=dict.fromkeys(STATE_FIELDS,0);serial=issued=0;cases+=1
                for idx,event in enumerate(events):
                    r,op,sp,_,_=event;c,d,n,pattern=residual(event,ordinal,idx)
                    want=model(prior,serial,issued,event,c,d,n)
                    req=Request(*(r[k] for k in REQ_FIELDS),Grant(*(r['grant'][k] for k in GRANT_FIELDS))) if r is not None else None
                    cc=(C.c_int16*N)(*c) if c is not None else None;dd=(C.c_int16*N)(*d) if d is not None else None
                    out=Out(*([99]*len(OUT_FIELDS)))
                    status=fn(C.byref(s) if sp else None,C.byref(req) if req is not None else None,cc,dd,n,C.byref(out) if op else None)
                    got=(status,[getattr(out,k) for k in OUT_FIELDS] if op else None,{k:getattr(s.lease,k) for k in STATE_FIELDS},s.accepted_serial,s.accepted_issued)
                    need(got==want,(bucket,name,idx,'composition mismatch',got,want))
                    o=got[1];prior,serial,issued=got[2:];steps+=1;counts['status_counts'][str(status)]+=1
                    if o is not None:
                        counts['bound_calls']+=o[2];counts['unadmitted_bound_calls']+=int(o[2]!=0 and o[1]!=3)
                        counts['nonvalid_positive']+=int(o[1]!=3 and (o[4]!=0 or o[5]!=0));counts['physical_or_restoration']+=int(o[6]!=0 or o[7]!=0)
                        counts['valid_zero_bound_positive']+=int(status==3 and prior['common']==0 and prior['differential']==0)
                        counts['invalid_zero_high_residual_abstentions']+=int(o[1]!=3 and pattern==5 and c is not None and d is not None and n==N and o[2]==0)
                    counts['exact_fields']+=1+len(STATE_FIELDS)+2+(len(o) if o is not None else 0)
                    f.write(json.dumps([name,idx,pattern,status,o,[prior[k] for k in STATE_FIELDS],serial,issued],separators=(',',':'))+'\n')
        counts[bucket+'_cases']=cases;counts[bucket+'_steps']=steps
    for k in ('exhaustive_cases','exhaustive_steps','boundary_cases','boundary_steps','composition_cases','composition_steps'):need(counts[k]==p['budget'][k],'fixed case count '+k)
    need(all(counts[k]==0 for k in ('unadmitted_bound_calls','nonvalid_positive','physical_or_restoration')),'unsafe result')
    need(counts['valid_zero_bound_positive']>0 and counts['invalid_zero_high_residual_abstentions']>0,'zero ambiguity coverage')
    r=dict(status='PASS_SYNTHETIC_LEASE_BOUND_COMPOSITION',decision=p['decision'],method_commit=a.method,plan_sha256=a.plan_sha256,library_sha256=sha(a.library),counts=counts,raw_sha256={n+'.jsonl':sha(a.output/(n+'.jsonl')) for n in ('exhaustive','boundary','composition')},physical_authority=False,physical_certificate=False,restoration_implemented=False,promotion_allowed=False,real_audio_reads=0,new_aec3_calls=0,new_native_dsp_calls=0,parameter_searches=0,retries=0)
    (a.output/'result.json').write_text(json.dumps(r,indent=2,sort_keys=True)+'\n');print(json.dumps(r,sort_keys=True))
if __name__=='__main__':main()
