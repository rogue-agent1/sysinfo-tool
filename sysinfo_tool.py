#!/usr/bin/env python3
"""sysinfo_tool — Cross-platform system information collector.

Usage:
    sysinfo_tool.py all
    sysinfo_tool.py cpu
    sysinfo_tool.py memory
    sysinfo_tool.py disk
    sysinfo_tool.py network
    sysinfo_tool.py uptime
"""

import sys
import os
import json
import platform
import argparse
import subprocess
import time
from datetime import timedelta


def run(cmd, split=False):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
        out = r.stdout.strip()
        return out.split('\n') if split and out else out
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return '' if not split else []


def get_cpu():
    info = {'arch': platform.machine(), 'platform': platform.system()}
    
    if platform.system() == 'Darwin':
        info['model'] = run(['/usr/sbin/sysctl', '-n', 'machdep.cpu.brand_string'])
        cores_perf = run(['/usr/sbin/sysctl', '-n', 'hw.perflevel0.logicalcpu'])
        cores_eff = run(['/usr/sbin/sysctl', '-n', 'hw.perflevel1.logicalcpu'])
        info['cores_total'] = int(run(['/usr/sbin/sysctl', '-n', 'hw.logicalcpu']) or 0)
        if cores_perf:
            info['cores_performance'] = int(cores_perf)
        if cores_eff:
            info['cores_efficiency'] = int(cores_eff)
        chip = run(['/usr/sbin/sysctl', '-n', 'machdep.cpu.brand_string'])
        if 'Apple' in (chip or ''):
            info['chip'] = chip
    elif platform.system() == 'Linux':
        for line in run(['cat', '/proc/cpuinfo'], split=True):
            if 'model name' in line:
                info['model'] = line.split(':')[-1].strip()
                break
        info['cores_total'] = os.cpu_count() or 0
    
    # Load average
    try:
        load = os.getloadavg()
        info['load_1m'] = round(load[0], 2)
        info['load_5m'] = round(load[1], 2)
        info['load_15m'] = round(load[2], 2)
    except OSError:
        pass
    
    return info


def get_memory():
    info = {}
    if platform.system() == 'Darwin':
        total = int(run(['/usr/sbin/sysctl', '-n', 'hw.memsize']) or 0)
        info['total_gb'] = round(total / 1024**3, 1)
        # Get memory pressure
        vm = run(['/usr/bin/vm_stat'])
        pages = {}
        for line in vm.split('\n'):
            if ':' in line:
                k, v = line.split(':', 1)
                v = v.strip().rstrip('.')
                try:
                    pages[k.strip()] = int(v)
                except ValueError:
                    pass
        page_size = 16384  # Apple Silicon default
        if 'Pages free' in pages:
            free = pages['Pages free'] * page_size
            info['free_gb'] = round(free / 1024**3, 1)
        if 'Pages active' in pages:
            active = pages['Pages active'] * page_size
            info['active_gb'] = round(active / 1024**3, 1)
        info['used_gb'] = round(info['total_gb'] - info.get('free_gb', 0), 1)
        pressure = run(['/usr/bin/memory_pressure'])
        if 'System-wide memory free percentage' in (pressure or ''):
            for line in pressure.split('\n'):
                if 'free percentage' in line:
                    pct = line.split(':')[-1].strip().rstrip('%')
                    try:
                        info['free_pct'] = int(pct)
                    except ValueError:
                        pass
    elif platform.system() == 'Linux':
        for line in run(['cat', '/proc/meminfo'], split=True):
            if line.startswith('MemTotal'):
                info['total_gb'] = round(int(line.split()[1]) / 1024**2, 1)
            elif line.startswith('MemAvailable'):
                info['available_gb'] = round(int(line.split()[1]) / 1024**2, 1)
            elif line.startswith('SwapTotal'):
                info['swap_total_gb'] = round(int(line.split()[1]) / 1024**2, 1)
    return info


def get_disk():
    disks = []
    result = run(['df', '-h'], split=True)
    for line in result[1:]:
        parts = line.split()
        if len(parts) >= 6 and (parts[0].startswith('/') or parts[0] == 'tmpfs'):
            disks.append({
                'filesystem': parts[0],
                'size': parts[1],
                'used': parts[2],
                'avail': parts[3],
                'use_pct': parts[4],
                'mount': parts[5] if len(parts) == 6 else ' '.join(parts[5:]),
            })
    return disks


