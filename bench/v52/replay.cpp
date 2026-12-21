// Functional pin replay. One host start per stream, no internal signals.
#ifdef MAPPED
#include "mapped.hpp"
using Vtt_um_rohen_engine = Mapped;
#else
#include "Vtt_um_rohen_engine.h"
#endif
#include <algorithm>
#include <array>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <optional>
#include <stdexcept>
#include <vector>
using namespace std;
using Code = vector<int>;
#include "../v4/pio.hpp"

Vtt_um_rohen_engine chip;
Code poll, helper, responder, receiver, keyboard;
Code read_image() {
  int n;
  if (!(cin >> n))
    throw runtime_error("missing image");
  Code image(n);
  for (int &x : image)
    cin >> x;
  return image;
}
void require(bool ok, const char *reason) {
  if (!ok)
    throw runtime_error(reason);
}
void tick(int cmd = 0) {
  chip.ui_in = cmd;
  chip.clk = 0;
  chip.eval();
  chip.clk = 1;
  chip.eval();
  chip.clk = 0;
  chip.eval();
}
void load(const Code &host, int idle) {
  chip.ena = 1;
  chip.rst_n = 0;
  chip.uio_in = idle;
  tick();
  chip.rst_n = 1;
  for (int x : host)
    tick(x);
}
int read(int addr) {
  chip.ui_in = addr;
  chip.eval();
  return chip.uo_out;
}
void dump(const string &name) {
  tick(0x4b);
  tick(0x80);
  int flags = read(0xc5), cursor = read(0xc7);
  ofstream log(name + "-events.csv");
  log << "slot,tick,tag,payload,flags,cursor\n";
  for (int i = 0; i < (flags & 31); ++i) {
    int slot = ((flags & 16 ? cursor & 15 : 0) + i) % 16;
    tick(0x80 + slot);
    int t = read(0xc3) | (read(0xc4) << 8);
    int tag = read(0xc2);
    int data = read(0xc0) | (read(0xc1) << 8);
    log << slot << ',' << t << ',' << tag << ',' << data << ',' << flags << ','
        << cursor << '\n';
  }
}

// PS/2. The controller below has no knowledge of the receiver's branches.
void ps2() {
  ofstream log("ps2.csv");
  log << "byte,mutation,tag,payload\n";
  for (int x = 0; x < 256; ++x)
    for (int kind = 0; kind < 4; ++kind) {
      load(receiver, 3);
      int ones = 0, raw = 0;
      for (int i = 0; i < 11; ++i) {
        int bit = i == 0    ? kind == 1
                  : i == 10 ? kind != 3
                  : i == 9  ? ((1 ^ (ones & 1)) ^ (kind == 2))
                            : (x >> (i - 1)) & 1;
        if (i >= 1 && i <= 8)
          ones += bit;
        raw = 2 * raw + bit;
        // Vary both halves independently from 30 to 50 us at a 1 MHz core.
        for (int level : {1, 0}) {
          chip.uio_in = 2 * bit + level;
          int width = 30 + (x + i * 13 + level * 7) % 21;
          while (width--) {
            tick();
            require(!chip.uio_oe, "receiver drove a pin");
          }
        }
      }
      chip.uio_in = 3;
      for (int t = 0; t < 20; ++t)
        tick();
      require(!(chip.uo_out & 3), "PS/2 still busy");
      tick(0x80);
      int tag = read(0xc2), value = read(0xc0) | (read(0xc1) << 8);
      require(read(0xc5) == 1 && tag == (kind ? 0xee : 0x51),
              "PS/2 classification");
      if (!kind)
        require(value == raw, "PS/2 payload");
      log << x << ',' << kind << ',' << tag << ',' << value << '\n';
    }
  // Wire B's open-drain clock/data to A with ideal pull-ups.
  load(keyboard, 0x33);
  int last = 3, edges = 0, word = 0;
  for (int t = 0; t < 1000; ++t) {
    require(!(chip.uio_oe & chip.uio_out) && !(chip.uio_oe & 0xcf),
            "open drain");
    int wires = (~(chip.uio_oe >> 4)) & 3;
    if ((last & 1) && !(wires & 1)) {
      word = 2 * word + (wires >> 1);
      ++edges;
    }
    last = wires;
    chip.uio_in = wires * 17;
    tick();
  }
  require(edges == 11 && word == 0xe1 && !(chip.uo_out & 3) && !chip.uio_oe,
          "keyboard output");
  tick(0x80);
  require(read(0xc2) == 0x51 && read(0xc0) == word && read(0xc1) == 0,
          "PS/2 loopback");
  cout << "PASS PS/2 1024 independent frames plus two-engine 1C loopback\n";
}

struct Pio {
  Machine sm{poll}, watch{helper};
  int period, next, prior = 1, delayed = 1, oe = 0, paired = 0;
  explicit Pio(int ns) : period(ns), next(ns / 2) {}
  // Ideal non-starving FIFO. Each pull gets this request's answer, even
  // after a desynchronisation. No PC or output reset between requests.
  void edge(int bus, int fifo) {
    sm.pulls = 0;
    int direction = sm.step(delayed, fifo);
    int inhibit = watch.step(delayed, 0);
    if (direction >= 0)
      oe = paired = direction;
    if (inhibit >= 0)
      paired = inhibit;
    delayed = prior;
    prior = bus;
    next += period;
  }
};

