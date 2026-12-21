#pragma once
#include <cstdint>
namespace routed {
using U = uint64_t;
struct Row {
  U edge, reset_n, ui[8], pad[8];
  U ena = ~0ULL;
};
void step(const Row &);
void outputs(const Row &, U *);
void capture(bool edge, int rst, int ui, int pad, int oe, int data);
void finish();
void flush();
} // namespace routed
