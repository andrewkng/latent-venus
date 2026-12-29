.section .text.lt
// FW 0210 non-RAW 4:2:2. Preserve HQ, unknown quality, and NZCV.
encoder:
    cbnz w0, encoder_other
    stp x9,x10,[sp,#-32]!
    stp x11,x30,[sp,#16]
    ldp w9,w10,[x28,#12]
    orr w9,w9,w10,lsl #16
    bl match
    ldp x11,x30,[sp,#16]
    ldp x9,x10,[sp],#32
    cbz w0, standard
    mov w0,#2
    str w0,[x28,#0x30]
    mov w0,wzr
    b encoder+(0x11ee86380 - {base})
standard:
    b encoder+(0x11ee86534 - {base})
encoder_other:
    b encoder+(0x11ee86374 - {base})

// Original MOV Standard case. Match the same packed width and height.
metadata:
    stp x9,x10,[sp,#-32]!
    stp x11,x30,[sp,#16]
    ldr w9,[x20,#0x2c]
    bl match
    ldp x11,x30,[sp,#16]
    ldp x9,x10,[sp],#32
    cbz w0, original
    mov w0,#0x7061
    movk w0,#0x7363,lsl #16
    str w0,[x21]
    ldr x21,=0x11f2ca0c8
    mov x23,#19
    ldr w0,[x19,#0x21c]
    b encoder+(0x11f03d89c - {base})
original:
    mov x0,x21
    b encoder+(0x11f03d87c - {base})
match:
    adr x10,encoder+{geometry}
1:  ldr w0,[x10],#8
    cbz w0,2f
    eor w11,w0,w9
    cbnz w11,1b
2:  ret

// Only 6K OG requires the previously tested 128 MiB output ring.
ring:
    stp x9,x30,[sp,#-16]!
    mrs x0,nzcv
    bl encoder+{selector}
    msr nzcv,x0
    sub w9,w9,#1
    mov w0,#0xfe00000
    cbnz w9,3f
    mov w0,#0x8000000
3:  ldp x9,x30,[sp],#16
    b encoder+(0x11f0ed828 - {base})

// P09 MOV playback demuxer: treat ProRes 422 LT ('apcs') identically to 'apcn'.
pb_stsd1:
    cbz w0, pb1_ok
    ldr w0, [x25]
    ldr w1, =0x73637061
    cmp w0, w1
    b.eq pb1_ok
    b encoder+(0x11f03f838 - {base})
pb1_ok:
    b encoder+(0x11f03f5a0 - {base})

pb_qual:
    cbz w0, pb2_ok
    ldr w0, [x19]
    ldr w2, =0x73637061
    cmp w0, w2
    b.eq pb2_ok
    b encoder+(0x11f04197c - {base})
pb2_ok:
    b encoder+(0x11f041970 - {base})

pb_stsd2:
    cbz w0, pb3_ok
    ldr w0, [x20]
    ldr w1, =0x73637061
    cmp w0, w1
    b.eq pb3_ok
    b encoder+(0x11f053894 - {base})
pb3_ok:
    b encoder+(0x11f053860 - {base})
.ltorg
.word metadata-encoder,ring-encoder,pb_stsd1-encoder,pb_qual-encoder,pb_stsd2-encoder

.section .text.format
// Only Panasonic menu 1036 receives this table. Copy native availability
// after the firmware's checks. Never advertise LT outside 59.94 Hz.
open:
    ldr x9,=0x116702eb4
    ldr w9,[x9]
    cbnz w9,show
    ldrb w9,[x2,#50]
    cmp w9,#4
    b.ne show
    adr x10,formats
    mov w9,#4
copy:
    ldp x3,x4,[x2],#16
    stp x3,x4,[x10],#16
    subs w9,w9,#1
    b.ne copy
    sub x2,x10,#64
    cmp w1,#9
    b.ne show
    stp x0,x30,[sp,#-16]!
    bl open+{selector}
    ldp x0,x30,[sp],#16
    cbz w9,show
    mov w1,#10
show:
    b open+(0x11c52a8b0 - {base})

// Preserve Panasonic's ProRes warning on entry from another format.
// Remember the requested row across the Yes/No dialog.
confirm:
    adr x1,choice
    strb w0,[x1]
    cmp w0,#10
    ccmp w0,#9,#4,ne
    b open+(0x11c5312e8 - {base})
yes:
    adr x1,choice
    ldrb w0,[x1]
    cmp w0,#10
    mov w1,#9
    csel w0,w0,w1,eq
apply:
    cmp w0,#10
    ccmp w0,#9,#4,ne
    b.ne native
    // Let Panasonic restore the saved quality first. If the user changed
    // groups, commit the new row with the same setter as Rec Quality.
    stp x0,x30,[sp,#-16]!
    mov w0,#9
    bl native
    bl open+{selector}
    ldp x1,x30,[sp],#16
    ldr x2,=0x116702eb4
    ldr w2,[x2]
    cbnz w2,done
    cmp w1,#10
    b.ne standard
    cbnz w9,done
    mov w0,#0x1d4
    b quality
standard:
    cbz w9,done
    mov w0,#0x1f1
quality:
    b open+(0x11c8b65b0 - {base})
done:
    ret
native:
    b open+(0x11c8b6470 - {base})

// The restore checks classify size code 10 as a restricted donor. Match
// only the five validated LT descriptors. Keep the remaining checks intact.
restore:
    ldr x9,=0x116702eb4
    ldr w9,[x9]
    cbnz w9,stock
    mov w9,w0
    str x30,[sp,#-16]!
    bl open+{by_qid}
    ldr x30,[sp],#16
    cbz w9,stock
    mov w0,#0
    ret
stock:
    b open+(0x11c9734e0 - {base})

// Called only on a frequency-matched format-9 quality node.
filter:
    cbnz w24,1f
    stp x19,x30,[sp,#-16]!
    bl open+{selector}
    mov w19,w9
    mov w9,w0
    bl open+{by_qid}
    cmp w19,#0
    cset w19,ne
    cmp w9,#0
    cset w9,ne
    cmp w19,w9
    ldp x19,x30,[sp],#16
    b.eq 1f
    b open+(0x11c44b8b0 - {base})
1:  strh w0,[x23]
    b open+(0x11c44ba10 - {base})

// The picker needs two distinct names. Outside it Panasonic resolves the
// saved native ProRes ID (1CF2), so derive its label from the active quality.
text:
    mov w1,#0x218a
    cmp w0,w1
    mov w1,#0x1cf2
    ccmp w0,w1,#4,ne
    b.ne normal
    stp x0,x30,[sp,#-16]!
    bl open+(0x11e763c20 - {base})
    ldrh w1,[x0,#8]
    ldp x0,x30,[sp],#16
    mov w2,#0x1036
    cmp w1,w2
    mov w2,#0x218a
    b.ne summary
    cmp w0,w2
    b.ne normal
    b label
summary:
    cmp w0,w2
    b.eq normal
    ldr x9,=0x116702eb4
    ldr w9,[x9]
    cbnz w9,normal
    str x30,[sp,#-16]!
    bl open+{selector}
    ldr x30,[sp],#16
    cbz w9,normal
label:
    adr x0,title
    ret
normal:
    stp x19,x20,[sp,#-32]!
    b open+(0x11e7eb204 - {base})
.ltorg
title: .byte {title}
.balign 8
choice: .word 0,0
formats:
    .space 64
    .word 0x4000a,0,0,0
    .word 0xffff,0,0,0
.word confirm-open,yes-open,apply-open,filter-open,text-open,restore-open,choice-open,formats+64-open

.section .text.display
base:
    cmp w3,#0x1b
    b.ne stock
    ldrh w8,[x4]
    mov w9,#0xffff
    cmp w8,w9
    b.ne stock
    ldrh w8,[x5]
    adr x9,records
1:  ldrh w10,[x9]
    cbz w10,stock
    cmp w10,w8
    b.eq list
    add x9,x9,#10
    b 1b
stock:
    b base + (0x11E7D3DD0 - {base})
list:
    adr x8,records
    sub x5,x9,x8
    mov w10,#10
    udiv w5,w5,w10
    adr x8,icons
    ldr x3,[x8,w5,uxtw #3]
    ldrb w6,[sp]
    // 11E76D054 centers an 84-pixel vector in the 64-pixel icon cell.
    ldrh w0,[x0,#8]
    sub w0,w0,#10
    ldrsh w8,[x1,#2]
    ldrsh w9,[x1,#6]
    add w1,w8,w9,asr #1
    sub w1,w1,#24
    mov w2,#0
    mov x5,#0
    ldr x4,palette
    and w7,w7,#255
    cmp w7,#0xf1
    b.eq 2f
    add x4,x4,#8
    cmp w7,#0xf3
    b.ne 3f
    add x4,x4,#16
    b 2f
3:  cmp w7,#0xf2
    b.eq 4f
    sub w7,w7,#2
    cmp w7,#1
    b.hi 2f
    add x4,x4,#8
    b 2f
4:  add x4,x4,#24
2:  ldr x4,[x4]
    str x30,[sp,#-16]!
    bl base + (0x11E803A40 - {base})
    ldr x30,[sp],#16
    b base + (0x11E79FA20 - {base})
.balign 8
palette: .quad 0x11e9dd9f0

.org 0xd8
detail:
    // Before the header path reuses w21 and [sp+0x78]. The displaced
    // load and following compare overwrite w1 and NZCV on both paths.
    cmp w21,#0x1b
    b.ne resume
    mov w1,#0xffff
    cmp w27,w1
    ccmp w25,w1,#0,eq
    ccmp w26,w1,#0,eq
    b.ne resume
    ldr w0,[sp,#0x78]
    adr x9,records
5:  ldrh w1,[x9]
    cbz w1,resume
    cmp w1,w0
    b.eq draw
    add x9,x9,#10
    b 5b
draw:
    stp x19,x20,[sp,#-48]!
    stp x21,x22,[sp,#16]
    stp x24,x30,[sp,#32]
    add x19,x9,#4
    add x20,x9,#10
    mov w0,#0x24c5
    mov w1,#5
    bl base + (0x11E7B99D0 - {base})
    and w21,w0,#0xffff
6:  mov w0,w23
    mov w1,w24
    mov w2,#0x48d2
    mov w3,#5
    mov w4,#0xec
    ldrh w5,[x19],#2
    adr x22,records
    add x5,x22,x5
    mov w6,#0
    bl base + (0x11E805B50 - {base})
    add w24,w24,w21
    cmp x19,x20
    b.ne 6b
    ldp x24,x30,[sp,#32]
    ldp x21,x22,[sp,#16]
    ldp x19,x20,[sp],#48
resume:
    ldr w1,[sp,#0xa8]
    b base + ({detail} - {base})
.balign 8
records:

.section .text.live
hud:
    mov w9,w22
    bl hud+{by_qid}
    cbnz w9,og
    tbnz w0,#6,expanded
    b hud + (0x11E8ACB58 - {base})
expanded:
    b hud + (0x11E8ACB20 - {base})
og:
    mov w27,w9
    tbnz w0,#6,fields
    bl hud + (0x11E8A38C0 - {base})
    tst w0,#0xff
    b.ne fields
    b hud + (0x11E8ACA8C - {base})
fields:
    // Carry the LT index in the split resolution slot. The painter
    // consumes it before Panasonic can treat it as an icon ID.
    mov w8,#0x4357
    fmov s8,w8
    mov w26,#0x33e4
    mov w25,#0x33f4
    mov w20,#0
    mov w23,#0
    mov w24,#8
    b hud + (0x11E8ACCB0 - {base})
draw:
    cbz w20,empty
    b hud + (0x11E8ACE88 - {base})
empty:
    mov w8,#0x4357
    cmp w25,w8
    b.ne hidden
    b hud + (0x11E8ACEDC - {base})
hidden:
    b hud + (0x11E8ACE30 - {base})
suffix:
    // The stock 422 slots are narrower than LT C4K and LT UHD.
    // Measure the actual label in the active font before placing the rate.
    sub w8,w24,#1
    cmp w8,#5
    mov w9,#0x4357
    ccmp w25,w9,#0,lo
    b.ne native_suffix
    mov w9,#20
    adr x5,labels
    umaddl x24,w8,w9,x5
    mov x0,x24
    mov w1,#9
    bl hud + (0x11E8050E0 - {base})
    cbz w0,advance
    add w20,w0,#16
    mov x5,x24
    ldrh w0,[sp,#0x80]
    ldrh w1,[sp,#0x82]
    add w20,w20,w0
    add w0,w0,#4
    sub w1,w1,#32
    mov w2,#0x48d2
    mov w3,#9
    mov w4,#0xec
    mov w6,w21
    bl hud + (0x11E805B50 - {base})
    strh w20,[sp,#0x80]
    b hud + (0x11E8ACF58 - {base})
advance:
    b hud + (0x11E8ACF14 - {base})
native_suffix:
    cbz w24,advance
    b hud + (0x11E8AD03C - {base})
labels: .byte {labels}
.balign 8,0
.word draw-hud,suffix-hud

.section .text.preview
// Arrive from the two custom ISP paths with height in w0 and profile in w9.
width:
    str w0,[x1,#4]
    cmp w9,#2
    mov w0,#1296
    mov w10,#1440
    csel w0,w0,w10,eq
    msr nzcv,x12
    ldr x30,[sp,#32]
    ldp x11,x12,[sp,#16]
    ldp x9,x10,[sp],#48
    b width+(0x11ca8e060 - {base})

ratio:
    stp x19,x30,[sp,#-16]!
    mov x19,x0
    bl width+(0x11cc85d30 - {base})
    ldp w9,w10,[x19]
    cmp w9,#3
    ccmp w10,#2,#0,eq
    b.ne width_done
    bl width+{selector}
    cmp w9,#2
    b.ne aspect43
    mov w9,#6
    mov w10,#5
    b store
aspect43:
    cmp w9,#3
    b.ne width_done
    mov w9,#4
    mov w10,#3
store:
    stp w9,w10,[x19]
width_done:
    ldp x19,x30,[sp],#16
    ret

.balign 8, 0
crop:
    stp x9,x10,[sp,#-32]!
    mrs x10,nzcv
    stp x10,x30,[sp,#16]
    ldr x9,=0x11e3d7a38
    cmp x2,x9
    b.ne crop_done
    ldr x9,[x2]
    ldr x10,=0x00000f8000001740
    cmp x9,x10
    b.ne crop_done
    bl width+{selector}
    cmp w9,#2
    b.ne check43
    mov w0,#4768
    b crop_done
check43:
    cmp w9,#3
    b.ne crop_done
    mov w0,#5280
crop_done:
    ldp x10,x30,[sp,#16]
    msr nzcv,x10
    ldp x9,x10,[sp],#32
    str w0,[x20]
    b width+(0x11cbea988 - {base})
.ltorg

.balign 8, 0
// x0 display, x1 packed aspect, x2 rectangle. Tail-call the stock calculator.
plain:
    mov w9,#3
    movk x9,#2,lsl #32
    cmp x1,x9
    b.ne fallback
    mov w10,#1
    mov w11,#1
    b monitor
fallback:
    b width+(0x11cc5fb10 - {base})
scaled:
    // All four callers supply layer+0xc. Verify its unscaled +0xb0 pair.
    ldp w9,w10,[x2,#0xa4]
    cmp w9,#3
    ccmp w10,#2,#0,eq
    b.ne scaled_fallback
    lsr x9,x1,#32
    cmp x9,#200
    b.ne scaled_fallback
    mov w9,#3
    udiv w10,w1,w9
    msub w11,w10,w9,w1
    cbnz w11,scaled_fallback
    sub w9,w10,#1
    cmp w9,#254
    b.hi scaled_fallback
    mov w11,#100
    b monitor
scaled_fallback:
    b width+(0x11cc5fb10 - {base})
monitor:
    ldr x9,=0x116a9ef80
    cmp x0,x9
    b.ne plain_native
    stp x9,x30,[sp,#-16]!
    bl width+{selector}
    cmp w9,#2
    b.eq plain_six
    cmp w9,#3
    b.ne plain_done
    lsl w10,w10,#2
    add w11,w11,w11,lsl #1
    b pack
plain_six:
    add w10,w10,w10,lsl #1
    lsl w10,w10,#1
    add w11,w11,w11,lsl #2
pack:
    orr x1,x10,x11,lsl #32
plain_done:
    ldp x9,x30,[sp],#16
plain_native:
    b width+(0x11cc5fb10 - {base})
.ltorg

.balign 8, 0
// Only the desqueeze-aware UI rectangle, excluding the 960x720 alternate path.
guide:
    cmp w0,#0x200
    b.ne guide_native
    cbz w26,guide_native
    cmp w23,#0xfe
    b.eq guide_native
    stp x9,x30,[sp,#-16]!
    bl width+{selector}
    b choose
guide_native:
    b width+(0x11e783870 - {base})
choose:
    cmp w9,#2
    b.eq guide_six
    cmp w9,#3
    mov w9,#0x100
    csel w0,w9,w0,eq
    ldp x9,x30,[sp],#16
    b width+(0x11e783870 - {base})
guide_six:
    mov w9,#6
    strh w9,[x1]
    mov w9,#5
    strh w9,[x2]
    ldp x9,x30,[sp],#16
    ret

.balign 8, 0
// DC-S9 0210. Called in place of the UI loop's settings flush.
// Match only the cached, unpatched donor size and aspect. Once corrected,
// normal passes take the original path without calling the time estimator.
refresh:
    ldr x10, =0x116524462
    ldrb w9, [x10, #2]
    cmp w9, #11
    ccmp w9, #8, #4, ne
    b.ne flush
    stp x19, x30, [sp, #-16]!
    mov x19, x10
    // Existing OG selector validates format, override, QID and descriptor.
    bl width+{selector}
    cbz w9, refresh_done
    // UHD uses a 4:3 donor. All other donors have the 16:9 cache pair.
    cmp w9, #5
    mov w10, #8
    mov w11, #11
    csel w10, w10, w11, eq
    ldrb w11, [x19, #2]
    cmp w11, w10
    b.ne refresh_done
    cmp w9, #5
    mov w10, #0x100
    mov w11, #0x300
    csel w10, w10, w11, eq
    ldrh w11, [x19, #4]
    cmp w11, w10
    b.ne refresh_done
    ldr x10, =0x121606810
    ldr x10, [x10]
    cbnz x10, refresh_done
    ldr x10, =0x12169305c
    ldr w10, [x10]
    cbnz w10, refresh_done
    ldr x10, =0x12161e290
    ldr x10, [x10]
    tst x10, #7
    b.ne refresh_done
    ldr x11, =0x110000000
    cmp x10, x11
    b.lo refresh_done
    ldr x11, =0x11fffffd8
    cmp x10, x11
    b.hi refresh_done
    ldp x11, x12, [x10, #24]
    add x10, x10, #16
    cmp x11, x10
    b.ne refresh_done
    cmp x12, x10
    b.ne refresh_done
    bl width+(0x11c972d90 - {base})
    cbnz w0, refresh_done
    // Same derived fields as 0x11c952a3c. No writes to saved settings.
    mov w0, wzr
    bl width+(0x11c96d630 - {base})
    bl width+(0x11c99c890 - {base})
    cmp w0, #0x200
    b.ne refresh_done
    strh w0, [x19, #4]
    .macro cache_byte getter, offset
    mov w0, wzr
    bl width+(0x11c96d630 - {base})
    bl width+(\getter - {base})
    strb w0, [x19, #\offset]
    .endm
    cache_byte 0x11c99c800, 2  // size
    cache_byte 0x11c99ca30, 0  // frame rate
    cache_byte 0x11c99cdc0, 6  // profile
    cache_byte 0x11c99ce50, 7  // last field
    bl width+(0x11cbb9780 - {base})
    bl width+(0x11c8c57b0 - {base})
refresh_done:
    ldp x19, x30, [sp], #16
flush:
    b width+(0x11c8c5650 - {base})
.ltorg

// Build-time entry offsets. The builder strips these before packing.
.balign 8, 0
.word ratio-width, crop-width, plain-width, scaled-width, guide-width, refresh-width

.section .text.gyro
// Gyro 1.7 frame_stub, first accepted vsync. Snapshot the profile in
// the unused word at +20 of this clip's 32-byte timing record.
capture:
    str w11,[x12,#16]
    str wzr,[x12,#20]
    ldr x9,=0x116527e42
    ldrb w10,[x9]
    cmp w10,#9
    b.ne out
    add x10,x9,#1,lsl #12
    ldrb w10,[x10,#0xb58]
    cbnz w10,out
    ldrh w10,[x9,#0xae8]
    adr x9,rows
    mov w11,#1
find:
    ldrh w13,[x9]
    cmp w13,w10
    b.eq match
    add x9,x9,#16
    add w11,w11,#1
    cmp w11,#6
    b.lo find
    b out
match:
    // Stock donors can have the same QID. Check the patched mode too.
    ldr w13,[x9,#4]
    movk x13,#1,lsl #32
    ldr w10,[x13,#40]
    ldrh w13,[x9,#2]
    cmp w13,w10
    b.ne out
    str w11,[x12,#20]
out:
    b capture+(0x11e5bf634 - {base})
.ltorg
.org 128
rows:
{rows}

.section .text.gyro_page
// choose_page has already measured fps and selected a variant. Only
// AUTO's 23.98p UHD guess (2) can become a full-height 23.98p page (4).
choose:
    mov w6,#0
    cmp w8,#2
    ccmp w9,#4,#0,eq
    b.ne stock
    ldr w12,[x11,#20]
    sub w12,w12,#1
    cmp w12,#5
    b.hs stock
    ldr x6,={rows}
    add x6,x6,x12,lsl #4
    mov w8,#4
    str wzr,[x19,#0x4c]
stock:
    ldr w9,[x19,#0x4c]
    b choose+(0x11e674fc0 - {base})

// After page copy, edit only the working copy. Invalidate its cache key
// so queued stock and LT clips always start with their own template.
finish:
    cbz x6,done
    mov w9,#-1
    str w9,[x19,#0x4c]
    add x10,x21,#0xa00
    ldp w12,w13,[x6,#8]
    stur w12,[x10,#2]
    stur w13,[x10,#21]
    ldrh w9,[x6]
    cmp w9,#0x1d4
    b.eq six
    cmp w9,#0x1d8
    b.ne done
    adr x9,four
    b crop
six:
    adr x9,wide
crop:
    // cropX grows from one to three digits. Move the suffix with its NUL.
    add x10,x21,#0xc40
    mov w11,#121
shift:
    ldrb w12,[x10,x11]
    add w13,w11,#2
    strb w12,[x10,x13]
    subs w11,w11,#1
    cmp w11,#68
    b.hs shift
    ldp w11,w12,[x9]
    stur w11,[x10,#67]
    stur w12,[x10,#93]
done:
    dmb ish
    b choose+(0x11e67501c - {base})
wide: .ascii "592,4768"
four: .ascii "336,5280"
.ltorg
.word finish-choose
