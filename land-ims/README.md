# land / crDroid 17 / 4.19: stock V053 IMS provisioning

Review draft. Not a claim that a clean flash has been validated.

The hardware result is an LTE voice call with audio in both directions,
also after a complete reboot with neither #44 nor #46. R5 supplied a
missing persistent 3GPP IMS class-1 profile; the separately authorized
PCO test confirmed TLV 0x1f changed from 0 to 1. The modem then supplied
the missing P-CSCF data. Neither IMSS patch is an installation input.

## Build and runtime boundary

The normal Android SET_DATA_PROFILE handler admits a single IMS-only
APN named `ims` (case-insensitive, IPv4v6 home and roaming as tested). It
sets the Android IMS profile ID in its temporary QDP params only. This
constant is a class selector, not a modem profile index. The real incoming
APN vector, callback, loop continuation, and native AP-assisted stage are
unchanged. No APN-table changes, carrier exceptions, new daemon, runtime
mount, GPIO, SELinux, firmware, or modem diagnostics.

The same typed QDP builder as R5 chooses 3GPP under the native WDS handle.
The rule is limited to the tested primary single-SIM mapping on V053 and
requires positive GET_BIND confirmation using that handle. Check a
complete 3GPP profile list and verify the settings before writing.
Never issue MODIFY or DELETE against an existing profile. A unique active
matching class-1 profile is reused unchanged, even if it reports PCO=0;
repair of already present incomplete or conflicting profiles is not part
of clean provisioning. On incomplete inventory or duplicate/foreign
class, fail closed. Use the actual modem-assigned index for readback.

For a new profile, preserve the native typed request's credentials and
PDP. Set class 1 and PCO=1; emit neither roaming-PDP TLV nor the APN type
mask rejected by V053. Exact IDL bytes: CREATE descriptor `411f809d02`
(valid/value at 0x29c/0x29d); GET_SETTINGS `411f80a102` (0x2a0/0x2a1).
The new profile is accepted only after readback confirms PCO=1 as well
as APN, class, protocol and enabled state. The paired RIL forwards an
actual QDP failure, not a synthetic success. It does not change IMSS or
the modern framework's IMS status.

The empty atomic claim under the existing radio data directory is write
coordination, not logging. It is acquired before CREATE and persists if
the result is ambiguous (it is never unlinked automatically). This avoids
duplicate persistent work across QCRIL restarts. A definitive failure
after claiming is also conservative: with no matching profile the ROM
does not blindly issue a second CREATE. This is a review point for
recovery policy, not an instruction to delete modem state on the
existing device. Removing ROM patches does not remove a modem profile.

## Reproducibility

These two genrules transform the existing hash-pinned vendor blobs at
build time. They preserve module names, installation paths, and the
existing RadioConfig prerequisite. Both require the exact unmodified
production RIL (not a #44/#46 output), QDP, WDS IDL and QMI CCI. Payload
source is included; the `.hex` files are raw `.payload` section bytes from
`build-payloads.sh` (Zig 0.17.1). `regenerate-bp.py` reapplies just the
two provider references and genrules following extract-utils refresh.

Offline: six AArch64 QDP native-builder/WDS tests plus four RIL gate
tests, pinned input transformation, ELF header inspection, deterministic
and idempotent Blueprint generation. Emulation is not a modem acceptance
or a Bionic loader test and does not execute the full APN batch.

Before integration: targeted Soong graph/linker validation; then a true
first-provisioning test on a separate unprovisioned land/V053. A clean
Android flash alone may leave the modem profile database intact. Verify
one CREATE, correct readback and repeat boots with no new writes, a
separate test with a pre-existing valid profile, real LTE voice in both
directions, fallback calling, SMS and data. A normal Android cold boot
after the new CREATE must not rely on ADB, runtime patches or a manual
restart. Do not clear the modem profile database on the working device.
