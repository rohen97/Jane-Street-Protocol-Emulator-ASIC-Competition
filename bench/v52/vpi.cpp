// Binary functional model for running long Icarus pin suites locally.
// One DUT per vvp process. Do not use for timing or unknown-state analysis.
#include <vpi_user.h>
#include "packed.hpp"
namespace routed {
#include "logic.inc"
static PLI_INT32 run(PLI_BYTE8*) {
    static int last=0;
    vpiHandle call=vpi_handle(vpiSysTfCall,nullptr);
    s_vpi_value arg{};
    arg.format=vpiIntVal;
    vpiHandle args=vpi_iterate(vpiArgument,call);
    vpi_get_value(vpi_scan(args),&arg);
    vpi_free_object(args);
    int input=arg.value.integer,clk=(input>>18)&1;
    Row r{};
    r.edge=clk && !last;last=clk;
    r.reset_n=(input>>16)&1;
    r.ena=(input>>17)&1;
    for(int k=0;k<8;k++) {
        r.ui[k]=(input>>(8+k))&1;
        r.pad[k]=(input>>k)&1;
    }
    step(r);
    U pins[24];
    outputs(r,pins);
    arg.value.integer=0;
    for (int k=0;k<24;k++) arg.value.integer|=(pins[k]&1)<<k;
    vpi_put_value(call,&arg,nullptr,vpiNoDelay);
    return 0;
}
static void install(){
    s_vpi_systf_data tf{};
    tf.type=vpiSysFunc;
    tf.sysfunctype=vpiIntFunc;
    tf.tfname=const_cast<char*>("$mapped_pins");
    tf.calltf=run;
    vpi_register_systf(&tf);
}
}
extern "C" {
void (*vlog_startup_routines[])()={routed::install,nullptr};
}
