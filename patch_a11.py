#!/usr/bin/env python3
# patch_a11.py — make the iPad 7 iPadOS 18.7.12 (22H390) kernelcache boot on the
# Apple A11 (iPhone 8 / 8 Plus / X, T8015).
#
#   python3 patch_a11.py <in kernelcache im4p> <out im4p> [--freeze-on-panic]
#
# Requires pyimg4. Ships no Apple firmware: supply the kernelcache yourself from
# a 22H390 iPad 7 IPSW. Every patch site is byte-verified first; if the input is
# a different kernel the script aborts instead of corrupting it.
#
# See README.md for what each patch does and why.
import sys, struct

try:
    import pyimg4
except ImportError:
    sys.exit("pyimg4 is required: pip install pyimg4")

NOP = 0xD503201F


def seg_map(d):
    """Map a kernel virtual address to a file offset using the Mach-O segments."""
    n = struct.unpack_from("<I", d, 16)[0]
    o, segs = 32, []
    for _ in range(n):
        cmd, size = struct.unpack_from("<II", d, o)
        if cmd == 0x19:  # LC_SEGMENT_64
            va, vs, fo, fs = struct.unpack_from("<4Q", d, o + 24)
            if vs:
                segs.append((va, va + vs, fo))
        o += size

    def off(va):
        for a, b, fo in segs:
            if a <= va < b:
                return fo + (va - a)
        raise ValueError("VA %#x not in any segment" % va)

    return off


def patch_word(d, off, va, expect, new):
    cur = struct.unpack_from("<I", d, off(va))[0]
    if cur != expect:
        sys.exit("verify failed at %#x: got %#010x, expected %#010x "
                 "(not the 22H390 iPad 7 kernel?)" % (va, cur, expect))
    struct.pack_into("<I", d, off(va), new)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    freeze = "--freeze-on-panic" in sys.argv
    if len(args) != 2:
        sys.exit(__doc__)
    inp, outp = args

    im = pyimg4.IM4P(open(inp, "rb").read())
    if im.payload.compression != pyimg4.Compression.NONE:
        im.payload.decompress()
    d = bytearray(im.payload.output().data)
    off = seg_map(d)

    # (1) skip the A10 early CPU-tuning block: branch 0x...4418 -> 0x...4484,
    #     and NOP the standalone S3_0_c15_c5_0 read-modify-write just above it.
    for va in (0xFFFFFFF0071E4360, 0xFFFFFFF0071E4364,
               0xFFFFFFF0071E4368, 0xFFFFFFF0071E436C):
        struct.pack_into("<I", d, off(va), NOP)
    # mrs x12, s3_0_c15_c4_0  ->  b +0x6c (over the whole A10-only tuning block)
    patch_word(d, off, 0xFFFFFFF0071E4418, 0xD538F40C, 0x14000000 | 0x1B)
    # the A10 error-dump read of S3_4_c15_c0_4: mrs x22,... -> mov x22,#0
    patch_word(d, off, 0xFFFFFFF007360944, 0xD53CF096, 0xD2800016)

    # (2) neutralise the A10 erratum workaround: 4x read-modify-write of
    #     S3_0_c15_c4_0 (undefined on A11). NOP each 3-instruction block.
    for base in (0xFFFFFFF0071D55B0, 0xFFFFFFF0071D55DC,
                 0xFFFFFFF0071D5608, 0xFFFFFFF0071D5624):
        if struct.unpack_from("<I", d, off(base))[0] != 0xD538F40E:  # mrs x14, S3_0_c15_c4_0
            sys.exit("verify failed at %#x (erratum site)" % base)
        for i in (0, 4, 8):
            struct.pack_into("<I", d, off(base + i), NOP)

    # optional: halt on the first panic right after its reason prints, so the
    # reason stays on screen (the full dump otherwise scrolls it away).
    if freeze:
        va = 0xFFFFFFF00721B740  # right after panic(cpu..): <reason>\n is printed
        patch_word(d, off, va, 0xF942F713, 0x14000000)  # ldr x19,... -> b .

    im2 = pyimg4.IM4P(fourcc="krnl", payload=bytes(d),
                      description="iPad7 iOS18 kernel, A11-patched")
    im2.payload.compress(pyimg4.Compression.LZSS)
    open(outp, "wb").write(im2.output())
    print("wrote", outp, "(%d bytes)" % len(im2.output()),
          "[freeze-on-panic]" if freeze else "")


if __name__ == "__main__":
    main()
