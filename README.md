# DAIBLOS CORE Mac Compatibility

This repository contains a local compatibility tool for the iPad build of
DAIBLOS CORE (formerly CrossCore / 交错战线) running on Apple silicon Macs. It
exists because the unmodified App Store build can remain stuck on the loading
screen.

The tool works on an app that is already installed from the App Store. It
creates a separate compatibility copy, changes two CRIWARE audio switches,
converts the copy to a Mac Catalyst launch layout, and signs the result
locally. The repository contains no game binary, game resources, signing
identity, or decrypted IPA.

> This is an unofficial modification. It may violate the game's terms and
> could put an account at risk. Use it only with a legally installed copy, do
> not use it to alter gameplay, and ask the developer before using an account
> that matters to you.

## Status

Validated on 2026-12-10 with:

- DAIBLOS CORE 3.5.1 build 45 (`com.megagame.CrossCoreI`, legacy bundle ID)
- Unity 2022.3.62f2c1, IL2CPP
- macOS 27.2.1, Apple silicon

The original app repeatedly stalled in an audio-thread wait. The generated
copy passed the first agreement screen, reached the resource updater, and
started downloading. Login, combat, long sessions, in-app purchases, and later
game versions have not been verified.

This is a combined compatibility change. It does not prove that disabling
SonicSYNC alone is sufficient.

## Requirements

- Apple silicon Mac running macOS 12 or later
- The iPad app installed from the App Store
- Xcode Command Line Tools
- Python 3.9 or later
- Permission for the terminal app to manage other applications when macOS
  prompts for it

Install the command line tools once if `xcrun --find clang` fails:

```bash
xcode-select --install
```

## Build a compatibility copy

1. Keep the official app installed. The source path normally looks like
   `/Applications/DAIBLOSCORE.app`.
2. Run a dry run and confirm that the version and paths look right:

```bash
./scripts/apply.sh --source /Applications/DAIBLOSCORE.app --dry-run
```

3. Create the copy:

```bash
./scripts/apply.sh --source /Applications/DAIBLOSCORE.app
```

The default output is `~/Applications/DAIBLOS-CORE-Mac-Compat.app`. You can choose
another destination:

```bash
./scripts/apply.sh \
  --source /Applications/DAIBLOSCORE.app \
  --output "$HOME/Applications/DAIBLOS-CORE-Mac-Compat.app"
```

4. Open the compatibility copy from Finder or run:

```bash
open "$HOME/Applications/DAIBLOS-CORE-Mac-Compat.app"
```

The updater may require several gigabytes of free space and a long download.
The progress screen accepting the first update prompt means startup reached
the updater. It does not guarantee that login or gameplay will work.

## What changes

The generated copy differs from the user's installed app in these ways:

- `CriWareInitializer.atomConfig.enableSonicSync` changes from `true` to `false`.
- `CriWareInitializer.atomConfig.iosEnableSonicSync` changes from `true` to `false`.
- A small launcher loads the original app's `UnityFramework.framework`.
- The launcher uses the legacy-compatible Catalyst deployment and SDK marker.
- The app and Unity framework platform marker changes from iOS to Mac Catalyst.
- The copied app and Unity framework are signed ad hoc on this Mac.
- The app display name and macOS metadata are updated for the copy.

The source app is never modified.

## Rollback

Quit the compatibility copy and move this file to the Trash:

```text
~/Applications/DAIBLOS-CORE-Mac-Compat.app
```

No rollback edits to the original App Store app are needed.

## Diagnose an existing hang

Run the diagnostic collector while the affected game process is running:

```bash
./scripts/diagnose.sh
```

It writes a timestamped folder to `~/Desktop` and collects a short process
sample plus recent Unity, audio, TLS, and network log lines. Review the output
before attaching it to a GitHub issue because logs can contain local paths.

## Common failures

`kLSExecutableIncorrectFormat` means the copied app did not get a compatible
launcher or proper signing. Delete the generated copy and rerun the latest
script.

`UIScene life cycle is required` means a launcher was built with a newer SDK
marker than the game's UIKit lifecycle can handle. This project patches its
launcher back to the compatible marker.

Code signature failures usually mean the app was edited after signing, or a
framework was moved out of place. Recreate the copy rather than editing the
generated app.

If the game updates, rerun the script from a fresh copy. A future client may
move or change the two audio fields; the patcher intentionally stops when it
cannot find exactly one known configuration block.

## Development

Run the dependency-free tests:

```bash
make test
```

See [`docs/technical-notes.md`](docs/technical-notes.md) for the evidence and
[`docs/official-report.md`](docs/official-report.md) for a report that can be
sent to the developer.

## License and disclaimer

The scripts in this repository are released under the MIT License. DAIBLOS
CORE (formerly CrossCore / 交错战线), Unity, CRIWARE, PlayCover, and all related
trademarks and software belong to their respective owners. This project is not
affiliated with or endorsed by the game developer, Apple, Unity, or CRI
Middleware.
