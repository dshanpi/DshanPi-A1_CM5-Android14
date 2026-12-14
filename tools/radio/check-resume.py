#!/usr/bin/env python3
"""Check one CM5 suspend interval without switching radios or forcing suspend."""
import argparse
import ipaddress
import json
from pathlib import Path
import re
import shlex
import subprocess
import time


def kernel_evidence(log):
    # A wakeup pending before CPU shutdown also prints "suspend entry (deep)".
    # Require the AIC callbacks and CPU off/on sequence in the same interval.
    complete = 0
    for block in re.split(r'PM: suspend entry ', log)[1:]:
        body, end, _ = block.partition('PM: suspend exit')
        if end and re.search(r'^\(deep\).*?aicwf_sdio_suspend enter.*?Disabling non-boot CPUs'
                             r'.*?Enabling non-boot CPUs.*?aicwf_sdio_resume enter', body, re.S):
            complete += 1
    return {
        'deep_cycles_with_aic': complete,
        'sdio_wake_errors': len(re.findall(r'sdio wakeup (?:read )?fail', log, re.I)),
        'queue_crashes': log.count('cmd queue crashed'),
        'retention_rejected': 'sleep-io-ret-config failed' in log,
    }


def fresh_results(scan, elapsed):
    # Parse only the age column, and never store a network name or address.
    ages = re.findall(r'^\s*(?:[a-f0-9]{2}:){5}[a-f0-9]{2}\s+\d+\s+'
                      r'-?\d+(?:\([^)]*\))?\s+(\d+[.,]\d+)\s', scan, re.M | re.I)
    return sum(float(age.replace(',', '.')) <= elapsed for age in ages)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--before', type=Path, help='save baseline before normal sleep')
    modes.add_argument('--after', type=Path, help='compare with baseline after normal wake')
    modes.add_argument('--log', type=Path, help='analyze saved dmesg only')
    parser.add_argument('-s', '--serial')
    args = parser.parse_args()
    if args.log:
        result = kernel_evidence(args.log.read_text(errors='replace'))
        print(json.dumps(result, indent=2))
        return 1 if any(result[k] for k in ('queue_crashes', 'sdio_wake_errors', 'retention_rejected')) else 2

    adb = ['adb'] + (['-s', args.serial] if args.serial else [])

    def run(cmd, root=False):
        command = 'su 0 sh -c ' + shlex.quote(cmd) if root else cmd
        result = subprocess.run(adb + ['shell', command], capture_output=True, timeout=25)
        if result.returncode:
            raise SystemExit('ADB command failed. Check the CM5 connection and userdebug root access.')
        return result.stdout.decode(errors='replace').strip()

    if run('getprop ro.product.device') != 'rk3576_cm5':
        raise SystemExit('Expected rk3576_cm5')
    previous = json.loads(args.after.read_text()) if args.after else None
    boot = run('cat /proc/sys/kernel/random/boot_id', True)
    if previous and boot != previous['boot']:
        raise SystemExit('Boot changed. Capture a new baseline.')
    config = run('od -An -tx1 /proc/device-tree/rockchip-suspend/rockchip,sleep-io-ret-config', True)
    success = int(run('cat /sys/power/suspend_stats/success', True))
    initial_log = run('dmesg', True)
    marker = re.findall(r'\[\s*(\d+\.\d+)\]', initial_log)
    if not marker:
        raise SystemExit('Need timestamped kernel logs.')
    state = dict(boot=boot, last=marker[-1], success=success, retention=''.join(config.split()),
                 build=run('getprop ro.build.version.incremental'), enforcing=run('getenforce') == 'Enforcing')
    if previous and any(previous[k] != state[k] for k in ('build', 'retention')):
        raise SystemExit('Build or device tree changed. Capture a new baseline.')

    def bluetooth_on():
        return bool(re.search(r'^\s*state:\s*ON\s*$', run('dumpsys bluetooth_manager'), re.M))

    state['bluetooth_on'] = bluetooth_on()
    state['wifi_connected'] = 'Wifi is connected to ' in run('cmd wifi status')
    routes = run('ip -4 route show table all dev wlan0', True)
    gateway = re.search(r'^default via ([0-9.]+)\b', routes, re.M)
    state['gateway_ping'] = False
    if gateway:
        address = ipaddress.IPv4Address(gateway.group(1))
        ping = run(f'ping -I wlan0 -c 3 -W 2 {address} || true', True)
        state['gateway_ping'] = bool(re.search(r'\b[1-3] (?:packets )?received\b', ping))
    run('cmd wifi start-scan')
    start = time.monotonic()
    for _ in range(10):
        time.sleep(1)
        elapsed = time.monotonic() - start
        if fresh_results(run('cmd wifi list-scan-results'), elapsed):
            break
    else:
        elapsed = None
    state['fresh_scan'] = elapsed is not None
    state['bluetooth_on'] &= bluetooth_on()
    log = run('dmesg', True)
    if success != int(run('cat /sys/power/suspend_stats/success', True)) or boot != run(
            'cat /proc/sys/kernel/random/boot_id', True):
        raise SystemExit('Power state changed during collection. Repeat the sample.')
    ready = all(state[k] for k in ('wifi_connected', 'gateway_ping', 'fresh_scan', 'bluetooth_on', 'enforcing'))
    if previous:
        split = re.split(r'\[\s*' + re.escape(previous['last']) + r'\]', log)
        if len(split) < 2:
            raise SystemExit('Kernel log rotated. Capture a new baseline.')
        state.update(kernel_evidence(split[-1]))
        state['success_delta'] = success - previous['success']
        if state['success_delta'] < 1 or state['deep_cycles_with_aic'] < 1:
            print(json.dumps(state, indent=2))
            raise SystemExit('No confirmed deep suspend with AIC in this interval.')
        ready &= not (state['sdio_wake_errors'] or state['queue_crashes'] or state['retention_rejected'])
    else:
        ready &= 'sleep-io-ret-config failed' not in log
        if ready:
            state['last'] = re.findall(r'\[\s*(\d+\.\d+)\]', log)[-1]
            with args.before.open('x') as out:
                json.dump(state, out, indent=2)
    print(json.dumps(state, indent=2))
    return 0 if ready else 1


if __name__ == '__main__':
    raise SystemExit(main())
