"""Integration fixture: P0478T ARM registration, dispatch and listener in Unicorn.
Simulate the transport, version sender, C++ support, Protobuf helpers and libc.
"""
import struct
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_PC as PC, UC_ARM_REG_SP as SP, UC_ARM_REG_LR as LR, UC_ARM_REG_R0 as R0

CMD, ADAPTER, PAYLOAD = 0xc00000, 0xc01000, 0xc02000
EMPTY, ERRNO, END = 0xc06000, 0xc07000, 0xc08000
NOW = 1700000000


def digest(data):
    h = 2166136261
    for b in data:
        h = ((h ^ b) * 16777619) & 0xffffffff
    return h


def pack(*values):
    return struct.pack("<" + "I" * len(values), *values)


class Receiver:
    def __init__(self, image):
        u = self.uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        u.mem_map(0x100000, 0xd00000)
        for i in range(8):
            kind, off, addr, _, length, memory, flags, _ = struct.unpack_from("<8I", image, 52 + 32*i)
            if kind == 1:
                assert addr % 4096 == off % 4096 and flags in (5, 6) and length <= memory
                u.mem_write(addr, image[off:off+length])
                page = addr & ~4095
                u.mem_protect(page, ((addr + memory + 4095) & ~4095) - page, 5 if flags == 5 else 3)
        self.alloc = 0xc10000
        self.box = None
        self.stats = None
        self.frames = []
        self.fail_at = 0
        self.short = False
        self.calls = []
        self.registered = False
        ext = {}

        def symbol(i):
            name, value = struct.unpack_from("<II", image, 0x5078 + 16*i)
            return image[0x10bd8+name:0x10bd8+name+256].split(b"\0")[0].decode(), value

        for addr, info in struct.iter_unpack("<II", image[0x440ac:0x4828c]):
            if info & 255 == 21:
                name, value = symbol(info >> 8)
                if not value:
                    value = ext.setdefault(name, self.reserve(64))
                self.write(addr, value)
        self.plt = {0x149920 + i*12: symbol(info >> 8)[0]
                    for i, (_, info) in enumerate(struct.iter_unpack("<II", image[0x4828c:0x49904]))}
        self.write(ext["_ZN6google8protobuf8internal13empty_string_E"], EMPTY)
        self.write(ext["_ZN6google8protobuf8internal23empty_string_once_init_E"], 2)
        self.write(EMPTY, ext["_ZNSs4_Rep20_S_empty_rep_storageE"] + 12)
        self.write(ext["_ZN6google8protobuf2io16CodedInputStream24default_recursion_limit_E"], 64)
        self.write(0xa70230, CMD)
        self.write(CMD, 1, 0xc03000, 0xc05000, 0xc04000, PAYLOAD)
        self.incoming = []
        self.write(ERRNO, 37)
        u.hook_add(UC_HOOK_CODE, self.external)
        self.run(0x1dfb74, END, 0xc09000, ADAPTER)
        self.run(0x208a68, END, 0xc0a000, ADAPTER)
        assert self.read(CMD+0x358) == 0x1e1928  # module status
        assert self.read(CMD+0x384) == 0x2090a0  # subscription response

    def reserve(self, n):
        addr = self.alloc
        self.alloc += (n + 7) & ~7
        assert self.alloc < 0xd00000
        return addr

    def write(self, addr, *values):
        self.uc.mem_write(addr, pack(*values))

    def read(self, addr):
        return int.from_bytes(self.uc.mem_read(addr, 4), "little")

    def external(self, u, pc, size, _):
        if pc not in self.plt and pc not in (0x14d514, 0x45cbe4, 0x22b61c, 0x223f94, 0x225f84,
                                               0x3bd92c, 0x3c5318, 0x226234):
            return
        a, b, c = [u.reg_read(R0+i) for i in range(3)]
        result = 0
        name = self.plt.get(pc)
        if pc == 0x22b61c:
            assert (a, b) == (CMD, ADAPTER)
        elif pc == 0x223f94:
            result = ADAPTER
        elif pc == 0x226234:
            # Only the socket read is simulated. The OEM thread receives the
            # big-endian header and the body in two separate reads.
            data = self.incoming.pop(0)
            assert a == ADAPTER and len(data) == c
            u.mem_write(b, data)
            result = 1
        elif pc == 0x225f84:
            assert a == ADAPTER
            self.frames.append(bytes(u.mem_read(b, c)))
            result = int(len(self.frames) != self.fail_at)
        elif pc in (0x3bd92c, 0x3c5318):
            pass  # stop just before OEM ACK decoding
        elif name == "__get_errno_ptr":
            result = ERRNO
        elif name == "open":
            path = bytes(u.mem_read(a, 32)).split(b"\0")[0]
            if path == b"/dev/shmem/carlife_nav.ready":
                assert (b == 0o401 or self.registered and b == 1) and c == 0o644
                self.registered = True
                result = 8
            else:
                assert path == b"/dev/shmem/carlife_nav" and b == 2
                result = 7 if self.box is not None else 0xffffffff
                if self.box is None:
                    self.write(ERRNO, 2)
        elif name == "read":
            assert a == 7 and c == 232
            u.mem_write(b, self.box)
            result = len(self.box)
        elif name == "lseek":
            assert (a, b, c) == (7, 0, 0)
        elif name == "write":
            if a == 8:
                assert c == 88
                self.stats = bytes(u.mem_read(b, c))
                assert self.stat(0) == 0x33444c43
                result = c
            else:
                assert a == 7 and c == 232
                result = 31 if self.short else c
                self.box = bytes(u.mem_read(b, result))
        elif name == "time":
            result = NOW
        elif name == "close":
            assert a in (7, 8)
            self.write(ERRNO, 9)
        elif pc == 0x14d514:
            result = self.reserve(a)
        elif pc == 0x14b774:
            self.write(a, self.read(EMPTY))
            result = a
        elif pc in (0x14b690, 0x45cbe4):
            pass
        elif pc == 0x14a5bc:
            self.write(a, self.reserve(4*b), 0, 0, b)
        elif pc == 0x149bcc:
            self.write(a, self.read(b))
            result = a
        elif pc == 0x14adb4:
            assert self.read(a+4) == self.read(a+8)
            u.mem_write(a+0x18, b"\1")
        elif pc == 0x149d04:
            pos = self.read(a+4)
            value = 0
            for shift in range(0, 32, 7):
                assert pos < self.read(a+8)
                ch = u.mem_read(pos, 1)[0]
                pos += 1
                value |= (ch & 127) << shift
                if ch < 128:
                    break
            self.write(a+4, pos)
            self.write(b, value)
            result = 1
        elif pc == 0x14a010:
            pos = self.read(a+4)
            n = u.mem_read(pos, 1)[0]
            assert n < 128 and pos+n+1 <= self.read(a+8)
            ptr = self.reserve(n+16)
            self.write(ptr, n, n, 0)
            u.mem_write(ptr+12, bytes(u.mem_read(pos+1, n)))
            self.write(a+4, pos+n+1)
            self.write(b, ptr+12)
            result = 1
        else:
            raise AssertionError((name, hex(pc)))
        self.calls.append(name)
        u.reg_write(R0, result)
        u.reg_write(PC, u.reg_read(LR))

    def run(self, pc, stop, *args):
        u = self.uc
        u.reg_write(SP, 0xdff000)
        u.reg_write(LR, END)
        for i, value in enumerate(args):
            u.reg_write(R0+i, value)
        u.emu_start(pc, stop, count=40000)
        assert u.reg_read(PC) == stop, hex(u.reg_read(PC))
        return u.reg_read(R0)

    def stat(self, i):
        return struct.unpack_from("<I", self.stats, i*4)[0]

    def receive(self, msg, payload, stop):
        assert not self.incoming
        self.incoming = [struct.pack(">HHI", len(payload), 0, msg)]
        if payload:
            self.incoming.append(payload)
        self.run(0x22138c, stop, ADAPTER)
        assert not self.incoming and self.read(CMD+0x14) == len(payload)
        assert self.read(ERRNO) == 37

    def ack(self, payload):
        self.receive(0x10044, payload, 0x22ef94)

    def send(self, payload):
        self.receive(0x10030, payload, 0x22e5b4)
        assert self.read(CMD+0x1c) == 0x10030


