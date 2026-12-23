even: WAIT 1 1 4096
 CAPTURE 1
 BEQ bit0 1 nowOdd
nowEven: CAPTURE 2
 BEQ bit0 1 zero
 WAIT 1 0 4096
 JUMP even
odd: WAIT 1 1 4096
 CAPTURE 1
 BEQ bit0 1 nowEven
nowOdd: CAPTURE 2
 BEQ bit0 1 one
 WAIT 1 0 4096
 JUMP odd
zero: DRIVE 8 0 1
 JUMP done
one: DRIVE 8 8 1
done: WAIT 1 0 4096
 DRIVE 0 0 1
 JUMP even
