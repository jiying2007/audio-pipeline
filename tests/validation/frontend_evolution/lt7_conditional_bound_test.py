#!/usr/bin/env python3
"""Frozen synthetic contract harness; Python integer reference is independent of C."""
import argparse
import ctypes as C
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform

N = 160
INVALID, NO_BOUND, STALE, INDETERMINATE, CONDITIONAL = range(5)

class Certificate(C.Structure):
    _fields_ = [("authority", C.c_uint32), ("source_id", C.c_uint32),
                ("epoch", C.c_uint64), ("issued_frame", C.c_uint64),
                ("valid_from", C.c_uint64), ("valid_through", C.c_uint64),
                ("common_norm_upper", C.c_uint32),
                ("differential_norm_upper", C.c_uint32)]

class Result(C.Structure):
    _fields_ = [("status", C.c_uint32), ("reserved", C.c_uint32),
                ("common_energy", C.c_uint64), ("differential_energy", C.c_uint64),
                ("common_lower_energy", C.c_uint64),
                ("differential_lower_energy", C.c_uint64)]

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def need(ok, reason):
    if not ok:
        raise ValueError(reason)

def pad(v):
    return tuple(v) + (0,) * (N - len(v))

def energy(v):
    return sum(int(x)**2 for x in v)

def cert(**changes):
    fields = dict(authority=1, source_id=73, epoch=7, issued_frame=9,
                  valid_from=10, valid_through=12, common_norm_upper=3,
                  differential_norm_upper=3)
    fields.update(changes)
    return Certificate(**fields)

