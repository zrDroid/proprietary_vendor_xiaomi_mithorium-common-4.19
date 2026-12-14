#!/usr/bin/env python3
"""Pin, check, and patch exact land objects. No device I/O."""
import hashlib
from pathlib import Path
import struct
import sys
ROOT=Path(__file__).resolve().parent
QDP="6853dab303cb3b3be417711544c63ffaf4d8b8396e324539ed531710c3c153ff"
RIL="18140e4640fe30b283dca61eabcf4ace42dbf6907a461cbbe2e92fc0b601293d"
IDL="cfd94f0eb2bd3655dd3b84658145a8c7b2237a7a18800f977f6006ca0232cb0a"
CCI="0d1ac8e3d363e7a717d4923bb92b12f5b22ec5e3a8ee256d2f8183e5536dbe89"
QBIN="00b803191aaa362baaea8bf302913c9ab5eea0531fb98f1dc26a08c70570040b"
RBIN="0fe8beaff7ea2192c1b3269c183880626e9ef5913af5c0c3f2f3e9710132b444"
PH=struct.Struct("<II6Q")
def require(test,why):
    if not test: raise ValueError(why)
def pinned(path,want):
    b=bytearray(Path(path).read_bytes())
    require(hashlib.sha256(b).hexdigest()==want,f"unexpected SHA-256: {path}")
    return b
def headers(d):
    require(d[:5]==b"\x7fELF\x02" and struct.unpack_from("<H",d,18)[0]==183,"not ELF AArch64")
    off=struct.unpack_from("<Q",d,32)[0]
    ent,n=struct.unpack_from("<HH",d,54)
    require(ent==56,"unexpected PHDR width")
    return off,[list(PH.unpack_from(d,off+i*ent)) for i in range(n)]
def va(ph,a,n=4):
    p=[p for p in ph if p[0]==1 and p[3]<=a and a+n<=p[3]+p[5]]
    require(len(p)==1,f"not file-backed: {a:#x}")
    return p[0][2]+a-p[0][3]
def branch(d,ph,pc,dst,old,link=False):
    pos=va(ph,pc)
    require(d[pos:pos+4].hex()==old,f"wrong original opcode {pc:#x}")
    delta=dst-pc
    require(delta%4==0 and -(1<<27)<=delta<(1<<27),"branch range")
    struct.pack_into("<I",d,pos,(0x94000000 if link else 0x14000000)|((delta>>2)&0x3ffffff))
def patch_qdp(d,blob):
    off,h=headers(d)
    require(off==64 and len(h)==10 and h[0][0]==6,"unexpected QDP PHT")
    branch(d,h,0x20598,0x2d300,"e8d34039")
    branch(d,h,0x19460,0x2d394,"88310094",True)
    branch(d,h,0x2341c,0x2d420,"fd7bbda9")
    branch(d,h,0x21d14,0x2d440,"fd7bbaa9")
    branch(d,h,0x23740,0x2d460,"fd7bbda9")
    branch(d,h,0x245ac,0x2d480,"99050094",True)
    # 16 bytes of private process-local state in the original zero-fill RW tail.
    rw=[p for p in h if p[0]==1 and p[1]==6 and p[3]+p[6]==0x2c090]
    require(len(rw)==1 and rw[0][5]<rw[0][6],"unexpected QDP RW extent")
    rw[0][6]+=16
    base=0x2d000
    require(all((p[3]+p[6]+4095)&~4095<=base for p in h if p[0]==1),"QDP VA overlap")
    pos=(len(d)+4095)&~4095
    newlen=0x300+len(blob)
    h.insert(5,[1,5,pos,base,base,newlen,newlen,4096])
    count=len(h)
    h[0]=[6,4,pos,base,base,count*56,count*56,8]
    require(count*56<=0x300,"PHT overlaps payload")
    d.extend(bytes(pos+newlen-len(d)))
    for i,p in enumerate(h):PH.pack_into(d,pos+56*i,*p)
    struct.pack_into("<Q",d,32,pos)
    struct.pack_into("<H",d,56,count)
    d[pos+0x300:pos+newlen]=blob
    return d
def patch_ril(d,blob):
    off,h=headers(d)
    require(off==64 and len(h)==10 and h[0][0]==6,"unexpected RIL PHT")
    branch(d,h,0x1459c18,0x1d50300,"28110034")
    branch(d,h,0x145e3c8,0x1d503c0,"01018052")
    branch(d,h,0x145e3d8,0x1d50438,"1f040071")
    base=0x1d50000
    require(all((p[3]+p[6]+4095)&~4095<=base for p in h if p[0]==1),"RIL VA overlap")
    pos=(len(d)+4095)&~4095
    newlen=0x300+len(blob)
    h.insert(5,[1,5,pos,base,base,newlen,newlen,4096])
    count=len(h)
    h[0]=[6,4,pos,base,base,count*56,count*56,8]
    require(count*56<=0x300,"PHT overlaps payload")
    d.extend(bytes(pos+newlen-len(d)))
    for i,p in enumerate(h):PH.pack_into(d,pos+56*i,*p)
    struct.pack_into("<Q",d,32,pos)
    struct.pack_into("<H",d,56,count)
    d[pos+0x300:pos+newlen]=blob
    return d
def main(argv):
    if len(argv)==9 and argv[1]=="--one":
        _,_,kind,payload,qdp,ril,idl,cci,out=argv
        require(kind in ("qdp","ril"),"unknown output")
        q=pinned(qdp,QDP);r=pinned(ril,RIL);pinned(idl,IDL);pinned(cci,CCI)
        b=bytes.fromhex(pinned(payload,QBIN if kind=="qdp" else RBIN).decode("ascii"))
        outputs=[(out,patch_qdp(q,b) if kind=="qdp" else patch_ril(r,b))]
    else:
        require(len(argv)==7,"usage: patch.py QDP STOCK_RIL IDL CCI QDP-output RIL-output")
        q=pinned(argv[1],QDP);r=pinned(argv[2],RIL);pinned(argv[3],IDL);pinned(argv[4],CCI)
        outputs=[
            (argv[5],patch_qdp(q,bytes.fromhex(pinned(ROOT/"qdp.hex",QBIN).decode("ascii")))),
            (argv[6],patch_ril(r,bytes.fromhex(pinned(ROOT/"ril.hex",RBIN).decode("ascii")))),
        ]
    for p,b in outputs:
        with open(p,"xb") as f:f.write(b)
        print(hashlib.sha256(b).hexdigest(),p)
if __name__=="__main__":
    try:main(sys.argv)
    except (OSError,ValueError) as e:sys.exit(str(e))
