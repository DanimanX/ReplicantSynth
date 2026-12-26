"""Interference screen in mm. Only the outer Pocket dimensions are official."""
from gen_hdmi_shell import (half_shell, shell, check_fit, FRONT_ITEMS, REAR_ITEMS, ROOT,
                            REAR, FRONT, LID)

WIDTH, HEIGHT, DEPTH = 88.5, 149.5, 22.0


def check_print_orientation(front, rear):
    # Simulate the rigid turn of the actual printed front, not a reflection.
    from render_pocket_inserted import load_binary_stl
    import numpy as np

    for name, nominal in (("front", front), ("back", rear)):
        tris = load_binary_stl(ROOT / f"rr_card_shell_{name}.stl")
        if name == "front":
            tris = tris * [-1, 1, -1] + [60.5, 0, 6.9]
            nominal = nominal.mirror([0, 0, 1]).translate([0, 0, FRONT])
        points, faces = np.unique(tris.reshape(-1, 3), axis=0, return_inverse=True)
        mesh = shell.m3d.Mesh(points.astype(np.float32), faces.reshape(-1, 3).astype(np.uint32))
        printed = shell.m3d.Manifold(mesh)
        if printed.status() != shell.m3d.Error.NoError or (
                (printed - nominal).volume() + (nominal - printed).volume() > .1):
            raise ValueError(f"Check orientation or geometry of {name} STL")


def check():
    front, rear = half_shell(), half_shell(False)
    check_fit(front, rear)
    check_print_orientation(front, rear)
    # In local coordinates on both halves, the PCB front is the mating plane.
    # Before mirroring, both halves face inward along increasing Z.
    for label, width, depth, seam, lip in (
        ("Repository slot", 61, 9.8, 5.8, 1.8),
        ("Generous recess", 63, 12, 3.9, 0),
    ):
        top = HEIGHT - 86
        console = shell.box((60.5-WIDTH)/2, 0, 0, WIDTH, top, DEPTH)
        console -= shell.box((60.5-width)/2, 0, lip, width, top, depth-lip)
        # Lower 26 mm of the cartridge are behind the retaining lip.
        console -= shell.box((60.5-width)/2, 26, -1, width, top, lip+1.01)
        def orient(part, face):
            if face:
                return part.mirror([0, 0, 1]).translate([0, 0, seam+FRONT])
            return part.translate([0, 0, seam-REAR])

        parts = {"front": orient(front, True), "rear": orient(rear, False),
                 "lid": orient(shell.box(*LID[0]), False)}
        for face, items in ((True, FRONT_ITEMS), (False, REAR_ITEMS)):
            for name, dims in items.items():
                parts[name] = orient(shell.box(*dims), face)
        # The test slot only widens towards the top. The seated position
        # therefore bounds a straight insertion with no tilt.
        for name, part in parts.items():
            overlap = (console ^ part).volume()
            if overlap > 1e-5:
                raise ValueError(f"{label}, {name} overlap {overlap:.3f} mm³")
        print(f"{label}: {len(parts)} envelopes clear, "
              f"side clearance {(width-60.5)/2:.2f} mm, "
              f"tongue depth margin {depth-seam-FRONT:.2f} mm, "
              f"wing setback {REAR-seam-13:.2f} mm")


if __name__ == "__main__":
    check()
