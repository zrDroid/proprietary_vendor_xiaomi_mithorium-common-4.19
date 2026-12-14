#!/usr/bin/env python3
"""Exercise patched AArch64 with mocked kernel and WDS boundaries. No device I/O."""
import io,struct,sys,unittest
from pathlib import Path
from elftools.elf.elffile import ELFFile
from unicorn import Uc,UC_ARCH_ARM64,UC_MODE_ARM,UC_HOOK_CODE,UC_HOOK_INTR
from unicorn.arm64_const import *
import patch
D=0x1000000
S=0x2000000
H=0x3000000
SENTINEL=H+0xff00
REG=[UC_ARM64_REG_X0,UC_ARM64_REG_X1,UC_ARM64_REG_X2,UC_ARM64_REG_X3,UC_ARM64_REG_X4,UC_ARM64_REG_X5,UC_ARM64_REG_X6,UC_ARM64_REG_X7]
U64=(1<<64)-1
SOURCE=Path(sys.argv.pop(1))
Q=patch.patch_qdp(patch.pinned(SOURCE,patch.QDP),bytes.fromhex(patch.pinned(Path("qdp.hex"),patch.QBIN).decode()))
def p32(x):return struct.pack("<I",x)
def p64(x):return struct.pack("<Q",x)

class VM:
 def __init__(self):
  self.u=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
  for a,n in [(D,0x50000),(S,0x40000),(H,0x10000)]:self.u.mem_map(a,n)
  f=ELFFile(io.BytesIO(Q))
  for seg in f.iter_segments(type="PT_LOAD"):
   self.u.mem_write(D+seg["p_vaddr"],seg.data())
  u=self.u
  for i,name in enumerate(("global_qmi_wds_hndl","qdp_inited","qdp_modem_supports_epc_profile","qdp_allow_update_modem_profile","carrier_config_flag","param_tech_map_tbl","isAPAssistMode","qdp_modem_supports_nonpersist_flag","qdp_sig_handler_tbl")):
   sym=f.get_section_by_name(".dynsym").get_symbol_by_name(name)[0]["st_value"]
   u.mem_write(D+0x2a5c8+8*i,p64(D+sym))
   if name=="qdp_inited":u.mem_write(D+sym,b"\1")
  u.mem_write(D+0x2b9b0,p64(0xface))
  u.reg_write(UC_ARM64_REG_TPIDR_EL0,H+0x5000)
  u.mem_write(H+0x5028,p64(0xfeed1234))
  self.pid=77;self.scope=1;self.events=[];self.files={};self.spent=False
  self.u.mem_write(D+0x2c090,p32(0)+p32(1)+p64(0xface))
  self.now=1000;self.msec_per_qmi=1;self.bind_rc=0;self.force_scope=None;self.timeouts=[]
  self.deadline=False;self.firmware=True;self.fsync=True;self.apn3="ims";self.failread=False;self.create_error=0
  self.profiles={1:(b"",0),2:(b"internet",0)};self.calls=[];self.ret=None
  self.pco_values={};self.race=False;self.post_rejection_scan_fails=False
  self.reject_seen=False;self.readback_fails=False;self.created=False
  self.modify_reject=False;self.modify_timeout=False
  self.uid=5
  self.callbacks={0x25c50:self.qmi,0x25bb0:self.prop}
  dyn=f.get_section_by_name(".dynsym")
  for i,r in enumerate(f.get_section_by_name(".rela.plt").iter_relocations()):
   a=0x25910+16*i
   s=dyn.get_symbol(r["r_info_sym"]).name
   # Only libc/diagnostic shims. The actual original QDP builder runs.
   if s in ("memset","memcpy","__strlcpy_chk","strlcpy","strnlen","strlen","strcmp","strtol","__strlen_chk","__memcpy_chk",
            "snprintf","__snprintf_chk","msg_sprintf","strtoul","__android_log_print","ds_log_multicast","qdp_format_log_msg","ds_format_log_msg"):
    self.callbacks.setdefault(a,lambda v,s=s:self.libc(v,s))
  u.hook_add(UC_HOOK_CODE,self.code)
  u.hook_add(UC_HOOK_INTR,self.interrupt)
 def readstr(self,a):
  if not a:return b""
  return bytes(self.u.mem_read(a,256)).split(b"\0",1)[0]
 def args(self):return [self.u.reg_read(r) for r in REG]
 def rv(self,v):self.u.reg_write(REG[0],v&U64)
 def libc(self,a,s):
  u=self.u
  if s=="memset":u.mem_write(a[0],bytes([a[1]&255])*a[2]);return a[0]
  if s in ("memcpy","__memcpy_chk"):u.mem_write(a[0],bytes(u.mem_read(a[1],a[2])));return a[0]
  if s in ("__strlcpy_chk","strlcpy"):
   v=self.readstr(a[1])
   if a[2]:u.mem_write(a[0],v[:a[2]-1]+b"\0")
   return len(v)
  if s in ("strlen","__strlen_chk","strnlen"):return len(self.readstr(a[0]))
  if s=="strcmp":return (self.readstr(a[0])>self.readstr(a[1]))-(self.readstr(a[0])<self.readstr(a[1]))
  if s in ("strtol","strtoul"):
   try:return int(self.readstr(a[0]))
   except ValueError:return 0
  return 0
 def prop(self,a):
  key=self.readstr(a[0])
  v=b"LOADED,ABSENT" if key==b"gsm.sim.state" else b"MPSS-1.87716.2.103688.2-V053" if self.firmware else b"" if self.firmware is None else b"MPSS-V052"
  self.u.mem_write(a[1],v+b"\0");return len(v)
 def interrupt(self,u,n,_):
  a,b,c,d=self.args()[:4]; nr=u.reg_read(UC_ARM64_REG_X8)
  if nr==113:
   u.mem_write(b,p64(self.now//1000)+p64((self.now%1000)*1000000))
   return self.rv(0)
  if nr==98:
   assert b==129 and c==1  # uncontended wake
   return self.rv(0)
  if nr==56:
   path=self.readstr(b)
   if path.endswith(b".claim"):
    if self.spent:return self.rv(-17)
    assert c&128
    self.spent=True
    if self.race:self.profiles[9]=(b"ims",1)
   self.uid+=1;self.files[self.uid]=path;return self.rv(self.uid)
  if nr==35:
   assert self.readstr(b)==b"land-v053-ims-create.claim"
   assert self.spent
   self.spent=False
   return self.rv(0)
  if nr==57:return self.rv(0)
  if nr==82:return self.rv(0 if self.fsync else -5)
  raise AssertionError(("unknown syscall",nr,n))
 def qmi(self,a):
  h,m,req,reqn,resp,respn,timeout=a[:7]
  assert h==0xface and 0<timeout<=10000
  self.timeouts.append(timeout)
  self.now+=self.msec_per_qmi
  self.calls.append(m)
  u=self.u
  if m==0xaf:
   assert reqn==4 and respn==8 and timeout==10000
   sub=struct.unpack("<I",u.mem_read(req,4))[0]
   if self.bind_rc:return self.bind_rc
   self.scope=sub if self.force_scope is None else self.force_scope
   return 0
  if m==0xb0:
   assert reqn==0 and respn==16
   u.mem_write(resp+8,b"\1");u.mem_write(resp+12,p32(self.scope));return 0
  if m==0x2a:
   assert (reqn,respn)==(184,14300)
   assert u.mem_read(req,5)==b"\1\0\0\0\0"
   if self.reject_seen and self.post_rejection_scan_fails:return -2
   u.mem_write(resp+8,p32(len(self.profiles)))
   for i,e in enumerate(self.profiles):
    u.mem_write(resp+12+56*i,p32(0)+bytes([e]))
   return 0
  if m==0x2b:
   assert (reqn,respn)==(8,3136)
   idx=u.mem_read(req+4,1)[0]
   if self.failread or (self.created and self.readback_fails and idx==7):
    u.mem_write(resp,p32(1)+p32(81));return 0
   apn,klass=self.profiles[idx]
   u.mem_write(resp+0x54,b"\1"+apn+b"\0")
   u.mem_write(resp+0x3e0,bytes([1,klass]))
   flag=self.pco_values.get(idx,1)
   if flag is not None:u.mem_write(resp+0x2a0,bytes([1,flag]))
   u.mem_write(resp+0x3c,b"\1");u.mem_write(resp+0x40,p32(3))
   u.mem_write(resp+0x3d8,b"\1\0");return 0
  if m==0x28:
   assert (reqn,respn)==(3120,16)
   idx=u.mem_read(req+4,1)[0]
   assert idx in self.profiles and self.profiles[idx]==(b"ims",1)
   expected=bytearray(3120)
   expected[4]=idx;expected[0x2a0:0x2a2]=b"\1\1"
   assert u.mem_read(req,reqn)==expected
   if self.modify_reject:
    u.mem_write(resp,p32(1)+p32(30));return 0
   self.pco_values[idx]=1
   return -2 if self.modify_timeout else 0
  if m==0x27:
   assert (reqn,respn)==(3120,24) and self.spent
   assert u.mem_read(req+0x3dc,2)==b"\1\1"
   assert u.mem_read(req+0x50,5)==b"\1ims\0"
   assert u.mem_read(req+0x7fc,2)==b"\1\1"
   assert u.mem_read(req+0x29c,2)==b"\1\1"
   assert all(u.mem_read(req+i,1)==b"\0" for i in (0x412,0x418,0xc18))
   if self.create_error:
    self.reject_seen=True
    u.mem_write(resp,p32(1)+p32(self.create_error))
    u.mem_write(resp+0x10,b"\1");u.mem_write(resp+0x14,p32(1005))
    return 0
   self.profiles[7]=(self.apn3.encode(),1);self.created=True
   if self.deadline:return -2
   u.mem_write(resp+0xc,b"\7");return 0
  raise AssertionError(("unexpected QMI",m))
 def code(self,u,pc,n,_):
  a=pc-D
  if pc==SENTINEL or a in (0x2059c,0x20868):
   self.ret=u.reg_read(UC_ARM64_REG_X24) if a==0x20868 else 0
   u.emu_stop()
  elif a==0x25bd0:
   u.reg_write(UC_ARM64_REG_PC,D+0x24b7c) # pinned BIND PLT -> native function
  elif a in self.callbacks:
   self.rv(self.callbacks[a](self.args()))
   u.reg_write(UC_ARM64_REG_PC,u.reg_read(UC_ARM64_REG_X30))
  elif a in (0x25970,):raise AssertionError("stack guard")
 def run(self,apn=b"ims",cls=1,selector=0x4c41):
  u=self.u
  u.reg_write(UC_ARM64_REG_SP,S+0x30000);u.reg_write(UC_ARM64_REG_X30,SENTINEL)
  u.reg_write(UC_ARM64_REG_X29,S+0x30000+1072)
  u.reg_write(UC_ARM64_REG_X27,H);u.reg_write(UC_ARM64_REG_X26,selector)
  u.mem_write(S+0x30000+28,p32(cls))
  for i,v in [(2,apn),(5,b"0"),(6,b"IPV4V6"),(7,b"IPV4V6")]:
   a=H+0x100+i*0x100;u.mem_write(a,v+b"\0")
   u.mem_write(H+8*i,p64(a));u.mem_write(S+0x30000+1072-176+i*16,p64(a)+p32(len(v)))
  self.ret=None
  try:u.emu_start(D+0x20598,SENTINEL+4,count=400000)
  except Exception as e:raise AssertionError((hex(u.reg_read(UC_ARM64_REG_PC)),hex(u.reg_read(UC_ARM64_REG_X30)-D),list(map(hex,self.callbacks)),self.calls)) from e
  if self.ret is None:raise AssertionError(f"unhandled PC {u.reg_read(UC_ARM64_REG_PC)-D:#x} calls={self.calls}")
  return self.ret

 def bind(self,sub):
  self.u.reg_write(UC_ARM64_REG_SP,S+0x30000)
  self.u.reg_write(UC_ARM64_REG_X30,SENTINEL)
  self.u.reg_write(UC_ARM64_REG_X0,sub)
  try:self.u.emu_start(D+0x2341c,SENTINEL+4,count=400000)
  except Exception as e:raise AssertionError((hex(self.u.reg_read(UC_ARM64_REG_PC)),hex(self.u.reg_read(UC_ARM64_REG_X30)-D),self.calls)) from e
  return self.u.reg_read(UC_ARM64_REG_X0)&0xffffffff

class Test(unittest.TestCase):
 def test_bind_secondary_repairs_before_android_and_leaves_valid_profile(self):
  v=VM();v.firmware=None
  v.profiles[3]=(b"ims",1);v.pco_values[3]=0
  self.assertEqual(v.bind(2),1)
  self.assertEqual(v.pco_values[3],1)
  self.assertEqual(v.scope,2)
  self.assertEqual(v.calls.count(0x28),1)
  self.assertNotIn(0x27,v.calls)
  self.assertNotIn(0xb0,v.calls)
  self.assertTrue(all(x<=200 for x in v.timeouts[1:]))
  v.firmware=True
  self.assertEqual(v.run(),2)
  self.assertEqual(v.calls.count(0x28),1)
 def test_early_absent_or_ambiguous_never_creates(self):
  for duplicate in (False,True):
   v=VM()
   if duplicate:
    v.profiles.update({3:(b"ims",1),4:(b"ims",1)})
    v.pco_values[3]=v.pco_values[4]=0
   self.assertEqual(v.bind(1),1)
   self.assertNotIn(0x27,v.calls)
   self.assertNotIn(0x28,v.calls)
 def test_bind_failure_and_wrong_readback_are_fail_closed(self):
  v=VM();v.bind_rc=-2
  self.assertEqual(v.bind(2),0)
  self.assertEqual(v.calls,[0xaf])
  self.assertEqual(v.run(),3)
  v=VM();v.profiles[3]=(b"ims",1)
  self.assertEqual(v.bind(2),1)
  v.scope=1;v.pco_values[3]=0  # late path must not use a stale cached binding
  self.assertEqual(v.run(),3)
  self.assertEqual(v.pco_values[3],0)
 def test_early_budget_expires_without_changing_native_result(self):
  v=VM();v.msec_per_qmi=110
  self.assertEqual(v.bind(1),1)
  self.assertEqual(v.calls.count(0x2b),1)
  self.assertNotIn(0x28,v.calls)
 def test_secondary_create_still_only_through_android_request(self):
  v=VM()
  self.assertEqual(v.bind(2),1)
  self.assertNotIn(0x27,v.calls)
  self.assertEqual(v.run(),2)
  self.assertEqual(v.calls.count(0x27),1)
  self.assertEqual(v.calls.count(0xb0),1)
 def test_create_and_keep(self):
  v=VM();self.assertEqual(v.run(),2);self.assertEqual(v.calls.count(0x27),1)
  self.assertEqual(v.run(),2);self.assertEqual(v.calls.count(0x27),1);self.assertFalse(v.spent)
 def test_scope_and_non_ims(self):
  v=VM();self.assertEqual(v.run(b"internet",selector=8),0);self.assertFalse(v.calls)
  v.scope=0;self.assertEqual(v.run(),3);self.assertEqual(v.calls,[0xb0])
 def test_other_firmware(self):
  v=VM();v.firmware=False;self.assertEqual(v.run(),3);self.assertFalse(v.calls)
 def test_dupe_and_list_failure(self):
  v=VM();v.profiles[1]=(b"ims",0)
  self.assertEqual(v.run(),3);self.assertNotIn(0x27,v.calls)
  v=VM();v.profiles[1]=(b"other",1)
  self.assertEqual(v.run(),3);self.assertNotIn(0x27,v.calls)
  v=VM();v.failread=True;self.assertEqual(v.run(),3);self.assertNotIn(0x27,v.calls)
 def test_timeout_and_durable_guard(self):
  v=VM();v.deadline=True; self.assertEqual(v.run(),3)
  del v.profiles[7];self.assertEqual(v.run(),3);self.assertEqual(v.calls.count(0x27),1)
  v=VM();v.fsync=False;self.assertEqual(v.run(),3);self.assertNotIn(0x27,v.calls)
 def test_failure_real_and_readback_mismatch(self):
  v=VM();v.create_error=30;self.assertEqual(v.run(),3);self.assertFalse(v.spent)
  v.create_error=0;self.assertEqual(v.run(),2);self.assertEqual(v.calls.count(0x27),2)
  v=VM();v.apn3="wrong";self.assertEqual(v.run(),3);self.assertEqual(v.calls.count(0x27),1)
 def test_existing_off_modify_only_actual_index_then_no_write(self):
  v=VM();v.profiles[19]=(b"ims",1);v.pco_values[19]=0
  self.assertEqual(v.run(),2);self.assertEqual(v.pco_values[19],1)
  self.assertEqual(v.calls.count(0x28),1);self.assertNotIn(0x27,v.calls);self.assertFalse(v.spent)
  self.assertEqual(v.run(),2);self.assertEqual(v.calls.count(0x28),1)
 def test_implicit_off_and_lost_modify_reply(self):
  v=VM();v.profiles[19]=(b"ims",1);v.pco_values[19]=None;v.modify_timeout=True
  self.assertEqual(v.run(),2);self.assertEqual(v.calls.count(0x28),1)
 def test_modify_rejected_and_ambiguous_value(self):
  v=VM();v.profiles[19]=(b"ims",1);v.pco_values[19]=0;v.modify_reject=True
  self.assertEqual(v.run(),3);self.assertEqual(v.pco_values[19],0)
  v.pco_values[19]=2
  self.assertEqual(v.run(),3);self.assertEqual(v.calls.count(0x28),1)
 def test_fresh_scan_with_claim_no_duplicate(self):
  v=VM();v.race=True
  self.assertEqual(v.run(),3);self.assertNotIn(0x27,v.calls);self.assertFalse(v.spent)
  self.assertEqual(v.run(),2);self.assertNotIn(0x27,v.calls)
 def test_uncertain_inventory_keeps_claim(self):
  v=VM();v.create_error=30;v.post_rejection_scan_fails=True
  self.assertEqual(v.run(),3);self.assertTrue(v.spent)
  v.post_rejection_scan_fails=False;self.assertEqual(v.run(),3)
  self.assertEqual(v.calls.count(0x27),1)
 def test_positive_create_unreadable_retains_then_reuses(self):
  v=VM();v.readback_fails=True;self.assertEqual(v.run(),3)
  self.assertTrue(v.spent);v.readback_fails=False
  self.assertEqual(v.run(),2);self.assertEqual(v.calls.count(0x27),1)
if __name__=="__main__":unittest.main()
