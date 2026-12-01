#!/usr/bin/env python3
"""Independent mic-domain overlap-add readback of LT10, no candidate run."""
import argparse, json, math, time
from pathlib import Path
import numpy as np
from scipy.signal import oaconvolve
from lt10_rir_envelope import load_inputs, file_sha, save, need


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--plan',type=Path,required=True);ap.add_argument('--plan-sha256',required=True);ap.add_argument('--method',required=True);ap.add_argument('--rir',type=Path,required=True);ap.add_argument('--speech',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);ap.add_argument('--producer-result',type=Path,required=True);args=ap.parse_args()
    start=time.monotonic();p=json.loads(args.plan.read_text());need(file_sha(args.plan)==args.plan_sha256 and file_sha(Path(__file__))==p['sources']['reader']['sha256'],'reader identity');need(file_sha(Path(__file__).with_name('lt10_rir_envelope.py'))==p['sources']['producer']['sha256'],'source loader identity')
    h,x=load_inputs(p,args.rir,args.speech);rr=json.loads((args.producer_result/'result.json').read_text());need(rr['method']==args.method and rr['plan_sha256']==args.plan_sha256 and rr['raw_frames_sha256']==file_sha(args.producer_result/'frames.jsonl'),'result identity')
    saved={}
    for line in (args.producer_result/'frames.jsonl').read_text().splitlines():
        r=json.loads(line);k=(r['speaker'],r['state'],r['component'],r['frame']);need(k not in saved,'duplicate row');saved[k]=r
    need(len(saved)==32000,'row count')
    cal=p['calibration_states'];states=cal+p['transfer_states'];ref=h[p['reference_state']];names=('common','differential')
    delta={s:h[s]-ref for s in states}
    # Independently form mic-domain differences before common/diff combination.
    components={s: ((delta[s][0]+delta[s][1])*0.5,(delta[s][0]-delta[s][1])*0.5) for s in states}
    env=[np.maximum(abs(components[cal[0]][i]),abs(components[cal[1]][i])) for i in (0,1)]
    # The independent coefficient arithmetic order can round differently at equal
    # taps; compare strict exceedance using the producer's explicitly declared
    # component-then-difference formula, and check independent amplitude equality.
    coeff={ (r['state'],r['component']):r for r in rr['coefficient_rows'] }
    declared={s:((h[s][0]+h[s][1])*0.5-(ref[0]+ref[1])*0.5,(h[s][0]-h[s][1])*0.5-(ref[0]-ref[1])*0.5) for s in states}
    declared_env=[np.maximum(abs(declared[cal[0]][i]),abs(declared[cal[1]][i])) for i in (0,1)]
    maxerr=0.;max_scaled=0.;floats=0;matches=0;coef_checks=0
    def close(a,b):
        nonlocal maxerr,max_scaled,floats
        need(math.isfinite(a) and math.isfinite(b) and math.isclose(a,b,rel_tol=1e-8,abs_tol=1e-11),'numeric mismatch '+str((a,b)))
        maxerr=max(maxerr,abs(a-b));max_scaled=max(max_scaled,abs(a-b)/max(1.,abs(a),abs(b)));floats+=1
    for s in states:
        for i,name in enumerate(names):
            a,b=components[s][i],declared[s][i];need(np.allclose(a,b,rtol=1e-8,atol=1e-11),'mic domain coefficient parity')
            q=abs(b)-declared_env[i];r=coeff[(s,name)]
            need(r['role']==('calibration' if s in cal else 'transfer') and r['exceed_taps']==int(np.count_nonzero(q>0)),'coefficient count')
            close(r['max_excess'],float(max(0.,np.max(q))));close(r['delta_l1'],math.fsum(map(abs,b)));close(r['envelope_l1'],math.fsum(declared_env[i]));coef_checks+=1
    groups={(s,n):[] for s in states for n in names}
    for speaker,render in x.items():
        upper=[np.maximum(oaconvolve(np.abs(render),env[i])[:192000],0.) for i in (0,1)]
        for s in states:
            m0=oaconvolve(render,delta[s][0])[:192000];m1=oaconvolve(render,delta[s][1])[:192000]
            ys=((m0+m1)*.5,(m0-m1)*.5)
            for i,name in enumerate(names):
                for f in range(400):
                    a=f*480;b=a+480;v=math.fsum(float(q)**2 for q in ys[i][a:b]);u=math.fsum(float(q)**2 for q in upper[i][a:b]);row=saved.pop((speaker,s,name,f))
                    close(row['actual_energy'],v);close(row['upper_energy'],u)
                    need(row['violation']==(v>u+1e-12+1e-9*u),'violation mismatch')
                    # A truly silent frame has a zero mathematical upper. FFT
                    # roundoff may leave a tiny positive result: do not compare
                    # undefined ratio near zero; preserve original row exactly.
                    if u>1e-11 and row['upper_energy']>1e-11:close(row['ratio'],v/u)
                    need(row['ratio'] is None if row['upper_energy']==0 else math.isclose(row['ratio'],row['actual_energy']/row['upper_energy'],rel_tol=1e-12,abs_tol=1e-12),'recorded ratio identity')
                    groups[(s,name)].append(row);matches+=1
    need(not saved and matches==32000,'full row coverage')
    for ag in rr['aggregates']:
        g=groups[(ag['state'],ag['component'])];ratios=[r['ratio'] for r in g if r['ratio'] is not None]
        need(ag['frames']==len(g)==1600 and ag['violations']==sum(r['violation'] for r in g) and ag['zero_bounds']==sum(r['ratio'] is None for r in g),'aggregate integer identity')
        close(ag['total_actual'],math.fsum(r['actual_energy'] for r in g));close(ag['total_upper'],math.fsum(r['upper_energy'] for r in g))
        if ratios:close(ag['max_ratio'],max(ratios))
        else:need(ag['max_ratio'] is None,'aggregate null')
    need(rr['calibration_violations']==0 and rr['transfer_violations']==sum(r['violations'] for r in rr['aggregates'] if r['role']=='transfer') and rr['transfer_coeff_rows_exceeded']==sum(r['exceed_taps']>0 for r in rr['aggregates'] if r['role']=='transfer'),'summary')
    result=dict(status='PASS_INDEPENDENT_MIC_DOMAIN_ENVELOPE_READBACK',method=args.method,producer_result_sha256=file_sha(args.producer_result/'result.json'),raw_frames_sha256=rr['raw_frames_sha256'],frame_rows_checked=matches,coefficient_rows_checked=coef_checks,floating_fields_checked=floats,maximum_absolute_difference=maxerr,maximum_scaled_difference=max_scaled,ratio_comparison_note='Near-zero upper energies retain producer ratios; independent ratio compare only both uppers>1e-11; all energy and violation fields checked.',physical_certificate=False,promotion_allowed=False,new_aec3_calls=0,product_dsp_calls=0,asr_calls=0,wall_seconds=time.monotonic()-start)
    save(args.output,result);print(json.dumps(result,sort_keys=True))

if __name__=='__main__':main()
