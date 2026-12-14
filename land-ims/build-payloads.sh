#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
: "${ZIG:=zig}"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
"$ZIG" cc -target aarch64-linux-gnu -c qdp.S -o "$tmp/qdp-asm.o"
"$ZIG" cc -target aarch64-linux-gnu -c -O2 -ffreestanding -fno-stack-protector -fno-unwind-tables -fno-asynchronous-unwind-tables -fno-builtin -ffixed-x18 -mno-outline-atomics qdp.c -o "$tmp/qdp-c.o"
"$ZIG" ld.lld --build-id=none --no-gc-sections -e qdp_gate -T qdp.ld "$tmp/qdp-asm.o" "$tmp/qdp-c.o" -o qdp.elf
"$ZIG" cc -target aarch64-linux-gnu -nostdlib -static -Wl,--build-id=none,--no-gc-sections,-e,admit,-T,ril.ld ril.S -o ril.elf
