import numpy as np, json, hashlib, tarfile, pathlib
root=pathlib.Path('/mnt/data/lt5-leakage-audit'); result=root/'result.json'; raw=result.read_bytes(); j=json.loads(raw); archive=pathlib.Path('/mnt/data/lt4-main-library-readback/lt4-nearend-study-20261129.tar.gz');
with archive.open('rb') as f: assert hashlib.file_digest(f,'sha256').hexdigest()==j['archive_sha256']=='ab40876c9d5777734cbe53ac9928ba9e83d2e472a75dee0204d6d30879041f13'
maxdiff=0.; comparisons=0; windows=0; ints=0; failed=[]
with tarfile.open(archive,'r:gz') as t:
 for row in j['cases']:
  a,b=row['pair']; k=row['mismatch_samples']; p=f'actual/{a}-{b}-delay{k}/'; base=np.frombuffer(t.extractfile(p+'baseline.s16').read(),dtype='<i2').astype(np.int64); cand=np.frombuffer(t.extractfile(p+'candidate.s16').read(),dtype='<i2').astype(np.int64); target=np.frombuffer(t.extractfile(p+'target.f64').read(),dtype='<f8');
  assert len(base)==len(cand)==len(target)==256000
  for w in row['windows']:
   l,r=w['reference_sample_range']; ol,orr=w['output_sample_range']; assert (ol-l,orr-r)==(128,128); x=base[ol:orr]; y=cand[ol:orr]; diff=y-x; e0=x/32768.-target[l:r]; e1=y/32768.-target[l:r]; d=diff/32768.
   pairs={'baseline_error_energy':float(e0@e0),'candidate_error_energy':float(e1@e1),'correction_energy':float(d@d),'twice_error_correction_inner_product':float(2*(e0@d)),'net_error_energy_change':float(e1@e1-e0@e0)}
   for name,v in pairs.items():
    delta=abs(v-w[name]); maxdiff=max(maxdiff,delta); assert delta<=1e-10*max(1.,abs(v),abs(w[name])),(name,delta); comparisons+=1
   assert np.count_nonzero(diff)==w['changed_samples_in_span']; windows+=1
   if w['span'].startswith('far'):
    numerators=dict(baseline=int(x@x),candidate=int(y@y),correction=int(diff@diff),cross=int(2*(x@diff)),delta=int(y@y-x@x)); assert numerators==w['integer_energy_numerators']; assert numerators['delta']==numerators['correction']+numerators['cross']; ints+=5
    if w['guard_failed']: failed.append(w)
assert windows==16 and comparisons==80 and ints==40 and len(failed)==6
assert all(w['cross_term_sign']=='negative' and w['self_energy_exceeds_budget'] for w in failed)
out={'status':'PASS_INDEPENDENT_NUMPY_ENERGY_ACCOUNTING_NO_DSP','frozen_result_sha256':hashlib.sha256(raw).hexdigest(),'source_archive_sha256':j['archive_sha256'],'windows_checked':windows,'float_energy_scalar_checks':comparisons,'exact_integer_checks':ints,'max_absolute_float_difference':maxdiff,'failed_far_windows':len(failed),'new_speech_calls':0,'new_dsp_calls':0,'promotion_allowed':False}
p=root/'independent-readback.json'; p.write_text(json.dumps(out,indent=2,sort_keys=True)+'\n'); b=p.read_bytes(); print(out); print('receipt_sha256',hashlib.sha256(b).hexdigest(),'blob',hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest())
