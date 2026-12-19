"""Run the P0478T Bluetooth UI or probe HMI startup with mise Zulu 21."""
import argparse
import os
from pathlib import Path
import shutil
import signal
import runpy
import subprocess
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.firmware_paths import FIRMWARE, WORK, output_path

parser = argparse.ArgumentParser(description=__doc__)
mode = parser.add_mutually_exclusive_group()
for option in ('bridge', 'views', 'bluetooth', 'preview'):
    mode.add_argument('--' + option, action='store_true')
parser.add_argument('--cover', type=Path, help='Optional JPEG or PNG for the first demo track')
parser.add_argument('--demo', action='store_true', help='Two illustrated tracks with timed lyrics')
parser.add_argument('--lrc', type=Path, help='UTF-8 lyrics for the first track')
parser.add_argument('--title')
parser.add_argument('--artist')
parser.add_argument('--album')
parser.add_argument('--duration', type=int, help='First track length in seconds')
parser.add_argument('--at', type=float, help='Initial position in seconds')
args = parser.parse_args()
player = args.bluetooth or args.preview
if not player and any(v is not None and v is not False for v in
                      (args.cover,args.demo,args.lrc,args.title,args.artist,args.album,args.duration,args.at)):
    parser.error('Media options require --bluetooth or --preview')

here = Path(__file__).resolve().parent
lab = output_path(WORK / 'hmi-lab')
src = next(FIRMWARE.glob('MST2_CN_VW_PQ_P0478T_*/modules/cpu_hmipq_*/tsd/tmp/hmi'))
run = output_path(lab / 'runtime')
run.mkdir(parents=True, exist_ok=True)
for folder in ('HMI', 'Resources'):
    if not (run / folder).exists():
        shutil.copytree(src / folder, run / folder)
java = Path(subprocess.check_output(['mise', 'where', 'java@zulu-21'], text=True).strip()) / 'bin/java'
jars = [lab / 'platform.jar', lab / 'MIBHMI.jar', lab / 'views.jar', run / 'HMI/jar/GEM.jar',
        *sorted((run / 'HMI/lib').glob('*.jar'))]
for jar in jars[:3]:
    with zipfile.ZipFile(jar) as z:
        print(jar.name, sum(n.endswith('.class') for n in z.namelist()), 'classes')

# Restrict the legacy software to the lab. No network, shell or vehicle access.
policy = output_path(lab / 'lab.policy')
policy.write_text(f'''grant {{
 permission java.io.FilePermission "{lab}/-", "read";
 permission java.io.FilePermission "{run}/-", "write";
 permission java.util.PropertyPermission "*", "read,write";
 permission java.lang.RuntimePermission "accessDeclaredMembers";
 permission java.lang.RuntimePermission "getClassLoader";
 permission java.lang.RuntimePermission "setContextClassLoader";
 permission java.lang.RuntimePermission "setIO";
 permission java.lang.RuntimePermission "modifyThread";
 permission java.lang.RuntimePermission "modifyThreadGroup";
 permission java.lang.RuntimePermission "loadLibrary.tsd.*";
 permission java.lang.reflect.ReflectPermission "suppressAccessChecks";
}};
''')
# Select JVM properties only. Never source runHMI.sh or run its QNX commands.
props = []
for line in (src / 'runHMI.sh').read_text().splitlines():
    if not line.startswith('VMOPTIONS='):
        continue
    for field in line.rstrip('"').split():
        if field.startswith('-D') and not any(x in field for x in ('/tsd/', 'heapDumpOnOOM', 'ErrorDumpDir')):
            for key, val in [('VWHMIBASE_DIR','./HMI'), ('MIBCFG','./HMI/config'), ('VWSKINS','./Resources')]:
                field = field.replace('$' + key, val)
            props.append(field)
views = args.views
bridge = args.bridge or views
if bridge or player:
    classes = output_path(lab / 'classes')
    classes.mkdir(exist_ok=True)
    subprocess.run([str(java.with_name('javac')), '-proc:none', '-cp', os.pathsep.join(map(str, jars)),
                    '-d', str(classes), *map(str, here.glob('*.java'))], check=True)
    jars.insert(0, classes)
