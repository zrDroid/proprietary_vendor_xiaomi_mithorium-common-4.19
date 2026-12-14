#!/usr/bin/env python3
"""Check marked and native RIL edges; the batch continuation remains original."""
from pathlib import Path
from unittest import TestCase, main
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import *
import struct,sys,patch
A=0x1000000; S=0x4000000
R=patch.patch_ril(patch.pinned(sys.argv.pop(1),patch.RIL),
                 bytes.fromhex(patch.pinned(Path("ril.hex"),patch.RBIN).decode()))
_, PH=patch.headers(R)
class Gates(TestCase):
 def setUp(self):
  self.u=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
  for page in (0x1459000,0x145e000,0x1d50000):
   self.u.mem_map(A+page,4096)
   off=patch.va(PH,page)
   self.u.mem_write(A+page,bytes(R[off:off+4096]))
  self.u.mem_map(S,4096)
  self.u.reg_write(UC_ARM64_REG_SP,S+256)
  self.u.reg_write(UC_ARM64_REG_X25,S+0x800)
 def until(self,pc,end):
  self.u.emu_start(A+pc,A+end,count=100)
  self.assertEqual(self.u.reg_read(UC_ARM64_REG_PC),A+end)
 def test_admit_ims(self):
  u=self.u;p=S+0x800
  u.mem_write(p+0x9c,struct.pack("<I",64))
  u.mem_write(p+8,b"\x06ims\0")
  for off in (0x20,0x38):u.mem_write(p+off,b"\x0cIPV4V6\0")
  self.until(0x1459c18,0x1459c1c)
  self.assertEqual(u.mem_read(S+256+0x260,4),b"\2\0\0\0")
  self.assertEqual(u.mem_read(S+256+0x334,1),b"\1")
  self.assertEqual(u.mem_read(p+0x9c,4),b"\x40\0\0\0")
 def test_other_or_mixed_native(self):
  u=self.u;p=S+0x800
  u.mem_write(p+0x9c,struct.pack("<I",65))
  u.mem_write(p+8,b"\x06ims\0")
  self.until(0x1459c18,0x1459e3c)
  u.reg_write(UC_ARM64_REG_X8,1)
  self.until(0x1459c18,0x1459c1c)
  self.assertEqual(u.mem_read(S+256+0x260,4),bytes(4))
 def test_only_real_handler_caller(self):
  u=self.u
  u.reg_write(UC_ARM64_REG_X19,S+0x600)
  u.reg_write(UC_ARM64_REG_X29,S+0x700)
  u.reg_write(UC_ARM64_REG_X0,S+0x800)
  u.reg_write(UC_ARM64_REG_X2,1)
  u.mem_write(S+0x6c8,struct.pack("<I",64))
  u.mem_write(S+0x810,struct.pack("<Q",S+0x900))
  u.mem_write(S+0x900,b"ims\0")
  for caller,want in [(0x1459d00,8),(0x1459e0c,0x4c41)]:
   u.mem_write(S+0x708,struct.pack("<Q",A+caller))
   self.until(0x145e3c8,0x145e3cc)
   self.assertEqual(u.reg_read(UC_ARM64_REG_X1),want)
 def test_real_qdp_outcome(self):
  for tag in (0,1,2,3):
   self.u.reg_write(UC_ARM64_REG_X0,tag)
   self.until(0x145e3d8,0x145e348 if tag==2 else 0x145e3dc)
   if tag==2:self.assertEqual(self.u.reg_read(UC_ARM64_REG_X20),1)
   if tag==3:self.assertEqual(self.u.reg_read(UC_ARM64_REG_X0),0)
if __name__=="__main__":main()
