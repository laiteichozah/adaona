# Adaona v1.0.0

An interactive video and audio download manager powered by yt-dlp.

**Developed by [Laitei](https://laitei.dev).**

If Adaona is useful to you, you can [support development with a coffee](https://buymeacoffee.com/laitei). Adaona remains free and open source.

<a href="https://buymeacoffee.com/laitei"><img src="https://raw.githubusercontent.com/laiteichozah/ParaEncoder/main/docs/assets/support-qr.png" width="150" alt="QR code to Buy Me a Coffee"></a>

## Install

Python 3.10 or newer is required. Use an isolated virtual environment or pipx where supported.

```sh
pip install adaona
adaona --version
adaona
```

The optional full yt-dlp dependency set can be installed using `pip install 'adaona[full]'`. FFmpeg is a separate system dependency for audio conversion and merging streams; Deno or Node.js may be needed for some extractors.

On Android with Termux:

```sh
pkg update
pkg install python ffmpeg nodejs
pip install adaona
adaona
```

Run `adaona --setup-termux` only if you intend to configure optional share-menu and widget shortcuts. Existing adaona commands are retained; an existing unrelated URL opener is backed up. The original standalone script remains usable as `python adaona.py`.

## Features

- Interactive format selection, video and audio presets, quality and size estimates.
- Multiple links, playlists, optional subtitles and metadata.
- Local settings, history, progress, retry assistance and network tests.
- Windows, Linux, macOS and Termux support (availability depends on system tools).

Adaona does not distribute media files. Download only material you own or are authorized to download, and follow applicable site terms and laws. Optional browser-cookie authentication is local and off by default; never share cookie files. Settings and history are stored on your device in `~/.adaona`.

Run `adaona --help`, `adaona --version` or `adaona --license` without initiating a download.

[Maintainer website](https://laitei.dev) · [Contributing](CONTRIBUTING.md) · MIT license.

The startup screen contains an optional donation QR on interactive terminals. Set `ADAONA_SUPPORT_QR=0` to disable it; plain documentation and donation links remain available. `--help`, `--version` and `--license` never render the QR.
