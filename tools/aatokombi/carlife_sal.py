"""Link the P0478T command-channel listener into a private build, never the input file."""
from hashlib import sha256
from pathlib import Path
import struct
import subprocess

SOURCE = Path(__file__).parent / "native/carlife.c"
SAL_HASH = "e6f91d7761a47d21cd29fc0bbb1eec888a96e50f59636a598583842ef345caa6"
INSERT = 0x454af0  # original beginning of the data segment
PAGE = 4096
ADDRESS = 0x100000 + INSERT
RW = 0x555000  # CLD3 storage in the inserted page, see native/carlife.c
LITERALS = RW + 0x100
# Verify the original destination and the calling convention at every site.
HOOKS = (
    (0x1dfba4, 0x220c18, "register_carlife", True),
    (0x221d50, 0x22b61c, "version", False),
    (0x221d40, 0x22a718, "video", False),
    (0x221c78, 0x22aa60, "stock_query", False),
    (0x221c70, 0x22ba34, "stock_start", False),
    (0x221c6c, 0x22b88c, "stop", False),
    (0x22ef90, 0x22ff48, "ack", True),
    (0x221d60, 0x2291fc, "cmd_header", False),
)


def word(data, pos):
    return struct.unpack_from("<I", data, pos)[0]


def put_word(data, pos, value):
    struct.pack_into("<I", data, pos, value)


def branch(pc, target, link=True):
    delta = target - pc - 8
    assert not delta % 4 and -(1 << 25) <= delta < (1 << 25)
    return (0xeb000000 if link else 0xea000000) | ((delta >> 2) & 0xffffff)


def listener(tmp):
    # The build also runs on macOS without a QNX toolchain. Accept only
    # self-contained ARM/Thumb text, its literals and local calls, no runtime imports.
    obj = tmp / "carlife.o"
    subprocess.run(["clang", "--target=armv7-none-eabi", "-mthumb", "-mfloat-abi=soft",
                    "-mno-movt", "-Oz", "-ffreestanding", "-fno-builtin", "-fno-pic",
                    "-fno-stack-protector", "-Wall", "-Werror", "-c", SOURCE, "-o", obj], check=True)
    data = obj.read_bytes()
    assert data[:6] == b"\x7fELF\x01\x01" and word(data, 16) == 0x00280001
    size, count, names = struct.unpack_from("<HHH", data, 46)
    headers = [struct.unpack_from("<10I", data, word(data, 32) + i * size) for i in range(count)]

    def section(i):
        offset, length = headers[i][4:6]
        return data[offset:offset + length]

    def string(i, pos):
        return section(i)[pos:].split(b"\x00", 1)[0].decode("ascii")

    labels = [string(names, h[0]) for h in headers]
    text = labels.index(".text")
    sym = labels.index(".symtab")
    symbols = list(struct.iter_unpack("<IIIBBH", section(sym)))
    code = bytearray(section(text))
    literals = bytearray()
    bases = {text: ADDRESS}
    for i, name in enumerate(labels):
        if name.startswith(".rodata"):
            assert headers[i][8] <= 4
            literals.extend(bytes(-len(literals) % 4))
            bases[i] = LITERALS + len(literals)
            literals.extend(section(i))
        if headers[i][1] == 9 and headers[i][7] in bases:
            assert name == ".rel.text"
    digest_calls = 0
    for pos, info in struct.iter_unpack("<II", section(labels.index(".rel.text"))):
        label, value, _, _, _, index = symbols[info >> 8]
        target = bases[index] + value
        if info & 255 == 2:  # R_ARM_ABS32
            put_word(code, pos, word(code, pos) + target)
        elif info & 255 == 10:  # R_ARM_THM_CALL, forward BLX to the local A32 checksum
            assert index == text and string(headers[sym][6], label) == "digest"
            assert word(code, pos) == 0xfffef7ff and value < len(code)
            delta = target - ((ADDRESS + pos + 4) & ~3)
            assert 0 <= delta < 4096 and not delta % 4
            struct.pack_into("<HH", code, pos, 0xf000, 0xe800 | (delta >> 1))
            digest_calls += 1
        else:
            raise ValueError("Unsupported Thumb listener relocation")
    assert digest_calls == 2
    entries = {string(headers[sym][6], name): ADDRESS + offset
               for name, offset, _, _, _, i in symbols if i == text and name}
    # Linked calls can switch directly with BLX. Tail calls need to preserve LR.
    code.extend(bytes(-len(code) % 4))
    veneers = {}
    for _, _, name, link in HOOKS:
        assert entries[name] & 1 and ADDRESS < entries[name] < ADDRESS + len(section(text))
        if link:
            veneers[name] = entries[name]
            continue
        veneers[name] = ADDRESS + len(code)
        code.extend(struct.pack("<II", 0xe51ff004, entries[name]))  # ldr pc, [pc, #-4]
    # Before copying a ModuleStatusList, compare the wire count (r7) with
    # protobuf's decoded repeated field length. Skip this message on mismatch.
    # Use the same cleanup as the OEM "no listener" path, never pass a partial
    # list to its callback. Keep the original capacity and bounds checks.
    check = ADDRESS + len(code)
    veneers["status_count"] = check
    code.extend(struct.pack("<5I",
                            0xe51b3200,  # ldr r3, [fp, #-0x200]
                            0xe1570003,  # cmp r7, r3
                            0xe59530a4,  # displaced ldr r3, [r5, #0xa4]
                            branch(check + 12, 0x22e7fc, False) & 0x0fffffff,  # beq
                            branch(check + 16, 0x22e8dc, False)))
    assert ADDRESS + len(code) <= RW, f"Receiver too large: {len(code)} bytes"
    assert LITERALS + len(literals) <= ADDRESS + PAGE
    return bytes(code), bytes(literals), veneers


