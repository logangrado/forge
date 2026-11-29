"""Headless orthographic mesh snapshots."""

import sys
import tempfile
from pathlib import Path

import numpy as np
from build123d import export_stl
from OCP.RWStl import RWStl
from PIL import Image

from forge.build import load_model, part_from_value
from forge.model import Model, load_config

COLORS = np.array(
    [[83, 149, 200], [230, 155, 80], [117, 181, 130], [190, 130, 180], [210, 193, 91], [120, 190, 195]], dtype=float
)


def read_mesh(path):
    mesh = RWStl.ReadFile_s(str(path))
    if mesh is None or not mesh.NbTriangles():
        raise ValueError(f"Invalid or empty STL: {path}")
    vertices = np.array([mesh.Node(i).Coord() for i in range(1, mesh.NbNodes() + 1)])
    indices = np.array([mesh.Triangle(i).Get() for i in range(1, mesh.NbTriangles() + 1)]) - 1
    triangles = vertices[indices]
    if not np.isfinite(triangles).all():
        raise ValueError(f"Non-finite STL coordinates: {path}")
    areas = np.linalg.norm(np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]), axis=1)
    triangles = triangles[areas > 0]
    if not len(triangles):
        raise ValueError(f"STL has no nondegenerate triangles: {path}")
    return triangles


def load_scene(target, config, selected):
    path = Path(target).expanduser()
    if path.is_file():
        if path.suffix.lower() != ".stl" or config or selected:
            raise ValueError("STL targets do not accept CONFIG or --part")
        return [(read_mesh(path), COLORS[0])], path.stem
    model_path = part_from_value(None, None, target)
    sys.path.extend([str(model_path), str(model_path.parent)])
    try:
        module = load_model(model_path)
        model = module.build(load_config(config, module.Config) if config else module.Config())
        if not isinstance(model, Model):
            raise ValueError("Model must return forge.model.Model")
        parts = [part for part in model.parts if selected is None or part.name == selected]
        if not parts:
            raise ValueError(f"Unknown part {selected!r}; available: {', '.join(p.name for p in model.parts)}")
        scene = []
        with tempfile.TemporaryDirectory() as temp:
            for index, part in enumerate(parts):
                for instance in part.instances:
                    stl = Path(temp) / "part.stl"
                    if not export_stl(instance.location * part.shape, stl, tolerance=0.01, angular_tolerance=0.1):
                        raise ValueError(f"STL export failed for {part.name}")
                    scene.append((read_mesh(stl), COLORS[index % len(COLORS)]))
        return scene, model_path.name
    finally:
        del sys.path[-2:]


def render(scene, direction, size=800):
    direction = np.asarray(direction, dtype=float)
    if (
        not np.isfinite(direction).all()
        or not np.isfinite(np.linalg.norm(direction))
        or np.linalg.norm(direction) < 1e-12
    ):
        raise ValueError("Camera position and target must be finite and distinct")
    forward = direction / np.linalg.norm(direction)
    up = np.array([0.0, 0.0, 1.0])
    if np.linalg.norm(np.cross(up, forward)) < 1e-12:
        up = np.array([0.0, 1.0, 0.0])
    right = np.cross(up, forward)
    right /= np.linalg.norm(right)
    up = np.cross(forward, right)
    triangles = np.concatenate([mesh for mesh, _ in scene])
    projected = np.stack((triangles @ right, triangles @ up, triangles @ forward), axis=-1)
    lo = projected[:, :, :2].min(axis=(0, 1))
    hi = projected[:, :, :2].max(axis=(0, 1))
    extent = (hi - lo).max()
    if not np.isfinite(extent) or extent <= 1e-12:
        raise ValueError("Mesh has degenerate projected bounds")
    scale = (size - 80) / extent
    center = (hi + lo) / 2
    image = np.full((size, size, 3), 245, dtype=np.uint8)
    depth = np.full((size, size), -np.inf)
    offset = 0
    light = np.array([0.35, -0.4, 0.85])
    light /= np.linalg.norm(light)
    for mesh, color in scene:
        count = len(mesh)
        points = projected[offset : offset + count].copy()
        offset += count
        points[:, :, 0] = (points[:, :, 0] - center[0]) * scale + size / 2
        points[:, :, 1] = size / 2 - (points[:, :, 1] - center[1]) * scale
        normals = np.cross(mesh[:, 1] - mesh[:, 0], mesh[:, 2] - mesh[:, 0])
        lengths = np.linalg.norm(normals, axis=1)
        for p, normal, length in zip(points, normals, lengths):
            if length < 1e-15:
                continue
            x0 = max(0, int(np.floor(p[:, 0].min())))
            x1 = min(size - 1, int(np.ceil(p[:, 0].max())))
            y0 = max(0, int(np.floor(p[:, 1].min())))
            y1 = min(size - 1, int(np.ceil(p[:, 1].max())))
            if x0 > x1 or y0 > y1:
                continue
            a, b, c = p
            den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(den) < 1e-12:
                continue
            x = np.arange(x0, x1 + 1)[None, :] + 0.5
            y = np.arange(y0, y1 + 1)[:, None] + 0.5
            w0 = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / den
            w1 = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / den
            w2 = 1 - w0 - w1
            z = w0 * a[2] + w1 * b[2] + w2 * c[2]
            region = depth[y0 : y1 + 1, x0 : x1 + 1]
            mask = (w0 >= 0) & (w1 >= 0) & (w2 >= 0) & (z > region)
            region[mask] = z[mask]
            shade = 0.42 + 0.58 * abs(normal @ light / length)
            image[y0 : y1 + 1, x0 : x1 + 1][mask] = np.clip(color * shade, 0, 255).astype(np.uint8)
    return Image.fromarray(image)
