#!/usr/bin/env python3
"""Rewrite the tvOS OS profile's whole ADT section in one deterministic pass.

The previous edit appended new tables where the profile already declared them, which TOML
rejects ("Cannot declare ('adt','chosen','string') twice"). This replaces everything from
["adt"] onward with a single complete block describing AppleTV6,2 (J105a) and the /product node
Apple's device tree carries.

Usage: b64-tvos-profile-adt.py [--show]
"""
import sys
from pathlib import Path

PROFILE = Path('/root/unixnu-build/UniXNU/profiles/os/tvos-17.6.1-21M80/profile.toml')
HEADER = '["adt"]'

BLOCK = '''["adt"]

["adt"."root"]

["adt"."root"."string"]
model = "AppleTV6,2"
target-type = "J105a"
compatible = "J105aAP"

["adt"."chosen"]

["adt"."chosen"."string"]
osenvironment = "main"
"crypto-hash-method" = "sha2-384"

["adt"."chosen"."u32"]
"certificate-production-status" = 0
"effective-production-status-ap" = 0
"certificate-security-mode" = 1
"effective-security-mode-sep" = 1
"amfi-only-platform-code" = 1

# /product is what MobileGestalt and the media stack read. AppleTV6,2 is J105a: a 4K Apple TV
# with a 1x sRGB interface. product-id (the 20-byte MG product type) is deliberately absent --
# the value for this model is not derived anywhere in the tree, and without it clients see an
# unknown type rather than a wrong one.
["adt"."product"]

["adt"."product"."string"]
"product-name" = "Apple TV 4K (1st generation)"
"product-description" = "Apple TV 4K (1st generation)"
"artwork-device-idiom" = "tv"
"artwork-display-gamut" = "sRGB"
"compatible-device-fallback" = "AppleTV6,2"

["adt"."product"."u32"]
"artwork-device-subtype" = 1920
"artwork-scale-factor" = 1

["adt"."product"."audio"]

["adt"."product"."audio"."u32"]
"wireless-splitter" = 1
'''


def main():
    text = PROFILE.read_text(encoding='utf-8')
    index = text.find(HEADER)
    if index < 0:
        raise SystemExit('the profile has no ["adt"] section')
    PROFILE.write_text(text[:index] + BLOCK, encoding='utf-8')
    print('rewrote the ADT section (%d -> %d bytes)'
          % (len(text), len(PROFILE.read_text(encoding='utf-8'))))
    if '--show' in sys.argv:
        print(PROFILE.read_text(encoding='utf-8'))


if __name__ == '__main__':
    main()
