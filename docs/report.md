# Resolve Studio drops CineForm Bayer source rotation during playback and rendering

**For Blackmagic Design engineering · Windows x64 · Studio 21.2.1.7**

A source angle selected in **Clip Attributes → Image Orientation** survives in the UI, but the frame delivered for processing can carry zero. The paused viewer can recover on a grading redraw, masking a wrong export. **All 39 matched pairs of 180° and 0° TIFFs had identical decoded pixels.** Both quarter turns collapsed to landscape. Ordinary CineForm RGB12 and YUV10 controls passed.

**Where to start in source** — Inspect the CineForm read immediately after native Bayer decode. When the host merges the codec's template into the local frame descriptor, the template's zero replaces the effective source angle. Preserving the signed angle across that one assignment corrected the measured playback and render failures. The original signed CineForm decoder remained in use.

[Run data](../evidence/README.md) · [Caller and downstream details](maintenance.md) · [Local patch logic](../src/Orientation.cs) · [Revert instructions](../README.md#restore-or-upgrade)

## Minimal reproduction on the unmodified build

Use an asymmetric MotionCam CineForm RAW MOV, e.g. readable text near one corner. The observed file was CFHD, RGGB 12-bit, 3840×2160 at 30 fps with a −90° display matrix. The MotionCam app version is unknown. The test machine ran Windows 11 x64 build 26200 with an RTX 3060 and driver 32.0.16.1742.

1. Create a disposable 2160×3840, square-pixel, 30 fps timeline. Use Scale to Fit, DaVinci YRGB, Rec.709 Gamma 2.4, original media, cache off, no proxies, grade or LUT. Put the MOV at 01:00:00:00. Keep Inspector rotation at zero, zoom 1 and flips off.
2. Set source orientation to **0°**. On Edit, step right, press Shift+D twice, play, seek during playback, stop with K and press Shift+D twice again. Export the first three frames as RGB 16-bit TIFF at timeline resolution with sizing enabled.
3. Change only source orientation to **180°**. Reopen Clip Attributes to confirm it. Repeat the sequence and export to a different folder while the paused viewer is correct. Compare decoded pixels at the same frame indices.
4. Repeat for 90° right and left. Substitute ordinary CineForm RGB12 and YUV10 clips. Finally hold the source at zero and rotate with Inspector as an independent control.

**Expected** — At 180° the picture turns upside down relative to 0° while the active area stays put. Refresh, play, stop and export agree. Each quarter turn fills the portrait canvas in the opposite direction from the other.

| Stage | Observed on original RAW at nonzero source angle |
| --- | --- |
| Initial pause and single steps | Sequence dependent. At one timecode stepping forward gave 0° and stepping back gave 180°. |
| Grading bypass toggled twice | Requested angle returned without moving the playhead. |
| Play, running seek and immediate stop | 0° in all three baseline angle cases. The 180° repeat gave 0° in 15 of 15 playing captures. |
| TIFF | Successful job, unrotated content. Active box (0, 1312, 2160, 1216) on a 2160×3840 canvas. |

The [repeat](../evidence/repeat.json) caught the 180° failure by 01:00:00:04. At 01:00:01:16 the stopped image matched 0° exactly, then a redraw restored 180°. A user also reported reproduction by setting an explicit angle after removing the MOV matrix. That last variant was outside the measured baseline.

## Debugging sequence

**1. Separate angle loss from sizing.** A half turn keeps the dimensions. The [39 frame pairs](../evidence/handoff.json) cover indices 0–2, 157–168 and 256–279. The 0° exports agreed in direction with corresponding native Bayer green samples. For [opposite quarter turns](../evidence/quarters.json), 24/24 pairs matched each other exactly. Each differed from 0° only at rows 1312 and 2527. Both scored highest at 0°. The edge difference is unexplained.

**2. Check native decoding.** In separate original-host seeks the requested and returned formats agreed. RAW used BYR2 at 7,680 bytes/row, RGB12 used b64a at 30,720 and YUV10 used v210 at 10,240. All were 3840×2160. During follow-up sampling, 49 full BYR2 buffer digests across 32 indices agreed with two independent decodes per index. These asynchronous observations support keeping native decoding. They cannot establish buffer ownership or absolute color accuracy.

**3. Compare the same compressed input.** Match packets locally by size and a digest of the first and last 2,048 bytes, then track the request, working descriptor, template and output frame. The two main 0°/180° passes shared 69 packet indices. At packet 75 the MOV reader reported +90° in both passes. The codec template held zero. The independent 180° request stayed 180° even after the local angle became zero.

| Original host, sampled reads | Request | Local before → after | Playing samples | Samples during render polls |
| --- | ---: | ---: | ---: | ---: |
| 0° | 0 | 0 → 0 | 72 | 6 |
| Right | +90 | +90 → 0 | 73 | 4 |
| Half turn | 180 | 180 → 0 | 72 | 6 |
| Left | −90 | −90 → 0 | 78 | 5 |

62 packet indices were common to all four playing passes. See `traces.full180.examples.75` and `traces.full0.examples.75` in [handoff](../evidence/handoff.json), and both `examples.69` entries in [quarters](../evidence/quarters.json). The nested assignment was sampled at indices 276 and 277 during the 180° export. Reads were sequential. Concurrent prefetch and viewer work prevent a one-to-one mapping of a sampled worker call to a TIFF.

**4. Locate the first observed loss.** The addresses below are **original Resolve.exe RVAs** for the [pinned image](maintenance.md#tested-files). At runtime add the loaded module base. Offsets with a plus sign are relative to the named object. Field names describe observed roles.

| Stage | Static evidence corroborated by sampled state |
| --- | --- |
| Request | `0xF40ED5–DC` copies settings +0x162C to local descriptor +0x474. The MOV reader at `0x6B86F46–57` supplies +0x348 only for an unresolved −1. Explicit zero matters. |
| Native read | `0x6B87AEE → 0x6AFC1C0`, virtual dispatch at `0x6AFC2D9` to `0x6B3AAF0`. Decoder call at `0x6B3B0ED`. |
| Bayer merge | `0x6B3B229–235` selects BYR2 or BYR4. After `0x6B3B244` the caller passes codec +0x5E0 as source and the local descriptor as destination to `0x5820690` at `0x6B3B251`. |
| **Overwrite** | The assignment preserves destination +0x384. Its nested copy at `0x581C490` reads source +0x474 at `0x581CA52` and writes destination +0x474 at **`0x581CA58`**. This source field is codec +0xA54. |
| Propagation | `0xF41E0E–1C` transfers the result into frame +0xE8. The resulting angle at frame +0x55C is zero while the request at frame +0x20BC remains set. |

**Interpretation** — The exact store follows from static data flow and observed transitions around return addresses. No instruction watchpoint was used. The targeted correction and original-host rollback further support the caller-specific diagnosis. A cache path at `0x6167889–94` and fallback at `0xF42BD6–DD` can restore a request. Which one, if either, produced the successful redraw remains unknown.

## Suggested source-level correction

Keep the effective signed angle on the current read. Apply the existing codec metadata merge. Preserve existing error handling and fallback for an unresolved angle. The following pseudocode describes the tested rule within the Bayer branch. The names are illustrative.

```text
effective = local.angle
mergeCodecMetadata(local, codec.template)
if readSucceeded and requestedFormat == BYR2 and effective != -1
    local.angle = effective
continueWithNativeDimensions()
```

Explicit 0° must override the container. Keep −90° signed, since the downstream code checks for ±90. Leave shared descriptor assignment, sensor order, dimensions, pitch, pixel formats, demosaic, flip semantics and Inspector transforms intact. Check BYR4 separately before extending the rule. The local binary implementation has a space constraint and changes access width in a shared dimension tail. A source fix can avoid that compromise.

## Verification and limits

| Run | Outcome |
| --- | --- |
| [R3](../evidence/r3.json), isolated host | All four angles passed five playing captures and 24 TIFFs each. |
| [R4](../evidence/r4.json), full controls | 22 short cases, 208 viewer observations, 66 TIFFs. All 57 unaffected TIFFs matched baseline pixels. All 786 frames in a separate right-turn export had the correct direction and full canvas. |
| R4, original host again | The 180° defect returned in playback, running seek, stop and all three TIFFs. |
| [R6](../evidence/r6.json), installed change | 64/64 sampled views across four angles and 12/12 TIFFs agreed with R4. Reopen and Smart cache trials showed no stale direction. Two clips each passed 60/60 H.264 frames at 90° right. |

The local user confirmed the correction. No guarantee extends to other builds or cameras, every delivery codec, memory safety or sustained production use. Cache reads were not traced. A vendor regression test should compare actual rendered pixels with pause, redraw, forward/back steps, continuous play and running seeks, across cold and populated caches. Include explicit zero, unresolved metadata, signed quarter turns, 180°, independent Inspector transforms, ordinary RGB/YUV and failure paths.
