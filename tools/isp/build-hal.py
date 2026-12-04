#!/usr/bin/env python3
"""Rebuild the existing Android HAL bridge using the port's public headers."""
import argparse
import concurrent.futures
from pathlib import Path
import shlex
import shutil
import subprocess

p = argparse.ArgumentParser()
p.add_argument('--sdk', type=Path, required=True)
p.add_argument('--work', type=Path, required=True)
p.add_argument('--jobs', type=int, default=6)
a = p.parse_args()
sdk, work = a.sdk.resolve(), a.work.resolve()
engine = 'external/camera_engine_rkaiq'
interface = engine + '/hal_interface2.0/interface'
objects = 'out/target/product/rk3576_cm5/obj/SHARED_LIBRARIES/librkisp_intermediates'
source = work / 'hal-source'
if not source.exists():
    shutil.copytree(sdk / interface, source)

def rewrite(arg):
    arg = arg.replace(objects, str(work / 'hal-objects'))
    arg = arg.replace('out/target/product/rk3576_cm5/obj/SHARED_LIBRARIES/librkaiq_intermediates/librkaiq.so',
                      str(work / 'artifacts/librkaiq-buildroot-mesh.so'))
    arg = arg.replace(interface, str(source))
    # All remaining engine paths are public or engine-private RKAIQ headers.
    return arg.replace(engine, str(work / 'src'))

commands = []
for line in (work / 'hal-aosp-commands.txt').read_text().splitlines():
    outer = shlex.split(line)
    assert outer[:2] == ['/bin/bash', '-c'], outer[:2]
    args = shlex.split(outer[2])
    if args[0].startswith('PWD='):
        args.pop(0)
    args = [rewrite(arg) for arg in args]
    output = Path(args[args.index('-o') + 1])
    output.parent.mkdir(parents=True, exist_ok=True)
    commands.append((args, output))

def run(item):
    args, output = item
    log = output.with_suffix('.log')
    with log.open('w') as stream:
        result = subprocess.run(args, cwd=sdk, stdout=stream, stderr=subprocess.STDOUT)
    print(f'{output.name}: {result.returncode} ({log})', flush=True)
    if result.returncode:
        print(log.read_text()[-12000:], flush=True)
    return result.returncode

with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as pool:
    codes = list(pool.map(run, commands[:-1]))
if any(codes):
    raise SystemExit(1)
raise SystemExit(run(commands[-1]))
