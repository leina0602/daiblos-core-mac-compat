import importlib.util
import struct
import tempfile
import unittest
from pathlib import Path


MODULE_PATH = Path(__file__).resolve().parent.parent / "scripts" / "apply.py"
SPEC = importlib.util.spec_from_file_location("daiblos_core_apply", MODULE_PATH)
assert SPEC and SPEC.loader
APPLY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(APPLY)


def write_u32(data, offset, value):
    struct.pack_into("<I", data, offset, value)


def macho_with_build(platform=APPLY.PLATFORM_IOS, minimum=0x00120000, sdk=0x00120000):
    data = bytearray(56)
    write_u32(data, 0, 0xFEEDFACF)
    write_u32(data, 16, 1)
    write_u32(data, 20, 24)
    write_u32(data, 32, APPLY.LC_BUILD_VERSION)
    write_u32(data, 36, 24)
    write_u32(data, 40, platform)
    write_u32(data, 44, minimum)
    write_u32(data, 48, sdk)
    write_u32(data, 52, 1)
    return data


class SonicSyncPatchTests(unittest.TestCase):
    def test_finds_and_patches_unique_configuration(self):
        data = bytearray(1024)
        base = 256
        for offset, value in APPLY.CONFIG_MARKERS.items():
            write_u32(data, base + offset, value)

        self.assertEqual(APPLY.find_sonic_sync_config(data), base)
        with self.subTest("field offsets"):
            self.assertEqual(data[base + 192], 1)
            self.assertEqual(data[base + 220], 1)

    def test_rejects_ambiguous_configuration(self):
        data = bytearray(2048)
        for base in (256, 1024):
            for offset, value in APPLY.CONFIG_MARKERS.items():
                write_u32(data, base + offset, value)
        with self.assertRaises(APPLY.PatchError):
            APPLY.find_sonic_sync_config(data)

    def test_patch_updates_both_booleans(self):
        data = bytearray(1024)
        for offset, value in APPLY.CONFIG_MARKERS.items():
            write_u32(data, 256 + offset, value)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "level0"
            path.write_bytes(data)
            result = APPLY.patch_sonic_sync(path)
            patched = path.read_bytes()
        self.assertEqual([item["offset"] for item in result["changes"]], [448, 476])
        self.assertEqual(patched[448], 0)
        self.assertEqual(patched[476], 0)


class MachOPatchTests(unittest.TestCase):
    def test_launcher_versions_are_rewritten(self):
        data = macho_with_build()
        commands = APPLY.macho_commands(data)[2]
        self.assertEqual(commands[0][2], 32)
        self.assertEqual(struct.unpack_from("<I", data, 40)[0], APPLY.PLATFORM_IOS)

    def test_build_versions_have_expected_layout(self):
        data = macho_with_build(platform=APPLY.PLATFORM_MACCATALYST, minimum=0x000B0000, sdk=0x000E0000)
        self.assertEqual(data[40:56], bytes([
            6, 0, 0, 0,
            0, 0, 11, 0,
            0, 0, 14, 0,
            1, 0, 0, 0,
        ]))

    def test_compatibility_launcher_rewrites_build_command(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "launcher"
            path.write_bytes(macho_with_build())
            APPLY.patch_launcher_build_versions(path)
            data = path.read_bytes()
        self.assertEqual(struct.unpack_from("<6I", data, 32), (
            APPLY.LC_BUILD_VERSION,
            24,
            APPLY.PLATFORM_MACCATALYST,
            0x000B0000,
            0x000E0000,
            1,
        ))

    def test_framework_platform_is_changed_to_catalyst(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "UnityFramework"
            path.write_bytes(macho_with_build())
            APPLY.patch_catalyst_platform(path)
            data = path.read_bytes()
        self.assertEqual(struct.unpack_from("<I", data, 40)[0], APPLY.PLATFORM_MACCATALYST)


if __name__ == "__main__":
    unittest.main()
