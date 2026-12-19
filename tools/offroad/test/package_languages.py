"""Check the shipped SD archives through the same CLI as GitHub Actions."""
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile


def test_languages(output):
    script = Path(__file__).resolve().parents[1] / "package.py"
    command = [sys.executable, "-B", script, output]
    subprocess.run(command, check=True)
    for lang in ("en", "zh-CN"):
        subprocess.run([*command, "--lang", lang], check=True)
        name = f"MIBSTD2_Toolbox-PQ-P0478T-{lang}.zip"
        assert (output / (name + ".sha256")).read_bytes().endswith(f"  {name}\n".encode())

    base = output / "MIBSTD2_Toolbox-PQ-P0478T"
    assert base.with_suffix(".zip").read_bytes() == (output / f"{base.name}-en.zip").read_bytes()
    with ZipFile(output / f"{base.name}-en.zip") as en, ZipFile(output / f"{base.name}-zh-CN.zip") as zh:
        assert en.namelist() == zh.namelist()
        assert not any("locales/" in path for path in zh.namelist())
        assert "工具箱安装完毕" in zh.read("install.sh").decode()
        assert "已在 $VOLUME 找到工具箱" in zh.read("toolbox/scripts/util_update.sh").decode()
        for prefix in ("", "toolbox/gem/"):
            root = prefix + "cpu/onlineservices/1/default/tsd/etc/persistence/esd/"
            assert "欢迎使用 MIB STD2 PQ/ZR Toolbox v" in zh.read(root + "mibstd2-main.esd").decode()
            info = root + "mibstd2-mibinfo.esd"
            assert b"Show short system info" in en.read(info)
            assert "查看系统概况" in zh.read(info).decode()
            assert b"Show short system info" not in zh.read(info)
            assert '"名称" String 150' in zh.read(info).decode()
            assert '"舒适 CAN" 0' in zh.read(root + "mibstd2-carDeviceBUS.esd").decode()
            assert "请检查 SD 卡写保护开关" in zh.read(root + "scripts/firmware_diff.sh").decode()
            assert en.read(root + "scripts/check_reset.sh") == zh.read(root + "scripts/check_reset.sh")
        for path in zh.namelist():
            if path.endswith(".sh"):
                # Shell expressions and escapes must survive translation in the same order.
                tokens = rb"\$\{[^}]*\}|\$[\w*]+|\\n"
                assert re.findall(tokens, en.read(path)) == re.findall(tokens, zh.read(path)), path
            elif path.endswith(".esd"):
                structure = rb'(?im)^[ \t]*(?:screen|value)\b[^\r\n]*'
                assert re.findall(structure, en.read(path)) == re.findall(structure, zh.read(path)), path


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        test_languages(Path(folder))
