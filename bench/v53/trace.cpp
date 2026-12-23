#include <iostream>
#include <vector>
#include <stdexcept>
using namespace std;
using Code=vector<int>;
#include "../v4/pio.hpp"
int main(){
    int n,x;
    cin>>n;
    Code code(n);
    for(auto &op:code) cin>>op;
    Machine m{code};
    int dir=0;
    while(cin>>x){
        int d=m.step(x,0x06aa);
        if(d>=0) dir=d;
        cout<<m.pc<<" "<<dir<<" "<<m.out<<"\n";
    }
}
