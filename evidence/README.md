# Evidence index

These are measurements on **Windows Studio 21.2.1.7**. Start with the [engineering report](../docs/report.md) for the reproduction and interpretation. The [matrix](matrix.csv) has 7 early user observations followed by 80 measured rows. Several rows describe different stages of one run. They are not independent reproductions. A blank field means that stage was outside the recorded comparison. MIXED means the sequence affected the result.

| Record | What to check |
| --- | --- |
| [P0](p0.json) | 22 baseline cases. Compare rows 0–3 with Inspector at zero. RAW playback, running seek, stop and export lose all three nonzero angles. Rows 4–7 cover independent RAW Inspector transforms, including the sized workaround. The rest are RGB12 and YUV10. |
| [Repeat](repeat.json) | Same-timecode comparisons, stopped jumps and both directions of stepping. A replay of one retained RGB12 Inspector TIFF had one differing blue bit in padding. Clearing that bit in a copy matched the stored baseline digest. The cause is unknown. |
| [Handoff](handoff.json) | Original 0° and 180° passes. Cross-check packet indices, nested return observations, downstream angles, viewer directions and 39 TIFF pairs. One incomplete control observation during export was excluded from the main count. |
| [Quarter turns](quarters.json) | Signed +90 and −90 before merge, zero after. One startup observation lacked the downstream signal and was excluded. Render polling captured the transition but missed the nested return pair in both passes. |
| [R2](r2.json) | Static audit of the R1 design. Contains exact differing indices relative to each file offset, dimension model results and unchanged-control counts. Run [audit.py](../analysis/audit.py) to reproduce locally. |
| [R3](r3.json) | Isolated host, all four RAW source angles, stopped jumps, sampled playing frames and 96 TIFFs at indices 256–279. Minimum playing correlation 0.99660. |
| [R4](r4.json) | Full matrix on the isolated host, including running seeks, relative color and detail, sustained playback, 786 TIFFs and a return to the original signed application. The rollback entry deliberately records failures. |
| R5 | Before installation, both application trees contained 3,649 paths. The 3,647 supporting files matched by SHA-256 after excluding the executable and changing log. Separate installations shared the project library and external plugins. The signed decoder was unchanged. |
| [R6](r6.json) | Installed fix, project reopen, Smart cache, source changes and two H.264 outputs. The signed original remained as a verified backup. The local user subsequently confirmed the result. |

## Reading the data

- CSV references use a relative JSON filename and a zero-based JSON pointer. `cw` and `clockwise` measure displayed degrees clockwise. Positive Inspector rotation goes counterclockwise. At source zero and Inspector +90 expect 270 clockwise. The host descriptor uses signed −90 for this direction.
- `box` is [left, top, width, height] in pixels. The viewer region was 795×1413 and the output canvas 2160×3840. `tc` is timeline timecode, not wall time. `margin` is the winning correlation minus the next best. Scores measure orientation, independently of framing.
- In `traces`, `full` names a playback pass and `job` the 24-frame job. `pre`, `trace` and `later` start with local angle, width and height. `bracket` rows contain two sampled return RVAs (second may be absent), local angle and width. The last two values of `output_signal` are frame angle and independent request. These sequential samples do not provide an instruction trace.
- Equal `refNNNN` identifiers stand for equal historical digests, including across files. The same mapping was used throughout this snapshot. They let readers check equality without disclosing hashes of private images or footage. They cannot authenticate the underlying pixels. Media, raw process dumps, application files, original instruction sequences, project IDs, private paths and wall-clock logs are excluded.
- Run `python tests/evidence.py` from the repository root with Python 3.12 to check the references and numerical relationships without Resolve, media or extra packages.

## What was measured

P0 compared 96×96 samples with four rotations of the source-zero reference. Later RAW comparisons used a native RGGB green site at the displayed timecode or exact render index to avoid comparing different moving frames. RGB48LE equality covers decoded pixel bytes, including padding, independently of TIFF container metadata. Control direction used the baseline zero-angle reference. Details and reproduction commands are in the [maintenance guide](../docs/maintenance.md).

In R4 all 57 unaffected short outputs matched their stored P0 pixels. The three right turns matched the sized workaround exactly. Left turns matched it after a half turn. For 180° versus rotated 0°, the largest channel difference was one RGB16 code. The mean absolute difference was 0.000038 on a 0–255 scale and the RMS first-difference ratios were 1.000000 to six decimal places. These are relative comparisons.

At 90° right, the R4 long render had 786 distinct decoded frames and a minimum correlation of 0.992596. All 24 overlapping R3 frames matched. The 33 playing samples covered indices 15–735 over 23.998 seconds, a 30.002 fps playhead rate. The export took 162.315 seconds including file I/O. This single observation cannot rule out dropped frames. During return to the signed host one startup stalled. A retry succeeded and reproduced the defect. Its cause is unknown.

In R6 the first 100 of 786 cache files retained sizes and timestamps on replay. All eight active captures across the two cache passes showed portrait. Actual cache reads were unobserved. Right-turn H.264 frames 0–59 on each of two clips had content on every edge and minimum correlations of 0.998541 and 0.991804. The installed executable was verified in use. The historical return to the signed host used a separate installation path. It did not exercise in-place restoration of this installation.
