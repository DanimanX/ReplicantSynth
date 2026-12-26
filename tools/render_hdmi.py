"""Render the Micro HDMI media from KiCad and the printable meshes."""
from pathlib import Path
import subprocess
import tempfile
import sys

ROOT = Path(__file__).resolve().parents[1]
MEDIA = ROOT / "docs/media"
PCB = ROOT / "hardware/hdmi/rr_card/rr_card.kicad_pcb"


def run(*args):
    subprocess.run(args, check=True, cwd=ROOT)


def gif(folder, name):
    run("ffmpeg", "-v", "error", "-y", "-framerate", "12", "-i", folder / "%03d.png",
        "-filter_complex", "split[p][v];[p]palettegen[pal];[v][pal]paletteuse=dither=bayer:bayer_scale=3",
        "-loop", "0", MEDIA / f"{name}_hdmi.gif")


def pcb(folder):
    def render(out, angle, size):
        run("kicad-cli", "pcb", "render", "--width", str(size), "--height", str(size),
            "--rotate", angle, "--zoom", "0.87", "--background", "opaque", "-o", out, PCB)
    for side, angle in [("top", 0), ("bottom", 180)]:
        render(MEDIA / f"pcb_{side}_hdmi.png", f"0,{angle},0", 1440)
    for i in range(48):
        render(folder / f"{i:03}.png", f"8,{i*7.5},0", 720)
    gif(folder, "pcb_spin")


def enclosure(folder):
    from render_pocket_inserted import build_pocket_parts
    from gen_shell import write_binary_stl
    for name, mesh in zip(("body", "controls", "screen"), build_pocket_parts(raw=True)):
        write_binary_stl(mesh, folder / f"{name}.stl", name)
    run("blender", "-b", "--factory-startup", "--python-exit-code", "1",
        "-P", ROOT / "tools/blender_hdmi.py", "--", folder)
    run("kicad-cli", "pcb", "export", "glb", "--include-pads", "--include-silkscreen",
        "--include-soldermask", "-o", folder / "board.glb", PCB)
    run("blender", "-b", "--factory-startup", "--python-exit-code", "1",
        "-P", ROOT / "tools/blender_hdmi.py", "--", folder, "--exploded")
    for name in ("shell_spin", "pocket_inserted"):
        gif(folder / name, name)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        if "--shell" not in sys.argv:
            pcb(Path(tmp))
        if "--pcb" not in sys.argv:
            enclosure(Path(tmp))
