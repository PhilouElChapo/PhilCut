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


# ------------------------------------------------------------------ 1.4.250 : pièces fines d'un éclaté (Philippe, 02/01/2027 : « le secret de la
# réussite est le nombre de détails » ; « c'est le prompt qui fait générer Blender, tout est inventé »). Boîte de 1 m, mise ensuite à « dims ».
def _hasard(graine):
    import random
    return random.Random(graine)


def _bruit(x, y, z):
    from mathutils import noise, Vector
    return noise.noise(Vector((x, y, z)))


def _maillage(bpy, nom, sommets, faces, lisse=True):
    me = bpy.data.meshes.new(nom)
    me.from_pydata(sommets, [], faces)
    me.validate()
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = lisse
    if lisse:
        try:                                          # les arêtes vives restent vives (bord d'une carrure, d'une lunette)
            me.set_sharp_from_angle(angle=math.radians(38))
        except Exception:       # noqa: BLE001
            pass
    ob = bpy.data.objects.new(nom, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _tourne(bpy, nom, profil, rayon=None, bouge=None, n=96, ferme=False, lisse=True):
    """Solide de révolution autour de z : profil [(rho, z)] ; rayon(angle) multiplie rho ; bouge(x, y, z) -> (x, y, z)."""
    s, f = [], []
    for rho, z in profil:
        for k in range(n):
            a = 2 * math.pi * k / n
            r = rho * (rayon(a, rho, z) if rayon else 1.0)
            p = (r * math.cos(a), r * math.sin(a), z)
            s.append(bouge(*p) if bouge else p)
    m = len(profil)
    for i in range(m if ferme else m - 1):
        for k in range(n):
            k2, j = (k + 1) % n, (i + 1) % m
            f.append((i * n + k, i * n + k2, j * n + k2, j * n + k))
    return _maillage(bpy, nom, s, f, lisse)


def _bord_rond(r, h, arrondi, trou=0.0, pas=6, anneaux=10):
    """Profil d'une galette (rho, z) de haut en bas, bords arrondis ; trou : profil fermé d'un anneau."""
    e = min(h / 2, (r - trou) / 2) * max(0.05, min(1.0, arrondi))

    def quart(cx, cz, a0, a1):
        return [(cx + e * math.cos(a0 + (a1 - a0) * k / pas), cz + e * math.sin(a0 + (a1 - a0) * k / pas)) for k in range(pas + 1)]
    hp = math.pi / 2
    if trou > 0:
        plat = [(trou + e + (r - trou - 2 * e) * k / anneaux, h / 2) for k in range(anneaux + 1)]
        bas = [(x, -h / 2) for x, _z in reversed(plat)]
        return quart(trou + e, h / 2 - e, 2 * hp, hp)[:-1] + plat + quart(r - e, h / 2 - e, hp, 0)[1:] + quart(r - e, -h / 2 + e, 0, -hp)[:-1] \
            + bas + quart(trou + e, -h / 2 + e, -hp, -2 * hp)[1:]
    plat = [((r - e) * k / anneaux, h / 2) for k in range(anneaux + 1)]
    return plat + quart(r - e, h / 2 - e, hp, 0)[1:] + quart(r - e, -h / 2 + e, 0, -hp)[:-1] + [(x, -h / 2) for x, _z in reversed(plat)]


def _galette(bpy, o, d):
    """Tranche ronde : pain, steak, tomate, cornichon, disque, verre, cadran. « trou » en fait un anneau, « bosses » une surface irrégulière."""
    b, g, p = d.get("bosses", 0), d["graine"], d.get("proportion", 0.2)
    trou = 0.5 * d.get("trou", 0)
    profil = [(r, z) for r, z in _bord_rond(0.5, p, d.get("arrondi", 0.3), trou)]

    def bouge(x, y, z):
        if b:
            k = _bruit(x * 4 + g, y * 4, z * 6) + 0.6 * _bruit(x * 13 + g, y * 13, z * 13) + 0.35 * _bruit(x * 34, y * 34 + g, z * 34)
            n = math.sqrt(x * x + y * y) or 1
            bord = min(1.0, n / 0.45)
            return (x * (1 + 0.1 * b * k * bord), y * (1 + 0.1 * b * k * bord), z + 0.05 * b * (min(0.25, k) if z > 0 else 0.7 * k))
        return (x, y, z)
    return _tourne(bpy, o["id"], profil, None, bouge, 128 if b else 96, ferme=trou > 0)


def _dome(bpy, o, d):
    """Demi-boule aplatie, dessous plat (pain du dessus, capot, cloche) ; « grains » posés dessus, pris dans la même pièce."""
    g, p, b = d["graine"], d.get("proportion", 0.45), d.get("bosses", 0.15)
    profil = [(0.5 * math.sin(t) ** 0.72, p * (math.cos(t) ** 0.9 if t < math.pi / 2 else 0) - p / 2 + 0.16 * p) for t in
              [math.pi / 2 * k / 22 for k in range(23)]]
    profil += [(0.485, -p / 2 + 0.05 * p), (0.45, -p / 2)] + [(0.45 * (1 - k / 8), -p / 2) for k in range(1, 9)]

    def bouge(x, y, z):
        k = _bruit(x * 3 + g, y * 3, z * 3) + 0.3 * _bruit(x * 11, y * 11 + g, z * 11)
        return (x * (1 + 0.05 * b * k), y * (1 + 0.05 * b * k), z + 0.05 * b * k * (1 if z > 0 else 0.3))
    ob = _tourne(bpy, o["id"], profil, None, bouge, 112)
    if d.get("couleur2"):
        ob.data.materials.append(None)
        ob.data.materials.append(None)
        for f in ob.data.polygons:
            if f.normal.z < -0.6:
                f.material_index = 1
    al, petits = _hasard(g), []
    for _k in range(int(d.get("grains", 0))):
        a, t = al.uniform(0, 2 * math.pi), math.acos(al.uniform(0.38, 1.0))
        r, z = 0.5 * math.sin(t) ** 0.72, p * math.cos(t) ** 0.9 - p / 2 + 0.16 * p
        petits.append(((r * math.cos(a), r * math.sin(a), z), (al.uniform(-0.5, 0.5) + t * math.sin(-a), t * math.cos(a), al.uniform(0, 3.1))))
    return ob, petits


def _feuille(bpy, o, d):
    """Feuille de salade : disque froissé, bord ondulé, qui retombe un peu."""
    g, p = d["graine"], d.get("proportion", 0.16)
    s, f, m, n = [], [], 26, 160
    for i in range(m + 1):
        q = i / m
        for k in range(n):
            a = 2 * math.pi * k / n
            bord = 1 + 0.13 * _bruit(2.2 * math.cos(a) + g, 2.2 * math.sin(a), 0) * q + 0.05 * math.sin(23 * a + 3 * _bruit(math.cos(a), g, 1)) * q ** 4
            r = 0.47 * q * bord
            x, y = r * math.cos(a), r * math.sin(a)
            z = p * (0.55 * q ** 5 * math.sin(17 * a + 4 * _bruit(2 * x + g, 2 * y, 3)) + 0.45 * _bruit(6 * x + g, 6 * y, 2) * q - 0.5 * q ** 3)
            z += 0.012 * _bruit(28 * x, 28 * y + g, 5)
            s.append((x, y, z))
    for i in range(m):
        for k in range(n):
            f.append((i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k))
    ob = _maillage(bpy, o["id"], s, f)
    e = ob.modifiers.new("e", "SOLIDIFY")
    e.thickness = 0.008
    return ob


def _souple(bpy, o, d):
    """Tranche carrée molle (fromage, tissu, serviette) : les coins tombent."""
    p, chute = d.get("proportion", 0.3), d.get("souple", 0.6)
    s, f, n = [], [], 40
    for i in range(n + 1):
        for j in range(n + 1):
            x, y = i / n - 0.5, j / n - 0.5
            r = math.hypot(x, y)
            z = -p * chute * 2.6 * max(0.0, r - 0.34) ** 1.25 / 0.37 ** 0.25
            k = max(0.0, r - 0.36)
            s.append((x * (1 - 0.5 * k * chute), y * (1 - 0.5 * k * chute), z + 0.006 * _bruit(5 * x + d["graine"], 5 * y, 0)))
    for i in range(n):
        for j in range(n):
            a = i * (n + 1) + j
            f.append((a, a + 1, a + n + 2, a + n + 1))
    ob = _maillage(bpy, o["id"], s, f)
    e = ob.modifiers.new("e", "SOLIDIFY")
    e.thickness = 0.022
    c = ob.modifiers.new("c", "BEVEL")
    c.width, c.segments, c.limit_method = 0.008, 3, "ANGLE"
    return ob


def _tube(bpy, nom, points, epais, ferme=True, rond=12, plat=1.0):
    """Un fil le long des points : sauce, rondelle d'oignon, spiral, tuyau."""
    from mathutils import Vector
    s, f, n = [], [], len(points)
    P = [Vector(p) for p in points]
    for i, q in enumerate(P):
        t = (P[(i + 1) % n] - P[i - 1]) if ferme else (P[min(n - 1, i + 1)] - P[max(0, i - 1)])
        t = t.normalized() if t.length > 1e-9 else Vector((1, 0, 0))
        u = Vector((0, 0, 1)).cross(t)
        u = u.normalized() if u.length > 1e-6 else Vector((1, 0, 0))
        w = t.cross(u)
        for k in range(rond):
            a = 2 * math.pi * k / rond
            s.append(tuple(q + u * epais * math.cos(a) + w * epais * plat * math.sin(a)))
    for i in range(n if ferme else n - 1):
        for k in range(rond):
            f.append((i * rond + k, i * rond + (k + 1) % rond, ((i + 1) % n) * rond + (k + 1) % rond, ((i + 1) % n) * rond + k))
    if not ferme:
        f += [tuple(range(rond)), tuple((n - 1) * rond + k for k in range(rond))]
    return _maillage(bpy, nom, s, f)


def _filet(bpy, o, d):
    """Filet de sauce en boucles irrégulières."""
    g, tours, p = d["graine"], max(1, int(d.get("tours", 3))), d.get("proportion", 0.08)
    pts, n = [], 90 * tours
    for k in range(n):
        a = 2 * math.pi * k / 90
        r = 0.44 - 0.3 * (k / n) + 0.05 * _bruit(2 * math.cos(a) + g, 2 * math.sin(a), k / 90) + 0.035 * math.sin(7 * a + g)
        pts.append((r * math.cos(a), r * math.sin(a), p * 0.3 * _bruit(k / 15, g, 0)))
    return _tube(bpy, o["id"], pts, 0.02, False, 12, 0.7)


def _rondelles(bpy, o, d):
    """Rondelles d'oignon : plusieurs anneaux souples, décalés."""
    al, obs, n = _hasard(d["graine"]), [], max(1, int(d.get("nombre", 4)))
    for j in range(n):
        R, cx, cy, cz = 0.43 - 0.2 * j / n, al.uniform(-0.06, 0.06), al.uniform(-0.06, 0.06), (j - n / 2) * 0.03
        ph = al.uniform(0, 6)
        pts = [(cx + R * (1 + 0.05 * math.sin(2 * a + ph)) * math.cos(a), cy + R * math.sin(a), cz + 0.02 * math.sin(3 * a + ph)) for a in
               [2 * math.pi * k / 90 for k in range(90)]]
        obs.append(_tube(bpy, o["id"], pts, 0.014, True, 12, 2.2))
    return _joindre(bpy, obs)


def _joindre(bpy, obs):
    if len(obs) == 1:
        return obs[0]
    import bmesh
    bm = bmesh.new()
    for x in obs:
        me = x.data.copy()
        me.transform(x.matrix_basis)
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    bm.to_mesh(obs[0].data)
    bm.free()
    from mathutils import Matrix
    obs[0].matrix_basis = Matrix()
    for x in obs[1:]:
        bpy.data.objects.remove(x, do_unlink=True)
    return obs[0]


def _bloc(bpy, L, l, h, pos=(0, 0, 0), angle=0.0, arrondi=0.25):
    """Barre aux bouts ronds, posée à plat et tournée autour de z."""
    from mathutils import Matrix
    r = l / 2
    n, pts = 10, []
    for s, cx in ((1, L / 2 - r), (-1, -L / 2 + r)):
        for k in range(n + 1):
            a = (-math.pi / 2 + math.pi * k / n) + (0 if s > 0 else math.pi)
            pts.append((cx + r * math.cos(a), r * math.sin(a)))
    m = len(pts)
    som = [(x, y, h / 2) for x, y in pts] + [(x, y, -h / 2) for x, y in pts]
    fa = [tuple(range(m)), tuple(range(2 * m - 1, m - 1, -1))] + [(k, (k + 1) % m, m + (k + 1) % m, m + k) for k in range(m)]
    ob = _maillage(bpy, "bloc", som, fa, False)
    ob.matrix_basis = Matrix.Translation(pos) @ Matrix.Rotation(angle, 4, "Z")
    return ob


def _engrenage(bpy, o, d):
    """Roue dentée : dents vraies, jante, rayons, moyeu et pignon."""
    dents, ray, h = max(0, int(d.get("dents", 40))), int(d.get("rayons", 5)), d.get("proportion", 0.08)
    pas, creux = max(1, dents) and 8, min(0.09, 2.4 / max(12, dents)) if dents else 0

    def r(a, rho, z):
        if rho < 0.44 or not dents:
            return 1.0
        u = (a * dents / (2 * math.pi)) % 1.0
        return 1.0 if u < 0.38 else 1 - creux * 2 * min(1.0, (u - 0.38) / 0.12 if u < 0.5 else 1.0 if u < 0.88 else (1 - u) / 0.12)
    n = max(96, dents * pas)
    jante = _tourne(bpy, o["id"], [(0.385, h / 2), (0.49, h / 2), (0.5, h / 2 - 0.006), (0.5, -h / 2 + 0.006), (0.49, -h / 2), (0.385, -h / 2)], r, None, n,
                    True, False)
    obs = [jante] + [_bloc(bpy, 0.42, 0.05, h * 0.8, (0.2 * math.cos(a), 0.2 * math.sin(a), 0), a) for a in
                     [2 * math.pi * k / ray for k in range(ray)]]
    obs.append(_tourne(bpy, "m", _bord_rond(0.09, h * 1.5, 0.3, 0.03), None, None, 48, True, False))
    if d.get("pignon", True):
        m = 10
        obs.append(_tourne(bpy, "p", [(0.03, h * 2.2), (0.075, h * 2.2), (0.075, h * 0.7), (0.03, h * 0.7)],
                           lambda a, rho, z: 1.0 if rho < 0.05 or (a * m / 6.2832) % 1 < 0.5 else 0.72, None, 80, True, False))
    return _joindre(bpy, obs)


def _anneau(bpy, o, d):
    """Lunette, carrure, réhaut : anneau à bords vifs, cannelures (« dents ») et repères en relief (« reperes »)."""
    t, h, dents, rep = 0.5 * d.get("trou", 0.8), d.get("proportion", 0.15), int(d.get("dents", 0)), int(d.get("reperes", 0))
    e = min(0.02, h / 5, (0.5 - t) / 4)
    profil = [(t, h / 2 - e), (t + e, h / 2), (0.5 - 2 * e, h / 2), (0.5, h / 2 - 2 * e), (0.5, -h / 2 + e), (0.5 - e, -h / 2), (t + e, -h / 2), (t, -h / 2 + e)]
    f = (lambda a, rho, z: 1 - (0.018 if (a * dents / 6.28318) % 1 > 0.5 and rho > 0.49 else 0)) if dents else None
    obs = [_tourne(bpy, o["id"], profil, f, None, max(160, dents * 8), True, not dents)]
    petits = [((0.5 * (t + 0.5) * math.cos(a), 0.5 * (t + 0.5) * math.sin(a), h / 2), a, k % 5 == 0 if rep > 12 else k % 3 == 0) for k, a in
              enumerate([2 * math.pi * k / rep for k in range(rep)])] if rep else []
    return obs[0], [("repere", (0.5 - t) * 0.55, x) for x in petits]


def _plaque(bpy, o, d):
    """Platine ou pont de montre, circuit : contour découpé, trous de vis, rubis."""
    g, h = d["graine"], d.get("proportion", 0.06)
    al = _hasard(g)
    part = min(1.0, max(0.15, d.get("secteur", 1.0)))
    if part >= 0.99:
        ob = _tourne(bpy, o["id"], _bord_rond(0.5, h, 0.3, 0.0), None, None, 128, False, False)
        centres = [(al.uniform(0.15, 0.42), al.uniform(0, 6.28)) for _k in range(int(d.get("nombre", 6)))]
    else:
        n, pts = 60, []
        r0, am = 0.14, 2 * math.pi * part
        for k in range(n + 1):
            a = am * k / n
            pts.append((0.5 * math.cos(a), 0.5 * math.sin(a)))
        for k in range(n + 1):
            a = am * (1 - k / n)
            r = r0 + 0.13 * (0.5 + 0.5 * math.sin(3.2 * a + g)) * math.sin(math.pi * k / n)
            pts.append((r * math.cos(a), r * math.sin(a)))
        m = len(pts)
        som = [(x, y, h / 2) for x, y in pts] + [(x, y, -h / 2) for x, y in pts]
        import mathutils.geometry as MG
        from mathutils import Vector
        tri = MG.tessellate_polygon([[Vector((x, y, 0)) for x, y in pts]])
        fa = [tuple(t) for t in tri] + [tuple(m + i for i in reversed(t)) for t in tri] + [(k, (k + 1) % m, m + (k + 1) % m, m + k) for k in range(m)]
        ob = _maillage(bpy, o["id"], som, fa, False)
        centres = [(0.42, am * (k + 0.5) / max(1, int(d.get("nombre", 3)))) for k in range(int(d.get("nombre", 3)))]
    b = ob.modifiers.new("c", "BEVEL")
    b.width, b.segments, b.limit_method = h * 0.18, 2, "ANGLE"
    return ob, [("vis" if k % 2 == 0 else "rubis", 0.035, ((r * math.cos(a), r * math.sin(a), h / 2), a, False)) for k, (r, a) in enumerate(centres)]


def _vis(bpy, o, d):
    """Vis : tête fendue, tige filetée. Debout sur z."""
    obs = [_tourne(bpy, o["id"], _bord_rond(0.5, 0.28, 0.35), None, lambda x, y, z: (x, y, z + 0.86 - (0.1 if abs(y) < 0.07 and z > 0.05 else 0)), 64, False, False)]
    pro = [(0.0, 0.75)] + [((0.24 if k % 2 else 0.29), 0.74 - 1.6 * k / 24) for k in range(25)] + [(0.0, -0.95)]
    obs.append(_tourne(bpy, "t", pro, None, None, 32, False, False))
    ob = _joindre(bpy, obs)
    return ob


def _aiguille(bpy, o, d):
    """Aiguille de montre, lame : longue sur x, pivot à x = -0,3."""
    h = d.get("proportion", 0.03)
    pts = [(-0.5, -0.02), (-0.5, 0.02), (-0.33, 0.03), (-0.1, 0.045), (0.4, 0.028), (0.5, 0), (0.4, -0.028), (-0.1, -0.045), (-0.33, -0.03)]
    m = len(pts)
    som = [(x, y, h / 2) for x, y in pts] + [(x, y, -h / 2) for x, y in pts]
    ob = _maillage(bpy, o["id"], som, [tuple(range(m - 1, -1, -1)), tuple(range(m, 2 * m))] + [(k, (k + 1) % m, m + (k + 1) % m, m + k) for k in range(m)], False)
    r = _tourne(bpy, "r", [(x, z) for x, z in _bord_rond(0.06, h * 1.6, 0.3, 0.025)], None, lambda x, y, z: (x - 0.3, y, z), 40, True, False)
    return _joindre(bpy, [ob, r])


def _spirale(bpy, o, d):
    """Ressort spiral plat (balancier) ou ressort."""
    tours, h = max(2, int(d.get("tours", 9))), d.get("proportion", 0.03)
    n = tours * 60
    return _tube(bpy, o["id"], [((0.05 + 0.44 * k / n) * math.cos(k / 60 * 6.28318), (0.05 + 0.44 * k / n) * math.sin(k / 60 * 6.28318), 0) for k in range(n)],
                 0.006, False, 6, max(1.0, h / 0.012))


def _boite(bpy, o, d):
    """Bloc aux arêtes douces (batterie, puce, boîtier, brique)."""
    bpy.ops.mesh.primitive_cube_add(size=1.0)
    ob = bpy.context.active_object
    dims = o.get("dims") or [1, 1, 1]
    ob.data.transform(__import__("mathutils").Matrix.Diagonal([max(0.001, float(x)) for x in dims] + [1]))
    b = ob.modifiers.new("c", "BEVEL")
    b.width, b.segments = min(float(x) for x in dims) * 0.5 * max(0.03, min(1.0, d.get("arrondi", 0.25))), 5
    ob["deja"] = 1
    for p in ob.data.polygons:
        p.use_smooth = False
    return ob


FORMES_FINES = {"galette": _galette, "dome": _dome, "feuille": _feuille, "tranche_souple": _souple, "filet": _filet, "rondelles": _rondelles,
                "engrenage": _engrenage, "anneau": _anneau, "plaque": _plaque, "vis": _vis, "aiguille": _aiguille, "spirale": _spirale, "boite": _boite}

# ---- 1.4.251 : quatre formes universelles (profil, contour, tube, coque) et les pièces toutes prêtes. Chacune est ramenée à « dims ».
def _souple_ligne(pts, n=8, ferme=False):
    """Une courbe douce qui passe par les points (Catmull-Rom)."""
    m = len(pts)
    if m < 3:
        return [tuple(p) for p in pts]
    out, fin = [], m if ferme else m - 1
    for i in range(fin):
        a, b, c, d = (pts[(i + k) % m] if ferme else pts[max(0, min(m - 1, i + k))] for k in (-1, 0, 1, 2))
        for j in range(n):
            t = j / n
            out.append(tuple(0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t + (3 * q - p - 3 * r + s) * t ** 3) for p, q, r, s in zip(a, b, c, d)))
    return out if ferme else out + [tuple(pts[-1])]


