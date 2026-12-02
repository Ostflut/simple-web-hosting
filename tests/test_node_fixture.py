"""Exercise the test application's login, SQLite data, upload and restart."""
import http.client
import os
import socket
import subprocess
import tempfile
import time
import unittest
from pathlib import Path


class NodeFixtureTest(unittest.TestCase):
    def test_persistence(self):
        fixture = Path(__file__).parent / 'fixtures' / 'node-app'
        with tempfile.TemporaryDirectory() as data, socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
            sock.close()
            env = dict(os.environ, DATA_DIR=data, PORT=str(port), TEST_PASSWORD='test-secret')
            def start():
                process = subprocess.Popen(['node', 'server.js'], cwd=fixture, env=env,
                                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self.addCleanup(lambda: process.poll() is None and process.kill())
                for _ in range(100):
                    try:
                        if request('GET', '/health')[0] == 200:
                            return process
                    except OSError:
                        time.sleep(.05)
                self.fail('fixture did not start')
            def request(method, url, body=None, headers=None):
                conn = http.client.HTTPConnection('127.0.0.1', port, timeout=1)
                try:
                    conn.request(method, url, body=body, headers=headers or {})
                    res = conn.getresponse()
                    return res.status, res.read(), res.getheader('Set-Cookie')
                finally:
                    conn.close()
            process = start()
            self.assertEqual(request('GET', '/api/visits')[0], 403)
            self.assertEqual(request('POST', '/login', 'wrong')[0], 403)
            cookie = request('POST', '/login', 'test-secret')[2].split(';')[0]
            auth = {'Cookie': cookie}
            self.assertEqual(request('GET', '/api/visits', headers=auth)[1], b'1')
            self.assertEqual(request('POST', '/upload', b'hello', auth)[0], 200)
            process.terminate(); process.wait(timeout=5)
            process = start()
            cookie = request('POST', '/login', 'test-secret')[2].split(';')[0]
            auth = {'Cookie': cookie}
            self.assertEqual(request('GET', '/api/visits', headers=auth)[1], b'2')
            self.assertEqual(request('GET', '/upload', headers=auth)[1], b'hello')
            process.terminate(); process.wait(timeout=5)


if __name__ == '__main__':
    unittest.main()
