import json
import os
import shutil
import sys
import re
import subprocess
import time
import winreg

from .constants import CONFIGS_DIR, TEMP_DIR, APP_NAME, STARTUP_REG_KEY, EXE_PATH, BASE_DIR


def get_config_files():
    if not os.path.exists(CONFIGS_DIR):
        os.makedirs(CONFIGS_DIR)
        return []
    return sorted(f for f in os.listdir(CONFIGS_DIR) if f.endswith('.conf'))


def parse_endpoint(conf_path):
    """Extract endpoint hostname from a WireGuard .conf file."""
    try:
        with open(conf_path, 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip().lower().startswith('endpoint'):
                    val = line.partition('=')[2].strip()
                    return val.rsplit(':', 1)[0]
    except Exception:
        pass
    return None


def ping_host(host, timeout=3):
    """Ping a host, return latency in ms or None."""
    try:
        result = subprocess.run(
            ["ping", "-n", "1", "-w", str(timeout * 1000), host],
            capture_output=True, text=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
            timeout=timeout + 2
        )
        m = re.search(r'time[=<](\d+)\s*ms', result.stdout, re.IGNORECASE)
        if m:
            return int(m.group(1))
    except Exception:
        pass
    return None


def check_public_ip(socks_port, timeout=10):
    """Fetch public IP through the SOCKS5 proxy using curl."""
    try:
        result = subprocess.run(
            ["curl", "-s", "--max-time", str(timeout),
             "--proxy", f"socks5h://127.0.0.1:{socks_port}",
             "https://api.ip.sb/geoip"],
            capture_output=True, text=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
            timeout=timeout + 5
        )
        if result.returncode == 0 and result.stdout.strip():
            data = json.loads(result.stdout.strip())
            ip = data.get('ip', '')
            if ip:
                return ip
    except Exception:
        pass
    return None


def real_ping_via_proxy(socks_port, timeout=10):
    """Measure real latency through the proxy by curling Google's generate_204.

    Falls back to cloudflare if Google is unreachable.
    Returns latency in milliseconds or None on failure.
    """
    urls = [
        'https://www.google.com/generate_204',
        'https://cloudflare.com/cdn-cgi/trace',
    ]
    for url in urls:
        try:
            result = subprocess.run(
                ['curl', '-s', '-o', 'NUL', '-w', '%{time_total}',
                 '--max-time', str(timeout),
                 '--proxy', f'socks5h://127.0.0.1:{socks_port}',
                 url],
                capture_output=True, text=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
                timeout=timeout + 5
            )
            if result.returncode == 0 and result.stdout.strip():
                seconds = float(result.stdout.strip())
                return int(seconds * 1000)
        except Exception:
            pass
    return None


def make_temp_config(conf_path, socks_port, http_enabled=False, http_port=0):
    """Copy a config to the temp directory and add proxy sections.

    Returns the path to the temporary config file.
    The original file in configs/ is never modified.
    """
    os.makedirs(TEMP_DIR, exist_ok=True)
    basename = os.path.basename(conf_path)
    temp_path = os.path.join(TEMP_DIR, f'{socks_port}_{basename}')
    shutil.copy2(conf_path, temp_path)
    update_config_proxy_sections(temp_path, socks_port, http_enabled, http_port)
    return temp_path


def cleanup_temp_configs(exclude=None):
    """Remove temporary config files, optionally keeping one.

    Args:
        exclude: Path to a temp config that should be preserved
                 (e.g. the one used by the active proxy).
    """
    if not os.path.exists(TEMP_DIR):
        return
    if exclude is None:
        shutil.rmtree(TEMP_DIR, ignore_errors=True)
    else:
        for name in os.listdir(TEMP_DIR):
            path = os.path.join(TEMP_DIR, name)
            if os.path.normpath(path) != os.path.normpath(exclude):
                try:
                    os.remove(path)
                except OSError:
                    pass


def update_config_proxy_sections(conf_path, socks_port, http_enabled, http_port):
    """Rewrite [Socks5] and [http] sections in a config file."""
    with open(conf_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    new_lines = []
    skip = False
    for line in lines:
        stripped = line.strip().lower()
        if stripped in ('[socks5]', '[http]'):
            skip = True
            continue
        if skip and stripped.startswith('['):
            skip = False
        if not skip:
            new_lines.append(line)

    while new_lines and new_lines[-1].strip() == '':
        new_lines.pop()

    new_lines.append(f'\n\n[Socks5]\nBindAddress = 127.0.0.1:{socks_port}\n')
    if http_enabled:
        new_lines.append(f'\n[http]\nBindAddress = 127.0.0.1:{http_port}\n')

    with open(conf_path, 'w', encoding='utf-8') as f:
        f.writelines(new_lines)


def get_port_processes(ports):
    """Find processes using the given ports.

    Returns a list of dicts: {pid, port, name}.
    """
    if not ports:
        return []

    results = []
    seen_pids = set()
    try:
        output = subprocess.run(
            ["netstat", "-ano", "-p", "TCP"],
            capture_output=True, text=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
            timeout=10,
        ).stdout
    except Exception:
        return []

    port_set = set(ports)

    for line in output.splitlines():
        parts = line.split()
        if len(parts) < 5:
            continue
        local_addr = parts[1]
        state = parts[3]
        if state not in ("LISTENING", "ESTABLISHED", "TIME_WAIT"):
            continue
        try:
            port = int(local_addr.rsplit(":", 1)[1])
        except (ValueError, IndexError):
            continue
        if port not in port_set:
            continue
        try:
            pid = int(parts[4])
        except (ValueError, IndexError):
            continue
        if pid == 0 or pid in seen_pids:
            continue
        seen_pids.add(pid)

        # Get process name
        name = "unknown"
        try:
            tl = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV",
                 "/NH"],
                capture_output=True, text=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
                timeout=5,
            ).stdout.strip()
            if tl and '"' in tl:
                name = tl.split('"')[1]
        except Exception:
            pass

        results.append({"pid": pid, "port": port, "name": name})

    return results


