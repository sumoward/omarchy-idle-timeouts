# Omarchy Idle Timeouts

Configure Omarchy's `idle.screensaver` and `idle.lock` timeouts in `~/.config/omarchy/shell.json` right from the bar — with presets, +/- steppers, Stay Awake toggle, and a clean CLI.

![Preview](preview.png)

## Why

In stock Omarchy, `idle.screensaver` (default `150`s) and `idle.lock` (default `300`s) in `~/.config/omarchy/shell.json` have no menu row or CLI command — changing them requires hand-editing JSON. This plugin exposes them as a live bar widget and CLI, writing `shell.json` atomically with file locking while preserving every other key verbatim.

## Features

- **Live bar indicator**: Shows `Idle 2.5m/5m`, `Idle Off`, or `Awake` when Stay Awake is active.
- **One-click presets**: Default (`2.5m / 5m`), Relaxed (`5m / 10m`), Long (`15m / 30m`), and Never (`Off / Off`).
- **Fine steppers**: Adjust Screensaver and Auto-Lock in 1-minute increments or turn either off individually.
- **Stay Awake integration**: Right-click the bar widget (or click the button in the panel) to toggle Omarchy's `~/.local/state/omarchy/indicators/stay-awake` state.
- **Safe `shell.json` updates**: Uses `flock` + atomic temp-file replacement and keeps all other `shell.json` settings intact. Changes apply live because `omarchy-shell` watches `shell.json`.

## Installation

```bash
omarchy plugin add https://github.com/sumoward/omarchy-idle-timeouts
```

Or install locally from a clone:

```bash
./install.sh
```

## CLI Usage

```bash
omarchy-idle-timeouts status
omarchy-idle-timeouts status --json
omarchy-idle-timeouts set --screensaver 5m --lock 10m
omarchy-idle-timeouts set --screensaver off
omarchy-idle-timeouts preset presentation
omarchy-idle-timeouts stay-awake toggle
omarchy-idle-timeouts reset
```

## Removal

```bash
omarchy plugin remove sumoward.idle-timeouts
```

## Development

```bash
make check
```

## Documentation

- Wiki seed (to be published to the GitHub wiki): [wiki/Home.md](wiki/Home.md); once published: https://github.com/sumoward/omarchy-idle-timeouts/wiki
- Contributing: [CONTRIBUTING.md](CONTRIBUTING.md)
- Security: [SECURITY.md](SECURITY.md)
- Code of conduct: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)

## Licence

MIT — see [LICENSE](LICENSE).

## Styling

Financial Times look and feel: salmon paper (`#fff1e5`), dark ink (`#33302e`), claret (`#990f3d`) and teal (`#0d7680`) accents, clean rules and serif display headings. Status colours for warnings/errors are retained. Preview images may need recapture on Omarchy to reflect the current styling.