def build_sal(tmp, stock):
    if not __debug__ or sha256(stock).hexdigest() != SAL_HASH:
        raise ValueError("Requires factory CN PQ/ZR P0478T tsd.mibstd2.sal.main")
    code, literals, entries = listener(tmp)
    # Retain both factory PT_LOADs, notes, and every stock virtual address.
    # Put code in the tail of the RX page and CLD3/strings in the RW prefix.
    extension = bytearray(PAGE)
    extension[:len(code)] = code
    extension[LITERALS - ADDRESS:LITERALS - ADDRESS + len(literals)] = literals
    image = bytearray(stock[:INSERT] + extension + stock[INSERT:])
    table = word(stock, 32)
    put_word(image, 32, table + PAGE)
    for i in range(34):
        pos = table + PAGE + 40 * i + 16
        if word(image, pos) >= INSERT:
            put_word(image, pos, word(image, pos) + PAGE)
    for i in range(8):
        pos = 52 + 32 * i
        if word(stock, pos + 4) >= INSERT:
            put_word(image, pos + 4, word(stock, pos + 4) + PAGE)
    rx = 52 + 32 * 3
    assert word(stock, rx + 16) == word(stock, rx + 20) == INSERT
    put_word(image, rx + 16, INSERT + len(code))
    put_word(image, rx + 20, INSERT + len(code))
    rw = rx + 32
    assert word(stock, rw + 8) == word(stock, rw + 12) == ADDRESS + PAGE
    prefix = ADDRESS + PAGE - RW
    struct.pack_into("<5I", image, rw + 4, INSERT + PAGE - prefix, RW, RW,
                     word(stock, rw + 16) + prefix, word(stock, rw + 20) + prefix)
    for pc, target, name, link in HOOKS:
        site = pc - 0x100000
        assert word(stock, site) == branch(pc, target, link)
        target = entries[name]
        if link:
            # ARM BLX immediate: H selects the high/low Thumb halfword.
            delta = (target & ~1) - pc - 8
            assert target & 1 and 0 < delta < (1 << 25)
            put_word(image, site, 0xfa000000 | ((delta & 2) << 23) | (delta >> 2))
        else:
            put_word(image, site, branch(pc, target, False))
    assert word(stock, 0x12e7f4) == 0xe51b71f4 and word(stock, 0x12e7f8) == 0xe59530a4
    assert word(stock, 0x12e87c) == 0xe51b3200 and word(stock, 0x12e8dc) == 0xe24b0fd2
    put_word(image, 0x12e7f8, branch(0x22e7f8, entries["status_count"], False))
    assert image[INSERT + PAGE:0x46e468 + PAGE] == stock[INSERT:0x46e468]
    print("Linked CarLife subscription and listener, bytes", len(code), "SAL SHA-256", sha256(image).hexdigest())
    return bytes(image)
