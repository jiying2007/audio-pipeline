#!/usr/bin/env python3
"""LT9 source-only materialization: fixed non-blind development cohort."""
import argparse
import hashlib
import json
import re
import subprocess
import tarfile
import time
from pathlib import Path, PurePosixPath

ARCHIVE_SHA = '76f87d090650617fca0cac8f88b9416e0ebf80350acb97b343a85fa903728ab3'
ARCHIVE_MD5 = '42e2234ba48799c1f50f24a7926300a1'
ARCHIVE_BYTES = 337926286
EXCLUDED = (84,174,251,422,652,777,1272,1462,1673,1919,1988,1993,2035,2078,2086,2277,2412,2428,2803,2902,3000,3081,3170,3536)
GROUPS = ((3576,138058),(3752,4943),(3853,163249),(5338,24615))
SELECTED = tuple(f'LibriSpeech/dev-clean/{s}/{c}/{s}-{c}-{i:04d}.flac' for s,c in GROUPS for i in range(4))
NOTICES = ('LibriSpeech/LICENSE.TXT','LibriSpeech/README.TXT','LibriSpeech/SPEAKERS.TXT')
PATTERN = re.compile(r'LibriSpeech/dev-clean/(\d+)/(\d+)/(\d+)-(\d+)-(\d+)\.flac')
ROLE = 'DEVELOPMENT_ONLY_SCOPE_SEPARATED_NOT_BLIND'

def need(ok, msg):
    if not ok:
        raise ValueError(msg)

def hashes(path):
    sha,md5=hashlib.sha256(),hashlib.md5()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):
            sha.update(b);md5.update(b)
    return sha.hexdigest(),md5.hexdigest()

def digest(b): return hashlib.sha256(b).hexdigest()
def write_json(path,obj): path.write_text(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+'\n')

def streaminfo(data):
    need(len(data)>=42 and data[:4]==b'fLaC' and data[4]&127==0 and int.from_bytes(data[5:8],'big')==34,'FLAC STREAMINFO')
    x=data[8:42];v=int.from_bytes(x[10:18],'big')
    rate=v>>44;channels=((v>>41)&7)+1;bits=((v>>36)&31)+1;samples=v&((1<<36)-1)
    need((rate,channels,bits)==(16000,1,16) and 0<samples<=960000,'FLAC native format or duration')
    need(x[18:34]!=bytes(16),'missing PCM MD5')
    return samples,x[18:34].hex()

