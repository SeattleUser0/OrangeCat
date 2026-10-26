#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright 2026 Jeremiah Conner.
"""(exp/relocs, Part 2a) One module image linked at 0 plus a relocation list, instead of one link per start: the experiment.

tools/build.py --module NAME with OC_RELOC_EXP=1 also links each variant's code at base 0 with its relocations kept (ld -q): build/module/NAME.START.r0.elf.
This script reads that ELF's .rela.text (no pyelftools: the ELF is parsed here), makes a relocation list, applies it to the base-0 image for each start, fills
the header as build.py fills it, and compares the result with the variant build.py wrote (build/module/NAME.START.bin, filled the same way) byte for byte.
It also diffs the two variants word by word and checks that every word that differs is a site in the list.

  tools/module_relocs.py NAME [NAME ...] [--notice]

The list: entries (offset, kind), offset a byte offset into the image (the image starts at the header page, the link's base), kind
  ABS32  a 32-bit little-endian word holding an address: word += base
  MOV32  a MOV_ABS32 instruction pair at offset (see mov32_get below): the 32-bit constant it loads += base
Relocations that need nothing at another base (PC-relative jumps and calls inside the image, references to absolute symbols) are not in the list.
"""
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build      # noqa: E402
import ocflash    # noqa: E402

MOD = build.OUT / "module"
# the pi32v2 relocation types, numbered in the order the toolchain's objdump and ld carry their names (confirmed against the images below)
RTYPES = ["NONE", "LONG_JUMP_17M2", "LONG_JUMP_23M2", "EXTEND_JUMP_17M2", "EXTEND_CALL_32M2", "MOV_ABS32", "ABS8", "ABS16", "ABS32", "GOT",
          "GOTFUNCDESC", "FUNCDESC", "FUNCDESCVALUE", "REL32", "MOV_ABS16", "GOT16", "GOTFUNCDESC16"]
SHN_ABS = 0xFFF1
CARRY_BASES = (0x020CF000, 0x0200FFFC)        # proof links only: low halves that make the constants carry (.text is 4-aligned: ld rounds a base up to 4)


