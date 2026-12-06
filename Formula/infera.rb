class Infera < Formula
  desc "Prolog-inspired logic language with sorts, tabling and CLP(Z)"
  homepage "https://github.com/hyperswine/NeoProlog"
  version "2.6.0"
  license "GPL-3.0-only"

  uses_from_macos "ncurses"

  on_macos do
    depends_on arch: :arm64
    depends_on macos: :sequoia

    url "https://github.com/hyperswine/NeoProlog/releases/download/v2.6.0/infera-macos-arm64.tar.gz"
    sha256 "45137f1951eed7243d95adf0bee34442d7c0357596f6710083e8d79c1c3cb1f5"
  end

  on_linux do
    depends_on "gmp"

    on_intel do
      # linux_glibc 2.43
      url "https://github.com/hyperswine/NeoProlog/releases/download/v2.6.0/infera-linux-x86_64.tar.gz"
      sha256 "06ad82a7042a0660b4aef3bd0faacb8f44306410453d1900b58f1a9906ab06cf"
    end
    on_arm do
      # linux_glibc 2.34
      url "https://github.com/hyperswine/NeoProlog/releases/download/v2.6.0/infera-linux-arm64.tar.gz"
      sha256 "78905b221cd7b2acb488fc89fbe7e992c19128be0f908594790c29bf262d1161"
    end
  end

  def install
    bin.install "infera"
    pkgshare.install "examples"
    doc.install "README.md", "LICENSE", "docs", "release.json"
    pkgshare.install "infera.conf"
  end

  def caveats
    <<~EOS
      Copy #{opt_pkgshare} into a writable project to use the examples and
      their module map together. No source checkout, GHC or Cabal is needed.
      Linux x86-64 requires glibc 2.43 or later.
      Linux ARM64 requires glibc 2.34 or later.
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
    assert_empty JSON.parse(shell_output("#{bin}/infera check --json hello.nprolog")).fetch("diagnostics")
    output = pipe_output("#{bin}/infera hello.nprolog", ":q\n")
    assert_match "X = world", output
    assert_match "Y = 42", output
    cp_r opt_pkgshare/"examples", testpath/"examples"
    cp opt_pkgshare/"infera.conf", testpath/"infera.conf"
    system bin/"infera", "check", "examples/facts2.nprolog"
  end
end
