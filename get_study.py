"""Download the paper's data and complete source once, then reuse them.

Run: python get_study.py
Offline: python get_study.py --archive path/to/the/published/package.zip
The download is checked automatically; readers do not copy checksum strings.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import tempfile
import urllib.error
import urllib.request
import zipfile

REPO = Path(__file__).resolve().parent


def file_hash(path):
    """Read large files in small pieces."""
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def release_info():
    return json.loads((REPO / 'resources' / 'study_release.json').read_text(encoding='utf-8'))


def safe_name(name):
    """Release entries must stay below the folder chosen for extraction."""
    path = PurePosixPath(name)
    if path.is_absolute() or '..' in path.parts or '\\' in name or ':' in name or not path.parts:
        raise ValueError('The download contains an unsafe file path.')
    return path


def read_manifest(raw, info):
    if hashlib.sha256(raw).hexdigest() != info['manifest_sha256']:
        raise ValueError('The package manifest does not match the paper release.')
    manifest = json.loads(raw)
    if manifest['version'] != info['version'] or len(manifest['files']) != info['payload_files']:
        raise ValueError('The package is a different study version.')
    return manifest


def check_study(study, info):
    """Confirm that a reused download still contains the published files."""
    manifest = read_manifest((study / 'public_release_manifest.json').read_bytes(), info)
    for entry in manifest['files']:
        path = study.joinpath(*safe_name(entry['path']).parts)
        if not path.is_file() or path.stat().st_size != entry['bytes'] or file_hash(path) != entry['sha256']:
            raise ValueError('A downloaded study file is missing or changed: ' + entry['path'] +
                             '. Keep experiments in a separate folder; rename .study to keep your changes before downloading again.')
    return study


def download_archive(home, info):
    cache = home / '.downloads'
    cache.mkdir(parents=True, exist_ok=True)
    archive = cache / 'paper_study.zip'
    if archive.exists() and archive.stat().st_size == info['bytes'] and file_hash(archive) == info['sha256']:
        return archive
    print('Downloading the paper data and complete source (about 102 MB)...', flush=True)
    handle, temporary_name = tempfile.mkstemp(prefix='study-', suffix='.part', dir=cache)
    pending = Path(temporary_name)
    try:
        request = urllib.request.Request(info['url'], headers={'User-Agent': 'heatwave-study-learning-guide/1'})
        received = 0
        next_percent = 10
        with os.fdopen(handle, 'wb') as target, urllib.request.urlopen(request, timeout=90) as source:
            for block in iter(lambda: source.read(1024 * 1024), b''):
                received += len(block)
                if received > info['bytes']:
                    raise ValueError('The download is larger than the expected paper package.')
                target.write(block)
                percent = received * 100 // info['bytes']
                if percent >= next_percent:
                    print(f'  {min(percent, 100)}% downloaded', flush=True)
                    next_percent = (percent // 10 + 1) * 10
            target.flush()
            os.fsync(target.fileno())
        if received != info['bytes'] or file_hash(pending) != info['sha256']:
            raise ValueError('The download did not complete correctly. Please run the command again.')
        os.replace(pending, archive)
        return archive
    finally:
        # Only this function's own temporary file can be removed.
        if pending.exists():
            pending.unlink()


def get_study_root(root=None, download=True, archive=None):
    """Return a verified .study folder; root optionally selects its parent."""
    home = Path(root).resolve() if root is not None else REPO
    home.mkdir(parents=True, exist_ok=True)
    info = release_info()
    study = home / '.study'
    if study.exists():
        print('Checking the downloaded study files...', flush=True)
        return check_study(study, info)
    if archive is None:
        if not download:
            raise FileNotFoundError('Study files are not downloaded. Run python get_study.py first.')
        archive = download_archive(home, info)
    archive = Path(archive).resolve()
    if archive.stat().st_size != info['bytes'] or file_hash(archive) != info['sha256']:
        raise ValueError('Choose the complete paper package, rather than the Overleaf ZIP or GitHub source ZIP.')
    temporary = Path(tempfile.mkdtemp(prefix='.study-extract-', dir=home)).resolve()
    try:
        print('Checking and extracting the study files...', flush=True)
        with zipfile.ZipFile(archive) as source:
            manifest_raw = source.read('public_release_manifest.json')
            manifest = read_manifest(manifest_raw, info)
            entries = {entry['path']: entry for entry in manifest['files']}
            expected = set(entries) | {'public_release_manifest.json'}
            names = source.namelist()
            if len(names) != len(expected) or set(names) != expected:
                raise ValueError('The package contains unexpected or duplicate files.')
            for name in names:
                member = source.getinfo(name)
                if stat.S_ISLNK(member.external_attr >> 16):
                    raise ValueError('The package contains an unsupported symbolic link.')
                destination = temporary.joinpath(*safe_name(name).parts)
                destination.parent.mkdir(parents=True, exist_ok=True)
                digest = hashlib.sha256()
                size = 0
                with source.open(member) as incoming, destination.open('xb') as outgoing:
                    for block in iter(lambda: incoming.read(1024 * 1024), b''):
                        outgoing.write(block)
                        digest.update(block)
                        size += len(block)
                    outgoing.flush()
                    os.fsync(outgoing.fileno())
                if name in entries and (size != entries[name]['bytes'] or digest.hexdigest() != entries[name]['sha256']):
                    raise ValueError('A study file failed the download check: ' + name)
        temporary.rename(study)
    finally:
        # This directory was created here, is within home, and is never .study.
        if temporary.exists():
            assert temporary.parent == home and temporary.name.startswith('.study-extract-')
            shutil.rmtree(temporary)
    print('Ready. The paper data and complete source are in .study.', flush=True)
    return study


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, help='Use a complete package already downloaded, without network access.')
    args = parser.parse_args()
    try:
        get_study_root(archive=args.archive)
    except (OSError, ValueError, zipfile.BadZipFile, urllib.error.URLError) as error:
        parser.exit(1, f'Could not prepare the study: {error}\n')
    print('Next: python run_study.py results')


if __name__ == '__main__':
    main()