if bridge:
    config = (src / 'HMI/config/bundles.properties').read_text(encoding='latin1')
    config = config.replace('tsd.mibstd2.hmi.dsi.base.Activator', 'lab.HostDSI').replace('2,3,4,5,6,7', '2,6').replace(
        'tsd.mibstd2.hmi.spi.debug.Activator', 'lab.HostSPI')
    (run / 'host.properties').write_text(config, encoding='latin1')
    props += ['-Dlab.console=true', '-Dcm.skin1=skin3', '-Dbundles.properties=host.properties', '-Dtsd.mibstd2.hmi.spi.file.useJavaMCFReader=true']
label = 'views-probe' if views else 'startup-probe' if bridge else 'startup'
cmd = [str(java), '-Xmx512m', f'-Xlog:class+load=info,exceptions=info:file={label}-classes.log',
       '-Djava.security.manager', '-Djava.security.policy==' + str(policy),
       '-Djava.library.path=.', '-DTSD_LogLevel=WARN', *props,
       '-cp', os.pathsep.join(map(str, jars)), 'de.vw.mib.MIBMain']
if views:
    cmd[-1:] = ['lab.ViewProbe', str(lab / 'views.tsv')]
if player:
    cmd = [str(java), '-Xmx512m', '-Dapple.awt.application.name=MIB STD2',
           '-Djava.awt.headless=' + ('true' if args.preview else 'false'),
           '-Djava.security.manager', '-Djava.security.policy==' + str(policy),
           '-cp', os.pathsep.join(map(str, jars)), 'lab.BluetoothPlayer',
           'preview' if args.preview else 'window']
    duration = args.duration if args.duration is not None else (120 if args.demo else 269)
    start = args.at if args.at is not None else (0 if args.lrc else min(26 if args.demo else 78, duration / 3))
    if not 0 < duration <= 86400 or not 0 <= start < duration:
        parser.error('Require 0 <= --at < --duration <= 86400')
    if args.cover:
        target = run / 'input-cover'
        if not target.exists() or not args.cover.samefile(target):
            shutil.copyfile(args.cover, target)

    def prepare_lyrics(path, name):
        if path is None:
            return '-'
        parse = runpy.run_path(str(here.parent / 'media/bt-media-preview.py'))['read_lyrics']
        try:
            times, words = parse(path.read_text(encoding='utf-8-sig'))
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
        (run / name).write_text(''.join(f'{ms}\t{line}\n' for ms,line in zip(times,words)), encoding='utf-8')
        return name

    samples = here
    cmd.extend(['demo' if args.demo else 'plain', 'cover' if args.cover else '-',
                prepare_lyrics(args.lrc or (samples / 'coast.lrc' if args.demo else None), 'first.tsv'),
                prepare_lyrics(samples / 'moon.lrc' if args.demo else None, 'second.tsv'),
                args.artist or ('林屿' if args.demo else '周杰伦'),
                args.album or ('沿海来信' if args.demo else '叶惠美'),
                args.title or ('暮色海岸' if args.demo else '晴天'), str(duration), str(start)])
    if args.preview:
        subprocess.run(cmd, cwd=run, check=True)
        print(run / 'bluetooth.png')
    else:
        os.chdir(run)
        os.execv(cmd[0], cmd)
    sys.exit(0)
log = lab / (label + '.log')
with log.open('wb') as f:
    with subprocess.Popen(cmd, cwd=run, stdout=f, stderr=subprocess.STDOUT) as process:
        try:
            status = process.wait(timeout=12 if bridge else 4)
        except subprocess.TimeoutExpired:
            if bridge:
                process.send_signal(signal.SIGQUIT)
                try:
                    process.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    pass
            process.kill()
            print('Probe time limit reached. Inspect', log)
            status = 124
print(log)
print(log.read_text(errors='replace').split('Full thread dump')[0][-1800:])
sys.exit(status)
