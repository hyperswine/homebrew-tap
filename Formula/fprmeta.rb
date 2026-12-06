# The FP-RISC toolchain manager. Toolchains live in ~/.fpr (FPRMETA_HOME),
# never in the Cellar; see toolchains/fprisc.json for the versions offered.
class Fprmeta < Formula
  desc "FP-RISC toolchain manager: installs versions in ~/.fpr and launches fpr and sol"
  homepage "https://github.com/hyperswine/fprisc"
  version "0.3.0"
  license "MIT"

  # FP-RISC 0.12.0's compiler loads these from Homebrew. Toolchains that
  # bundle them (self-contained archives) will not need them.
  depends_on "libarchive"
  depends_on "libgit2"

  on_macos do
    depends_on arch: :arm64
    # The binary records its own minimum macOS.
    depends_on macos: :sonoma

    url "https://github.com/hyperswine/fprisc/releases/download/fprmeta-v0.3.0/fprmeta-0.3.0-macos-arm64.tar.gz"
    sha256 "00f02fc5fdc082bbd078ae9091c779f578ce10717b554d7a975d39be35541f0b"
  end

  on_linux do
    on_intel do
      url "https://github.com/hyperswine/fprisc/releases/download/fprmeta-v0.3.0/fprmeta-0.3.0-linux-x86_64.tar.gz"
      sha256 "3d2b6930607d36bf2106edecf9eedec9de42494f5b61b0011af101bb96a747ca"
    end
    on_arm do
      url "https://github.com/hyperswine/fprisc/releases/download/fprmeta-v0.3.0/fprmeta-0.3.0-linux-arm64.tar.gz"
      sha256 "9020bc46a1371bbb049a58ff25d22358a60dc6f1b66221cd6d5641772474a66d"
    end
  end

  def install
    odie "This manager binary requires macOS 14.0 or later" if OS.mac? && MacOS.version < MacOSVersion.new("14.0")
    libexec.install "bin/fprmeta"
    # One binary that acts on its own name: the manager, and the launchers
    # that run the version a project pins (or the default).
    %w[fprmeta fpr sol].each { |name| bin.install_symlink libexec/"fprmeta" => name }
  end

  def caveats
    clang = if OS.mac?
      "Native builds need the Xcode Command Line Tools:\n        xcode-select --install"
    else
      "Native builds need a C toolchain (clang or gcc) and the usual " \
        "Linux development headers."
    end
    <<~EOS
      fprmeta installs FP-RISC toolchains in ~/.fpr (FPRMETA_HOME overrides it).
      Install the newest one, which becomes the default:
        fprmeta install
      `fpr` and `sol` run the version pinned by fpr.toml ([toolchain] fpr),
      or the default. `fprmeta available` lists the published versions.
      #{clang}
      Manager 0.3.0 requires macOS 14.0 or later on Mac.
      Downloaded versions have their own OS requirements.
      Published indexes are signature-verified; project pins never auto-install.
      Toolchains, projects and Sol state stay when this formula is removed.
    EOS
  end

  test do
    ENV["FPRMETA_HOME"] = testpath/"fpr"
    assert_match "fprmeta 0.3.0", shell_output("#{bin}/fprmeta --version")
    assert_match "no fprisc versions installed", shell_output("#{bin}/fprmeta list")
    index = testpath/"index.json"
    index.write <<~JSON
      {"format": 1, "component": "fprisc", "entries": []}
    JSON
    (testpath/"index.json.sig").write <<~SIGNATURE
      -----BEGIN SSH SIGNATURE-----
      U1NIU0lHAAAAAQAAADMAAAALc3NoLWVkMjU1MTkAAAAg+ODgacFIMfZBKjhHcgCsVHIqE3
      1IN7rfrDDYGoin/7kAAAANZnBybWV0YS1pbmRleAAAAAAAAAAGc2hhNTEyAAAAUwAAAAtz
      c2gtZWQyNTUxOQAAAEDdZ0jkqzcJL9ZwgInsLOe0m6wxbK7l0XIRjG7d7HVYZ2/+YpZ+Rn
      Cki9uB+ienmPXFxuWxtMZRKg6f1/jM3GIC
      -----END SSH SIGNATURE-----
    SIGNATURE
    assert_match "offers no fprisc release", shell_output("#{bin}/fprmeta available --index #{index}")
    index.append_lines " "
    assert_match "verification failed", shell_output("#{bin}/fprmeta available --index #{index} 2>&1", 1)
    output = shell_output("#{bin}/fpr --version 2>&1", 2)
    assert_match "fprmeta install", output
  end
end
