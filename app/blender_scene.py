"""Brouillon 3D (1.4.88) : ce fichier est lancé DANS Blender (blender -b -P blender_scene.py -- scene.json dossier).

Il lit une scène décrite en données (formes simples, positions dans le temps, caméra) et la rend image par image, sans rien
exécuter d'autre : l'IA n'écrit jamais de code lancé sur le poste, seulement la description (vérifiée par brouillon3d.valider).
Sortie dans le dossier : img_0001.png…, et positions.json (où est chaque objet à l'écran, à chaque image).

Repères : mètres, z vers le haut, le sol en z = 0 ; angles en degrés (x, y, z). Formes : cube, cylindre, sphere, cone, tore,
plan, glb (fichier .glb de la bibliothèque), pivot (articulation invisible : les mannequins dépliés par mannequin.py).
Un objet peut avoir un parent (il suit ses mouvements).
"""
import json
import math
import os
import sys


def _couleur(h, alpha=1.0):
    h = (h or "#9a9a9a").lstrip("#")
    if len(h) != 6:
        h = "9a9a9a"
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)) + (alpha,)


def _vider(bpy):
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _materiau(bpy, nom, couleur):
    m = bpy.data.materials.new(nom)
    m.diffuse_color = _couleur(couleur)
    try:                                                    # la même couleur avec Cycles (repli sans carte graphique)
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = _couleur(couleur)
    except Exception:       # noqa: BLE001
        pass
    return m


def _forme(bpy, o):
    f = o.get("forme", "cube")
    dims = o.get("dims") or [1, 1, 1]
    if f == "glb" and o.get("fichier") and os.path.exists(o["fichier"]):
        avant = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=o["fichier"])
        neufs = [x for x in bpy.data.objects if x not in avant]
        racine = bpy.data.objects.new(o["id"], None)
        bpy.context.scene.collection.objects.link(racine)
        for x in neufs:
            if x.parent is None:
                x.parent = racine
        return racine
    if f in ("pivot", "mannequin"):                     # articulation (1.4.89) : un repère invisible que les pièces suivent
        vide = bpy.data.objects.new(o["id"], None)
        bpy.context.scene.collection.objects.link(vide)
        return vide
    if f == "cylindre":
        bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=0.5, depth=1.0)
    elif f == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.5)
    elif f == "cone":
        bpy.ops.mesh.primitive_cone_add(vertices=40, radius1=0.5, depth=1.0)
    elif f == "tore":
        bpy.ops.mesh.primitive_torus_add(major_radius=0.4, minor_radius=0.1)
    elif f == "plan":
        bpy.ops.mesh.primitive_plane_add(size=1.0)
    else:
        bpy.ops.mesh.primitive_cube_add(size=1.0)
    ob = bpy.context.active_object
    ob.name = o["id"]
    ob.dimensions = [max(0.001, float(x)) for x in dims] if f != "plan" else [max(0.001, float(dims[0])),
                                                                              max(0.001, float(dims[1])), 0]
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if f in ("cylindre", "sphere", "tore"):
        bpy.ops.object.shade_smooth()
    ob.data.materials.append(_materiau(bpy, "m_" + o["id"], o.get("couleur")))
    return ob


def _cles(ob, cles, cadence):
    for c in cles:
        image = 1 + round(float(c["t"]) * cadence)
        if "pos" in c:
            ob.location = c["pos"]
            ob.keyframe_insert("location", frame=image)
        if "rot" in c:
            ob.rotation_euler = [math.radians(float(a)) for a in c["rot"]]
            ob.keyframe_insert("rotation_euler", frame=image)
        if "echelle" in c:
            e = c["echelle"]
            ob.scale = [float(e)] * 3 if not isinstance(e, list) else [float(x) for x in e]
            ob.keyframe_insert("scale", frame=image)


