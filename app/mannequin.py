"""Mannequin du brouillon 3D (1.4.89) : une personne en formes simples (tête, torse, bras, avant-bras, cuisses, jambes, pieds),
articulée, qui fait des gestes nommés. La fiche du personnage de la bibliothèque part avec le brouillon comme image de référence :
le modèle vidéo (Kling, Grok) « habille » le mannequin avec son visage et sa tenue.

Demande de Philippe (10/12, 15 h 39) : « les objets de la bibliothèque doivent passer dans la scène 3D, comme dans ma démo où
la personne envoyée a habillé le Blender : une animation rapide pour la directrice, la secrétaire, le pilote en présentation ».

L'IA écrit seulement {"forme": "mannequin", "taille": 1.75, "gestes": [{"t": 0, "geste": "presente"}, …], "cles": […]} ;
PhilCut déplie ici le mannequin en pièces et en images clefs (rien n'est écrit par l'IA au-delà de ces mots connus).
Repères : le mannequin regarde vers -y (vers la caméra par défaut), z vers le haut, les pieds en z = 0.
"""
GESTES = {
    "debout": "standing still, arms relaxed",
    "presente": "presenting: one arm opens to the side, palm up (a host introducing something)",
    "montre": "pointing at something with the right arm",
    "salut": "waving hello with the right hand",
    "salut_militaire": "a crisp salute, right hand to the forehead (pilots, crew)",
    "bras_leves": "both arms raised, victory",
    "leve_bras": "raising one arm straight up, the other stays down",
    "etire_jambe": "stretching one leg straight out in front, the other foot on the floor",
    "assis_jambe": "sitting, one leg stretched straight out in front",
    "enfile_gant": "both hands in front of the chest, one hand pulling a glove onto the other",
    "bras_croises": "arms crossed",
    "mains_hanches": "hands on hips",
    "applaudit": "clapping",
    "parle": "talking, small hand gestures",
    "incline": "a small bow",
    "marche": "walking (move the mannequin with its keys at the same time)",
    "assis": "sitting (on a chair, give one as a cube)",
    # 1.4.199 (Philippe, 25/12 : « nous devons donc améliorer le pantin »)
    "court": "running (move the mannequin with its keys at the same time)",
    "monte": "climbing steps (move the mannequin with its keys, z included)",
    "tend_main": "holding out the right hand to shake hands or to help",
    "prend": "reaching forward and taking something with both hands",
    "telephone": "on the phone, right hand at the ear",
    "regarde_gauche": "turning the head to the left",
    "regarde_droite": "turning the head to the right",
}
CYCLIQUES = {"salut": 0.28, "applaudit": 0.18, "parle": 0.45, "marche": 0.32, "court": 0.2, "monte": 0.42}      # demi-période (s)
TRANSITION = 0.35
MAX_MANNEQUINS = 4
PIVOTS = ("torse", "tete", "ep_g", "cou_g", "ep_d", "cou_d", "han_g", "gen_g", "han_d", "gen_d")


