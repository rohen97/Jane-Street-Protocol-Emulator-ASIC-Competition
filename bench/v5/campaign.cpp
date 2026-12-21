// Use exactly the V4 pin monitor and PIO interpreter. The two DUT slots now
// contain V4 and V5. Both receive the same unmodified sensor program.
#include "../v4/trial.hpp"

int main(int argc, char **argv) {
    if (argc != 2 && !(argc == 3 && string(argv[2]) == "--live")) return 2;
    poll_code = read_code();
    helper_code = read_code();
    Fixture image[4];
    for (auto &x : image) {
        x.load();
        if (argc == 2) x.a = x.b;
    }
    if (!cin) return 3;
    table << "id,bit,stop,half,phase,gap,word,release,select,last,end";
    for (auto name : {"v4","v5","pio","dual","gate"})
        for (auto key : {"prefix","quiet","word","first"}) table << ',' << name << '_' << key;
    table << '\n';
    trace << "id,t,bus,v4,v5,pio,dual,gate\n";
    int id = 0;
    if (string(argv[1]) == "original") {
        for (int g : {1,2,3,4,8,26}) for (int stop : {0,2}) for (int b=1;b<=15;b++)
            trial(id++, image[0], b, stop, 13+(b+7)%4, 0, 16*g, true);
        for (int g : {4,10,16,24,32,48,64,96,128,416})
            for (int stop : {0,2}) for (int h : {10,12,14,16,18}) for (int b=1;b<=15;b++)
                for (int p=1;p<16;p+=2) for (auto &x : image) {
                    bool keep = b==8 && h==14 && (p==1 || p==11);
                    trial(id++, x, b, stop, h, p, g, keep, h);
                }
    } else if (string(argv[1]) == "stress") {
        // 125 ps units. Test ±125 ps around rising clock edges. All events
        // avoid the exact edge. Change speed at reselection (10 <-> 18).
        for (int g : {8,16,24,32,40,56,64,80,96,100,104,120,136,152,158,160,162,240,320,1280})
            for (int stop : {0,2}) for (int h : {10,12,14,16,18}) for (int b=1;b<=15;b++)
                for (int p : {1,19,41,79,81,119,141,159}) for (auto &x : image) {
                    bool keep = b==1 && h==18 && (p==79 || p==81) && x.word==0x5565;
                    trial(id++, x, b, stop, h, p, g, keep, 28-h, 160);
                }
    } else return 4;
#ifdef CHECK_ROUTED
    routed::flush();
#endif
    cout << "Simulated " << id << " paired " << argv[1] << " cases\n";
}