def _indice(ob, k):
    """La matière k de la pièce : 0 couleur, 1 couleur2, 2 métal clair, 3 noir brillant."""
    for p in ob.data.polygons:
        p.material_index = k
    return ob


def _boucles(bpy, nom, boucles, h, biseau=0.0):
    """Une plaque découpée : le premier contour, puis ses trous ; épaisseur h, arêtes adoucies."""
    cu = bpy.data.curves.new(nom, "CURVE")
    cu.dimensions, cu.fill_mode = "2D", "BOTH"
    cu.extrude, cu.bevel_depth, cu.bevel_resolution = max(1e-4, h / 2 - biseau), biseau, 2
    for pts in boucles:
        s = cu.splines.new("POLY")
        s.points.add(len(pts) - 1)
        for p, (x, y) in zip(s.points, pts):
            p.co = (x, y, 0, 1)
        s.use_cyclic_u = True
    tmp = bpy.data.objects.new(nom, cu)
    bpy.context.scene.collection.objects.link(tmp)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(tmp, do_unlink=True)
    for p in me.polygons:
        p.use_smooth = False
    ob = bpy.data.objects.new(nom, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _rond(cx, cy, r, n=32):
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def _carre_rond(L, l, r, n=8):
    out = []
    for sx, sy, a0 in ((1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)):
        out += [(sx * (L / 2 - r) + r * math.cos((a0 + k / n) * math.pi / 2), sy * (l / 2 - r) + r * math.sin((a0 + k / n) * math.pi / 2)) for k in range(n + 1)]
    return out


def _boule(bpy, pos, r, sz=1.0, n=20):
    return _tourne(bpy, "b", [(r * math.sin(math.pi * k / 12), pos[2] + r * sz * math.cos(math.pi * k / 12)) for k in range(13)], None,
                   lambda x, y, z: (x + pos[0], y + pos[1], z), n)


def _pave(bpy, L, l, h, pos=(0, 0, 0), r=0.0):
    ob = _boucles(bpy, "pv", [_carre_rond(L, l, min(r, L / 2.01, l / 2.01), 5) if r else [(L / 2, l / 2), (-L / 2, l / 2), (-L / 2, -l / 2), (L / 2, -l / 2)]], h,
                  min(h, L, l) * 0.06)
    from mathutils import Matrix
    ob.data.transform(Matrix.Translation(pos))
    return ob


def _profil(bpy, o, d):
    """Universelle : un objet tourné autour de z d'après son demi-profil [[rayon, hauteur], …] de haut en bas (bouteille, verre, vase, cône, jante)."""
    pts = [(max(0.0, p[0]), p[1]) for p in d.get("points") or [[0, 1], [0.5, 1], [0.5, 0], [0, 0]]]
    if d.get("lisse"):
        pts = [(max(0.0, r), z) for r, z in _souple_ligne(pts, 6)]
    if not d.get("creux"):
        pts = ([(0.0, pts[0][1])] if pts[0][0] > 1e-4 else []) + pts + ([(0.0, pts[-1][1])] if pts[-1][0] > 1e-4 else [])
    ob = _tourne(bpy, o["id"], pts, None, None, 96)
    if d.get("creux"):
        e = ob.modifiers.new("e", "SOLIDIFY")
        e.thickness = 0.03 * max(p[0] for p in pts) * 2
    return ob


def _contour(bpy, o, d):
    """Universelle : une silhouette découpée [[x, y], …] avec ses trous [[x, y, rayon], …] et une épaisseur."""
    pts = [(p[0], p[1]) for p in d.get("points") or [[-1, -1], [1, -1], [1, 1], [-1, 1]]]
    if d.get("lisse"):
        pts = _souple_ligne(pts, 8, True)
    L = max(p[0] for p in pts) - min(p[0] for p in pts) or 1
    h = L * d.get("proportion", 0.1)
    return _boucles(bpy, o["id"], [pts] + [_rond(*t) for t in d.get("trous") or []], h, h * 0.12)


def _chemin(bpy, o, d):
    """Universelle : un fil, un câble, un tuyau, un lacet le long de [[x, y, z], …] ; « epaisseur » par rapport à sa plus grande dimension."""
    pts = [tuple(p) for p in d.get("points") or [[-1, 0, 0], [0, 0.2, 0], [1, 0, 0]]]
    L = max(max(p[k] for p in pts) - min(p[k] for p in pts) for k in range(3)) or 1
    return _tube(bpy, o["id"], _souple_ligne(pts, 12), L * d.get("epaisseur", 0.05) / 2, False, 16, 0.35 if d.get("plat") else 1.0)


def _coque(bpy, o, d):
    """Universelle : un corps lisse le long de x d'après ses sections [[x, largeur, hauteur, décalage en hauteur], …] : fuselage, carrosserie, chaussure, poisson."""
    sec = sorted([list(s) + [0] * (4 - len(s)) for s in d.get("sections") or [[0, 0.1, 0.1, 0], [0.5, 1, 1, 0], [1, 0.1, 0.1, 0]]], key=lambda s: s[0])
    pts = _souple_ligne([tuple(s[:4]) for s in sec], 8)
    exp, n, s, f = 2.0 / (2 + 5 * d.get("carre", 0.0)), 56, [], []
    for x, l, h, dz in pts:
        l, h = max(0.002, l), max(0.002, h)
        for k in range(n):
            a = 2 * math.pi * k / n
            c, q = math.cos(a), math.sin(a)
            s.append((x, l / 2 * math.copysign(abs(c) ** exp, c), dz + h / 2 * math.copysign(abs(q) ** exp, q)))
    m = len(pts)
    for i in range(m - 1):
        f += [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for k in range(n)]
    f += [tuple(range(n)), tuple((m - 1) * n + k for k in range(n))]
    return _maillage(bpy, o["id"], s, f)


def _ressort(bpy, o, d):
    tours, e, p = max(2, int(d.get("tours", 7))), d.get("epaisseur", 0.12), max(0.3, d.get("proportion", 1.5))
    n = tours * 40
    R = 0.5 - e / 2
    plat = lambda u: max(0.0, min(1.0, (u - 0.06) / 0.88))           # noqa: E731 : les bouts posés à plat
    return _tube(bpy, o["id"], [(R * math.cos(k / 40 * 6.28318), R * math.sin(k / 40 * 6.28318), p * plat(k / n)) for k in range(n + 1)], e / 2, False, 12)


def _roulement(bpy, o, d):
    h, n = max(0.1, d.get("proportion", 0.25)), max(6, int(d.get("nombre", 10)))
    gorge = lambda a, b, s: [(a, h / 2), (b, h / 2), (b + s * 0.0, h * 0.2), (b - s * 0.02, 0), (b, -h * 0.2), (b, -h / 2), (a, -h / 2)]      # noqa: E731
    obs = [_tourne(bpy, o["id"], gorge(0.5, 0.41, -1)[::-1], None, None, 96, True), _tourne(bpy, "i", gorge(0.2, 0.29, 1), None, None, 96, True),
           _indice(_tourne(bpy, "c", _bord_rond(0.38, h * 0.3, 0.2, 0.32), None, None, 72, True), 1)]
    obs += [_indice(_boule(bpy, (0.35 * math.cos(6.28318 * k / n), 0.35 * math.sin(6.28318 * k / n), 0), min(0.06, h * 0.4)), 2) for k in range(n)]
    return _joindre(bpy, obs)


def _hexa(a, rho, z):
    return math.cos(math.pi / 6) / math.cos((a % (math.pi / 3)) - math.pi / 6)


def _boulon(bpy, o, d):
    tete = _tourne(bpy, o["id"], [(0, 1.0), (0.44, 1.0), (0.5, 0.97), (0.5, 0.72), (0, 0.72)], lambda a, r, z: _hexa(a, r, z) if r > 0.45 else 1.0, None, 72, False, False)
    col = _tourne(bpy, "c", [(0, 0.72), (0.55, 0.72), (0.55, 0.68), (0, 0.68)], None, None, 64, False, False)
    pro = [(0, 0.68), (0.25, 0.68), (0.25, 0.35)] + [((0.25 if k % 2 else 0.21), 0.35 - 1.3 * k / 40) for k in range(1, 41)] + [(0.17, -1.0), (0, -1.0)]
    return _joindre(bpy, [tete, col, _tourne(bpy, "t", pro, None, None, 40, False, False)])


def _ecrou(bpy, o, d):
    h = max(0.2, d.get("proportion", 0.5))
    return _tourne(bpy, o["id"], [(0.27, h / 2), (0.46, h / 2), (0.5, h / 2 - 0.03), (0.5, -h / 2 + 0.03), (0.46, -h / 2), (0.27, -h / 2)]
                   + [((0.24 if k % 2 else 0.27), -h / 2 + h * k / 9) for k in range(1, 9)], lambda a, r, z: _hexa(a, r, z) if r > 0.4 else 1.0, None, 72, True, False)


def _piston(bpy, o, d):
    g = [(0, 0.5), (0.47, 0.5), (0.5, 0.47)]
    for z in (0.36, 0.25, 0.14):
        g += [(0.5, z + 0.035), (0.45, z + 0.035), (0.45, z - 0.015), (0.5, z - 0.015)]
    corps = _tourne(bpy, o["id"], g + [(0.5, -0.5), (0.42, -0.5), (0.42, 0.02), (0, 0.02)], None, None, 96, False, False)
    axe = _indice(_tourne(bpy, "x", _bord_rond(0.1, 1.06, 0.1, 0.05), None, lambda x, y, z: (z, y, x - 0.2), 40, True), 2)
    segs = [_indice(_tourne(bpy, "s", _bord_rond(0.505, 0.03, 0.2, 0.46), None, lambda x, y, z, q=z: (x, y, z + q + 0.01), 96, True, False), 2) for z in (0.36, 0.25)]
    return _joindre(bpy, [corps, axe] + segs)


def _bielle(bpy, o, d):
    h = 0.16
    corps = _boucles(bpy, o["id"], [[(-0.3, 0.1), (0.36, 0.055), (0.36, -0.055), (-0.3, -0.1)]], h, 0.01)
    creux = _indice(_boucles(bpy, "k", [[(-0.24, 0.05), (0.33, 0.025), (0.33, -0.025), (-0.24, -0.05)]], h * 1.04, 0.0), 1)
    gros = _tourne(bpy, "g", _bord_rond(0.2, h * 1.15, 0.15, 0.13), None, lambda x, y, z: (x - 0.4, y, z), 64, True, False)
    petit = _tourne(bpy, "p", _bord_rond(0.11, h * 1.15, 0.15, 0.06), None, lambda x, y, z: (x + 0.43, y, z), 48, True, False)
    return _joindre(bpy, [corps, creux, gros, petit])


def _cylindre_moteur(bpy, o, d):
    """Cylindre à ailettes et sa culasse (moteur d'avion ou de moto)."""
    n, pts = max(5, int(d.get("nombre", 11))), [(0, 1.0), (0.2, 1.0), (0.2, 0.9), (0.42, 0.9), (0.42, 0.78)]
    for k in range(n):
        z = 0.76 - 1.5 * k / n
        pts += [(0.33, z), (0.5, z - 0.02), (0.5, z - 0.05), (0.33, z - 0.07)]
    pts += [(0.33, -0.8), (0.4, -0.8), (0.4, -1), (0, -1)]
    tubes = [_indice(_tube(bpy, "t", _souple_ligne([(s * 0.15, 0, 0.95), (s * 0.45, 0, 0.9), (s * 0.5, 0, 0.3), (s * 0.5, 0, -0.9)], 8), 0.035, False), 2) for s in (-1, 1)]
    return _joindre(bpy, [_tourne(bpy, o["id"], pts, None, None, 72, False, False)] + tubes)


def _stade(L, l, n=20):
    r = l / 2
    return [(L / 2 - r + r * math.cos(-math.pi / 2 + math.pi * k / n), r * math.sin(-math.pi / 2 + math.pi * k / n)) for k in range(n + 1)] + \
        [(-L / 2 + r + r * math.cos(math.pi / 2 + math.pi * k / n), r * math.sin(math.pi / 2 + math.pi * k / n)) for k in range(n + 1)]


def _le_long(pts, n):
    """n places régulières le long d'une boucle : [(x, y, angle)]."""
    seg = [math.dist(a, b) for a, b in zip(pts, pts[1:] + pts[:1])]
    tot, out = sum(seg), []
    for k in range(n):
        v, i = tot * k / n, 0
        while v > seg[i] and i < len(seg) - 1:
            v -= seg[i]
            i += 1
        a, b = pts[i], pts[(i + 1) % len(pts)]
        u = v / max(1e-9, seg[i])
        out.append((a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, math.atan2(b[1] - a[1], b[0] - a[0])))
    return out


def _chaine(bpy, o, d):
    pr = min(1.0, (o.get("dims") or [1, 0.5])[1] / max(0.001, (o.get("dims") or [1, 0.5])[0]))
    n = max(12, int(d.get("nombre", 24)) // 2 * 2)
    pts = _stade(1, max(0.12, pr))
    L = sum(math.dist(a, b) for a, b in zip(pts, pts[1:] + pts[:1])) / n
    obs = []
    for k, (x, y, a) in enumerate(_le_long(pts, n)):
        for s in (-1, 1):
            obs.append(_bloc(bpy, L * 1.45, L * 0.62, L * 0.12, (x, y, s * L * (0.3 if k % 2 else 0.42)), a))
        r = _tourne(bpy, "r", [(0, L * 0.5), (L * 0.16, L * 0.5), (L * 0.16, -L * 0.5), (0, -L * 0.5)], None, None, 16, False, False)
        r.location = (x - L / 2 * math.cos(a), y - L / 2 * math.sin(a), 0)
        bpy.context.view_layer.update()
        obs.append(_indice(r, 1))
    return _joindre(bpy, obs)


def _courroie(bpy, o, d):
    dx, dy, dz = (o.get("dims") or [1, 0.5, 0.1])
    e = d.get("epaisseur", 0.05)
    return _boucles(bpy, o["id"], [_stade(1, max(0.1, dy / dx)), _stade(1 - 2 * e, max(0.1, dy / dx) - 2 * e)], max(0.02, dz / dx), e * 0.2)


def _aile_fine(bpy, o, d):
    """Aile profilée : corde sur x (bord d'attaque en +x), envergure sur y, saumons plus étroits."""
    def naca(u):
        return 0.6 * (0.2969 * math.sqrt(max(0, u)) - 0.126 * u - 0.3516 * u * u + 0.2843 * u ** 3 - 0.1036 * u ** 4)
    eff, n, m, s, f = d.get("effile", 0.3), 24, 26, [], []
    for i in range(m + 1):
        v = math.sin(math.pi * (i / m - 0.5))                # plus serré vers les bouts
        bout = max(0.0, (abs(v) - 0.93) / 0.07)
        c = (1 - eff * abs(v)) * math.sqrt(max(0.02, 1 - bout * bout))
        us = [(1 - math.cos(math.pi * k / n)) / 2 for k in range(n + 1)]
        prof = [(u, naca(u) * 1.25) for u in us] + [(u, -naca(u) * 0.55) for u in us[-2:0:-1]]
        s += [(0.5 - u * c - 0.12 * eff * abs(v), v / 2, z * c * 1.2 + d.get("diedre", 0) * abs(v) * 0.1) for u, z in prof]
    k = len(s) // (m + 1)
    for i in range(m):
        f += [(i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j) for j in range(k)]
    f += [tuple(range(k)), tuple(m * k + j for j in range(k))]
    return _maillage(bpy, o["id"], s, f)


def _helice_fine(bpy, o, d):
    """Hélice ou ventilateur : « nombre » de pales vrillées dans le plan y-z, axe x, cône devant (+x)."""
    from mathutils import Matrix
    n, obs = max(2, int(d.get("nombre", 2))), []
    for q in range(n):
        s, f, m = [], [], 16
        for i in range(m + 1):
            r = 0.06 + 0.44 * i / m
            c = 0.075 * (0.55 + 1.2 * math.sin(math.pi * min(1, i / m * 0.9 + 0.1)) ** 0.8) * (0.35 if i == m else 1)
            t = math.radians(58 - 42 * i / m)
            for u, w in ((-0.5, 0), (-0.25, 0.12), (0.1, 0.14), (0.5, 0), (0.1, -0.05), (-0.25, -0.05)):
                s.append((u * c * math.sin(t) + w * c * math.cos(t), u * c * math.cos(t) - w * c * math.sin(t), r))
        for i in range(m):
            f += [(i * 6 + k, i * 6 + (k + 1) % 6, (i + 1) * 6 + (k + 1) % 6, (i + 1) * 6 + k) for k in range(6)]
        f += [tuple(range(6)), tuple(m * 6 + k for k in range(6))]
        p = _maillage(bpy, o["id"], s, f)
        p.data.transform(Matrix.Rotation(2 * math.pi * q / n, 4, "X"))
        obs.append(p)
    cone = _tourne(bpy, "c", [(0, 0.15)] + [(0.085 * math.sqrt(k / 8), 0.15 - 0.2 * k / 8) for k in range(1, 9)] + [(0, -0.05)], None, lambda x, y, z: (z, y, x), 48)
    return _joindre(bpy, obs + [_indice(cone, 1)])


def _roue_fine(bpy, o, d):
    """Roue complète : pneu à rainures, jante à rayons (« couleur2 »), axe y."""
    dx, dy, _dz = (o.get("dims") or [1, 0.3, 1])
    h, ray = max(0.08, dy / dx), max(3, int(d.get("rayons", 7)))
    t, v = d.get("trou", 0.62) / 2, (lambda x, y, z: (x, z, y))
    pneu = [(t, h * 0.42), (0.44, h / 2), (0.485, h * 0.44), (0.5, h * 0.3), (0.5, h * 0.17), (0.487, h * 0.15), (0.487, h * 0.1), (0.5, h * 0.08)]
    pneu = pneu + [(r, -z) for r, z in pneu[::-1]]
    obs = [_indice(_tourne(bpy, o["id"], pneu, None, v, 96, True, False), 0),
           _indice(_tourne(bpy, "j", [(t - 0.03, h * 0.4), (t + 0.005, h * 0.44), (t + 0.005, -h * 0.44), (t - 0.03, -h * 0.4)], None, v, 96, True, False), 1),
           _indice(_tourne(bpy, "m", _bord_rond(0.08, h * 0.8, 0.3), None, v, 40, False, False), 1)]
    for k in range(ray):
        a = 2 * math.pi * k / ray
        b = _bloc(bpy, t, 0.055, h * 0.22, (t * 0.5 * math.cos(a), t * 0.5 * math.sin(a), h * 0.2), a)
        from mathutils import Matrix
        b.data.transform(Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1))) @ b.matrix_basis)
        b.matrix_basis = Matrix()
        obs.append(_indice(b, 1))
    return _joindre(bpy, obs)