def _pose(geste, phase=0):
    """Rotations (degrés, autour de x, y, z) de chaque articulation pour ce geste ; phase 0/1 pour les gestes répétés.
    Bras le long du corps à 0 ; x négatif = vers l'avant ; y : écarté sur le côté (signe selon le côté)."""
    p = {k: [0.0, 0.0, 0.0] for k in PIVOTS}
    p["ep_g"], p["ep_d"] = [0, -8, 0], [0, 8, 0]
    if geste == "presente":
        p["ep_d"], p["cou_d"] = [-35, 55, 0], [-35, 0, 0]
        p["tete"] = [0, 0, -12]
    elif geste == "montre":
        p["ep_d"], p["cou_d"] = [-85, 25, 0], [-5, 0, 0]
        p["tete"] = [0, 0, -18]
    elif geste == "salut":
        p["ep_d"], p["cou_d"] = [0, 95, 0], [0, 70 + (30 if phase else 0), 0]
    elif geste == "salut_militaire":
        p["ep_d"], p["cou_d"] = [-20, 80, 0], [0, 140, 0]
    elif geste == "bras_leves":
        p["ep_g"], p["ep_d"] = [0, -160, 0], [0, 160, 0]
        p["cou_g"], p["cou_d"] = [0, -10, 0], [0, 10, 0]
    elif geste == "leve_bras":                             # 1.4.230 (Philippe, 29/12 : « lever bras, étirer jambe, mettre un gant »)
        p["ep_d"], p["cou_d"] = [0, 165, 0], [0, 5, 0]
        p["tete"] = [-8, 0, 0]
    elif geste == "etire_jambe":
        p["han_d"], p["gen_d"] = [-60, 0, 0], [0, 0, 0]
        p["ep_g"], p["ep_d"] = [-10, -35, 0], [-10, 35, 0]
    elif geste == "enfile_gant":
        p["ep_g"], p["ep_d"] = [-40, 8, 0], [-35, 0, 0]
        p["cou_g"], p["cou_d"] = [-85, 0, -35], [-75, 0, 45]
        p["tete"] = [22, 0, 0]
    elif geste == "bras_croises":
        p["ep_g"], p["ep_d"] = [-35, 15, 0], [-35, -15, 0]
        p["cou_g"], p["cou_d"] = [-95, 0, -55], [-95, 0, 55]
    elif geste == "mains_hanches":
        p["ep_g"], p["ep_d"] = [10, -40, 0], [10, 40, 0]
        p["cou_g"], p["cou_d"] = [0, 75, 0], [0, -75, 0]
    elif geste == "applaudit":
        ouvre = 0 if phase else 18
        p["ep_g"], p["ep_d"] = [-45, -ouvre, 0], [-45, ouvre, 0]
        p["cou_g"], p["cou_d"] = [-60, 0, -40], [-60, 0, 40]
    elif geste == "parle":
        p["ep_d"], p["cou_d"] = [-25, 20, 0], [-50 - (20 if phase else 0), 0, 0]
        p["ep_g"], p["cou_g"] = [-15, -15, 0], [-40 + (-15 if not phase else 0), 0, 0]
        p["tete"] = [0, 0, 6 if phase else -6]
    elif geste == "incline":
        p["torse"], p["tete"] = [30, 0, 0], [10, 0, 0]
    elif geste == "marche":
        s = 1 if phase else -1
        p["han_g"], p["han_d"] = [-25 * s, 0, 0], [25 * s, 0, 0]
        p["gen_g"], p["gen_d"] = [30 if s < 0 else 5, 0, 0], [30 if s > 0 else 5, 0, 0]
        p["ep_g"], p["ep_d"] = [25 * s, -8, 0], [-25 * s, 8, 0]
        p["cou_g"], p["cou_d"] = [-20, 0, 0], [-20, 0, 0]
    elif geste == "court":
        s = 1 if phase else -1
        p["torse"] = [12, 0, 0]
        p["han_g"], p["han_d"] = [-45 * s, 0, 0], [45 * s, 0, 0]
        p["gen_g"], p["gen_d"] = [70 if s < 0 else 20, 0, 0], [70 if s > 0 else 20, 0, 0]
        p["ep_g"], p["ep_d"] = [40 * s, -8, 0], [-40 * s, 8, 0]
        p["cou_g"], p["cou_d"] = [-85, 0, 0], [-85, 0, 0]
    elif geste == "monte":
        s = 1 if phase else -1
        p["torse"] = [8, 0, 0]
        p["han_g"], p["han_d"] = [-60 if s > 0 else 5, 0, 0], [-60 if s < 0 else 5, 0, 0]
        p["gen_g"], p["gen_d"] = [70 if s > 0 else 5, 0, 0], [70 if s < 0 else 5, 0, 0]
        p["ep_g"], p["ep_d"] = [15 * s, -8, 0], [-15 * s, 8, 0]
        p["cou_g"], p["cou_d"] = [-25, 0, 0], [-25, 0, 0]
    elif geste == "tend_main":
        p["ep_d"], p["cou_d"] = [-55, 5, 0], [-30, 0, 0]
    elif geste == "prend":
        p["torse"] = [12, 0, 0]
        p["ep_g"], p["ep_d"] = [-60, 5, 0], [-60, -5, 0]
        p["cou_g"], p["cou_d"] = [-20, 0, 0], [-20, 0, 0]
        p["tete"] = [12, 0, 0]
    elif geste == "telephone":
        p["ep_d"], p["cou_d"] = [-45, 25, 0], [-135, 0, 0]
        p["tete"] = [0, 6, 0]
    elif geste in ("regarde_gauche", "regarde_droite"):
        p["tete"] = [0, 0, 55 if geste == "regarde_gauche" else -55]
    elif geste in ("assis", "assis_jambe"):
        p["han_g"], p["han_d"] = [-90, 0, 0], [-90, 0, 0]
        p["gen_g"], p["gen_d"] = [90, 0, 0], [90 if geste == "assis" else 8, 0, 0]
        p["ep_g"], p["ep_d"] = [-30, -5, 0], [-30, 5, 0]
        p["cou_g"], p["cou_d"] = [-40, 0, 0], [-40, 0, 0]
    return p


