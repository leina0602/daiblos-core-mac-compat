# Contributing

Reports from other hardware, macOS versions, and DAIBLOS CORE releases are useful.
Please include the output of `./scripts/diagnose.sh`, the source app version and
build number, Mac model, macOS version, and whether the updater moved beyond its
initial screen, login completed, and a battle launched.

Do not attach IPA files, extracted game assets, account credentials, or full
logs containing personal information. Do not use logs as a place to distribute
modified game clients.

Run `make test` before proposing a code change. Version-specific offsets or
patches should include a clear safety check and stop when the expected structure
is absent.
