#!/usr/bin/env python3
"""Reattach the two land-only providers after extract-utils regenerates Android.bp."""
from pathlib import Path
import re
import sys

here = Path(__file__).resolve().parent
bp = Path(sys.argv[1]) if len(sys.argv) == 2 else here.parent / "Android.bp"
original = bp.read_text()
text = original
for lib, target in (("libqdp", "qdp"), ("libril-qc-hal-qmi", "ril")):
    block = re.compile(r'^cc_prebuilt_library_shared \{\n\s*name: "' + re.escape(lib) + r'",\n(?:(?!^\}).)*^\}', re.M | re.S)
    matches = list(block.finditer(text))
    if len(matches) != 1:
        sys.exit(f"expected exactly one {lib} prebuilt")
    old = f'"proprietary/vendor/lib64/{lib}.so"'
    new = f'":land_v053_ims_{target}"'
    item = matches[0]
    if item[0].count(old) == 1 and new not in item[0]:
        text = text[:item.start()] + item[0].replace(old, new) + text[item.end():]
    elif item[0].count(new) != 1 or old in item[0]:
        sys.exit(f"unexpected {lib} input")
fragment = (here / "provision.bp.in").read_text()
if 'name: "land_v053_ims_blob_patch"' not in text:
    text += fragment
elif not text.endswith(fragment):
    sys.exit("existing land IMS genrules differ from the canonical fragment")
if text != original:
    bp.write_text(text)
