class Neomusic < Formula
  desc "Algebraic music notation: .neomusic scores to audio, MIDI and sheets"
  homepage "https://hyperswine.github.io/neomusic/"
  version "1.0.0.0"
  license "MIT"

  # Every audio format except WAV goes through ffmpeg (.mp3, .flac, .ogg,
  # .opus, .m4a), as do LUFS in 'analyze' and preparing the acoustic and rock
  # libraries in 'samples fetch'. Without it, 'render' is limited to WAV.
  depends_on "ffmpeg"

  on_macos do
    depends_on arch: :arm64
    depends_on macos: :sequoia

    url "https://github.com/hyperswine/neomusic/releases/download/v1.0.0.0/neomusic-macos-arm64.tar.gz"
    sha256 "b135809e7329985a56a77321804357c44efd04e2f54a61dbf67121a558526dd6"
  end

  on_linux do
    # GHC links libgmp dynamically on Linux; the macOS binary has no
    # non-system libraries (checked by neomusic's package-release.sh).
    depends_on "gmp"

    on_intel do
      # linux_glibc 2.34
      url "https://github.com/hyperswine/neomusic/releases/download/v1.0.0.0/neomusic-linux-x86_64.tar.gz"
      sha256 "5d8f169d06e7c6ccfe9f0cb3a94f4cea1779c739b41247d892543ca460206583"
    end
    on_arm do
      # linux_glibc 2.34
      url "https://github.com/hyperswine/neomusic/releases/download/v1.0.0.0/neomusic-linux-arm64.tar.gz"
      sha256 "196f6f3a343e55c191103e3f3c5a1986ab89fdfc1bc3b3815eae654f0ce01f61"
    end
  end

  def install
    bin.install "neomusic"
    # 'neomusic samples fetch' runs share/neomusic/scripts/fetch-samples.py,
    # which reads share/neomusic/examples/neomusic/samples.lock.json, so
    # both directories have to sit side by side in pkgshare.
    pkgshare.install "examples", "scripts"
    doc.install "README.md", "LICENSE", "CHANGELOG.md", "docs", "release.json"
  end

  def caveats
    <<~EOS
      # Homebrew has opt_pkgshare but no opt_doc; this is the stable doc path.
      Examples: #{opt_pkgshare}/examples/neomusic    Reference: #{opt_prefix}/share/doc/neomusic/docs/REFERENCE.md

      Recorded instruments (piano, strings, guitars, bass, drums; about 5 GB)
      are not part of this formula. Fetch what you need with:
        neomusic samples fetch [--only bass,piano,...]   (needs python3)
        neomusic samples path     # where they go
      The default is ~/.local/share/neomusic/samples (or $XDG_DATA_HOME/neomusic/samples);
      set NEOMUSIC_SAMPLES to use other directories.

      Optional tools, not installed by this formula:
        python3    for 'neomusic samples fetch' (the rock kit also needs bsdtar or 7z)
        lilypond   for 'neomusic export staff --pdf'  (brew install lilypond)

      'brew uninstall neomusic' leaves the sample directory in place.
      Remove it first with:  neomusic samples clean
      Linux x86-64 and ARM64 require glibc 2.34 or later.
    EOS
  end

  test do
    assert_match "neomusic #{version}", shell_output("#{bin}/neomusic --version")
    # Exit status 2 for usage errors is part of the 1.0 command-line contract.
    shell_output("#{bin}/neomusic --no-such-flag 2>&1", 2)

    (testpath/"tiny.neomusic").write <<~EOS
      tempo 120
      instrument lead = piano
      lead: 0 4 7 12:2
    EOS
    assert_match "4 notes, 2.5 seconds", shell_output("#{bin}/neomusic check tiny.neomusic")
    system bin/"neomusic", "render", "tiny.neomusic", "-o", "tiny.wav"
    assert_equal "RIFF", File.binread(testpath/"tiny.wav", 4)
    # FLAC goes through the ffmpeg dependency.
    system bin/"neomusic", "render", "tiny.neomusic", "-o", "tiny.flac"
    assert_equal "fLaC", File.binread(testpath/"tiny.flac", 4)
    system bin/"neomusic", "export", "midi", "tiny.neomusic", "-o", "tiny.mid"
    assert_equal "MThd", File.binread(testpath/"tiny.mid", 4)

    # A shipped example, which also checks pkgshare was installed.
    system bin/"neomusic", "check", pkgshare/"examples/neomusic/twinkle.neomusic"

    with_env(HOME: testpath.to_s, XDG_DATA_HOME: nil, NEOMUSIC_SAMPLES: nil) do
      assert_equal "#{testpath}/.local/share/neomusic/samples",
                   shell_output("#{bin}/neomusic samples path").strip
    end
  end
end
