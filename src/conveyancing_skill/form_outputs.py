"""Restrictive, staged publication for supervised Land Registry review outputs."""
import json
import os
from pathlib import Path
import shutil
import stat
from tempfile import mkdtemp


def safe_output(path):
    """Require a private output parent and refuse Git worktrees irrespective of input flags."""
    if os.name != "posix":
        raise ValueError("Automatic matter output requires a POSIX private directory; use an approved manual workflow")
    raw = Path(path).absolute()
    # Refuse aliases, including symlinked ancestors that could hide the checkout context.
    if any(part.is_symlink() for part in (raw, *raw.parents)):
        raise ValueError("Use a non-symlink output path in approved private storage")
    if ".." in raw.parts:
        raise ValueError("Use a normalised output path in approved private storage")
    for parent in raw.parents:
        marker = parent / ".git"
        if marker.is_file() or (marker.is_dir() and (marker / "HEAD").is_file()) or (
            (parent / "HEAD").is_file() and (parent / "objects").is_dir() and (parent / "refs").is_dir()
        ):
            raise ValueError("Use approved private matter storage outside the Git checkout")
        info = parent.stat()
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError("The output path must have an existing directory parent")
        # Sticky shared directories such as /tmp are allowed as ancestors:
        # other accounts cannot replace an entry owned by this user.
        if info.st_mode & 0o022 and not info.st_mode & stat.S_ISVTX:
            raise ValueError("Use an output path protected from writes by other accounts")
    nearest = raw.parent.stat()
    if nearest.st_uid != os.geteuid() or nearest.st_mode & 0o077:
        raise ValueError("Use an owner-only output directory (chmod 700)")
    if raw.exists():
        raise ValueError("Choose a new output path")
    return raw


def _write(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def publish(output, report, document=None):
    """Commit a complete JSON file, or a complete paired directory, in one filesystem step."""
    output = safe_output(output)
    stage = Path(mkdtemp(prefix=".hmlr-pending-", dir=output.parent))
    try:
        log = stage / "evidence-log.json"
        _write(log, (json.dumps(report, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
        if document is None:
            os.link(log, output)  # Atomic, exclusively creates the final name.
        else:
            _write(stage / "review.docx", document)
            safe_output(output)
            # Both artifacts become visible together. The existing parent is private,
            # and a concurrent successful publication would be a non-empty directory.
            stage.rename(output)
    finally:
        if stage.exists():
            shutil.rmtree(stage)
