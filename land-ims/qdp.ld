ENTRY(qdp_gate)
regular_cont = 0x2059c;
regular_cleanup = 0x20868;
orig_builder = 0x18bd4;
orig_create = 0x25a80;
SECTIONS {
 . = 0x2d300;
 .payload : { *qdp-asm.o(.text)
   . = 0x2d420; *(.entry_bind)
   . = 0x2d440; *(.entry_init)
   . = 0x2d460; *(.entry_deinit)
   . = 0x2d480; *(.entry_sig)
   *(.text*) *(.rodata*) }
 /DISCARD/ : { *(.eh_frame*) *(.comment*) *(.note*) *(.ARM*) }
}

bind_cont = 0x23420;
init_cont = 0x21d18;
deinit_cont = 0x23744;
