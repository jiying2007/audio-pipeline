"""Fixed research-only synthetic residual vectors and event inventory."""
from lt11_fixture import cases, boundaries, start, request, grant

PATTERNS = ((0,0),(3,5),(4,6),(4,0),(0,6),(-32768,32767))
N=160
OUT_FIELDS=('status','lease_status','bound_evaluated','bound_status','common_lower','differential_lower','physical_authority','restoration_allowed')

def ev(r, mode='auto', pattern=None, op=True, sp=True):
    return (r,op,sp,mode,pattern)

def extend(seq):
    return [ev(r,op=op,sp=sp) for r,op,sp in seq]

def composition_cases():
    s=start(); v=request(grant=grant()); z=request(grant=grant(common=0,differential=0))
    hi=5
    return [
      ('unadmitted_high_residual',[ev(s),ev(request(),pattern=hi),ev(request(frame=2),pattern=hi)]),
      ('genuine_zero_bound',[ev(s),ev(z,pattern=hi),ev(request(frame=2),pattern=2),ev(request(frame=3),pattern=hi)]),
      ('carry_original_issuance',[ev(s),ev(request(grant=grant(last=4)),pattern=2),ev(request(frame=2),pattern=3),ev(request(frame=3),pattern=4),ev(request(frame=4),pattern=1),ev(request(frame=5),pattern=hi)]),
      ('renew_prior_issue',[ev(s),ev(v,pattern=2),ev(request(frame=2,grant=grant(frame=2,serial=2,issued=0,first=2,last=5)),pattern=2),ev(request(frame=3),pattern=hi),ev(request(frame=4),pattern=1)]),
      ('gap_and_new_epoch',[ev(s),ev(v,pattern=2),ev(request(frame=3),pattern=hi),ev(request(frame=4,grant=grant(frame=4,serial=2)),pattern=hi),ev(start(2)),ev(request(epoch=2,grant=grant(epoch=2,serial=3)),pattern=2)]),
      ('short_residual_locks',[ev(s),ev(v,pattern=2),ev(request(frame=2),mode='short',pattern=hi),ev(request(frame=2,grant=grant(frame=2,serial=2)),pattern=hi)]),
      ('long_residual_locks',[ev(s),ev(request(grant=grant()),mode='long',pattern=hi),ev(request(frame=1,grant=grant(serial=2)),pattern=hi)]),
      ('null_common_locks',[ev(s),ev(v,pattern=2),ev(request(frame=2),mode='null_common',pattern=hi),ev(request(frame=3),pattern=hi)]),
      ('null_differential_locks',[ev(s),ev(v,pattern=2),ev(request(frame=2),mode='null_differential',pattern=hi)]),
      ('invalid_start_residual',[ev(s,mode='bad_start',pattern=hi),ev(request(grant=grant()),pattern=hi),ev(start(2)),ev(request(epoch=2,grant=grant(epoch=2)),pattern=2)]),
      ('scope_mismatch_zero_not_authority',[ev(s),ev(v,pattern=2),ev(request(frame=2,scope=11111),pattern=hi),ev(request(frame=3,scope=11111,grant=grant(frame=3,scope=11111,serial=2)),pattern=hi)])]

def streams():
    yield 'exhaustive',((ordinal,ordinal,extend(events)) for ordinal,_,events in cases())
    yield 'boundary',((name,ordinal,extend(events)) for ordinal,(name,events) in enumerate(boundaries()))
    yield 'composition',((name,ordinal,events) for ordinal,(name,events) in enumerate(composition_cases()))

def residual(event,ordinal,step):
    r,op,sp,mode,pattern=event
    pattern=(ordinal+step)%len(PATTERNS) if pattern is None else pattern
    x,y=PATTERNS[pattern]
    a=(x,)*N if pattern==5 else (x,)+(0,)*(N-1)
    b=(y,)*N if pattern==5 else (y,)+(0,)*(N-1)
    if r is not None and r['kind']==1 and mode!='bad_start': return None,None,0,pattern
    if mode=='null_common': a=None
    if mode=='null_differential': b=None
    return a,b,159 if mode=='short' else 161 if mode=='long' else N,pattern

def malformed(r,a,b,n):
    if r is None:return False
    return (a is not None or b is not None or n!=0) if r['kind']==1 else (a is None or b is None or n!=N)
