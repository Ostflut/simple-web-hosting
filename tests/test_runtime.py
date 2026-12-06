import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / 'node_runtime'))

spec = importlib.util.spec_from_file_location('runtime', Path(__file__).parents[1] / 'node_runtime' / 'manager.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class RuntimeDeployTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.options = {'repository': 'https://github.com/user/repo', 'branch': 'main', 'health_path': '/', 'token': 'secret'}
        self.rev = 'a' * 40
        self.old = self.root / ('release-' + self.rev + '-1')
        self.old.mkdir()
        (self.old / 'index').write_text('previous')
        (self.root / 'current').write_text(self.old.name)
        self.current = (self.rev, self.old, m.PORTS[0])
        self.proc = SimpleNamespace(poll=lambda: None)
        self.patches = [patch.object(m, 'ROOT', self.root), patch.object(m, 'builder', SimpleNamespace(pw_uid=1, pw_gid=1)), patch.object(m.os, 'chown'), patch.object(m, 'command'), patch.object(m, 'stop'), patch.object(m, 'git', side_effect=self.git)]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)

    def git(self, args, token):
        if 'ls-remote' in args:
            return self.rev + '\trefs/heads/main'
        if 'clone' in args:
            stage = Path(args[-1])
            stage.mkdir()
            (stage / '.git').mkdir()
            (stage / 'package.json').write_text(json.dumps({'scripts': {'start': 'node server.js', 'build': 'next build'}}))
            (stage / 'package-lock.json').write_text('{}')
            return ''
        return self.rev

    def test_failed_candidate_keeps_live_release_and_state(self):
        self.rev = 'b' * 40
        with patch.object(m, 'launch', side_effect=RuntimeError('unhealthy')), patch.object(m, 'switch') as switch:
            with self.assertRaises(RuntimeError):
                m.deploy(self.options, {}, self.current, self.proc, object())
        self.assertEqual((self.old / 'index').read_text(), 'previous')
        self.assertEqual((self.root / 'current').read_text(), self.old.name)
        switch.assert_not_called()

    def test_success_switches_then_retains_new_state(self):
        self.rev = 'b' * 40
        candidate = object()
        with patch.object(m, 'launch', return_value=candidate), patch.object(m, 'switch', return_value='proxy'):
            current, running, proxy = m.deploy(self.options, {}, self.current, self.proc, object())
        self.assertEqual(current[0], self.rev)
        self.assertEqual(current[2], m.PORTS[1])
        self.assertIs(running, candidate)
        self.assertEqual(proxy, 'proxy')
        self.assertEqual((self.root / 'current').read_text(), current[1].name)
        self.assertFalse(self.old.exists())
        self.assertEqual(current[1].stat().st_mode & 0o222, 0)
        self.assertEqual([call.args[2]['NODE_ENV'] for call in m.command.call_args_list], ['development', 'production'])

    def test_explicit_build_environment_excludes_runtime_secrets(self):
        self.rev = 'b' * 40
        options = dict(self.options, build_environment='PUBLIC_VALUE')
        env = {'PUBLIC_VALUE': 'ok', 'SECRET': 'secret'}
        with patch.object(m, 'launch', return_value=object()), patch.object(m, 'switch', return_value='proxy'):
            m.deploy(options, env, self.current, self.proc, object())
        for call in m.command.call_args_list:
            self.assertEqual(call.args[2]['PUBLIC_VALUE'], 'ok')
            self.assertNotIn('SECRET', call.args[2])

    def test_state_write_failure_switches_back_to_previous_port(self):
        self.rev = 'b' * 40
        with patch.object(m, 'launch', return_value=object()), patch.object(m, 'switch', return_value='proxy') as switch, patch.object(Path, 'replace', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                m.deploy(self.options, {}, self.current, self.proc, object())
        self.assertEqual([call.args[0] for call in switch.call_args_list], [m.PORTS[1], m.PORTS[0]])
        self.assertEqual((self.root / 'current').read_text(), self.old.name)
        self.assertEqual((self.old / 'index').read_text(), 'previous')

    def test_runtime_environment_is_not_inherited(self):
        env = m.app_env({'EXAMPLE': 'ok'}, 3101)
        self.assertEqual(env['EXAMPLE'], 'ok')
        self.assertNotIn('SUPERVISOR_TOKEN', env)
        self.assertNotIn('GIT_CONFIG_VALUE_2', env)
        with self.assertRaises(ValueError):
            m.validate(dict(self.options, environment=['PORT=1']))

    def test_nginx_configuration_rejects_untrusted_run_directory(self):
        run = self.root / 'run'
        run.mkdir()
        with patch.object(m, 'RUNDIR', run), patch.object(Path, 'lstat', return_value=SimpleNamespace(st_uid=0, st_mode=0o40777)), patch.object(m.subprocess, 'run') as command:
            with self.assertRaisesRegex(RuntimeError, 'Laufzeitverzeichnis'):
                m.switch(3101, None)
            command.assert_not_called()
        self.assertFalse((run / 'nginx.conf').exists())
        self.assertIn('pid /run/node-runtime/nginx.pid;', m.nginx_config(3101))

    def test_proxy_requires_client_certificate_and_replaces_proxy_headers(self):
        config = m.nginx_config(3101)
        self.assertIn('listen 8080 ssl;', config)
        self.assertIn('ssl_verify_client on;', config)
        self.assertIn('proxy_set_header X-Runtime-Proxy-Token ' + m.PROXY_TOKEN + ';', config)
        self.assertIn('proxy_set_header X-Forwarded-For $http_x_forwarded_for;', config)
        self.assertNotIn('$proxy_add_x_forwarded_for', config)
        self.assertIn('proxy_set_header Forwarded "";', config)

    def test_release_modes_and_symlink(self):
        self.rev = 'c' * 40
        external = self.root / 'external'
        external.write_text('untouched')
        external.chmod(0o600)
        original_git = self.git
        def clone_with_modes(args, token):
            result = original_git(args, token)
            if 'clone' in args:
                stage = Path(args[-1])
                for name, mode in [('owner', 0o700), ('mixed', 0o744), ('plain', 0o600)]:
                    file = stage / name
                    file.write_text('test')
                    file.chmod(mode)
                (stage / 'link').symlink_to(external)
            return result
        old_mask = os.umask(0o077)
        try:
            with patch.object(m, 'git', side_effect=clone_with_modes), patch.object(m, 'launch', return_value=object()), patch.object(m, 'switch', return_value='proxy'):
                current, _, _ = m.deploy(self.options, {}, self.current, self.proc, object())
            for name, expected in [('owner', 0o555), ('mixed', 0o555), ('plain', 0o444)]:
                self.assertEqual((current[1] / name).stat().st_mode & 0o777, expected)
            self.assertTrue((current[1] / 'link').is_symlink())
            self.assertEqual(external.stat().st_mode & 0o777, 0o600)
        finally:
            os.umask(old_mask)

class CleanupTests(unittest.TestCase):
    def test_cleanup_requires_valid_current(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(m, 'ROOT', Path(temp)):
            root = Path(temp)
            keep = root / ('release-' + 'a' * 40 + '-1')
            old = root / ('release-' + 'b' * 40 + '-2')
            keep.mkdir(); old.mkdir()
            (root / 'current').write_text('invalid')
            m.cleanup_releases()
            self.assertTrue(old.exists())
            (root / 'current').write_text(keep.name)
            m.cleanup_releases()
            self.assertTrue(keep.exists())
            self.assertFalse(old.exists())


if __name__ == '__main__':
    unittest.main()