def _circuit(bpy, o, d):
    """Carte électronique : puces, condensateurs, pistes et pastilles dorées ; « nombre » de composants."""
    dx, dy, _dz = (o.get("dims") or [1, 0.6, 0.1])
    l, al = dy / dx, _hasard(d["graine"])
    obs, occ = [_pave(bpy, 1, l, 0.03, (0, 0, 0), 0.03)], []
    for k in range(int(d.get("nombre", 14))):
        for _e in range(12):
            w, h = al.uniform(0.05, 0.22 if k < 3 else 0.1), al.uniform(0.05, 0.2 if k < 3 else 0.08)
            w, h = min(w, 0.4 * 1), min(h, 0.4 * l)
            x, y = al.uniform(-0.46 + w / 2, 0.46 - w / 2), al.uniform(-0.46 * l + h / 2, 0.46 * l - h / 2)
            if all(abs(x - a) > (w + c) / 2 + 0.015 or abs(y - b) > (h + e) / 2 + 0.015 for a, b, c, e in occ):
                occ.append((x, y, w, h))
                if k % 4 == 3:
                    r = min(w, h) / 2
                    obs.append(_indice(_tourne(bpy, "c", _bord_rond(r, 0.08, 0.2), None, lambda a, b, z, x=x, y=y: (a + x, b + y, z + 0.055), 24, False, False), 2))
                else:
                    obs.append(_indice(_pave(bpy, w, h, 0.03, (x, y, 0.03)), 1))
                break
    for k in range(14):
        x, y = al.uniform(-0.45, 0.45), al.uniform(-0.45, 0.45) * l
        obs.append(_indice(_pave(bpy, al.uniform(0.05, 0.3), 0.006, 0.002, (x * 0.7, y, 0.0165)), 2))
    n = max(6, int(14 * l))
    obs += [_indice(_pave(bpy, 0.03, 0.55 * l / n, 0.003, (-0.475, (k - (n - 1) / 2) * 0.9 * l / n, 0.017)), 2) for k in range(n)]
    return _joindre(bpy, obs)


