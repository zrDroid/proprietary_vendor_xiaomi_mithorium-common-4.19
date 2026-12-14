ENTRY(admit)
admit_cont = 0x1459c1c;
admit_skip = 0x1459e3c;
set_data_profile_return = 0x1459e0c;
selector_cont = 0x145e3cc;
base_cont = 0x145e3dc;
base_cleanup = 0x145e348;
SECTIONS {
 . = 0x1d50300;
 .payload : { *(.text*) }
 /DISCARD/ : { *(.eh_frame*) *(.comment*) *(.note*) *(.ARM*) }
}
