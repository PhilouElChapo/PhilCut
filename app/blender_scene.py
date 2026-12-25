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


# ------------------------------------------------------------------ 1.4.110 : formes profilées (unité : boîte de 1 m)
def _deformer(bpy, f):
    """Chaque sommet de la forme active passe par f(x, y, z) -> (x, y, z), dans une boîte de 1 m centrée."""
    me = bpy.context.active_object.data
    for v in me.vertices:
        v.co = f(v.co.x, v.co.y, v.co.z)
    me.update()


def _fuseau(bpy):
    """Corps profilé le long de x : nez rond à +x, queue effilée à -x."""
    import math
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=24, radius=0.5)

    def f(x, y, z):
        a = z                       # les pôles de la sphère (z) deviennent l'axe du corps (x)
        r = math.hypot(x, y)
        ang = math.atan2(y, x)
        k = 1.0 if a > 0 else max(0.18, 1.0 + 1.3 * a)       # la queue s'affine
        return (a, r * k * math.cos(ang), r * k * math.sin(ang) + (0.0 if a > 0 else -0.12 * a))
    _deformer(bpy, f)


def _aile(bpy):
    """Profil d'aile : bord d'attaque arrondi (+x), bord de fuite mince (-x), saumons plus étroits (|y| = 0,5)."""
    bpy.ops.mesh.primitive_cube_add(size=1.0)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.subdivide(number_cuts=6)
    bpy.ops.object.mode_set(mode="OBJECT")

    def f(x, y, z):
        epais = 1.0 if x > 0.25 else max(0.15, 0.4 + 2.4 * (x + 0.5) / 3)
        corde = 1.0 - 0.45 * (abs(y) / 0.5) ** 1.5
        return (x * corde + 0.1 * (1 - corde), y, z * epais * (0.8 + 0.2 * corde))
    _deformer(bpy, f)


def _helice(bpy):
    """Deux pales croisées dans le plan y-z, moyeu au centre, axe x."""
    import math
    objs = []
    for angle in (0.0, math.pi / 2):
        bpy.ops.mesh.primitive_cube_add(size=1.0)
        b = bpy.context.active_object
        for v in b.data.vertices:
            v.co = (v.co.x * 0.15, v.co.y * 1.0 * (0.25 + 0.75 * (1 - abs(v.co.z) * 0)), v.co.z * 0.16)
        b.rotation_euler = (angle, 0.25, 0)
        objs.append(b)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=0.14)
    objs.append(bpy.context.active_object)
    bpy.ops.object.select_all(action="DESELECT")
    for b in objs:
        b.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bpy.ops.object.join()


def _roue(bpy):
    """Pneu (tore épais) et moyeu, axe y."""
    import math
    bpy.ops.mesh.primitive_torus_add(major_radius=0.34, minor_radius=0.16, major_segments=32, minor_segments=12)
    pneu = bpy.context.active_object
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.24, depth=0.22)
    moyeu = bpy.context.active_object
    bpy.ops.object.select_all(action="DESELECT")
    pneu.select_set(True)
    moyeu.select_set(True)
    bpy.context.view_layer.objects.active = pneu
    bpy.ops.object.join()
    _deformer(bpy, lambda x, y, z: (x, z, y))               # axe z → axe y


