.text
.global admit
admit:
    // The verified DataProfileInfo_t has an inline libc++ string at +8.
    // Mask is the Android APN types bitmap, and only the single IMS bit qualifies.
    ldr w9,[x25,#0x9c]
    cmp w9,#0x40
    b.ne native_admit
    ldrb w9,[x25,#8]
    cmp w9,#6
    b.ne native_admit
    ldur w9,[x25,#9]
    movz w10,#0x2020
    movk w10,#0x0020,lsl #16
    orr w9,w9,w10
    movz w10,#0x6d69
    movk w10,#0x0073,lsl #16
    cmp w9,w10
    b.ne native_admit
    // Keep home and roaming IPv4v6, the scope exercised on V053.
    add x9,x25,#0x20
    ldrb w10,[x9]
    cmp w10,#12
    b.ne native_admit
    ldur w10,[x9,#1]
    movz w11,#0x5049
    movk w11,#0x3456,lsl #16
    cmp w10,w11
    b.ne native_admit
    ldurh w10,[x9,#5]
    mov w11,#0x3656
    cmp w10,w11
    b.ne native_admit
    add x9,x25,#0x38
    ldrb w10,[x9]
    cmp w10,#12
    b.ne native_admit
    ldur w10,[x9,#1]
    movz w11,#0x5049
    movk w11,#0x3456,lsl #16
    cmp w10,w11
    b.ne native_admit
    ldurh w10,[x9,#5]
    mov w11,#0x3656
    cmp w10,w11
    b.ne native_admit
    // Edit only the temporary BaseProfile params, never the incoming batch.
    mov w9,#2
    str w9,[sp,#0x260]
    mov w9,#1
    strb w9,[sp,#0x334]
    b admit_cont
native_admit:
    cbnz w8,1f
    b admit_skip
1:
    b admit_cont

.global selector_gate
selector_gate:
    ldr x11,[x29,#8]
    adrp x12,set_data_profile_return
    add x12,x12,:lo12:set_data_profile_return
    cmp x11,x12
    mov w1,#8
    b.ne selector_done
    mov w1,#8
    cmp w2,#1
    b.ne selector_done
    ldr w11,[x19,#0xc8]
    cmp w11,#0x40
    b.ne selector_done
    ldr x11,[x0,#16]
    cbz x11,selector_done
    ldrb w12,[x11]
    orr w12,w12,#0x20
    cmp w12,#105
    b.ne selector_done
    ldrb w12,[x11,#1]
    orr w12,w12,#0x20
    cmp w12,#109
    b.ne selector_done
    ldrb w12,[x11,#2]
    orr w12,w12,#0x20
    cmp w12,#115
    b.ne selector_done
    ldrb w12,[x11,#3]
    cbnz w12,selector_done
    mov w1,#0x4c41
selector_done:
    b selector_cont

.global base_gate
base_gate:
    cmp w0,#2
    b.eq success
    cmp w0,#3
    b.eq failure
    cmp w0,#1
    b base_cont
success:
    // QDP positively read back a valid profile; skip only the duplicate write.
    mov w20,#1
    b base_cleanup
failure:
    // Use the ordinary QDP-to-RIL error path, not a synthetic success.
    mov w0,wzr
    cmp w0,#1
    b base_cont
