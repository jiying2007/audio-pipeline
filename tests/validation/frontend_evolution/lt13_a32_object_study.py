#!/usr/bin/env python3
"""Bounded object-only preflight of the immutable LT12 composition. No target run."""
import argparse, hashlib, json, os, re, subprocess, tarfile, time
from pathlib import Path


def sha(data): return hashlib.sha256(data).hexdigest()
def fs(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def need(ok,msg):
    if not ok: raise ValueError(msg)
def save(p,x): p.write_text(json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+'\n')
def command(argv, root, name, commands):
    start=time.monotonic()
    p=subprocess.run(argv,cwd=root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=30,check=False)
    log=root/(name+'.log');log.write_bytes(p.stdout)
    commands.append({'argv':argv,'returncode':p.returncode,'wall_seconds':time.monotonic()-start,'log':log.name,'sha256':fs(log)})
    need(p.returncode==0,name+' failed; retain original log')
    return p.stdout.decode('utf-8')

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--plan',type=Path,required=True);ap.add_argument('--plan-sha256',required=True);ap.add_argument('--method',required=True);ap.add_argument('--archive',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);a=ap.parse_args()
    need(fs(a.plan)==a.plan_sha256,'plan identity');p=json.loads(a.plan.read_bytes());need(re.fullmatch('[0-9a-f]{40}',a.method),'method syntax');need(fs(Path(__file__))==p['study_sha256'],'study identity')
    root=a.output.resolve();root.mkdir(parents=False,exist_ok=False);commands=[];started=time.monotonic()
    try:
        need(a.archive.stat().st_size==p['archive']['bytes'] and fs(a.archive)==p['archive']['sha256'],'original archive')
        with tarfile.open(a.archive,'r:gz') as t:
            entries=t.getmembers();need(len(entries)==21 and all(x.isfile() for x in entries) and len({x.name for x in entries})==len(entries),'archive regular inventory')
            m=json.load(t.extractfile('manifest.json'));need(m['method_commit']==p['lt12_method'] and m['promotion_allowed'] is False,'archive lineage')
            need(set(m['files'])=={x.name for x in entries}-{'manifest.json'},'manifest exact members')
            for n,row in m['files'].items():
                b=t.extractfile(n).read();need(len(b)==row['bytes'] and sha(b)==row['sha256'],'archive member '+n)
                if n.startswith('method/') and n[7:] in p['source_hashes']:
                    need(sha(b)==p['source_hashes'][n[7:]],'source pin '+n);(root/n[7:]).write_bytes(b)
        need(all(fs(root/n)==h for n,h in p['source_hashes'].items()),'source bytes')
        for n,t in p['tools'].items(): need(fs(Path(t['path']))==t['sha256'],'tool '+n)
        c=p['tools']['clang']['path'];relf=p['tools']['readelf']['path'];dis=p['tools']['objdump']['path']
        command([c]+p['compiler_flags']+['-c','lt12_lease_bound.c','-o','lt12.o'],root,'compile',commands)
        obj=root/'lt12.o';need(obj.is_file(),'object missing')
        elf=command([relf,'-h','-A','-SW','-sW','-rW','--debug-dump=info','lt12.o'],root,'readelf',commands)
        command([dis,'-d','--no-show-raw-insn','lt12.o'],root,'disassembly',commands)
        need(re.search(r'Class:\s+ELF32',elf) and re.search(r'Data:.*little endian',elf) and re.search(r'Type:\s+REL',elf) and re.search(r'Machine:\s+ARM',elf),'ELF identity')
        sections={}
        for line in elf.splitlines():
            x=re.match(r'\s*\[\s*\d+\]\s+(\S+)\s+(\S+)\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s+\S+\s*(.*?)\s+\d+\s+\d+\s+\d+\s*$',line)
            if x: sections[x[1]]={'type':x[2],'bytes':int(x[5],16),'flags':x[6]}
        need('.text' in sections and sections['.text']['bytes']>0,'text section')
        funcs={};undefined=[]
        for line in elf.splitlines():
            x=re.match(r'\s*\d+:\s+[0-9a-fA-F]+\s+(\d+)\s+(\S+)\s+(\S+)\s+\S+\s+(\S+)\s+(.*)$',line)
            if x:
                size,kind,bind,ndx,name=x.groups()
                if ndx=='UND' and name:undefined.append(name)
                if kind=='FUNC' and ndx!='UND' and name: funcs[name]=int(size)
        need({'lt7_synthetic_bound','lt11_step','lt12_step'}<=set(funcs),'exported functions')
        su=list(root.glob('*.su'));need(len(su)==1,'stack usage receipt')
        stacks={}
        for line in su[0].read_text().splitlines():
            ident,amount,qual=line.split('\t');name=ident.rsplit(':',1)[-1];stacks[name]={'bytes':int(amount),'kind':qual}
        need({'lt7_synthetic_bound','lt11_step','lt12_step'}<=set(stacks),'stack records')
        # DWARF structure layout: parse DIE blocks, not assumptions about host sizeof.
        layouts={};current=None;attrs={}
        def flush():
            if current=='DW_TAG_structure_type' and 'name' in attrs and 'byte_size' in attrs:
                name=attrs['name'].split(':')[-1].strip()
                if name.startswith(('lt7_','lt11_','lt12_')): layouts[name]=int(attrs['byte_size'],0)
        for line in elf.splitlines():
            m=re.search(r'Abbrev Number: \d+\s+\((DW_TAG_\w+)\)',line)
            if m: flush();current=m[1];attrs={};continue
            m=re.search(r'DW_AT_(name|byte_size)\s*:\s*(.*)',line)
            if m:attrs[m[1]]=m[2].strip()
        flush()
        need({'lt12_state','lt12_output','lt11_request'}<=set(layouts),'DWARF struct sizes')
        report={'schema_version':1,'status':'PASS_ARM_OBJECT_PREFLIGHT','decision':p['decision'],'method_commit':a.method,'lt12_method':p['lt12_method'],'plan_sha256':a.plan_sha256,'source_archive_sha256':p['archive']['sha256'],'object_sha256':fs(obj),'object_bytes':obj.stat().st_size,'sections':sections,'functions':funcs,'undefined_symbols':sorted(set(undefined)),'stack_usage':stacks,'stack_report':su[0].name,'struct_sizes':layouts,'commands':commands,'compiler_flags':p['compiler_flags'],'compile_calls':1,'target_link_calls':0,'target_execution_calls':0,'native_dsp_calls':0,'real_audio_reads':0,'retries':0,'parameter_searches':0,'physical_target_measurement':False,'promotion_allowed':False,'wall_seconds':time.monotonic()-started}
        save(root/'result.json',report);print(json.dumps(report,sort_keys=True))
    except Exception as exc:
        save(root/'failure.json',{'status':'FAILED_CLOSED','method_commit':a.method,'error':repr(exc),'commands':commands,'promotion_allowed':False});raise
if __name__=='__main__':main()
