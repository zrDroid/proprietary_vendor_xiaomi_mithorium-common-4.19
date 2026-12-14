# land / crDroid 17 / 4.19: repair IMS PCO at native WDS bind
This branch is the reproducible source for the binary-only vendor change.
Use the pinned original input blobs from vendor 5f13901866f78f340eda967d4b1a0e6b84d86fb0.
Run `bash build-payloads.sh` (Zig 0.17.1); the .hex inputs are the exact
raw .payload section bytes encoded as lowercase hex plus a final newline.
Run `python3 patch.py STOCK_QDP STOCK_RIL STOCK_IDL STOCK_CCI QDP_OUT RIL_OUT`.
Only QDP_OUT is new; RIL_OUT must match the installed RIL, SHA-256
ef092c5b971b6e4d1896b37dc7a16e7d3aa34b19aebbd4f6adc2a5d37e2ce686.
The QDP output SHA-256 is
baaf2dfe1c72162c63edc10ccf860f0735f0d16d043f3522cfd199f04a9cf6aa.

## Runtime scope
After the original qdp_set_subscription succeeds, keep its result unchanged.
For either native primary or secondary WDS binding, trust the successful
native BIND on that same client and use the existing typed IMS profile inventory and PCO-only MODIFY. Reject
incomplete/ambiguous inventories; identify the real 3GPP profile by index,
APN ims, class 1, IPv4v6 and enabled state. Do not write a correct PCO flag.
No early CREATE. No physical SIM index, Android SIM-state string, DDS change,
or forced reattach. A successful native WDS bind establishes routing, not that
the card is active or that the modem exposes disjoint profile databases.
Do not assume profile indices differ between subscriptions. Existing CREATE
reservation remains shared across RIL processes and guards ambiguous writes.
The late path confirms the cached binding once and carries it through the
private CREATE builder under the same lock. Keep V053-only CREATE and the R5
optional-field handling. An
unpublished Android baseband property is not used as a readiness gate for the
standard existing-profile PCO MODIFY; an explicitly unsupported version skips
the custom path. The late Android SET_DATA_PROFILE path remains the fallback.

The early QMI budget is 200 ms; ordinary dedicated provisioning operations
have bounded QMI budgets. No sleep/poll/retry or Radio-Power gating. A
process-local lock prevents the paired IMS operations racing a native bind or
normal deinit; the original signal-handler deinit bypasses the lock and
invalidates cached routing so it cannot deadlock on an interrupted owner.
The lock's 16 bytes are in the extended zero-fill RW tail, never the RX segment.

The offline AArch64 harness exercises the original binder and profile builder
with mocked QMI outcomes. Hardware still needs to confirm early repair in
time for the first attach, primary/secondary routing on land, and successful
voice/SMS/data. VoLTE before the first attach is not guaranteed by this change.
