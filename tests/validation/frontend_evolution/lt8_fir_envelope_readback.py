#!/usr/bin/env python3
"""Independent direct-design enumeration of every LT8 published frame row.
No imported producer, no candidate/native call, no acoustic replay.
"""
import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
import tarfile
import numpy as np

SOURCE = '2cb08ccd9a3144b268e3a0bf301e5890143b070074420bbd254ba10b5e0428ea'
WINDOWS = ((1673,'0a31d8351163780c076cf008900cb752d61e1331b495cd7c334aa5b2893ba6c3'),
           (1919,'6b17455c1f95a98c4a3a2e8367dd83ad86cbebb075d3e2860903dc7f34b00877'),
           (1988,'4474af34396e386218daca165f4a04ce08dc07b8c104647e70135dbde0084d0e'),
           (1993,'7f4427fa0934e6eb7fbaac81b8331c742762d7b6ad85e23771bc75dc3f038fa7'))

def check(ok, why):
    if not ok:
        raise ValueError(why)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def digest(p):
    return sha(p.read_bytes())

def ceil_radius(e):
    # Independent integer bound: directly find the minimal integer u such
    # that (256*u)^2 >= e (no ceil-sqrt intermediate).
    u = math.isqrt(e)//256
    return u + int((u*256)**2 < e)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--source', type=Path, required=True)
    p.add_argument('--result', type=Path, required=True)
    p.add_argument('--expected-result-sha256', required=True)
    p.add_argument('--expected-reader-sha256', required=True)
    p.add_argument('--output', type=Path, required=True)
    a=p.parse_args()
    check(not a.output.exists() and digest(Path(__file__))==a.expected_reader_sha256,'independent reader identity')
    result_path=a.result/'result.json'
    check(digest(result_path)==a.expected_result_sha256,'result identity')
    result=json.loads(result_path.read_bytes()); rows_path=a.result/'frames.jsonl'
    check(digest(rows_path)==result['frames_sha256'],'frame receipt hash')
    check(a.source.stat().st_size==6178772 and digest(a.source)==SOURCE,'source archive')
    with tarfile.open(a.source,'r:gz') as t:
        check(len(t.getmembers())==45 and all(x.isfile() for x in t.getmembers()) and len(set(t.getnames()))==45,'tar inventory')
        access=[]
        def raw(n):
            access.append(n); return t.extractfile(n).read()
        manifest=json.loads(raw('manifest.json')); receipt_raw=raw('development/receipt.json')
        check(sha(receipt_raw)==manifest['files']['development/receipt.json']['sha256'],'admission receipt hash')
        receipt=json.loads(receipt_raw)
        check(set(t.getnames())==set(manifest['files'])|{'manifest.json'} and len(manifest['files'])==44
              and receipt['source_admission_digest']=='f77a897bf9681af2c09f57515b99fb2d7ca072dc93371d438e872579e39f801e'
              and receipt['globally_unseen_or_blind'] is False and receipt['previously_used_for_spatial_development'] is True
              and receipt['promotion_allowed'] is False and receipt['confirmation_audio_reads']==receipt['f05_audio_reads']==0
              and manifest['confirmation_audio_members']==manifest['f05_audio_members']==0,'development only')
        speakers={x['speaker']:x for x in receipt['selected_source_rows']}
        check(set(speakers)=={k for k,_ in WINDOWS},'speaker inventory')
        total=0; compared=0; crossing=0; constant=0; varying=0; summaries=[]
        with rows_path.open(encoding='utf-8') as rows:
            for speaker, expected in WINDOWS:
                name='development/speaker-%d.s16'%speaker; data=raw(name)
                check(len(data)==128000 and sha(data)==expected==manifest['files'][name]['sha256']
                      and speakers[speaker]['role']=='fresh-fixed-development' and speakers[speaker]['window_sha256']==expected,'source window')
                render=np.frombuffer(data,dtype='<i2').astype('int64')
                padded=np.pad(render,(128,0))
                # Independent design indexing and direct signed-vertex products.
                for component,b in [('common',(8,4,2,2)),('differential',(3,2,2,1))]:
                    vertices=np.array([tuple(-v if (mask>>k)&1 else v for k,v in enumerate(b)) for mask in range(16)],dtype='int64')
                    inside=np.array([(0,0,0,0),tuple(v//2 for v in b),tuple((v//2)*((-1)**k) for k,v in enumerate(b))],dtype='int64')
                    weights=np.concatenate((vertices,inside),axis=0)
                    sm={'speaker':speaker,'component':component,'frames':0,'constant_evaluations':0,'varying_witnesses':0,
                        'varying_exceeds_fixed_upper':0,'zero_fixed_upper_frames':0,'sum_u_fixed':0,'sum_u_vary':0,
                        'max_u_fixed':0,'max_u_vary':0,'max_upper_gap':0}
                    for i in range(400):
                        idx=np.arange(i*160,(i+1)*160,dtype='int64')[:,None]+128-np.array([0,32,47,128],dtype='int64')[None,:]
                        x=padded[idx]
                        z=np.sum(x[None,:,:]*weights[:,None,:],axis=2,dtype='int64')
                        exact=np.sum(z[:16]**2,axis=1,dtype='int64')
                        max_fixed=int(max(exact))
                        # The max absolute signed vertex at each sample realizes
                        # the time-varying vertex bound without an L1 formula.
                        samplemax=np.max(np.abs(z[:16]),axis=0)
                        max_vary=int(sum(int(v)**2 for v in samplemax))
                        uf,uv=ceil_radius(max_fixed),ceil_radius(max_vary)
                        # Squared magnitudes are invariant under truncation sign.
                        energies=np.sum((np.abs(z)//256)**2,axis=1,dtype='int64')
                        ev=int(sum((int(v)//256)**2 for v in samplemax))
                        want=dict(speaker=speaker,component=component,frame=i,start_sample=i*160,m_fixed=max_fixed,m_vary=max_vary,
                                  u_fixed=uf,u_vary=uv,constant_e_max=int(max(energies[:16])),interior_e_max=int(max(energies[16:])),
                                  e_vary=ev,varying_exceeds_fixed_upper=ev>uf**2)
                        line=rows.readline(); check(bool(line),'missing frame receipt')
                        got=json.loads(line); check(got==want,'frame fields mismatch %s/%s/%d'%(speaker,component,i))
                        check(0<=uf<=uv and max(energies)<=uf**2 and ev<=uv**2,'conditional soundness')
                        total+=1;compared+=len(want);constant+=19;varying+=1;crossing+=int(want['varying_exceeds_fixed_upper'])
                        sm['frames']+=1;sm['constant_evaluations']+=19;sm['varying_witnesses']+=1
                        sm['varying_exceeds_fixed_upper']+=int(want['varying_exceeds_fixed_upper']);sm['zero_fixed_upper_frames']+=int(uf==0)
                        sm['sum_u_fixed']+=uf;sm['sum_u_vary']+=uv;sm['max_u_fixed']=max(sm['max_u_fixed'],uf)
                        sm['max_u_vary']=max(sm['max_u_vary'],uv);sm['max_upper_gap']=max(sm['max_upper_gap'],uv-uf)
                    summaries.append(sm)
            check(rows.readline()=='','unexpected extra receipt')
    check(total==3200 and constant==60800 and varying==3200 and len(access)==6,'independent run counts')
    check(result['source_payload_accesses']==access and result['source_component_summaries']==summaries
          and result['varying_exceeds_fixed_upper']==crossing and result['constant_box_violations']==result['varying_box_violations']==0,'aggregate reconciliation')
    w=result['algebraic_witness'];check(w['maximum_constant_numerator_energy']==4 and w['maximum_varying_numerator_energy']==8
          and w['fixed_bound_violated'] is True,'algebraic witness')
    check(all(result[k] is False for k in ('independent_blind','physical_target_measurement','physical_certificate','restoration_implemented','promotion_allowed'))
          and all(result[k]==0 for k in ('confirmation_audio_reads','f05_audio_reads','old_score_reads','real_microphone_reads','new_native_dsp_calls','new_aec3_calls','new_speech_calls','parameter_searches','retries')),'no promotion or reserved reads')
    out=dict(status='PASS_INDEPENDENT_DIRECT_DESIGN_READBACK',frozen_method=result['method_commit'],result_sha256=digest(result_path),
             frames_sha256=digest(rows_path),source_archive_sha256=SOURCE,frame_rows_checked=total,exact_fields_checked=compared,
             constant_model_checks=constant,varying_model_checks=varying,varying_exceeds_fixed_upper=crossing,
             source_payload_accesses=access,real_render_windows_read=4,confirmation_audio_reads=0,f05_audio_reads=0,old_score_reads=0,
             new_native_dsp_calls=0,new_aec3_calls=0,new_speech_calls=0,physical_certificate=False,promotion_allowed=False)
    with a.output.open('x') as f: json.dump(out,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps(out,sort_keys=True))

if __name__=='__main__':
    main()
