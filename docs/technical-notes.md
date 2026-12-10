# Technical notes

## Observed failure in the unmodified app

Repeated process samples of DAIBLOS CORE 3.5.1 build 45 on macOS 27.2.1 reached
a wait involving these frames:

```text
UnityFramework
  -> AudioOutputUnitStop
  -> AQMixEngine_Base::RemoveRunningClient
  -> AQMixEngine_Base::DevLock
  -> __ulock_wait2
```

The CRI Server Manager thread was concurrently in an audio graph setup path
under `AudioOutputUnitStart`, while the audio render callback waited on a
UnityFramework mutex at that moment. This is strong evidence of an audio
initialization or state-transition wait, but it is not enough to identify one
specific defective line.

The app's Unity `AudioManager` already has `m_DisableAudio = true`, so the
generic advice to disable Unity's standard audio is already satisfied by the
shipped client.

## Tested compatibility changes

The generated copy combines four changes:

1. Replace the thin iOS launcher with a minimal launcher that loads the copied
   app's `UnityFramework.framework`.
2. Mark the launcher and copied app as Mac Catalyst compatible.
3. Use a legacy-compatible launcher deployment and SDK marker. A launcher with
   a newer marker stopped with `UIScene life cycle is required`.
4. Change these CRIWARE initializer values from true to false:
   - `enableSonicSync`
   - `iosEnableSonicSync`

The resulting copy displayed the first agreement dialog. After the user accepted
it, the resource updater appeared and advanced to 2.34 percent in the recorded
session. Login, a battle, purchases, long sessions, and future updates remain
unverified.

## Why it only patches one exact configuration block

The `.app` uses IL2CPP without MonoBehaviour type trees for this component. The
patcher does not edit metadata at guessed offsets. It scans the startup scene
for a set of surrounding values and requires exactly one matching 408-byte
CRIWARE initializer block. If the count is zero or greater than one, it stops.

This prevents the tool from silently editing a different object after a game
update. The current version is still explicitly allow-listed; a future version
should be tested before adding it.

## Network checks

The primary and backup server-list URLs in the installed app's `MJEnv.txt`
returned HTTP 200 through direct networking, the system proxy, and native
`URLSession` tests:

```text
https://cdn.megagamelog.com/cross/release/sl.json
https://cdn2.megagamelog.com/cross/release/sl.json
```

The compatibility copy then advanced into the actual resource updater. These
checks do not prove that every resource, login address, account flow, or ISP
works.

## Attribution limits

The successful run used the combined launch and audio changes. No single-variable
test has established that SonicSYNC is the only cause. A proper upstream fix
should be validated in the developer's debug build, preferably by detecting the
Mac runtime before disabling SonicSYNC and by reviewing thread lock ordering in
CRIWARE initialization.
