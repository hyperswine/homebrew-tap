# The QOS Portable SDK manager: the same binary as fprmeta, acting as qosmeta.
# SDKs live in ~/.qos (QOSMETA_HOME), never in the Cellar; see
# toolchains/qos-portable.json for the versions offered.
class Qosmeta < Formula
  desc "QOS Portable SDK manager: installs SDKs in ~/.qos and launches qos"
  homepage "https://github.com/hyperswine/qos"
  version "0.3.0"
  license "MIT"

  # SDK 0.3.0's private compiler loads libgit2 and libarchive, and its GL
  # host loads glfw, from Homebrew.
  depends_on "glfw"
  depends_on "libarchive"
  depends_on "libgit2"

  on_macos do
    depends_on arch: :arm64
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
    %w[qosmeta qos].each { |name| bin.install_symlink libexec/"fprmeta" => name }
  end

  def caveats
    clang = if OS.mac?
      "Each SDK carries its own compiler and ld.lld; building needs Clang from\n" \
        "      the Xcode Command Line Tools:\n        xcode-select --install"
    else
      "Published QOS Portable SDK indexes currently list macOS ARM64 archives\n" \
        "      only, so `qosmeta install` has nothing to offer on Linux until a\n" \
        "      Linux SDK is published and signed into the index."
    end
    <<~EOS
      qosmeta installs QOS Portable SDKs in ~/.qos (QOSMETA_HOME overrides it).
      Install the newest one, which becomes the default:
        qosmeta install
      `qos` runs the SDK pinned by qos.toml ([sdk] version), or the default.
      #{clang}
      Manager 0.3.0 requires macOS 14.0 or later on Mac.
      Downloaded versions have their own OS requirements.
      Published indexes are signature-verified; project pins never auto-install.
      SDKs, projects and QOS disks stay when this formula is removed.
    EOS
  end

  test do
    ENV["QOSMETA_HOME"] = testpath/"qos"
    assert_match "qosmeta 0.3.0", shell_output("#{bin}/qosmeta --version")
    assert_match "no qos-portable versions installed", shell_output("#{bin}/qosmeta list")
    index = testpath/"index.json"
    index.write <<~JSON
      {"format": 1, "component": "qos-portable", "entries": []}
    JSON
    (testpath/"index.json.sig").write <<~SIGNATURE
      -----BEGIN SSH SIGNATURE-----
      U1NIU0lHAAAAAQAAADMAAAALc3NoLWVkMjU1MTkAAAAg+ODgacFIMfZBKjhHcgCsVHIqE3
      1IN7rfrDDYGoin/7kAAAANZnBybWV0YS1pbmRleAAAAAAAAAAGc2hhNTEyAAAAUwAAAAtz
      c2gtZWQyNTUxOQAAAEACZbChhEBff0+SCn/mqHKDKyVZdL5KCtcykUlY10hMs0Wjie+KLw
      LGFB9JxWkFYIa6mRHJbIHxxC4j98EGXSkK
      -----END SSH SIGNATURE-----
    SIGNATURE
    assert_match "offers no qos-portable release", shell_output("#{bin}/qosmeta available --index #{index}")
    index.append_lines " "
    assert_match "verification failed", shell_output("#{bin}/qosmeta available --index #{index} 2>&1", 1)
    output = shell_output("#{bin}/qos --version 2>&1", 2)
    assert_match "qosmeta install", output
  end
end
