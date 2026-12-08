import os
import time
import cadquery as cq
import numpy as np

# ---------------- Config ----------------
OUT_DIR = "print_test_stl"

GRID_N = 22
H_BASE = 1.2
H_pillar = 20.0
ROT_DEG = 45.0

FREQS = { # frequency : periodicity
    30.0: 4.0, 
    15.0: 8.0,
}

SELECTED_FREQ = 15
MIN_FEATURE_MM = 3.5
MAX_FEATURE_OFFSET = 0.8
PILLAR_TYPE = "elliptical_pillar"

# Set True for fast CQ-editor preview/STL without slow 2,500-cell boolean union;
# Set False for a single boolean-fused solid.
FAST_COMPOUND = True


def make_pillar_wp(
    P: float,
    h_pillar: float,
    major_dia: float,
    minor_dia: float,
    pillar_type: str,
) -> cq.Workplane:
    """Build one pillar/void feature at z in [0, h_pillar] centred at origin."""
    a, b = major_dia / 2.0, minor_dia / 2.0

    if pillar_type == "elliptical_void":
        block = cq.Workplane("XY").rect(P, P).extrude(h_pillar)
        void = (
            cq.Workplane("XY")
            .ellipse(a, b)
            .extrude(h_pillar + 1.0)
            .translate((0.0, 0.0, -0.5))
            .rotate((0.0, 0.0, 0.0), (0.0, 0.0, 1.0), ROT_DEG)
        )
        return block.cut(void)

    if pillar_type == "elliptical_pillar":
        return (
            cq.Workplane("XY")
            .ellipse(a, b)
            .extrude(h_pillar)
            .rotate((0.0, 0.0, 0.0), (0.0, 0.0, 1.0), ROT_DEG)
        )

    if pillar_type in ("rhombus_pillar", "rhombus_void"):
        pts = [(a, 0.0), (0.0, b), (-a, 0.0), (0.0, -b)]
        if pillar_type == "rhombus_void":
            block = cq.Workplane("XY").rect(P, P).extrude(h_pillar)
            void = (
                cq.Workplane("XY")
                .polyline(pts)
                .close()
                .extrude(h_pillar + 1.0)
                .translate((0.0, 0.0, -0.5))
                .rotate((0.0, 0.0, 0.0), (0.0, 0.0, 1.0), ROT_DEG)
            )
            return block.cut(void)

        return (
            cq.Workplane("XY")
            .polyline(pts)
            .close()
            .extrude(h_pillar)
            .rotate((0.0, 0.0, 0.0), (0.0, 0.0, 1.0), ROT_DEG)
        )

    raise ValueError(f"Unknown PILLAR_TYPE: {pillar_type}")


def tree_union_wp(wps: list[cq.Workplane]) -> cq.Workplane:
    """Pairwise union on Workplane objects to shorten boolean chains."""
    if not wps:
        raise ValueError("No Workplane objects to union")
    current = wps
    stage = 0
    while len(current) > 1:
        stage += 1
        nxt = []
        for i in range(0, len(current), 2):
            if i + 1 < len(current):
                nxt.append(current[i].union(current[i + 1]))
            else:
                nxt.append(current[i])
        current = nxt
        print(f"  Boolean tree stage {stage}: {len(current)} shape(s) remaining")
    return current[0]


def make_gradient_array(f_ghz: float, fracs: list[float], fast_compound: bool = True):
    t0 = time.perf_counter()
    P = FREQS[f_ghz]
    total_w = GRID_N * P
    x0 = -(GRID_N - 1) / 2.0 * P
    y0 = -(GRID_N - 1) / 2.0 * P

    base = cq.Workplane("XY").rect(total_w, total_w).extrude(H_BASE)

    pillars_wp = []
    for ix, major_frac in enumerate(fracs):
        major_dia = major_frac * P
        px = x0 + ix * P
        for iy, minor_frac in enumerate(fracs):
            minor_dia = minor_frac * P
            py = y0 + iy * P

            p_wp = make_pillar_wp(P, H_pillar, major_dia, minor_dia, PILLAR_TYPE)
            pillars_wp.append(p_wp.translate((px, py, H_BASE)))

        if (ix + 1) % 10 == 0 or (ix + 1) == GRID_N:
            print(f"  Built column {ix + 1}/{GRID_N} ({time.perf_counter() - t0:.1f}s)")

    if fast_compound:
        shapes = [base.val()] + [wp.val() for wp in pillars_wp]
        out_obj = cq.Workplane("XY").newObject([cq.Compound.makeCompound(shapes)])
    else:
        merged_pillars = tree_union_wp(pillars_wp)
        out_obj = base.union(merged_pillars)

    print(f"  Array built in {time.perf_counter() - t0:.1f}s")
    return out_obj, dict(P=P, H_pillar=H_pillar, H_total=H_BASE + H_pillar)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    f_ghz = SELECTED_FREQ
    P = FREQS[f_ghz]

    min_frac = MIN_FEATURE_MM / P
    max_frac = (P - MAX_FEATURE_OFFSET) / P
    fracs = list(np.linspace(min_frac, max_frac, GRID_N))

    print(f"\n=== {f_ghz} GHz (P = {P} mm, GRID_N = {GRID_N}) ===")
    print(f"  Pillar Type: {PILLAR_TYPE} | FAST_COMPOUND: {FAST_COMPOUND}")

    model_wp, meta = make_gradient_array(f_ghz, fracs, fast_compound=FAST_COMPOUND)

    if "show_object" in globals():
        show_object(model_wp, name="reflectarray")

    filename = f"{PILLAR_TYPE}_{int(f_ghz)}GHz.stl"
    stl = os.path.join(OUT_DIR, filename)
    cq.exporters.export(model_wp, stl)
    print(f"  Exported H_pillar={meta['H_pillar']:.1f}, H_total={meta['H_total']:.1f} -> {stl}")
    return model_wp


result = main()