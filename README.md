# iOS 18 on the iPhone 8 / 8 Plus (A11) — kernel boot

**Status: early proof of concept.** The iPadOS 18.7.12 kernel boots on the
A11 (iPhone 8 Plus, `iPhone10,5`, `D211AP`, `T8015`) all the way to the edge of
userspace. There is **no installer and no full OS boot yet** — see
[What works / what's next](#what-works--whats-next).

This builds directly on [amy-and-nicole/iphone-7-7p-ios-18](https://github.com/amy-and-nicole/iphone-7-7p-ios-18),
which does the same for the A10 iPhone 7, and reuses its toolchain. The A11 was
previously untouched ground: Apple never shipped a 64-bit SoC's SEP firmware or
kernel past iOS 16 for the 8/8+/X, and the community compatibility tables listed
iOS 17/18 on these devices as "not started."

## How it works

Like the iPhone 7 port, the donor is the **iPad 7's iPadOS 18.7.12 (22H390)**
kernelcache — the newest A-family build close enough to the A11. Running an
A10-built kernel on the A11 needs two CPU-compatibility patches, both produced
by [`patch_a11.py`](patch_a11.py):

1. **Skip the A10 early CPU tuning block.** The kernel's early init writes a set
   of Apple implementation-defined registers (`S3_0_c15_c0_0`, `c1_0`, `c3_0`,
   `c3_1`, `c5_0`, `S3_3_c15_c1_0`, `S3_4_c15_c0_4`) that don't exist on the A11;
   executing them traps immediately, before any console output. The patch
   branches past the block.
2. **Neutralise an A10 erratum workaround.** A later routine toggles bit 11 of
   `S3_0_c15_c4_0` around a cache-clean. That register is undefined on the A11
   (it panics with *"Undefined kernel instruction"* at `sleh.c`). The A11 doesn't
   need the erratum, so the read-modify-write sites are NOP'd.

### Secure Enclave

No SEP exploit is used. `sep_racer` only supports A9–A10X, **not** the A11. It
turns out it isn't needed: iBoot brings up the device's own signed 16.7.x SEP,
and the iOS 18 kernel accepts it — `AppleSEPKeyStore ... _sep_enabled = 1`,
`isSEPAvailable = YES`, `AppleCredentialManager ... ready=YES`.

### Boot

The patched kernel is booted through the iPhone 7 port's checkm8 / SSHRD flow
(`iBEC` → `bootx`), entirely from memory. Nothing is written to the device; a
force-restart returns it to iOS 16.

## What works / what's next

Boots cleanly through kernel init on the iPhone 8 Plus: CPU bring-up, the display
backlight, accessory/port power, CoreAnalytics, `AppleSSE`, the **Secure Enclave
keystore**, `AppleCredentialManager`, and `AppleLockdownMode`. It then stops at
the kernel→userspace hand-off, because there is no iOS 18 root filesystem to boot
into yet.

Next:
- An installer that lays iOS 18 onto its own APFS volume **beside** the device's
  iOS 16 (the 8/8+/X ship with iOS 16, which already uses the cryptex/preboot
  layout, unlike the iPhone 7's iOS 15 base — so the two must coexist).
- The device-specific overlays (cellular, camera, audio, thermal) the iPhone 7
  port needs, adapted for the A11 boards.

## Usage

```sh
# Decompress the iPad 7 18.7.12 (22H390) kernelcache, apply the A11 patches,
# and write a new kernelcache im4p:
python3 patch_a11.py kernelcache.release.ipad7 kernelcache.a11.im4p

# Optional: --freeze-on-panic halts on the first panic's reason line and holds
# the screen (useful for debugging further boot stages).
python3 patch_a11.py --freeze-on-panic in.im4p out.im4p
```

Requires `pyimg4`. The script verifies the expected bytes at each site and aborts
if the input isn't the 22H390 iPad 7 kernel, so it won't silently corrupt a
different build. This repo ships **no Apple firmware** — you supply the
kernelcache from an IPSW you download.

## Credits

This stands entirely on other people's work:

- [amy-and-nicole](https://github.com/amy-and-nicole/iphone-7-7p-ios-18) — the iPhone 7 iOS 18 port this is derived from, and its tooling
- [palera1n](https://palera.in) / [checkra1n](https://checkra.in) teams — pongoOS, KPF, palera1n
- [verygenericname](https://github.com/verygenericname) — SSHRD_Script, gaster
- [turdus merula](https://sep.lol) — sep_racer and SEP research
- [asdfugil (Nick Chan)](https://github.com/asdfugil) — the iPad 6 iPadOS 18 guide and openra1n/iBootpatch2
- [blacktop](https://github.com/blacktop) — the `ipsw` tool
- axi0mX — checkm8

## License

[GPL-3.0](LICENSE). This is the project's own choice: the upstream iPhone 7 port
ships no license, so nothing is inherited — GPL-3.0 keeps it in the spirit of the
copyleft tooling it builds on.
