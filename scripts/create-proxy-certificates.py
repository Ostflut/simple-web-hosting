"""Create a private CA and separate proxy identities on a trusted POSIX machine."""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys


def main():
    if os.name != 'posix' or len(sys.argv) != 2:
        raise SystemExit('Auf einem vertrauenswürdigen POSIX-System ausführen: python3 create-proxy-certificates.py NEUES_VERZEICHNIS')
    os.umask(0o077)
    out = Path(sys.argv[1])
    out.mkdir(mode=0o700)

    def run(*args):
        subprocess.run(['openssl', *args], cwd=out, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    run('req', '-x509', '-newkey', 'ec', '-pkeyopt', 'ec_paramgen_curve:prime256v1', '-nodes', '-keyout', 'ca.key', '-out', 'ca.pem', '-days', '825', '-subj', '/CN=HAOS Proxy CA', '-addext', 'basicConstraints=critical,CA:TRUE', '-addext', 'keyUsage=critical,keyCertSign,cRLSign')
    ca = (out / 'ca.pem').read_text()
    for name in ('hosting', 'runtime1', 'runtime2', 'runtime3', 'runtime4'):
        client = name == 'hosting'
        run('req', '-new', '-newkey', 'ec', '-pkeyopt', 'ec_paramgen_curve:prime256v1', '-nodes', '-keyout', name + '.key', '-out', name + '.csr', '-subj', '/CN=' + ('hosting' if client else name + '.internal'))
        ext = out / (name + '.ext')
        ext.write_text('basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\nextendedKeyUsage=' + ('clientAuth' if client else 'serverAuth') + '\n' + ('' if client else 'subjectAltName=DNS:' + name + '.internal\n'))
        run('x509', '-req', '-in', name + '.csr', '-CA', 'ca.pem', '-CAkey', 'ca.key', '-CAcreateserial', '-out', name + '.pem', '-days', '365', '-sha256', '-extfile', name + '.ext')
        bundle = {key: value for key, value in [('ca', ca), ('cert', (out / (name + '.pem')).read_text()), ('key', (out / (name + '.key')).read_text())]}
        (out / (name + '.bundle')).write_text(base64.b64encode(json.dumps(bundle).encode()).decode() + '\n')
        (out / (name + '.csr')).unlink()
        ext.unlink()
    print('Fertig. Verzeichnis und Backups vertraulich aufbewahren:', out)


if __name__ == '__main__':
    main()