def ref(c, d, samples, epoch, frame, a, out=True):
    if not out or c is None or d is None or samples != N or epoch == 0:
        return (INVALID, 0, 0, 0, 0)
    ec, ed = energy(c), energy(d)
    if a is None or a.authority != 1 or a.source_id == 0:
        return (NO_BOUND, ec, ed, 0, 0)
    if (a.epoch != epoch or a.issued_frame >= frame
        or a.issued_frame >= a.valid_from or a.valid_from > a.valid_through
        or not a.valid_from <= frame <= a.valid_through):
        return (STALE, ec, ed, 0, 0)
    lc = max(0, math.isqrt(ec) - a.common_norm_upper)**2
    ld = max(0, math.isqrt(ed) - a.differential_norm_upper)**2
    return (CONDITIONAL if lc or ld else INDETERMINATE, ec, ed, lc, ld)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--library', type=Path, required=True)
    ap.add_argument('--source', type=Path, required=True)
    ap.add_argument('--method', required=True)
    ap.add_argument('--expected-source-sha256', required=True)
    ap.add_argument('--expected-test-sha256', required=True)
    ap.add_argument('--output', type=Path, required=True)
    a = ap.parse_args()
    need(digest(a.source) == a.expected_source_sha256, 'source identity')
    need(digest(Path(__file__)) == a.expected_test_sha256, 'harness identity')
    need(len(a.method) == 40 and all(x in '0123456789abcdef' for x in a.method), 'method identity')
    a.output.mkdir(parents=True, exist_ok=False)
    lib = C.CDLL(str(a.library.resolve()))
    fn = lib.lt7_synthetic_bound
    fn.argtypes = [C.POINTER(C.c_int16), C.POINTER(C.c_int16), C.c_size_t,
                   C.c_uint64, C.c_uint64, C.POINTER(Certificate), C.POINTER(Result)]
    fn.restype = C.c_int
    def invoke(c, d, ac, samples=N, epoch=7, frame=10, out=True):
        acptr = C.byref(ac) if ac is not None else None
        cc = (C.c_int16*N)(*c) if c is not None else None
        dd = (C.c_int16*N)(*d) if d is not None else None
        rr = Result(99, 99, 99, 99, 99, 99)
        status = fn(cc, dd, samples, epoch, frame, acptr, C.byref(rr) if out else None)
        want = ref(c, d, samples, epoch, frame, ac, out)
        if not out:
            need(status == INVALID, 'null output')
            return want
        got = (rr.status, rr.common_energy, rr.differential_energy,
               rr.common_lower_energy, rr.differential_lower_energy)
        need(status == rr.status and rr.reserved == 0 and got == want, ('C/reference mismatch', got, want))
        return got

    # Fixed complete per-component cross product; independent differential permutation.
    product = [(n, e) for n in itertools.product(range(-3,4), repeat=2)
               for e in itertools.product(range(-2,3), repeat=2)]
    need(len(product) == 1225 and math.gcd(37, len(product)) == 1, 'fixed case set')
    counts = dict(cases=0, component_soundness_checks=0, exact_reference_matches=0,
                  conditional_positive=0, indeterminate=0, both_near_zero_cases=0,
                  false_positive_both_near_zero=0, zero_near_component_checks=0)
    with (a.output/'exhaustive.jsonl').open('x') as f:
        for i, (nc, ec) in enumerate(product):
            nd, ed = product[(37*i+17) % len(product)]
            c, d = pad(tuple(x+y for x,y in zip(nc,ec))), pad(tuple(x+y for x,y in zip(nd,ed)))
            need(energy(ec) <= 9 and energy(ed) <= 9, 'fixed nuisance bound')
            got = invoke(c, d, cert())
            for k, n in [(3, nc), (4, nd)]:
                need(0 <= got[k] <= energy(n), ('unsound lower bound', i, k))
                counts['component_soundness_checks'] += 1
                if energy(n) == 0:
                    counts['zero_near_component_checks'] += 1
                    need(got[k] == 0, 'zero-near component false positive')
            if energy(nc) == energy(nd) == 0:
                counts['both_near_zero_cases'] += 1
                if got[0] == CONDITIONAL:
                    counts['false_positive_both_near_zero'] += 1
            counts['cases'] += 1
            counts['exact_reference_matches'] += 1
            counts['conditional_positive' if got[0] == CONDITIONAL else 'indeterminate'] += 1
            f.write(json.dumps(dict(i=i,nc=nc,ec=ec,nd=nd,ed=ed,result=got), separators=(',',':'))+'\n')
    need(counts['false_positive_both_near_zero'] == 0, 'zero-near false positive')
    z, eq, above = pad((0,)), pad((3,)), pad((4,))
    boundary = []
    def check(name, c, d, ac, expected, **kw):
        got = invoke(c, d, ac, **kw)
        need(got[0] == expected, (name, got, expected))
        if expected != CONDITIONAL:
            need(got[3:] == (0,0), (name, 'fail-closed lower bound'))
        boundary.append(dict(name=name, result=got))
        return got
    check('zero', z,z,cert(), INDETERMINATE)
    equal_far = check('alias_far_only_at_bound',eq,z,cert(),INDETERMINATE)
    equal_near = check('alias_near_only_at_bound',eq,z,cert(),INDETERMINATE)
    need(equal_far == equal_near, 'indistinguishable aliases')
    need(check('above_bound_common',above,z,cert(),CONDITIONAL)[3:] == (1,0), 'above bound')
    need(check('above_bound_differential',z,above,cert(),CONDITIONAL)[3:] == (0,1), 'above bound diff')
    check('missing_certificate',above,above,None,NO_BOUND)
    check('unknown_authority',above,above,cert(authority=2),NO_BOUND)
    check('zero_source_id',above,above,cert(source_id=0),NO_BOUND)
    check('wrong_epoch',above,above,cert(epoch=8),STALE)
    check('issued_current_frame',above,above,cert(issued_frame=10),STALE)
    check('issued_future_frame',above,above,cert(issued_frame=11),STALE)
    check('issued_not_before_validity',above,above,cert(issued_frame=9,valid_from=9),STALE)
    check('reversed_validity',above,above,cert(valid_from=12,valid_through=10),STALE)
    check('future_validity',above,above,cert(valid_from=11),STALE)
    check('expired',above,above,cert(),STALE,frame=13)
    check('last_valid_frame',above,above,cert(),CONDITIONAL,frame=12)
    check('invalid_length_short',above,above,cert(),INVALID,samples=159)
    check('invalid_length_long',above,above,cert(),INVALID,samples=161)
    check('invalid_zero_epoch',above,above,cert(),INVALID,epoch=0)
    check('null_common',None,above,cert(),INVALID)
    check('null_differential',above,None,cert(),INVALID)
    check('null_output',above,above,cert(),INVALID,out=False)
    check('s16_extremes_zero_nuisance',(-32768,)*N,(32767,)*N,cert(common_norm_upper=0,differential_norm_upper=0),CONDITIONAL)
    check('s16_extremes_max_upper',(-32768,)*N,(32767,)*N,cert(common_norm_upper=2**32-1,differential_norm_upper=2**32-1),INDETERMINATE)
    check('both_near_zero_maximum_in_contract_nuisance',eq,eq,cert(),INDETERMINATE)
    outside = check('outside_assumption_counterexample',above,z,cert(),CONDITIONAL)
    need(outside[3] == 1 and energy(above) > 9, 'retain assumption violation counterexample')
    (a.output/'boundary.json').write_text(json.dumps(boundary, indent=2)+'\n')
    receipt = dict(schema_version=1, status='PASS_CONDITIONAL_BOUND_CONTRACT_WITH_OUTSIDE_ASSUMPTION_WITNESS',
                   decision='CONDITIONAL_BOUND_CONTRACT_ONLY_NO_RESTORATION_NO_PROMOTION',
                   method_commit=a.method, source_sha256=digest(a.source), harness_sha256=digest(Path(__file__)),
                   library_sha256=digest(a.library), python=platform.python_version(), machine=platform.machine(),
                   certificate_kind='SYNTHETIC_ASSUMPTION_NOT_PHYSICAL_ATTESTATION', frame_samples=N,
                   counts=counts, boundary_cases=len(boundary), exact_boundary_reference_matches=len(boundary),
                   outside_assumption_witness=dict(actual_near_energy=0, actual_nuisance_energy=16,
                                                  declared_nuisance_norm_upper=3, reported_conditional_lower_energy=1,
                                                  within_contract=False, interpretation='INVALID_ASSUMPTION_CAN_FALSE_POSITIVE'),
                   raw_sha256={n:digest(a.output/n) for n in ('exhaustive.jsonl','boundary.json')},
                   real_audio_reads=0,new_speech_calls=0,new_aec3_calls=0,restoration_implemented=False,
                   parameter_searches=0,retries=0,physical_target_measurement=False,promotion_allowed=False)
    (a.output/'result.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
    print(json.dumps(receipt,sort_keys=True))

if __name__ == '__main__':
    main()
