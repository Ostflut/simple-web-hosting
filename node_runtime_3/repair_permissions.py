"""Repair private data using directory descriptors; never follow links or mounts."""
import os
import stat


def repair(path, uid, gid):
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    root = os.open(path, flags)
    device = os.fstat(root).st_dev
    def visit(fd, label):
        info = os.fstat(fd)
        if info.st_dev != device:
            raise RuntimeError(f'Fremdes Dateisystem: {label}')
        mode = stat.S_IMODE(info.st_mode)
        desired = mode | (0o700 if stat.S_ISDIR(info.st_mode) else 0o600)
        if (info.st_uid, info.st_gid) != (uid, gid):
            os.fchown(fd, uid, gid)
            print(f'Berechtigung: Besitzer repariert: {label}', flush=True)
        if mode != desired:
            os.fchmod(fd, desired)
            print(f'Berechtigung: Modus repariert: {label}', flush=True)
        if not stat.S_ISDIR(info.st_mode):
            return
        for name in os.listdir(fd):
            entry = os.stat(name, dir_fd=fd, follow_symlinks=False)
            if stat.S_ISLNK(entry.st_mode):
                continue
            if not (stat.S_ISDIR(entry.st_mode) or stat.S_ISREG(entry.st_mode)):
                raise RuntimeError(f'Nicht unterstützter Dateityp: {label}/{name}')
            if stat.S_ISREG(entry.st_mode) and entry.st_nlink != 1:
                raise RuntimeError(f'Datei mit mehreren Hardlinks: {label}/{name}')
            child = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK, dir_fd=fd)
            try:
                actual = os.fstat(child)
                if (entry.st_dev, entry.st_ino) != (actual.st_dev, actual.st_ino) or (stat.S_ISREG(actual.st_mode) and actual.st_nlink != 1):
                    raise RuntimeError(f'Datei während der Prüfung verändert: {label}/{name}')
                visit(child, f'{label}/{name}')
            finally:
                os.close(child)
    try:
        visit(root, str(path))
    finally:
        os.close(root)
