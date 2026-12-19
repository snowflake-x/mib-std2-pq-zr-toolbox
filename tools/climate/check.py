"""Integration check using the two original P0478T skin0 folders."""

from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import build


def main():
    pq, zr = map(Path, sys.argv[1:])
    for folder in (pq, zr):
        index = (folder / "imageidmap.res").read_bytes()
        assert build.encode_map(build.decode_map(index)) == index
        data = (folder / "images.mcf").read_bytes()
        assert build.encode_mcf(build.decode_mcf(data)) == data
    with TemporaryDirectory() as tmp:
        check_custom_skin(pq, zr, Path(tmp))
    print("Original round trips, custom PQ artwork and climate replacements passed")


def check_custom_skin(pq, zr, tmp):
    paths, images = build.read_skin(pq, build.PQ_MAP, 517)
    custom = tmp / "custom"
    custom.mkdir()
    shutil.copy(pq / "imageidmap.res", custom)
    # Use a different original sound-focus frame as a pre-existing user edit.
    edits = tmp / "edits"
    edits.mkdir()
    build.pixels(images[505]).save(edits / "img_504.png")
    build.replace_images(images, edits)
    (custom / "images.mcf").write_bytes(build.encode_mcf(images))
    first = tmp / "first"
    run = [sys.executable, build.__file__, custom, zr]
    subprocess.run([*run, first], check=True)
    result, frames = read_package(first)
    assert len(result) == 1761 and len(frames) == 549
    assert paths.items() <= result.items()
    assert frames[:517] == images
    assert result["0203010600/Climate/climate_bg.png"] == 549
    assert build.pixels(frames[504]).tobytes() == build.pixels(images[505]).tobytes()
    replacements = tmp / "replacements"
    replacements.mkdir()
    for src, dst in [(506, 503), (547, 546)]:
        shutil.copy(first / f"Unsorted/img_{src}.png", replacements / f"img_{dst}.png")
    second = tmp / "second"
    subprocess.run([*run, second, "--pictures", replacements], check=True)
    updated, changed = read_package(second)
    assert updated == result and len(changed) == len(frames)
    assert [i for i, frame in enumerate(changed) if frame != frames[i]] == [503, 546]
    for src, dst in [(506, 503), (547, 546)]:
        assert build.pixels(changed[dst]).tobytes() == build.pixels(frames[src]).tobytes()


def read_package(folder):
    with ZipFile(folder / "PQ-Climate-resources.zip") as package:
        assert package.testzip() is None and len(package.namelist()) == 53
        assert len(package.read("skin0/Data/0203010600/Climate/climate.clm")) == 302
        return (build.decode_map(package.read("skin0/imageidmap.res")),
                build.decode_mcf(package.read("skin0/images.mcf")))


if __name__ == "__main__":
    main()
