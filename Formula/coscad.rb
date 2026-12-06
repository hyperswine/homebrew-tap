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
    depends_on "gmp"

    on_intel do
      # linux_glibc 2.43
      url "https://github.com/hyperswine/coscad/releases/download/v1.6.0.0/coscad-linux-x86_64.tar.gz"
      sha256 "f71215784dcd142ad799dc632ad5661b08ece85458314362c00c805b029febe9"
    end
    on_arm do
      # linux_glibc 2.38
      url "https://github.com/hyperswine/coscad/releases/download/v1.6.0.0/coscad-linux-arm64.tar.gz"
      sha256 "8a9da574ffe4677195118171fde44731bbb75fb51a7d16e95115f6f4709e61a4"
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
      The pinned native geometry kernel is included.
      Examples: #{opt_pkgshare}/examples    Manual: man coscad
      Linux x86-64 requires glibc 2.43 or later.
      Linux ARM64 requires glibc 2.38 or later.
    EOS
  end

  test do
    assert_match "coscad #{version}", shell_output("#{bin}/coscad --version")
    capabilities = JSON.parse(shell_output("#{bin}/coscad capabilities --json"))
    assert_equal "native", capabilities.fetch("default_backend")
    (testpath/"box.coscad").write "main = box 2 3 4\n"
    system bin/"coscad", "box.coscad"
    assert_match "cuboid", (testpath/"box.scad").read
    output = shell_output("#{bin}/coscad stl box.coscad --backend=native -o box.stl")
    assert_match "volume 24.000", output
    assert_match "facet normal", (testpath/"box.stl").read
  end
end
