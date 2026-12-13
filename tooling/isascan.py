#!/usr/bin/env python3
import subprocess, sys, re, os
OBJ="llvm-objdump"
CATS={
 "LSE": re.compile(r"^(cas|ldadd|ldclr|ldeor|ldset|ldsmax|ldsmin|ldumax|ldumin|swp|casp)"),
 "LDAPR": re.compile(r"^ldapr"),
 "RDM": re.compile(r"^(sqrdmlah|sqrdmlsh)$"),
 "dotprod": re.compile(r"^(sdot|udot|usdot|sudot)$"),
 "FHM": re.compile(r"^(fmlal|fmlal2|fmlsl|fmlsl2)$"),
 "JSCVT": re.compile(r"^fjcvtzs$"),
 "FCMA": re.compile(r"^(fcmla|fcadd)$"),
 "PAuth-real": re.compile(r"^(retaa|retab|braa|brab|blraa|blrab|ldraa|ldrab)$"),
 "MTE": re.compile(r"^(irg|gmi|subp|subps|stg|st2g|stzg|stz2g|ldg|stgp|addg|subg|ldgm|stgm)$"),
 "MOPS": re.compile(r"^(cpyf|cpy|set[pme]|setg[pme])"),
}
def scan(path):
    if not os.path.exists(path): return None
    out=subprocess.run([OBJ,"-d","--no-show-raw-insn",path],capture_output=True,text=True,errors="replace").stdout
    cnt={}; ung=0; grd=0; prev=[]
    for line in out.splitlines():
        m=re.match(r"^\s*[0-9a-f]+:\s*\t\s*(\S+)(.*)$",line)
        if not m: continue
        mn,ops=m.group(1),m.group(2)
        for c,rx in CATS.items():
            if rx.match(mn):
                cnt[c]=cnt.get(c,0)+1
                if c=="LSE":
                    g=any(re.search(r"\bcbz\s+w\d",p) or re.search(r"cbnz\s+w\d",p) for p in prev[-3:])
                    ung+=0 if g else 1; grd+=1 if g else 0
                break
        if re.search(r"\b(fmla|fmls|fadd|fsub|fmul|fdiv|fmax|fmin|fcvt)\b.*\bh\d",ops): cnt["FP16"]=cnt.get("FP16",0)+1
        if re.search(r"\b[zp]\d+\.[bhsdq]\b|\bp\d+/[zm]\b",ops): cnt["SVE"]=cnt.get("SVE",0)+1
        prev.append(mn+" "+ops)
    return cnt,ung,grd
for p in sys.argv[1:]:
    r=scan(p)
    if r is None: print(f"{os.path.basename(p):<20} MISSING"); continue
    c,ung,grd=r
    print(f"{os.path.basename(p):<20} LSE={c.get('LSE',0)}(ung={ung},grd={grd}) "+" ".join(f"{k}={v}" for k,v in c.items() if k!='LSE'))