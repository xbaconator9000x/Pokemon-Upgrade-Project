"""brief.py ROM off [off..]: a compact reading of the routine at each offset: calls, RAM, constants, compares. Follows one tail stub."""
import sys,struct,re
sys.path.insert(0,'/home/claude/pokemon-upgrade-project')
from upc import codediff
d=open(sys.argv[1],'rb').read()
import re as _r,bisect
_mt=open(__import__('os').path.expanduser('~')+'/.cache/upc/pokefirered/pokefirered.map').read()
names=sorted({(int(a,16),n) for a,n in _r.findall(r'^\s+0x([0-9a-f]{8})\s+([A-Za-z_]\w+)(?: = \.)?\s*$',_mt,_r.M)}); A=[a for a,_ in names]
def sym(v):
    x=v&~1
    if (0x08000000<=x<0x08760000) or 0x02000000<=x<0x02040000 or 0x03000000<=x<0x03008000:
        i=bisect.bisect_right(A,x)-1
        if i>=0 and x-A[i]<0x400: return names[i][1]+('' if x==A[i] else f'+{x-A[i]:#x}')
    return None
u16=lambda o:struct.unpack_from('<H',d,o)[0]
u32=lambda o:struct.unpack_from('<I',d,o)[0]
CFRU={}
def brief(o,maxn=220,depth=0):
    out=[];regs={};pos=o;seen=0;end=o
    while seen<maxn and pos<len(d)-4:
        w=u16(pos);seen+=1
        if (w&0xF800)==0x4800:
            l=((pos+4)&~3)+(w&255)*4;v=u32(l) if l+4<=len(d) else 0
            regs[w>>8&7]=v;n=sym(v);out.append(n or hex(v))
        elif (w&0xF800)==0xF000 and (u16(pos+2)&0xF800)==0xF800:
            t=((w&0x7FF)<<11|u16(pos+2)&0x7FF)<<1;t=t-(1<<23) if t&(1<<22) else t;t+=pos+4
            x=None
            if 0<=t<len(d) and (u16(t)&0xFF87)==0x4700: x=regs.get(u16(t)>>3&15); x=(sym(x) or hex(x)) if x else 'reg'
            out.append('CALL '+(x or sym(t+0x8000000) or hex(t+0x8000000)));pos+=2
        elif (w&0xF800)==0x2800: out.append(f'cmp#{w&255}')
        elif (w&0xF800)==0x2000: regs[w>>8&7]=w&255;out.append(f'#{w&255}')
        elif (w&0xF800)==0x0000 and (w>>6&31) and (w>>3&7)==(w&7) and regs.get(w&7,1<<30)<256: regs[w&7]<<=w>>6&31;out[-1:]=[hex(regs[w&7])] if out else []
        elif (w&0xF000)==0xD000 and (w>>8&15)<14:
            t=pos+4+2*((w&255)-(256 if w&128 else 0));end=max(end,t);out.append(['eq','ne','cs','cc','mi','pl','vs','vc','hi','ls','ge','lt','gt','le'][w>>8&15]+'?')
        elif (w&0xF800)==0xE000:
            t=pos+4+2*((w&0x7FF)-(0x800 if w&0x400 else 0));end=max(end,t)
            if t<=pos and pos>=end: break
        elif (w&0xFF87)==0x4700 or (w&0xFF00)==0xBD00:
            r=w>>3&15
            if (w&0xFF87)==0x4700 and r in regs: out.append('JUMP '+(sym(regs[r]) or hex(regs[r])))
            if pos>=end: break
        elif (w&0xF800) in(0x7000,0x8000,0x6000): out.append('st')
        pos+=2
    s=' '.join(out);s=re.sub(r'(st )+st',r'st*',s);return s
def vlab(s):
    return s
if __name__=='__main__':
    for a in sys.argv[2:]:
        o=int(a,16)&0x1fffffe; print(hex(o),':',brief(o)[:900])
