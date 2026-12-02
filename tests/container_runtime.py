import sys, os, subprocess, shutil, json, urllib.request
sys.path.insert(0, '/opt')
import manager as m
from pathlib import Path
m.user = __import__('pwd').getpwnam('webapp')
m.builder = __import__('pwd').getpwnam('webbuild')
Path('/data').mkdir(exist_ok=True)
os.chmod('/data', 0o711)
Path('/data/options.json').write_text('private-token')
os.chmod('/data/options.json', 0o600)
m.ROOT.mkdir(mode=0o711)
m.APPDATA.mkdir(mode=0o700)
os.chown(m.APPDATA, m.user.pw_uid, m.user.pw_gid)
shutil.copytree('/fixture', '/tmp/repo')
subprocess.run(['git', 'init', '-q', '-b', 'main', '/tmp/repo'], check=True)
subprocess.run(['git', '-C', '/tmp/repo', 'config', 'user.email', 'test@example.test'], check=True)
subprocess.run(['git', '-C', '/tmp/repo', 'config', 'user.name', 'Test'], check=True)
def commit(msg):
 subprocess.run(['git', '-C', '/tmp/repo', 'add', '.'], check=True)
 subprocess.run(['git', '-C', '/tmp/repo', 'commit', '-qm', msg], check=True)
commit('first')
real = m.git
def local_git(args, token):
 args = ['/tmp/repo' if x == 'https://github.com/test/repo' else x for x in args]
 return real(args, token)
m.git = local_git
o={'repository':'https://github.com/test/repo','branch':'main','health_path':'/health'}
current = app = proxy = None
try:
 current, app, proxy = m.deploy(o, {'TEST_PASSWORD':'test-secret'}, current, app, proxy)
 assert urllib.request.urlopen('http://127.0.0.1:8080/health').read() == b'ok'
 check=subprocess.run(['su','-s','/bin/sh','webapp','-c','cat /data/options.json'],capture_output=True)
 assert check.returncode != 0
 original=current
 (Path('/tmp/repo')/'package.json').write_text('{"scripts":{"start":"exit 1"}}')
 commit('broken')
 try: m.deploy(o, {}, current, app, proxy)
 except RuntimeError: pass
 else: raise AssertionError('bad deployment accepted')
 assert app.poll() is None
 assert (m.ROOT/'current').read_text() == original[1].name
 assert urllib.request.urlopen('http://127.0.0.1:8080/health').read() == b'ok'
 print('E2E: deploy, proxy, token permissions, failed update: OK')
finally:
 m.stop(app)
 if proxy: proxy.terminate(); proxy.wait()
