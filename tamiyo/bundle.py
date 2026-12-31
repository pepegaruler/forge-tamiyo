#!/usr/bin/env python3
"""Packs the part of Forge that Tamiyo's Journal uses: rules engine, AI and card scripts, without images, music, adventure
mode and translations.

  bundle.py build FORGE OUT    FORGE is a built checkout (forge-gui-desktop packaged); writes OUT/engine and OUT/tamiyo-forge.tar.xz
  bundle.py check FORGE OUT    runs Check.java on the full Forge and on OUT/engine: the two must say the same
"""
import concurrent.futures
import glob
import hashlib
import os
import shutil
import subprocess
import sys
import tarfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
# Libraries only the interface and network play need. If Forge starts using one at startup, the check fails.
DROP = ('io/netty/', 'org/eclipse/jetty/', 'net/jpountz/', 'com/twelvemonkeys/', 'com/thoughtworks/', 'org/apfloat/',
        'win32', 'linux', 'darwin')
RES = ('ai', 'blockdata', 'cardsfolder', 'defaults', 'editions', 'formats', 'licenses', 'lists', 'tokenscripts')


def full_jar(forge):
    found = glob.glob(os.path.join(forge, 'forge-gui-desktop', 'target', '*-jar-with-dependencies.jar'))
    if len(found) != 1:
        raise SystemExit(f'Expected one jar with dependencies in forge-gui-desktop/target, found {len(found)}')
    return os.path.abspath(found[0])


def build(forge, out):
    engine = os.path.join(out, 'engine')
    os.makedirs(engine)
    seen = set()
    with zipfile.ZipFile(full_jar(forge)) as src, \
            zipfile.ZipFile(os.path.join(engine, 'tamiyo-forge.jar'), 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as dst:
        for i in src.infolist():
            if not i.is_dir() and i.filename not in seen and not i.filename.startswith(DROP):
                seen.add(i.filename)
                dst.writestr(zipfile.ZipInfo(i.filename), src.read(i), zipfile.ZIP_DEFLATED)
    res = os.path.join(forge, 'forge-gui', 'res')
    for d in RES:
        shutil.copytree(os.path.join(res, d), os.path.join(engine, 'res', d))
    os.makedirs(os.path.join(engine, 'res', 'languages'))
    shutil.copy(os.path.join(res, 'languages', 'en-US.properties'), os.path.join(engine, 'res', 'languages'))
    shutil.copy(os.path.join(forge, 'LICENSE'), os.path.join(engine, 'LICENSE.txt'))
    commit = subprocess.run(['git', '-C', forge, 'rev-parse', 'HEAD'], check=True, capture_output=True, text=True).stdout.strip()
    patches = sorted(os.path.basename(p) for p in glob.glob(os.path.join(HERE, 'patches', '*.patch')))
    with open(os.path.join(engine, 'SOURCE.txt'), 'w', encoding='utf-8') as f:
        f.write(f'Built from https://github.com/Card-Forge/forge at commit {commit}\n'
                f'Patches, in https://github.com/pepegaruler/forge-tamiyo under tamiyo/patches: {", ".join(patches) or "none"}\n'
                'Interface and network libraries, images, sounds and translations left out. License: GPL-3.0, see LICENSE.txt\n')

    def plain(t):       # the same input gives the same file
        t.mtime = t.uid = t.gid = 0
        t.uname = t.gname = ''
        t.mode = 0o755 if t.isdir() else 0o644
        return t
    archive = os.path.join(out, 'tamiyo-forge.tar.xz')
    with tarfile.open(archive, 'w:xz') as t:
        for name in sorted(os.listdir(engine)):
            t.add(os.path.join(engine, name), name, filter=plain)
    with open(archive, 'rb') as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    with open(archive + '.sha256', 'w', encoding='utf-8') as f:
        f.write(f'{digest}  tamiyo-forge.tar.xz\n')
    print(f'{os.path.getsize(archive) / 1e6:.1f} MB  {digest}')


def check(forge, out):
    work = os.path.abspath(os.path.join(out, 'check'))
    shutil.rmtree(work, ignore_errors=True)
    full, engine = os.path.join(work, 'full'), os.path.join(work, 'trimmed')
    os.makedirs(full)
    os.symlink(os.path.abspath(os.path.join(forge, 'forge-gui', 'res')), os.path.join(full, 'res'))
    # The trimmed engine is taken from the archive, so what is checked is what gets published.
    with tarfile.open(os.path.join(out, 'tamiyo-forge.tar.xz')) as t:
        t.extractall(engine)

    def run(case):
        home, jar = case
        with open(os.path.join(home, 'forge.profile.properties'), 'w', encoding='utf-8') as f:
            f.write(''.join(f'{k}={home}/{d}/\n' for k, d in (('userDir', 'user'), ('cacheDir', 'cache'))))
        subprocess.run(['javac', '-nowarn', '-cp', jar, '-d', os.path.join(home, 'classes'), os.path.join(HERE, 'Check.java')], check=True)
        p = subprocess.run(['java', '-Xmx2g', '-Djava.awt.headless=true', '-Dfile.encoding=UTF-8', '-cp', jar + os.pathsep + 'classes', 'Check'],
                           cwd=home, capture_output=True, text=True, encoding='utf-8', timeout=900)
        lines = [r for r in p.stdout.splitlines() if r.startswith('CHECK\t')]
        if p.returncode or not lines or lines[-1] != 'CHECK\tend':
            raise SystemExit(f'{home}: the check did not finish\n{p.stdout[-1500:]}\n{p.stderr[-3000:]}')
        return lines
    with concurrent.futures.ThreadPoolExecutor(2) as ex:
        a, b = ex.map(run, ((full, full_jar(forge)), (engine, os.path.join(engine, 'tamiyo-forge.jar'))))
    if a != b:
        raise SystemExit('The trimmed engine differs:\n' + '\n'.join(sorted(set(a) ^ set(b))[:40]))
    bad = [r for r in a if r.startswith('CHECK\tFAILED')]
    if bad:
        raise SystemExit('\n'.join(bad))
    print(f'Same {len(a)} lines from the full and the trimmed engine')
    print('\n'.join(r for r in a if not r.startswith('CHECK\tcard\t')))


if __name__ == '__main__':
    if len(sys.argv) != 4 or sys.argv[1] not in ('build', 'check'):
        raise SystemExit(__doc__)
    {'build': build, 'check': check}[sys.argv[1]](sys.argv[2], sys.argv[3])
