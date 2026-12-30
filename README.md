# Hyperswine Homebrew tap

Install tested release binaries on Apple Silicon (macOS 15 or newer) or
Linux ARM64 or x86-64:

```sh
brew install hyperswine/tap/infera hyperswine/tap/coscad
infera --version
coscad --version
```

These formulae download the versioned archives from each project's GitHub
release. Homebrew verifies the archive checksum and installs the binary,
examples and documentation. They do not build from source, install GHC/Cabal,
or require a development checkout.

Both tools ship Linux ARM64 binaries that run on Ubuntu 24.04. The minimum
glibc versions are 2.34 for Infera and 2.38 for CoScad. On Linux x86-64,
both release binaries require glibc 2.43 or later.

Use `brew upgrade hyperswine/tap/infera hyperswine/tap/coscad` for updates.

### Infera 3.0 beta

Install the beta alongside stable Infera. The beta is keg-only, so the
plain `infera` command keeps its current meaning.

```sh
brew install hyperswine/tap/infera-beta
beta="$(brew --prefix infera-beta)"
"$beta/bin/infera" --version
"$beta/bin/infera" query "$beta/share/infera-beta/examples/facts2.infera" 'facts.factorial 4 R'
```

The executable reports 3.0.0. See the [migration guide](https://github.com/hyperswine/infera/blob/v3.0.0-beta.2/CHANGELOG.md)
before running the bundled converter on a copy of your project.

### NeoMusic

neomusic (music notation to audio, MIDI and sheets) installs the same way: `brew install hyperswine/tap/neomusic`. Recorded samples are fetched separately into `~/.local/share/neomusic/samples`; see `brew info neomusic`.

## FP-RISC and QOS: fprmeta and qosmeta

FP-RISC toolchains and QOS Portable SDKs are installed by two small managers,
not by versioned formulas. Manager 0.3.0 supports Apple Silicon on macOS 14
or later, Linux x86-64, and Linux ARM64. Homebrew installs only the managers:

```sh
brew install hyperswine/tap/fprmeta     # fprmeta, fpr, sol
brew install hyperswine/tap/qosmeta     # qosmeta, qos
fprmeta install                         # newest FP-RISC toolchain into ~/.fpr
qosmeta install                         # newest QOS SDK into ~/.qos
```

`fpr`, `sol` and `qos` are launchers: each runs the version a project pins
(`fpr.toml` `[toolchain] fpr`, `qos.toml` `[sdk] version`; `"0.12.0"` means
0.12.0 or a later 0.12.x, `"=0.12.3"` exactly that one) or the default. Several
versions can be installed side by side; `brew upgrade` only updates the
managers. The versions on offer are listed in `toolchains/fprisc.json` and
`toolchains/qos-portable.json`, which the managers read from this repository;
`fprmeta available` and `qosmeta available` show them.

The FP-RISC index already lists macOS ARM64, Linux x86-64 and Linux ARM64
archives for 0.16.0 and later. QOS Portable 0.6.5 is available for macOS ARM64, Linux
ARM64 and Linux x86-64. On Debian 13 (ARM64 or x86-64), install Clang, lld, GLFW, ALSA, OpenGL/EGL,
libgit2 1.9 and libarchive before running `qosmeta install 0.6.5`. The
manager selects the signed archive for your host automatically.

The old `fprisc` and `qos-portable` formulas are renamed to `fprmeta` and
`qosmeta` (`formula_renames.json`). After the move, run `fprmeta install
0.12.0` and `qosmeta install`.

Published indexes are authenticated with the Ed25519 key in
`toolchains/release.pub`; the managers embed the same public key. Each index
has a sibling `.json.sig` OpenSSH signature in namespace `fprmeta-index`.
Custom unsigned lists require explicit `--allow-unsigned-index`.

To offer a new version, from an FP-RISC checkout, with this tap and the
`fpr-release` key on this machine:

```sh
fpr sol tools/publish-release-index.sol --tap /path/to/homebrew-tap --key /path/to/fpr-release \
  fprisc:0.14.0 fprisc:0.15.0 qos:0.5.0 qos:0.6.0
```

The script fetches each GitHub release, checks SHA-256 and size, appends the
entries in version order, signs the exact index bytes (OpenSSH, namespace
`fprmeta-index`, identity `fpr-release`), verifies the signatures, and prints
the git commands to publish this repository. The private key stays outside Git
and is only passed to `ssh-keygen` locally; see FP-RISC's
`docs/release-indexes/README.md`. Verify an install from the public index
before updating manager formulas. Never change an existing archive hash;
publish a new release instead. Metadata corrections must be signed again.

Manager 0.3.0 also provides `which --json` for editor discovery. The FP-RISC
extension can follow each project's managed compiler or private QOS SDK;
leave `fpr.home` and `fpr.compilerPath` empty to use automatic selection.

## Installed files

- Infera examples and their module map: `$(brew --prefix)/share/infera`.
  Copy that directory into a writable project before experimenting with module
  registration or REPL history. Existing project configurations stay unchanged.
- CoScad examples: `$(brew --prefix)/share/coscad/examples`; manual: `man coscad`.
  CoScad 1.6.0.0 includes the native geometry kernel used for STL exports.
- Build metadata and license notices are installed with each package's docs.

No service is started and no user project data is stored in the Homebrew Cellar.

## Updating a release

After the upstream release build and tests pass:

```sh
python3 scripts/update-release.py infera v2.6.0
python3 scripts/update-release.py coscad v1.6.0.0
python3 scripts/update-release.py neomusic v1.0.0.0
```

The updater uses the authenticated `gh` CLI to download every published
macOS ARM64, Linux x86-64 and Linux ARM64 archive (and checksum). It
independently hashes each archive, validates its version, platform, source
revision and macOS runtime-library metadata. For Linux it reads the imported
glibc symbol versions with `objdump -T` to determine the minimum for each
architecture.
It never executes the downloaded binary. Commit the result and open a PR;
CI installs and tests the binary packages on macOS ARM64, and Linux ARM64.
On Ubuntu 24.04 x86-64 it tests the managers and skips the two archives
that require a newer glibc.

The upstream release must provide `release.json` in the archive and a sibling
`.tar.gz.sha256` asset for the macOS ARM64 build. Linux archives are included
when present. Existing release assets must not be replaced with different
code under the same version. Publish a new version for changes.

The original tools and their bundled dependencies retain their own licenses;
see the license files distributed with each release.

## Scripting

Scripts around this project (build, test, release and other tooling) are written in [Sol](https://github.com/hyperswine/fprisc), the scripting language of the FP-RISC toolchain, and run with `sol script.sol`. Write new scripts in Sol only: no new Bash or Python scripts. Bash and Python scripts already here stay until they are ported. This is about tooling scripts, not programs written in those languages.
