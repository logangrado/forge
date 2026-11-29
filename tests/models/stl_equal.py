"""Compare STL surfaces without relying on facet order or triangulation."""

from pathlib import Path

import numpy as np
from OCP.RWStl import RWStl
from scipy.spatial import cKDTree

TOLERANCE_MM = 0.02


def _mesh(path: Path):
    try:
        mesh = RWStl.ReadFile_s(str(path))
        if mesh is None or mesh.NbNodes() == 0 or mesh.NbTriangles() == 0:
            raise ValueError("empty mesh")
        vertices = np.array([mesh.Node(i).Coord() for i in range(1, mesh.NbNodes() + 1)])
        faces = np.array([mesh.Triangle(i).Get() for i in range(1, mesh.NbTriangles() + 1)]) - 1
        if not np.isfinite(vertices).all():
            raise ValueError("non-finite vertices")
        triangles = vertices[faces]
        if np.any(
            np.linalg.norm(np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]), axis=1)
            < 1e-12
        ):
            raise ValueError("degenerate triangle")
        # STL has no vertex indices; weld tiny exporter seam discrepancies for topology checks.
        _, welded = np.unique(np.round(vertices, 5), axis=0, return_inverse=True)
        edges = np.sort(welded[faces[:, [[0, 1], [1, 2], [2, 0]]]].reshape(-1, 2), axis=1)
        if np.any(np.unique(edges, axis=0, return_counts=True)[1] != 2):
            raise ValueError("mesh is not closed and manifold")
        return vertices, triangles
    except Exception as exc:
        raise AssertionError(f"{path}: invalid STL mesh: {exc}") from exc


def _point_distances(point, triangles):
    a, b, c = triangles[:, 0], triangles[:, 1], triangles[:, 2]
    ab, ac, ap = b - a, c - a, point - a
    normal = np.cross(ab, ac)
    n2 = np.einsum("ij,ij->i", normal, normal)
    projected = point - normal * (np.einsum("ij,ij->i", ap, normal) / n2)[:, None]
    v = projected - a
    d00 = np.einsum("ij,ij->i", ab, ab)
    d01 = np.einsum("ij,ij->i", ab, ac)
    d11 = np.einsum("ij,ij->i", ac, ac)
    d20 = np.einsum("ij,ij->i", v, ab)
    d21 = np.einsum("ij,ij->i", v, ac)
    denom = d00 * d11 - d01 * d01
    u = (d11 * d20 - d01 * d21) / denom
    w = (d00 * d21 - d01 * d20) / denom
    inside = (u >= 0) & (w >= 0) & (u + w <= 1)
    distances = np.where(inside, np.linalg.norm(projected - point, axis=1), np.inf)
    for start, end in ((a, b), (b, c), (c, a)):
        edge = end - start
        t = np.clip(np.einsum("ij,ij->i", point - start, edge) / np.einsum("ij,ij->i", edge, edge), 0, 1)
        distances = np.minimum(distances, np.linalg.norm(start + t[:, None] * edge - point, axis=1))
    return distances


def _directed_distance(vertices, triangles, target_vertices, target_triangles):
    points = np.concatenate((vertices, triangles.mean(axis=1)))
    centers = target_triangles.mean(axis=1)
    radii = np.linalg.norm(target_triangles - centers[:, None, :], axis=2).max(axis=1)
    tree = cKDTree(centers)
    vertex_tree = cKDTree(target_vertices)
    nearest, _ = vertex_tree.query(points)
    center_nearest, _ = tree.query(points)
    nearest = np.minimum(nearest, center_nearest)
    maximum = 0.0
    for point, upper in zip(points, nearest):
        if upper < 1e-10:
            continue
        candidates = tree.query_ball_point(point, upper + radii.max() + 1e-10)
        candidates = np.asarray(candidates, dtype=int)
        candidates = candidates[
            np.linalg.norm(centers[candidates] - point, axis=1) <= upper + radii[candidates] + 1e-10
        ]
        maximum = max(maximum, float(_point_distances(point, target_triangles[candidates]).min()))
    return maximum


def assert_stl_equal(actual: Path, expected: Path, tolerance: float = TOLERANCE_MM) -> None:
    av, at = _mesh(actual)
    ev, et = _mesh(expected)
    distance = max(_directed_distance(av, at, ev, et), _directed_distance(ev, et, av, at))
    assert distance <= tolerance, (
        f"maximum sampled surface distance {distance:.6g} mm exceeds tolerance {tolerance:.6g} mm"
    )
