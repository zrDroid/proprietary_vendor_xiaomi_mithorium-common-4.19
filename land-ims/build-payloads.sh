#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
: "${ZIG:=zig}"
"$ZIG" cc -target aarch64-linux-gnu -O2 -ffreestanding -fno-stack-protector -fno-unwind-tables -fno-asynchronous-unwind-tables -fno-builtin -ffixed-x18 -nostdlib -static -Wl,--build-id=none,--no-gc-sections,-e,qdp_gate,-T,qdp.ld qdp.S qdp.c -o qdp.elf
"$ZIG" cc -target aarch64-linux-gnu -nostdlib -static -Wl,--build-id=none,--no-gc-sections,-e,admit,-T,ril.ld ril.S -o ril.elf
