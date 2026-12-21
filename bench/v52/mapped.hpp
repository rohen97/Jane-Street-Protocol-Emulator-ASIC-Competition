// Single stream adapter for the very same equations as the parallel check.
// The inputs change with clk low. Only this adapter, never the RTL, supplies
// outputs in the mapped replay.
#include "packed.hpp"
struct Mapped {
  int ena = 0, rst_n = 0, ui_in = 0, uio_in = 0, clk = 0;
  int uio_out = 0, uio_oe = 0, uo_out = 0;
  int previous = -1;
  void eval() {
    int key = (rst_n << 16) | (ui_in << 8) | uio_in;
    if (!clk && previous == key)
      return;
    previous = key;
    routed::Row row{};
    row.edge = clk;
    row.reset_n = rst_n;
    for (int b = 0; b < 8; b++) {
      row.ui[b] = (ui_in >> b) & 1;
      row.pad[b] = (uio_in >> b) & 1;
    }
    routed::step(row);
    routed::U values[24];
    routed::outputs(row, values);
    uio_oe = uio_out = uo_out = 0;
    for (int b = 0; b < 8; b++) {
      uio_oe |= (values[b] & 1) << b;
      uio_out |= (values[b + 8] & 1) << b;
      uo_out |= (values[b + 16] & 1) << b;
    }
  }
};
