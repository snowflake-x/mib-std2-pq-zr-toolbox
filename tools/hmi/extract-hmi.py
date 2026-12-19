"""Extract P0478T HMI JXE files from the LZO QNX ImageFS, never execute the startup script."""
import struct
import sys
import zipfile
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.firmware_paths import FIRMWARE, WORK, output_path
sys.path.insert(0, str(WORK / 'emulator-deps'))
import lzokay


def decompress(data):
    if data[:4] != b'\xeb~\xff\0' or data[6] != 8:
        raise ValueError('Expected P0478T LZO IFS')
    pos = struct.unpack_from('<I', data, 32)[0]
    size = struct.unpack_from('<I', data, 44)[0]
    image = bytearray()
    while len(image) < size:
        count = struct.unpack_from('>H', data, pos)[0]
        pos += 2
        if not count or pos + count > len(data):
            raise ValueError('Truncated IFS block')
        image.extend(lzokay.decompress(data[pos:pos + count], 65536))
        pos += count
    if len(image) != size or image[:7] != b'imagefs':
        raise ValueError('Unexpected ImageFS size or header')
    return image


def extract(source, out):
    image = decompress(source.read_bytes())
    length, pos = struct.unpack_from('<II', image, 12)
    end = pos + length
    names = {'MIBHMI.jxe', 'tsd.mibstd2.hmi.v2.jxe'}
    while pos < end:
        step = struct.unpack_from('<H', image, pos)[0]
        if not step:
            break
        if step < 24 or pos + step > end:
            raise ValueError('Invalid directory entry')
        name = image[pos+32:pos+step].split(b'\0')[0].decode('ascii')
        if name in {'tsd/hmi/ifs/' + n for n in names}:
            offset, size = struct.unpack_from('<II', image, pos+24)
            dest = output_path(out / Path(name).name)
            dest.write_bytes(image[offset:offset+size])
            with zipfile.ZipFile(dest) as z:
                if z.testzip() or 'rom.classes' not in z.namelist():
                    raise ValueError(name)
                print(dest.name, size, 'CRC OK', z.getinfo('rom.classes').file_size)
            names.remove(dest.name)
        pos += step
    if names:
        raise ValueError(names)


if __name__ == '__main__':
    lab = output_path(WORK / 'hmi-lab')
    lab.mkdir(parents=True, exist_ok=True)
    extract(next(FIRMWARE.glob('MST2_CN_VW_PQ_P0478T_*/modules/cpu_hmipq_*/tsd/tmp/hmi/*.ifs')), lab)
