#!/usr/bin/env python3
"""Generate Probe L1 payload makers/verifiers from the Probe K5 originals.

Adaptations (all mechanical replacements, asserted):
  maker: kernel6 pin/name -> kernel7; TOML title/entry/args gain the
         meson-mmc mode for the variant (a=1 passive, b=3 publish).
  verifier: kernel pin -> kernel7; unixnu.toml pin -> sha256 of the
         variant maker's TOML literal (computed here from the literal).
"""
import hashlib
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
K5 = HERE.parent / "probeK5"
K6_PIN = "5bdfafda5c7aecf1892d7bfda95e3bb5163b58e9a3df68d67339a2db92a548b6"
K7_PIN = "3f1a634511cb74b26d24aaaaa968a625ac0fefabe398020dfca6076eb9ef22f2"
OLD_TOML_PIN = "25ca67f05047230149dab7967143a928a2d769a41ce6bf115a1b1ee42974faab"

maker_src = (K5 / "make_payload_f.py").read_text()
verifier_src = (K5 / "verify_package_f.py").read_text()


def swap(text: str, old: str, new: str) -> str:
    assert text.count(old) == 1, f"expected exactly one occurrence of {old!r}"
    return text.replace(old, new)


for variant, mode in (("l1a", "1"), ("l1b", "3")):
    maker = maker_src
    maker = swap(maker, '"kernel6-prelinked.macho"', '"kernel7-prelinked.macho"')
    maker = swap(maker, K6_PIN, K7_PIN)
    maker = swap(maker, "Probe K (RamBlock stub root)", "Probe L1 (MesonMmc)")
    maker = swap(maker, "iPadOS 17.7.11 kernel + stub root disk",
                 "iPadOS 17.7.11 kernel7 + stub root disk")
    maker = swap(maker, 'args = "-v serial=3 debug=0x14e"',
                 f'args = "-v serial=3 debug=0x14e meson-mmc={mode}"')
    (HERE / f"make_payload_{variant}.py").write_text(maker)
    toml = re.search(r'TOML = b"""(.*?)"""', maker, re.S).group(1).encode()
    toml_pin = hashlib.sha256(toml).hexdigest()
    verifier = verifier_src
    verifier = swap(verifier, K6_PIN, K7_PIN)
    verifier = swap(verifier, OLD_TOML_PIN, toml_pin)
    (HERE / f"verify_package_{variant}.py").write_text(verifier)
    print(variant, "meson-mmc=" + mode, "toml sha256", toml_pin)
print("generated")