def _capot(bpy):
    """Dôme arrondi, base plate à z = 0 (dans la boîte : de -0,5 à 0,5)."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.5)
    _deformer(bpy, lambda x, y, z: (x, y, max(0.0, z) * 2 - 0.5))


FORMES_PROFILEES = {"fuseau": _fuseau, "aile": _aile, "helice": _helice, "roue": _roue, "capot": _capot}


def _glb(bpy, o):
    """1.4.121 : un objet 3D (bibliothèque, ou OmniPart en vraies pièces) : ses pièces aplaties sous une racine, centré, mis à
    la taille voulue (dims : son plus grand côté), gris comme le reste du brouillon sauf « textures » ; chaque pièce garde sa
    place de repos et son centre (pour l'éclater)."""
    from mathutils import Matrix, Vector
    avant = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=o["fichier"])
    neufs = [x for x in bpy.data.objects if x not in avant]
    bpy.context.view_layer.update()
    pieces = [x for x in neufs if x.type == "MESH"]
    racine = bpy.data.objects.new(o["id"], None)
    bpy.context.scene.collection.objects.link(racine)
    for x in pieces:                                  # aplatir : chaque pièce directement sous la racine, à sa place
        m = x.matrix_world.copy()
        x.parent = None
        x.matrix_world = m
    for x in neufs:
        if x.type != "MESH":
            bpy.data.objects.remove(x, do_unlink=True)
    if not pieces:
        return racine
    coins = [x.matrix_world @ Vector(c) for x in pieces for c in x.bound_box]
    mn = Vector((min(c.x for c in coins), min(c.y for c in coins), min(c.z for c in coins)))
    mx = Vector((max(c.x for c in coins), max(c.y for c in coins), max(c.z for c in coins)))
    centre, cote = (mn + mx) / 2, max(mx - mn)
    voulu = max(float(v) for v in (o.get("dims") or [1, 1, 1]))
    k = voulu / cote if cote > 1e-6 else 1.0
    gris = None if o.get("textures") else _materiau(bpy, "m_" + o["id"], o.get("couleur"))
    for i, x in enumerate(pieces):
        x.matrix_world = Matrix.Scale(k, 4) @ Matrix.Translation(-centre) @ x.matrix_world
        x.parent = racine
        x.name = f"{o['id']}_p{i:02d}"
        if gris is not None:
            x.data.materials.clear()
            x.data.materials.append(gris)
        cs = [x.matrix_local @ Vector(c) for c in x.bound_box]
        x["repos"] = list(x.location)
        x["centre"] = list(sum(cs, Vector()) / len(cs))
    racine["taille"] = voulu
    return racine


def eclater(racine, cles, cadence, axe=None):
    """1.4.121 : « eclatement » [{t, ecart}] : chaque pièce s'éloigne du centre de l'objet, d'autant plus qu'elle en est loin
    (et toujours un peu : les pièces du milieu bougent aussi) ; 0 = monté, 1 = écarté, jusqu'à 3.
    1.4.132 : axe « z » (pile, comme le hamburger éclaté) : les pièces, rangées de bas en haut, s'espacent à pas égaux sur la
    verticale seulement ; celle du milieu reste en place."""
    from mathutils import Vector
    taille = float(racine.get("taille", 1.0))
    pieces = [x for x in racine.children if "repos" in x]
    rangs = {}
    if axe == "z" and pieces:
        ordre = sorted(pieces, key=lambda x: Vector(x["centre"]).z)
        n = len(ordre)
        for i, x in enumerate(ordre):
            rangs[x.name] = (i - (n - 1) / 2.0) * (0.9 * taille / max(1, n - 1))
    for x in pieces:
        repos, c = Vector(x["repos"]), Vector(x["centre"])
        if axe == "z":
            pas = Vector((0, 0, rangs[x.name]))
        else:
            d = c.normalized() if c.length > 1e-4 else Vector((0, 0, 1))
            pas = c + d * 0.2 * taille
        for k in cles:
            x.location = repos + pas * float(k["ecart"])
            x.keyframe_insert("location", frame=1 + round(float(k["t"]) * cadence))