def elf_relocs(path):
    """[(offset, type, symbol value, symbol shndx, addend)] of every SHT_RELA section applying to .text, and .text's bytes"""
    b = Path(path).read_bytes()
    assert b[:4] == b"\x7fELF" and b[4] == 1 and b[5] == 1, "ELF32 little-endian expected"
    shoff, = struct.unpack_from("<I", b, 0x20)
    shentsize, shnum, shstrndx = struct.unpack_from("<HHH", b, 0x2E)
    sh = [struct.unpack_from("<IIIIIIIIII", b, shoff + i * shentsize) for i in range(shnum)]
    strtab = sh[shstrndx]

    def nm(off, tab):
        s = b[tab[4] + off:]
        return s[:s.index(0)].decode()
    names = [nm(s[0], strtab) for s in sh]
    text = names.index(".text")
    symtab = next(s for s in sh if s[1] == 2)
    syms = [struct.unpack_from("<IIIBBH", b, symtab[4] + i * 16) for i in range(symtab[5] // 16)]
    out = []
    for i, s in enumerate(sh):
        if s[1] == 4 and s[7] == text:                    # SHT_RELA, sh_info = .text
            for k in range(s[5] // 12):
                off, info, add = struct.unpack_from("<IIi", b, s[4] + k * 12)
                sym = syms[info >> 8]
                out.append((off, info & 0xFF, sym[1], sym[5], add))
        elif s[1] == 9 and s[7] == text:
            raise SystemExit(f"{path}: SHT_REL (no addends): not expected")
    ts = sh[text]
    return out, b[ts[4]:ts[4] + ts[5]]


# MOV_ABS32 (found by comparing the variants and the base-0 link): a 32-bit constant loaded by an instruction pair whose two 16-bit immediates sit
# at site + 2 (the low half) and site + 4 (the high half), little-endian halfwords; the halfwords at site and site + 6 are the opcodes and never change.
# Sites are halfword aligned (the instruction stream is 16-bit), not word aligned. The constant is the whole 32-bit value (no sign adjustment of the
# high half): relocating adds base to it, with the carry from the low half into the high half.
def mov32_get(img, off):
    lo, hi = struct.unpack_from("<HH", img, off + 2)
    return lo | hi << 16


def mov32_put(img, off, v):
    struct.pack_into("<HH", img, off + 2, v & 0xFFFF, (v >> 16) & 0xFFFF)


def make_list(relocs):
    """the relocation list from the base-0 link's relocations: (offset, kind); and a count by type, and what was left out"""
    lst, count, skipped = [], {}, {}
    for off, t, sval, shndx, add in relocs:
        name = RTYPES[t] if t < len(RTYPES) else f"type{t}"
        count[name] = count.get(name, 0) + 1
        if shndx == SHN_ABS:                              # an absolute symbol: the same value at any base
            skipped[name + " (absolute symbol)"] = skipped.get(name + " (absolute symbol)", 0) + 1
        elif name == "ABS32":
            lst.append((off, "ABS32"))
        elif name == "MOV_ABS32":
            lst.append((off, "MOV32"))
        elif name in ("LONG_JUMP_17M2", "LONG_JUMP_23M2", "EXTEND_JUMP_17M2", "EXTEND_CALL_32M2"):
            skipped[name + " (PC-relative)"] = skipped.get(name + " (PC-relative)", 0) + 1
        else:
            raise SystemExit(f"relocation {name} at {off:#x}: not one the list can express")
    return sorted(lst), count, skipped


def apply_relocs(image, lst, base):
    """the base-0 image relocated to base: every ABS32 word and MOV32 constant in lst gets base added (mod 2^32)"""
    img = bytearray(image)
    for off, kind in lst:
        if not 0 <= off <= len(img) - (8 if kind == "MOV32" else 4):
            raise ValueError(f"relocation at {off:#x} outside the image ({len(img)} B)")
        if kind == "ABS32":
            w, = struct.unpack_from("<I", img, off)
            struct.pack_into("<I", img, off, (w + base) & 0xFFFFFFFF)
        elif kind == "MOV32":
            mov32_put(img, off, (mov32_get(img, off) + base) & 0xFFFFFFFF)
        else:
            raise ValueError(f"relocation kind {kind!r}")
    return img


def fill_header(img, cost):
    """build.py's fill after the link: cost, length, CRC of the code, CRC of the header"""
    d = dict(zip(build.MOD_NAMES, build.MOD_HDR.unpack_from(img, 0)))
    d["cost"], d["length"] = cost, len(img)
    d["crc"] = zlib.crc32(bytes(img[build.FW_MOD_CODE_OFF:])) & 0xFFFFFFFF
    build.MOD_HDR.pack_into(img, 0, *[d[k] for k in build.MOD_NAMES])
    struct.pack_into("<I", img, build.MOD_HDR.size - 4, zlib.crc32(bytes(img[:build.MOD_HDR.size - 4])) & 0xFFFFFFFF)
    return img


def check(name):
    spec = build.MODULES[name]
    lo, _ = build.module_area()
    starts = build.module_starts(spec["sectors"], spec)
    cost, _ = build.module_cost(name)
    lines, ok = [], True
    variants, lists = {}, {}
    for s in starts:
        r0 = MOD / f"{name}.{s}.r0.elf"
        relocs, text = elf_relocs(r0)
        lst, count, skipped = make_list(relocs)
        base = ocflash.xip(lo + s * 0x1000)
        img0 = bytearray(text) + b"\0" * (-len(text) % 4)
        got = fill_header(apply_relocs(img0, lst, base), cost)
        want = bytearray(MOD.joinpath(f"{name}.{s}.bin").read_bytes())
        want += b"\0" * (-len(want) % 4)
        want = fill_header(want, cost)
        same = bytes(got) == bytes(want)
        ndiff = sum(a != b for a, b in zip(got, want)) + abs(len(got) - len(want))
        ok &= same
        variants[s], lists[s] = bytes(want), lst
        lines.append(f"{name} start {s} (base {base:#x}): {len(relocs)} relocations {dict(sorted(count.items()))}; list {len(lst)} entries "
                     f"({sum(k == 'ABS32' for _, k in lst)} ABS32, {sum(k == 'MOV32' for _, k in lst)} MOV32), left out {dict(sorted(skipped.items()))}; "
                     f"base-0 image + list = variant: {'byte for byte' if same else f'NO ({ndiff} bytes differ)'}")
    # Proof links (not starts of the area): the real bases' low halves (0x4000 + 0x1000 a sector) never carry into the high half for these images,
    # so the same code is also linked at bases chosen so that many MOV_ABS32 constants do, and at an odd 16-bit-aligned base, and the list applied.
    s0 = starts[0]
    relocs, text = elf_relocs(MOD / f"{name}.{s0}.r0.elf")
    lst, _, _ = make_list(relocs)
    img0 = bytearray(text) + b"\0" * (-len(text) % 4)
    for pb in CARRY_BASES:
        ld = MOD / f"{name}.{s0}.r0.ld"
        pld, pelf, pbin = MOD / f"{name}.proof.ld", MOD / f"{name}.proof.elf", MOD / f"{name}.proof.bin"
        pld.write_text(ld.read_text().replace("ORIGIN = 0x0", f"ORIGIN = {pb:#x}"))
        build.tc("pi32v2/bin/ld", "--gc-sections", "-e", "_modstart", "-T", pld, MOD / f"{name}.o", "-o", pelf)
        pbin.unlink(missing_ok=True)
        build.tc("common/bin/objcopy", "-O", "binary", "-j", ".text", pelf, pbin)
        want = pbin.read_bytes()
        want += b"\0" * (-len(want) % 4)
        got = apply_relocs(img0, lst, pb)
        carries = sum(1 for o, k in lst if k == "MOV32" and (mov32_get(img0, o) & 0xFFFF) + (pb & 0xFFFF) > 0xFFFF)
        same = bytes(got) == want
        ok &= same
        lines.append(f"{name} proof link at {pb:#x}: {carries} MOV_ABS32 constants carry into the high half; list applied = link: "
                     f"{'byte for byte' if same else 'NO'}")
    if len(starts) >= 2:
        a, b = starts[0], starts[1]
        if lists[a] == lists[b]:
            va, vb = variants[a], variants[b]
            sites = set()                                  # the bytes a list entry may change: an ABS32 word, a MOV32's two immediates
            for off, kind in lists[a]:
                sites.update(range(off + 2, off + 6) if kind == "MOV32" else range(off, off + 4))
            for k in ("crc", "hcrc"):                      # filled after the link: they differ through the code's bytes
                sites.update(range(build.MOD_NAMES.index(k) * 4, build.MOD_NAMES.index(k) * 4 + 4))
            words = [o for o in range(0, min(len(va), len(vb)), 4) if va[o:o + 4] != vb[o:o + 4]]
            unexplained = [o for o in range(min(len(va), len(vb))) if va[o] != vb[o] and o not in sites]
            ok &= not unexplained and len(va) == len(vb)
            lines.append(f"{name}: starts {a} and {b} differ in {len(words)} words; every differing byte a site of the list or the header's CRCs: "
                         f"{'yes' if not unexplained else 'NO, ' + ', '.join(hex(o) for o in unexplained[:10])}")
        else:
            lines.append(f"{name}: starts {a} and {b} were linked with different pads, so their lists differ ({len(lists[a])}, {len(lists[b])} entries)")
    return ok, lines


def main():
    names = [a for a in sys.argv[1:] if not a.startswith("--")]
    allok = True
    for n in names:
        ok, lines = check(n)
        allok &= ok
        for ln in lines:
            print(ln)
            if "--notice" in sys.argv:
                print(f"::notice title=relocation experiment ({n})::{ln}")
    print("relocation experiment:", "every variant reproduced byte for byte" if allok else "FAILED")
    return 0 if allok else 1


if __name__ == "__main__":
    sys.exit(main())