def _puce(bpy, o, d):
    """Puce électronique : boîtier et pattes sur deux ou quatre côtés."""
    dx, dy, _dz = (o.get("dims") or [1, 1, 0.1])
    l, n = dy / dx, max(3, int(d.get("nombre", 10)))
    obs = [_pave(bpy, 0.86, max(0.1, l - 0.14), 0.12, (0, 0, 0.03), 0.02), _indice(_tourne(bpy, "r", _bord_rond(0.03, 0.004, 0.1), None, lambda x, y, z: (x - 0.35, y + l / 2 - 0.15, z + 0.092), 20, False, False), 2)]
    for k in range(n):
        u = (k + 0.5) / n - 0.5
        for s in (-1, 1):
            obs += [_indice(_pave(bpy, 0.07, 0.5 * l / n, 0.02, (s * 0.465, u * (l - 0.16), 0)), 2), _indice(_pave(bpy, 0.5 / n, 0.07, 0.02, (u * 0.84, s * (l / 2 - 0.035), 0)), 2)]
    return _joindre(bpy, obs)


def _ecran(bpy, o, d):
    """Ecran ou dalle : cadre fin et surface allumée (« couleur2 »)."""
    dx, dy, _dz = (o.get("dims") or [0.5, 1, 0.05])
    m = max(dx, dy)
    L, l = dx / m, dy / m
    r = 0.12 * min(L, l) * (0.3 + d.get("arrondi", 0.6))
    e = 0.025
    cadre = _boucles(bpy, o["id"], [_carre_rond(L, l, r)], 0.03, 0.006)
    dalle = _indice(_boucles(bpy, "d", [_carre_rond(L - 2 * e, l - 2 * e, r * 0.8)], 0.032, 0.0), 1)
    return _joindre(bpy, [cadre, dalle])


