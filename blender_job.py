import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def material(name, color, metallic=0.0, roughness=0.8):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1.0)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


def apply_mat(obj, mat):
    if obj.data and hasattr(obj.data, "materials"):
        obj.data.materials.append(mat)
    return obj


def cube(name, loc, scale, mat, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    apply_mat(obj, mat)
    if bevel:
        mod = obj.modifiers.new("Soft low-poly edges", "BEVEL")
        mod.width = bevel
        mod.segments = 1
        obj.modifiers.new("Weighted corner normals", "WEIGHTED_NORMAL")
    return obj


def cone(name, loc, radius, depth, mat, vertices=6):
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=radius, radius2=0, depth=depth, location=loc)
    obj = bpy.context.object
    obj.name = name
    return apply_mat(obj, mat)


def uv_sphere(name, loc, scale, mat, segments=8, rings=4):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return apply_mat(obj, mat)


def cylinder(name, loc, radius, depth, mat, vertices=7):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=loc)
    obj = bpy.context.object
    obj.name = name
    return apply_mat(obj, mat)


def setup_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for datablocks in (bpy.data.materials,):
        for block in list(datablocks):
            if block.users == 0:
                datablocks.remove(block)


def add_camera_and_lights(target, ortho=15):
    bpy.ops.object.camera_add(location=(12, -17, 12))
    camera = bpy.context.object
    camera.name = "Hero Camera"
    direction = Vector(target) - camera.location
    camera.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = ortho
    bpy.context.scene.camera = camera

    bpy.ops.object.light_add(type="AREA", location=(1, -8, 14))
    key = bpy.context.object
    key.name = "Large soft key"
    key.data.energy = 1800
    key.data.shape = "DISK"
    key.data.size = 9
    key.rotation_euler = (math.radians(25), 0, math.radians(15))

    bpy.ops.object.light_add(type="AREA", location=(-9, 4, 8))
    fill = bpy.context.object
    fill.name = "Cool fill"
    fill.data.energy = 950
    fill.data.color = (0.42, 0.62, 1.0)
    fill.data.size = 8
    fill.rotation_euler = (math.radians(20), 0, math.radians(-35))


def make_village(level, mats):
    ground, stone, wall, roof, wood, leaf, warm = mats
    cube("Island ground", (0, 0, -0.35), (15, 12, 0.7), ground, 0.22)
    count = 2 + level
    positions = [(-3.2, -1.2), (0.0, 1.0), (3.0, -1.0), (-1.8, 3.0), (3.4, 3.0)]
    for i, (x, y) in enumerate(positions[:count + 1]):
        w = 1.7 if i == 0 else 1.35
        h = 1.55 if i == 0 else 1.25
        cube(f"House {i+1} walls", (x, y, 0.55), (w, w, h), wall if i % 2 == 0 else stone, 0.06)
        cone(f"House {i+1} roof", (x, y, 1.65 if i == 0 else 1.48), w * 0.83, 1.1 if i == 0 else 0.9, roof, 4)
        cube(f"House {i+1} door", (x, y - w/2 - 0.012, 0.28), (0.38, 0.06, 0.78), wood, 0.025)
        for wx in (-0.42, 0.42):
            cube(f"House {i+1} window", (x + wx, y - w/2 - 0.02, 0.83), (0.25, 0.055, 0.28), warm, 0.02)

    tree_positions = [(-5, -2), (5, -2), (-5, 3), (5, 4), (0, 5)]
    for i, (x, y) in enumerate(tree_positions[:level + 2]):
        cylinder(f"Tree {i+1} trunk", (x, y, 0.65), 0.16, 1.3, wood)
        uv_sphere(f"Tree {i+1} crown", (x, y, 1.65), (0.8, 0.8, 1.0), leaf, 7, 4)
    for i in range(level * 3):
        x = -5.5 + (i * 2.15) % 11
        y = -4.0 + ((i * 1.7) % 7)
        uv_sphere(f"Village rock {i+1}", (x, y, 0.0), (0.25, 0.2, 0.17), stone, 6, 3)


def make_character(mats):
    ground, skin, cloth, cape, trim, leaf, warm = mats
    cube("Display plinth", (0, 0, -0.25), (3.2, 3.2, 0.5), ground, 0.16)
    cylinder("Character boots", (-0.22, 0, 0.12), 0.22, 0.25, trim)
    cylinder("Character boot R", (0.22, 0, 0.12), 0.22, 0.25, trim)
    cylinder("Left leg", (-0.22, 0, 0.72), 0.16, 1.0, cloth)
    cylinder("Right leg", (0.22, 0, 0.72), 0.16, 1.0, cloth)
    cube("Torso", (0, 0, 1.55), (0.85, 0.48, 0.95), cloth, 0.12)
    uv_sphere("Head", (0, 0, 2.35), (0.34, 0.32, 0.4), skin, 10, 6)
    cylinder("Neck", (0, 0, 2.02), 0.13, 0.22, skin)
    cube("Cape", (0, 0.29, 1.55), (0.72, 0.12, 1.0), cape, 0.05)
    for x in (-0.57, 0.57):
        cylinder("Arm", (x, 0, 1.55), 0.13, 0.78, skin)
        uv_sphere("Shoulder", (x, 0, 1.84), (0.2, 0.2, 0.2), trim, 8, 4)
    cube("Belt", (0, -0.01, 1.25), (0.9, 0.52, 0.12), trim, 0.025)
    uv_sphere("Chest emblem", (0, -0.255, 1.68), (0.13, 0.04, 0.13), warm, 8, 4)


def main(config_path):
    config = json.loads(Path(config_path).read_text(encoding="utf-8"))
    setup_scene()
    mats = [
        material("Deep moss ground", (0.075, 0.16, 0.12)),
        material("Slate stone", (0.22, 0.29, 0.34)),
        material("Warm plaster", (0.68, 0.48, 0.31)),
        material("Dark terracotta", (0.24, 0.075, 0.055)),
        material("Old timber", (0.18, 0.085, 0.045)),
        material("Pine green", (0.07, 0.25, 0.14)),
        material("Amber light", (1.0, 0.48, 0.12), roughness=0.35),
    ]
    if config["scene_type"] == "village":
        make_village(config["detail_level"], mats)
        target = (0, 0, 0.5)
        ortho = 17
    else:
        make_character(mats)
        target = (0, 0, 1.2)
        ortho = 5.4

    add_camera_and_lights(target, ortho)
    scene = bpy.context.scene
    try:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    except Exception:
        scene.render.engine = "BLENDER_EEVEE"
    if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 16
    scene.render.resolution_x = 900
    scene.render.resolution_y = 700
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = config["png"]
    scene.world.color = (0.045, 0.055, 0.075)
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "AgX - Medium High Contrast"
    bpy.ops.wm.save_as_mainfile(filepath=config["blend"])
    bpy.ops.render.render(write_still=True)
    bpy.ops.export_scene.gltf(filepath=config["glb"], export_format="GLB")


if __name__ == "__main__":
    if "--" not in sys.argv:
        raise SystemExit("Missing config path after --")
    main(sys.argv[sys.argv.index("--") + 1])