def _bassin_z(geste, s):
    return 0.95 * s - (0.45 * s if geste in ("assis", "assis_jambe") else 0.0)


def gestes_valides(gestes, duree):
    """[(t, geste)] triés, connus seulement, bornés ; « debout » à 0 s s'il n'y a rien."""
    out = []
    for g in gestes or []:
        if not isinstance(g, dict) or g.get("geste") not in GESTES:
            continue
        try:
            t = max(0.0, min(float(duree), float(g.get("t") or 0)))
        except (TypeError, ValueError):
            continue
        out.append((round(t, 3), g["geste"]))
    out.sort()
    if not out or out[0][0] > 0:
        out.insert(0, (0.0, out[0][1] if out and out[0][0] <= TRANSITION else "debout"))
    return out[:30]


def chronologie(gestes, duree):
    """[(t, pose, geste)] : les poses à tenir, avec les allers-retours des gestes répétés (salut, marche…)."""
    cles = []
    for i, (t0, geste) in enumerate(gestes):
        t1 = gestes[i + 1][0] if i + 1 < len(gestes) else float(duree)
        debut = t0 if i == 0 else min(t1, t0 + TRANSITION)
        if geste in CYCLIQUES:
            pas, k, t = CYCLIQUES[geste], 0, debut
            while t <= t1 + 1e-6:
                cles.append((round(t, 3), _pose(geste, k % 2), geste))
                k += 1
                t += pas
        else:
            cles.append((round(debut, 3), _pose(geste), geste))
            if t1 - debut > 0.05:
                cles.append((round(t1, 3), _pose(geste), geste))       # tenu jusqu'au geste suivant
    vus, out = set(), []
    for c in cles:
        if c[0] not in vus:
            vus.add(c[0])
            out.append(c)
    return out[:240]


PAS_TETE, VITESSE_TETE = 0.125, 200.0          # s ; degrés par seconde : une tête tourne vite, sans sauter


def cles_tete(chrono, regards, duree):
    """1.4.235 (Philippe, 30/12) : [(t, rot)] de la tête. regards : [{"t", "rot"}] là où l'on a choisi ce qu'elle regarde ; ailleurs, la pose
    du geste, comme avant. chrono : [(t, rot)] de la tête d'après les gestes."""
    choisi = {round(r["t"] / PAS_TETE): r["rot"] for r in regards}

    def base(t):
        avant = next((c for c in reversed(chrono) if c[0] <= t), chrono[0] if chrono else (0, [0, 0, 0]))
        apres = next((c for c in chrono if c[0] > t), avant)
        k = (t - avant[0]) / (apres[0] - avant[0]) if apres[0] > avant[0] else 0.0
        return [a + (b - a) * k for a, b in zip(avant[1], apres[1])]
    out, ici, maxi = [], None, VITESSE_TETE * PAS_TETE
    for n in range(int(round(float(duree) / PAS_TETE)) + 1):
        t = min(float(duree), n * PAS_TETE)
        vise = choisi.get(n) or base(t)
        ici = list(vise) if ici is None else [a + max(-maxi, min(maxi, b - a)) for a, b in zip(ici, vise)]
        out.append((round(t, 3), [round(a, 1) for a in ici]))
    return out