def _objectif(bpy, o, d):
    """Objectif photo ou module de caméra : fût cranté, bague et lentille bombée ; regarde vers +z."""
    fut = _tourne(bpy, o["id"], [(0.36, 1), (0.47, 1), (0.48, 0.97), (0.48, 0.72), (0.44, 0.7), (0.44, 0.62), (0.5, 0.6), (0.5, 0.25), (0.45, 0.23), (0.45, 0), (0, 0), (0, 0.5), (0.36, 0.55)],
                  lambda a, r, z: 1 - (0.03 if r > 0.495 and (a * 40 / 6.28318) % 1 > 0.5 else 0), None, 320, True, False)
    bague = _indice(_tourne(bpy, "b", _bord_rond(0.455, 0.05, 0.3, 0.42), None, lambda x, y, z: (x, y, z + 0.66), 96, True), 1)
    lent = _indice(_tourne(bpy, "l", [(0.36 * math.sin(k / 12 * 1.25) / math.sin(1.25), 0.78 + 0.14 * math.cos(k / 12 * 1.25)) for k in range(13)], None, None, 72), 3)
    return _joindre(bpy, [fut, bague, lent])


def _semelle(bpy, o, d):
    """Semelle de chaussure, talon en -x, pointe en +x ; crantée dessous."""
    c = [(-0.5, 0), (-0.47, 0.1), (-0.36, 0.15), (-0.15, 0.125), (0.08, 0.15), (0.27, 0.19), (0.42, 0.14), (0.5, 0.02), (0.45, -0.1), (0.3, -0.16), (0.1, -0.13), (-0.12, -0.1),
         (-0.34, -0.14), (-0.47, -0.1)]
    pts = _souple_ligne(c, 8, True)
    obs = [_boucles(bpy, o["id"], [pts], 0.06, 0.014)]
    for k in range(int(d.get("nombre", 11))):
        x = -0.44 + 0.86 * k / max(1, int(d.get("nombre", 11)) - 1)
        ys = [y for a, y in pts if abs(a - x) < 0.03]
        if len(ys) > 1:
            obs.append(_indice(_pave(bpy, 0.035, 0.86 * (max(ys) - min(ys)), 0.03, (x, (max(ys) + min(ys)) / 2, -0.04)), 1))
    return _joindre(bpy, obs)


