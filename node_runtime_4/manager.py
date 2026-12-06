"""One trusted application per add-on. The manager owns credentials and releases."""
import base64
import json
import os
import pwd
import re
import secrets
import shutil
import signal
import stat
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from repair_permissions import repair

DATA = Path('/data')
ROOT = DATA / 'node-runtime'
APPDATA = DATA / 'app'
RUNDIR = Path('/run/node-runtime')
REPO = re.compile(r'https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:\.git)?')
ENVKEY = re.compile(r'[A-Za-z_][A-Za-z0-9_]*')
PORTS = (3101, 3102)
PROXY_TOKEN = secrets.token_hex(32)
user = pwd.getpwnam('webapp') if __name__ == '__main__' else None
builder = pwd.getpwnam('webbuild') if __name__ == '__main__' else None


def validate(o):
    if not REPO.fullmatch(o['repository']):
        raise ValueError('repository muss eine HTTPS-GitHub-URL sein')
    branch = o['branch']
    if not branch or branch.startswith('-') or subprocess.run(['git', 'check-ref-format', 'refs/heads/' + branch], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
        raise ValueError('Ungültiger Branch')
    path = o.get('health_path', '/')
    if not path.startswith('/') or any(c in path for c in '\r\n #'):
        raise ValueError('Ungültiger health_path')
    env = {}
    for entry in o.get('environment', []):
        key, sep, value = entry.partition('=')
        if not sep or not ENVKEY.fullmatch(key) or key in ('PATH', 'HOME', 'PORT', 'DATA_DIR', 'NODE_OPTIONS', 'LD_PRELOAD', 'LD_LIBRARY_PATH', 'RUNTIME_PROXY_TOKEN'):
            raise ValueError('Ungültige oder reservierte Umgebungsvariable')
        env[key] = value
    return env


def git(args, token):
    env = {'PATH': '/usr/bin:/bin', 'HOME': '/tmp', 'GIT_TERMINAL_PROMPT': '0',
           'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': '/dev/null',
           'GIT_CONFIG_COUNT': '3', 'GIT_CONFIG_KEY_0': 'http.followRedirects',
           'GIT_CONFIG_VALUE_0': 'false', 'GIT_CONFIG_KEY_1': 'credential.helper',
           'GIT_CONFIG_VALUE_1': '', 'GIT_CONFIG_KEY_2': 'http.extraHeader',
           'GIT_CONFIG_VALUE_2': ('Authorization: Basic ' + base64.b64encode(('x-access-token:' + token).encode()).decode()) if token else ''}
    try:
        return subprocess.check_output(['git', *args], env=env, stderr=subprocess.DEVNULL, timeout=300, text=True).strip()
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        raise RuntimeError('Git fehlgeschlagen: URL, Branch und Token prüfen') from None


def app_env(env, port):
    return dict(env, PATH='/usr/local/bin:/usr/bin:/bin', HOME=str(APPDATA), DATA_DIR=str(APPDATA), PORT=str(port), NODE_ENV='production')


def drop(account):
    os.setgroups([])
    os.setgid(account.pw_gid)
    os.setuid(account.pw_uid)


def command(args, cwd, env, timeout):
    proc = subprocess.Popen(args, cwd=cwd, env=env, preexec_fn=lambda: drop(builder), start_new_session=True)
    try:
        if proc.wait(timeout=timeout):
            raise RuntimeError('Build fehlgeschlagen')
    except subprocess.TimeoutExpired:
        raise RuntimeError('Build-Zeitlimit erreicht') from None
    finally:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait()


def stop(proc):
    if proc:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pass
        except ProcessLookupError:
            return
        finally:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def healthy(proc, port, path):
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            return False
        try:
            with urllib.request.build_opener(NoRedirect).open(f'http://127.0.0.1:{port}{path}', timeout=2) as response:
                if 200 <= response.status < 400:
                    return True
        except (OSError, urllib.error.URLError):
            pass
        time.sleep(1)
    return False


def launch(release, env, port, health_path):
    diagnose(release)
    proc = subprocess.Popen(['npm', 'start'], cwd=release, env=dict(app_env(env, port), RUNTIME_PROXY_TOKEN=PROXY_TOKEN), preexec_fn=lambda: drop(user), start_new_session=True)
    if not healthy(proc, port, health_path):
        code = proc.poll()
        stop(proc)
        if code is not None:
            raise RuntimeError(f'Startprozess beendet: Exit-Code {code}; Fehlerausgabe siehe oben')
        raise RuntimeError('HTTP-Healthcheck fehlgeschlagen: Prozess läuft, PORT und health_path prüfen')
    return proc


def diagnose(release):
    print(f'Diagnose: webbuild uid={builder.pw_uid} gid={builder.pw_gid}; webapp uid={user.pw_uid} gid={user.pw_gid}', flush=True)
    matches = []
    for line in Path('/proc/self/mountinfo').read_text().splitlines():
        fields = line.split()
        if '-' not in fields:
            continue
        mount = fields[4].replace('\\040', ' ').replace('\\011', '\t').replace('\\134', '\\')
        if str(DATA) == mount or str(DATA).startswith(mount.rstrip('/') + '/'):
            sep = fields.index('-')
            matches.append((len(mount), mount, fields[5], fields[sep + 3]))
    if matches:
        _, mount, options, superopts = max(matches)
        print(f'Diagnose: /data mount={mount} optionen={options} superoptionen={superopts} noexec={"noexec" in options.split(",")}', flush=True)
    else:
        print('Diagnose: /data Mount nicht ermittelt', flush=True)
    target = release / 'node_modules/.bin/next'
    try:
        resolved = target.resolve(strict=True)
    except (OSError, RuntimeError):
        resolved = None
    paths = list(reversed(release.parents)) + [release, release / 'node_modules', release / 'node_modules/.bin', target]
    if resolved:
        paths += list(reversed(resolved.parents)) + [resolved]
    for path in dict.fromkeys(paths):
        try:
            info = path.lstat()
            print(f'Diagnose: {path} uid={info.st_uid} gid={info.st_gid} mode={stat.filemode(info.st_mode)}', flush=True)
        except OSError as exc:
            print(f'Diagnose: {path}: {exc.strerror}', flush=True)
    print(f'Diagnose: next Ziel={resolved if resolved else "nicht vorhanden/auflösbar"}', flush=True)
    for path in dict.fromkeys(paths):
        result = subprocess.run(['/usr/bin/python3', '-c', 'import os,sys; p=sys.argv[1]; print("lesen=%s ausfuehren=%s" % (os.access(p,os.R_OK),os.access(p,os.X_OK)))', str(path)], preexec_fn=lambda: drop(user), capture_output=True, text=True, timeout=5)
        print(f'Diagnose: webapp {path}: {result.stdout.strip() or "Prüfung fehlgeschlagen"}', flush=True)
    if resolved:
        # Probe only version output, discard all program output to avoid logging secrets.
        probe_env = {'PATH': '/usr/bin:/bin', 'HOME': '/tmp'}
        for label, args in [('direkt', [str(target), '--version']), ('node', ['node', str(resolved), '--version'])]:
            try:
                result = subprocess.run(args, cwd=release, env=probe_env, preexec_fn=lambda: drop(user), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
                print(f'Diagnose: {label} Exit-Code={result.returncode}', flush=True)
            except OSError as exc:
                print(f'Diagnose: {label} Startfehler errno={exc.errno} {exc.strerror}', flush=True)
            except subprocess.TimeoutExpired:
                print(f'Diagnose: {label} Zeitlimit', flush=True)


def nginx_config(port):
    return f'''worker_processes 1;
pid /run/node-runtime/nginx.pid;
error_log stderr;
events {{ worker_connections 128; }}
http {{
  access_log off;
  client_body_temp_path /tmp/node-body;
  proxy_temp_path /tmp/node-proxy;
  map $http_upgrade $connection_upgrade {{ default upgrade; '' close; }}
  server {{
    listen 8080 ssl;
    ssl_certificate /run/node-runtime/tls/cert.pem;
    ssl_certificate_key /run/node-runtime/tls/key.pem;
    ssl_client_certificate /run/node-runtime/tls/ca.pem;
    ssl_verify_client on;
    client_max_body_size 32m;
    location / {{
      proxy_pass http://127.0.0.1:{port};
      proxy_http_version 1.1;
      proxy_set_header Host $host;
      proxy_set_header X-Runtime-Proxy-Token {PROXY_TOKEN};
      proxy_set_header X-Forwarded-For $http_x_forwarded_for;
      proxy_set_header X-Real-IP $http_x_real_ip;
      proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
      proxy_set_header Forwarded "";
      proxy_set_header X-Forwarded-Host "";
      proxy_set_header X-Forwarded-Port "";
      proxy_set_header CF-Connecting-IP "";
      proxy_set_header CF-Connecting-IPv6 "";
      proxy_set_header True-Client-IP "";
      proxy_set_header X-Client-IP "";
      proxy_set_header X-Forwarded-Ssl "";
      proxy_set_header Upgrade $http_upgrade;
      proxy_set_header Connection $connection_upgrade;
      proxy_read_timeout 300s;
    }}
  }}
}}
'''


def switch(port, running):
    # The application runs before the first switch.  Never let it pre-create
    # a symlink at a privileged configuration or PID path in shared /tmp.
    RUNDIR.mkdir(mode=0o700, exist_ok=True)
    info = RUNDIR.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o077:
        raise RuntimeError('Unsicheres NGINX-Laufzeitverzeichnis')
    config = RUNDIR / 'nginx.conf'
    previous = config.read_text() if config.exists() else None
    config.write_text(nginx_config(port))
    if subprocess.run(['nginx', '-t', '-c', str(config)], stdout=subprocess.DEVNULL).returncode:
        if previous is not None:
            config.write_text(previous)
        raise RuntimeError('NGINX-Konfiguration ungültig')
    if running:
        if subprocess.run(['nginx', '-s', 'reload', '-c', str(config)]).returncode:
            if previous is not None:
                config.write_text(previous)
            raise RuntimeError('NGINX-Reload fehlgeschlagen')
        return running
    return subprocess.Popen(['nginx', '-c', str(config), '-g', 'daemon off;'])


def deploy(o, env, current, running, proxy):
    ref = 'refs/heads/' + o['branch']
    revision = git(['ls-remote', '--exit-code', o['repository'], ref], o.get('token') or '').split()[0]
    if not re.fullmatch(r'[0-9a-f]{40,64}', revision):
        raise RuntimeError('Ungültige Git-Revision')
    if current and current[0] == revision and running and running.poll() is None:
        return current, running, proxy
    stage = ROOT / 'candidate'
    shutil.rmtree(stage, ignore_errors=True)
    candidate = None
    release = None
    committed = False
    try:
        git(['clone', '--quiet', '--depth=1', '--single-branch', '--branch', o['branch'], '--', o['repository'], str(stage)], o.get('token') or '')
        actual = git(['-C', str(stage), 'rev-parse', 'HEAD'], '')
        if actual != revision:
            raise RuntimeError('Branch während des Downloads geändert; erneuter Versuch folgt')
        shutil.rmtree(stage / '.git')
        package = json.loads((stage / 'package.json').read_text())
        if not (stage / 'package-lock.json').is_file() or 'start' not in package.get('scripts', {}):
            raise RuntimeError('package-lock.json und npm start sind erforderlich')
        for path, dirs, files in os.walk(stage, followlinks=False):
            os.chown(path, builder.pw_uid, builder.pw_gid, follow_symlinks=False)
            for name in dirs + files:
                os.chown(Path(path) / name, builder.pw_uid, builder.pw_gid, follow_symlinks=False)
        port = PORTS[1] if current and current[2] == PORTS[0] else PORTS[0]
        # npm ci needs development dependencies for framework builds.
        # An absent option retains legacy builds; '-' exposes no application
        # variables to install scripts or the build.
        build_vars = env
        if o.get('build_environment') is not None:
            spec = o['build_environment'].strip()
            names = [] if spec == '-' else [name.strip() for name in spec.split(',') if name.strip()]
            if any(name not in env for name in names):
                raise ValueError('Unbekannte Build-Umgebungsvariable')
            build_vars = {name: env[name] for name in names}
        buildenv = app_env(build_vars, port)
        buildenv['NODE_ENV'] = 'development'
        buildenv['HOME'] = str(stage)
        buildenv.pop('DATA_DIR')
        command(['npm', 'ci', '--no-audit', '--no-fund'], stage, buildenv, 1200)
        if 'build' in package.get('scripts', {}):
            buildenv = dict(buildenv, NODE_ENV='production')
            command(['npm', 'run', 'build'], stage, buildenv, 1200)
        # The app cannot rewrite its installed code; symlinks are never followed.
        for path, dirs, files in os.walk(stage, followlinks=False):
            for item in [Path(path), *(Path(path) / name for name in dirs + files)]:
                os.chown(item, 0, 0, follow_symlinks=False)
                if not item.is_symlink():
                    os.chmod(item, 0o555 if item.is_dir() or item.stat().st_mode & 0o111 else 0o444)
        release = ROOT / ('release-' + actual + '-' + str(time.time_ns()))
        stage.rename(release)
        candidate = launch(release, env, port, o.get('health_path', '/'))
        state_next = ROOT / 'current.next'
        state_next.write_text(release.name)
        proxy = switch(port, proxy)
        try:
            state_next.replace(ROOT / 'current')
        except OSError:
            if current:
                switch(current[2], proxy)
            elif proxy:
                proxy.terminate()
                proxy.wait()
            raise
        old = current
        current = (actual, release, port)
        committed = True
        stop(running)
        running = candidate
        candidate = None
        if old and old[1] != release:
            shutil.rmtree(old[1], ignore_errors=True)
        print('Veröffentlicht:', actual[:12], flush=True)
        return current, running, proxy
    finally:
        stop(candidate)
        if release is not None and not committed:
            shutil.rmtree(release, ignore_errors=True)
        shutil.rmtree(stage, ignore_errors=True)


def cleanup_releases():
    """Only remove abandoned releases when a valid current release is present."""
    state = ROOT / 'current'
    if not state.is_file() or state.is_symlink():
        return
    name = state.read_text().strip()
    if not re.fullmatch(r'release-[0-9a-f]{40,64}-[0-9]+', name):
        return
    current = ROOT / name
    if not current.is_dir() or current.is_symlink():
        return
    for path in ROOT.iterdir():
        if path.name != name and re.fullmatch(r'release-[0-9a-f]{40,64}-[0-9]+', path.name) and path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)


def main():
    os.umask(0o077)
    options = DATA / 'options.json'
    os.chmod(options, 0o600)
    os.chmod(DATA, 0o711)
    o = json.loads(options.read_text())
    try:
        tls = json.loads(base64.b64decode(o['proxy_tls'], validate=True))
        if set(tls) != {'ca', 'cert', 'key'} or any(not isinstance(value, str) or not value.startswith('-----BEGIN ') or len(value) > 16384 for value in tls.values()):
            raise ValueError()
    except (KeyError, ValueError, TypeError):
        raise RuntimeError('proxy_tls fehlt oder ist ungültig') from None
    RUNDIR.mkdir(mode=0o700, exist_ok=True)
    info = RUNDIR.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o077:
        raise RuntimeError('Unsicheres NGINX-Laufzeitverzeichnis')
    tlsdir = RUNDIR / 'tls'
    tlsdir.mkdir(mode=0o700, exist_ok=True)
    if tlsdir.is_symlink() or tlsdir.stat().st_uid != 0 or tlsdir.stat().st_mode & 0o077:
        raise RuntimeError('Unsicheres TLS-Verzeichnis')
    for name in ('ca', 'cert', 'key'):
        path = tlsdir / (name + '.pem')
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'w') as stream:
            stream.write(tls[name])
    env = validate(o)
    ROOT.mkdir(mode=0o711, exist_ok=True)
    os.chmod(ROOT, 0o711)
    APPDATA.mkdir(mode=0o700, exist_ok=True)
    repair(APPDATA, user.pw_uid, user.pw_gid)
    app_fd = os.open(APPDATA, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fchmod(app_fd, 0o700)
    finally:
        os.close(app_fd)
    current = running = proxy = None
    state = ROOT / 'current'
    if state.exists():
        name = state.read_text().strip()
        release = ROOT / name
        match = re.fullmatch(r'release-([0-9a-f]{40,64})-[0-9]+', name)
        if match and release.is_dir():
            rev = match.group(1)
            try:
                running = launch(release, env, PORTS[0], o.get('health_path', '/'))
                proxy = switch(PORTS[0], None)
                current = (rev, release, PORTS[0])
                cleanup_releases()
            except Exception as exc:
                stop(running)
                running = None
                print('Vorheriger Stand konnte nicht starten:', exc, flush=True)
    def quit_now(*_):
        raise SystemExit(0)
    signal.signal(signal.SIGTERM, quit_now)
    signal.signal(signal.SIGINT, quit_now)
    try:
        while True:
            try:
                if proxy and proxy.poll() is not None:
                    raise SystemExit('NGINX beendet')
                if current and (not running or running.poll() is not None):
                    stop(running)
                    running = launch(current[1], env, current[2], o.get('health_path', '/'))
                current, running, proxy = deploy(o, env, current, running, proxy)
            except Exception as exc:
                print('Update fehlgeschlagen:', exc, flush=True)
            time.sleep(o.get('interval', 300))
    finally:
        stop(running)
        if proxy:
            proxy.terminate()
            proxy.wait()


if __name__ == '__main__':
    main()
