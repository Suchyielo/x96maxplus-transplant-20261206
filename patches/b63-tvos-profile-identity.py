#!/usr/bin/env python3
"""Give the tvOS OS profile the platform identity block the iPadOS profile carries.

The payload's ADT is generated from the OS profile plus the board, and the tvOS profile was
seeded from the iPadOS configs, so it only described root model/target-type/compatible and chose
osenvironment. The iPadOS profile additionally supplies /chosen crypto-hash-method and the
production/security status words, and a whole /product node (product name, description, artwork
idiom, display gamut, fallback compatible, MG product type). Apple's own device tree carries
those, and DarwinBoot stalls on the entry when the generated ADT is a skeleton (probe b59 and
b62 both stopped right after the menu selection), so the tvOS profile needs its own equivalents.

Usage: b63-tvos-profile-identity.py [--show]
"""
import sys
from pathlib import Path

PROFILE = Path('/root/unixnu-build/UniXNU/profiles/os/tvos-17.6.1-21M80/profile.toml')

BLOCK = '''
["adt"."chosen"."string"]
"crypto-hash-method" = "sha2-384"

["adt"."chosen"."u32"]
"certificate-production-status" = 0
"effective-production-status-ap" = 0
"certificate-security-mode" = 1
"effective-security-mode-sep" = 1
"amfi-only-platform-code" = 1

# /product is what MobileGestalt and the media stack read; AppleTV6,2 is J105a, a 4K Apple TV
# with a 1x sRGB UI. product-id (the 20-byte MG product type) is deliberately absent: the value
# for this model is not derived anywhere in the tree, and without it clients see an unknown type
# rather than a wrong one.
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
    if 'Apple TV 4K (1st generation)' in text:
        print('identity block already present')
    else:
        # tvOS is J105a, not the iPad's J120: fix the root identity in the same edit.
        text = text.replace('model = "iPad7,1"', 'model = "AppleTV6,2"')
        text = text.replace('target-type = "J120"', 'target-type = "J105a"')
        text = text.replace('compatible = "J120AP"', 'compatible = "J105aAP"')
        PROFILE.write_text(text.rstrip('\n') + '\n' + BLOCK, encoding='utf-8')
        print('added the Apple TV identity block and fixed the root model')
    if '--show' in sys.argv:
        print(PROFILE.read_text(encoding='utf-8'))


if __name__ == '__main__':
    main()
