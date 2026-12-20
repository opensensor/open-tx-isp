#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Compare the direct handoff and first-call filters with a local T23 archive."""
import argparse
import hashlib
import itertools
import os
from pathlib import Path
import random
import struct
import subprocess
import tempfile

from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_MIPS, UC_HOOK_CODE, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN
from unicorn.mips_const import (UC_MIPS_REG_A0, UC_MIPS_REG_PC, UC_MIPS_REG_RA,
                              UC_MIPS_REG_SP, UC_MIPS_REG_V0)

SHA256 = "0746b9e8c9ef674ca5750ce9c4c732fe02ad7e06e94c918bdb51051ca85354f0"
PREFIX = os.environ.get("CROSS_COMPILE", "mipsel-linux-")
SOURCE = Path(__file__).resolve().parents[1] / "direct/fast_boot.c"
PAGE, OUT, CFG, COUNT = 0x500000, 0x501000, 0x502000, 0x503000
STOP = 0x510000
FIELDS = [f"frame_channel{i}_{field}" for i in (1, 2)
          for field in ("nrvbs", "width", "height")]


def build(archive, tmp):
    if hashlib.sha256(archive.read_bytes()).hexdigest() != SHA256:
        raise ValueError("expected libtxisp-t23-direct.hex (see driver/t23/direct)")
    subprocess.run([PREFIX + "ar", "x", archive, "libt23-firmware.a"],
                   cwd=tmp, check=True)
    subprocess.run([PREFIX + "gcc", "-O2", "-EL", "-march=mips32", "-mabi=32",
                    "-msoft-float", "-ffreestanding", "-mno-abicalls", "-fno-pic",
                    "-G0", "-c", SOURCE, "-o", "fast.o"], cwd=tmp, check=True)
    # Supply distinct storage for the platform globals. Unused kernel calls
    # resolve to zero, outside mapped memory, so unexpected calls fault.
    definitions = [f"--defsym={name}={0x504000 + 4*i}" for i, name in enumerate(FIELDS)]
    subprocess.run([PREFIX + "ld", "-Ttext=0x100000", "-e", "tx_isp_init",
                    "--unresolved-symbols=ignore-all", "--defsym=memcpy=0x505000",
                    *definitions, "libt23-firmware.a", "fast.o", "-o", "audit.elf"],
                   cwd=tmp, check=True)