def _forme(bpy, o):
    f = o.get("forme", "cube")
    dims = o.get("dims") or [1, 1, 1]
    if f == "glb" and o.get("fichier") and os.path.exists(o["fichier"]):
        return _glb(bpy, o)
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
    elif f in FORMES_PROFILEES:
        try:
            FORMES_PROFILEES[f](bpy)
        except Exception as e:      # noqa: BLE001 : une forme ratée ne casse pas le brouillon : une boîte à la place
            print(f"PHILCUT_FORME_RATEE {f} {e}", flush=True)
            try:
                bpy.ops.object.mode_set(mode="OBJECT")
            except Exception:      # noqa: BLE001
                pass
            bpy.ops.mesh.primitive_cube_add(size=1.0)
    else:
        bpy.ops.mesh.primitive_cube_add(size=1.0)
    ob = bpy.context.active_object
    ob.name = o["id"]
    ob.dimensions = [max(0.001, float(x)) for x in dims] if f != "plan" else [max(0.001, float(dims[0])),
                                                                              max(0.001, float(dims[1])), 0]
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if f in ("cylindre", "sphere", "tore", "fuseau", "roue", "capot", "aile"):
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
        if o.get("eclatement"):
            eclater(objets[o["id"]], o["eclatement"], cad, o.get("eclatement_axe"))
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
    try:
        recadrer(bpy, scene, objets, cam, cible, cad)
    except Exception as e:      # noqa: BLE001 : le cadrage d'origine reste
        print(f"PHILCUT_RECADRAGE_RATE {e}", flush=True)
    return objets, cam


def _cadre(bpy, cam, ob):
    """Cadre (x0, y0, x1, y1 de 0 à 1) de l'objet et de ses pièces vus par la caméra, None s'il est derrière elle."""
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    sc = bpy.context.scene
    coins = []
    for x in [ob] + list(ob.children_recursive):
        if x.type == "MESH":
            coins += [x.matrix_world @ Vector(c) for c in x.bound_box]
    if not coins:
        coins = [ob.matrix_world.translation]
    pts = [world_to_camera_view(sc, cam, c) for c in coins]
    devant = [p for p in pts if p.z > 0]
    if len(devant) < len(pts) / 2:
        return None, coins
    xs, ys = [p.x for p in devant], [p.y for p in devant]
    return (min(xs), min(ys), max(xs), max(ys)), coins


def recadrer(bpy, scene, objets, cam, cible, cad):
    """1.4.116 (Philippe, 13/12 : « brouillon déplorable on voit pas l'avion », seulement une roue en gros plan) : à chaque
    clef de la caméra, le sujet principal doit se voir. Trop près (il déborde des deux côtés) : la caméra recule dans son axe
    jusqu'à ce qu'il tienne dans 70 % de l'image ; hors champ ou derrière elle : elle le vise. Un sujet qui entre par un bord
    (« vient du haut et de la gauche ») reste permis : seul l'excès est corrigé."""
    from mathutils import Vector
    sc = bpy.context.scene
    ob = objets.get(scene.get("principal") or "")
    if ob is None or scene.get("camera_exacte"):
        return
    if scene.get("camera_fixe"):
        return recadrer_fixe(bpy, scene, objets, cam, cible)
    for c in scene["camera"]["cles"]:
        image = 1 + round(float(c["t"]) * cad)
        sc.frame_set(image)
        cadre, coins = _cadre(bpy, cam, ob)
        centre = sum(coins, Vector()) / len(coins)
        change = False
        if cadre is None or cadre[2] < -0.25 or cadre[0] > 1.25 or cadre[3] < -0.25 or cadre[1] > 1.25:
            cible.location = centre                    # perdu : on le vise
            cible.keyframe_insert("location", frame=image)
            sc.frame_set(image)
            cadre, coins = _cadre(bpy, cam, ob)
            change = True
        for _k in range(10):                           # trop près : on recule dans l'axe de visée
            if cadre is None:
                break
            larg, haut = cadre[2] - cadre[0], cadre[3] - cadre[1]
            if larg <= 0.9 and haut <= 0.9:
                break
            axe = cam.matrix_world.translation - cible.matrix_world.translation
            facteur = min(2.5, max(1.15, max(larg, haut) / 0.7))
            cam.location = cible.matrix_world.translation + axe * facteur
            cam.keyframe_insert("location", frame=image)
            sc.frame_set(image)
            cadre, coins = _cadre(bpy, cam, ob)
            change = True
        if change:
            print(f"PHILCUT_RECADRAGE t={c['t']} cadre={[round(v, 2) for v in cadre] if cadre else None}", flush=True)


