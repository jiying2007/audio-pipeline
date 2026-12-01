#!/usr/bin/env python3
"""Read-only recovery from original LT13 failed-report artifacts; no tool invocation."""
import argparse, hashlib, json, re, struct
from pathlib import Path

def sha(b): return hashlib.sha256(b).hexdigest()
def need(ok,msg):
    if not ok: raise ValueError(msg)
def cstr(b,i): return b[i:b.index(b'\0',i)].decode('ascii')
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--plan',type=Path,required=True);ap.add_argument('--expected-plan-sha256',required=True);ap.add_argument('--method',required=True);ap.add_argument('--original',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);a=ap.parse_args()
    raw=a.plan.read_bytes();p=json.loads(raw);need(sha(raw)==a.expected_plan_sha256 and sha(Path(__file__).read_bytes())==p['reader_sha256'],'method identity');root=a.original
    need(re.fullmatch('[a-f0-9]{40}',a.method) and not a.output.exists(),'fresh output or method')
    for n,h in p['original_files'].items():need(sha((root/n).read_bytes())==h,'original hash '+n)
    failure=json.loads((root/'failure.json').read_bytes());need(failure['status']=='FAILED_CLOSED' and failure['method_commit']==p['failed_method'] and '(data1) 88' in failure['error'] and len(failure['commands'])==3 and all(x['returncode']==0 for x in failure['commands']),'original failure preserved')
    for x in failure['commands']:need(sha((root/x['log']).read_bytes())==x['sha256'],'original log hash')
    b=(root/'lt12.o').read_bytes();need(b[:7]==b'\x7fELF\x01\x01\x01','ELF32 LE');h=struct.unpack_from('<HHIIIIIHHHHHH',b,16);need(h[0]==1 and h[1]==40 and h[2]==1 and h[10]==40 and h[11]>0 and h[12]<h[11] and h[9]==0,'REL ARM EABI');sections=[struct.unpack_from('<10I',b,h[5]+40*i) for i in range(h[11])];names_blob=sections[h[12]];strings=b[names_blob[4]:names_blob[4]+names_blob[5]];names=[cstr(strings,x[0]) for x in sections];need(len(set(names))==len(names),'section names');table=dict(zip(names,sections));text=(root/'readelf.log').read_text();dis=(root/'disassembly.log').read_text()
    for s in ('Tag_CPU_name: "cortex-a32"','Tag_CPU_arch: v8','Tag_ARM_ISA_use: Yes','Tag_ABI_VFP_args: VFP registers'):need(s in text,'ARM attribute '+s)
    # Compare each non-null raw ELF section with the original readelf section listing.
    reported={}
    for line in text.splitlines():
        m=re.match(r'\s*\[\s*(\d+)\]\s+(\S+)\s+(\S+)\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s*',line)
        if m and int(m[1])>0:
            idx=int(m[1]);need(names[idx]==m[2] and sections[idx][4]==int(m[5],16) and sections[idx][5]==int(m[6],16),'readelf section mismatch');reported[m[2]]=int(m[6],16)
    need(len(reported)==len(sections)-1,'all section rows')
    sym=table['.symtab'];need(sym[1]==2 and sym[9]==16 and sym[6]<len(sections),'symbol table');strsec=sections[sym[6]];strs=b[strsec[4]:strsec[4]+strsec[5]];symbols=[];func={};undefined=[]
    for off in range(sym[4],sym[4]+sym[5],16):
        name,val,size,info,other,idx=struct.unpack_from('<IIIBBH',b,off);n=cstr(strs,name);symbols.append(n)
        if n and idx==0:undefined.append(n)
        if n and idx!=0 and info&15==2:func[n]={'offset':val,'bytes':size,'section':names[idx]}
    expected={}
    for line in text.splitlines():
        m=re.match(r'\s*\d+:\s+([0-9a-fA-F]+)\s+(\d+)\s+FUNC\s+\S+\s+\S+\s+(\d+)\s+(\S+)\s*$',line)
        if m:expected[m[4]]={'offset':int(m[1],16),'bytes':int(m[2]),'section':names[int(m[3])]}
    need(func==expected and set(func)=={'lt11_step','lt7_synthetic_bound','lt12_step'},'function symbols')
    # Direct branch relocations in the single text section; no indirect call instruction accepted for static graph accounting.
    rel=table['.rel.text'];need(rel[1]==9 and rel[9]==8 and rel[6]==names.index('.symtab') and rel[7]==names.index('.text'),'text relocation linkage');calls=[]
    for off in range(rel[4],rel[4]+rel[5],8):
        addr,info=struct.unpack_from('<II',b,off);kind=info&255;dst=symbols[info>>8];src=[n for n,v in func.items() if v['offset']<=addr<v['offset']+v['bytes']];need(kind==28 and len(src)==1 and dst in func,'unexpected text relocation');calls.append({'source':src[0],'destination':dst,'offset':addr})
    observed=[int(m[1],16) for m in re.finditer(r'^\s*([0-9a-f]+):\s+bl\s+',dis,re.M)];need(sorted(observed)==sorted(x['offset'] for x in calls) and not re.search(r'^\s*[0-9a-f]+:\s+blx\s+',dis,re.M),'disassembly direct calls');need({(x['source'],x['destination']) for x in calls}=={('lt12_step','lt11_step'),('lt12_step','lt7_synthetic_bound')},'fixed graph')
    stack={}
    for line in (root/'lt12.su').read_text().splitlines():
        ident,amount,kind=line.split('\t');stack[ident.rsplit(':',1)[-1]]={'bytes':int(amount),'kind':kind}
    need(set(stack)==set(func) and all(x['kind']=='static' for x in stack.values()),'static stack rows')
    layouts={}
    for m in re.finditer(r'Abbrev Number: \d+ \(DW_TAG_structure_type\)\s*\n\s*<[^>]+>\s+DW_AT_name\s*:\s*[^\n]*?:\s*(lt(?:7|11|12)_\w+)\s*\n\s*<[^>]+>\s+DW_AT_byte_size\s*:\s*\(data\d+\)\s*(\d+)\s*\n',text):layouts[m[1]]=int(m[2])
    need(set(layouts)=={'lt11_grant','lt11_request','lt11_state','lt11_output','lt12_state','lt12_output','lt7_certificate','lt7_result'},'DWARF layout inventory')
    alloc={n:x[5] for n,x in table.items() if x[2]&2};footprint=layouts['lt12_state']+layouts['lt11_request']+layouts['lt12_output']+2*160*2
    result={'status':'PASS_READ_ONLY_ORIGINAL_ARM_OBJECT_REPORT_RECOVERY','decision':'OBJECT_RESOURCE_PREFLIGHT_ONLY_NO_TARGET_EXECUTION_NO_PROMOTION','method_commit':a.method,'failed_method':p['failed_method'],'original_status':'FAILED_CLOSED','original_failure_sha256':p['original_files']['failure.json'],'object_sha256':sha(b),'object_bytes':len(b),'section_count':len(sections),'non_null_section_rows_checked':len(reported),'allocated_section_bytes':alloc,'text_bytes':table['.text'][5],'functions':func,'undefined_named_symbols':sorted(undefined),'text_calls':calls,'stack_usage':stack,'known_direct_call_chain_stack_sum_bytes':stack['lt12_step']['bytes']+max(stack[x['destination']]['bytes'] for x in calls),'struct_sizes_from_original_dwarf_report':layouts,'caller_state_request_output_two_residual_frames_bytes':footprint,'original_compile_calls':1,'recovery_compile_calls':0,'target_link_calls':0,'target_execution_calls':0,'physical_target_measurement':False,'promotion_allowed':False,'limitation':'Original compiler and object analysis succeeded; original report FAILED_CLOSED. This new reader compares ELF raw tables and original report, does not independently decode DWARF, does not link or run. Known call-chain sum excludes caller, interrupt, linker/ABI/runtime/system effects; sizes are for this specific Clang object, not final SSC305 RAM or latency.'}
    a.output.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print(json.dumps(result,sort_keys=True))
if __name__=='__main__':main()
