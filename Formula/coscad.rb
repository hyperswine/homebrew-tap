class Coscad < Formula
  desc "CAD language with native geometry, assemblies and stress analysis"
  homepage "https://hyperswine.github.io/coscad"
  version "2.1.0.1"
  license "MIT"

  # The sha256 values below are copied from the published v2.1.0.1 SHA256SUMS.

  # The Linux binary links zlib (checked with ldd); macOS ships it.
  uses_from_macos "zlib"

  on_macos do
    depends_on arch: :arm64
    depends_on macos: :sequoia

    url "https://github.com/hyperswine/coscad/releases/download/v2.1.0.1/coscad-2.1.0.1-macos-arm64.tar.gz"
    sha256 "67504ac3103925feedf077bdabb06612e6588588aa90a5cb2481333bdb441044"
  end

  on_linux do
    # GHC's runtime links GMP. This is the only dependency: coscad never runs
    # OpenSCAD (export --openscad writes text), so OpenSCAD is not a
    # dependency; see the caveats.
    depends_on "gmp"

    # Both Linux binaries are built on Debian 12, and the published ones need
    # glibc 2.34 or newer (objdump -T on both archives; release.json records
    # minimum_glibc 2.34). Debian 12 (glibc 2.36) is the oldest system the
    # release's install test runs them on.
    on_intel do
      url "https://github.com/hyperswine/coscad/releases/download/v2.1.0.1/coscad-2.1.0.1-linux-x86_64.tar.gz"
      sha256 "dcc882a63793ad32c8773a45543b356825ff37a423181059e3df9b02b7c348a4"
    end
    on_arm do
      url "https://github.com/hyperswine/coscad/releases/download/v2.1.0.1/coscad-2.1.0.1-linux-arm64.tar.gz"
      sha256 "ffc7ebfbad5bd0448cd3636eb8acd7d66887b558405dc47c12db0191dca71d48"
    end
  end

  def install
    bin.install "coscad"
    man1.install "man/coscad.1"
    # stdlib/ holds only a README and example parts: the connection library is
    # compiled into coscad, with no runtime lookup, so it is installed as
    # examples rather than as data coscad reads.
    pkgshare.install "examples"
    (pkgshare/"examples/stdlib").install Dir["stdlib/*"]
    doc.install "README.md", "LICENSE", "CHANGELOG.md", "docs", "release.json",
                "third-party", "native-kernel.lock.json"
  end

  def caveats
    <<~EOS
      coscad needs nothing else: the geometry kernel and image renderer are built in.
        Examples: #{opt_pkgshare}/examples
        Manual:   man coscad    Reference: #{opt_share}/doc/coscad/docs/REFERENCE.md

      OpenSCAD is optional and not installed. coscad never runs it; it is only
      needed to open the .scad files that `coscad export --openscad` writes.
        macOS: brew install --cask openscad
        Linux: your package manager, or https://openscad.org/downloads.html
      `coscad doctor` reports whether it finds one (PATH or COSCAD_OPENSCAD).

      Not included: the VS Code extension (a .vsix attached to each GitHub release),
      Sol, Bambu Studio and the repository's print scripts (they need a source checkout).

      coscad creates no configuration, cache or data directory. `brew uninstall coscad`
      removes everything it installed; only the files you wrote (STL, .scad, PNG, JSON)
      remain.
    EOS
  end

  test do
    assert_match "coscad #{version}", shell_output("#{bin}/coscad --version")

    # The native kernel round trip and the optional-tool report; never fails
    # because OpenSCAD is missing.
    assert_match "openscad", shell_output("#{bin}/coscad doctor")

    capabilities = JSON.parse(shell_output("#{bin}/coscad capabilities"))
    assert_equal "coscad.capabilities/1", capabilities.fetch("schema")
    assert_includes capabilities.fetch("features"), "export-openscad"

    (testpath/"box.coscad").write "main = box 2 3 4\n"
    system bin/"coscad", "validate", "box.coscad"
    output = shell_output("#{bin}/coscad stl box.coscad -o box.stl")
    assert_match "volume 24.000", output
    assert_match "facet normal", (testpath/"box.stl").read
    system bin/"coscad", "export", "--openscad", "box.coscad", "-o", "box.scad"
    assert_match "cuboid", (testpath/"box.scad").read

    # 2.0 contract: a bare file and an unknown option are usage errors (exit 1).
    shell_output("#{bin}/coscad box.coscad 2>&1", 1)
    shell_output("#{bin}/coscad stl --backend=native box.coscad 2>&1", 1)
  end
end
