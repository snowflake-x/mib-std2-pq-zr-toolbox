"""Build an offline P0478T PQ skin0 overlay with ZR climate artwork."""

import argparse
import csv
import hashlib
from pathlib import Path
import struct
from zipfile import ZipFile
import zlib

from PIL import Image


PQ_MAP = "bea4493296593be52c8970de79466b7fce890514eb644d68ffc9d47658aa18df"
ZR_MAP = "4df98b63f3cb41c3795b0241d36e209549953e9b5a9e8de9746f89ca273625a0"
DEFAULT = "0200000000"
LAYOUTS = ("Climate/climate.clm", "GenericCarAdjuster/Climate/0.gca",
           "GenericCarAdjuster/Climate/1.gca")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pq", type=Path, help="PQ P0478T skin0, including any custom images")
    parser.add_argument("zr", type=Path, help="ZR P0478T skin0")
    parser.add_argument("output", type=Path, help="new output directory")
    parser.add_argument("--pictures", type=Path, help="replacement img_N.png files")
    args = parser.parse_args()
    paths, images = read_skin(args.pq, PQ_MAP, 517)
    donor, artwork = read_skin(args.zr, ZR_MAP, 2318)
    models = sorted({name[:10] for name in paths if name[:10].isdigit()})
    layouts = read_layouts(args.pq, args.zr, models)
    add_climate(paths, images, donor, artwork, models)
    if args.pictures:
        replace_images(images, args.pictures)
    args.output.mkdir(parents=True)
    write_package(args.output, paths, images, layouts)
    print(f"{len(images)} images, {len(paths)} paths, {len(layouts)} layouts")


def read_skin(folder, digest, count):
    index = (folder / "imageidmap.res").read_bytes()
    if hashlib.sha256(index).hexdigest() != digest:
        raise ValueError(f"Expected original P0478T imageidmap.res in {folder}")
    paths = decode_map(index)
    data = (folder / "images.mcf").read_bytes()
    if u32(data, 48) != count:
        raise ValueError(f"Unexpected image count in {folder}")
    return paths, decode_mcf(data)


def u32(data, offset):
    return struct.unpack_from("<I", data, offset)[0]


def decode_map(data):
    count = u32(data, 24)
    names = []
    pos = 28
    for _ in range(count):
        end = pos + 8 + 2 * u32(data, pos + 4)
        names.append(data[pos + 8:end].decode("utf-16le"))
        pos = end
    ids = struct.unpack(f"<{count}I", data[pos + 8:])
    return dict(zip(names, ids))


def encode_map(paths):
    names = sorted(paths)
    data = bytearray(struct.pack("<7I", 3, 5, 2, 0x30726B53, 0x1DD66062, 1, len(names)))
    for name in names:
        data.extend(struct.pack("<II", 0, len(name)))
        data.extend(name.encode("utf-16le"))
    data.extend(struct.pack("<II", 5, len(names)))
    data.extend(struct.pack(f"<{len(names)}I", *(paths[name] for name in names)))
    return data


def decode_mcf(data):
    count = u32(data, 48)
    end = 52 + count * 16
    if (data[:8] != b"\x89MCF\r\n\x1a\n" or u32(data, 32) != end - 52
            or zlib.crc32(data[20:44]) != u32(data, 44)
            or zlib.crc32(data[48:end]) != u32(data, end)):
        raise ValueError("Invalid MCF directory")
    images = []
    for i in range(count):
        tag, number, offset, size = struct.unpack_from("<4sIII", data, 52 + i * 16)
        record = data[offset:offset + size]
        if (tag != b"IMG " or number != i + 1 or len(record) != size
                or record[:8] != data[52 + i * 16:60 + i * 16]
                or u32(record, 12) + 40 != size
                or zlib.crc32(record[:24]) != u32(record, 24)
                or zlib.crc32(record[28:-4]) != u32(record, -4)):
            raise ValueError(f"Invalid MCF image {i}")
        images.append(record)
    return images


def encode_mcf(images):
    size = 16 * len(images)
    header = b"\x89MCF\r\n\x1a\n" + struct.pack("<II", 257, 0)
    toc = struct.pack("<4s5I", b"TOC ", 0, 4, size, size, 0)
    directory = bytearray(struct.pack("<I", len(images)))
    offset = 56 + size
    for image in images:
        directory.extend(image[:8] + struct.pack("<II", offset, len(image)))
        offset += len(image)
    return b"".join(block + struct.pack("<I", zlib.crc32(block))
                    for block in (header, toc, directory)) + b"".join(images)


def read_layouts(pq, zr, models):
    layouts = {}
    for layout in LAYOUTS:
        data = (zr / "Data" / DEFAULT / layout).read_bytes()
        for model in models:
            path = f"Data/{model}/{layout}"
            if (pq / path).exists():
                raise ValueError(f"Existing climate layout: {path}")
            layouts[path] = data
    return layouts


def add_climate(paths, images, donor, artwork, models):
    # MCF IDs start at one. Keep shared ZR frames shared across PQ model aliases.
    added = {}
    for name, number in donor.items():
        if not name.startswith(DEFAULT + "/") or "/Climate/" not in name:
            continue
        if number not in added:
            added[number] = len(images) + 1
            record = artwork[number - 1]
            header = record[:4] + struct.pack("<I", added[number]) + record[8:24]
            images.append(header + struct.pack("<I", zlib.crc32(header)) + record[28:])
        for model in models:
            paths[model + name[10:]] = added[number]


def pixels(record):
    width, height, mode = struct.unpack_from("<HHH", record, 28)
    return Image.frombytes({4356: "RGBA", 4096: "L"}[mode], (width, height),
                           zlib.decompress(record[36:-4]))


def replace_images(images, folder):
    files = sorted(folder.glob("*.png"))
    if not files:
        raise ValueError(f"No img_N.png files in {folder}")
    for path in files:
        i = int(path.stem.removeprefix("img_"))
        if path.name != f"img_{i}.png" or not 0 <= i < len(images):
            raise ValueError(f"Unknown image: {path}")
        record = images[i]
        original = pixels(record)
        with Image.open(path) as picture:
            if picture.size != original.size or picture.mode != original.mode:
                raise ValueError(f"{path} requires {original.size} {original.mode}")
            compressed = zlib.compress(picture.tobytes(), 9)
        compressed += bytes(-len(compressed) % 4)
        header = record[:12] + struct.pack("<I", len(compressed)) + record[16:24]
        body = record[28:36] + compressed
        images[i] = (header + struct.pack("<I", zlib.crc32(header)) + body
                     + struct.pack("<I", zlib.crc32(body)))


def write_package(output, paths, images, layouts):
    with ZipFile(output / "PQ-Climate-resources.zip", "x") as package:
        package.writestr("skin0/images.mcf", encode_mcf(images))
        package.writestr("skin0/imageidmap.res", encode_map(paths))
        for path, data in layouts.items():
            package.writestr("skin0/" + path, data)
    preview = output / "Unsorted"
    preview.mkdir()
    for i, record in enumerate(images):
        pixels(record).save(preview / f"img_{i}.png")
    with (output / "images.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["PNG", "Resource"])
        for name, number in sorted(paths.items()):
            writer.writerow([f"img_{number - 1}.png", name])


if __name__ == "__main__":
    main()
