"""1.4.224 (Philippe, 28/12 : « un bouton harmoniser pour la vidéo » ; « la première photo est la photo principale, les autres sont
secondaires » ; « réunir tout, et suivre où on en est ») : les images qu'une vidéo reçoit d'une personne, d'un objet ou d'une tenue.

Des photos de jours différents (cheveux, lumière, vêtements) se contredisent. Ici, la première donne le style ; les autres précisent les
traits ; Gemini fait trois vues qui vont ensemble. Rangées sous les rôles « gros_plan_video1 » à « 3 », elles partent à la place des autres
gros plans. Rien n'est retiré de la bibliothèque : sans elles, tout redevient comme avant."""
import os
import re
import tempfile

from .langue import _

ROLE = "gros_plan_video"
IMAGES = (".png", ".jpg", ".jpeg", ".webp")
GENRES = ("personnage", "musicien", "objet", "tenue")
TELLES = 3                            # images gardées telles quelles : gratuit
MAXI = 4                              # images choisies : au-delà, un modèle ancien ne les lit plus toutes
PRIX = 0.04
VUES = {"personne": (("front", _("De face")), ("three-quarter", _("Trois quarts")), ("profile", _("Profil"))),
        "objet": (("front", _("De face")), ("three-quarter", _("Trois quarts")), ("profile", _("Profil"))),
        "tenue": (("front", _("De face")), ("three-quarter", _("Trois quarts")), ("details", _("Détails : bijoux, chaussures…")))}


def sorte(genre):
    return "personne" if genre in ("personnage", "musicien") else genre


def harmonisees(fichiers):
    """Les trois vues faites pour la vidéo, dans l'ordre, ou []."""
    return [p for r, p in sorted((fichiers or {}).items()) if re.match(ROLE + r"\d$", r) and p.lower().endswith(IMAGES)]


def gros_plans(fichiers):
    """Ce qui part à une IA vidéo : les vues harmonisées, sinon les gros plans tels quels."""
    return harmonisees(fichiers) or [p for r, p in sorted((fichiers or {}).items()) if r.startswith("gros_plan") and p.lower().endswith(IMAGES)]


def sources(e):
    """[(nom, rôle, image)] : tout ce qui peut servir, dans l'ordre retenu la dernière fois, sinon gros plans puis photos."""
    f = e.get("fichiers") or {}
    from .images_fiche import de_cote
    cote = de_cote(e)
    ici = {r: p for r, p in f.items() if p.lower().endswith(IMAGES) and not r.startswith(ROLE) and r != "planche"}
    rang = lambda r: (0 if r.startswith("gros_plan") else 1, r)      # noqa: E731
    ordre = [r for r in (e.get("donnees") or {}).get("video_ordre") or [] if r in ici]
    ordre += [r for r in sorted(ici, key=rang) if r not in ordre]
    ordre = [r for r in ordre if r not in cote] + [r for r in ordre if r in cote]
    n = {"g": 0, "p": 0}
    noms = {}
    for r in sorted(ici, key=rang):
        c = "g" if r.startswith("gros_plan") else "p"
        n[c] += 1
        noms[r] = _("Gros plan {k}", k=n[c]) if c == "g" else _("Photo {k}", k=n[c])
    out = [(_("{n} (d'avant)", n=noms[r]) if r in cote else noms[r], r, ici[r]) for r in ordre]
    if f.get("planche"):
        out.insert(0 if fiche_d_abord(e) else len(out), (_("La fiche"), "planche", f["planche"]))
    return out


def fiche_d_abord(e):
    """1.4.231 (Philippe, 30/12 : « j'ai refait réharmoniser et il m'a refait les mêmes images ») : après une fiche redessinée, ou pour un
    personnage inventé sans gros plan à jour, c'est la fiche qui commande ; avant, les anciens gros plans passaient devant elle."""
    from .images_fiche import GENS, NEUFS, d_avant, partants
    if e["genre"] not in GENS or (e.get("donnees") or {}).get("mode") not in NEUFS or not (e.get("fichiers") or {}).get("planche"):
        return False
    perimes = set(d_avant(e))
    return not [r for r in partants(e) if r.startswith("gros_plan") and not r.startswith(ROLE) and r not in perimes]


