// Shared, event-driven pin experiment. The rising edge is half a period in.
// Observe both clock edges that can change state and asynchronous bus changes.
#pragma once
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

#include "pio.hpp"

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
#ifdef CHECK_ROUTED
#include "../v52/packed.hpp"
static void audit(bool edge) {
    routed::capture(edge,dut.rst_n,dut.ui3,dut.pads,dut.oe3,dut.d3);
}
#else
static void audit(bool) {}
#endif
void tick() {
    dut.clk=1; dut.eval(); dut.clk=0; dut.eval(); audit(true);
}
int driven(int enabled,int data) {return enabled ? data : 2;}
int trial(int id, const Fixture& f, int cut, int stop, int half, int offset,
           int gap, bool keep, int final_half=16, int period=16) {
    vector<Edge> events{{0,1}};
    int t=9*period;
    auto frame=[&](int width,int last){
        for(int b=0;b<=last;++b) {
            int mos = b<8 ? ((0x25>>(7-b))&1)*4 : 0;
            events.push_back({t,mos,-1,b<8}); t+=period*width;
            events.push_back({t,mos|2,b<8?-1:((f.word>>(23-b))&1),b<8}); t+=period*width;
        }
    };
    frame(half,cut+7);
    events.push_back({t,stop});
    t+=7*period+offset;
    int release=t;
    events.push_back({t,stop|1}); t+=gap;
    int next=t;
    frame(final_half,23);
    events.push_back({t,1});
    int end=t+8*period;
    dut.ui2=dut.ui3=0; dut.pads=33; dut.rst_n=0; tick(); dut.rst_n=1;
    int n=max(f.a.size(),f.b.size());
    for(int j=0;j<n;++j) {
        int i=j+int(f.a.size())-n, k=j+int(f.b.size())-n;
        dut.ui2=i<0?0:f.a[i]; dut.ui3=k<0?0:f.b[k]; tick();
    }
    Machine sm{poll_code}, helper{helper_code};
    int pins=1, delayed=1, prior=1, oe=0, paired=0, clock=period/2;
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
        if (e.t % period == period/2) throw runtime_error("ambiguous clock edge");
        if(e.sample>=0) observe(e.t,e.sample);
        pins=e.pins; command=e.command;
        dut.pads=pins | ((pins&1)<<5); dut.eval(); audit(false);
        observe(e.t,-1);
        int until=i+1<events.size()?events[i+1].t:end;
        while(clock<until) {
            int direction=sm.step(delayed,f.fifo);
            int inhibit=helper.step(delayed,0);
            if(direction>=0) oe=paired=direction;
            if(inhibit>=0) paired=inhibit;
            delayed=prior; prior=pins;
            tick(); observe(clock,-1);
            clock+=period;
        }
    }
    table<<id<<','<<cut<<','<<stop/2<<','<<half<<','<<offset<<','<<gap<<','<<f.word
         <<','<<release<<','<<next<<','<<t-period*final_half<<','<<end;
    for(auto s:score) table<<','<<s.prefix<<','<<s.quiet<<','<<s.word<<','<<s.first;
    table<<'\n';
    int mask=0;
    for(int i=0;i<5;++i)
        if(score[i].prefix && score[i].quiet && score[i].word) mask|=1<<i;
#ifdef CHECK_ROUTED
    routed::finish();
#endif
    return mask;
}