def kill_port_processes(ports, exclude_pids=None):
    """Kill processes occupying the given ports.

    Args:
        ports: List of port numbers to check.
        exclude_pids: Optional set of PIDs to skip (e.g. our own running proxy).

    Returns (killed, failed) where each is a list of dicts {pid, port, name}.
    """
    procs = [
        p for p in get_port_processes(ports)
        if not exclude_pids or p["pid"] not in exclude_pids
    ]
    killed = []
    failed = []
    for p in procs:
        try:
            subprocess.run(
                ["taskkill", "/F", "/PID", str(p["pid"])],
                capture_output=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
                timeout=10,
            )
            killed.append(p)
        except Exception:
            failed.append(p)
    return killed, failed


def manage_startup(enable):
    """Add or remove app from Windows startup registry."""
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_REG_KEY,
                             0, winreg.KEY_SET_VALUE)
        if enable:
            cmd = f'"{sys.executable}" "{os.path.abspath(sys.argv[0])}"'
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
            except FileNotFoundError:
                pass
        winreg.CloseKey(key)
    except Exception:
        pass


def fetch_geo_info_via_proxy(socks_port, timeout=10):
    """Fetch geo info for the current tunnel exit IP via ip-api.com.

    Sends the request through the SOCKS5 proxy so we get the real
    server IP, not the tunnel/CDN address.

    Returns dict with keys: country, city, isp, org, as, ip.
    Returns None on failure.
    """
    try:
        url = 'http://ip-api.com/json/?fields=status,country,city,isp,org,as,query'
        result = subprocess.run(
            ['curl', '-s', '--max-time', str(timeout),
             '--proxy', f'socks5h://127.0.0.1:{socks_port}',
             url],
            capture_output=True, text=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
            timeout=timeout + 5)
        if result.returncode == 0 and result.stdout.strip():
            data = json.loads(result.stdout.strip())
            if data.get('status') == 'success':
                return {
                    'country': data.get('country', ''),
                    'city': data.get('city', ''),
                    'isp': data.get('isp', ''),
                    'org': data.get('org', ''),
                    'as': data.get('as', ''),
                    'ip': data.get('query', ''),
                }
    except Exception:
        pass
    return None


SPEED_TEST_URLS = [
    'https://speed.cloudflare.com/__down?bytes={bytes}',
    'https://proof.ovh.net/files/1Mb.dat',
    'https://ash-speed.hetzner.com/1MB.bin',
]


