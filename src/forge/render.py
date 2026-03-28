import subprocess
from pathlib import Path

from solid2 import OpenSCADObjectPlus, scad_render_to_file


def _project_root() -> Path:
    """Walk upward from this file to find the directory containing pyproject.toml."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "pyproject.toml").exists():
            return parent
    raise RuntimeError("Could not locate project root (no pyproject.toml found)")


def _default_out_dir(name: str) -> Path:
    return _project_root() / "build" / name


def render(
    model: OpenSCADObjectPlus,
    name: str,
    *,
    fn: int = 64,
    out_dir: Path | None = None,
    show: bool = True,
    includes: list[Path] | None = None,
) -> Path:
    """Render a solid2 geometry object to STL and optionally display it.

    Parameters
    ----------
    model:
        A solid2 geometry object.
    name:
        Base name for output files (e.g. "cat_bowl_arm" → cat_bowl_arm.scad / .stl).
    fn:
        OpenSCAD $fn value controlling curve resolution. Default 64.
    out_dir:
        Directory to write SCAD and STL files. Defaults to <project_root>/build/<name>.
    show:
        If True, open the .scad file in OpenSCAD. Default True.
    includes:
        Paths to .scad files to add as include <> lines before the model.
        Required when using libraries like BOSL2 that need include (not use).

    Returns
    -------
    Path
        Absolute path to the generated .stl file.
    """
    if out_dir is None:
        out_dir = _default_out_dir(name)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    scad_path = out_dir / f"{name}.scad"
    stl_path = out_dir / f"{name}.stl"

    include_lines = "".join(f"include <{p}>;\n" for p in (includes or []))
    scad_render_to_file(model, filename=str(scad_path), file_header=f"{include_lines}$fn = {fn};")

    result = subprocess.run(
        ["openscad", "-o", str(stl_path), str(scad_path)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"OpenSCAD failed:\n{result.stderr}")

    if show:
        # Opening the .scad file via macOS `open -a`. An alternative is to use
        # trimesh (pip install trimesh networkx) to display the .stl directly in Python:
        #   mesh = trimesh.load(str(stl_path)); mesh.show()
        subprocess.run(["pkill", "-x", "OpenSCAD"])  # close existing window if open; no-op if not running
        # Launch the binary directly so the file is argv[1] — avoids the "untitled" tab
        # that appears when using `open -a` (which sends the file via Apple Events after launch).
        # Use Popen so we don't block waiting for OpenSCAD to exit.
        subprocess.Popen(["/Applications/OpenSCAD-2021.01.app/Contents/MacOS/OpenSCAD", str(scad_path)])

    return stl_path