def prepare(archive,output,method,expected_sha,plan_sha):
    start=time.monotonic()
    need(re.fullmatch(r'[0-9a-f]{40}',method) and re.fullmatch(r'[0-9a-f]{64}',plan_sha),'frozen method/plan')
    need(hashes(Path(__file__))[0]==expected_sha,'source identity')
    need(archive.is_file() and not archive.is_symlink() and archive.stat().st_size==ARCHIVE_BYTES,'source archive size/type')
    need(hashes(archive)==(ARCHIVE_SHA,ARCHIVE_MD5),'source archive identity')
    output.mkdir(parents=True,exist_ok=False)
    try:
        for sub in ('flac','pcm','windows','notices'): (output/sub).mkdir()
        members={};seen=set();metadata=[];total=0;reads=[]
        # Compressed archive traversal is transport; only the fixed 19 member payloads
        # are explicitly extracted. No reserved speaker waveform is decoded or scored.
        with tarfile.open(archive,'r|gz') as t:
            for m in t:
                path=PurePosixPath(m.name)
                need(not path.is_absolute() and '..' not in path.parts and m.name not in seen,'unsafe/duplicate member')
                seen.add(m.name);need(len(seen)<=10000 and (m.isfile() or m.isdir()),'member type/count')
                need(0<=m.size<=5000000,'member size');total+=m.size;need(total<=1073741824,'archive expansion')
                match=PATTERN.fullmatch(m.name)
                if match:
                    a,b,c,d,e=map(int,match.groups());need(m.isfile() and (a,b)==(c,d),'source filename')
                    metadata.append((a,b,e,m.name))
                if m.name in SELECTED or m.name in NOTICES:
                    need(m.isfile() and m.size>0,'selected member type')
                    raw=t.extractfile(m).read();need(len(raw)==m.size,'short read')
                    target=output/('flac' if m.name in SELECTED else 'notices')/path.name
                    with target.open('xb') as f:f.write(raw)
                    members[m.name]={'bytes':len(raw),'sha256':digest(raw),'file':str(target.relative_to(output))};reads.append(m.name)
        speakers=sorted({row[0] for row in metadata})
        chosen=[s for s in speakers if s not in EXCLUDED][:4]
        names=tuple(row[3] for s in chosen for row in sorted(x for x in metadata if x[0]==s)[:4])
        need(len(metadata)==2703 and len(speakers)==40 and chosen==[s for s,_ in GROUPS] and names==SELECTED,'deterministic metadata selection')
        need(set(members)==set(SELECTED+NOTICES) and len(reads)==19,'payload access inventory')
        write_json(output/'selection.json',{'archive_sha256':ARCHIVE_SHA,'speakers':chosen,'excluded':list(EXCLUDED),'all_speakers':speakers,'flac_member_count':len(metadata),'selected':list(SELECTED),'role':ROLE,'method_commit':method,'plan_sha256':plan_sha,'explicit_payload_reads':reads,'global_unseen_or_blind':False})
        ffmpeg=Path('/usr/bin/ffmpeg');need(ffmpeg.is_file(),'ffmpeg missing')
        decoder={'path':str(ffmpeg),'sha256':hashes(ffmpeg)[0], 'version':subprocess.check_output([str(ffmpeg),'-version'],text=True,timeout=10), 'license':subprocess.check_output([str(ffmpeg),'-L'],text=True,timeout=10)}
        write_json(output/'decoder.json',decoder)
        rows=[];windows=[];decode_seconds=0.0
        for s,c in GROUPS:
            clips=[];spans=[];remaining=64000;offset=0
            for i in range(4):
                name=f'LibriSpeech/dev-clean/{s}/{c}/{s}-{c}-{i:04d}.flac';flac=output/members[name]['file'];raw=flac.read_bytes()
                samples,md5=streaminfo(raw);t0=time.monotonic()
                pcm=subprocess.run([str(ffmpeg),'-nostdin','-v','error','-threads','1','-i',str(flac),'-map','0:a:0','-c:a','pcm_s16le','-f','s16le','-'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True,timeout=20).stdout
                elapsed=time.monotonic()-t0;decode_seconds+=elapsed;need(decode_seconds<=180,'decode budget')
                need(len(pcm)==2*samples and hashlib.md5(pcm).hexdigest()==md5,'lossless PCM identity')
                pcm_path=output/'pcm'/(flac.stem+'.s16');pcm_path.write_bytes(pcm)
                rows.append({'speaker':s,'member':name,'flac_file':members[name]['file'],'flac_bytes':len(raw),'flac_sha256':digest(raw),'pcm_file':str(pcm_path.relative_to(output)),'pcm_sha256':digest(pcm),'pcm_md5':md5,'frames':samples,'decode_wall_seconds':elapsed})
                take=min(remaining,samples)
                if take:
                    clips.append(pcm[:2*take]);spans.append({'member':name,'source_start':0,'source_end':take,'window_start':offset,'window_end':offset+take});offset+=take;remaining-=take
            need(remaining==0,'short fixed window')
            window=b''.join(clips);path=output/'windows'/f'speaker-{s}.s16';path.write_bytes(window)
            windows.append({'speaker':s,'file':str(path.relative_to(output)),'sha256':digest(window),'frames':64000,'spans':spans,'crosses_original_utterances':len(spans)>1})
        need(len(rows)==16 and len(windows)==4 and len({r['flac_sha256'] for r in rows})==16,'source cardinality')
        attribution='LibriSpeech dev-clean (Vassil Panayotov et al.), OpenSLR 12, https://www.openslr.org/12/; CC BY 4.0, https://creativecommons.org/licenses/by/4.0/. Original notices preserved. Native lossless FLAC decoding; deterministic concatenated prefix windows; no resampling or normalization. Development only, NOT_BLIND. No redistribution by this tool.'
        (output/'notices'/'ATTRIBUTION.txt').write_text(attribution+'\n')
        receipt={'status':'PASS_SCOPE_SEPARATED_DEVELOPMENT_SOURCE_ONLY','role':ROLE,'global_unseen_or_blind':False,'method_commit':method,'plan_sha256':plan_sha,'source_sha256':expected_sha,'archive_sha256':ARCHIVE_SHA,'archive_md5':ARCHIVE_MD5,'archive_bytes':ARCHIVE_BYTES,'selected_speakers':chosen,'excluded_speakers':list(EXCLUDED),'explicit_payload_reads':reads,'selected_flac_count':16,'decode_calls':16,'full_pcm_frames':sum(r['frames'] for r in rows),'window_frames':256000,'source_rows':rows,'windows':windows,'notices':{n:members[n] for n in NOTICES},'attribution_sha256':digest((output/'notices'/'ATTRIBUTION.txt').read_bytes()),'decoder_sha256':decoder['sha256'],'decode_wall_seconds':decode_seconds,'wall_seconds':time.monotonic()-start,'confirmation_audio_reads':0,'f05_audio_reads':0,'old_score_reads':0,'new_native_dsp_calls':0,'speech_inference_calls':0,'parameter_searches':0,'retries':0,'acoustic_execution_allowed':False,'promotion_allowed':False}
        need(receipt['wall_seconds']<=300,'source preparation deadline')
        write_json(output/'result.json',receipt)
    except Exception as e:
        write_json(output/'failure.json',{'status':'FAILED_CLOSED','reason':str(e),'method_commit':method});raise

def main():
    p=argparse.ArgumentParser();p.add_argument('--archive',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--method',required=True);p.add_argument('--expected-source-sha256',required=True);p.add_argument('--plan-sha256',required=True);a=p.parse_args();prepare(a.archive,a.output,a.method,a.expected_source_sha256,a.plan_sha256)
if __name__=='__main__':main()
