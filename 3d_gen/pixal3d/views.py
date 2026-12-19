"""Validate camera poses and preserve the original framing for Tencent's load_views."""
import json
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps


def orbit_views(paths):
    """Match Tencent's example Blender rig. Files are in +90 degree azimuth order."""
    frames = []
    for path, c, s in zip(paths, [1, 0, -1, 0], [0, 1, 0, -1], strict=True):
        d = 3.1192049980163574
        frames.append(dict(file_path=str(path.absolute()), transform_matrix=[
            [c, 0, s, s*d], [s, 0, -c, -c*d], [0, 1, 0, 0], [0, 0, 0, 1]]))
    return dict(camera_angle_x=math.radians(20), mesh_scale=1., frames=frames)


def prepare(directory, orbit, count, temp):
    """Create a sanitized input directory. Frame 0 is also the Hi3D reference."""
    if directory:
        directory = directory.resolve(strict=True)
        meta = json.loads((directory / 'transforms.json').read_text())
    else:
        meta = orbit_views(orbit)
    if not isinstance(meta, dict) or not isinstance(meta.get('frames'), list):
        raise ValueError("transforms.json needs a frames array")
    frames = meta['frames']
    count = len(frames) if count is None else count
    if not 2 <= count <= len(frames):
        raise ValueError("Select at least two views and no more than the available frames")
    scale = float(meta.get('mesh_scale', 1))
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError("mesh_scale must be positive")
    result, seen = [], set()
    for i, frame in enumerate(frames[:count]):
        if not isinstance(frame, dict):
            raise ValueError(f"Bad frame {i}")
        file = Path(frame['file_path'])
        if directory:
            file = (directory / file).resolve(strict=True)
            if not file.is_relative_to(directory):
                raise ValueError(f"Frame {i} is outside the views directory")
        if file.resolve() in seen:
            raise ValueError(f"Repeated image path at frame {i}")
        seen.add(file.resolve())
        angle = float(frame.get('camera_angle_x', meta.get('camera_angle_x', 0)))
        if not 0 < angle < math.pi:
            raise ValueError(f"Frame {i} needs camera_angle_x in radians between 0 and pi")
        matrix = np.asarray(frame['transform_matrix'], dtype=np.float64)
        if (matrix.shape != (4, 4) or not np.isfinite(matrix).all()
                or not np.allclose(matrix[3], [0,0,0,1])
                or not np.allclose(matrix[:3,:3].T @ matrix[:3,:3], np.eye(3), atol=0.005)
                or np.linalg.det(matrix[:3,:3]) < 0 or np.linalg.norm(matrix[:3,3]) < 1e-6):
            raise ValueError(f"Frame {i} needs a rigid 4x4 camera-to-world matrix")
        if any(np.allclose(matrix, f['transform_matrix']) for f in result):
            raise ValueError(f"Frame {i} repeats a camera pose")
        name = f"view{i:03d}.png"
        with Image.open(file) as src:
            rgba = ImageOps.exif_transpose(src).convert("RGBA")
            lo, hi = rgba.getchannel('A').getextrema()
            if lo == 255 or hi == 0:
                raise ValueError(f"Use a transparent cutout with a visible foreground for {file}")
            rgba.save(temp / name)
        result.append(dict(file_path=name, transform_matrix=matrix.tolist(), camera_angle_x=angle))
        if i == 0:
            reference = file
            distance = np.linalg.norm(matrix[:3, 3])
            expected = [[1, 0, 0, 0], [0, 0, -1, -distance], [0, 1, 0, 0], [0, 0, 0, 1]]
            if not np.allclose(matrix, expected, atol=1e-4):
                print("Warning: the first camera is not canonical. Use a front view at (0,-d,0).")
    (temp / "transforms.json").write_text(json.dumps(dict(mesh_scale=scale, frames=result)))
    print(f"Validated {count} views. Hi3D reference: {reference}", flush=True)
    return count, reference
