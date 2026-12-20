"""Measure a short RAW source-angle render against the native RGGB green plane."""
import argparse
from itertools import islice
import json
from pathlib import Path

import av
import numpy as np

POS = (np.arange(96) + .5) / 96


def measure(frame, path):
    if (frame.width, frame.height, frame.format.name) != (3840, 2160, 'bayer_rggb16le'):
        raise ValueError('Expected 3840x2160 RGGB16LE')
    plane = frame.planes[0]
    raw = np.frombuffer(plane, '<u2').reshape(2160, plane.line_size//2)
    green = raw[::2, 1:3840:2]
    ref = green[(POS*1080).astype(int)[:, None], (POS*1920).astype(int)]
    with av.open(str(path)) as f:
        image = next(f.decode(video=0))
        if (image.width, image.height, image.format.name) != (2160, 3840, 'rgb48le'):
            raise ValueError('Expected portrait 16-bit RGB TIFF')
        pixels = image.to_ndarray(format='rgb48le')
    mask = (pixels > 9*257).any(axis=2)
    y, x = np.flatnonzero(mask.any(axis=1)), np.flatnonzero(mask.any(axis=0))
    if not len(x) or not len(y):
        raise ValueError('Empty image')
    w, h = int(x[-1]-x[0]+1), int(y[-1]-y[0]+1)
    samples = pixels[(y[0]+POS*h).astype(int)[:, None], (x[0]+POS*w).astype(int), 1]
    scores = [np.corrcoef(samples.ravel(), np.rot90(ref, -k).ravel())[0, 1] for k in range(4)]
    if not np.isfinite(scores).all():
        raise ValueError('Indeterminate direction')
    return dict(cw=int(np.argmax(scores))*90, box=[int(x[0]), int(y[0]), w, h],
                correlation=round(float(max(scores)), 6),
                margin=round(float(max(scores)-sorted(scores)[-2]), 6))


def score(mov, folder):
    frames = sorted(p for p in folder.iterdir() if p.suffix.lower() in {'.tif', '.tiff'})
    if not frames:
        raise ValueError('Supply a folder of zero-padded TIFFs starting at source frame zero')
    with av.open(str(mov)) as clip:
        for i, (frame, path) in enumerate(zip(islice(clip.decode(video=0), len(frames)), frames, strict=True)):
            if frame.pts * frame.time_base * 30 != i:
                raise ValueError('Expected continuous 30 fps from timestamp zero')
            yield dict(index=i, **measure(frame, path))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('movie', type=Path)
    parser.add_argument('tiff_folder', type=Path)
    args = parser.parse_args()
    print(json.dumps(list(score(args.movie, args.tiff_folder)), indent=2))
