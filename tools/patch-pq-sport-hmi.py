"""Experimental Sport HMI subscription fix for MST2_CN_VW_PQ_P0478T."""

import argparse
import hashlib
import struct
from pathlib import Path


STOCK = "47bb431eccc2e4c67f08006b555b6f82acae18931acf38748c33770faa671685"
PATCHED = "04855636afcb52e83486f8f58a074189ecafd0ec394dc99bad2192a67a3729ab"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="original tsd.mibstd2.hmi.ifs")
    parser.add_argument("output", type=Path, nargs="?", help="new IFS file (omit to check only)")
    args = parser.parse_args()
    image = read_stock_image(args.source)
    if args.output is not None:
        patch_subscription(image)
        with args.output.open("xb") as output:
            output.write(image)
        print(f"Experimental image: {args.output}  SHA-256: {PATCHED}")


def read_stock_image(path):
    image = bytearray(path.read_bytes())
    digest = hashlib.sha256(image).hexdigest()
    if digest != STOCK:
        raise SystemExit(f"Expected stock MST2_CN_VW_PQ_P0478T HMI. Got SHA-256: {digest}")
    print(f"Stock MST2_CN_VW_PQ_P0478T HMI verified: {digest}")
    return image


def patch_subscription(image):
    # ASLTargetSportHmi, HighFrequentViewOptions, bytecode offset 215.
    # Jump to subscribe on boost availability, else fall through to both G axes.
    # All changed bytes are LZO literals in this exact build.
    image[0x9C19E0:0x9C19E2] = b"\x9a\x0d"

    # Precomputed rom.classes CRC in both ZIP headers and the unpacked imagefs sum.
    struct.pack_into("<I", image, 0x210D6F, 0x807FAE99)
    struct.pack_into("<I", image, 0x122C388, 0x807FAE99)
    struct.pack_into("<I", image, 0x131F978, 0x6C0300C4)
    struct.pack_into("<I", image, len(image) - 4, 0x0983EEFA)
    if hashlib.sha256(image).hexdigest() != PATCHED:
        raise SystemExit("Patched HMI verification failed. No file written.")


if __name__ == "__main__":
    try:
        main()
    except OSError as error:
        raise SystemExit(str(error))