using Pins = array<int, 5>;
struct Result {
  int quiet = 1, data = 1, bits = 0, missing = 0, first = -1;
  void sample(int pin, int expected) {
    data &= pin == expected;
    missing += pin == 2;
    bits = bits * 2 + (pin == 1);
  }
};

struct Bench {
  Pio slow{20}, fast{8};
  int now = 0, fifo = 0, start = 0, trigger = 0, trigger_start = -1;
  array<Result, 5> result{};
  Bench() { load(responder, 33); }
  Pins pins() const {
    return {chip.uio_oe & 8 ? (chip.uio_out >> 3) & 1 : 2,
            slow.oe ? slow.sm.out : 2, slow.paired ? slow.sm.out : 2,
            fast.oe ? fast.sm.out : 2, fast.paired ? fast.sm.out : 2};
  }
  void observe() {
    auto v = pins();
    for (int j = 0; j < 5; ++j)
      if (v[j] != 2)
        result[j].quiet = 0;
  }
  // Apply transitions at integer ns. At a tie the new input is seen by
  // the clock, but the controller samples the previous output first.
  void hold(int bus, int ns, bool command = false) {
    const int until = now + ns;
    chip.uio_in = bus | ((bus & 1) << 5);
    chip.eval();
    if (command)
      observe();
    while (min(slow.next, fast.next) < until) {
      int t = min(slow.next, fast.next);
      if (t == fast.next)
        fast.edge(bus, fifo);
      if (t == slow.next) {
        slow.edge(bus, fifo);
        tick();
        if (chip.uio_oe & chip.uio_out & 16) {
          if (!trigger)
            trigger_start = t - start;
          ++trigger;
        }
      }
      if (command)
        observe();
      else if (!(bus & 1)) {
        auto v = pins();
        for (int k = 0; k < 5; k++)
          if (v[k] != 2 && result[k].first < 0)
            result[k].first = t - start;
      }
    }
    now = until;
  }
  void send(int cmd, int count, int half, int expected) {
    fifo = 0;
    start = now;
    trigger = 0;
    trigger_start = -1;
    result = {};
    for (int i = 0; i < 16; ++i)
      fifo = 2 * fifo + ((expected >> i) & 1);
    if (count == 0) {
      hold(0, half, true);
      return;
    }
    for (int i = 0; i < count; ++i) {
      int x = i < 8 ? 4 * ((cmd >> (7 - i)) & 1) : 0;
      hold(x, half, i < 8);
      if (i >= 8) {
        auto v = pins();
        for (int k = 0; k < 5; k++)
          result[k].sample(v[k], (expected >> (23 - i)) & 1);
      }
      hold(x | 2, half, i < 8);
    }
    if (count < 24)
      hold(0, 140, count < 8);
  }
};

int main(int argc, char **argv) {
  poll = read_image();
  helper = read_image();
  responder = read_image();
  receiver = read_image();
  keyboard = read_image();
  ps2();
  if (argc == 2 && string(argv[1]) == "--ps2-only")
    return 0;
  for (string mode : {"mixed", "fixed", "boundary"}) {
    int n;
    if (!(cin >> n))
      throw runtime_error("missing schedule");
    ofstream out(mode + ".csv");
    out << "id,kind,cmd,bits,half,gap,offset,start,trigger,trigger_ns,busy";
    for (auto label : {"asic", "poll50", "pair50", "poll125", "pair125"})
      for (auto key : {"quiet", "data", "value", "missing", "first"})
        out << ',' << label << '_' << key;
    out << '\n';
    optional<Bench> stream;
    for (int id = 1; id <= n; id++) {
      int cmd, count, half, gap, offset;
      string kind;
      if (!(cin >> kind >> cmd >> count >> half >> gap >> offset))
        throw runtime_error("short schedule");
      int word = cmd == 37 ? 0x5560 : cmd == 165 ? 0x5561 : 0xffff;
      if (id == 1 || mode == "boundary")
        stream.emplace();
      auto &b = *stream;
      if (mode == "boundary") {
        b.hold(1, 200 + offset);
        b.send(37, count, half, 0x5560);
        auto first = b.result;
        b.hold(1, gap);
        b.send(cmd, 24, half, word);
        for (int j = 0; j < 5; j++) {
          b.result[j].data &= first[j].data;
          b.result[j].quiet &= first[j].quiet;
        }
      } else {
        b.hold(1, gap);
        b.send(cmd, count, half, word);
      }
      out << id << ',' << kind << ',' << cmd << ',' << count << ',' << half
          << ',' << gap << ',' << offset << ',' << b.start << ',' << b.trigger
          << ',' << b.trigger_start << ',' << (chip.uo_out & 3);
      for (auto s : b.result)
        out << ',' << s.quiet << ',' << s.data << ',' << s.bits << ','
            << s.missing << ',' << s.first;
      out << '\n';
    }
    if (mode != "boundary")
      dump(mode);
    cout << "replayed " << mode << " " << n << endl;
  }
}
