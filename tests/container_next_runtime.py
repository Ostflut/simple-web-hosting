"""Run inside the runtime image, mounting the Next fixture at /fixture."""
import http.client
import os
import pwd
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
sys.path.insert(0, '/opt')
import manager as m

os.umask(0o077)
m.user, m.builder = pwd.getpwnam('webapp'), pwd.getpwnam('webbuild')
Path('/data').mkdir(exist_ok=True)
os.chmod('/data', 0o711)
m.ROOT.mkdir(mode=0o711)
os.chmod(m.ROOT, 0o711)
m.APPDATA.mkdir(mode=0o700)
os.chown(m.APPDATA, m.user.pw_uid, m.user.pw_gid)
shutil.copytree('/fixture', '/tmp/repo', ignore=shutil.ignore_patterns('node_modules', '.next'))
def git(*args):
 return subprocess.check_output(['git', '-C', '/tmp/repo', *args], text=True).strip()
git('init', '-q', '-b', 'main'); git('config', 'user.email', 'test@example.test'); git('config', 'user.name', 'Test')
def commit(message):
 git('add', '.'); git('commit', '-qm', message)
commit('first')
original_git = m.git
m.git = lambda args, token: original_git(['/tmp/repo' if x == 'https://github.com/test/repo' else x for x in args], token)
original_command = m.command
def command_with_modes(args, cwd, env, timeout):
 original_command(args, cwd, env, timeout)
 if args[:3] == ['npm', 'run', 'build']:
  subprocess.run(['/bin/sh', '-c', 'touch mode700 mode744 plain; chmod 700 mode700; chmod 744 mode744; chmod 600 plain; ln -s mode700 binlink'], cwd=cwd, env=env, preexec_fn=lambda: m.drop(m.builder), check=True)
m.command = command_with_modes
options = {'repository': 'https://github.com/test/repo', 'branch': 'main', 'health_path': '/api/health'}
env = {'TEST_PASSWORD': 'test-only', 'SESSION_SECRET': 'test-only-secret', 'NEXT_TELEMETRY_DISABLED': '1'}
for key in ('HTTP_PROXY', 'HTTPS_PROXY', 'NO_PROXY', 'NODE_EXTRA_CA_CERTS'):
 if key in os.environ: env[key] = os.environ[key]
def request(method, path, body=None, headers=None):
 conn = http.client.HTTPConnection('127.0.0.1', 8080, timeout=10)
 conn.request(method, path, body, headers or {})
 response = conn.getresponse(); result = response.status, response.read(), response.getheader('Set-Cookie'); conn.close(); return result
current = app = proxy = None
try:
 current, app, proxy = m.deploy(options, env, current, app, proxy)
 executable = current[1] / 'node_modules/.bin/next'
 assert executable.is_symlink() and executable.resolve().stat().st_mode & 0o777 == 0o555
 assert subprocess.run([str(executable), '--version'], cwd=current[1], preexec_fn=lambda: m.drop(m.user), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
 assert m.user.pw_uid != m.builder.pw_uid
 for name, mode in [('mode700', 0o555), ('mode744', 0o555), ('plain', 0o444)]:
  assert (current[1] / name).stat().st_mode & 0o777 == mode
 assert (current[1] / 'binlink').is_symlink()
 for attempt in range(50):
  try:
   if request('GET', '/api/health')[0] == 200: break
  except OSError: time.sleep(.1)
 else: raise RuntimeError('NGINX did not start')
 status, _, cookie = request('POST', '/api/login', 'password=test-only', {'Content-Type': 'application/x-www-form-urlencoded'})
 assert status == 303
 auth = {'Cookie': cookie.split(';')[0]}
 status, page, _ = request('GET', '/dashboard', headers=auth)
 assert status == 200 and re.search(rb'Besuche:.*?1', page), (status, page[:2000])
 body = b'--BOUND\r\nContent-Disposition: form-data; name="file"; filename="test.txt"\r\nContent-Type: text/plain\r\n\r\nhello\r\n--BOUND--\r\n'
 assert request('POST', '/api/upload', body, dict(auth, **{'Content-Type':'multipart/form-data; boundary=BOUND'}))[0] == 200
 (Path('/tmp/repo') / 'app/page.js').write_text("export default function Home() { return <h1>Updated</h1> }\n")
 commit('update')
 current, app, proxy = m.deploy(options, env, current, app, proxy)
 assert b'Updated' in request('GET', '/')[1]
 status, page, _ = request('GET', '/dashboard', headers=auth)
 assert status == 200 and re.search(rb'Besuche:.*?2', page), (status, page[:2000])
 assert (m.APPDATA / 'upload.bin').read_bytes() == b'hello'
 print('Next runtime: login, SQLite, upload and successful update persisted: OK')
finally:
 m.stop(app)
 if proxy: proxy.terminate(); proxy.wait()