def deplier(o, duree):
    """Le mannequin (objet validé : id, taille, couleur, gestes, cles) en pièces : liste d'objets du brouillon. La racine
    (forme « pivot ») garde l'id et les clefs de l'objet : le principal et les positions à l'écran restent les siens."""
    s = float(o.get("taille") or 1.75) / 1.75
    r = o["id"][:15]
    peau, haut = "#e2c3a4", o.get("couleur") or "#5b7db1"
    bas, chaussure = o.get("couleur_bas") or "#3c4452", "#222428"
    gestes = gestes_valides(o.get("gestes"), duree)
    chrono = chronologie(gestes, duree)

    def piece(nom, forme, dims, parent, pos, couleur="#9a9a9a"):
        return {"id": f"{r}_{nom}", "forme": forme, "dims": [round(d * s, 4) for d in dims], "couleur": couleur,
                "parent": f"{r}_{parent}" if parent else o["id"], "cles": [{"t": 0.0, "pos": [round(v * s, 4) for v in pos]}],
                "partie_de": o["id"]}

    racine = {k: v for k, v in o.items() if k not in ("gestes", "taille", "couleur_bas", "regards")}
    racine.update(forme="pivot", dims=[1, 1, 1], mannequin={"taille": round(s * 1.75, 3), "gestes": [{"t": t, "geste": g}
                                                                                                   for t, g in gestes]})
    out = [racine,
           piece("bassin", "cube", [0.34, 0.2, 0.18], None, [0, 0, 0.95], bas),
           piece("torse", "pivot", [1, 1, 1], "bassin", [0, 0, 0.08]),
           piece("buste", "cylindre", [0.4, 0.24, 0.56], "torse", [0, 0, 0.3], haut),
           piece("tete", "pivot", [1, 1, 1], "torse", [0, 0, 0.6]),
           piece("crane", "sphere", [0.22, 0.25, 0.28], "tete", [0, 0, 0.14], peau),
           piece("nez", "cone", [0.05, 0.05, 0.06], "tete", [0, -0.13, 0.14], peau)]
    out[-1]["cles"][0]["rot"] = [90, 0, 0]                  # le nez montre où regarde la tête
    for c, x in (("g", 1), ("d", -1)):
        out += [piece(f"ep_{c}", "pivot", [1, 1, 1], "torse", [0.25 * x, 0, 0.52]),
                piece(f"bras_{c}", "cylindre", [0.1, 0.1, 0.32], f"ep_{c}", [0, 0, -0.16], haut),
                piece(f"cou_{c}", "pivot", [1, 1, 1], f"ep_{c}", [0, 0, -0.32]),
                piece(f"avb_{c}", "cylindre", [0.085, 0.085, 0.28], f"cou_{c}", [0, 0, -0.14], haut),
                piece(f"main_{c}", "sphere", [0.09, 0.06, 0.11], f"cou_{c}", [0, 0, -0.33], peau),
                piece(f"han_{c}", "pivot", [1, 1, 1], "bassin", [0.1 * x, 0, -0.05]),
                piece(f"cuis_{c}", "cylindre", [0.15, 0.15, 0.45], f"han_{c}", [0, 0, -0.225], bas),
                piece(f"gen_{c}", "pivot", [1, 1, 1], f"han_{c}", [0, 0, -0.45]),
                piece(f"jamb_{c}", "cylindre", [0.12, 0.12, 0.41], f"gen_{c}", [0, 0, -0.205], bas),
                piece(f"pied_{c}", "cube", [0.11, 0.25, 0.08], f"gen_{c}", [0, -0.06, -0.45], chaussure)]
    par_id = {p["id"]: p for p in out}
    for nom in PIVOTS:                                       # les articulations prennent les poses
        p = par_id[f"{r}_{nom}"]
        pos = p["cles"][0]["pos"]
        p["cles"] = [{"t": t, "pos": pos, "rot": pose[nom]} for t, pose, _g in chrono] or p["cles"]
    if o.get("regards"):
        racine["mannequin"]["regards"] = o["regards"]
        tete = par_id[f"{r}_tete"]
        tete["cles"] = [{"t": t, "pos": tete["cles"][0]["pos"], "rot": rot}
                        for t, rot in cles_tete([(t, pose["tete"]) for t, pose, _g in chrono], o["regards"], duree)]
    b = par_id[f"{r}_bassin"]                                # assis : le bassin descend ; marche : léger rebond
    b["cles"] = [{"t": t, "pos": [0, 0, round(_bassin_z(g, s) + (0.02 * s if g in ("marche", "court", "monte") and k % 2 else 0), 4)]}
                 for k, (t, _p, g) in enumerate(chrono)] or b["cles"]
    return out


def compter(objets):
    """Nombre de pièces une fois les mannequins dépliés (pour rester sous la limite)."""
    return sum(1 + 6 + 20 if o.get("forme") == "mannequin" else 1 for o in objets)


def decrire_gestes():
    return "\n".join(f'   "{k}": {v}' for k, v in GESTES.items())

