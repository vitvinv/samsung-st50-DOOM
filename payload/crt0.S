/* Self-relocating entry. Image is linked at 0, loaded at a 64 KiB-aligned address `base` by the SD loader.
   Header (patched by build.py): +8 reloc_off, +12 reloc_cnt, +16 image_end (file bytes), +20 bss_end.
   The last word of the file, after the relocs, is a hash of everything before it: h = h * 33 + word. A cut or damaged file is not run.
   Reloc entry = (offset << 3) | type; 1=R_MIPS_32, 2=R_MIPS_26, 3=R_MIPS_HI16 (LO16 needs nothing because base is 64 KiB aligned). */
    .set noreorder
    .set noat
    .section .text.start,"ax"
    .globl _start
_start:
    b       _real
    nop
    .word   0, 0, 0, 0          /* header at +8 */
_real:
    addiu   $sp, $sp, -32
    sw      $ra, 28($sp)
    sw      $s0, 24($sp)
    bal     1f
    nop
1:  addiu   $s0, $ra, _start - 1b       /* s0 = base */
    lw      $t0, 8($s0)
    lw      $t1, 12($s0)
    addu    $t0, $s0, $t0
    sll     $t2, $t1, 2
    addu    $t3, $t0, $t2               /* t3 = end of the relocs = the hash */
    move    $t4, $s0
    move    $t5, $zero
0:  lw      $t6, 0($t4)
    addiu   $t4, $t4, 4
    sll     $t7, $t5, 5
    addu    $t5, $t5, $t7
    bne     $t4, $t3, 0b
    addu    $t5, $t5, $t6
    lw      $t6, 0($t3)
    bne     $t5, $t6, 11f
    addiu   $v0, $s0, _nothing - _start /* the caller keeps this as the DISP hook: no reload on every press */
    li      $t9, 1
    li      $t8, 2
2:  beqz    $t1, 9f
    nop
    lw      $t2, 0($t0)
    srl     $t3, $t2, 3
    addu    $t3, $s0, $t3
    andi    $t2, $t2, 7
    lw      $t4, 0($t3)
    beq     $t2, $t9, 3f                /* R_32 */
    nop
    beq     $t2, $t8, 4f                /* R_26 */
    nop
    srl     $t6, $s0, 16                /* HI16 */
    addu    $t6, $t4, $t6
    andi    $t6, $t6, 0xffff
    lui     $t7, 0xffff
    and     $t4, $t4, $t7
    b       5f
    or      $t4, $t4, $t6
3:  b       5f
    addu    $t4, $t4, $s0
4:  lui     $t5, 0x03ff
    ori     $t5, $t5, 0xffff
    and     $t6, $t4, $t5
    nor     $t7, $t5, $zero
    and     $t4, $t4, $t7
    srl     $t7, $s0, 2
    addu    $t6, $t6, $t7
    and     $t6, $t6, $t5
    or      $t4, $t4, $t6
5:  sw      $t4, 0($t3)
    addiu   $t0, $t0, 4
    b       2b
    addiu   $t1, $t1, -1
9:  lw      $t0, 16($s0)                /* zero bss */
    lw      $t1, 20($s0)
    addu    $t0, $s0, $t0
    addu    $t1, $s0, $t1
6:  sltu    $t2, $t0, $t1
    beqz    $t2, 7f
    nop
    sw      $zero, 0($t0)
    b       6b
    addiu   $t0, $t0, 4
7:  lw      $t1, 20($s0)                /* flush relocated image + bss */
    addu    $t1, $s0, $t1
    move    $t0, $s0
8:  cache   0x15, 0($t0)
    addiu   $t0, $t0, 16
    sltu    $t2, $t0, $t1
    bnez    $t2, 8b
    nop
    sync
    move    $t0, $s0
10: cache   0x10, 0($t0)
    addiu   $t0, $t0, 16
    sltu    $t2, $t0, $t1
    bnez    $t2, 10b
    nop
    sync
    move    $a0, $s0
    addiu   $a1, $sp, 32                /* a1 = sp at entry (loader frame; its saved malloc pointer lives at a1+0x5c) */
    lui     $t9, %hi(payload_main)
    addiu   $t9, $t9, %lo(payload_main)
    jalr    $t9
    nop
11: lw      $ra, 28($sp)
    lw      $s0, 24($sp)
    jr      $ra
    addiu   $sp, $sp, 32
_nothing:
    jr      $ra
    nop
