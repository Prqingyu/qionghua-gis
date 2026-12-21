"""Palette class map shared by atlas / mesher / statistics."""
import numpy as np

CLASS_AIR, CLASS_OPAQUE, CLASS_WATER, CLASS_LEAVES, CLASS_GLASS, CLASS_PARTIAL, CLASS_DECO = range(7)
CLASS_NAMES = ["air", "opaque", "water", "leaves", "glass", "partial", "deco"]

PARTIAL_SUB = ["_stairs", "_slab", "_trapdoor", "_door]", "_door[", "_fence", "_fence_gate", "_wall[", "_pane", "_carpet", "carpet["]
DECO = ["lantern", "chain[", "torch", "end_rod", "short_grass", "fern", "flowering_azalea[", "azalea[", "potted_", "flower_pot", "lily_pad",
        "pink_petals", "sea_pickle", "white_candle", "candle", "coral_wall_fan", "cave_vines", "pressure_plate", "bamboo[", "beacon",
        "heavy_weighted", "sea_pickle"]


def classify(name):
    """Return the render/culling class of one palette entry (block[state...])."""
    if name == "air":
        return CLASS_AIR
    base = name.split("[")[0]
    if base == "water":
        return CLASS_WATER
    if "leaves" in base:
        return CLASS_LEAVES
    if "stained_glass" in base or base == "glass" or "glass_pane" in base:
        return CLASS_GLASS
    if any(s in name for s in PARTIAL_SUB):
        return CLASS_PARTIAL
    if any(s in name for s in DECO):
        return CLASS_DECO
    return CLASS_OPAQUE


def class_array(palette):
    return np.array([classify(p) for p in palette], dtype=np.uint8)


# Which neighbour classes hide a face of a block in class c.
# Opaque full cubes hide everything; leaves hide leaves; glass hides glass; water hides water/opaque.
OCCLUDERS = {
    CLASS_OPAQUE: [CLASS_OPAQUE],
    CLASS_WATER: [CLASS_OPAQUE, CLASS_WATER],
    CLASS_LEAVES: [CLASS_OPAQUE, CLASS_LEAVES],
    CLASS_GLASS: [CLASS_OPAQUE, CLASS_GLASS],
    CLASS_PARTIAL: [CLASS_OPAQUE],
    CLASS_DECO: [CLASS_OPAQUE],
}
