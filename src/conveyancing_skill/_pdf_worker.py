"""Private, one-shot structured parser worker; stdin is the immutable PDF snapshot."""
import json
import sys

from .engine import LegalReviewRequired
from .pdfplumber_adapter import MAX_FILE_BYTES, WORKER_MEMORY_BYTES, _extract_snapshot


def main():
    # Linux address-space limit is enforced by the kernel. macOS does not
    # reliably enforce RLIMIT_AS; the parent timeout and structural limits
    # still apply there (and on Windows).
    if sys.platform.startswith('linux'):
        import resource
        _, hard = resource.getrlimit(resource.RLIMIT_AS)
        cap = WORKER_MEMORY_BYTES if hard == resource.RLIM_INFINITY else min(hard, WORKER_MEMORY_BYTES)
        resource.setrlimit(resource.RLIMIT_AS, (cap, hard))
    try:
        data = sys.stdin.buffer.read(MAX_FILE_BYTES + 1)
        if len(data) > MAX_FILE_BYTES:
            raise LegalReviewRequired('Large files require controlled manual processing (40 MB limit)')
        doc = _extract_snapshot(data, '', int(sys.argv[1]), bool(int(sys.argv[2])))
        print(json.dumps(doc.to_dict(), allow_nan=False))
    except LegalReviewRequired as exc:
        print(json.dumps({'error': str(exc)}))
    except Exception:
        # Do not leak private document text from third-party exception messages.
        print(json.dumps({'error': 'PDF structured extraction failed; inspect original'}))


if __name__ == '__main__':
    main()
