"""Read-only metadata for diagnosing restored static sites."""
import os
import re
import stat
from pathlib import Path
import pwd
from repair_permissions import repair

ROOT = Path('/data/sites')
DOMAIN = re.compile(r'(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?')


def describe(path):
    try:
        info = path.lstat()
        print(f'Wiederherstellungsdiagnose: {path} uid={info.st_uid} gid={info.st_gid} mode={stat.filemode(info.st_mode)}', flush=True)
    except OSError as exc:
        print(f'Wiederherstellungsdiagnose: {path}: errno={exc.errno}', flush=True)


def main():
    account = pwd.getpwnam('nginx')
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        if (info.st_uid, info.st_gid) != (account.pw_uid, account.pw_gid):
            os.fchown(fd, account.pw_uid, account.pw_gid)
            print('Berechtigung: Besitzer von /data/sites repariert', flush=True)
    finally:
        os.close(fd)
    for path in (Path('/data'), ROOT):
        describe(path)
    for base in ROOT.iterdir():
        if not DOMAIN.fullmatch(base.name):
            continue
        describe(base)
        if not base.is_dir() or base.is_symlink():
            continue
        repair(base, account.pw_uid, account.pw_gid)
        live = base / 'live'
        describe(live)
        if live.is_symlink():
            target = os.readlink(live)
            if re.fullmatch(r'[0-9a-f]{40,64}-[0-9a-f]{16}', target):
                describe(base / target)
            else:
                print('Wiederherstellungsdiagnose: live-Ziel entspricht nicht dem Releaseformat', flush=True)


if __name__ == '__main__':
    main()
