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
An already correct profile is read-only. For a unique, enabled 3GPP
`ims`/class-1/IPv4v6 match with PCO off (including the IDL default), recheck
the same index and write only the PCO flag using typed WDS MODIFY
`0x0028` (identifier and TLV `0x1f`, no other optional fields). The
pinned 3120-byte MODIFY request uses offsets 0x2a0/0x2a1 (valid/value).
Verify the flag by GET_SETTINGS, even if the MODIFY reply timed out.
No DELETE. On incomplete inventory or duplicate/foreign class, fail
closed. Use the actual modem-assigned index for all readbacks.

For a new profile, preserve the native typed request's credentials and
PDP. Set class 1 and PCO=1; emit neither roaming-PDP TLV nor the APN type
mask rejected by V053. Exact IDL bytes: CREATE descriptor `411f809d02`
(valid/value at 0x29c/0x29d); GET_SETTINGS `411f80a102` (0x2a0/0x2a1).
The new profile is accepted only after readback confirms PCO=1 as well
as APN, class, protocol and enabled state. The paired RIL forwards an
actual QDP failure, not a synthetic success. It does not change IMSS or
the modern framework's IMS status.

The complete inventory is the regular idempotence check. The empty
atomic reservation under the existing radio data directory serializes
CREATE and survives a process exit only when there may be an unobserved
modem-side result. The owner re-lists **after** acquiring it, so a stale
pre-reservation snapshot cannot duplicate another caller's successful
CREATE. The owner removes the reservation before any send if the final
check fails, after a verified success, or after a completed WDS rejection
with a complete fresh inventory that still has no IMS profile. A later
request can then provision normally. A timeout, malformed result, or
unconfirmed outcome leaves the reservation in place; absence immediately
after a timeout does not exclude a late commit. If the matching profile
becomes visible, use or repair it by index without sending another
CREATE. No automatic retries of ambiguous writes. The real Android
runtime must verify QCRIL can remove its own reservation. Removing ROM
patches does not remove a modem profile.

## Reproducibility

These two genrules transform the existing hash-pinned vendor blobs at
build time. They preserve module names, installation paths, and the
existing RadioConfig prerequisite. Both require the exact unmodified
production RIL (not a #44/#46 output), QDP, WDS IDL and QMI CCI. Payload
source is included; the `.hex` files are raw `.payload` section bytes from
`build-payloads.sh` (Zig 0.17.1). `regenerate-bp.py` reapplies just the
two provider references and genrules following extract-utils refresh.

Offline: twelve AArch64 QDP native-builder/WDS tests plus four RIL gate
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
