# sysinfo_tool

Cross-platform system information collector. CPU, memory, disk, network, uptime.

## Usage

```bash
python3 sysinfo_tool.py all          # Everything
python3 sysinfo_tool.py cpu          # CPU details + load average
python3 sysinfo_tool.py memory       # RAM usage
python3 sysinfo_tool.py disk         # Disk usage
python3 sysinfo_tool.py network      # IPs, interfaces
python3 sysinfo_tool.py uptime       # Boot time + uptime
python3 sysinfo_tool.py all --json   # JSON output
```

## Supports macOS + Linux. Zero dependencies. Single file. Python 3.8+.
