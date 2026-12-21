#pragma once
// Small interpreter for the *assembled* poll.pio and helper.pio only.
// No divider, delays, sideset, autopull, or IRQ. Reject unknown encodings.
struct Machine {
    const Code& code;
    int pc=0, pulls=0, out=0;
    unsigned x=0,y=0,osr=0,isr=0;
    int step(unsigned pins, unsigned fifo) {
        int op=code.at(pc), next=(pc+1)%code.size(), direction=-1;
        if ((op >> 8)==0) {
            bool take=false;
            switch ((op>>5)&7) {
                case 2: take=x--!=0; break;
                case 3: take=y==0; break;
                case 4: take=y--!=0; break;
                case 6: take=pins&1; break;
                default: throw runtime_error("unsupported JMP");
            }
            if(take) next=op&31;
        } else switch(op) {
            case 0x2000: case 0x2080: case 0x2001: case 0x2081:
                if (((pins>>(op&1))&1)!=unsigned((op>>7)&1)) next=pc;
                break;
            case 0xe027: case 0xe02f: x=op&31; break;
            case 0xe080: case 0xe081: direction=op&1; break;
            case 0x80a0: if(pulls==2) next=pc; else {osr=fifo; ++pulls;} break;
            case 0x6001: out=osr&1; osr>>=1; break;
            case 0x6042: y=osr&3; osr>>=2; break;
            case 0xa0c7: isr=osr; break;
            case 0xa0e0: osr=pins; break;
            case 0xa0e6: osr=isr; break;
            default: throw runtime_error("unsupported PIO instruction");
        }
        pc=next;
        return direction;
    }
};
