#include "packed.hpp"
#include <iostream>
#include <stdexcept>
#include <vector>
namespace routed {
#include "logic.inc"

// Each bit is one independent case. Pad changes between clock edges
// get their own row so a sub-clock deselection cannot be lost.
struct Check {
  Row input{};
  U valid = 0, enable = 0, data = 0;
};
static int lane = 0, pos = 0, total = 0;
static std::vector<Check> rows;
void capture(bool edge, int rst, int ui, int pad, int oe, int data) {
  if (pos == int(rows.size()))
    rows.emplace_back();
  auto &item = rows[pos++];
  U mask = U(1) << lane;
  item.valid |= mask;
  if (oe & 8)
    item.enable |= mask;
  if (data & 8)
    item.data |= mask;
  Row &in = item.input;
  if (edge)
    in.edge |= mask;
  if (rst)
    in.reset_n |= mask;
  for (int k = 0; k < 8; k++) {
    if (ui & (1 << k))
      in.ui[k] |= mask;
    if (pad & (1 << k))
      in.pad[k] |= mask;
  }
}
void flush() {
  if (!lane)
    return;
  for (auto &word : q)
    word = 0;
  int row = 0;
  for (auto &item : rows) {
    U signals[24];
    step(item.input);
    outputs(item.input, signals);
    U diff = item.valid & ((signals[3] ^ item.enable) |
                           ((signals[11] ^ item.data) & item.enable));
    if (diff) {
      std::cerr << "pin mismatch at case " << total + __builtin_ctzll(diff)
                << " step " << row << std::endl;
      throw std::runtime_error("gate mismatch");
    }
    ++row;
  }
  total += lane;
  if (total % 8192 == 0)
    std::cout << "checked " << total << std::endl;
  rows.clear();
  lane = 0;
}
void finish() {
  pos = 0;
  if (++lane == 64)
    flush();
}
} // namespace routed
