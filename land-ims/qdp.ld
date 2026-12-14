ENTRY(qdp_gate)
regular_cont = 0x2059c;
regular_cleanup = 0x20868;
orig_builder = 0x18bd4;
orig_create = 0x25a80;
SECTIONS {
 . = 0x2d300;
 .payload : { *(.text*) *(.rodata*) }
 /DISCARD/ : { *(.eh_frame*) *(.comment*) *(.note*) *(.ARM*) }
}
