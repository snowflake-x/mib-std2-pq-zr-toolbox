"""Convert each original skin3 view independently, retaining a view-to-class index."""
from io import BytesIO
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.firmware_paths import FIRMWARE, WORK, output_path

lab = output_path(WORK / 'hmi-lab')
sys.path[:0] = [str(lab / 'jxe2jar'), str(WORK / 'emulator-deps')]
from jxe2jar import JXE, ReaderStream, _create_jar

skin = next(FIRMWARE.glob('MST2_CN_VW_PQ_P0478T_*/modules/cpu_hmipq_*/tsd/tmp/hmi/Resources/skin3/viewhandler.zip'))
seen = {}
with ZipFile(skin) as views, ZipFile(output_path(lab / 'views.jar'), 'w') as output, output_path(lab / 'views.tsv').open('w') as index:
    for name in views.namelist():
        data = BytesIO(views.read(name))
        rom = JXE.read(ReaderStream(data))
        temp = BytesIO()
        _create_jar(temp, rom)
        with ZipFile(temp) as classes:
            if len(classes.namelist()) != len(rom.image.classes):
                raise ValueError(name)
            for item in classes.infolist():
                print(name, item.filename, sep='\t', file=index)
                if item.filename in seen:
                    if seen[item.filename] != item.CRC:
                        raise ValueError('Conflicting view class ' + item.filename)
                    continue
                seen[item.filename] = item.CRC
                output.writestr(item.filename, classes.read(item))
print(len(seen), 'view classes')
