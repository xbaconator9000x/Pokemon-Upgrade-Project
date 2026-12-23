import struct,statistics
q=open('/home/claude/rom/jj_qol_v12_patcher.gba','rb').read()
def row(base,t):
    o=base+t*40
    return dict(flags=q[o],cls=q[o+1],pic=q[o+3],name=q[o+4:o+16],items=struct.unpack_from('<4H',q,o+16),dbl=struct.unpack_from('<I',q,o+24)[0],ai=struct.unpack_from('<I',q,o+28)[0],cnt=struct.unpack_from('<I',q,o+32)[0],ptr=struct.unpack_from('<I',q,o+36)[0])
def party(r):
    sz={0:8,1:16,2:8,3:16}[r['flags']]; o=r['ptr']-0x8000000; out=[]
    for k in range(r['cnt']):
        e=q[o+k*sz:o+k*sz+sz]
        out.append(dict(iv=struct.unpack_from('<H',e,0)[0],lvl=struct.unpack_from('<H',e,2)[0],sp=struct.unpack_from('<H',e,4)[0],item=struct.unpack_from('<H',e,6)[0] if sz==16 or r['flags']==2 else 0,mv=struct.unpack_from('<4H',e,8) if sz==16 and r['flags']==3 else ()))
    return out
