import importlib.util
import io
import tarfile
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('sync', Path(__file__).parents[1] / 'webhosting' / 'sync.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class SyncTests(unittest.TestCase):
    def test_proxy_requires_authenticated_tunnel_for_forwarded_address(self):
        site = {'domain': 'example.org', 'addon_hostname': 'local-node-web-runtime', 'port': 8080, 'tls_server_name': 'runtime1.internal'}
        self.assertNotIn('real_ip_header', m.proxy_config(site)[1])
        config = m.proxy_config(site, integrated=True)[1]
        self.assertIn('listen 127.0.0.1:8080', config)
        self.assertIn('set_real_ip_from 127.0.0.1;', config)
        self.assertIn('real_ip_header CF-Connecting-IP;', config)
        self.assertIn('if ($remote_addr = 127.0.0.1) { return 400; }', config)
        self.assertIn('proxy_ssl_verify on;', config)
        self.assertIn('proxy_ssl_name runtime1.internal;', config)
        self.assertIn('proxy_set_header X-Forwarded-For $remote_addr;', config)
        self.assertIn('proxy_set_header Forwarded "";', config)
        with self.assertRaises(ValueError):
            m.proxy_config(dict(site, trusted_tunnel_ip='192.0.2.10'))

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.repo = root / 'repo'
        self.repo.mkdir()
        subprocess.run(['git', 'init', '-q', '-b', 'main', str(self.repo)], check=True)
        subprocess.run(['git', '-C', str(self.repo), 'config', 'user.email', 'test@example.test'], check=True)
        subprocess.run(['git', '-C', str(self.repo), 'config', 'user.name', 'Test'], check=True)
        self.commit('eins')
        m.ROOT = root / 'sites'
        m.ROOT.mkdir()
        self.options = {'total_limit_gb': 1, 'reserve_gb': 0, 'download_timeout': 30}
        self.site = {'domain': 'example.org', 'repository': str(self.repo), 'branch': 'main', 'folder': '.'}

    def commit(self, value):
        (self.repo / 'index.html').write_text(value)
        subprocess.run(['git', '-C', str(self.repo), 'add', '.'], check=True)
        subprocess.run(['git', '-C', str(self.repo), 'commit', '-qm', value], check=True)

    def test_update_failure_and_limit_changes(self):
        m.sync(self.site, 'example.org', self.options)
        live = m.ROOT / 'example.org' / 'live' / 'index.html'
        self.assertEqual(live.read_text(), 'eins')
        self.commit('zwei')
        with self.assertRaises(RuntimeError):
            m.sync(self.site, 'example.org', dict(self.options, total_limit_gb=0.000000001))
        self.assertEqual(live.read_text(), 'eins')
        self.assertFalse(list((m.ROOT / 'example.org').glob('work-*')))
        m.sync(self.site, 'example.org', self.options)
        self.assertEqual(live.read_text(), 'zwei')
        m.sync(self.site, 'other.example.org', self.options)
        self.assertEqual((m.ROOT / 'other.example.org' / 'live' / 'index.html').read_text(), 'zwei')

    def test_reserve_and_lfs_failure(self):
        m.sync(self.site, 'example.org', self.options)
        live = m.ROOT / 'example.org' / 'live' / 'index.html'
        (self.repo / 'large.png').write_text('version https://git-lfs.github.com/spec/v1\noid sha256:0000\nsize 100\n')
        self.commit('zwei')
        with self.assertRaises(ValueError):
            m.sync(self.site, 'example.org', self.options)
        self.assertEqual(live.read_text(), 'eins')
        self.assertFalse(list((m.ROOT / 'example.org').glob('work-*')))
        with patch.object(m.shutil, 'disk_usage', return_value=type('Disk', (), {'free': 0})()):
            with self.assertRaises(RuntimeError):
                m.sync(self.site, 'example.org', self.options)
        self.assertEqual(live.read_text(), 'eins')

    def test_token_not_saved_in_checkout_or_cache(self):
        token = 'token-for-testing-only-123456'
        m.sync(dict(self.site, token=token), 'example.org', self.options)
        for path in m.ROOT.rglob('*'):
            if path.is_file() and not path.is_symlink():
                self.assertNotIn(token.encode(), path.read_bytes())
                self.assertNotIn(b'dG9rZW4tZm9yLXRlc3Rpbmctb25seS0xMjM0NTY=', path.read_bytes())

    def test_main_survives_successful_round(self):
        options_file = Path(self.tmp.name) / 'options.json'
        config_file = Path(self.tmp.name) / 'nginx.conf'
        options_file.write_text(json.dumps(dict(self.options, interval=30, sites=[dict(self.site, repository='https://github.com/u/r')])) )
        real_path = m.Path
        def paths(value):
            if value == '/tmp/webhosting-options.json':
                return options_file
            if value == '/tmp/webhosting.conf':
                return config_file
            return real_path(value)
        class Server:
            returncode = 0
            calls = 0
            def poll(self):
                self.calls += 1
                return None if self.calls == 1 else 0
        with patch.object(m, 'Path', side_effect=paths), patch.object(m.subprocess, 'Popen', return_value=Server()), patch.object(m, 'sync'), patch.object(m, 'validate', return_value='example.org'), patch.object(m.signal, 'signal'), patch.object(m.time, 'sleep'):
            with self.assertRaises(SystemExit):
                m.main()

    def test_running_git_is_killed_when_reserve_is_reached(self):
        class Process:
            pid = 123456
            def poll(self):
                return None
            def wait(self):
                pass
        with patch.object(m, 'check_space'), patch.object(m.subprocess, 'Popen', return_value=Process()), patch.object(m.shutil, 'disk_usage', return_value=type('Disk', (), {'free': 0})()), patch.object(m.os, 'killpg') as kill:
            with self.assertRaises(RuntimeError):
                m.git(['fetch'], '', self.options, m.ROOT)
            kill.assert_called_once_with(123456, m.signal.SIGKILL)

    def test_failed_fetch_removes_cache_and_preserves_live(self):
        m.sync(self.site, 'example.org', self.options)
        base = m.ROOT / 'example.org'
        live = base / 'live' / 'index.html'
        self.commit('zwei')
        real_git = m.git
        def failing_git(args, token, options, directory):
            if 'fetch' in args:
                cache = base / ('cache-' + m.identity_for(self.site))
                (cache / 'partial-pack').write_bytes(b'x' * 1024)
                raise RuntimeError('download interrupted')
            return real_git(args, token, options, directory)
        with patch.object(m, 'git', side_effect=failing_git):
            with self.assertRaises(RuntimeError):
                m.sync(self.site, 'example.org', self.options)
        self.assertEqual(live.read_text(), 'eins')
        self.assertFalse(list(base.glob('cache-*')))
        self.assertFalse(list(base.glob('work-*')))
        self.assertFalse(list(base.glob('dirty-*')))

    def test_archive_rejects_unsafe_entries(self):
        data = io.BytesIO()
        with tarfile.open(fileobj=data, mode='w') as archive:
            for name in ('index.html', '../escape.html', '/absolute.html', '.hidden.html'):
                info = tarfile.TarInfo(name)
                info.size = 2
                archive.addfile(info, io.BytesIO(b'ok'))
            info = tarfile.TarInfo('link.html')
            info.type = tarfile.SYMTYPE
            info.linkname = '/etc/passwd'
            archive.addfile(info)
        data.seek(0)
        class Process:
            stdout = data
            pid = 123456
            def wait(self): return 0
            def poll(self): return 0
        stage = Path(self.tmp.name) / 'stage'
        stage.mkdir()
        with patch.object(m.subprocess, 'Popen', return_value=Process()):
            m.extract_archive('cache', 'tree', stage, self.options, m.ROOT)
        self.assertEqual([p.name for p in stage.iterdir()], ['index.html'])
        self.assertFalse((Path(self.tmp.name) / 'escape.html').exists())

    def test_interrupted_cleanup_preserves_live(self):
        base = m.ROOT / 'example.org'
        base.mkdir()
        cache = base / 'cache-1234567890abcdef'
        cache.mkdir()
        (cache / 'partial').write_text('partial')
        (base / 'dirty-1234567890abcdef').touch()
        (base / 'work-interrupted').mkdir()
        release = base / ('a' * 40 + '-' + 'b' * 16)
        release.mkdir()
        (release / 'index.html').write_text('old')
        (base / 'live').symlink_to(release.name)
        m.cleanup_interrupted()
        self.assertEqual((base / 'live' / 'index.html').read_text(), 'old')
        self.assertFalse(cache.exists())
        self.assertFalse((base / 'work-interrupted').exists())
        self.assertFalse((base / 'dirty-1234567890abcdef').exists())

    def test_validation(self):
        good = dict(self.site, repository='https://github.com/user/repo.git')
        self.assertEqual(m.validate(good), 'example.org')
        for k, v in [('domain', 'bad;host'), ('folder', '../x'), ('repository', 'https://evil.test/repo'), ('branch', '../oops')]:
            with self.assertRaises(ValueError):
                m.validate(dict(good, **{k: v}))

    def test_proxy_validation_and_websocket_configuration(self):
        site = {'domain': 'App.Example.org', 'addon_hostname': '1234abcd-node-web-runtime', 'port': 8080, 'tls_server_name': 'runtime1.internal'}
        domain, conf = m.proxy_config(site)
        self.assertEqual(domain, 'app.example.org')
        self.assertIn('proxy_pass $upstream', conf)
        self.assertIn('proxy_set_header Upgrade $http_upgrade', conf)
        self.assertIn('proxy_set_header X-Forwarded-Proto http', conf)
        self.assertIn('proxy_set_header X-Forwarded-Proto $client_proto', m.proxy_config(site, integrated=True)[1])
        for key, value in [('domain', 'bad;host'), ('addon_hostname', 'supervisor'),
                           ('addon_hostname', '1234abcd-node;return-200'), ('port', 65536), ('port', True), ('tls_server_name', 'runtime1.internal; return 200')]:
            with self.assertRaises(ValueError):
                m.proxy_config(dict(site, **{key: value}))

    def test_proxy_rejects_duplicate_static_domain(self):
        options_file = Path(self.tmp.name) / 'proxy-options.json'
        options_file.write_text(json.dumps(dict(self.options, interval=30,
            sites=[dict(self.site, repository='https://github.com/u/r')],
            proxy_sites=[{'domain': 'example.org', 'addon_hostname': '1234abcd-node-web-runtime', 'port': 8080, 'tls_server_name': 'runtime1.internal'}])))
        real_path = m.Path
        def paths(value):
            return options_file if value == '/tmp/webhosting-options.json' else real_path(value)
        with patch.object(m, 'Path', side_effect=paths):
            with self.assertRaisesRegex(ValueError, 'Duplicate domains'):
                m.main()

if __name__ == '__main__':
    unittest.main()