def speed_test_via_proxy(socks_port, dl_bytes=1048576, max_time=30):
    """Download a test file through SOCKS5 proxy and return speed in Mbps.

    Tries multiple URLs as fallback. Uses curl's --write-out to get the
    actual bytes downloaded and elapsed time for an accurate measurement.
    If the download times out but enough data was transferred, calculates
    speed from the partial transfer.

    Returns (speed_mbps, None) on success or (None, error_string) on failure.
    """
    connect_timeout = min(15, max_time // 3)
    last_err = ''
    for url_tpl in SPEED_TEST_URLS:
        url = url_tpl.format(bytes=dl_bytes) if '{bytes}' in url_tpl else url_tpl
        try:
            result = subprocess.run(
                ['curl', '-s', '-o', 'NUL',
                 '-L',
                 '--connect-timeout', str(connect_timeout),
                 '--max-time', str(max_time),
                 '--proxy', f'socks5h://127.0.0.1:{socks_port}',
                 '-w', '%{size_download} %{time_total}',
                 url],
                capture_output=True, text=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
                timeout=max_time + 10)

            # Parse download stats (available even on timeout)
            parts = result.stdout.strip().split()
            if len(parts) >= 2:
                size = float(parts[0])
                elapsed = float(parts[1])
                if size > 10240 and elapsed > 0.5:
                    speed_mbps = (size * 8) / (elapsed * 1_000_000)
                    return speed_mbps, None

            if result.returncode == 28:
                # Timeout but no meaningful data — bandwidth too low
                last_err = 'download too slow'
                break
            if result.returncode != 0:
                last_err = f'curl exit {result.returncode}'
                continue

        except subprocess.TimeoutExpired:
            last_err = 'timeout'
            break
        except Exception as exc:
            last_err = str(exc)
            continue

    return None, last_err or 'all download URLs failed'


def run_with_temp_tunnel(conf_path, socks_port, cancel_event=None,
                         tunnel_timeout=15):
    """Start a temporary wireproxy tunnel, returning a context manager.

    Usage::

        with run_with_temp_tunnel(path, port, cancel) as ok:
            if ok:
                # tunnel is up — do work through socks_port
                ...

    Yields True if the tunnel came up, False otherwise.
    Cleans up the subprocess on exit.
    """
    try:
        proc = subprocess.Popen(
            [EXE_PATH, '-c', conf_path],
            creationflags=subprocess.CREATE_NO_WINDOW,
            cwd=BASE_DIR,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except Exception as exc:
        return _TunnelCtx(None, False, error=f'failed to start wireproxy: {exc}')

    tunnel_ok = False
    error_detail = ''
    for _ in range(tunnel_timeout):
        if cancel_event and cancel_event.is_set():
            error_detail = 'cancelled'
            break
        time.sleep(1)
        rc = proc.poll()
        if rc is not None:
            stderr_out = ''
            try:
                if proc.stderr:
                    stderr_out = proc.stderr.read().decode('utf-8', errors='replace').strip()
            except Exception:
                pass
            error_detail = f'wireproxy exited (code {rc})'
            if stderr_out:
                error_detail += f': {stderr_out[:200]}'
            break
        try:
            probe = subprocess.run(
                ['curl', '-s', '-o', 'NUL', '--max-time', '3',
                 '--proxy', f'socks5h://127.0.0.1:{socks_port}',
                 'https://cloudflare.com/cdn-cgi/trace'],
                capture_output=True, text=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
                timeout=5)
            if probe.returncode == 0:
                tunnel_ok = True
                break
        except Exception:
            pass
    else:
        error_detail = 'probe timeout'

    return _TunnelCtx(proc, tunnel_ok, error=error_detail if not tunnel_ok else '')


class _TunnelCtx:
    """Context manager returned by run_with_temp_tunnel."""

    def __init__(self, proc, ok, error=''):
        self._proc = proc
        self.ok = ok
        self.error = error

    def __enter__(self):
        return self.ok

    def __exit__(self, *exc):
        if self._proc is not None:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=5)
            except Exception:
                self._proc.kill()
        return False


# ═══ Wireproxy Info Endpoint ═══

import urllib.request


def query_wireproxy_stats(info_port):
    """Query wireproxy's /metrics endpoint for peer transfer stats.

    The response follows the WireGuard UAPI key=value format.
    rx_bytes/tx_bytes appear once per peer; we sum across all peers.

    Returns (rx_bytes, tx_bytes) or None on failure.
    """
    try:
        url = f'http://127.0.0.1:{info_port}/metrics'
        with urllib.request.urlopen(url, timeout=2) as resp:
            body = resp.read().decode('utf-8', errors='replace')
    except Exception:
        return None

    total_rx = 0
    total_tx = 0
    for line in body.splitlines():
        line = line.strip()
        if line.startswith('rx_bytes='):
            try:
                total_rx += int(line.split('=', 1)[1])
            except (ValueError, IndexError):
                pass
        elif line.startswith('tx_bytes='):
            try:
                total_tx += int(line.split('=', 1)[1])
            except (ValueError, IndexError):
                pass
    if total_rx or total_tx:
        return (total_rx, total_tx)
    return None