class Machine:
    def __init__(self, stream):
        elf = ELFFile(stream)
        self.sym = {s.name: s["st_value"] for s in elf.get_section_by_name(".symtab").iter_symbols()}
        self.cpu = Uc(UC_ARCH_MIPS, UC_HOOK_CODE, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
        self.cpu.mem_map(0xf0000, 0x430000)
        for seg in elf.iter_segments():
            if seg["p_type"] == "PT_LOAD":
                self.cpu.mem_write(seg["p_vaddr"], seg.data())
        # Use a synthetic page instead of ioremap. Silence invalid-channel logging.
        for name in ("ae_para_init", "isp_printf"):
            self.write(self.sym[name], 0x03e00008, 0)  # jr ra; nop
        self.write(0x505000, 0x03e00008, 0)
        self.cpu.hook_add(UC_HOOK_CODE, self.copy_awb, begin=0x505000, end=0x505000)

    @staticmethod
    def copy_awb(cpu, address, size, user_data):
        dst, src, length = (cpu.reg_read(UC_MIPS_REG_A0 + i) for i in range(3))
        if length != 24:
            raise AssertionError(("AWB copy length", length))
        cpu.mem_write(dst, bytes(cpu.mem_read(src, length)))
        cpu.reg_write(UC_MIPS_REG_V0, dst)

    def write(self, addr, *values):
        self.cpu.mem_write(addr, struct.pack(f"<{len(values)}I", *values))

    def read(self, addr, n=1):
        return struct.unpack(f"<{n}I", self.cpu.mem_read(addr, 4*n))

    def call(self, name, *args):
        sp = 0x51f000
        self.cpu.reg_write(UC_MIPS_REG_SP, sp)
        self.cpu.reg_write(UC_MIPS_REG_RA, STOP)
        for i, value in enumerate(args[:4]):
            self.cpu.reg_write(UC_MIPS_REG_A0 + i, value)
        self.write(sp + 16, *args[4:])
        self.cpu.emu_start(self.sym[name], STOP, count=500)
        if self.cpu.reg_read(UC_MIPS_REG_PC) != STOP:
            raise RuntimeError(f"{name} did not return")
        return self.cpu.reg_read(UC_MIPS_REG_V0)


def check_handoff(m):
    rng = random.Random(23)
    for magic in (None, 0, 0x55aaaa54, 0x55aaaa56, 0xffffffff, *([0x55aaaa55] * 64)):
        page = PAGE if magic is not None else 0
        m.write(m.sym["g_ae_para"], page)
        m.write(PAGE, magic or 0, *(rng.getrandbits(32) for _ in range(39)))
        status = m.call("tx_isp_riscv_is_run")
        if m.call("t23_read_handoff", page, 40, OUT) != status:
            raise AssertionError(("signature", magic))
        if status != (0 if magic == 0x55aaaa55 else 0xffffffff):
            raise AssertionError(("unexpected OEM status", magic, status))
        if status:
            continue
        m.call("tx_isp_cp_riscv_ae_reslut")
        m.call("tx_isp_cp_riscv_awb_reslut")
        ae = m.read(m.sym["_ae_result"], 3)
        awb = m.read(m.sym["_awb_mf_para"], 6)
        ct = m.read(m.sym["_awb_ct"]) + m.read(m.sym["_awb_ct_last"])
        getters = ("sensor_inttime", "sensor_again", "isp_gain", "ae_luma",
                   "ev_start", "riscv_framecount", "awb_start")
        for i, key in enumerate(getters):
            m.call("tx_isp_get_" + key, OUT + 128 + 4*i)
        values = m.read(OUT + 128, 8)
        expected = ae + values[3:6] + awb + ct + (m.call("tx_isp_get_riscv_night_mode"),)
        if values[:3] != ae or values[6:] != awb[2:4] or m.read(OUT, 15) != expected:
            raise AssertionError(("handoff", expected, m.read(OUT, 15)))


def check_channels(m):
    cases = 0
    for direct, fs1, fs2, channel in itertools.product((0, 1), (0, 2), (1, 2), range(4)):
        for missing in range(7):
            dims = [3, 640, 480, 2, 320, 240]
            if missing < 6:
                dims[missing] = 0
            for key, value in zip(FIELDS, dims):
                m.write(m.sym[key], value)
            for key, value in zip(("direct_mode", "fs1_zbuffer_type", "fs2_zbuffer_type"),
                                  (direct, fs1, fs2)):
                m.write(m.sym[key], value)
            m.write(CFG, direct, *dims[:3], fs1, *dims[3:], fs2)
            if m.call("zbuffer_user_mask", channel) != m.call("t23_zbuffer_user_mask", CFG, channel):
                raise AssertionError(("mask", direct, fs1, fs2, channel))
            for inhibit, old, limit in itertools.product(
                    (0, 1), (0, 1, 2, 0x7fffffff, 0xffffffff), (0, 1, 3, 0xffffffff)):
                m.write(COUNT, old, old)
                ref = m.call("zeratul_ignore_first_time", COUNT, channel, inhibit, limit)
                got = m.call("t23_ignore_first_time", CFG, channel, inhibit, COUNT + 4, limit)
                ref_count, got_count = m.read(COUNT, 2)
                if (ref, ref_count) != (got, got_count):
                    raise AssertionError((direct, fs1, fs2, channel, missing, inhibit, old, limit))
                cases += 1
    print(f"PASS: handoff and {cases} channel cases")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        build(args.archive.resolve(), tmp)
        with (Path(tmp) / "audit.elf").open("rb") as stream:
            machine = Machine(stream)
        check_handoff(machine)
        check_channels(machine)