def coches(e):
    """Les rôles cochés d'office, dans l'ordre de `sources` : jamais une image d'avant, ni la photo d'un personnage inventé."""
    from .images_fiche import de_cote
    if fiche_d_abord(e):
        return ["planche"]
    invente = sorte(e["genre"]) == "personne" and (e.get("donnees") or {}).get("mode") == "invente"
    cote = de_cote(e)
    return [r for _n, r, _p in sources(e) if r != "planche" and r not in cote and not (invente and not r.startswith("gros_plan"))][:MAXI]


def empreinte(e):
    """Ce dont dépendent les trois vues : la fiche et la tenue. Quand l'une change, elles ne vont plus avec."""
    p = (e.get("fichiers") or {}).get("planche") or ""
    try:
        taille = os.path.getsize(p) if p else 0
    except OSError:
        taille = 0
    return [taille, ((e.get("donnees") or {}).get("tenue") or {}).get("id", "")]


def etat(e):
    """(« faite » | « ancienne » | « a_faire » | « inutile ») : où en est cette personne, cet objet ou cette tenue."""
    from .images_fiche import partants
    if harmonisees(partants(e)):
        d = e.get("donnees") or {}
        return "faite" if d.get("video_de") in (None, empreinte(e)) else "ancienne"
    return "a_faire" if sources(e) else "inutile"


def accord_manque(e):
    """Une vraie personne : seulement avec son accord (la case de la fiche)."""
    d = e.get("donnees") or {}
    photos = [r for r in e.get("fichiers") or {} if r not in ("planche", "image_tenue") and not r.startswith("gros_plan")]
    return e["genre"] in ("personnage", "musicien") and d.get("mode") != "invente" and bool(photos) and not d.get("accord")


def _details_tenue(params, tenue):
    """Les images de la tenue portée : elle entière, puis ses détails (bijoux, chaussures, lunettes) s'ils ont été harmonisés."""
    out = [tenue["image"]] if tenue.get("image") and os.path.isfile(tenue["image"]) else []
    i = str(tenue.get("id") or "")
    if i.startswith("biblio:"):
        from . import bibliotheque_creations as B
        out += harmonisees((B.lire(params, "tenue", i[7:]) or {}).get("fichiers"))[2:3]
    return out


def consigne(genre, vue, description="", plusieurs=False, peaufinage="", habits=0):
    """Ce que Gemini reçoit pour une vue. La première image commande ; la phrase de Philippe passe avant elle."""
    from .dialogues_bibliotheque_creations import consigne_angle, consigne_gros_plan
    s = sorte(genre)
    if vue == "front":
        if s == "tenue":
            t = ("Photorealistic picture of EXACTLY this outfit, complete, from the front, as worn on an invisible mannequin, plain light grey "
                 "background, sharp, even light. No text." + (" Described as: " + description.strip()[:400] if description.strip() else ""))
        else:
            t = consigne_gros_plan(genre, description)
        if plusieurs:
            t += (" The FIRST reference image is the MASTER: it decides " +
                  ("the hair style, hair colour, make-up and general look; the other photos of the same person only make the facial features more exact."
                   if s == "personne" else "the colours, materials and general look; the other images only make the shape and the details more exact.")
                  + " Where the description or another image differs, the FIRST image wins.")
        if habits:
            t += " The outfit, the jewellery and the glasses are those of the images called OUTFIT; the hair and the face stay those of the person."
    elif vue == "details":
        t = ("Photorealistic close-ups of the details of EXACTLY this outfit, side by side on a plain light grey background, sharp, even light: each "
             "piece of jewellery, the glasses, the belt, the bag and the shoes that are part of it. Same shapes, materials and colours. No text.")
    elif s == "tenue":
        t = ("Photorealistic picture of EXACTLY the outfit of the FIRST reference image, complete, in three-quarter view, as worn on an invisible "
             "mannequin, same colours, materials and details, plain light grey background, sharp, even light. No text.")
    else:
        t = consigne_angle(vue, s == "objet")
    if peaufinage.strip():
        t += " ADJUSTMENT asked by the author, it wins over every image and every other sentence (hair, make-up, expression): " + peaufinage.strip().rstrip(".") + "."
    return t


