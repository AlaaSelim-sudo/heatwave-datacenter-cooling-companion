"""Download or verify the complete study release; never execute its contents."""
from pathlib import Path
import argparse, hashlib, json, os, urllib.request, zipfile
VERSION = 'rigor-v1-proofread-v3'
ASSET_NAME = 'heatwave_cooling_proofread_v3_public.zip'
ASSET_URL = 'https://github.com/AlaaSelim-sudo/heatwave-datacenter-cooling-companion/releases/download/rigor-v1-proofread-v3/heatwave_cooling_proofread_v3_public.zip'
EXPECTED_SHA256 = 'ec590a76f9502b04bffae87fa26dc6ad09134e811f04baa8830d7bdab9aa4a92'

def sha_file(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''): h.update(block)
    return h.hexdigest()

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive', type=Path, default=Path(ASSET_NAME))
    p.add_argument('--download', action='store_true')
    a = p.parse_args()
    if a.download and not a.archive.exists():
        pending = a.archive.with_name(a.archive.name+'.download')
        if pending.exists(): raise FileExistsError('A partial download already exists; inspect it before retrying.')
        request = urllib.request.Request(ASSET_URL, headers={'User-Agent': 'heatwave-companion-verifier/3'})
        with urllib.request.urlopen(request, timeout=90) as response, pending.open('xb') as target:
            for block in iter(lambda: response.read(1024*1024), b''): target.write(block)
        if sha_file(pending) != EXPECTED_SHA256:
            raise ValueError('Download SHA256 mismatch; partial file retained for inspection.')
        os.replace(pending, a.archive)
    if sha_file(a.archive) != EXPECTED_SHA256: raise ValueError('Archive SHA256 mismatch')
    with zipfile.ZipFile(a.archive) as z:
        if z.testzip() is not None: raise ValueError('ZIP CRC failed')
        manifest = json.loads(z.read('public_release_manifest.json'))
        if manifest['version'] != VERSION: raise ValueError('Release version mismatch')
        rows = manifest['files']; expected = {r['path'] for r in rows} | {'public_release_manifest.json'}
        if set(z.namelist()) != expected or len(z.namelist()) != len(expected): raise ValueError('Archive inventory mismatch')
        for row in rows:
            data=z.read(row['path'])
            if len(data)!=row['bytes'] or hashlib.sha256(data).hexdigest()!=row['sha256']:
                raise ValueError('Payload hash mismatch: '+row['path'])
    print(json.dumps({'all_passed': True, 'version': VERSION, 'payload_files_verified': len(rows),
        'archive_sha256': EXPECTED_SHA256, 'study_code_executed': False}))

if __name__ == '__main__': main()
