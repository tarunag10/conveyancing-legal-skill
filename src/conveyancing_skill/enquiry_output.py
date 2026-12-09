"""Owner-only, race-resistant publication of an entire enquiry revision."""
from contextlib import contextmanager
import ctypes
import errno
import os
from pathlib import Path
import secrets
import stat
import sys


def _bind(lib, name, argtypes, result):
    function = getattr(lib, name, None)
    if not function:
        raise ValueError("Required private publication primitive is unavailable")
    function.argtypes = argtypes
    function.restype = result
    return function


def _darwin_acl_checker(lib):
    # Apple Libc <sys/acl.h>: ACL_TYPE_EXTENDED, FIRST/NEXT, EXTENDED_DENY.
    integer, pointer = ctypes.c_int, ctypes.c_void_p
    get_acl = _bind(lib, "acl_get_fd_np", (integer, integer), pointer)
    get_entry = _bind(lib, "acl_get_entry", (pointer, integer, ctypes.POINTER(pointer)), integer)
    get_tag = _bind(lib, "acl_get_tag_type", (pointer, ctypes.POINTER(integer)), integer)
    free_acl = _bind(lib, "acl_free", (pointer,), integer)

    def check(fd):
        acl = get_acl(fd, 0x100)
        if acl is None:
            if ctypes.get_errno() == errno.ENOENT:  # No extended ACL.
                return
            raise ValueError("macOS access control could not be verified")
        if acl in (1, -1, pointer(-1).value):
            raise ValueError("Unexpected macOS access-control response")
        try:
            entry, tag = pointer(), integer()
            selector = 0
            for _ in range(129):  # Apple's ACL_MAX_ENTRIES is 128.
                if get_entry(acl, selector, ctypes.byref(entry)) != 0:
                    if ctypes.get_errno() == errno.EINVAL:  # No further ACEs.
                        return
                    raise ValueError("macOS access control could not be verified")
                if get_tag(entry, ctypes.byref(tag)) != 0 or tag.value != 2:
                    raise ValueError("Use an output location without access-granting macOS ACL entries")
                selector = -1
            raise ValueError("Unexpected macOS access-control response")
        finally:
            free_acl(acl)

    return check


def _platform_controls():
    # No mode-only fallback on Windows; Windows ACLs require another implementation.
    if sys.platform not in {"linux", "darwin"}:
        raise ValueError("Private enquiry publication needs supported macOS or Linux storage, such as WSL on a Linux filesystem")
    lib = ctypes.CDLL(None, use_errno=True)
    mac = sys.platform == "darwin"
    # Linux RENAME_NOREPLACE or Darwin RENAME_EXCL (Apple XNU <sys/stdio.h>).
    rename = _bind(lib, "renameatx_np" if mac else "renameat2",
                   (ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint),
                   ctypes.c_int)
    return rename, (4 if mac else 1), (_darwin_acl_checker(lib) if mac else lambda fd: None)


def _directory(path, parent=None):
    return os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=parent)


def _identity(info):
    return info.st_dev, info.st_ino


def _is_checkout(directory):
    try:
        git_info = os.stat(".git", dir_fd=directory, follow_symlinks=False)
    except FileNotFoundError:
        return False
    if not stat.S_ISDIR(git_info.st_mode):
        # Worktrees use a .git indirection file. Do not follow links either.
        return True
    git_dir = _directory(".git", directory)
    try:
        os.stat("HEAD", dir_fd=git_dir, follow_symlinks=False)
    except FileNotFoundError:
        return False
    finally:
        os.close(git_dir)
    return True


def _guard_parent(path, check_acl):
    """Walk absolute path without following links; keep the trusted parent open."""
    current = _directory(path.anchor)
    try:
        owner = os.geteuid()
        for component in (*path.parts[1:], None):
            info = os.fstat(current)
            check_acl(current)
            if info.st_uid not in {0, owner} or (info.st_mode & 0o022 and not info.st_mode & stat.S_ISVTX):
                raise ValueError("Output ancestors must be protected from other users")
            if _is_checkout(current):
                raise ValueError("Keep generated revisions outside Git checkouts")
            if component is None:
                if info.st_uid != owner or info.st_mode & 0o077:
                    raise ValueError("Use an existing owner-only output parent (mode 0700)")
                return current
            child = _directory(component, current)
            os.close(current)
            current = child
    except BaseException:
        os.close(current)
        raise


@contextmanager
def private_revision(output):
    """Yield an exclusive binary-file opener and publish the complete revision."""
    publish, exclusive_flag, check_acl = _platform_controls()
    requested = Path(output)
    if requested.name in {"", ".", ".."} or ".." in requested.parts:
        raise ValueError("Use a named revision directory without parent traversals")
    output = Path(os.path.abspath(requested))
    parent = _guard_parent(output.parent, check_acl)
    staged_name = ".enquiry-stage-" + secrets.token_hex(12)
    stage = None
    created = moved = False
    filenames = set()
    try:
        try:
            os.stat(output.name, dir_fd=parent, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise FileExistsError("Revision directory already exists")
        os.mkdir(staged_name, mode=0o700, dir_fd=parent)
        created = True
        stage = _directory(staged_name, parent)
        identity = _identity(os.fstat(stage))
        os.fchmod(stage, 0o700)
        check_acl(stage)

        @contextmanager
        def open_file(name):
            if not isinstance(name, str) or Path(name).name != name or name in {"", ".", ".."}:
                raise ValueError("Revision files must be simple filenames")
            fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=stage)
            filenames.add(name)
            with os.fdopen(fd, "wb") as file:
                file_status = os.fstat(file.fileno())
                check_acl(file.fileno())
                if file_status.st_uid != os.geteuid() or file_status.st_mode & 0o077:
                    raise ValueError("Private output file permissions could not be verified")
                yield file
                file.flush()
                os.fsync(file.fileno())

        yield open_file
        # Never publish through a replaced parent or substitute staging entry.
        reopened = _guard_parent(output.parent, check_acl)
        try:
            if _identity(os.fstat(reopened)) != _identity(os.fstat(parent)):
                raise ValueError("Output parent changed while generating the revision")
            if _identity(os.stat(staged_name, dir_fd=parent, follow_symlinks=False)) != identity:
                raise ValueError("Staging directory changed while generating the revision")
            if sys.platform == "linux":
                os.fsync(stage)
            # Publish the directory in one non-replacing operation.
            if publish(parent, os.fsencode(staged_name), parent, os.fsencode(output.name), exclusive_flag) != 0:
                failure = ctypes.get_errno()
                if failure in (errno.ENOSYS, errno.EINVAL, errno.EOPNOTSUPP):
                    raise ValueError("This filesystem cannot publish a revision atomically")
                raise OSError(failure, os.strerror(failure))
            moved = True
        finally:
            os.close(reopened)
    finally:
        try:
            if created and not moved:
                if stage is not None:
                    for name in filenames:
                        try:
                            os.unlink(name, dir_fd=stage)
                        except FileNotFoundError:
                            pass
                try:
                    if stage is None or _identity(os.stat(staged_name, dir_fd=parent, follow_symlinks=False)) == identity:
                        os.rmdir(staged_name, dir_fd=parent)
                except FileNotFoundError:
                    pass
        finally:
            if stage is not None:
                os.close(stage)
            os.close(parent)
