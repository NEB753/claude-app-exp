"""
Debug: dump actors near the player start and a height grid of the terrain around the camp (for laying out the
settlement). Writes Saved/camp_layout.json. Full editor or commandlet. build().
"""
import json
import math
import os

import unreal

actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
PROJECT_DIR = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())


def build():
    les.load_level("/Game/Maps/VerticalSlice")
    import setup_island_camp as camp
    actors = actor_sub.get_all_level_actors()
    ps = [a for a in actors if a.get_class() == unreal.PlayerStart.static_class()]
    c = ps[0].get_actor_location() if ps else unreal.Vector(0, 0, 0)
    out = {"player_start": [c.x, c.y, c.z, ps[0].get_actor_rotation().yaw if ps else 0], "actors": [], "grid": []}
    for a in actors:
        p = a.get_actor_location()
        d = math.hypot(p.x - c.x, p.y - c.y)
        if d > 20000:
            continue
        o, ext = a.get_actor_bounds(False)
        if ext.x > 50000:
            continue
        out["actors"].append({"label": a.get_actor_label(), "class": a.get_class().get_name(),
                              "loc": [round(p.x), round(p.y), round(p.z)], "yaw": round(a.get_actor_rotation().yaw, 1),
                              "ext": [round(ext.x), round(ext.y), round(ext.z)], "dist_m": round(d / 100, 1)})
    out["actors"].sort(key=lambda r: r["dist_m"])
    step = 1000
    for gy in range(-15, 16):
        row = []
        for gx in range(-15, 16):
            row.append(round(camp.ground_z(c.x + gx * step, c.y + gy * step, fallback=-99999)))
        out["grid"].append(row)
    out["grid_step_cm"] = step
    path = os.path.join(PROJECT_DIR, "Saved", "camp_layout.json")
    json.dump(out, open(path, "w"), indent=1)
    unreal.log("[inspect_camp] %d actors near start %s; wrote %s" % (len(out["actors"]), c, path))