def dispatch(original, patched, turn):
    old = Receiver(original)
    old.receive(0x10026, b"\x08\x00", 0x22e7c4)
    old.receive(0x10030, turn, 0x22e7c4)
    assert old.read(CMD+0x1c) == 0x10026  # stale type before the fix
    unit = Receiver(patched)
    unit.receive(0x10026, b"\x08\x00", 0x22e7c4)
    unit.send(turn)
    assert unit.stat(20) == unit.stat(9) == unit.stat(10) == 1
    unit.receive(0x10047, b"\x08\x01", 0x22e5e8)
    assert unit.stat(21) == 1 and unit.stat(10) == 1
    unit.send(turn)
    unit.receive(0x1002f, turn, 0x22e210)
    assert unit.read(CMD+0x1c) == 0 and unit.stat(10) == 2
    unit.receive(0x10030, b"", 0x22e210)
    assert unit.stat(10) == 2
    # Exercise the actual post-decode status copy guard, without calling a
    # device callback or depending on a specific version of libprotobuf.
    from unicorn.arm_const import UC_ARM_REG_R5, UC_ARM_REG_R11
    for claimed, actual, limit, expected in ((1, 0, 8, None), (2, 3, 8, None),
                                              (0, 0, 8, 0), (2, 2, 8, 2), (5, 5, 3, 3)):
        unit.uc.reg_write(UC_ARM_REG_R5, CMD)
        unit.uc.reg_write(UC_ARM_REG_R11, 0xdfe000)
        unit.write(0xdfe000-0x1f4, claimed)
        unit.write(0xdfe000-0x200, actual)
        unit.write(CMD+0xa4, limit)
        unit.write(CMD+0x120, 0xdead)
        unit.run(0x22e7f4, 0x22e8dc if expected is None else 0x22e80c)
        assert unit.read(CMD+0x120) == (0xdead if expected is None else expected)
    print("PASS  wire CMD header -> native dispatch, status/turn/guide, unknown type, list count guard")