def get_network():
    info = {'hostname': platform.node(), 'interfaces': []}
    
    if platform.system() == 'Darwin':
        # Get active interface
        route = run(['/sbin/route', '-n', 'get', 'default'])
        active_if = ''
        for line in route.split('\n'):
            if 'interface' in line:
                active_if = line.split(':')[-1].strip()
        info['default_interface'] = active_if
        
        # Get IP for active interface
        if active_if:
            ifconfig = run(['/sbin/ifconfig', active_if])
            for line in ifconfig.split('\n'):
                if 'inet ' in line and '127.0.0.1' not in line:
                    info['ip'] = line.split()[1]
    elif platform.system() == 'Linux':
        ip_out = run(['ip', '-4', 'addr', 'show'], split=True)
        for line in ip_out:
            if 'inet ' in line and '127.0.0.1' not in line:
                info['ip'] = line.split()[1].split('/')[0]
                break
    
    # External IP (quick)
    ext = run(['curl', '-s', '--max-time', '3', 'ifconfig.me'])
    if ext and len(ext) < 50:
        info['external_ip'] = ext
    
    return info


def get_uptime():
    if platform.system() == 'Darwin':
        boot = run(['/usr/sbin/sysctl', '-n', 'kern.boottime'])
        if boot:
            import re
            m = re.search(r'sec\s*=\s*(\d+)', boot)
            if m:
                boot_ts = int(m.group(1))
                uptime_secs = int(time.time()) - boot_ts
                return {
                    'uptime': str(timedelta(seconds=uptime_secs)),
                    'uptime_seconds': uptime_secs,
                    'boot_time': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(boot_ts)),
                }
    elif platform.system() == 'Linux':
        with open('/proc/uptime') as f:
            secs = float(f.read().split()[0])
            return {
                'uptime': str(timedelta(seconds=int(secs))),
                'uptime_seconds': int(secs),
            }
    return {}


def get_os_info():
    return {
        'system': platform.system(),
        'release': platform.release(),
        'version': platform.version(),
        'machine': platform.machine(),
        'python': platform.python_version(),
        'hostname': platform.node(),
    }


def print_section(title, data):
    print(f'\n{"═"*3} {title} {"═"*(40-len(title))}')
    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                parts = [f'{v}' for k, v in item.items() if k in ('mount', 'size', 'used', 'avail', 'use_pct')]
                print(f'  {" | ".join(parts)}')
            else:
                print(f'  {item}')
    elif isinstance(data, dict):
        for k, v in data.items():
            print(f'  {k}: {v}')


def cmd_all(args):
    if args.json:
        result = {
            'os': get_os_info(),
            'cpu': get_cpu(),
            'memory': get_memory(),
            'disk': get_disk(),
            'network': get_network(),
            'uptime': get_uptime(),
        }
        print(json.dumps(result, indent=2))
    else:
        print_section('OS', get_os_info())
        print_section('CPU', get_cpu())
        print_section('Memory', get_memory())
        print_section('Disk', get_disk())
        print_section('Network', get_network())
        print_section('Uptime', get_uptime())


def cmd_single(section_fn, title):
    def handler(args):
        data = section_fn()
        if args.json:
            print(json.dumps(data, indent=2))
        else:
            print_section(title, data)
    return handler


def main():
    p = argparse.ArgumentParser(description='System information collector')
    p.add_argument('--json', action='store_true')
    sub = p.add_subparsers(dest='cmd', required=True)

    sub.add_parser('all', help='All system info').set_defaults(func=cmd_all)
    sub.add_parser('cpu', help='CPU info').set_defaults(func=cmd_single(get_cpu, 'CPU'))
    sub.add_parser('memory', help='Memory info').set_defaults(func=cmd_single(get_memory, 'Memory'))
    sub.add_parser('disk', help='Disk usage').set_defaults(func=cmd_single(get_disk, 'Disk'))
    sub.add_parser('network', help='Network info').set_defaults(func=cmd_single(get_network, 'Network'))
    sub.add_parser('uptime', help='System uptime').set_defaults(func=cmd_single(get_uptime, 'Uptime'))
    sub.add_parser('os', help='OS info').set_defaults(func=cmd_single(get_os_info, 'OS'))

    args = p.parse_args()
    args.func(args)


if __name__ == '__main__':
    main()
