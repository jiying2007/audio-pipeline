#!/usr/bin/env python3
"""Read-only reconstruction of the fixed LT7 synthetic result; no C invocation."""
import hashlib
import json
import math
import sys
from pathlib import Path

root = Path(sys.argv[1])
source = Path(sys.argv[2])
output = root / 'independent-readback.json'
assert not output.exists()
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def require(ok, msg):
    if not ok: raise ValueError(msg)
result = json.loads((root/'result/result.json').read_text())
execution = json.loads((root/'execution.json').read_text())
require(result['method_commit'] == execution['method_commit'] == '65c382ee3f046112bdc8eda72a2ff22344b89b96','method')
require(execution['status']=='PASS' and execution['compile_calls']==execution['harness_calls']==1 and execution['retries']==0,'execution')
require(sha(root/'result/result.json')==execution['result_sha256'],'result identity')
require(sha(source/'lt7_conditional_bound.c')==result['source_sha256'] and sha(source/'lt7_conditional_bound_test.py')==result['harness_sha256'],'method source hashes')
require(sha(root/'liblt7.so')==execution['library_sha256']==result['library_sha256'],'binary hash')
for n in ('exhaustive.jsonl','boundary.json'):
    require(sha(root/'result'/n)==result['raw_sha256'][n], 'raw identity '+n)
for name in ('compile','harness'):
    require(sha(root/(name+'.log'))==execution['commands'][0 if name=='compile' else 1]['log_sha256'],'log identity')
# Reconstruct coordinates directly from ordinal digits, not the harness's product list.
def vectors(k):
    n,e=divmod(k,25)
    return (n//7-3,n%7-3),(e//5-2,e%5-2)
def e(v): return sum(x*x for x in v)
def residual(n,u): return e([a+b for a,b in zip(n,u)])
def lower(v,u): return max(0, math.isqrt(v)-u)**2
counts={k:0 for k in result['counts']}
lines=(root/'result/exhaustive.jsonl').read_text().splitlines()
require(len(lines)==1225,'row count')
seen=set()
for i,line in enumerate(lines):
    row=json.loads(line); idx=(37*i+17)%1225
    require(idx not in seen,'permutation repeat');seen.add(idx)
    nc,ec=vectors(i);nd,ed=vectors(idx)
    require(row['i']==i and tuple(row['nc'])==nc and tuple(row['ec'])==ec and tuple(row['nd'])==nd and tuple(row['ed'])==ed,'fixed case identity')
    require(e(ec)<=9 and e(ed)<=9,'nuisance contract')
    rc,rd=residual(nc,ec),residual(nd,ed)
    lc,ld=lower(rc,3),lower(rd,3)
    st=4 if lc or ld else 3
    require(row['result']==[st,rc,rd,lc,ld],'exact integer result')
    require(0<=lc<=e(nc) and 0<=ld<=e(nd),'conditional soundness')
    counts['cases']+=1;counts['component_soundness_checks']+=2;counts['exact_reference_matches']+=1
    counts['conditional_positive' if st==4 else 'indeterminate']+=1
    for n,l in ((nc,lc),(nd,ld)):
        if e(n)==0:
            counts['zero_near_component_checks']+=1;require(l==0,'zero-near component')
    if e(nc)==e(nd)==0:
        counts['both_near_zero_cases']+=1;counts['false_positive_both_near_zero']+=int(st==4)
require(counts==result['counts'] and len(seen)==1225,'summary mismatch')
maxc,maxd=160*32768**2,160*32767**2
expected={
'zero':[3,0,0,0,0], 'alias_far_only_at_bound':[3,9,0,0,0], 'alias_near_only_at_bound':[3,9,0,0,0],
'above_bound_common':[4,16,0,1,0], 'above_bound_differential':[4,0,16,0,1],
**{k:[1,16,16,0,0] for k in ('missing_certificate','unknown_authority','zero_source_id')},
**{k:[2,16,16,0,0] for k in ('wrong_epoch','issued_current_frame','issued_future_frame','issued_not_before_validity','reversed_validity','future_validity','expired')},
'last_valid_frame':[4,16,16,1,1],
**{k:[0,0,0,0,0] for k in ('invalid_length_short','invalid_length_long','invalid_zero_epoch','null_common','null_differential','null_output')},
's16_extremes_zero_nuisance':[4,maxc,maxd,math.isqrt(maxc)**2,math.isqrt(maxd)**2],
's16_extremes_max_upper':[3,maxc,maxd,0,0],
'both_near_zero_maximum_in_contract_nuisance':[3,9,9,0,0],
'outside_assumption_counterexample':[4,16,0,1,0]}
boundary=json.loads((root/'result/boundary.json').read_text())
require(len(boundary)==len(expected)==26 and {x['name'] for x in boundary}==set(expected),'boundary identities')
for b in boundary: require(b['result']==expected[b['name']], 'boundary mismatch '+b['name'])
require(result['outside_assumption_witness']==dict(actual_near_energy=0,actual_nuisance_energy=16,declared_nuisance_norm_upper=3,reported_conditional_lower_energy=1,within_contract=False,interpretation='INVALID_ASSUMPTION_CAN_FALSE_POSITIVE'),'outside assumption')
receipt={'status':'PASS_INDEPENDENT_INTEGER_ROW_READBACK_NO_NEW_C_CALLS','method_commit':result['method_commit'],'result_sha256':sha(root/'result/result.json'),'counts':counts,'boundary_cases':26,'exact_integer_result_fields_checked':5*(1225+26),'actual_nuisance_assumption_violations_in_valid_family':0,'outside_assumption_counterexample_retained':True,'new_c_calls':0,'new_aec3_calls':0,'new_speech_calls':0,'real_audio_reads':0,'promotion_allowed':False}
output.write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
print(json.dumps(receipt,indent=2))
