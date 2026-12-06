import base64
import hashlib
import ipaddress
import json
import os
import re
import shutil
import signal
import subprocess
import tempfile
import tarfile
import threading
import time
from pathlib import Path

ROOT = Path('/data/sites')
GIB = 1024 ** 3
# Leave room for writes between checks and termination; other processes can still consume it.
SAFETY = 256 * 1024 ** 2
DOMAIN = re.compile(r'(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?')
REPO = re.compile(r'https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:\.git)?')
RELEASE = re.compile(r'[0-9a-f]{40,64}-[0-9a-f]{16}')
ALLOWED = {'.html','.htm','.css','.js','.mjs','.json','.png','.jpg','.jpeg','.gif','.webp','.avif','.svg','.ico','.woff','.woff2','.ttf','.txt','.xml','.pdf','.mp4','.webm','.wasm'}
ADDON_HOST = re.compile(r'(?:[a-f0-9]{8}|local)-[a-z0-9]+(?:-[a-z0-9]+)*')


def validate(s):
    domain = s['domain'].lower()
    if not DOMAIN.fullmatch(domain) or not REPO.fullmatch(s['repository']):
        raise ValueError('Invalid domain or GitHub URL')
    branch = s['branch']
    if not branch or branch.startswith('-') or subprocess.run(['git', 'check-ref-format', 'refs/heads/' + branch], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
        raise ValueError('Invalid branch')
    folder = Path(s['folder'])
    if folder.is_absolute() or '..' in folder.parts or any(p.startswith('.') for p in folder.parts):
        raise ValueError('Invalid folder')
    return domain


def usage(root):
    """Count allocated blocks, including hidden files and interrupted work."""
    total = 0
    for parent, dirs, files in os.walk(root, followlinks=False):
        for name in dirs + files:
            try:
                st = os.lstat(Path(parent) / name)
            except FileNotFoundError:
                continue
            total += st.st_blocks * 512
    return total


def check_space(options, base):
    free = shutil.disk_usage(ROOT).free
    overall = usage(ROOT)
    site = usage(base)
    limit = options.get('total_limit_gb', 40) * GIB
    site_limit = options.get('site_limit_gb', 0) * GIB
    if free < options.get('reserve_gb', 50) * GIB + SAFETY:
        raise RuntimeError('Speicherreserve erreicht')
    if limit and overall >= limit:
        raise RuntimeError('Gesamtspeicherlimit erreicht')
    if site_limit and site >= site_limit:
        raise RuntimeError('Webseitenlimit erreicht')
    return overall, site, free


def git_env(token):
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0', GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_SYSTEM='/dev/null', GIT_CONFIG_NOSYSTEM='1', GIT_LFS_SKIP_SMUDGE='1', GIT_CONFIG_COUNT='10', GIT_CONFIG_KEY_9='fetch.unpackLimit', GIT_CONFIG_VALUE_9='1', GIT_CONFIG_KEY_8='core.packedGitWindowSize', GIT_CONFIG_VALUE_8='1m', GIT_CONFIG_KEY_7='pack.window', GIT_CONFIG_VALUE_7='0', GIT_CONFIG_KEY_3='core.bigFileThreshold', GIT_CONFIG_VALUE_3='1m', GIT_CONFIG_KEY_4='pack.threads', GIT_CONFIG_VALUE_4='1', GIT_CONFIG_KEY_5='pack.windowMemory', GIT_CONFIG_VALUE_5='32m', GIT_CONFIG_KEY_6='core.packedGitLimit', GIT_CONFIG_VALUE_6='64m', GIT_CONFIG_KEY_0='http.followRedirects', GIT_CONFIG_VALUE_0='false', GIT_CONFIG_KEY_1='credential.helper', GIT_CONFIG_VALUE_1='', GIT_CONFIG_KEY_2='http.extraHeader')
    env['GIT_CONFIG_VALUE_2'] = 'Authorization: Basic ' + base64.b64encode(('x-access-token:' + token).encode()).decode() if token else ''
    return env


def git(args, token, options, base):
    env = git_env(token)
    check_space(options, base)
    # Output goes to a file rather than a pipe so Git cannot block when nobody reads it.
    with tempfile.TemporaryFile() as output:
        proc = subprocess.Popen(['git', *args], env=env, stdout=output, stderr=subprocess.DEVNULL, start_new_session=True)
        deadline = time.monotonic() + options.get('download_timeout', 3600)
        next_scan = time.monotonic() + 2
        try:
            while proc.poll() is None:
                if time.monotonic() >= deadline:
                    raise TimeoutError('Git-Zeitlimit erreicht')
                if shutil.disk_usage(ROOT).free < options.get('reserve_gb', 50) * GIB + SAFETY:
                    raise RuntimeError('Speicherreserve erreicht')
                if time.monotonic() >= next_scan:
                    check_space(options, base)
                    next_scan = time.monotonic() + 2
                time.sleep(0.1)
            if proc.returncode:
                raise RuntimeError('Git fehlgeschlagen')
            check_space(options, base)
            output.seek(0)
            return output.read(4096).decode('utf-8', 'replace').strip()
        finally:
            if proc.poll() is None:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait()


def extract_archive(cache, tree, stage, options, base):
    check_space(options, base)
    proc = subprocess.Popen(['git', '--git-dir', str(cache), 'archive', '--format=tar', tree],
                            env=git_env(''), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            start_new_session=True)
    stop = threading.Event()
    error = []
    def monitor():
        deadline = time.monotonic() + options.get('download_timeout', 3600)
        next_scan = time.monotonic() + 2
        while not stop.wait(0.1):
            try:
                if time.monotonic() >= deadline:
                    raise TimeoutError('Git-Zeitlimit erreicht')
                if shutil.disk_usage(ROOT).free < options.get('reserve_gb', 50) * GIB + SAFETY:
                    raise RuntimeError('Speicherreserve erreicht')
                if time.monotonic() >= next_scan:
                    check_space(options, base)
                    next_scan = time.monotonic() + 2
            except Exception as exc:
                error.append(exc)
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                return
    watcher = threading.Thread(target=monitor, daemon=True)
    watcher.start()
    try:
        next_check = 0
        with tarfile.open(fileobj=proc.stdout, mode='r|') as archive:
            for member in archive:
                path = Path(member.name)
                if not member.isfile() or path.is_absolute() or '..' in path.parts or any(part.startswith('.') for part in path.parts) or 'node_modules' in path.parts:
                    continue
                if path.suffix.lower() not in ALLOWED or path.name.lower() in {'package.json','package-lock.json','composer.json','credentials.json','secrets.json'}:
                    continue
                source = archive.extractfile(member)
                if source is None:
                    raise ValueError('Ungültiger Archiveintrag')
                first = source.read(1024 * 1024)
                if first.startswith(b'version https://git-lfs.github.com/spec/v1'):
                    raise ValueError('Git LFS wird nicht unterstützt')
                dest = stage / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                with dest.open('wb') as output:
                    chunk = first
                    while chunk:
                        if next_check <= 0:
                            check_space(options, base)
                            next_check = 16 * 1024 * 1024
                        if error:
                            raise error[0]
                        output.write(chunk)
                        next_check -= len(chunk)
                        chunk = source.read(1024 * 1024)
        proc.stdout.close()
        if proc.wait() or error:
            raise error[0] if error else RuntimeError('Git-Archiv fehlgeschlagen')
        check_space(options, base)
    finally:
        stop.set()
        if proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        proc.wait()
        watcher.join()
        proc.stdout.close()


def identity_for(s):
    return hashlib.sha256((s['repository'] + '\0' + s['branch'] + '\0' + s['folder']).encode()).hexdigest()[:16]


def sync(s, domain, options):
    base = ROOT / domain
    base.mkdir(exist_ok=True)
    identity = identity_for(s)
    cache = base / ('cache-' + identity)
    marker = base / ('dirty-' + identity)
    marker.touch()
    try:
        _sync(s, domain, options)
    except BaseException:
        if cache.is_dir() and not cache.is_symlink():
            shutil.rmtree(cache)
        marker.unlink(missing_ok=True)
        raise
    else:
        marker.unlink(missing_ok=True)


def _sync(s, domain, options):
    base = ROOT / domain
    base.mkdir(exist_ok=True)
    opts = dict(options, site_limit_gb=s.get('limit_gb', 0))
    token = s.get('token') or ''
    ref = 'refs/heads/' + s['branch']
    sha = git(['ls-remote', '--exit-code', s['repository'], ref], token, opts, base).split()[0]
    if not re.fullmatch(r'[0-9a-f]{40,64}', sha):
        raise ValueError('Invalid revision')
    identity = identity_for(s)
    live = base / 'live'
    if live.is_symlink() and os.readlink(live) == sha + '-' + identity:
        return
    cache = base / ('cache-' + identity)
    if not cache.exists():
        git(['init', '--bare', str(cache)], '', opts, base)
    with tempfile.TemporaryDirectory(prefix='work-', dir=base) as tmp:
        git(['--git-dir', str(cache), 'fetch', '--depth=1', '--no-tags', '--', s['repository'], ref], token, opts, base)
        actual = git(['--git-dir', str(cache), 'rev-parse', 'FETCH_HEAD'], '', opts, base)
        git(['--git-dir', str(cache), 'update-ref', 'refs/heads/current', actual], '', opts, base)
        stage = Path(tmp) / 'publish'
        stage.mkdir()
        tree = actual if s['folder'] == '.' else actual + ':' + s['folder'].rstrip('/')
        extract_archive(cache, tree, stage, opts, base)
        if not (stage / 'index.html').is_file():
            raise ValueError('Missing index.html')
        check_space(opts, base)
        release = actual + '-' + identity
        target = base / release
        if not target.exists():
            stage.rename(target)
        link = base / 'next'
        link.unlink(missing_ok=True)
        link.symlink_to(release)
        link.replace(live)
        for p in base.iterdir():
            if p.is_dir() and not p.is_symlink() and RELEASE.fullmatch(p.name) and p.name != release:
                shutil.rmtree(p)
        print(f'{domain}: veröffentlicht {actual[:12]}', flush=True)
        for old in base.glob('cache-*'):
            if old != cache and old.is_dir() and not old.is_symlink():
                shutil.rmtree(old)
        try:
            git(['--git-dir', str(cache), 'update-ref', 'refs/heads/current', actual], '', opts, base)
            git(['--git-dir', str(cache), 'gc', '--prune=now'], '', opts, base)
        except Exception as e:
            print(f'{domain}: Cache-Bereinigung fehlgeschlagen: {e}', flush=True)


def cleanup_interrupted():
    # Interrupted downloads can leave data even for a site since removed from configuration.
    for base in ROOT.iterdir():
        if not base.is_dir() or base.is_symlink() or not DOMAIN.fullmatch(base.name):
            continue
        for p in base.glob('work-*'):
            if p.is_dir() and not p.is_symlink():
                shutil.rmtree(p)
        for marker in base.glob('dirty-*'):
            match = re.fullmatch(r'dirty-([0-9a-f]{16})', marker.name)
            if match and marker.is_file() and not marker.is_symlink():
                cache = base / ('cache-' + match.group(1))
                if cache.is_dir() and not cache.is_symlink():
                    shutil.rmtree(cache)
                marker.unlink()
        live = base / 'live'
        current = os.readlink(live) if live.is_symlink() else None
        for p in base.iterdir():
            if p.is_dir() and not p.is_symlink() and RELEASE.fullmatch(p.name) and p.name != current:
                shutil.rmtree(p)


def proxy_config(site):
    domain = site['domain'].lower()
    host = site['addon_hostname']
    port = site['port']
    if not DOMAIN.fullmatch(domain) or len(host) > 63 or not ADDON_HOST.fullmatch(host) or not isinstance(port, int) or isinstance(port, bool) or not 1 <= port <= 65535:
        raise ValueError('Ungültige Proxy-Domain, Add-on-Adresse oder Port')
    proto = 'https' if site.get('external_https', True) else 'http'
    real_ip = ''
    if site.get('trusted_tunnel_ip'):
        # A single explicit tunnel address, never a private-network wildcard.
        address = ipaddress.ip_address(site['trusted_tunnel_ip'])
        if address.is_unspecified or address.is_multicast:
            raise ValueError('Ungültige Tunnel-Adresse')
        real_ip = f'set_real_ip_from {address}; real_ip_header CF-Connecting-IP; '
    return domain, (
        f'server {{ listen 8080; server_name {domain}; client_max_body_size 32m; '
        f'{real_ip}'
        f'location / {{ set $upstream http://{host}:{port}; proxy_pass $upstream; '
        'proxy_http_version 1.1; proxy_set_header Host $host; '
        'proxy_set_header X-Real-IP $remote_addr; proxy_set_header X-Forwarded-For $remote_addr; '
        f'proxy_set_header X-Forwarded-Proto {proto}; '
        'proxy_set_header Upgrade $http_upgrade; proxy_set_header Connection $connection_upgrade; '
        'proxy_read_timeout 3600s; } }'
    )


def dns_resolver():
    for line in Path('/etc/resolv.conf').read_text().splitlines():
        fields = line.split()
        if len(fields) >= 2 and fields[0] == 'nameserver':
            try:
                addr = ipaddress.ip_address(fields[1])
                return f'[{addr}]' if addr.version == 6 else str(addr)
            except ValueError:
                continue
    raise ValueError('Kein DNS-Resolver für Proxy gefunden')


def main():
    options = json.loads(Path('/tmp/webhosting-options.json').read_text())
    sites = options['sites']
    domains = [validate(s) for s in sites]
    proxies = [proxy_config(s) for s in options.get('proxy_sites', [])]
    all_domains = domains + [domain for domain, _ in proxies]
    if len(set(all_domains)) != len(all_domains):
        raise ValueError('Duplicate domains')
    ROOT.mkdir(exist_ok=True)
    cleanup_interrupted()
    conf = ['worker_processes 1; pid /tmp/nginx.pid; error_log stderr; events { worker_connections 128; } http { include /etc/nginx/mime.types; default_type application/octet-stream; access_log off; server_tokens off; client_max_body_size 1m; client_body_temp_path /tmp/nginx-body; proxy_temp_path /tmp/nginx-proxy; fastcgi_temp_path /tmp/nginx-fastcgi; uwsgi_temp_path /tmp/nginx-uwsgi; scgi_temp_path /tmp/nginx-scgi; server { listen 8080 default_server; server_name _; return 404; }']
    if proxies:
        conf.append(f'resolver {dns_resolver()} valid=30s; resolver_timeout 5s;')
        conf.append('map $http_upgrade $connection_upgrade { default upgrade; "" close; }')
        conf.extend(config for _, config in proxies)
    for d in domains:
        conf.append(f'server {{ listen 8080; server_name {d}; root /data/sites/{d}/live; index index.html; add_header X-Content-Type-Options nosniff always; location ~ /\\. {{ deny all; }} location / {{ limit_except GET HEAD {{ deny all; }} try_files $uri $uri/ =404; }} }}')
    conf.append('}')
    Path('/tmp/webhosting.conf').write_text('\n'.join(conf))
    server = subprocess.Popen(['nginx', '-c', '/tmp/webhosting.conf', '-g', 'daemon off;'])
    def stop(*_):
        server.terminate()
        raise SystemExit(0)
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    while server.poll() is None:
        started = time.monotonic()
        for s, d in zip(sites, domains):
            try:
                sync(s, d, options)
            except Exception as e:
                print(f'{d}: Update fehlgeschlagen ({type(e).__name__}: {e}); bisherige Version bleibt erhalten', flush=True)
            site_used = usage(ROOT / d)
            total_used = usage(ROOT)
            free = shutil.disk_usage(ROOT).free
            remaining = max(0, free - options.get('reserve_gb', 50) * GIB - SAFETY)
            if options.get('total_limit_gb', 40):
                remaining = min(remaining, max(0, options.get('total_limit_gb', 40) * GIB - total_used))
            if s.get('limit_gb', 0):
                remaining = min(remaining, max(0, s['limit_gb'] * GIB - site_used))
            print(f'{d}: belegt {site_used / GIB:.2f} GiB; insgesamt {total_used / GIB:.2f} GiB; frei {free / GIB:.2f} GiB; rechnerisch verfügbar {remaining / GIB:.2f} GiB', flush=True)
        time.sleep(max(0, options['interval'] - (time.monotonic() - started)))
    raise SystemExit(server.returncode or 1)

if __name__ == '__main__':
    main()
