#!/usr/bin/env python3
"""Create a local Mac compatibility copy of an installed DAIBLOS CORE app."""

from __future__ import annotations

import argparse
import hashlib
import json
import plistlib
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple


BUNDLE_ID = "com.megagame.CrossCoreI"
SUPPORTED_VERSIONS = {("3.5.1", "45")}
LC_BUILD_VERSION = 0x32
LC_ENCRYPTION_INFO_64 = 0x2C
PLATFORM_IOS = 2
PLATFORM_MACCATALYST = 6
SONIC_SYNC_FIELDS = (192, 220)
CONFIG_SIZE = 408
CONFIG_MARKERS = {
    188: 1,
    192: 1,
    220: 1,
    224: 50,
    228: 0,
    232: 1,
    236: 133,
    240: 100,
    324: 1,
    400: 0,
    404: 0,
}


class PatchError(RuntimeError):
    pass


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Create a separate Mac compatibility copy of DAIBLOS CORE from the "
            "user's existing App Store installation."
        )
    )
    parser.add_argument(
        "--source",
        type=Path,
        default=Path("/Applications/DAIBLOSCORE.app"),
        help="Outer app, or the inner Wrapper/DAIBLOSCORE.app bundle",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path.home() / "Applications" / "DAIBLOS-CORE-Mac-Compat.app",
        help="Destination for the generated compatibility copy",
    )
    parser.add_argument(
        "--display-name",
        default="DAIBLOS CORE Mac Compat",
        help="Finder display name for the generated copy",
    )
    parser.add_argument(
        "--allow-unsupported",
        action="store_true",
        help="Attempt a structurally validated patch on an untested game version",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate the source and print planned changes without copying",
    )
    parser.add_argument(
        "--open",
        action="store_true",
        help="Open the generated copy after verification",
    )
    return parser.parse_args()


def run(
    argv: Iterable[object],
    *,
    check: bool = True,
    capture: bool = False,
) -> subprocess.CompletedProcess:
    command = [str(arg) for arg in argv]
    print("+", " ".join(command))
    try:
        return subprocess.run(
            command,
            check=check,
            text=True,
            capture_output=capture,
        )
    except FileNotFoundError as error:
        raise PatchError("Required command not found: {}".format(command[0])) from error
    except subprocess.CalledProcessError as error:
        detail = error.stderr or error.stdout or str(error)
        raise PatchError(detail.strip()) from error


def find_inner_bundle(source: Path) -> Path:
    source = source.expanduser().resolve()
    candidates = [source / "Wrapper" / "DAIBLOSCORE.app", source]
    for candidate in candidates:
        if (candidate / "Data" / "level0").is_file() and (candidate / "Info.plist").is_file():
            return candidate
    raise PatchError(
        "Could not find the DAIBLOS CORE app bundle. Pass either the outer "
        "/Applications/DAIBLOSCORE.app or its Wrapper/DAIBLOSCORE.app."
    )


def read_info(bundle: Path) -> Dict[str, object]:
    with (bundle / "Info.plist").open("rb") as stream:
        return plistlib.load(stream)


def validate_source(bundle: Path, allow_unsupported: bool) -> Dict[str, object]:
    info = read_info(bundle)
    if info.get("CFBundleIdentifier") != BUNDLE_ID:
        raise PatchError(
            "Unexpected bundle identifier: {!r}. Expected {}.".format(
                info.get("CFBundleIdentifier"), BUNDLE_ID
            )
        )

    version = str(info.get("CFBundleShortVersionString", ""))
    build = str(info.get("CFBundleVersion", ""))
    if (version, build) not in SUPPORTED_VERSIONS and not allow_unsupported:
        raise PatchError(
            "DAIBLOS CORE {} ({}) is not in the tested version list. Existing "
            "versions: {}. Use --allow-unsupported only after reviewing the "
            "script and testing with a disposable account.".format(
                version or "unknown",
                build or "unknown",
                ", ".join("{}-{}".format(*item) for item in sorted(SUPPORTED_VERSIONS)),
            )
        )

    required = [
        bundle / "DAIBLOSCORE",
        bundle / "Data" / "level0",
        bundle / "Frameworks" / "UnityFramework.framework" / "UnityFramework",
    ]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise PatchError("Missing required files:\n{}".format("\n".join(missing)))

    # The thin App Store launcher may carry the system encryption marker and is
    # replaced below. The Unity framework must already be locally usable.
    validate_macho(bundle / "DAIBLOSCORE", allow_encrypted=True)
    validate_macho(bundle / "Frameworks" / "UnityFramework.framework" / "UnityFramework")
    return info