def subscription(new):
    both = bytes.fromhex("0802 120408001001 120408011001")
    one = bytes.fromhex("0801 120408011001")
    video = bytes.fromhex("00000000 00018009")
    query = bytes.fromhex("000e0000 00018043")

    def connect():
        new.frames.clear()
        assert new.run(0x221d50, END, CMD, ADAPTER) == 0
        assert new.stat(3) == 0
        new.ack(both)  # unsolicited
        assert new.run(0x221c78, END, CMD) == 0
        assert new.run(0x221c70, END, CMD) == 0xffffffff
        assert not new.frames
        assert new.run(0x221d40, END, CMD) == 0
        assert new.frames == [video, query, both], new.frames

    for bad in (one[:-1], one + b"\x00", b"\x08\x02" + one[2:] * 2, both[:-1] + b"\x02",
                b"\x08\x01" + both[2:], bytes.fromhex("080112020801"), one[:-1] + b"\0"):
        connect()
        new.ack(bad)
        new.ack(both)
        assert new.stat(3) in (2, 3) and not new.stat(7) and len(new.frames) == 3
    connect()
    new.ack(bytes.fromhex("0802 120408011001 120408001000"))
    assert new.frames[3:] == [bytes.fromhex("00080000 00018045"), one]
    new.ack(both)
    assert new.run(0x221c70, END, CMD) == 0
    assert new.run(0x221d40, END, CMD) == 0
    assert new.frames[5:] == [video]
    assert new.run(0x221c6c, END, CMD) == 0
    assert new.frames[6:] == [bytes.fromhex("00080000 00018046"), one]
    new.ack(both)
    assert len(new.frames) == 8
    assert new.run(0x221d40, END, CMD) == 0
    assert new.frames[8:] == [video, query, both]
    new.ack(bytes.fromhex("0801 120408001001"))
    assert new.frames[11:] == [bytes.fromhex("00080000 00018045"), bytes.fromhex("0801 120408001001")]
    assert new.stat(6) == 1
    for failed in range(1, 6):
        new.frames.clear()
        new.fail_at = failed
        new.run(0x221d50, END, CMD, ADAPTER)
        result = new.run(0x221d40, END, CMD)
        assert result == (0xffffffff if failed == 1 else 0)
        new.ack(both)
        assert len(new.frames) == failed and new.stat(3) == (0, 5, 5, 6, 6)[failed-1]
    new.fail_at = 0
    new.frames.clear()
    new.run(0x221d50, END, CMD, ADAPTER)
    new.run(0x221d40, END, CMD)
    new.ack(both)
    assert new.frames == [video, query, both, bytes.fromhex("000e0000 00018045"), both]
    assert new.stat(3) == 4 and new.stat(6) == 3
    print("PASS  0x18009 -> query 0/1 -> ACK -> confirmed start/stop, malformed replies, I/O, reconnect")


