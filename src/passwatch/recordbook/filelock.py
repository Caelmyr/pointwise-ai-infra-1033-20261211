from contextlib import contextmanager
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


def packed(document):
    return json.dumps(document, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode()


def identity(document):
    return sha256(packed(document)).hexdigest()


def _fetch(path):
    try:
        return json.loads(path.read_bytes())
    except FileNotFoundError:
        return {'version': 1, 'summaries': {}}


def _replace(path, document):
    scratch = None
    try:
        with NamedTemporaryFile('wb', dir=path.parent, delete=False) as stream:
            scratch = Path(stream.name)
            stream.write(packed(document))
            stream.write(b'\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(scratch, path)
        directory = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if scratch is not None:
            scratch.unlink(missing_ok=True)


@contextmanager
def register(path, writing=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_name = path.with_suffix('.lock')
    with lock_name.open('ab') as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX if writing else fcntl.LOCK_SH)
        document = _fetch(path)
        if document.get('version') != 1 or not isinstance(document.get('summaries'), dict):
            raise ValueError('unsupported recordbook format')
        yield document['summaries']
        if writing:
            _replace(path, document)