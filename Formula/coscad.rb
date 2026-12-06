class Coscad < Formula
  desc "CAD language with native geometry, assemblies and stress analysis"
  homepage "https://github.com/hyperswine/coscad"
  version "1.6.0.0"
  license "GPL-3.0-only"

  uses_from_macos "zlib"

  on_macos do
    depends_on arch: :arm64
    depends_on macos: :sequoia

    url "https://github.com/hyperswine/coscad/releases/download/v1.6.0.0/coscad-macos-arm64.tar.gz"
    sha256 "83dbfa44ec3d40aa6f198d1ed32b214e31b415b0e73c891c6276e58bfe702302"
  end

  on_linux do
    # linux_glibc 2.43
    depends_on "gmp"

    on_intel do
      url "https://github.com/hyperswine/coscad/releases/download/v1.6.0.0/coscad-linux-x86_64.tar.gz"
      sha256 "f71215784dcd142ad799dc632ad5661b08ece85458314362c00c805b029febe9"
    end
  end

  def install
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
    (testpath/"box.coscad").write "main = box 2 3 4\n"
    system bin/"coscad", "box.coscad"
    assert_match "cuboid", (testpath/"box.scad").read
    output = shell_output("#{bin}/coscad stl box.coscad --backend=native -o box.stl")
    assert_match "volume 24.000", output
    assert_match "facet normal", (testpath/"box.stl").read
  end
end
