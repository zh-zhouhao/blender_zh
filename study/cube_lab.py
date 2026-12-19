"""Run inside Blender with --background --factory-startup."""

import argparse
import math
import sys

import bpy


def parse_args():
    """Read only the script arguments that follow Blender's -- separator."""
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expect-default", type=int, choices=(0, 1), default=0)
    return parser.parse_args(args)


def mesh_counts(mesh):
    return len(mesh.vertices), len(mesh.polygons)


def add_cube(subdivisions=None, location=(0.0, 0.0, 0.0)):
    """Omit the RNA property when testing its actual registered default."""
    properties = {"size": 2.0, "location": location, "enter_editmode": False}
    if subdivisions is not None:
        properties["subdivisions"] = subdivisions
    result = bpy.ops.mesh.primitive_cube_add(**properties)
    assert result == {"FINISHED"}, result
    return bpy.context.object


def check_cube_parameters(expected_default):
    expected_counts = {0: (8, 6), 1: (26, 24)}
    for subdivisions, expected in expected_counts.items():
        cube = add_cube(subdivisions=subdivisions)
        actual = mesh_counts(cube.data)
        assert actual == expected, (subdivisions, actual, expected)
        print(f"Explicit subdivisions={subdivisions}: vertices={actual[0]}, faces={actual[1]}")
    # Check both the default advertised by RNA and the mesh produced when the argument is omitted.
    prop = bpy.ops.mesh.primitive_cube_add.get_rna_type().properties["subdivisions"]
    assert prop.default == expected_default, (prop.default, expected_default)
    actual = mesh_counts(add_cube().data)
    assert actual == expected_counts[expected_default], actual
    print(f"RNA default={prop.default}: vertices={actual[0]}, faces={actual[1]}")


def check_edit_mode():
    cube = add_cube(subdivisions=0)
    count_before = len(bpy.context.scene.objects)
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        active = add_cube(subdivisions=0, location=(3.0, 0.0, 0.0))
        assert active == cube
        assert len(bpy.context.scene.objects) == count_before
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
    # Exiting Edit Mode writes the edited BMesh back to the Mesh read here.
    counts = mesh_counts(cube.data)
    assert counts == (16, 12), counts
    print(f"Edit Mode: one object, vertices={counts[0]}, faces={counts[1]}")


def check_evaluated_mesh():
    cube = add_cube(subdivisions=0)
    bevel = cube.modifiers.new(name="Study Bevel", type="BEVEL")
    bevel.width = 0.2
    bevel.segments = 2
    # The evaluated object includes the modifier result. cube.data still holds the source mesh.
    depsgraph = bpy.context.evaluated_depsgraph_get()
    original = mesh_counts(cube.data)
    evaluated = mesh_counts(cube.evaluated_get(depsgraph).data)
    assert original == (8, 6), original
    assert evaluated[0] > original[0], evaluated
    print(f"Bevel: original={original}, evaluated={evaluated} (vertices, faces)")


def check_object_transform():
    cube = add_cube(subdivisions=0)
    vertex = cube.data.vertices[0]
    local_before = vertex.co.copy()
    world_before = cube.matrix_world @ local_before
    cube.location.x += 3.0
    # Evaluate the changed object transform before reading matrix_world again.
    bpy.context.view_layer.update()
    local_after = vertex.co.copy()
    world_after = cube.matrix_world @ local_after

    assert local_after == local_before, (local_before, local_after)
    assert math.isclose(world_after.x - world_before.x, 3.0)
    print("Transform: local vertex unchanged, world X increased by 3")


def main():
    args = parse_args()
    check_cube_parameters(args.expect_default)
    check_edit_mode()
    check_evaluated_mesh()
    check_object_transform()
    print("PASS: all cube experiments completed")


if __name__ == "__main__":
    main()
