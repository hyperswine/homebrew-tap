#!/usr/bin/env python3
"""Update a binary formula only from a verified published upstream release."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PROJECTS = {'infera': 'NeoProlog', 'coscad': 'coscad'}

# (formula platform key, archive suffix, release.json system, release.json arch)
PLATFORMS = (
    ('macos-arm64', 'macos-arm64', 'macos', 'arm64'),
    ('linux-x86_64', 'linux-x86_64', 'linux', 'x86_64'),
    ('linux-arm64', 'linux-arm64', 'linux', 'arm64'),
)


def run(*args):
    return subprocess.check_output(args, text=True)


def macos_block(name, version, url, digest):
    return f'''  on_macos do
    depends_on arch: :arm64
    depends_on macos: :sequoia

    url "{url}"
    sha256 "{digest}"
  end
'''


def linux_block(assets):
    # assets: list of (arch_symbol, url, digest) where arch_symbol is :intel or :arm
    if not assets:
        return ''
    lines = [
        '  on_linux do',
        '    # linux_glibc 2.43',
        '    depends_on "gmp"',
        '',
    ]
    for symbol, url, digest in assets:
        lines.append(f'    on_{symbol} do')
        lines.append(f'      url "{url}"')
        lines.append(f'      sha256 "{digest}"')
        lines.append('    end')
    lines.append('  end')
    lines.append('')
    return '\n'.join(lines)


def formula(name, version, macos_url, macos_digest, linux_assets):
    uses = '  uses_from_macos "ncurses"\n' if name == 'infera' else '  uses_from_macos "zlib"\n'
    desc = ('Prolog-inspired logic language with sorts, tabling and CLP(Z)'
            if name == 'infera'
            else 'CAD language with native geometry, assemblies and stress analysis')
    header = f'''class {name.capitalize()} < Formula
  desc "{desc}"
  homepage "https://github.com/hyperswine/{PROJECTS[name]}"
  version "{version}"
  license "GPL-3.0-only"

{uses}
'''
    mid = macos_block(name, version, macos_url, macos_digest) + '\n' + linux_block(linux_assets)
    if name == 'infera':
        rest = '''  def install
    bin.install "infera"
    pkgshare.install "examples"
    doc.install "README.md", "LICENSE", "docs", "release.json"
    pkgshare.install "infera.conf"
  end

  def caveats
    <<~EOS
      Copy #{opt_pkgshare} into a writable project to use the examples and
      their module map together. No source checkout, GHC or Cabal is needed.
      The Linux x86-64 archive needs glibc 2.43 or later. There is no
      Linux ARM64 archive yet.
    EOS
  end

  test do
    assert_match "infera #{version}", shell_output("#{bin}/infera --version")
    (testpath/"hello.nprolog").write <<~PROLOG
      greet world.
      double : det (int: <=) (int: =>).
      double X Y <- Y is X * 2.
      > greet X?
      > double 21 Y?
    PROLOG
    assert_equal [], JSON.parse(shell_output("#{bin}/infera check --json hello.nprolog"))
    output = pipe_output("#{bin}/infera hello.nprolog", ":q\\n")
    assert_match "X = world", output
    assert_match "Y = 42", output
    cp_r opt_pkgshare/"examples", testpath/"examples"
    cp opt_pkgshare/"infera.conf", testpath/"infera.conf"
    system bin/"infera", "check", "examples/facts2.nprolog"
  end
end
'''
    else:
        rest = '''  def install
    bin.install "coscad"
    pkgshare.install "examples"
    doc.install "README.md", "LICENSE", "docs", "release.json"
    man1.install "man/coscad.1"
    doc.install "CHANGELOG.md", "third-party", "native-kernel.lock.json"
  end

  def caveats
    <<~EOS
      The pinned native geometry kernel is included. OpenSCAD and BOSL2 are
      optional for the OpenSCAD backend and planner/site images.
      The full `coscad doctor` checks those optional tools as well.
      Examples: #{opt_pkgshare}/examples    Manual: man coscad
      The Linux x86-64 archive needs glibc 2.43 or later. There is no
      Linux ARM64 archive yet.
    EOS
  end

  test do
    assert_match "coscad #{version}", shell_output("#{bin}/coscad --version")
    capabilities = JSON.parse(shell_output("#{bin}/coscad capabilities --json"))
    assert_equal "native-experimental", capabilities.fetch("default_backend")
    (testpath/"box.coscad").write "main = box 2 3 4\\n"
    system bin/"coscad", "box.coscad"
    assert_match "cuboid", (testpath/"box.scad").read
    output = shell_output("#{bin}/coscad stl box.coscad --backend=native -o box.stl")
    assert_match "volume 24.000", output
    assert_match "facet normal", (testpath/"box.stl").read
  end
end
'''
    return header + mid + rest


def verify_archive(archive: Path, name: str, version: str, filename: str,
                   sidecar_digest: str, system: str, arch: str, tag: str, repo: str):
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    if sidecar_digest and sidecar_digest != digest:
        raise SystemExit(f'Published archive checksum does not match for {filename}')
    with tarfile.open(archive) as tar:
        member = tar.getmember(f'{filename[:-len(".tar.gz")]}/release.json')
        meta = json.load(tar.extractfile(member))
    expected = {'name': name, 'version': version, 'system': system, 'arch': arch}
    if any(meta.get(key) != value for key, value in expected.items()):
        raise SystemExit(f'Unexpected release metadata for {filename}: {meta}')
    if system == 'macos':
        if meta.get('minimum_macos') != '15.0':
            raise SystemExit(f'Unexpected minimum_macos in {filename}: {meta}')
        libs = meta.get('runtime_libraries')
        if not libs or any(not lib.startswith(('/usr/lib/', '/System/Library/')) for lib in libs):
            raise SystemExit('Archive has undeclared non-system runtime libraries')
    revision = run('gh', 'api', f'repos/{repo}/commits/{tag}', '--jq', '.sha').strip()
    if meta.get('revision') != revision:
        raise SystemExit(f'Archive source revision does not match the release tag for {filename}')
    return digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project', choices=PROJECTS)
    parser.add_argument('tag')
    args = parser.parse_args()
    if not re.fullmatch(r'v\d+(?:\.\d+){2,3}', args.tag):
        parser.error('tag must be a version such as v2.1.0 or v1.4.0.0')
    name, version = args.project, args.tag[1:]
    repo = f'hyperswine/{PROJECTS[name]}'
    release = json.loads(run('gh', 'release', 'view', args.tag, '-R', repo,
                             '--json', 'tagName,isDraft,isPrerelease,assets'))
    if release['tagName'] != args.tag or release['isDraft'] or release['isPrerelease']:
        raise SystemExit('Expected a published stable release')
    assets = {asset['name']: asset for asset in release['assets']}
    macos_filename = f'{name}-macos-arm64.tar.gz'
    if macos_filename not in assets or macos_filename + '.sha256' not in assets:
        raise SystemExit(f'Missing required macOS ARM64 assets for {args.tag}')

    found = {}
    with tempfile.TemporaryDirectory(prefix='tap-release-') as tmp:
        for _key, suffix, system, arch in PLATFORMS:
            filename = f'{name}-{suffix}.tar.gz'
            if filename not in assets:
                continue
            patterns = [filename]
            if filename + '.sha256' in assets:
                patterns.append(filename + '.sha256')
            run('gh', 'release', 'download', args.tag, '-R', repo, '-D', tmp, *[
                item for pattern in patterns for item in ('-p', pattern)
            ])
            archive = Path(tmp) / filename
            sidecar = Path(tmp) / (filename + '.sha256')
            sidecar_digest = ''
            if sidecar.exists():
                checksum = sidecar.read_text().split()
                if not checksum:
                    raise SystemExit(f'Empty checksum file for {filename}')
                sidecar_digest = checksum[0]
                if checksum != [sidecar_digest, filename] and checksum != [sidecar_digest]:
                    raise SystemExit(f'Published archive checksum does not match for {filename}')
            digest = verify_archive(
                archive, name, version, filename, sidecar_digest, system, arch, args.tag, repo,
            )
            url = f'https://github.com/{repo}/releases/download/{args.tag}/{filename}'
            found[(system, arch)] = (url, digest)

    if ('macos', 'arm64') not in found:
        raise SystemExit('macOS ARM64 archive failed verification')
    macos_url, macos_digest = found[('macos', 'arm64')]
    linux_assets = []
    if ('linux', 'x86_64') in found:
        url, digest = found[('linux', 'x86_64')]
        linux_assets.append(('intel', url, digest))
    if ('linux', 'arm64') in found:
        url, digest = found[('linux', 'arm64')]
        linux_assets.append(('arm', url, digest))
    target = ROOT / 'Formula' / f'{name}.rb'
    target.write_text(formula(name, version, macos_url, macos_digest, linux_assets))
    plats = ', '.join(
        ['macos-arm64'] + (
            [f'linux-{arch}' for _, arch in (('x86_64', 'x86_64'), ('arm64', 'arm64'))
             if ('linux', arch) in found]
        )
    )
    print(f'{target}: {version} ({plats})')


if __name__ == '__main__':
    main()
