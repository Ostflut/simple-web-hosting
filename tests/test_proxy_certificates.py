import base64
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('certificates', Path(__file__).parents[1] / 'scripts/create-proxy-certificates.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class CertificateTests(unittest.TestCase):
    def test_separate_identities_and_certificate_purposes(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / 'certs'
            fake_os = SimpleNamespace(name='posix', umask=lambda _: None)
            with patch.object(m, 'os', fake_os), patch.object(sys, 'argv', ['create-proxy-certificates.py', str(target)]):
                m.main()
            bundles = [json.loads(base64.b64decode((target / (name + '.bundle')).read_text())) for name in ('hosting', 'runtime1', 'runtime2', 'runtime3', 'runtime4')]
            self.assertEqual(len({bundle['key'] for bundle in bundles}), 5)
            self.assertEqual(len({bundle['ca'] for bundle in bundles}), 1)
            def verify(purpose, name):
                return subprocess.run(['openssl', 'verify', '-purpose', purpose, '-CAfile', str(target / 'ca.pem'), str(target / (name + '.pem'))], capture_output=True).returncode
            self.assertEqual(verify('sslclient', 'hosting'), 0)
            self.assertEqual(verify('sslserver', 'runtime1'), 0)
            self.assertNotEqual(verify('sslclient', 'runtime1'), 0)
            self.assertNotEqual(verify('sslserver', 'hosting'), 0)
            def hostname(name):
                return subprocess.run(['openssl', 'verify', '-verify_hostname', name, '-CAfile', str(target / 'ca.pem'), str(target / 'runtime1.pem')], capture_output=True).returncode
            self.assertEqual(hostname('runtime1.internal'), 0)
            self.assertNotEqual(hostname('runtime2.internal'), 0)


if __name__ == '__main__':
    unittest.main()