def resserrer(scene, q):
    """Le même éclaté, moins ample : chaque pièce s'écarte q fois moins de sa place."""
    for o in scene["objets"]:
        for c in o.get("eclatement") or []:
            c["ecart"] = c["ecart"] * q
        cles = o.get("cles") or []
        if o.get("forme") != "glb" and cles:
            p0 = list(cles[0]["pos"])
            for c in cles:
                c["pos"] = [a + (b - a) * q for a, b in zip(p0, c["pos"])]
    return scene


def recadrer_fixe(bpy, scene, objets, cam, cible):
    """1.4.190 : une seule place de caméra pour tout le plan, d'où l'objet se voit entier, éclaté compris."""
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    sc = bpy.context.scene
    pas = max(1, sc.frame_end // 16)
    points, entier = [], []
    for image in list(range(1, sc.frame_end + 1, pas)) + [sc.frame_end]:
        sc.frame_set(image)
        for ob in objets.values():
            for x in [ob] + list(ob.children_recursive):
                if x.type == "MESH":
                    coins = [x.matrix_world @ Vector(c) for c in x.bound_box]
                    points += coins
                    if image == 1:
                        entier += coins
    if not entier:
        return
    sc.frame_set(1)
    vise = (Vector([min(p[k] for p in entier) for k in range(3)]) + Vector([max(p[k] for p in entier) for k in range(3)])) / 2
    axe = cam.matrix_world.translation - cible.matrix_world.translation
    rayon = max((p - vise).length for p in entier)
    axe = axe.normalized() * rayon * 1.6
    for _k in range(30):
        cam.location, cible.location = vise + axe, vise
        for o in (cam, cible):
            for c in scene["camera"]["cles"]:
                o.keyframe_insert("location", frame=1 + round(float(c["t"]) * sc.render.fps))
        sc.frame_set(1)
        bpy.context.view_layer.update()
        pts = [world_to_camera_view(sc, cam, p) for p in points]
        if all(p.z > 0 and 0.03 < p.x < 0.97 and 0.03 < p.y < 0.97 for p in pts):
            break
        axe = axe * 1.12
    boite = (scene.get("jonction") or {}).get("boite")
    if boite:                              # l'objet entier sera amené dans cette boîte : ses pièces doivent rester dans l'image
        def cote(ps):
            return min(p.x for p in ps), 1 - max(p.y for p in ps), max(p.x for p in ps), 1 - min(p.y for p in ps)
        e, x = cote([world_to_camera_view(sc, cam, p) for p in entier]), cote(pts)
        k = boite[2] / max(1e-6, e[2] - e[0])
        dx, dy = boite[0] + boite[2] / 2 - (e[0] + e[2]) / 2 * k, boite[1] + boite[3] - e[3] * k
        q = 1.0
        for n, borne in enumerate((0.02, 0.02, 0.98, 0.98)):
            d = dx if n % 2 == 0 else dy
            a, b = e[n] * k + d, x[n] * k + d
            if (b - borne) * (1 if n > 1 else -1) > 0 and abs(b - a) > 1e-6:
                q = min(q, max(0.35, (borne - a) / (b - a)))
        scene["_ampleur"] = q
    print(f"PHILCUT_RECADRAGE fixe distance={axe.length:.2f}", flush=True)


def habiller(bpy, scene, objets, cam):
    """1.4.106 (Philippe, 12/12 : « on colle le dessin du Piper sur le pantin de l'avion qui éclate ») : le dessin de référence
    est projeté depuis la caméra, à la première image, sur toutes les pièces marquées « dessin » ; chaque pièce garde ensuite
    son morceau de dessin quand elle s'écarte. Le dessin arrive déjà recadré sur le sujet (brouillon3d.fabriquer)."""
    from bpy_extras.object_utils import world_to_camera_view
    textures = scene.get("textures") or {}
    if not textures:
        return 0
    sc = bpy.context.scene
    sc.frame_set(1)
    bpy.context.view_layer.update()
    n = 0
    for dessin, chemin in textures.items():
        if not os.path.exists(chemin):
            continue
        pieces = [objets[o["id"]] for o in scene["objets"] if o.get("dessin") == dessin and o["id"] in objets]
        pieces = [p for p in pieces if p.type == "MESH"]
        if not pieces:
            continue
        ecran = {}
        for p in pieces:                      # chaque sommet vu par la caméra, au début du plan
            mw = p.matrix_world
            ecran[p.name] = [world_to_camera_view(sc, cam, mw @ v.co) for v in p.data.vertices]
        xs = [c.x for l in ecran.values() for c in l]
        ys = [c.y for l in ecran.values() for c in l]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        lx, ly = max(1e-6, x1 - x0), max(1e-6, y1 - y0)
        image = bpy.data.images.load(chemin, check_existing=True)
        for p in pieces:
            me = p.data
            uv = me.uv_layers.new(name="dessin")
            me.uv_layers.active = uv
            for boucle in me.loops:
                c = ecran[p.name][boucle.vertex_index]
                uv.data[boucle.index].uv = ((c.x - x0) / lx, (c.y - y0) / ly)
            m = bpy.data.materials.new("d_" + p.name)
            m.use_nodes = True
            arbre = m.node_tree
            bsdf = arbre.nodes.get("Principled BSDF")
            tex = arbre.nodes.new("ShaderNodeTexImage")
            tex.image = image
            tex.extension = "EXTEND"
            arbre.nodes.active = tex                 # Workbench « Texture » montre le nœud actif
            if bsdf is not None:
                arbre.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
            me.materials.clear()
            me.materials.append(m)
            n += 1
    return n


def _moteur(bpy, moteur, textures=False):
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
        sh.color_type = "TEXTURE" if textures else "MATERIAL"     # 1.4.106 : les dessins projetés se voient
        if textures:                                  # 1.4.107 : l'éclairage studio assombrissait les dessins (jaune → brun)
            try:
                sc.view_settings.exposure = 0.6
            except Exception:      # noqa: BLE001
                pass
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
    if scene.pop("_ampleur", 1.0) < 0.98:             # 1.4.190 : une roue ou l'hélice sortait de l'image
        q = 1.0
        for _k in range(3):                           # la perspective n'est pas proportionnelle : on vérifie
            objets, cam = construire(bpy, scene)
            q = scene.pop("_ampleur", 1.0)
            if q > 0.98:
                break
            resserrer(scene, q)
            objets, cam = construire(bpy, scene)
    habilles = habiller(bpy, scene, objets, cam)
    print(f"PHILCUT_DESSINS {habilles}", flush=True)
    _moteur(bpy, moteur, bool(habilles) or any(o.get("textures") for o in scene["objets"]))   # 1.4.121 : GLB texturé
    if scene.get("fond_transparent"):                 # 1.4.134 : fond transparent, la couleur de la photo est posée ensuite
        bpy.context.scene.render.film_transparent = True
        bpy.context.scene.render.image_settings.color_mode = "RGBA"
    if scene.get("rendu_final"):                      # 1.4.188 : ce rendu sera l'image finale : bords lissés, trait fin entre les pièces
        try:
            sc_ = bpy.context.scene
            sc_.display.render_aa = "32"
            sh_ = sc_.display.shading
            sh_.cavity_type = "BOTH"
            sh_.show_object_outline = True
            sh_.object_outline_color = (0.09, 0.06, 0.04)
        except Exception as e:      # noqa: BLE001
            print(f"PHILCUT_FINAL {e}", flush=True)
    if scene.get("couleurs_exactes"):                 # 1.4.132 : éclaté d'une photo : fond et textures sans courbe de rendu
        try:
            bpy.context.scene.view_settings.view_transform = "Standard"
            bpy.context.scene.view_settings.exposure = 0.0
        except Exception as e:      # noqa: BLE001
            print(f"PHILCUT_COULEURS {e}", flush=True)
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
