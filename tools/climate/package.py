"""Build the standalone default VW climate SD card for CN PQ P0478T."""
import argparse
from io import BytesIO
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import build

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common.firmware_paths import output_path
from offroad.build import CPU, ESD, JAVA, ROOT, legacy, put, sync_files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pq", type=Path, help="stock PQ tsd/tmp/hmi folder")
    parser.add_argument("zr", type=Path, help="stock ZR tsd/tmp/hmi folder")
    parser.add_argument("output", type=Path)
    parser.add_argument("--sync-menu", action="store_true", help="Regenerate both GEM trees and manifests")
    parser.add_argument("--pictures", type=Path, help="air conditioning img_517.png to img_548.png")
    args = parser.parse_args()
    output_path(args.output)
    pq = args.pq / "Resources/skin0"
    zr = args.zr / "Resources/skin0"
    paths, images = build.read_skin(pq, build.PQ_MAP, 517)
    donor, artwork = build.read_skin(zr, build.ZR_MAP, 2318)
    models = sorted({name[:10] for name in paths if name[:10].isdigit()})
    build.add_climate(paths, images, donor, artwork, models)
    if args.pictures:
        if any(p.name not in {f"img_{i}.png" for i in range(517, 549)}
               for p in args.pictures.glob("*.png")):
            parser.error("The SD package only carries img_517.png through img_548.png")
        build.replace_images(images, args.pictures)
    with TemporaryDirectory() as temp:
        jar = compile_jar(args.pq, Path(temp))
    script = (HERE / "toolbox.sh").read_text().replace("@MODELS@", " ".join(models))
    if args.sync_menu:
        sync_menu(script)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(args.output, "w") as sd:
        put(sd, "toolbox.sh", script.replace("@ACTION@", "toggle").encode("ascii"))
        put(sd, "PQClimate/Menu.jar", jar)
        put(sd, "PQClimate/pq.res", (pq / "imageidmap.res").read_bytes())
        put(sd, "PQClimate/zr.res", (zr / "imageidmap.res").read_bytes())
        put(sd, "PQClimate/merged.res", build.encode_map(paths))
        put(sd, "PQClimate/frames.bin", build.encode_mcf(images[517:]))
        for part in build.LAYOUTS:
            put(sd, "PQClimate/" + part, (zr / "Data" / build.DEFAULT / part).read_bytes())
        put(sd, "PQ-Climate.txt", (HERE / "SD.md").read_bytes())
    print(args.output, args.output.stat().st_size)


def sync_menu(script):
    screen = ESD / "mibstd2-hmipatches.esd"
    files = {
        screen: (ROOT / CPU / screen).read_bytes(),
        ESD / "scripts/util_climate.sh": script.replace("@ACTION@", "$1").encode("ascii"),
    }
    for action in ("install", "uninstall", "status"):
        wrapper = f"#!/bin/ksh\nksh /tsd/etc/persistence/esd/scripts/util_climate.sh {action}\n"
        files[ESD / f"scripts/{action}_climate.sh"] = wrapper.encode("ascii")
    sync_files(files)


def compile_jar(hmi, temp):
    foundation = hmi.parent / "j9/lib/jclFoundation11/classes.zip"
    subprocess.run([JAVA / "javac", "-proc:none", "-g:none", "-Xlint:-options",
                    "-source", "8", "-target", "8", "-bootclasspath", foundation,
                    "-classpath", hmi / "HMI/lib/osgi.jar", "-d", temp,
                    HERE / "Merge.java", HERE / "Menu.java", HERE / "BackupCheck.java"], check=True)
    buf = BytesIO()
    with ZipFile(buf, "w") as jar:
        for path in sorted(temp.rglob("*.class")):
            put(jar, path.relative_to(temp).as_posix(), legacy(path.read_bytes()))
    return buf.getvalue()


if __name__ == "__main__":
    main()
