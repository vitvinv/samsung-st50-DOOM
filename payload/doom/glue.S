/* glue for the Doom payload: stack switch, setjmp/longjmp, resident hook entry that can consume the message */
    .set noreorder
    .set noat
    .text
/* u32 call_on_stack(void *fn, u32 arg, void *stack_top) */
    .globl call_on_stack
call_on_stack:
    move    $t0, $sp
    move    $sp, $a2
    addiu   $sp, $sp, -16
    sw      $t0, 12($sp)
    sw      $ra, 8($sp)
    move    $t9, $a0
    jalr    $t9
    move    $a0, $a1
    lw      $ra, 8($sp)
    lw      $t0, 12($sp)
    jr      $ra
    move    $sp, $t0

/* int setjmp(jmp_buf b): b[0..7]=s0-s7, b[8]=fp, b[9]=sp, b[10]=ra */
    .globl setjmp
setjmp:
    sw      $s0, 0($a0)
    sw      $s1, 4($a0)
    sw      $s2, 8($a0)
    sw      $s3, 12($a0)
    sw      $s4, 16($a0)
    sw      $s5, 20($a0)
    sw      $s6, 24($a0)
    sw      $s7, 28($a0)
    sw      $fp, 32($a0)
    sw      $sp, 36($a0)
    sw      $ra, 40($a0)
    jr      $ra
    move    $v0, $zero
    .globl longjmp
longjmp:
    lw      $s0, 0($a0)
    lw      $s1, 4($a0)
    lw      $s2, 8($a0)
    lw      $s3, 12($a0)
    lw      $s4, 16($a0)
    lw      $s5, 20($a0)
    lw      $s6, 24($a0)
    lw      $s7, 28($a0)
    lw      $fp, 32($a0)
    lw      $sp, 36($a0)
    lw      $ra, 40($a0)
    bnez    $a1, 1f
    move    $v0, $a1
    li      $v0, 1
1:  jr      $ra
    nop

/* Entered by `j` from the patched dispatcher entry 0x806459a0 (a0 = message). hook_c(msg) returns 0 = pass on to the old cave, nonzero = consumed. */
    .globl hook_entry
hook_entry:
    addiu   $sp, $sp, -32
    sw      $ra, 28($sp)
    sw      $a0, 24($sp)
    sw      $a1, 20($sp)
    sw      $a2, 16($sp)
    sw      $a3, 12($sp)
    jal     hook_c
    nop
    lw      $ra, 28($sp)
    lw      $a0, 24($sp)
    lw      $a1, 20($sp)
    lw      $a2, 16($sp)
    lw      $a3, 12($sp)
    bnez    $v0, 2f
    addiu   $sp, $sp, 32
    ori     $v0, $zero, 0xd820
    lui     $t9, 0x802e
    ori     $t9, $t9, 0x86e4
    jr      $t9
    nop
2:  jr      $ra
    move    $v0, $zero

/* Entered by `j` from the patched App_PowerOff 0x8000e070 (its second word, addiu $sp,-0x20, has run in the delay slot). Goes on with the original. */
    .globl off_entry
off_entry:
    addiu   $sp, $sp, -32
    sw      $ra, 28($sp)
    sw      $a0, 24($sp)
    move    $a1, $ra
    jal     on_off
    nop
    lw      $ra, 28($sp)
    lw      $a0, 24($sp)
    addiu   $sp, $sp, 32
    lui     $t9, 0x8000
    ori     $t9, $t9, 0xe078
    jr      $t9
    lui     $a1, 0xb002                 /* the replaced first word */