def dessiner(params, e, choix, peaufinage="", vue=None, face="", progression=None, arret=lambda: False):
    """Les vues de `e` d'après les images choisies (la première est la principale) : [chemins]. `vue` : une seule, à refaire ; les vues
    suivantes partent toujours de la vue de face, pour aller ensemble."""
    from . import ia, sequence_ia as Q
    av = progression or (lambda f, t="": None)
    choix = [c for c in choix if c and os.path.isfile(c)][:MAXI]
    if not choix:
        raise ValueError(_("Cochez au moins une image."))
    d = e.get("donnees") or {}
    texte = " ".join((e.get("description") or "").split())
    description = d["en"] if d.get("en") and " ".join((d.get("fr_origine") or "").split()) == texte else Q._anglais(texte, True)
    ajout = Q._anglais(" ".join(peaufinage.split()), True) if peaufinage.strip() else ""
    planche = (e.get("fichiers") or {}).get("planche") or ""
    habits = []
    if sorte(e["genre"]) == "personne":
        habits = _details_tenue(params, d.get("tenue") or {})
        if planche and planche not in choix and os.path.isfile(planche):
            habits.append(planche)
    vues = [v for v, _n in VUES[sorte(e["genre"])]]
    faire = [v for v in vues if vue is None or v == vue]
    dossier, out = tempfile.mkdtemp(prefix="philcut-harmonie-"), []
    for n, v in enumerate(faire):
        if arret():
            raise InterruptedError()
        av(0.05 + 0.95 * n / len(faire), _("Gemini dessine : {v}…", v=dict(VUES[sorte(e["genre"])])[v].lower()))
        if v == "front":
            refs = choix + habits
            dit = [("the MASTER image" if k == 0 else "same subject, for the exact features") +
                   (": the model sheet of this person, several views of the same face" if c == planche else "") for k, c in enumerate(choix)] + ["OUTFIT to wear"] * len(habits)
        elif v == "details":
            refs, dit = choix[:MAXI], None
        else:
            refs, dit = [face or out[0]] + (habits[:1] if habits else []), None
            dit = ["the subject to show from another angle"] + ["OUTFIT to wear"] * (len(refs) - 1)
        png = ia.generer_image_refs(params, consigne(e["genre"], v, description, len(choix) > 1, ajout, len(habits)), refs, format_="1:1", legendes=dit)
        ch = os.path.join(dossier, f"{ROLE}{vues.index(v) + 1}.png")
        with open(ch, "wb") as f:
            f.write(png)
        out.append(ch)
        try:
            from .credit_ia import noter_depense
            noter_depense("gemini", PRIX)
        except Exception:      # noqa: BLE001 : le compte des dépenses est un plus
            pass
    return out


def garder(params, e, images, roles, peaufinage=""):
    """Les trois vues entrent dans la fiche ; l'ordre et la phrase sont retenus pour la prochaine fois."""
    from . import bibliotheque_creations as B
    for r in [r for r in e.get("_fichiers") or {} if r.startswith(ROLE)]:
        e = B.retirer_fichier(params, e, r)                # les anciennes vues : à la corbeille, récupérables
    return B.garder(params, e["genre"], e["nom"], e.get("description", ""), {f"{ROLE}{k + 1}": p for k, p in enumerate(images)},
                    {"video_ordre": [r for r in roles if r != "planche"], "video_peaufinage": peaufinage, "video_de": empreinte(e)}, e["id"])


def retirer(params, e):
    """Les gros plans d'origine repartent."""
    from . import bibliotheque_creations as B
    for r in [r for r in e.get("_fichiers") or {} if r.startswith(ROLE)]:
        e = B.retirer_fichier(params, e, r)
    return e