def construire(bpy, scene):
    """La scène Blender d'après la description (déjà vérifiée)."""
    _vider(bpy)
    sc = bpy.context.scene
    cad = int(scene.get("cadence", 24))
    sc.render.fps = cad
    sc.frame_start = 1
    sc.frame_end = max(2, round(float(scene["duree"]) * cad))
    L, H = scene.get("taille", [1280, 720])
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = int(L), int(H), 100
    monde = bpy.data.worlds.new("monde")
    sc.world = monde
    monde.color = _couleur(scene.get("fond", "#3c3f44"))[:3]
    objets = {}
    for o in scene["objets"]:
        objets[o["id"]] = _forme(bpy, o)
    for o in scene["objets"]:
        if o.get("parent") in objets:
            objets[o["id"]].parent = objets[o["parent"]]
    for o in scene["objets"]:
        _cles(objets[o["id"]], o.get("cles") or [], cad)
    if scene.get("sol", True):
        bpy.ops.mesh.primitive_plane_add(size=200)
        sol = bpy.context.active_object
        sol.name = "_sol"
        sol.data.materials.append(_materiau(bpy, "m_sol", scene.get("couleur_sol", "#5b5f66")))
    # caméra : elle vise un point (qui peut bouger), sa focale peut changer
    cam_d = bpy.data.cameras.new("camera")
    cam = bpy.data.objects.new("camera", cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cible = bpy.data.objects.new("_vise", None)
    sc.collection.objects.link(cible)
    contrainte = cam.constraints.new("TRACK_TO")
    contrainte.target = cible
    contrainte.track_axis, contrainte.up_axis = "TRACK_NEGATIVE_Z", "UP_Y"
    for c in scene["camera"]["cles"]:
        image = 1 + round(float(c["t"]) * cad)
        cam.location = c["pos"]
        cam.keyframe_insert("location", frame=image)
        cible.location = c.get("vise", [0, 0, 0])
        cible.keyframe_insert("location", frame=image)
        cam_d.lens = float(c.get("focale", 35))
        cam_d.keyframe_insert("lens", frame=image)
    # lumière douce et ombres : lisible pour le modèle vidéo, comme le brouillon montré dans la méthode
    soleil = bpy.data.objects.new("_soleil", bpy.data.lights.new("_soleil", "SUN"))
    soleil.rotation_euler = (math.radians(50), 0, math.radians(35))
    soleil.data.energy = 3.0
    sc.collection.objects.link(soleil)
    return objets, cam


def _moteur(bpy, moteur):
    sc = bpy.context.scene
    if moteur == "cycles":
        sc.render.engine = "CYCLES"
        sc.cycles.device = "CPU"
        sc.cycles.samples = 6
        sc.cycles.use_denoising = False
        sc.cycles.max_bounces = 2
    else:
        sc.render.engine = "BLENDER_WORKBENCH"
        sh = sc.display.shading
        sh.light = "STUDIO"
        sh.color_type = "MATERIAL"
        sh.show_shadows = True
        sh.show_cavity = True
        sh.background_type = "WORLD"
    sc.render.image_settings.file_format = "PNG"
    sc.render.film_transparent = False


def positions(bpy, objets, cam, image):
    """Où est chaque objet dans l'image (0 à 1, origine en haut à gauche) : centre et cadre de ses coins."""
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    sc = bpy.context.scene
    out = {}
    for nom, ob in objets.items():
        coins = []
        for x in [ob] + list(ob.children_recursive):
            if x.type == "MESH":
                coins += [x.matrix_world @ Vector(c) for c in x.bound_box]
        if not coins:
            coins = [ob.matrix_world.translation]
        pts = [world_to_camera_view(sc, cam, c) for c in coins]
        devant = [p for p in pts if p.z > 0]
        if not devant:
            continue
        xs, ys = [p.x for p in devant], [1 - p.y for p in devant]
        out[nom] = [round(sum(xs) / len(xs), 4), round(sum(ys) / len(ys), 4), round(min(xs), 4), round(min(ys), 4),
                    round(max(xs), 4), round(max(ys), 4)]
    return out


def rendre(bpy, scene, dossier, moteur="workbench"):
    objets, cam = construire(bpy, scene)
    _moteur(bpy, moteur)
    sc = bpy.context.scene
    n = sc.frame_end
    pos = {"cadence": sc.render.fps, "images": []}
    for k in range(1, n + 1):
        sc.frame_set(k)
        sc.render.filepath = os.path.join(dossier, f"img_{k:04d}.png")
        bpy.ops.render.render(write_still=True)
        pos["images"].append(positions(bpy, objets, cam, k))
        print(f"PHILCUT_IMAGE {k}/{n}", flush=True)
    with open(os.path.join(dossier, "positions.json"), "w", encoding="utf-8") as f:
        json.dump(pos, f)
    return n


def principal(argv):
    import bpy
    args = argv[argv.index("--") + 1:] if "--" in argv else argv[1:]
    with open(args[0], encoding="utf-8") as f:
        scene = json.load(f)
    moteur = args[2] if len(args) > 2 else "workbench"
    try:
        rendre(bpy, scene, args[1], moteur)
    except Exception as e:      # noqa: BLE001 : Workbench sans carte graphique : Cycles sur le processeur
        if moteur != "workbench":
            raise
        print(f"PHILCUT_REPLI {e}", flush=True)
        rendre(bpy, scene, args[1], "cycles")


if __name__ == "__main__":
    principal(sys.argv)
