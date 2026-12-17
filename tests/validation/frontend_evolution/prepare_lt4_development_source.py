#!/usr/bin/env python3
"""One fixed source-only subset of an already admitted CAS artifact.
Never extract confirmation audio or historical acoustic results. No DSP,
quality score, candidate selection, threshold search or promotion.
"""
from __future__ import annotations
import argparse, hashlib, json, re, stat, subprocess, tempfile, time, zipfile
from pathlib import Path, PurePosixPath

MAIN = '478fc34d1ef86099d4c9a9303d7dea0dbf678690'
RUN = '46204485236'
ARTIFACT = 15286864493
ZIP_SIZE = 470179481
ZIP_SHA = '350b3b2d1f270bc52eccdae2ee590de1a1b5f80447805637570bed000cd5efb2'
TOOL_SHA = 'caef42bc30521fe56fb7020549c5ba30450f37ed7cb49628dd06694cbc1b061b'
ARCHIVE_SHA = '76f87d090650617fca0cac8f88b9416e0ebf80350acb97b343a85fa903728ab3'
ARCHIVE_MD5 = '42e2234ba48799c1f50f24a7926300a1'
SOURCE_DIGEST = 'f77a897bf9681af2c09f57515b99fb2d7ca072dc93371d438e872579e39f801e'
PLAN_SHA = 'f952a6ec0e0cadcae962eb93abc922bb311021687e827df7682fde112ec92767'
DEV = (1673, 1919, 1988, 1993)
CONFIRM = (2035, 2078, 2086, 2277)
F07 = (84, 174, 251, 422, 652, 777, 1272, 1462)
F05 = (2412, 2428, 2803, 2902, 3000, 3081, 3170, 3536)
PREFIX = 'effects/data/'
NOTICES = ('ATTRIBUTION.txt', 'LICENSE.TXT', 'README.TXT', 'SPEAKERS.TXT', 'decoder-version.txt')
LIMIT = 90.0


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canon(data):
    return json.dumps(data, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def file_sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def pairs_unique(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, 'duplicate JSON key')
        out[key] = value
    return out


def metadata(raw, limit):
    need(0 < len(raw) <= limit, 'metadata size')
    return json.loads(raw, object_pairs_hook=pairs_unique,
                      parse_constant=lambda v: (_ for _ in ()).throw(ValueError('nonfinite JSON')))


def valid_member(info):
    return (not info.is_dir() and not info.flag_bits & 1 and
            stat.S_IFMT(info.external_attr >> 16) == stat.S_IFREG and
            0 <= info.file_size <= 600_000_000)


def remaining(start):
    left = LIMIT - (time.monotonic() - start)
    need(left > 0, 'source preparation deadline')
    return left


def receipt_plan(record, source_rows):
    need(record['source_id'] == 'librispeech-dev-clean-spatial-v1' and
         record['status'] == 'SOURCE_ONLY_NOT_ACOUSTIC_EVIDENCE' and
         record['shipping_authority'] is False and
         record['url'] == 'https://www.openslr.org/resources/12/dev-clean.tar.gz' and
         record['archive_sha256'] == ARCHIVE_SHA and record['archive_md5'] == ARCHIVE_MD5 and
         record['archive_bytes'] == 337926286 and record['plan_sha256'] == PLAN_SHA, 'source identity')
    bound = {k: record[k] for k in ('archive_sha256', 'archive_md5', 'archive_bytes', 'speaker_selection')}
    bound['files_sha256'] = {k: v for k, v in record['files_sha256'].items() if k != 'decoder-version.txt'}
    need(sha(canon(bound)) == SOURCE_DIGEST, 'independent source admission digest')
    rows = record['speaker_selection']
    need([r['speaker'] for r in rows] == list(DEV + CONFIRM), 'speaker order')
    need(set(DEV).isdisjoint(F07 + CONFIRM + F05), 'speaker overlap')
    need(set(source_rows) == set(record['files_sha256']) | {'source-receipt.json'}, 'source member inventory')
    need(len(source_rows) == 46, 'source member count')
    for name, digest in record['files_sha256'].items():
        need(source_rows[name]['sha256'] == digest, 'source receipt / CAS hash mismatch')
    chosen = list(NOTICES)
    for i, row in enumerate(rows):
        need(row['pair_index'] == i // 2 and row['position'] == ('target' if i % 2 == 0 else 'interferer') and
             row['role'] == ('fresh-fixed-development' if i < 4 else 'fresh-fixed-confirmation') and
             row['window_frames'] == 64000 and len(row['originals']) == 4, 'source role or length drift')
        if i >= 4:
            continue  # Metadata only: never decompress confirmation payloads.
        name = 'speaker-' + str(row['speaker']) + '.s16'
        need(row['window_file'] == name and row['window_sha256'] == record['files_sha256'][name], 'window identity')
        chosen.append(name)
        for original in row['originals']:
            n = PurePosixPath(original['member'])
            need(len(n.parts) == 5 and n.parts[:3] == ('LibriSpeech','dev-clean',str(row['speaker'])) and
                 re.fullmatch(str(row['speaker']) + r'-[0-9]+-[0-9]+\.flac', n.name), 'FLAC source member identity')
            name = 'flac/' + n.name
            need(original['flac_sha256'] == record['files_sha256'][name] and
                 type(original['frames']) is int and 0 < original['frames'] <= 16000 * 60, 'FLAC identity or size')
            chosen.append(name)
    need(len(chosen) == len(set(chosen)) == 25, 'selected development-only membership')
    return rows[:4], sorted(chosen)


def prepare(archive, output):
    start = time.monotonic()
    need(archive.is_file() and not archive.is_symlink() and archive.stat().st_size == ZIP_SIZE and file_sha(archive) == ZIP_SHA,
         'pinned outer ZIP identity')
    need(not output.exists() and not output.is_symlink() and output.parent.is_dir(), 'fresh output required')
    ffmpeg = Path('/usr/bin/ffmpeg')
    need(ffmpeg.is_file(), 'fixed local ffmpeg missing')
    reads = []
    with tempfile.TemporaryDirectory(prefix='lt4-source-', dir=output.parent) as tmp:
        root = Path(tmp)
        with zipfile.ZipFile(archive) as outer:
            members = outer.infolist()
            need(len(members) == 2 and {m.filename for m in members} == {'evidence.zip', 'transport.json'} and not outer.comment and
                 all(valid_member(m) and m.compress_type == zipfile.ZIP_STORED for m in members), 'CAS outer contract')
            need(outer.getinfo('transport.json').file_size <= 32768, 'transport receipt size')
            side = metadata(outer.read('transport.json'), 32768)
            need(side['schema'] == 'audio-pipeline-evidence-cas-v1' and side['authority'] == 'BYTE_TRANSPORT_ONLY' and
                 side['execution_source'] == MAIN and side['run_id'] == RUN and side['wire_or_billing_measurement'] is False and
                 side['archive_bytes'] == outer.getinfo('evidence.zip').file_size, 'transport identity')
            inner = root/'evidence.zip'
            h = hashlib.sha256(); size = 0
            with outer.open('evidence.zip') as src, inner.open('xb') as dst:
                for data in iter(lambda: src.read(1048576), b''):
                    remaining(start); size += len(data); h.update(data); dst.write(data)
            need(size == side['archive_bytes'] and h.hexdigest() == side['archive_sha256'], 'inner archive identity')
        with zipfile.ZipFile(inner) as z:
            entries = z.infolist()
            need(0 < len(entries) <= 30000 and not z.comment and len({m.filename for m in entries}) == len(entries) and
                 all(valid_member(m) and m.compress_type == zipfile.ZIP_DEFLATED and
                     (m.filename == 'manifest.json' or re.fullmatch(r'objects/[0-9a-f]{64}',m.filename)) for m in entries), 'CAS inner inventory')
            need(0 < z.getinfo('manifest.json').file_size <= 16_000_000, 'manifest size')
            raw = z.read('manifest.json')
            need(sha(raw) == side['manifest_sha256'], 'manifest hash')
            manifest = metadata(raw, 16_000_000)
            need(manifest['schema'] == side['schema'] and manifest['authority'] == 'BYTE_TRANSPORT_ONLY' and
                 manifest['execution_source'] == MAIN and manifest['run_id'] == RUN and manifest['tool_sha256'] == TOOL_SHA,
                 'manifest identity')
            allrows = manifest['files']; groups = {}
            need(0 < len(allrows) <= 30000 and len({r['path'] for r in allrows}) == len(allrows), 'manifest duplicate path')
            for row in allrows:
                d = row['sha256']; n = row['bytes']
                need(re.fullmatch(r'[0-9a-f]{64}', d) and type(n) is int and 0 <= n <= 600_000_000, 'manifest object identity')
                need(d not in groups or groups[d] == n, 'manifest size collision'); groups[d] = n
            need(set(z.namelist()) == {'manifest.json'} | {'objects/'+d for d in groups} and
                 all(z.getinfo('objects/'+d).file_size == n for d,n in groups.items()) and
                 side['files'] == len(allrows) and side['unique_blobs'] == len(groups) and
                 side['logical_bytes'] == manifest['logical_bytes'] == sum(r['bytes'] for r in allrows) and
                 side['unique_bytes'] == manifest['unique_bytes'] == sum(groups.values()), 'CAS metadata accounting')
            source_rows = {r['path'][len(PREFIX):]:r for r in allrows if r['path'].startswith(PREFIX)}
            def read_source(name):
                row = source_rows[name]
                need(0 < row['bytes'] <= 8_000_000, 'selected member limit')
                data = z.read('objects/' + row['sha256']); reads.append(name)
                need(len(data) == row['bytes'] and sha(data) == row['sha256'], 'selected CAS object hash')
                return data
            receipt = read_source('source-receipt.json')
            record = metadata(receipt, 262144)
            selected, names = receipt_plan(record, source_rows)
            payload = root/'development'; payload.mkdir(); (payload/'flac').mkdir(); (payload/'pcm').mkdir()
            for name in names:
                data = read_source(name)
                with (payload/name).open('xb') as f: f.write(data)
            decoded = []
            for row in selected:
                parts = []
                for original in row['originals']:
                    name = PurePosixPath(original['member']).name
                    data = subprocess.run([str(ffmpeg), '-nostdin', '-v','error','-i',str(payload/'flac'/name),
                                           '-map','0:a:0','-c:a','pcm_s16le','-f','s16le','-'],
                                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                          timeout=min(8, remaining(start)),check=True).stdout
                    need(len(data) == original['frames']*2 and sha(data)==original['pcm_sha256'], 'independent decoded PCM mismatch')
                    pcm_name = 'pcm/'+name.replace('.flac','.s16')
                    with (payload/pcm_name).open('xb') as f: f.write(data)
                    decoded.append({'speaker':row['speaker'],'source':name,'file':pcm_name,'frames':original['frames'],'sha256':sha(data)})
                    parts.append(data)
                need(b''.join(parts)[:128000] == (payload/row['window_file']).read_bytes(), 'frozen 4-second window mismatch')
            need(reads == ['source-receipt.json'] + names and len(decoded) == 16, 'payload access budget')
            result = {'status':'PASS_FIXED_DEVELOPMENT_SOURCE_ONLY','authority':'previously-admitted-development-source-subset-only',
                      'source_main':MAIN,'source_run':int(RUN),'source_artifact_id':ARTIFACT,'source_zip_sha256':ZIP_SHA,
                      'source_receipt_sha256':sha(receipt),'source_admission_digest':SOURCE_DIGEST,'transport':side,
                      'speakers':list(DEV),'excluded_confirmation_speakers':list(CONFIRM),'excluded_f05_speakers':list(F05),
                      'speaker_disjoint_from_F07':True,'globally_unseen_or_blind':False,'previously_used_for_spatial_development':True,
                      'source_payload_accesses':reads,'selected_source_rows':selected,'decoded':decoded,'windows':4,
                      'decode_calls':16,'new_native_dsp_calls':0,'new_acoustic_scores':0,'confirmation_audio_reads':0,
                      'f05_audio_reads':0,'training_runs':0,'candidate_searches':0,'promotion_allowed':False,
                      'source_file_hashes':{str(p.relative_to(payload)):file_sha(p) for p in sorted(payload.rglob('*')) if p.is_file()},
                      'ffmpeg_sha256':file_sha(ffmpeg),'wall_seconds':time.monotonic()-start}
            remaining(start)
            (payload/'receipt.json').write_bytes(json.dumps(result,indent=2,sort_keys=True,allow_nan=False).encode()+b'\n')
            payload.rename(output)
    print('PASS_FIXED_DEVELOPMENT_SOURCE_ONLY',len(decoded),'originals',len(reads),'source-object reads',len(result['source_file_hashes']),'files')
    return result


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive',type=Path);p.add_argument('output',type=Path);args=p.parse_args()
    prepare(args.archive,args.output)