def macho_commands(data: bytes) -> Tuple[int, int, List[Tuple[int, int, int]]]:
    if len(data) < 32 or struct.unpack_from("<I", data, 0)[0] != 0xFEEDFACF:
        raise PatchError("Expected a thin little-endian arm64 Mach-O binary")
    ncmds = struct.unpack_from("<I", data, 16)[0]
    offset = 32
    commands: List[Tuple[int, int, int]] = []
    for _ in range(ncmds):
        if offset + 8 > len(data):
            raise PatchError("Truncated Mach-O load command table")
        command, size = struct.unpack_from("<II", data, offset)
        if size < 8 or offset + size > len(data):
            raise PatchError("Invalid Mach-O load command size")
        commands.append((command, size, offset))
        offset += size
    return ncmds, offset, commands


def validate_macho(path: Path, *, allow_encrypted: bool = False) -> None:
    data = path.read_bytes()
    _, _, commands = macho_commands(data)
    build_commands = [item for item in commands if item[0] == LC_BUILD_VERSION]
    if len(build_commands) != 1:
        raise PatchError("{} must have exactly one LC_BUILD_VERSION".format(path))
    build_offset = build_commands[0][2]
    platform = struct.unpack_from("<I", data, build_offset + 8)[0]
    if platform != PLATFORM_IOS:
        raise PatchError(
            "{} does not look like the original iOS build (platform {}).".format(
                path, platform
            )
        )
    for command, size, offset in commands:
        if command == LC_ENCRYPTION_INFO_64 and size >= 20:
            cryptid = struct.unpack_from("<I", data, offset + 16)[0]
            if cryptid and not allow_encrypted:
                raise PatchError(
                    "{} is encrypted; this tool only supports a locally "
                    "installed, already usable app.".format(path)
                )


def find_sonic_sync_config(data: bytes) -> int:
    hits: List[int] = []
    stride = 4
    for offset in range(0, len(data) - CONFIG_SIZE + 1, stride):
        if all(
            struct.unpack_from("<I", data, offset + field)[0] == value
            for field, value in CONFIG_MARKERS.items()
        ):
            hits.append(offset)
    if len(hits) != 1:
        raise PatchError(
            "Could not identify exactly one CRIWARE initializer block. "
            "Found {} candidates. The game version may have changed; stop and "
            "open an issue instead of editing arbitrary offsets.".format(len(hits))
        )
    return hits[0]


def patch_sonic_sync(path: Path) -> Dict[str, object]:
    data = bytearray(path.read_bytes())
    base = find_sonic_sync_config(data)
    changes = []
    for field in SONIC_SYNC_FIELDS:
        offset = base + field
        if data[offset] != 1:
            raise PatchError("Unexpected SonicSYNC value at offset {}".format(offset))
        data[offset] = 0
        changes.append({"offset": offset, "from": True, "to": False})
    path.write_bytes(data)
    return {
        "component_offset": base,
        "changes": changes,
        "patched_sha256": hashlib.sha256(data).hexdigest(),
    }


def patch_catalyst_platform(path: Path) -> Dict[str, object]:
    data = bytearray(path.read_bytes())
    _, _, commands = macho_commands(data)
    builds = [item for item in commands if item[0] == LC_BUILD_VERSION]
    if len(builds) != 1:
        raise PatchError("Expected exactly one LC_BUILD_VERSION in {}".format(path))
    offset = builds[0][2]
    platform = struct.unpack_from("<I", data, offset + 8)[0]
    if platform != PLATFORM_IOS:
        raise PatchError("Expected iOS platform marker in {}".format(path))
    struct.pack_into("<I", data, offset + 8, PLATFORM_MACCATALYST)
    path.write_bytes(data)
    return {"file": str(path), "from_platform": PLATFORM_IOS, "to_platform": PLATFORM_MACCATALYST}


def patch_launcher_build_versions(path: Path) -> Dict[str, object]:
    data = bytearray(path.read_bytes())
    _, _, commands = macho_commands(data)
    builds = [item for item in commands if item[0] == LC_BUILD_VERSION]
    if len(builds) != 1:
        raise PatchError("Compiled launcher has no unique LC_BUILD_VERSION")
    offset = builds[0][2]
    struct.pack_into("<I", data, offset + 8, PLATFORM_MACCATALYST)
    struct.pack_into("<I", data, offset + 12, 0x000B0000)  # macOS 11.0
    struct.pack_into("<I", data, offset + 16, 0x000E0000)  # SDK 14.0 compatibility marker
    path.write_bytes(data)
    return {"platform": PLATFORM_MACCATALYST, "minimum": "11.0", "sdk_marker": "14.0"}


def patch_info(bundle: Path, display_name: str) -> Dict[str, object]:
    info_path = bundle / "Info.plist"
    info = read_info(bundle)
    removed = {}
    for key in [
        "LSRequiresIPhoneOS",
        "MinimumOSVersion",
        "DTPlatformName",
        "DTSDKName",
        "DTPlatformVersion",
    ]:
        if key in info:
            removed[key] = info.pop(key)
    info["CFBundleSupportedPlatforms"] = ["MacOSX"]
    info["LSMinimumSystemVersion"] = "12.0"
    info["CFBundleDisplayName"] = display_name
    info["LSApplicationCategoryType"] = "public.app-category.games"
    info["NSHighResolutionCapable"] = True
    with info_path.open("wb") as stream:
        plistlib.dump(info, stream, sort_keys=True)
    return {"removed": removed, "display_name": display_name, "minimum_macos": "12.0"}


