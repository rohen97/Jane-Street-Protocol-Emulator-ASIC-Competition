// Time is in sixteenths of a 20 ns system tick. Changes never coincide with
// the rising edge at offset 8. Outputs are observed before AND after changes.
#include "Vpair.h"
#include <array>
#include <vector>
#include <fstream>
#include <iostream>
#include <stdexcept>
using namespace std;
using Code = vector<int>;
Code read_code() {
    int n; cin >> n;
    Code code(n);
    for (int &v: code) cin >> v;
    return code;
}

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

struct Score {
    bool prefix=true, quiet=true, word=true;
    int first=-1;
    void check(int t,int pin,int expected,bool command,bool second) {
        if(second && command && pin!=2) {quiet=false; if(first<0) first=t;}
        if(expected>=0 && pin!=expected) (second?word:prefix)=false;
    }
};
struct Edge {
    int t, pins, sample=-1;
    bool command=false;
};
struct Fixture {
    int word;
    Code a,b;
    unsigned fifo=0;
    void load() {
        cin >> word; a=read_code(); b=read_code();
        for(int i=0;i<16;++i) fifo=2*fifo+((word>>i)&1);
    }
};
ofstream table("cases.csv"), trace("pins.csv");
Vpair dut;
Code poll_code, helper_code;
void tick() {
    dut.clk=1; dut.eval(); dut.clk=0; dut.eval();
}
int driven(int enabled,int data) {return enabled ? data : 2;}
int trial(int id, const Fixture& f, int cut, int stop, int half, int offset,
           int gap, bool keep, int final_half=16) {
    vector<Edge> events{{0,1}};
    int t=9*16;
    auto frame=[&](int width,int last){
        for(int b=0;b<=last;++b) {
            int mos = b<8 ? ((0x25>>(7-b))&1)*4 : 0;
            events.push_back({t,mos,-1,b<8}); t+=16*width;
            events.push_back({t,mos|2,b<8?-1:((f.word>>(23-b))&1),b<8}); t+=16*width;
        }
    };
    frame(half,cut+7);
    events.push_back({t,stop});
    t+=7*16+offset;
    int release=t;
    events.push_back({t,stop|1}); t+=gap;
    int next=t;
    frame(final_half,23);
    events.push_back({t,1});
    int end=t+8*16;
    dut.ui2=dut.ui3=0; dut.pads=33; dut.rst_n=0; tick(); dut.rst_n=1;
    int n=max(f.a.size(),f.b.size());
    for(int j=0;j<n;++j) {
        int i=j+int(f.a.size())-n, k=j+int(f.b.size())-n;
        dut.ui2=i<0?0:f.a[i]; dut.ui3=k<0?0:f.b[k]; tick();
    }
    Machine sm{poll_code}, helper{helper_code};
    int pins=1, delayed=1, prior=1, oe=0, paired=0, clock=8;
    int last_state=-1;
    array<Score,5> score{};
    bool command=false;
    auto observe=[&](int time,int sample){
        array<int,5> values{
            driven(dut.oe2&8,(dut.d2>>3)&1), driven(dut.oe3&8,(dut.d3>>3)&1),
            driven(oe,sm.out),driven(paired,sm.out),driven(oe && !(pins&1),sm.out)};
        int state=pins;
        for(int i=0;i<5;++i){
            score[i].check(time,values[i],sample,command,time>=next);
            state=state*4+values[i];
        }
        if(keep && state!=last_state){
            trace<<id<<','<<time<<','<<pins;
            for(int v:values) trace<<','<<v;
            trace<<'\n'; last_state=state;
        }
    };
    for(size_t i=0;i<events.size();++i){
        auto e=events[i];
        if(e.sample>=0) observe(e.t,e.sample);
        pins=e.pins; command=e.command;
        dut.pads=pins | ((pins&1)<<5); dut.eval();
        observe(e.t,-1);
        int until=i+1<events.size()?events[i+1].t:end;
        while(clock<until) {
            int direction=sm.step(delayed,f.fifo);
            int inhibit=helper.step(delayed,0);
            if(direction>=0) oe=paired=direction;
            if(inhibit>=0) paired=inhibit;
            delayed=prior; prior=pins;
            tick(); observe(clock,-1);
            clock+=16;
        }
    }
    table<<id<<','<<cut<<','<<stop/2<<','<<half<<','<<offset<<','<<gap<<','<<f.word
         <<','<<release<<','<<next<<','<<t-16*final_half<<','<<end;
    for(auto s:score) table<<','<<s.prefix<<','<<s.quiet<<','<<s.word<<','<<s.first;
    table<<'\n';
    int mask=0;
    for(int i=0;i<5;++i)
        if(score[i].prefix && score[i].quiet && score[i].word) mask|=1<<i;
    return mask;
}
int main(int argc,char **argv){
    poll_code=read_code(); helper_code=read_code();
    Fixture f[4];
    for(auto &x:f)x.load();
    if(!cin) return 2;
    table<<"id,bit,stop,half,phase,gap,word,release,select,last,end";
    for(auto name:{"v2","v3","pio","dual","gate"})
        for(auto key:{"prefix","quiet","word","first"}) table<<','<<name<<'_'<<key;
    table<<'\n';
    trace<<"id,t,bus,v2,v3,pio,dual,gate\n";
    int id=0;
    if(argc==2 && string(argv[1])=="--query"){
        int w,b,stop,h,phase,g;
        while(cin>>w>>b>>stop>>h>>phase>>g){
            if(w<0||w>3||b<1||b>15||stop<0||stop>1||h<10||h>18||
               phase<1||phase>15||phase%2==0||g<2||g>416||g%2) return 3;
            cout<<trial(id++,f[w],b,stop*2,h,phase,g,false,h)<<endl;
        }
        return 0;
    }
    if(argc!=1) return 4;
    for(int gap:{1,2,3,4,8,26}) for(int stop:{0,2}) for(int b=1;b<=15;b++)
        trial(id++,f[0],b,stop,13+(b+7)%4,0,gap*16,true);
    // Cross every cut with every speed. Include sub-clock and fractional gaps.
    for(int g:{4,10,16,24,32,48,64,96,128,416})
        for(int stop:{0,2}) for(int h:{10,12,14,16,18}) for(int b=1;b<=15;b++)
            for(int phase=1;phase<16;phase+=2) for(auto &x:f){
                bool keep=(b==8 && h==14 && (phase==1 || phase==11));
                trial(id++,x,b,stop,h,phase,g,keep,h);
            }
    cout<<"Simulated "<<id<<" paired traces\n";
}
