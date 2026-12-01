#!/usr/bin/env python3
"""Independent ELF32 raw-table readback; no compilation/link/execution."""
import argparse,hashlib,json,struct
from pathlib import Path

def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,m):
    if not ok:raise ValueError(m)
def cstr(b,i):return b[i:b.index(b'\0',i)].decode('ascii')
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--plan',type=Path,required=True);ap.add_argument('--plan-sha256',required=True);ap.add_argument('--result',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);a=ap.parse_args()
    p=json.loads(a.plan.read_bytes());need(sha(a.plan.read_bytes())==a.plan_sha256 and sha(Path(__file__).read_bytes())==p['reader_sha256'],'reader identity')
    root=a.result;raw=(root/'result.json').read_bytes();r=json.loads(raw);b=(root/'lt12.o').read_bytes()
    need(r['status']=='PASS_ARM_OBJECT_PREFLIGHT' and r['plan_sha256']==a.plan_sha256 and sha(b)==r['object_sha256'] and len(b)==r['object_bytes'],'object/receipt identity')
    need(b[:7]==b'\x7fELF\x01\x01\x01','ELF32 LE');h=struct.unpack_from('<HHIIIIIHHHHHH',b,16)
    need(h[0]==1 and h[1]==40 and h[2]==1 and h[10]==40 and h[11]>0 and h[12]<h[11],'REL ARM section table')
    sh=[struct.unpack_from('<10I',b,h[5]+40*i) for i in range(h[11])];sn=sh[h[12]];st=b[sn[4]:sn[4]+sn[5]];names=[cstr(st,x[0]) for x in sh];table=dict(zip(names,sh));need(len(table)==len(sh),'duplicate sections')
    for n,v in r['sections'].items():need(table[n][5]==v['bytes'],'section size '+n)
    need(table['.text'][5]==r['sections']['.text']['bytes'],'text identity')
    funcs={};undef=set()
    for x in sh:
        if x[1]!=2:continue
        need(x[9]==16 and x[6]<len(sh),'symbol format');s=sh[x[6]];strs=b[s[4]:s[4]+s[5]]
        for off in range(x[4],x[4]+x[5],16):
            name,val,size,info,other,ndx=struct.unpack_from('<IIIBBH',b,off);n=cstr(strs,name)
            if n and ndx==0:undef.add(n)
            if n and ndx!=0 and info&15==2:funcs[n]=size
    need(funcs==r['functions'] and sorted(undef)==r['undefined_symbols'],'symbol identity')
    su=(root/r['stack_report']).read_text().splitlines();stack={}
    for x in su:
        name,num,kind=x.split('\t');stack[name.split(':')[-1]]={'bytes':int(num),'kind':kind}
    need(stack==r['stack_usage'],'stack report equality')
    for n,d in p['source_hashes'].items():need(sha((root/n).read_bytes())==d,'source '+n)
    for c in r['commands']:need(c['returncode']==0 and sha((root/c['log']).read_bytes())==c['sha256'],'log '+c['log'])
    need(r['compile_calls']==1 and all(r[k]==0 for k in ('target_link_calls','target_execution_calls','native_dsp_calls','real_audio_reads','parameter_searches','retries')) and r['promotion_allowed'] is False,'scope')
    out={'status':'PASS_INDEPENDENT_ELF32_RAW_TABLE_READBACK','method_commit':r['method_commit'],'result_sha256':sha(raw),'object_sha256':sha(b),'section_rows_checked':len(r['sections']),'function_symbols_checked':len(funcs),'undefined_symbols':sorted(undef),'stack_rows_checked':len(stack),'text_bytes':table['.text'][5],'new_compile_calls':0,'target_execution_calls':0,'promotion_allowed':False,'limitation':'DWARF layouts are retained producer report; ELF section/symbol tables independently parsed, stack receipt independently parsed, no target execution.'};a.output.write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print(json.dumps(out,sort_keys=True))
if __name__=='__main__':main()
