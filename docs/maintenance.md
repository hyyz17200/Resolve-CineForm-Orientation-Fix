# Maintaining the orientation fix

[Engineering report](report.md) · [Measurements](../evidence/README.md) · [Publication rules](#public-and-local-files)

## Tested files

Windows x64, DaVinci Resolve Studio 21.2.1.7. Each host image is **615,467,448 bytes**. The historical signature observations below came from Windows Authenticode. The tool checks identities with SHA-256 and site checks. It never signs a file or changes trust policy.

| Local file | Historical signature | SHA-256 |
| --- | --- | --- |
| Original Resolve.exe and retained backup | Valid | `ac49954ae756b9c9e53f66fb207c477df16850deaf260365ae0f9c5a21ff459a` |
| Corrected Resolve.exe | HashMismatch | `23515eff8f38101ac0373424bd3bcdadbba87c781333d921208b64ab84484658` |
| CFHDDecoder64.dll | Valid | `d0790195a4b350e2dea1727c197d1c3dd7666765be4d083dc9791dcf10bd0554` |

Default host location is under Program Files in `Blackmagic Design\DaVinci Resolve`. The decoder is under ProgramData in `Blackmagic Design\DaVinci Resolve\Support\plugins`. Use PowerShell `Get-FileHash` and `Get-AuthenticodeSignature` on your files for an independent check. The [public SDK headers](https://github.com/gopro/cineform-sdk/tree/11574d0295771edccadd17af14af74a539f924c7/Common) at revision `11574d0295771edccadd17af14af74a539f924c7` supplied format names and API declarations. The exact bundled decoder source revision is unknown. No SDK is needed by the tool.

## Design and trade-offs

The [recipe](../src/Orientation.cs) uses file coordinates. Each site's original content must match the pinned image. A single branch displacement is checked directly and the entire 98-byte body is checked by digest before reuse. The program derives the replacement from the user's own input, verifies its digest and requires the exact final file hash. The [R2 record](../evidence/r2.json) lists the differing indices, with no embedded application block.

| Region | File offset | RVA | Length | Bytes different |
| --- | --- | --- | ---: | ---: |
| Skip displacement for non-Bayer formats | `0x6B3A836` | `0x6B3B236` | 1 | 1 |
| Post-call merge and shared dimension handling | `0x6B3A847` | `0x6B3B247` | 98 | 87 |

These coordinates are specific to the pinned host. RVAs are relative to the current module base. The file-offset relationship here applies only to this section of this image. The full diff preserves PE headers, exports, ordinals, unwind records, relocations and certificate bytes. The changed image digest still invalidates the signature.

- The preceding virtual call stays at RVA `0x6B3B244`. Save the effective 32-bit descriptor angle at +0x474 in EBX. The enclosing function already saves RBX and the assignment preserves it. Move the existing assignment call to `0x6B3B258` with the same arguments and target `0x5820690`. Its return RVA changes from `0x6B3B256` to `0x6B3B25D`. Both are within the terminal FH4 state starting at `0x6B3B244`. There is no stack change.
- Restore the saved value at `0x6B3B273` only when final status R15D is zero, requested format at codec +0xC0 is BYR2 and the angle is not −1. Explicit zero survives. BYR4 still takes the metadata call. Other formats jump to the shared tail at `0x6B3B27A`. Keep the shared assignment itself untouched.
- To fit in place, adjacent 32-bit dimensions are transferred together as 64 bits, including the v210 special case. **Access width changes for every format traversing this tail.** Equivalence assumes stable fields and private descriptor ownership. The model treats both calls as opaque. Indirect control flow, concurrent observers and memory safety remain unverified. A vendor source fix has no reason to repack these operations.
- The [file transaction](../src/Files.cs) rejects mismatched input, linked paths, conflicting backups and running Resolve processes before a write. A staged copy comes from the verified sibling backup. The tool rechecks the destination, backup and process state before replacement and verifies both files afterward. Restore requires the exact changed host and exact original backup, even if the decoder changed. Never run concurrently with an updater. File checks are snapshots and cannot guarantee recovery after power loss.

## Why the native raster stays unchanged

The original host's format query at `0x6B3B3D2` accepts BYR2/BYR4 explicitly. Prepare saves width, height and format at codec +0x54C/+0x550/+0x554. The pitch at +0x5DC feeds the native decode. Original seek samples included five RAW, three RGB12 and three YUV10 decodes. The initial decoder investigation gave no evidence that changing format negotiation was needed. Forced RGB, Active Metadata edits and replacement demosaicing are excluded.

| Signed angle | Source metrics from 3840×2160 | Local flip bytes toggled | Effective flags +0xC4, +0xC5 with zero inputs |
| ---: | --- | --- | --- |
| 0 | 3840×2160 | none | 0, 0 |
| +90 | 2160×3840 | +0x470 | 0, 1 |
| 180 | 3840×2160 | both | 1, 1 |
| −90 | 2160×3840 | +0x471 | 1, 0 |

Static observations assume unit scale, no override and no flips. Integer 270 skips the quarter-turn logic. At `0xF425E5–0xF42624` frame dimensions are written separately to frame +0xC4/+0xC8. Source traits have their own width and height at +0x80/+0x84. The path at `0x644D2E3–327` handles an override then swaps these metrics for ±90. At `0x644D484–503` the signed angle selects flips, which combine with settings +0x1628/+0x1629.

ImageUnpacker has another descriptor copy with angle at +0xD04. It swaps both output size pairs at `0x651ADAB–DE2` while recording the input dimensions separately. PerspectiveXformer compares source width times the quality factor with input width at `0x65200A1–EE`. The two swaps act on different records. Swapping sensor dimensions in advance could break that relationship. The exact GPU graph chosen for each frame remains unknown.

## Reproduce offline

Run commands from the repository root on Windows. The file tests use small synthetic text fixtures in an isolated build directory. Close Resolve first because the production process guard is exercised. They do not patch application files.

```powershell
.\tests\run.cmd
python tests/evidence.py
```

For optional analysis use a private Python 3.12 environment. Paths below are examples for privately held copies. The file audit accepts **only** the tested original and corrected images. No executable is launched by these Python tools.

```powershell
python -m venv local/venv
$py = '.\local\venv\Scripts\python.exe'
& $py -m pip install -r analysis/requirements.txt
& $py analysis/locate.py local/original/Resolve.exe
& $py tests/locator.py local/original/Resolve.exe local/fixed/Resolve.exe
& $py analysis/audit.py local/original/Resolve.exe local/fixed/Resolve.exe
& $py analysis/score.py local/source.mov local/frames
```

- [locate.py](../analysis/locate.py) scans executable sections for normalized 137-byte layouts using the BYR2 tag, masked stack slots and relative call target checks. It prints a digest and matching file offsets and RVAs. Changes to compiler output can defeat this comparison. Multiple anchors require review. The locator cannot approve a write or determine whether a build has a defect. Its tests cover the two known images, relocation across a scan boundary, duplicates, an invalid branch, a bad target, data-only sections and malformed input.
- [audit.py](../analysis/audit.py) compares the entire pair with [R2](../evidence/r2.json). It checks 39 original handoff and 75 downstream instruction landmarks, 89 corrected landmarks, RTTI, method pointers, exception states, relocations and direct branch targets. It runs 1,800 synthetic merge combinations and 192 downstream cases covering six signed inputs, two size configurations and 16 Boolean flag combinations. 1,728 merge outcomes agreed completely. The other 72 differed only in angle.
- [score.py](../analysis/score.py) takes a 3840×2160 RGGB16LE MOV decoded at 30 fps from PTS zero and a folder of zero-padded RGB16 2160×3840 TIFFs starting at frame zero. Export one angle per folder with no retiming. It compares green-channel grids against four rotations of a native green site. Verify the winning angle, active box and margin manually. Dark edges, symmetry or low contrast can mislead the 9/255 padding detector or make the best score ambiguous.

## Next-build procedure

1. Keep the signed new build intact. Record host and decoder identities and repeat the [minimal reproduction](report.md#minimal-reproduction-on-the-unmodified-build). No failure means no reason to port this patch.
2. If it fails, scan a private copy offline. Independently identify the request, MOV fallback, format selection, metadata merge and consumer. Correlate the same frames during correct refresh, failing playback and export. Confirm object offsets, signed units, status, ABI, branch targets, exception state, buffer contract and dimension handling from that build. Do not carry over offsets or relax identity checks.
3. Keep any new version separate with its own identities, expected sites, exact diff and output digest. Test privately with authorized copies, a duplicate project, a verified rollback and no changes to trust or licensing. Stop on a host rejection.
4. Repeat [the matrix](../evidence/matrix.csv) on original and corrected hosts. Use source 0°, 90° right, 180° and 90° left with Inspector neutral, then source zero with Inspector +90°, +180° and +270° for RAW, RGB12 and YUV10. Add the sized RAW workaround. Check first pause, Right, Shift+D twice, two active samples, running seek and K stop. Repeat RAW after a refresh with three Right steps, one Left and another refresh. Export three matched RGB16 frames per case. Check direction, crop, color, detail and timing independently.
5. Repeat a sustained turn, project reopen, populated cache, angle changes, another BYR2 source and the intended delivery codec. Restore the original and verify file hashes, signature and behavior. Record failures, sampling gaps and differences alongside successes. Preserve earlier evidence and add a new run identifier.

## Public and local files

The repository intentionally starts with a fresh history. The text allowlist in [`.gitignore`](../.gitignore) is exact. Put private files under `local/` and generated programs under `build/`. Keep project exports, captures, logs, unredacted hashes and vendor files off public remotes. Git ignore rules do not control cloud sync, forced staging, tracked files or old history.

For a new public file, review its full contents, add its exact path to the allowlist and stage it explicitly. Inspect `git diff --cached` and run `python tests/public_tree.py`. Check commit identities separately. Publish reviewed Git objects only. Never upload a working-directory archive, local tool build or modified application. When filing issues use build numbers, normalized observations and the smallest reproduction. Remove names, paths, serials, project IDs and identifying media details.
