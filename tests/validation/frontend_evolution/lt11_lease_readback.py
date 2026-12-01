#!/usr/bin/env python3
"""Independent tuple-based state replay of exact raw rows; no C invocation."""
import argparse
import hashlib
import json
from pathlib import Path
from lt11_fixture import MAX, cases, boundaries


def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def need(ok, reason):
    if not ok: raise ValueError(reason)


class Authority:
    def __init__(self):
        self.identity=(0,0,0);self.frame=0;self.serial=0;self.locked=False;self.lease=None
    def invalidate(self):
        self.lease=None;self.locked=True
    def step(self,event):
        r,op,sp=event
        status=0
        if not sp: pass
        elif r is None or not op: self.invalidate()
        else:
            identity=(r['epoch'],r['path'],r['scope'])
            if r['kind']==1:
                if (r['epoch']>self.identity[0] and r['path']>0 and r['scope']>0 and
                    (r['frame'],r['healthy'],r['has_grant'])==(0,7,0)):
                    self.identity=identity;self.frame=0;self.locked=False;self.lease=None;status=2
                else: self.invalidate();status=1
            elif (r['kind']!=2 or self.locked or self.identity[0]==0 or identity!=self.identity or
                  self.frame==MAX or r['frame']!=self.frame+1 or r['healthy']!=7 or r['has_grant']>1):
                self.invalidate();status=1
            else:
                self.frame=r['frame']
                bad=False
                if r['has_grant']==1:
                    g=r['grant'];interval=range(g['first'],g['last']+1)
                    bad=any((g['authority']!=1,g['serial']<=self.serial,
                             (g['epoch'],g['path'],g['scope'])!=identity,
                             g['issued']>=g['first'],self.frame not in interval,
                             g['last']-g['first']>=8,g['common']>=2**32,g['differential']>=2**32))
                    if not bad:
                        self.serial=g['serial'];self.lease=(g['first'],g['last'],g['common'],g['differential'])
                if bad: self.invalidate();status=1
                elif self.lease is None: status=2
                elif self.frame>self.lease[1]: self.lease=None;status=4
                else: status=3
        epoch,path,scope=self.identity
        first,last,common,diff=self.lease if self.lease is not None else (0,0,0,0)
        out=([status,common,diff] if status==3 else [status,0,0]) if op else None
        state=[epoch,self.frame,path,scope,self.serial,int(self.locked),int(self.lease is not None),first,last,common,diff]
        return status,out,state


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--plan',type=Path,required=True)
    p.add_argument('--plan-sha256',required=True);p.add_argument('--result',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    need(not a.output.exists() and sha(a.plan)==a.plan_sha256,'output or plan identity')
    plan=json.loads(a.plan.read_text());r=json.loads((a.result/'result.json').read_text())
    for item in plan['sources']: need(sha(a.root/Path(item['path']).name)==item['sha256'],'source identity')
    for name,want in r['raw_sha256'].items(): need(sha(a.result/name)==want,'raw identity')
    status_counts=dict.fromkeys(map(str,range(5)),0);checked=0;field_count=0;case_counts={}
    for name,stream in [('exhaustive',((i,ev) for i,_,ev in cases())),('boundary',iter(boundaries()))]:
        n=steps=0
        with (a.result/(name+'.jsonl')).open() as f:
            for label,events in stream:
                model=Authority();n+=1
                for idx,event in enumerate(events):
                    line=f.readline();need(bool(line),'missing row');row=json.loads(line)
                    status,out,state=model.step(event)
                    need(row==[label,idx,status,out,state],(name,label,idx,'row mismatch'))
                    need(status==3 or out is None or out[1:]==[0,0],'nonvalid output')
                    status_counts[str(status)]+=1;checked+=1;steps+=1;field_count+=1+len(state)+(len(out) if out else 0)
            need(not f.readline(),'extra row')
        case_counts[name+'_cases']=n;case_counts[name+'_steps']=steps
    need(all(r['counts'][k]==v for k,v in case_counts.items()) and r['counts']['status_counts']==status_counts,'aggregate mismatch')
    receipt=dict(status='PASS_INDEPENDENT_SYNTHETIC_LEASE_ROW_READBACK_NO_C',method_commit=r['method_commit'],
                 result_sha256=sha(a.result/'result.json'),plan_sha256=a.plan_sha256,raw_sha256=r['raw_sha256'],
                 row_checks=checked,exact_result_fields_checked=field_count,case_counts=case_counts,status_counts=status_counts,
                 physical_certificate=False,promotion_allowed=False,new_c_calls=0,real_audio_reads=0,new_native_dsp_calls=0)
    a.output.write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n');print(json.dumps(receipt,sort_keys=True))
if __name__=='__main__': main()
