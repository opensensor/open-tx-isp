# T23 direct fast boot

The [complete generated C seed](recovered/tx_isp_t23_direct.recovered.c)
covers all 1,299 entries from the direct firmware run. It fails compilation.
The separate [fast_boot.c](fast_boot.c) contains reviewed implementations
of two parts of the startup path. Neither file is in the T23 module build. The archive
contains relocatable objects and needs platform code to become a driver.

## RISC-V handoff

In the firmware member, `ae_para_init` (.text+0x131ac) maps 4096 bytes at
`g_ae_para_addr`. The status routine `tx_isp_riscv_is_run` (0x15e24) accepts
only 0x55aaaa55 in the first word. The generated candidate also accepted
larger values. The individual OEM getters assume the caller has checked
the page. `t23_read_handoff` combines validation and extraction and leaves
the output untouched on failure. Pass a stable little-endian snapshot of
at least 160 bytes. The helper takes its length in **words**.

| Byte offsets | Contents |
| --- | --- |
| 0x18, 0x1c, 0x20 | Integration time, sensor analog gain, ISP gain |
| 0x70, 0x74, 0x78 | Luma, EV, RISC-V frame count |
| 0x7c through 0x90 | Six AWB words, including the start pair at 0x84 and 0x88 |
| 0x94, 0x98 | Current and previous color temperature |
| 0x9c | Night mode |

The copy routines at 0x15e70 and 0x15ee0 and getters through 0x16248
provide the field layout. The page signature alone cannot establish
ownership of CSI or DMA. The CSI initialization path separately checks
sensor identity and platform flags. Mapping, synchronization, RISC-V
shutdown and live sensor programming remain platform work.

## Frame channels

The frame open, format, buffer request, queue, stream-on and bank setup
paths call `zeratul_ignore_first_time` (0x11ff0). Supply a separate counter
for each operation and channel. A nonzero third OEM argument inhibits the
filter. Eligible calls increment even after the limit and compare the
previous value as a signed word. The helper omits diagnostic prints.

Channel 0 qualifies only outside direct mode. Channels 1 and 2 require
their own nonzero buffer count, width and height. In `zbuffer_user_mask`
(0x112d4), channel 1 accepts type 2 on either FS1 or FS2. Channel 2 only
checks FS2. The original candidate missed the geometry checks.

## Reproduction

Run from the repository root. The host test needs only a C compiler.

```sh
cc -std=c99 -Wall -Wextra -Werror -fsanitize=undefined \
  driver/t23/direct/fast_boot.c tests/tx_isp_t23_fast_boot_test.c \
  -o /tmp/t23-fast-boot && /tmp/t23-fast-boot
```

The differential test needs Python with pyelftools and Unicorn 2, a
little-endian MIPS GCC/binutils toolchain, and a local archive. Set
`CROSS_COMPILE` to the toolchain prefix if it differs from `mipsel-linux-`.

```sh
python3 driver/t23/audit/fast_boot_emu.py /path/to/libtxisp-t23-direct.hex
```

The test verifies the archive SHA-256
`0746b9e8c9ef674ca5750ce9c4c732fe02ad7e06e94c918bdb51051ca85354f0`.
It links the firmware member and the new C in a temporary ELF, substitutes
a synthetic page, logging stub and emulated memcpy, and compares 64 valid
snapshots, five missing or invalid inputs and 8,960 channel cases.
This checks the selected routines in isolation. Device boot time and
streaming have not been measured.

## Recovery provenance

The match-source run on the combined relocatable object
`c14db82740485c57d9508aa031b6286db952b77f5a1497b142764558a9b623c3`
produced 1,299 candidates. Of these, 1,134 compiled individually and 112
matched normalized disassembly. The combined seed had 1,298 bodies and
one fallback (`tisp_ae_deinit`) and failed compilation. The [individual candidate](recovered/tisp_ae_deinit.candidate.c)
for that fallback failed compilation and is preserved separately.

The [function index](recovered/functions.csv) lists the seed marker line,
candidate origin or fallback, and individual match result. Use the function
ID to distinguish duplicate symbol names. The results describe the original
per-function tests, before whole-driver assembly. The seed retains its
generated declarations, data, module hooks and unresolved code. Changes are
limited to trimming trailing whitespace and adding 98 missing function ID
comments to wrappers. The original seed SHA-256 was
`34fc0bc9568b6cd40556a1f63b4d89b2ac96944f05b48097ec498a2817ace31d`.

Treat the seed as recovery material. The emulator tests the reviewed
helpers only. Vendor objects are excluded.
