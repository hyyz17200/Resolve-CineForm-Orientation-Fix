# CineForm RAW orientation fix for DaVinci Resolve

[简体中文](README.zh-CN.md) · [Bug report for Blackmagic Design](docs/report.md) · [Test results](evidence/matrix.csv) · [Maintenance guide](docs/maintenance.md)

A MotionCam CineForm RAW clip can look upright when paused and turn sideways when you press Play. Resolve can also finish a render successfully with every frame facing the wrong way. This project preserves **Clip Attributes → Image Orientation** during native Bayer decoding, including playback, seeking and export.

**Unofficial, independent and source only.** Tested on **DaVinci Resolve Studio 21.2.1.7 for Windows x64**. The tool accepts one exact executable and decoder combination. No other version, edition or platform is supported. The repository contains no installer, compiled tool, vendor software, footage or project files.

> [!WARNING]
> Applying the fix changes your installed `Resolve.exe` for **all projects** and invalidates its Blackmagic Design signature. The original is backed up locally. Use only on a copy you are authorized to modify. If your environment requires a valid signature, use the workaround below. Respect any Windows or organization policy that blocks the change.

## First check whether you need it

Use a duplicate project. Import an asymmetric RAW MOV directly, disable proxies and render cache, and set Inspector rotation to zero. Compare **Image Orientation** at 0° and 180°. Play, seek and export the same three frames to separate folders. If 180° looks correct after pressing Shift+D twice but plays and exports like 0°, this is the symptom we reproduced. If your signed build works, leave it unchanged.

**Workaround without changing Resolve** — Set source orientation to 0° and rotate under **Inspector → Transform**. Check framing and export a sample. For a 3840×2160 shot on a 2160×3840 Scale to Fit timeline, −90° and linked zoom 1.7778 gave a full clockwise portrait. Other timelines can require different zoom.

## Apply on Windows

1. Back up your project. Save and exit Resolve. Leave at least 1.5 GB free on its drive. Avoid running an installer or updater during this process.
2. On GitHub choose **Code → Download ZIP**. Extract the whole folder to a writable local drive. Review [Start.cmd](Start.cmd) and the [source](src). The launcher compiles the tool locally using the Windows .NET Framework 4.8 C# compiler. No Python, Visual Studio, SDK or download step is needed by the launcher.
3. Double-click **Start.cmd** to check status. It starts with a read-only check of Resolve. For a custom install press **P** and paste the full path to `Resolve.exe`. Continue only if you see **Eligible to apply**. Already fixed means you can exit.
4. For a protected installation, close the window and right-click **Start.cmd → Run as administrator**. Select the same file again if needed. Press **A**, verify the target path, then type **APPLY**. An empty response cancels. Wait for **Patch applied - SHA-256 verified**.
5. Launch Resolve normally. In a project copy remove any rotation and zoom used solely as compensation. Keep intentional transforms. Set the desired source angle, play, seek, reopen and inspect a short export before committing to a full job.

The tool stages changes on the same drive. It verifies the original, the two edit locations, the decoder, the backup and the finished file. It leaves `CFHDDecoder64.dll`, media and projects alone. The change affects BYR2 reads through this host path, including potential sources beyond MotionCam.

## Restore or upgrade

Close Resolve. Run **Start.cmd** with the same permissions and path, press **R** and type **RESTORE**. Wait for **Original restored - SHA-256 verified**. This keeps `Resolve.exe.bak` beside the program. Recheck the original and revisit any project that relied on the fix.

Restore **before updating** when possible. Test a new signed version first. Never copy a backup from an older version over an updated installation.

| If you see this | What to do |
| --- | --- |
| Unsupported file or decoder | Stop. Check the [tested identities](docs/maintenance.md#tested-files). A matching version label alone is insufficient. |
| Missing or conflicting backup | A missing backup is normal before first use. Preserve any conflicting file. For an already changed installation without a verified backup, use the official installer. |
| Access denied or file busy | Close Resolve and any updater. Check write access. If a security policy blocks the operation, leave it in place. |
| Interrupted write or verification failure | Leave Resolve closed. Run the check again. Restore only a recognized patched file with its verified backup. Otherwise repair with the official installer. |
| Compiler missing or build failed | Extract all files locally. Check the .NET Framework installation and write permission. Use the Inspector workaround if compilation is unavailable. |

## For engineers

Start with the [vendor report](docs/report.md) for the minimal reproduction, first observed angle loss and suggested source-level correction. The [maintenance guide](docs/maintenance.md) covers the patch, independent file audit, regression protocol, offline locator and publication rules. The [evidence index](evidence/README.md) links original, corrected and rollback observations.

For command-line use, build with `.\Start.cmd --build`. Then run `.\build\Orientation.exe --check`, `--apply` or `--restore`. Each accepts an optional quoted executable path. Writes still require interactive confirmation. Exit codes are 0 for success, 1 for a failed operation, 2 for invalid arguments and 3 for cancellation.

[MIT](LICENSE) covers the project's original contributions. Blackmagic Design has not authorized or endorsed this project. Product names identify the affected software. No rights to third-party software or media are granted.
