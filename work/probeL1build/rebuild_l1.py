#!/usr/bin/env python3
"""Rebuild the Probe L1 kit for a new kernel (kernel8+) in one run.

Usage: rebuild_l1.py <kernel.macho> <kernel sha256> <tag>
  e.g. rebuild_l1.py ../probeL1/kernel8/kernel8-prelinked.macho <sha> k8

Pipeline (every step verified, mirroring the manual kernel7 run):
  generate makers/verifiers from the Probe K5 originals with the new
  kernel pin -> build payloads (meson-mmc=1 / =3) -> assemble uxboot
  (must stay 54,908,928 B) -> independent verifier 58/58 per variant
  -> GPT card images -> independent card verification -> gzip ->
  print the file table (name/bytes/sha256) for the task book.
"""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
K5 = HERE.parent / "probeK5"
L1 = HERE.parent / "probeL1"
K6_PIN = "5bdfafda5c7aecf1892d7bfda95e3bb5163b58e9a3df68d67339a2db92a548b6"
OLD_TOML_PIN = "25ca67f05047230149dab7967143a928a2d769a41ce6bf115a1b1ee42974faab"


def run(*args: str, cwd: Path = HERE) -> None:
    print("+", " ".join(args))
    subprocess.run(args, cwd=cwd, check=True)


def swap(text: str, old: str, new: str) -> str:
    assert text.count(old) == 1, f"expected exactly one occurrence of {old!r}"
    return text.replace(old, new)


def main() -> None:
    kernel = Path(sys.argv[1]).resolve()
    pin = sys.argv[2]
    tag = sys.argv[3]
    data = kernel.read_bytes()
    assert hashlib.sha256(data).hexdigest() == pin, "kernel pin mismatch"
    kname = f"kernel-{tag}-prelinked.macho"
    (HERE / "inputs" / kname).write_bytes(data)

    maker_src = (K5 / "make_payload_f.py").read_text()
    verifier_src = (K5 / "verify_package_f.py").read_text()
    for variant, mode in (("l1a", "1"), ("l1b", "3")):
        maker = maker_src
        maker = swap(maker, '"kernel6-prelinked.macho"', f'"{kname}"')
        maker = swap(maker, K6_PIN, pin)
        maker = swap(maker, "Probe K (RamBlock stub root)", "Probe L1 (MesonMmc)")
        maker = swap(maker, "iPadOS 17.7.11 kernel + stub root disk",
                     f"iPadOS 17.7.11 {tag} kernel + stub root disk")
        maker = swap(maker, 'args = "-v serial=3 debug=0x14e"',
                     f'args = "-v serial=3 debug=0x14e meson-mmc={mode}"')
        (HERE / f"make_payload_{variant}.py").write_text(maker)
        toml = re.search(r'TOML = b"""(.*?)"""', maker, re.S).group(1).encode()
        verifier = verifier_src
        verifier = swap(verifier, K6_PIN, pin)
        verifier = swap(verifier, OLD_TOML_PIN, hashlib.sha256(toml).hexdigest())
        (HERE / f"verify_package_{variant}.py").write_text(verifier)

        outdir = HERE / variant
        outdir.mkdir(exist_ok=True)
        run(sys.executable, f"make_payload_{variant}.py", "--out", "payload.img",
            "--adt-file", "../probeF/kernel.macho.adt")
        run(sys.executable, "assemble_uxboot.py")
        uxboot = (HERE / "uxboot.img").read_bytes()
        assert len(uxboot) == 54908928, f"uxboot size {len(uxboot)} != proven class"
        run(sys.executable, f"verify_package_{variant}.py")
        for name in ("payload.img", "uxboot.img"):
            (HERE / name).replace(outdir / name)
        for name in ("cfgload", "uxcfg2", "uxdtb.img"):
            (outdir / name).write_bytes((HERE / name).read_bytes())
        card = L1 / f"card-L1{variant[-1]}-{tag}.img"
        run(sys.executable, str(L1 / "make_card_image.py"), str(outdir), str(card))
        run(sys.executable, str(L1 / "verify_card_image.py"), str(card), str(outdir))
        run("gzip", "-k", "-9", str(card))
        print(f"== {variant} done")

    print("\nFILE TABLE (script-generated)")
    for path in sorted(L1.glob(f"card-*-{tag}.img.gz")):
        blob = path.read_bytes()
        print(f"{path.name} {len(blob)} {hashlib.sha256(blob).hexdigest()}")
    for path in sorted(L1.glob(f"card-*-{tag}.img")):
        blob = path.read_bytes()
        print(f"{path.name} {len(blob)} {hashlib.sha256(blob).hexdigest()}")


if __name__ == "__main__":
    main()
