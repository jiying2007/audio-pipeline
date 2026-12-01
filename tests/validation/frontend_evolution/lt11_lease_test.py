#!/usr/bin/env python3
"""Finite C/functional-Python exact comparison, no audio or DSP."""
import argparse
import ctypes as C
import hashlib
import json
from pathlib import Path
from lt11_fixture import STATE_FIELDS, REQ_FIELDS, GRANT_FIELDS, MAX, cases, boundaries


def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def need(ok, reason):
    if not ok: raise ValueError(reason)

class Grant(C.Structure): _fields_ = [(x,C.c_uint64) for x in GRANT_FIELDS]
class Request(C.Structure): _fields_ = [(x,C.c_uint64) for x in REQ_FIELDS]+[('grant',Grant)]
class State(C.Structure): _fields_ = [(x,C.c_uint64) for x in STATE_FIELDS]
class Out(C.Structure): _fields_ = [(x,C.c_uint64) for x in ('status','common','differential')]


def expected(prior, event):
    r, output_present, state_present = event
    s = prior.copy()
    def clear():
        s.update(active=0,first=0,last=0,common=0,differential=0)
    def done(status, lock=False):
        if lock:
            clear(); s['locked']=1
        return status, [status,s['common'],s['differential']] if status==3 else ([status,0,0] if output_present else None), s
    if not state_present: return done(0)
    if r is None or not output_present: return done(0,True)
    if r['kind']==1:
        if not (r['epoch']>s['epoch'] and r['frame']==0 and r['path'] and r['scope'] and r['healthy']==7 and r['has_grant']==0):
            return done(1,True)
        clear(); s.update(epoch=r['epoch'],frame=0,path=r['path'],scope=r['scope'],locked=0)
        return done(2)
    if not (r['kind']==2 and not s['locked'] and s['epoch'] and r['epoch']==s['epoch'] and
            r['path']==s['path'] and r['scope']==s['scope'] and r['healthy']==7 and
            s['frame']<MAX and r['frame']==s['frame']+1 and r['has_grant'] in (0,1)):
        return done(1,True)
    s['frame']=r['frame']
    if r['has_grant']:
        g=r['grant']
        if not (g['authority']==1 and g['serial']>s['highest_serial'] and
                (g['epoch'],g['path'],g['scope'])==(s['epoch'],s['path'],s['scope']) and
                g['issued']<g['first']<=s['frame']<=g['last']<g['first']+8 and
                g['common']<=2**32-1 and g['differential']<=2**32-1):
            return done(1,True)
        s.update(highest_serial=g['serial'],active=1,first=g['first'],last=g['last'],
                 common=g['common'],differential=g['differential'])
    if not s['active']: return done(2)
    if s['frame']>s['last']:
        clear(); return done(4)
    return done(3)


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--plan',type=Path,required=True)
    p.add_argument('--plan-sha256',required=True);p.add_argument('--method',required=True)
    p.add_argument('--library',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    need(len(a.method)==40 and sha(a.plan)==a.plan_sha256,'method/plan')
    plan=json.loads(a.plan.read_text())
    for row in plan['sources']:
        need(sha(a.root/Path(row['path']).name)==row['sha256'],'source '+row['path'])
    a.output.mkdir(parents=True,exist_ok=False)
    fn=C.CDLL(str(a.library.resolve())).lt11_step
    fn.argtypes=[C.POINTER(State),C.POINTER(Request),C.POINTER(Out)];fn.restype=C.c_int
    counts={'exhaustive_cases':0,'exhaustive_steps':0,'boundary_cases':0,'boundary_steps':0,
            'status_counts':dict.fromkeys(map(str,range(5)),0),'state_fields_per_step':len(STATE_FIELDS),
            'nonvalid_nonzero_output':0,'locked_epoch_resurrections':0}
    def run(events, name, dest, bucket):
        s=State(); prior=dict.fromkeys(STATE_FIELDS,0)
        for idx,event in enumerate(events):
            r,op,sp=event
            request=Request(*(r[k] for k in REQ_FIELDS),Grant(*(r['grant'][k] for k in GRANT_FIELDS))) if r is not None else None
            o=Out(99,99,99)
            code=fn(C.byref(s) if sp else None,C.byref(request) if request is not None else None,C.byref(o) if op else None)
            got_state={k:getattr(s,k) for k in STATE_FIELDS}; got_o=[o.status,o.common,o.differential] if op else None
            status, want_o, want_state=expected(prior,event)
            need((code,got_o,got_state)==(status,want_o,want_state),(name,idx,'C/reference mismatch',code,got_o,got_state,want_o,want_state))
            if code!=3 and got_o and any(got_o[1:]): counts['nonvalid_nonzero_output']+=1
            if prior['locked'] and code==3: counts['locked_epoch_resurrections']+=1
            counts['status_counts'][str(code)]+=1; counts[bucket+'_steps']+=1
            dest.write(json.dumps([name,idx,code,got_o,[got_state[k] for k in STATE_FIELDS]],separators=(',',':'))+'\n')
            prior=got_state
        counts[bucket+'_cases']+=1
    with (a.output/'exhaustive.jsonl').open('x') as f:
        for ordinal,actions,events in cases(): run(events,ordinal,f,'exhaustive')
    with (a.output/'boundary.jsonl').open('x') as f:
        for name,events in boundaries(): run(events,name,f,'boundary')
    need(counts['exhaustive_cases']==6561 and counts['exhaustive_steps']==32805 and
         counts['boundary_cases']==plan['budget']['boundary_cases'] and counts['boundary_steps']==plan['budget']['boundary_steps'] and
         counts['nonvalid_nonzero_output']==counts['locked_epoch_resurrections']==0,'fixed counts/invariants')
    result=dict(status='PASS_SYNTHETIC_LEASE_INVALIDATION_CONTRACT',decision='SYNTHETIC_LEASE_INVALIDATION_CONTRACT_ONLY_NO_RESTORATION_NO_PROMOTION',
                method_commit=a.method,plan_sha256=a.plan_sha256,library_sha256=sha(a.library),counts=counts,
                raw_sha256={n:sha(a.output/n) for n in ('exhaustive.jsonl','boundary.jsonl')},
                synthetic_authority_only=True,physical_certificate=False,restoration_implemented=False,promotion_allowed=False,
                real_audio_reads=0,new_aec3_calls=0,new_native_dsp_calls=0,parameter_searches=0,retries=0)
    (a.output/'result.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print(json.dumps(result,sort_keys=True))
if __name__=='__main__': main()