def _tissu(bpy, o, d):
    """Morceau de tissu ou de cuir, plis souples ; « bosses » pour les plis."""
    g, b, n, s, f = d["graine"], d.get("bosses", 0.5), 48, [], []
    for i in range(n + 1):
        for j in range(n + 1):
            x, y = i / n - 0.5, j / n - 0.5
            z = b * (0.09 * _bruit(2.2 * x + g, 2.6 * y, 0) + 0.035 * math.sin(9 * x + 4 * _bruit(1.5 * y + g, x, 2)) + 0.012 * _bruit(11 * x, 11 * y + g, 1))
            s.append((x + 0.02 * b * _bruit(5 * y, g, 0), y + 0.02 * b * _bruit(5 * x, g, 4), z))
    f = [(i * (n + 1) + j, i * (n + 1) + j + 1, (i + 1) * (n + 1) + j + 1, (i + 1) * (n + 1) + j) for i in range(n) for j in range(n)]
    ob = _maillage(bpy, o["id"], s, f)
    e = ob.modifiers.new("e", "SOLIDIFY")
    e.thickness = 0.012
    return ob


def _flacon(bpy, o, d):
    """Flacon ou bouteille, bouchon en « couleur2 » (« bouchon » 0 : sans)."""
    c = [(0, -0.5), (0.43, -0.5), (0.47, -0.47), (0.47, 0.12), (0.42, 0.22), (0.2, 0.3), (0.17, 0.33), (0.17, 0.42), (0, 0.42)]
    obs = [_tourne(bpy, o["id"], c, None, None, 96)]
    if d.get("bouchon", 1):
        obs.append(_indice(_tourne(bpy, "b", [(0, 0.5), (0.2, 0.5), (0.215, 0.485), (0.215, 0.33), (0, 0.33)],
                                   lambda a, r, z: 1 - (0.04 if r > 0.21 and (a * 30 / 6.28318) % 1 > 0.5 else 0), None, 180, False, False), 1))
    return _joindre(bpy, obs)


def _gelule(bpy, o, d):
    """Gélule à deux couleurs, debout sur z (couchée avec « rot »)."""
    p = max(1.2, d.get("proportion", 2.6))
    r, h = 0.5 / p, 0.5 - 0.5 / p
    bas = [(0, -0.5)] + [(r * math.sin(k / 10 * math.pi / 2), -h - r * math.cos(k / 10 * math.pi / 2)) for k in range(1, 11)] + [(r, 0.06), (0, 0.06)]
    haut = [(0, 0.5)] + [(r * 1.05 * math.sin(k / 10 * math.pi / 2), h + r * math.cos(k / 10 * math.pi / 2)) for k in range(1, 11)] + [(r * 1.05, 0.0), (r, 0.0)]
    return _joindre(bpy, [_tourne(bpy, o["id"], bas, None, None, 64), _indice(_tourne(bpy, "h", haut, None, None, 64), 1)])


def _bacon(bpy, o, d):
    """Tranche ondulée, longue sur x, rayée de gras (« couleur2 »)."""
    g, n, m, s = d["graine"], 90, 14, []
    for i in range(n + 1):
        for j in range(m + 1):
            x, v = i / n - 0.5, j / m - 0.5
            s.append((x, v * 0.24 * (1 + 0.12 * _bruit(4 * x, g, 0)) + 0.02 * _bruit(3 * x + g, 1, 0), 0.05 * math.sin(20 * x + 2 * _bruit(2 * x, g, 2)) * (1 + 0.5 * _bruit(3 * x, 3 * v + g, 4))))
    ob = _maillage(bpy, o["id"], s, [(i * (m + 1) + j, i * (m + 1) + j + 1, (i + 1) * (m + 1) + j + 1, (i + 1) * (m + 1) + j) for i in range(n) for j in range(m)])
    for p in ob.data.polygons:
        v = p.center.y / 0.12 + 0.35 * _bruit(5 * p.center.x, g, 7)
        p.material_index = 1 if (-1.2 < v < -0.72 or -0.15 < v < 0.18 or 0.8 < v < 1.4) else 0
    e = ob.modifiers.new("e", "SOLIDIFY")
    e.thickness = 0.014
    return ob


def _oeuf_plat(bpy, o, d):
    """Œuf au plat : blanc irrégulier, jaune bombé (« couleur2 »)."""
    g = d["graine"]
    bord = lambda a, r, z: 1 + (0.13 * _bruit(1.6 * math.cos(a) + g, 1.6 * math.sin(a), 0) + 0.04 * _bruit(5 * math.cos(a), 5 * math.sin(a) + g, 1)) * min(1, r / 0.4)      # noqa: E731
    blanc = _tourne(bpy, o["id"], [(0, 0.05), (0.2, 0.05), (0.33, 0.035), (0.44, 0.04), (0.49, 0.025), (0.5, 0.012), (0.48, 0), (0, 0)], bord, None, 120)
    jaune = _indice(_tourne(bpy, "j", [(0.17 * math.sin(k / 12 * 1.5), 0.045 + 0.1 * math.cos(k / 12 * 1.5) ** 0.8) for k in range(13)], None, lambda x, y, z: (x + 0.03, y - 0.02, z), 64), 1)
    return _joindre(bpy, [blanc, jaune])


def _champignon(bpy, o, d):
    """Lamelle de champignon : chapeau et pied vus de profil, à plat (x-y)."""
    c = [(-0.09, -0.5), (0.09, -0.5), (0.1, -0.2), (0.14, -0.02), (0.46, -0.04), (0.5, 0.1), (0.36, 0.38), (0, 0.5), (-0.36, 0.38), (-0.5, 0.1), (-0.46, -0.04), (-0.14, -0.02), (-0.1, -0.2)]
    obs = [_boucles(bpy, o["id"], [_souple_ligne(c, 7, True)], 0.07, 0.015)]
    l = [(-0.36, 0.04), (0, 0.13), (0.36, 0.04), (0.14, 0.01), (0, 0.04), (-0.14, 0.01)]
    obs.append(_indice(_boucles(bpy, "l", [_souple_ligne(l, 7, True)], 0.074, 0.0), 1))
    return _joindre(bpy, obs)


def _gouttes(bpy, o, d):
    """Gouttes, bulles ou éclaboussures : « nombre » de petites boules étirées, au hasard dans la boîte."""
    al, obs = _hasard(d["graine"]), []
    for _k in range(max(2, int(d.get("nombre", 14)))):
        r = al.uniform(0.02, 0.07)
        obs.append(_boule(bpy, (al.uniform(-0.45, 0.45), al.uniform(-0.45, 0.45), al.uniform(-0.45, 0.45)), r, al.uniform(0.9, 1.7), 16))
    return _joindre(bpy, obs)


AJUSTEES = {"profil": _profil, "contour": _contour, "tube": _chemin, "coque": _coque, "ressort": _ressort, "roulement": _roulement, "boulon": _boulon, "ecrou": _ecrou,
            "piston": _piston, "bielle": _bielle, "cylindre_moteur": _cylindre_moteur, "chaine": _chaine, "courroie": _courroie, "aile_profilee": _aile_fine,
            "helice_pales": _helice_fine, "roue_pneu": _roue_fine, "circuit": _circuit, "puce": _puce, "ecran": _ecran, "objectif": _objectif, "semelle": _semelle,
            "tissu": _tissu, "flacon": _flacon, "gelule": _gelule, "bacon": _bacon, "oeuf_plat": _oeuf_plat, "champignon": _champignon, "gouttes": _gouttes}
FORMES_FINES.update(AJUSTEES)


def _ajuster(ob, dims):
    """La pièce centrée, exactement à ses dimensions."""
    from mathutils import Matrix, Vector
    v = [p.co for p in ob.data.vertices]
    mn, mx = (Vector([f(p[k] for p in v) for k in range(3)]) for f in (min, max))
    k = [d / (b - a) if b - a > 1e-6 else 1.0 for d, a, b in zip(dims, mn, mx)]
    ob.data.transform(Matrix.Diagonal(k + [1]) @ Matrix.Translation(-(mn + mx) / 2))
    for mod in ob.modifiers:
        if mod.type == "SOLIDIFY":
            mod.thickness *= max(k[0], k[1])
    return ob


