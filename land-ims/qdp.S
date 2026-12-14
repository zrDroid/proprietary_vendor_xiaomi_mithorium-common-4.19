.text
.global qdp_gate
qdp_gate:
    str x8,[sp,#-16]!
    mov w8,#0x4c41
    eor w8,w8,w26
    cbz w8,1f
    ldr x8,[sp],#16
    ldrb w8,[sp,#52]
    b regular_cont
1:  ldr x8,[sp],#16
    sub sp,sp,#160
    stp x0,x1,[sp,#0]
    stp x2,x3,[sp,#16]
    stp x4,x5,[sp,#32]
    stp x6,x7,[sp,#48]
    stp x8,x9,[sp,#64]
    stp x10,x11,[sp,#80]
    stp x12,x13,[sp,#96]
    stp x14,x15,[sp,#112]
    stp x16,x17,[sp,#128]
    stp x18,x30,[sp,#144]
    adr x0,qdp_gate
    sub x0,x0,#0x2d,lsl #12
    sub x0,x0,#0x300
    sub x1,x29,#176
    mov x2,x27
    mov w3,w26
    ldr w4,[sp,#188]
    bl scoped
    b handled
handled:
    mov w24,w0
    ldp x18,x30,[sp,#144]
    add sp,sp,#160
    b regular_cleanup
.global new_builder
new_builder:
    stp x29,x30,[sp,#-16]!
    mov x29,sp
    bl orig_builder
builder_return:
    ldp x29,x30,[sp],#16
    ret
.global create_gate
create_gate:
    ldr x8,[x29,#8]
    adr x9,builder_return
    cmp x8,x9
    b.ne orig_create
    mov x3,x2
    mov x2,x1
    mov x1,x0
    adr x0,qdp_gate
    sub x0,x0,#0x2d,lsl #12
    sub x0,x0,#0x300
    b typed
