"""P0478T ARM cover-field probe. No QNX boot, image decoding or HMI."""
import hashlib
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.firmware_paths import FIRMWARE, WORK

sys.path.insert(0, str(WORK / "emulator-deps"))
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import (UC_ARM_REG_R0 as R0, UC_ARM_REG_R1 as R1,
    UC_ARM_REG_LR as LR, UC_ARM_REG_PC as PC, UC_ARM_REG_SP as SP)

media = next(FIRMWARE.glob("MST2_CN_VW_PQ_P0478T_*/modules/cpu_media_20_default/tsd/bin/media/tsd.mibstd2.media"))
image = media.read_bytes()
if hashlib.sha256(image).hexdigest() != "5d94e57846e897eaa2f3dbd0c44d69a86953109fa68acaa6599d9301af3ce6ed":
    sys.exit("Unexpected media binary. Refusing to use P0478T addresses.")


def probe(sample):
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x100000, 0x500000)
    cpu.mem_write(0x100000, image[:0x4e0000])  # text and rodata only
    cpu.mem_map(0x800000, 0x10000)
    cpu.reg_write(SP, 0x80f000)
    heap = 0x802000
    field = None

    def word(addr):
        return int.from_bytes(cpu.mem_read(addr, 4), 'little')

    def put(addr, val):
        cpu.mem_write(addr, (val & 0xffffffff).to_bytes(4, 'little'))

    def string(addr):
        return bytes(cpu.mem_read(addr, 256)).split(b'\0', 1)[0]

    def stub(uc, addr, size, data):
        nonlocal heap, field
        a, b = uc.reg_read(R0), uc.reg_read(R1)
        if addr == 0x131bd0:  # storeInt
            assert b == 1
        elif addr == 0x131c84:  # storeString
            field = string(b)
        elif addr == 0x1305e0:  # getString
            uc.reg_write(R0, 0x801000)
        elif addr == 0x131228:  # operator new
            uc.reg_write(R0, heap)
            heap += (a + 7) & ~7
        elif addr == 0x131a38:  # stand-in string retains the input pointer
            put(a, b)
        elif addr == 0x130004:  # atomic exchangeAdd
            old = word(a)
            put(a, old + b)
            uc.reg_write(R0, old)
        else:
            raise RuntimeError(hex(addr))
        uc.reg_write(PC, uc.reg_read(LR))

    cpu.hook_add(UC_HOOK_CODE, stub, begin=0x12fdf8, end=0x131dbc)

    def run(start, end):
        cpu.emu_start(start, end, count=1000)
        if cpu.reg_read(PC) != end:
            raise RuntimeError("Unexpected control flow")

    run(0x15a300, 0x15a308)  # original PIC base calculation
    run(0x15a42c, 0x15a448)  # original Bluetooth sender
    assert field == b''
    value = field if sample is None else sample
    cpu.mem_write(0x801000, value + b'\0')
    cpu.reg_write(R0, 0x800000)
    cpu.reg_write(LR, 0x800100)
    run(0x17b030, 0x800100)  # original receiver
    obj = word(0x800000)
    received = string(word(word(obj + 4))) if obj else None
    assert received == (value or None)
    print(f"sender={field!r}  override={sample!r}  receiver={received!r}")


if __name__ == "__main__":
    for sample in (None, b'MEDIA#F#demo.jpg|test', b'invalid'):
        probe(sample)
