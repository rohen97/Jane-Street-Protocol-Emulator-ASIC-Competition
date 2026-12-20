#include "trial.hpp"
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