def compile_launcher(repo_root: Path, output: Path) -> None:
    run(["xcrun", "--find", "clang"], capture=True)
    run(
        [
            "xcrun",
            "clang",
            "-target",
            "arm64-apple-ios18.0-macabi",
            "-fobjc-arc",
            "-framework",
            "Foundation",
            "-Wl,-rpath,@executable_path/Frameworks",
            repo_root / "src" / "launcher.m",
            "-o",
            output,
        ]
    )
    output.chmod(0o755)
    patch_launcher_build_versions(output)


def copy_app(source: Path, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        ["/bin/cp", "-cR", str(source), str(output)],
        text=True,
        capture_output=True,
    )
    if result.returncode == 0:
        return
    if output.exists():
        shutil.rmtree(output)
    print("APFS clone copy unavailable; falling back to a regular copy.")
    shutil.copytree(source, output, symlinks=True)


def sign_copy(bundle: Path, repo_root: Path, temp_dir: Path) -> None:
    framework = bundle / "Frameworks" / "UnityFramework.framework"
    run(["codesign", "--force", "--sign", "-", "--generate-entitlement-der", framework])

    entitlements = temp_dir / "entitlements.plist"
    shutil.copyfile(repo_root / "src" / "entitlements.plist", entitlements)
    run(
        [
            "codesign",
            "--force",
            "--sign",
            "-",
            "--generate-entitlement-der",
            "--entitlements",
            entitlements,
            bundle,
        ]
    )
    run(["codesign", "--verify", "--deep", "--strict", "--verbose=2", bundle])


def write_manifest(
    path: Path,
    source: Path,
    output: Path,
    info: Dict[str, object],
    patches: Dict[str, object],
) -> None:
    payload = {
        "tool": "DAIBLOS CORE Mac Compatibility",
        "bundle_id": BUNDLE_ID,
        "source": str(source),
        "output": str(output),
        "game_version": info.get("CFBundleShortVersionString"),
        "game_build": info.get("CFBundleVersion"),
        "patches": patches,
        "notice": (
            "Unofficial local compatibility build. Do not redistribute the "
            "game assets. Login and gameplay are not guaranteed."
        ),
    }
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def main() -> int:
    args = parse_args()
    repo_root = Path(__file__).resolve().parent.parent
    source_inner = find_inner_bundle(args.source)
    info = validate_source(source_inner, args.allow_unsupported)
    output = args.output.expanduser().resolve()

    if output == source_inner or source_inner in output.parents:
        raise PatchError("Output must be outside the source app bundle")
    if output.exists() and not args.dry_run:
        raise PatchError(
            "Destination already exists: {}. Remove it or choose another "
            "--output path.".format(output)
        )

    print("Source:       {}".format(source_inner))
    print("Destination:  {}".format(output))
    print(
        "Version:      {} ({})".format(
            info.get("CFBundleShortVersionString"), info.get("CFBundleVersion")
        )
    )
    print("Audio patch:  enableSonicSync and iosEnableSonicSync -> false")
    print("Launch patch: local Catalyst launcher + compatible load marker")

    if args.dry_run:
        find_sonic_sync_config((source_inner / "Data" / "level0").read_bytes())
        print("Dry run passed. The source app was not modified or copied.")
        return 0

    created = False
    try:
        copy_app(source_inner, output)
        created = True
        audio_patch = patch_sonic_sync(output / "Data" / "level0")
        info_patch = patch_info(output, args.display_name)
        with tempfile.TemporaryDirectory(prefix="daiblos-core-compat-") as temp:
            temp_dir = Path(temp)
            compile_launcher(repo_root, output / "DAIBLOSCORE")
            platform_patch = patch_catalyst_platform(
                output / "Frameworks" / "UnityFramework.framework" / "UnityFramework"
            )
            patches = {
                "audio": audio_patch,
                "info_plist": info_patch,
                "unity_framework": platform_patch,
            }
            write_manifest(output / "MacCompatManifest.json", source_inner, output, info, patches)
            sign_copy(output, repo_root, temp_dir)
        run(["xattr", "-dr", "com.apple.quarantine", output], check=False)
        print("Compatibility copy created and signature verified: {}".format(output))
        if args.open:
            run(["open", output])
        return 0
    except Exception:
        if created and output.exists():
            shutil.rmtree(output, ignore_errors=True)
            print("Removed incomplete compatibility copy: {}".format(output), file=sys.stderr)
        raise


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except PatchError as error:
        print("error: {}".format(error), file=sys.stderr)
        raise SystemExit(1)
