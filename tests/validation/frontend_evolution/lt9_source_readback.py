#!/usr/bin/env python3
"""Independent byte-only readback of LT9 source; no decoder or DSP invocation."""
import argparse,hashlib,json,re,tarfile
from pathlib import Path,PurePosixPath

def need(x,msg):
    if not x:raise ValueError(msg)
def sha(x):return hashlib.sha256(x).hexdigest()
def file_sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def verify(a):
    root=a.prepared;r=json.loads((root/'result.json').read_bytes());sel=json.loads((root/'selection.json').read_bytes())
    need(file_sha(root/'result.json')==a.expected_result_sha256 and r['method_commit']==a.method,'receipt identity')
    need(file_sha(Path(__file__))==a.expected_reader_sha256,'reader identity')
    need(a.archive.stat().st_size==337926286 and file_sha(a.archive)=='76f87d090650617fca0cac8f88b9416e0ebf80350acb97b343a85fa903728ab3','archive identity')
    exclude={84,174,251,422,652,777,1272,1462,1673,1919,1988,1993,2035,2078,2086,2277,2412,2428,2803,2902,3000,3081,3170,3536}
    need(r['status']=='PASS_SCOPE_SEPARATED_DEVELOPMENT_SOURCE_ONLY' and r['role']=='DEVELOPMENT_ONLY_SCOPE_SEPARATED_NOT_BLIND' and not r['global_unseen_or_blind'] and set(r['excluded_speakers'])==exclude,'role')
    need(r['selected_speakers']==[3576,3752,3853,5338] and not exclude.intersection(r['selected_speakers']),'speaker separation')
    rows=r['source_rows'];by={x['member']:x for x in rows};notices=r['notices'];need(len(rows)==len(by)==16 and set(notices)=={'LibriSpeech/LICENSE.TXT','LibriSpeech/README.TXT','LibriSpeech/SPEAKERS.TXT'},'source inventory')
    paths=[];seen=set();actual_reads=[];frame_total=0;pcm_by={}
    with tarfile.open(a.archive,'r|gz') as t:
        for m in t:
            p=PurePosixPath(m.name);need(not p.is_absolute() and '..' not in p.parts and m.name not in seen and (m.isfile() or m.isdir()),'archive member safety');seen.add(m.name)
            if len(p.parts)==5 and p.parts[:2]==('LibriSpeech','dev-clean') and p.suffix=='.flac':
                s,c,u=map(int,p.stem.split('-'));need((str(s),str(c))==p.parts[2:4] and m.isfile(),'path identity');paths.append((s,c,u,m.name))
            if m.name in by:
                x=by[m.name];b=t.extractfile(m).read();actual_reads.append(m.name)
                need(len(b)==x['flac_bytes'] and sha(b)==x['flac_sha256'] and b==(root/x['flac_file']).read_bytes(),'original FLAC identity')
                # Independent STREAMINFO parsing via explicit bit-string fields.
                need(b[:4]==b'fLaC' and b[4]&127==0 and int.from_bytes(b[5:8],'big')==34,'FLAC header')
                bits=''.join(f'{v:08b}' for v in b[18:26]);rate=int(bits[:20],2);ch=int(bits[20:23],2)+1;depth=int(bits[23:28],2)+1;n=int(bits[28:],2);native_md5=b[26:42].hex()
                pcm=(root/x['pcm_file']).read_bytes();need((rate,ch,depth)==(16000,1,16) and n==x['frames'] and len(pcm)==2*n,'native format/frames')
                need(native_md5!='0'*32 and native_md5==x['pcm_md5']==hashlib.md5(pcm).hexdigest() and sha(pcm)==x['pcm_sha256'],'native PCM digest')
                pcm_by[m.name]=pcm;frame_total+=n
            elif m.name in notices:
                b=t.extractfile(m).read();actual_reads.append(m.name);x=notices[m.name];need(len(b)==x['bytes'] and sha(b)==x['sha256'] and b==(root/x['file']).read_bytes(),'rights notice identity')
    all_speakers=sorted({x[0] for x in paths});chosen=[s for s in all_speakers if s not in exclude][:4]
    names=[x[3] for s in chosen for x in sorted(y for y in paths if y[0]==s)[:4]]
    need(len(paths)==2703 and len(all_speakers)==40 and chosen==r['selected_speakers']==sel['speakers'] and names==sel['selected'] and set(names)==set(by),'selection recomputed')
    need(set(actual_reads)==set(by)|set(notices) and len(actual_reads)==19,'payload read set')
    need(len(r['windows'])==4 and frame_total==r['full_pcm_frames'],'frame totals')
    for s,w in zip(chosen,r['windows']):
        need(w['speaker']==s and w['frames']==64000,'window identity');seq=[n for n in names if by[n]['speaker']==s];expect=b''.join(pcm_by[n] for n in seq)[:128000]
        parts=[];end=0
        for span in w['spans']:
            n=span['member'];l,h=span['source_start'],span['source_end'];need(n in seq and l==0 and 0<h<=by[n]['frames'] and span['window_start']==end and span['window_end']==end+h-l,'window span')
            parts.append(pcm_by[n][2*l:2*h]);end+=h-l
        got=(root/w['file']).read_bytes();need(end==64000 and len(expect)==128000 and b''.join(parts)==got==expect and sha(got)==w['sha256'],'exact window bytes')
        need(w['crosses_original_utterances']==(len(w['spans'])>1),'window boundary flag')
    need(file_sha(root/'notices'/'ATTRIBUTION.txt')==r['attribution_sha256'] and json.loads((root/'decoder.json').read_bytes())['sha256']==r['decoder_sha256'],'rights/decoder receipts')
    need(all(r[k]==0 for k in ('confirmation_audio_reads','f05_audio_reads','old_score_reads','new_native_dsp_calls','speech_inference_calls','parameter_searches','retries')) and r['promotion_allowed'] is r['acoustic_execution_allowed'] is False,'authority')
    out={'status':'PASS_INDEPENDENT_SOURCE_BYTE_READBACK_NO_CODEC','method_commit':a.method,'result_sha256':a.expected_result_sha256,'reader_sha256':a.expected_reader_sha256,'source_archive_sha256':r['archive_sha256'],'role':r['role'],'global_unseen_or_blind':False,'speakers':chosen,'original_flac_files':16,'full_pcm_md5_checks':16,'full_pcm_frames':frame_total,'windows_reconstructed':4,'window_frames':256000,'notice_files':3,'explicit_payload_reads':19,'new_codec_calls':0,'new_native_dsp_calls':0,'speech_inference_calls':0,'promotion_allowed':False}
    with a.output.open('x') as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
    print(json.dumps(out,sort_keys=True))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--archive',type=Path,required=True);p.add_argument('--prepared',type=Path,required=True);p.add_argument('--method',required=True);p.add_argument('--expected-result-sha256',required=True);p.add_argument('--expected-reader-sha256',required=True);p.add_argument('--output',type=Path,required=True);verify(p.parse_args())