def exercise(folder, original, patched):
    def frame(action, kind, road, distance):
        name = road.encode()
        return bytes((8, action, 16, kind, 26, len(name))) + name + bytes((32, 120, 40, distance))

    first = frame(1, 7, "示例路甲", 90) + bytes((48, 12))
    dispatch(original, patched, first)
    old = Receiver(original)
    assert old.read(CMD+0x35c) == 0 and "open" not in old.calls
    new = Receiver(patched)
    assert new.registered and not old.registered
    new.calls.clear()
    assert 0x554af0 <= new.read(CMD+0x35c) < 0x555000 and new.read(CMD+0x35c) & 1
    for offset in range(0x310, 0x390, 4):
        if offset != 0x35c:
            assert old.read(CMD + offset) == new.read(CMD + offset)
    subscription(new)
    # A dropped callback is distinguishable from a missing command packet.
    hook = new.read(CMD+0x35c)
    new.write(CMD+0x35c, 0)
    new.send(first)
    assert new.stat(9) == 1 and new.stat(10) == 0 and new.stat(12) == 0
    new.write(CMD+0x35c, hook)
    new.run(0x221d50, END, CMD, ADAPTER)
    new.run(0x221d40, END, CMD)
    new.ack(bytes.fromhex("0802 120408001001 120408011001"))
    new.send(first)
    assert new.stat(9) == new.stat(10) == new.stat(12) == 1 and new.stat(14) == 2
    (folder / "arm-error.bin").write_bytes(new.stats)
    new.box = bytes(20)
    new.send(first)
    assert new.stat(11) == 0 and new.stat(13) == 2
    seed = pack(0x314e4c43, (NOW * 1000 + 1) & 0xffffffff) + bytes(220)
    new.box = seed + pack(digest(seed))
    (folder / "arm-0.bin").write_bytes(new.box)
    new.short = True
    new.send(first)
    assert new.stat(11) == 0 and new.stat(13) == 6 and new.stat(15) == 31
    new.short = False
    new.box = seed + pack(digest(seed))
    for i, payload in enumerate((first, frame(2, 7, "示例路甲", 23), frame(2, 3, "示例路乙", 33),
                                 b"\x08\x03", frame(2, 7, "过期", 10), frame(1, 99, "未知", 20)), 1):
        new.send(payload)
        box = new.box
        assert box[8:12] == pack(i) and pack(digest(box[:-4])) == box[-4:]
        if i == 4:
            assert not any(box[36:228])
        (folder / ("arm-%d.bin" % i)).write_bytes(box)
        assert new.stat(9) == new.stat(10) == i+3 and new.stat(11) == new.stat(16) == i
        assert new.stat(15) == 232
    (folder / "arm-stats.bin").write_bytes(new.stats)
    print("PASS  P0478T ARM registration, original callbacks, 0x10030 dispatch and CLN1 writes")

    # Consecutive nextTurn packets, without an intervening HMI poll. Exercise
    # both calls to the checksum for each update and inspect every snapshot.
    new.box = seed + pack(digest(seed))
    for i in range(1, 257):
        kind = 3 if i & 1 else 7
        name = "示例路乙" if i & 1 else "示例路甲"
        distance = 100 if i & 1 else 23
        new.send(frame(1 if i == 1 else 2, kind, name, distance))
        assert new.box[8:16] == pack(i, 1) and new.box[24:32] == pack(kind, distance)
        assert new.box[36:48] == name.encode() and new.box[228:] == pack(digest(new.box[:228]))
        if i <= 2:
            (folder / ("rapid-%d.bin" % i)).write_bytes(new.box)
    new.send(b"\x08\x03")
    assert new.box[12:16] == pack(0xffffffff) and not any(new.box[36:228])
    corrupt = bytearray(new.box)
    corrupt[198] ^= 1
    new.box = bytes(corrupt)
    new.send(first)
    assert new.stat(13) == 4 and new.box == bytes(corrupt)
    print("PASS  256 alternating right/left frames, stop and corrupt mailbox rejection")
