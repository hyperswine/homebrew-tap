class InferaBeta < Formula
  desc "Logic programming language with tabling and integer, rational and Boolean constraints"
  homepage "https://github.com/hyperswine/infera"
  version "3.0.0-beta.2"
  license "MIT"
  keg_only "the beta shares the infera command with stable Infera"

  uses_from_macos "ncurses"

  on_macos do
    depends_on arch: :arm64
    depends_on macos: :sequoia

    url "https://github.com/hyperswine/infera/releases/download/v3.0.0-beta.2/infera-macos-arm64.tar.gz"
    sha256 "096e269946204332a9212576762906a11f34763bf67420d8b689b53e0743f7bc"
  end

  on_linux do
    depends_on "gmp"

    on_intel do
      # linux_glibc 2.34
      url "https://github.com/hyperswine/infera/releases/download/v3.0.0-beta.2/infera-linux-x86_64.tar.gz"
      sha256 "00b56c3f11f8ab516ef389974f4ab40e73119b1f8a3a13bf22a9935026524239"
    end
    on_arm do
      # linux_glibc 2.34
      url "https://github.com/hyperswine/infera/releases/download/v3.0.0-beta.2/infera-linux-arm64.tar.gz"
      sha256 "9c0b0fbf3cb9143f25bc187f20400471fdfab179a05ed1c3aa3567515c2ab6e2"
    end
  end

  def install
    bin.install "infera"
    pkgshare.install "examples", "scripts", "std"
    doc.install "README.md", "CHANGELOG.md", "LICENSE", "docs", "assets", "release.json"
  end

  test do
    metadata = JSON.parse((doc/"release.json").read)
    assert_equal "3.0.0", metadata.fetch("version")
    assert_equal "infera 3.0.0", shell_output("#{bin}/infera --version").strip
    assert_path_exists pkgshare/"scripts/convert-to-3.py"
    assert_path_exists pkgshare/"std/list.infera"
    cp_r pkgshare/"examples", testpath/"examples"
    system bin/"infera", "check", "examples/facts2.infera"
    output = shell_output("#{bin}/infera query --json examples/facts2.infera 'facts.factorial 4 R'")
    assert_equal "24", JSON.parse(output).dig("queries", 0, "answers", 0, "bindings", "R")
    (testpath/"hello.infera").write <<~INFERA
      main : io.
      main _ -> say "hello".
    INFERA
    assert_equal "hello", shell_output("#{bin}/infera run hello.infera")
  end
end
