import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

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