def couper(bpy, scene, objets):
    """1.4.251 : la vue en coupe : tout ce qui est devant le milieu de l'objet monté est retiré, l'intérieur de chaque pièce est refermé."""
    import bmesh
    from mathutils import Vector
    sc = bpy.context.scene
    sc.frame_set(1)
    bpy.context.view_layer.update()
    racine = objets.get(scene.get("principal") or "")
    if racine is None:
        return
    inv = racine.matrix_world.inverted()
    dg = bpy.context.evaluated_depsgraph_get()
    vus = [x for x in racine.children_recursive if x.type == "MESH"]
    coupes = []
    for x in vus:
        m = inv @ x.matrix_world
        coupes.append((x, m, bpy.data.meshes.new_from_object(x.evaluated_get(dg))))
    for x, m, me in coupes:
        x.modifiers.clear()
        bm = bmesh.new()
        bm.from_mesh(me)
        im = m.inverted()
        co, no = im @ Vector((0, -0.002, 0)), (m.to_3x3().transposed() @ Vector((0, -1, 0))).normalized()
        r = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no, clear_outer=True, dist=1e-5)
        bords = [e for e in r["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
        if bords:
            try:
                neufs = bmesh.ops.triangle_fill(bm, edges=bords, use_beauty=True, use_dissolve=False).get("geom") or []
                for f in neufs:
                    if isinstance(f, bmesh.types.BMFace):
                        f.smooth = False
                        f.material_index = min(1, max(0, len(x.data.materials) - 1))      # l'intérieur : « couleur2 » (la mie du pain)
            except Exception as e:      # noqa: BLE001 : une pièce ouverte reste ouverte
                print(f"PHILCUT_COUPE {x.name} {e}", flush=True)
        bm.to_mesh(me)
        bm.free()
        x.data = me


def plaquer(bpy, scene, objets, cam):
    """1.4.251 (Philippe, 02/01/2027 : « j'ai un éclaté de LA PHOTO ») : chaque pièce reçoit son morceau de la photo, sur ce que la caméra voit d'elle quand
    l'objet est monté ; ailleurs, sa matière."""
    from bpy_extras.object_utils import world_to_camera_view
    a_faire = [o for o in scene["objets"] if o.get("plaque") and os.path.isfile(o["plaque"]) and o["id"] in objets and objets[o["id"]].type == "MESH"]
    if not a_faire:
        return 0
    sc = bpy.context.scene
    sc.frame_set(1)
    bpy.context.view_layer.update()
    dg, oeil, n = bpy.context.evaluated_depsgraph_get(), cam.matrix_world.translation.copy(), 0
    for o in a_faire:
        x = objets[o["id"]]
        me, mw = x.data, x.matrix_world
        rot, tol = mw.to_3x3(), 0.03 * max(1e-3, max(x.dimensions))
        vu, ecran = [], []
        for v in me.vertices:
            p = mw @ v.co
            d = oeil - p
            face = (rot @ v.normal).normalized().dot(d.normalized())
            q = 0.0
            if face > 0.05:
                ok, lieu, *_r = sc.ray_cast(dg, oeil, -d.normalized(), distance=d.length + tol)
                q = min(1.0, (face - 0.05) / 0.3) if not ok or (lieu - p).length < tol * 2.5 else 0.0
            vu.append(q)
            ecran.append(world_to_camera_view(sc, cam, p))
        bons = [e for e, q in zip(ecran, vu) if q > 0.2]
        if len(bons) < 8:
            continue
        x0, x1, y0, y1 = min(e.x for e in bons), max(e.x for e in bons), min(e.y for e in bons), max(e.y for e in bons)
        uv = me.uv_layers.new(name="photo")
        for b in me.loops:
            e = ecran[b.vertex_index]
            uv.data[b.index].uv = ((e.x - x0) / max(1e-6, x1 - x0), (e.y - y0) / max(1e-6, y1 - y0))
        at = me.attributes.new("vu", "FLOAT", "POINT")
        at.data.foreach_set("value", vu)
        img = bpy.data.images.load(o["plaque"], check_existing=True)
        for k, m0 in enumerate(list(me.materials)):
            if m0 is None:
                continue
            m = m0.copy()
            me.materials[k] = m
            a = m.node_tree
            bs = a.nodes.get("Principled BSDF")
            if bs is None:
                continue
            t, u, w = a.nodes.new("ShaderNodeTexImage"), a.nodes.new("ShaderNodeUVMap"), a.nodes.new("ShaderNodeAttribute")
            mu, mi = a.nodes.new("ShaderNodeMath"), a.nodes.new("ShaderNodeMix")
            t.image, t.extension, u.uv_map, w.attribute_name, mu.operation, mi.data_type = img, "CLIP", "photo", "vu", "MULTIPLY", "RGBA"
            a.links.new(u.outputs[0], t.inputs[0])
            a.links.new(t.outputs["Alpha"], mu.inputs[0])
            a.links.new(w.outputs["Fac"], mu.inputs[1])
            base = bs.inputs["Base Color"]
            A, B = [s for s in mi.inputs if s.type == "RGBA"][:2]
            if base.links:
                a.links.new(base.links[0].from_socket, A)
            else:
                A.default_value = base.default_value
            a.links.new(t.outputs["Color"], B)
            a.links.new(mu.outputs[0], mi.inputs[0])
            a.links.new([s for s in mi.outputs if s.type == "RGBA"][0], base)
        n += 1
    return n


# matière : métal, rugosité, grain (force, finesse), lumière dans la matière, transparence, vernis
MATIERES = {"mat": (0, 0.7, 0.05, 60, 0, 0, 0), "metal": (1, 0.18, 0, 60, 0, 0, 0), "metal_brosse": (1, 0.34, 0.1, 160, 0, 0, 0), "plastique": (0, 0.3, 0, 60, 0, 0, 0.3),
            "verre": (0, 0.02, 0, 60, 0, 1, 0), "peinture": (0, 0.22, 0, 60, 0, 0, 1), "caoutchouc": (0, 0.85, 0.1, 90, 0, 0, 0), "bois": (0, 0.5, 0.2, 30, 0, 0, 0.2),
            "cuir": (0, 0.5, 0.35, 110, 0, 0, 0.1), "pain": (0, 0.42, 0.12, 45, 0.12, 0, 0.25), "mie": (0, 0.9, 0.7, 70, 0.1, 0, 0), "viande": (0, 0.42, 0.9, 38, 0.08, 0, 0.35),
            "vegetal": (0, 0.35, 0.3, 30, 0.25, 0, 0.25), "fromage": (0, 0.38, 0.05, 20, 0.3, 0, 0.1), "sauce": (0, 0.12, 0, 20, 0.2, 0, 0.6), "rubis": (0, 0.05, 0, 20, 0.3, 0.5, 1),
            "tissu": (0, 0.9, 0.5, 220, 0, 0, 0), "carbone": (0, 0.28, 0.25, 130, 0, 0, 0.9), "ceramique": (0, 0.12, 0, 20, 0.05, 0, 0.5), "liquide": (0, 0.03, 0, 20, 0, 0.85, 0),
            "lumineux": (0, 0.3, 0, 20, 0, 0, 0)}


def _lineaire(c):
    return tuple((x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in _couleur(c)[:3]) + (1.0,)


def _matiere(bpy, couleur, nom):
    """Une vraie matière (Cycles) : métal, pain, viande, salade… ; la même pour toutes les pièces de même couleur."""
    cle = f"b_{nom}_{couleur}"
    if cle in bpy.data.materials:
        return bpy.data.materials[cle]
    met, rug, force, fin, sss, trans, vernis = MATIERES.get(nom, MATIERES["mat"])
    m = _materiau(bpy, cle, couleur)
    m.use_nodes = True
    a = m.node_tree
    n = a.nodes["Principled BSDF"]
    base = _lineaire(couleur)

    def met_(k, v):
        if k in n.inputs:
            n.inputs[k].default_value = v
    met_("Base Color", base)
    met_("Metallic", met)
    met_("Roughness", rug)
    met_("Subsurface Weight", sss)
    met_("Subsurface Scale", 0.05)
    met_("Transmission Weight", trans)
    met_("Coat Weight", vernis)
    met_("Coat Roughness", 0.15)
    if nom == "lumineux":
        met_("Emission Color", base)
        met_("Emission Strength", 1.6)
    if nom in ("verre", "liquide"):                       # le brouillon (Workbench) laisse voir au travers
        m.diffuse_color = _couleur(couleur, 0.3)
    if force and not trans:
        co = a.nodes.new("ShaderNodeTexCoord")
        t = a.nodes.new("ShaderNodeTexNoise")
        t.inputs["Scale"].default_value = fin
        t.inputs["Detail"].default_value = 6
        a.links.new(co.outputs["Object"], t.inputs["Vector"])
        b = a.nodes.new("ShaderNodeBump")
        b.inputs["Strength"].default_value = min(1.0, force)
        b.inputs["Distance"].default_value = 0.02
        a.links.new(t.outputs[0], b.inputs["Height"])
        a.links.new(b.outputs[0], n.inputs["Normal"])
        if not met:                                          # la couleur varie un peu, comme dans la vraie vie
            t2 = a.nodes.new("ShaderNodeTexNoise")
            t2.inputs["Scale"].default_value = 5
            t2.inputs["Detail"].default_value = 8
            a.links.new(co.outputs["Object"], t2.inputs["Vector"])
            r = a.nodes.new("ShaderNodeValToRGB")
            k = 0.35 + 0.4 * min(1, force)
            r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = 0.3, 0.68
            r.color_ramp.elements[0].color = tuple(x * (1 - k) for x in base[:3]) + (1,)
            r.color_ramp.elements[1].color = tuple(min(1, x * (1 + 0.45 * k)) for x in base[:3]) + (1,)
            a.links.new(t2.outputs[0], r.inputs["Fac"])
            a.links.new(r.outputs[0], n.inputs["Base Color"])
    return m


def _fine(bpy, o):
    """Une pièce fine : la forme, mise à ses dimensions, ses matières, et ses petits détails (grains, repères, vis, rubis) accrochés à elle."""
    from mathutils import Euler, Matrix, Vector
    d = dict(o.get("detail") or {})
    dims = [max(0.001, float(x)) for x in (o.get("dims") or [1, 1, 1])]
    d["graine"] = sum(ord(c) * (k + 3) for k, c in enumerate(o["id"])) % 97
    d["couleur2"] = o.get("couleur2")
    if o["forme"] != "vis":
        d["proportion"] = max(0.01, min(2.0, dims[2] / max(dims[0], dims[1])))
    r = FORMES_FINES[o["forme"]](bpy, o, d)
    ob, petits = r if isinstance(r, tuple) else (r, [])
    if o["forme"] in AJUSTEES:
        _ajuster(ob, dims)
        ob.name = o["id"]
        c, c2, ma = o.get("couleur"), o.get("couleur2"), o.get("matiere")
        for m in (_matiere(bpy, c, ma), _matiere(bpy, c2 or c, "lumineux" if o["forme"] == "ecran" else ma if o["forme"] not in ("roue_pneu", "flacon") else
                                                 "metal_brosse" if o["forme"] == "roue_pneu" else "plastique"),
                  _matiere(bpy, "#c9a24a" if o["forme"] in ("circuit", "puce") else "#c4c8ce", "metal"), _matiere(bpy, "#0b1020", "peinture")):
            ob.data.materials.append(m)
        return ob
    k = [1, 1, 1] if ob.get("deja") else ([dims[0], dims[1], dims[2] / 2] if o["forme"] == "vis" else [dims[0], dims[1], max(dims[0], dims[1])])
    if o["forme"] == "aiguille":
        k = [dims[0], dims[1] / 0.09, max(dims[0], dims[1])]
    M = Matrix.Diagonal(k + [1])
    ob.data.transform(M)
    for mod in ob.modifiers:
        if mod.type == "SOLIDIFY":
            mod.thickness *= max(dims[:2])
        if mod.type == "BEVEL" and not ob.get("deja"):
            mod.width *= max(dims[:2])
    ob.name = o["id"]
    mat, mat2 = _matiere(bpy, o.get("couleur"), o.get("matiere")), _matiere(bpy, o.get("couleur2") or o.get("couleur"), "mie" if o.get("matiere") == "pain"
                                                                            else o.get("matiere"))
    if len(ob.data.materials):
        ob.data.materials[0], ob.data.materials[1] = mat, mat2
    else:
        ob.data.materials.append(mat)
    obs, cote = [], max(dims[:2])
    for p in petits:
        if isinstance(p[0], str):
            genre, t, (pos, a, grand) = p
            pos = M @ Vector(pos)
            if genre == "repere":
                x = _bloc(bpy, t * cote * (1.25 if grand else 0.8), cote * (0.022 if grand else 0.009), cote * 0.012, pos + Vector((0, 0, cote * 0.004)), a)
                x.data.materials.append(_matiere(bpy, o.get("couleur2") or "#e8e2d4", "metal"))
            else:
                x = _tourne(bpy, "x", _bord_rond(t * cote, t * cote * 0.7, 0.4, t * cote * 0.3 if genre == "rubis" else 0), None, None, 32, genre == "rubis", False)
                x.location = pos
                x.data.materials.append(_matiere(bpy, "#b3123a", "rubis") if genre == "rubis" else _matiere(bpy, "#3a5fa8", "metal"))
        else:
            pos, rot = p
            x = _tourne(bpy, "g", [(0.0, 1)] + [(math.sin(q) * (1 - 0.35 * math.cos(q)), math.cos(q)) for q in (0.5, 1.0, 1.6, 2.2, 2.7)] + [(0.0, -1)], None, None, 10)
            q = cote * 0.0125
            n = Vector((pos[0] / 0.5, pos[1] / 0.5, 0.9 + pos[2])).normalized()
            x.matrix_basis = Matrix.Translation(M @ Vector(pos)) @ n.to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Rotation(rot[2], 4, "Z") \
                @ Euler((math.pi / 2, 0, 0)).to_matrix().to_4x4() @ Matrix.Diagonal((q * 0.75, q * 0.5, q * 1.25, 1))
            x.data.materials.append(_matiere(bpy, "#f0dcae", "pain"))
        obs.append(x)
    for x in obs:
        x.parent = ob
    return ob


def _beau(bpy, scene):
    """Le rendu d'un éclaté : Cycles sur la carte graphique s'il y en a une, lumière de studio, bruit nettoyé."""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    c = sc.cycles
    c.device = "CPU"
    try:
        pr = bpy.context.preferences.addons["cycles"].preferences
        for genre in ("OPTIX", "CUDA", "HIP", "ONEAPI"):
            try:
                pr.compute_device_type = genre
                pr.get_devices()
            except Exception:       # noqa: BLE001
                continue
            if any(x.type == genre for x in pr.devices):
                for x in pr.devices:
                    x.use = x.type == genre
                c.device = "GPU"
                break
    except Exception as e:      # noqa: BLE001
        print(f"PHILCUT_CARTE {e}", flush=True)
    print(f"PHILCUT_CYCLES {c.device}", flush=True)
    c.samples = int(scene.get("finesse", 24))
    c.max_bounces, c.transparent_max_bounces, c.caustics_reflective, c.caustics_refractive = 6, 6, False, False
    try:
        c.use_denoising = True
        c.denoiser = "OPENIMAGEDENOISE"
    except Exception as e:      # noqa: BLE001
        print(f"PHILCUT_BRUIT {e}", flush=True)
    sc.render.use_persistent_data = True
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "Standard" if any(o.get("plaque") for o in scene["objets"]) else "AgX" if "AgX" in {x.identifier for x in sc.view_settings.bl_rna.properties["view_transform"].enum_items} else "Standard"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:       # noqa: BLE001
        pass
    # loin et larges : la même lumière en haut et en bas d'une longue file de pièces
    for nom, pos, taille, force in (("_cle", (-11, -14, 13), 7, 3600), ("_remplit", (12, -15, 2), 12, 2200), ("_contre", (8, 13, 9), 7, 2400),
                                    ("_bas", (-5, -13, -9), 10, 1100)):
        la = bpy.data.lights.new(nom, "AREA")
        la.energy, la.size = force, taille
        ob = bpy.data.objects.new(nom, la)
        from mathutils import Vector
        ob.location = pos
        ob.rotation_euler = (-Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(ob)
    s = bpy.data.objects.get("_soleil")
    if s:
        bpy.data.objects.remove(s, do_unlink=True)
    # le fond demandé est vu par la caméra ; les métaux reflètent un studio gris en dégradé
    mo = sc.world
    mo.use_nodes = True
    a = mo.node_tree
    a.nodes.clear()
    so, mel, ray = a.nodes.new("ShaderNodeOutputWorld"), a.nodes.new("ShaderNodeMixShader"), a.nodes.new("ShaderNodeLightPath")
    f1, f2 = a.nodes.new("ShaderNodeBackground"), a.nodes.new("ShaderNodeBackground")
    co, gr, ra, se = (a.nodes.new("ShaderNode" + x) for x in ("TexCoord", "TexGradient", "ValToRGB", "SeparateXYZ"))
    f1.inputs[0].default_value = _lineaire(scene.get("fond"))
    a.nodes.remove(gr)
    ra.color_ramp.elements[0].color, ra.color_ramp.elements[1].color = (0.05, 0.05, 0.06, 1), (1.3, 1.32, 1.36, 1)
    ra.color_ramp.elements[0].position, ra.color_ramp.elements[1].position = 0.25, 0.8
    a.links.new(co.outputs["Generated"], se.inputs[0])
    a.links.new(se.outputs["Z"], ra.inputs[0])
    a.links.new(ra.outputs[0], f2.inputs[0])
    a.links.new(ray.outputs["Is Camera Ray"], mel.inputs[0])
    a.links.new(f2.outputs[0], mel.inputs[1])
    a.links.new(f1.outputs[0], mel.inputs[2])
    a.links.new(mel.outputs[0], so.inputs[0])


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
    if f in FORMES_FINES:
        return _fine(bpy, o)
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
    ob.data.materials.append(_matiere(bpy, o.get("couleur"), o["matiere"]) if o.get("matiere") else _materiau(bpy, "m_" + o["id"], o.get("couleur")))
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
    if scene.get("coupe"):
        couper(bpy, scene, objets)
    if scene.get("beau"):
        try:
            print(f"PHILCUT_PHOTO {plaquer(bpy, scene, objets, cam)}", flush=True)
        except Exception as e:      # noqa: BLE001 : sans la photo, les matières restent
            print(f"PHILCUT_PHOTO_RATEE {e}", flush=True)
    _moteur(bpy, moteur, bool(habilles) or any(o.get("textures") for o in scene["objets"]))   # 1.4.121 : GLB texturé
    if scene.get("beau"):                             # 1.4.250 : éclaté en vraies matières
        _beau(bpy, scene)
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
    for k in scene.get("seulement") or range(1, n + 1):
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
