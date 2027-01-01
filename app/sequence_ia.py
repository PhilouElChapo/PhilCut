"""Séquence IA (0.9.33) : une petite histoire en plusieurs plans, avec des personnages qui restent les mêmes d'un plan à
l'autre, des lieux, des répliques dites avec une manière de parler, et une musique.

Exemple : « deux pilotes arrivent sur un aérodrome, se préparent, vérifient l'avion, puis décollent ; l'un à la manière
d'Alain Delon, l'autre à la manière de Simon Templar ».

Principes retenus :
- « à la manière de » décrit un style (allure, jeu, manière de parler), jamais un visage, une voix clonée ni un personnage :
  le nom ne part jamais vers un moteur (styles_ia.transposer, diction.PAR_REFERENCE) ;
- la continuité vient de la description de chaque personnage, recopiée mot pour mot dans chaque plan, et des images de
  référence (personnes qui ont donné leur accord, lieux) : elles servent à composer l'image de départ de chaque plan ;
- trois moteurs vidéo : l'IA de ce poste (gratuite, courte et lente), un générateur cloud avec votre clef (Gemini Omni,
  Kling… prix annoncé et confirmé), ou Google Flow (votre abonnement, pas à pas) ;
- rien n'est posé sans avoir été regardé : chaque plan se regarde, se refait, puis la séquence se monte d'un coup.
"""
import copy
import json
import os
import re
import time

from .langue import _
from . import registre_ia as REG

VERSION = 1
DUREE_PLAN = 6


def nouvelle(format_="16:9"):
    return {"version": VERSION, "titre": "", "histoire": "", "format": format_, "moteur": "locale", "voix": "local",
            "musique": {"active": True, "phrase": ""}, "personnages": [], "lieux": [], "plans": [], "cree": time.time()}


def personnage(nom="", description="", style=""):
    return {"nom": nom, "description": description, "style": style, "maniere": "", "images": []}


def lieu(nom="", description=""):
    return {"nom": nom, "description": description, "images": []}


def plan(action="", personnages=None, lieu_="", duree=DUREE_PLAN, repliques=None, camera=""):
    return {"action": action, "personnages": list(personnages or []), "lieu": lieu_, "duree": int(duree), "camera": camera,
            "repliques": list(repliques or []), "consigne": "", "image": "", "fichier": "", "voix": []}


# ------------------------------------------------------------------ découpage de l'histoire en plans
_SEPARATEURS = r"(?:[.;!?\n]+|\bpuis\b|\bensuite\b|\bet enfin\b|\bthen\b)"


_ENCHAINEMENTS = re.compile(r"\s*(?:,\s*)?\b(?:puis|ensuite|avant de|après avoir|et enfin|pour s'|pour se|pour que|afin que|pendant que)\b\s*|"
                            r"\s+et\s+(?=(?:s'|se |l'|lui |y |en )?(?!(?:le|la|les|un|une|des|du|de|son|sa|ses|mon|ma|leur|leurs|ce|cette)\b)"
                            r"\w{3,}(?:e|ent|it|ait)\b)", re.I)


def actions_multiples(action):
    """L'action décrit-elle plusieurs actions enchaînées (« contourne le bureau et s'assoit ») ? Renvoie la position de la
    coupe (début, fin du lien) ou None. Les moteurs vidéo ne savent bien faire qu'UNE action simple par plan."""
    for m in _ENCHAINEMENTS.finditer(action or ""):
        if 3 < m.start() < len(action) - 4:
            return m.start(), m.end()
    return None


def _sujet(a):
    """1.0.6 : le groupe sujet au début d'une action : « La voiture », « Les deux femmes » (avant : « Les » seul, le « le » du
    motif mangeait le début de « les »)."""
    mots = (a or "").split()
    if not mots:
        return ""
    d = mots[0].lower()
    if d.startswith("l'") and len(d) > 2:
        return mots[0]
    if d not in ("le", "la", "les", "un", "une", "des", "the", "a", "an", "ces", "ses", "leurs"):
        return ""
    if d in ("les", "des", "ces", "ses", "leurs"):        # pluriel : jusqu'au verbe (… -ent), quatre mots au plus
        g = [mots[0]]
        for w in mots[1:4]:
            if re.search(r"(?i)ent$", w) or w.lower() in ("se", "s'", "qui") or w.lower().startswith("s'"):
                break
            g.append(w)
        return " ".join(g) if len(g) > 1 else ""
    return " ".join(mots[:2]) if len(mots) > 1 else ""


def couper_plan(seq, i):
    """Coupe le plan i en deux à l'enchaînement d'actions : deux plans d'une action chacun (durée partagée, mêmes
    personnages, lieu et caméra). Renvoie True si la coupe a eu lieu."""
    pl = seq["plans"][i]
    pos = actions_multiples(pl.get("action"))
    if not pos:
        return False
    a, b = pl["action"][:pos[0]].strip(" ,"), pl["action"][pos[1]:].strip(" ,")
    # 1.0.6 : « …qui attend, le pilote | s'avance » : le sujet resté à la fin de la première moitié passe dans la seconde
    m = re.search(r"(?i),\s*((?:le|la|les|un|une|des)\s+[^\s,]+(?:\s+[^\s,]+)?|l'[^\s,]+)$", a)
    if m and not re.match(r"(?i)(?:le|la|les|l'|un|une|des|il|elle|ils|elles|on)\b", b):
        a, b = a[:m.start()].strip(" ,"), f"{m.group(1)} {b}"
    sujet = ""
    for n in pl.get("personnages") or []:
        if a.lower().startswith(n.lower()):
            sujet = n
    if sujet and not b.lower().startswith(sujet.lower()):
        b = f"{sujet} {b}"
    elif not sujet and pl.get("personnages") and len(pl["personnages"]) == 1 and not re.match(
            r"(?i)(?:le|la|les|l'|un|une|des|il|elle|ils|elles|on|the|a|an|he|she|they)\b", b):
        b = f"{pl['personnages'][0]} {b}"         # « s'assoit » → « Hélène s'assoit » ; pas devant un sujet déjà là
    elif not sujet and not re.match(r"(?i)(?:le|la|les|l'|un|une|des|il|elle|ils|elles|on|the|a|an|he|she|they)\b", b):
        g = _sujet(a)                               # 0.9.86 : « s'éloigne » → « La voiture s'éloigne »
        if g:
            b = f"{g} {b}"
    d = max(3, int(round(float(pl.get("duree") or DUREE_PLAN) / 2 + 0.5)))
    p1 = dict(pl, action=a[0].upper() + a[1:], duree=d, consigne="", fichier="", image="")
    if "clef" in pl:                               # 0.9.87 : l'image clef reste à la fin de la seconde moitié
        p1.update(clef=False, sans_fin=True, image_fin="", fin_reelle=False)
    p2 = dict(pl, action=b[0].upper() + b[1:], duree=d, consigne="", fichier="", image="", repliques=[], voix=[])
    seq["plans"][i:i + 1] = [p1, p2]
    return True


def decouper_simple(histoire):
    """Sans IA : une phrase (ou un « puis ») = un plan."""
    morceaux = [m.strip(" ,") for m in re.split(_SEPARATEURS, histoire or "", flags=re.I)]
    return [plan(m[0].upper() + m[1:]) for m in morceaux if len(m) > 3][:12]


CONSIGNE_DECOUPER = """Tu es scénariste et réalisateur. Découpe cette petite histoire en plans de cinéma courts (4 à 6 secondes chacun,
12 au plus), en français. REGLE ESSENTIELLE : UNE SEULE action simple par plan (« elle s'assoit », « il ouvre la porte »),
jamais deux actions enchaînées (« elle contourne le bureau et s'assoit » = deux plans). Des gestes lents et physiquement possibles :
on contourne les meubles, on ne traverse jamais un objet. Réponds en JSON strict, sans texte autour :
{{"personnages": [{{"nom": "prénom court inventé", "description": "apparence physique et vêtements, précis et constants (âge, carrure,
cheveux, tenue)", "style": "nom de la personne ou du personnage dont il a le style, si l'histoire en cite un, sinon vide"}}],
"lieux": [{{"nom": "nom court", "description": "description visuelle précise (lumière, saison, détails)"}}],
"plans": [{{"action": "ce qu'on voit : une seule action simple", "personnages": ["noms présents"], "lieu": "nom du lieu", "duree": 6,
"camera": "cadrage et mouvement (plan large, travelling, gros plan…)", "repliques": [{{"qui": "nom", "texte": "réplique courte,
écrite dans la manière de parler de son style, sans jamais citer une réplique existante"}}]}}]}}
Garde les personnages et lieux déjà décrits par l'utilisateur. Histoire :
{histoire}
{deja}"""


def _json(texte):
    t = (texte if isinstance(texte, str) else json.dumps(texte)).strip()
    t = re.sub(r"^```(?:json)?|```$", "", t, flags=re.M).strip()
    i, j = t.find("{"), t.rfind("}")
    return json.loads(t[i:j + 1]) if i >= 0 and j > i else {}


def _demander(params, systeme, demande, niveau, json_attendu=False, max_jetons=3000):
    if niveau == "locale":
        from . import ia_locale
        modele = ia_locale.modele_actif(params)
        if not modele:
            raise RuntimeError(_("Aucun modèle d'IA locale pour écrire : installez « Vision et texte » dans Préférences › IA locale, "
                                 "ou choisissez l'IA cloud."))
        return ia_locale.generer(modele, demande, [], systeme=systeme, json_attendu=json_attendu, params=params)
    from . import ia
    return ia.demander(params or {}, systeme, demande, json_attendu=json_attendu, max_jetons=max_jetons)


def decouper_ia(seq, params, niveau="locale"):
    """L'IA propose personnages, lieux et plans (avec répliques) ; ce que l'utilisateur a déjà décrit est gardé."""
    deja = ""
    if seq["personnages"] or seq["lieux"]:
        deja = "Déjà décrits : " + json.dumps({"personnages": [{k: p[k] for k in ("nom", "description", "style")} for p in seq["personnages"]],
                                               "lieux": [{k: l_[k] for k in ("nom", "description")} for l_ in seq["lieux"]]},
                                              ensure_ascii=False)
    r = _json(_demander(params, "Tu écris des découpages de films courts. JSON uniquement.",
                        CONSIGNE_DECOUPER.format(histoire=seq["histoire"].strip(), deja=deja), niveau, json_attendu=True))
    if not r.get("plans"):
        raise RuntimeError(_("L'IA n'a pas proposé de plans ; reformulez l'histoire ou découpez sans IA."))
    return fusionner(seq, r)


def fusionner(seq, r):
    """Ajoute à la séquence les personnages et lieux proposés (sans écraser ceux de l'utilisateur) et remplace les plans."""
    s = copy.deepcopy(seq)
    noms = {p["nom"].lower() for p in s["personnages"]}
    for p in r.get("personnages") or []:
        if p.get("nom") and p["nom"].lower() not in noms:
            s["personnages"].append(personnage(p["nom"], p.get("description", ""), p.get("style", "")))
            noms.add(p["nom"].lower())
    lieux = {l_["nom"].lower() for l_ in s["lieux"]}
    for l_ in r.get("lieux") or []:
        if l_.get("nom") and l_["nom"].lower() not in lieux:
            s["lieux"].append(lieu(l_["nom"], l_.get("description", "")))
            lieux.add(l_["nom"].lower())
    s["plans"] = []
    for p in (r.get("plans") or [])[:12]:
        rep = [{"qui": x.get("qui", ""), "texte": x.get("texte", "")} for x in p.get("repliques") or [] if x.get("texte")]
        s["plans"].append(plan(p.get("action", ""), p.get("personnages") or [], p.get("lieu", ""),
                               max(3, min(10, int(p.get("duree") or DUREE_PLAN))), rep, p.get("camera", "")))
    return s


# ------------------------------------------------------------------ consignes (anglais, sans aucun nom de célébrité)
_TRADUCTIONS = {}
CONSIGNE_TRADUIRE = ("Translate this French description for an image or video generation model into natural, fluent English. "
                     "Keep every detail, names as they are, the same order; no comment, no quotes, only the translation.")


def _fichier_traductions():
    from .config import dossier_donnees
    return os.path.join(dossier_donnees(), "traductions_consignes.json")


def _anglais_par_ia(texte):
    """1.4.50 (Philippe, 05/12 22h15 : « regarde la consigne et le franglais que ça donne » : « grande aire of béton gris sous
    a sky couvert… ») : le service gratuit de traduction a une limite par jour ; passé elle, le dictionnaire traduisait mot à
    mot et le moteur vidéo recevait du franglais. Avec une clef Claude ou Gemini, l'IA traduit la phrase entière (quelques
    dixièmes de centime), une fois : la traduction est gardée sur ce poste. Sans clef : "" (le dictionnaire reste)."""
    cle = texte.strip()
    if cle in _TRADUCTIONS:
        return _TRADUCTIONS[cle]
    try:
        if not _TRADUCTIONS:
            with open(_fichier_traductions(), encoding="utf-8") as f:
                _TRADUCTIONS.update(json.load(f))
            if cle in _TRADUCTIONS:
                return _TRADUCTIONS[cle]
    except Exception:                                # noqa: BLE001
        pass
    if os.environ.get("PHILCUT_SANS_RESEAU") and not os.environ.get("PHILCUT_TRADUIRE_IA"):
        return ""                                    # tests : rien ne part
    from . import projet, ia
    params = getattr(projet, "PARAMS", None) or {}
    if not ia.moteurs(params):
        return ""
    try:
        t = (ia.demander(params, CONSIGNE_TRADUIRE, cle, max_jetons=800) or "").strip().strip('"')
    except Exception:                                # noqa: BLE001 : sans réponse, le dictionnaire reste
        return ""
    if not t:
        return ""
    _TRADUCTIONS[cle] = t
    try:
        with open(_fichier_traductions(), "w", encoding="utf-8") as f:
            json.dump(_TRADUCTIONS, f, ensure_ascii=False)
    except Exception:                                # noqa: BLE001
        pass
    return t


def _anglais(texte, traduire):
    if not traduire or not texte:
        return texte
    try:
        from .traduction_recherche import phrase_en_anglais
        t, comment, manque = phrase_en_anglais(texte)
    except Exception:                                # noqa: BLE001
        t, comment, manque = texte, "", ["?"]
    if comment == "deja" or (comment == "service" and not manque):
        return t or texte
    return _anglais_par_ia(texte) or t or texte


def jeu_du_style(style, params=None):
    """« Alain Delon » → allure et jeu en anglais (jamais le nom, jamais le visage). Le décor du style n'est pas repris :
    c'est le lieu du plan qui décide."""
    if not (style or "").strip():
        return ""
    from . import styles_ia as S
    refs = S._toutes(params)
    net = S._net(style).strip()
    for cle, (nom, d) in refs.items():
        if cle == net or nom.lower() == net:
            return d.get("jeu") or d.get("image") or ""
    t = S.transposer(f"à la manière de {style}", "video", params)
    return t.get("ajout", "")


def maniere_de_parler(p, params=None):
    """Manière de parler du personnage : choisie, sinon déduite de son style (froid pour Delon, gentleman pour Templar…)."""
    if p.get("maniere"):
        return p["maniere"]
    from . import diction as D
    if p.get("style"):
        m = D.style_depuis(f"comme {p['style']}", "video", params)[0]
        if m != "naturel":
            return m
    return "naturel"


def fiche_personnage(p, params=None, traduire=True):
    """Description constante, recopiée telle quelle dans chaque plan : c'est elle qui garde le personnage identique."""
    desc = _anglais((p.get("description") or "").strip(), traduire)
    jeu = jeu_du_style(p.get("style", ""), params)
    lettre = chr(65 + max(0, int(p.get("_rang", 0))))
    tenue = p.get("tenue") or {}
    t_en = tenue.get("en") or _anglais(tenue.get("description", ""), traduire)
    bouts = [x for x in (desc, jeu, ("wearing " + t_en + " (this chosen outfit takes the place of any clothes, shoes or jewellery "
                                      "written before)") if t_en else "") if x]     # 0.9.88 : la tenue de la scène
    return f"Character {lettre}: " + ("; ".join(bouts) if bouts else "a person")


def moteur_grok(seq, params=None):
    """Le moteur vidéo de la création est-il Grok (xAI) ?"""
    m = (seq or {}).get("moteur")
    if not m or m in ("locale", "flow"):
        return False
    from . import generateurs_video as GV
    return (GV.modele(m, params) or {}).get("fournisseur") == "xai"


def duree_max(seq=None, params=None, moteur_video=None):
    """1.4.245 (Philippe, 01/01/2027 : « des plans trop courts génèrent des soucis ») : le plan le plus long du moteur choisi (15 s sans moteur)."""
    m = moteur_video or (seq or {}).get("moteur")
    if not m or m in ("locale", "flow"):
        return 15
    from . import generateurs_video as GV
    return int(max((GV.modele(m, params) or {}).get("durees") or [15]))


def petite_definition(seq, m):
    """« 480p » quand l'essai en petite définition est demandé pour la création et que le moteur l'a ; sinon ""."""
    return "480p" if (seq or {}).get("essai_petit") and "480p" in ((m or {}).get("prix_petit") or {}) else ""


def moteur_happywan(moteur_video, params=None):
    from . import generateurs_video as GV
    return bool(moteur_video and (GV.modele(moteur_video, params) or {}).get("happywan"))


MINUTE = re.compile(r"\[\s*(\d+(?:[.,]\d+)?)\s*(?:s\s*)?(?:-|–|à|to)\s*(\d+(?:[.,]\d+)?)\s*s?\s*\]\s*")


def minutes_ecrites(action, duree):
    """[(début, fin, texte)] quand l'action porte ses temps (« [0-8 s] … [8-16 s] … »), ramenés à la durée du plan ; sinon []."""
    m = list(MINUTE.finditer(action or ""))
    if not m:
        return []
    out = []
    for k, x in enumerate(m):
        t = action[x.end():m[k + 1].start() if k + 1 < len(m) else len(action)].strip(" \n;")
        if t:
            out.append((float(x.group(1).replace(",", ".")), float(x.group(2).replace(",", ".")), t))
    fin = max((b for _a, b, _t in out), default=0)
    k = float(duree or 0) / fin if fin and duree else 1.0
    return [(round(a * k * 2) / 2, round(b * k * 2) / 2, t) for a, b, t in out]


def moteur_muse(seq, params=None, moteur_video=None):
    """Le moteur vidéo (celui donné, sinon celui de la création) est-il Muse Video 2 ?"""
    m = moteur_video or (seq or {}).get("moteur")
    if not m or m in ("locale", "flow"):
        return False
    from . import generateurs_video as GV
    return bool((GV.modele(m, params) or {}).get("muse"))


def _temps(x):
    return (f"{x:.1f}".rstrip("0").rstrip(".")) if x % 1 else str(int(x))


def moments_muse(action, duree, ligne=None):
    """L'action découpée en moments minutés (« 0-3s: … ») sur la durée du plan ; la réplique (déjà écrite « X says… »)
    prend le moment du milieu, ou s'ajoute après le premier."""
    ecrits = minutes_ecrites(action, duree)
    if ecrits:                                       # 1.4.245 : vidéo longue : les temps écrits font foi
        lignes = [f"{_temps(a)}-{_temps(b)}s: {(t[:1].upper() + t[1:]).rstrip('.')}." for a, b, t in ecrits]
        if ligne:
            lignes[min(len(lignes) - 1, len(lignes) // 2)] += " " + ligne
        return lignes
    phrases = [x.strip(" ,;") for x in re.split(r"(?<=[.!?;])\s+|,\s*then\s+|\s+then\s+", action or "") if x.strip(" ,;.")]
    phrases = [re.sub(r"(?i)^(then|and then|after that|next)\s+", "", x) for x in phrases]
    phrases = [(x[:1].upper() + x[1:]).rstrip(".") + "." for x in phrases] or ["The shot holds on the scene."]
    if ligne:
        phrases.insert(1 if len(phrases) < 3 else len(phrases) // 2, ligne)
    d = float(duree or DUREE_PLAN)
    n = len(phrases)
    bornes = [round(d * k / n * 2) / 2 for k in range(n + 1)]
    bornes[-1] = d
    return [f"{_temps(bornes[k])}-{_temps(bornes[k + 1])}s: {phrases[k]}" for k in range(n)]


def figurants(pl):
    """1.4.163 : l'action parle de figurants sans fiche (agents de piste, passants…)."""
    from .assistant_creation import FIGURANTS
    return bool(re.search(FIGURANTS, pl.get("action") or "", re.I))


def cadre_en(seq, pl, nommer):
    """1.4.163 (Philippe, 19/12 : « comme dans la vraie vie : une image de départ, et par les mouvements de caméra des
    personnes apparaissent ») : ceux qui ne sont pas sur l'image de départ entrent dans le champ à leur façon ; les figurants
    sans fiche restent à l'arrière-plan. `nommer(nom)` : le nom donné au moteur (« Character A »)."""
    rangs = {p["nom"].lower() for p in seq.get("personnages") or []}
    out = []
    entrent = [nommer(n) for n in pl.get("entrent") or [] if n.lower() in rangs]
    if entrent:
        qui = entrent[0] if len(entrent) == 1 else ", ".join(entrent[:-1]) + " and " + entrent[-1]
        un = len(entrent) == 1
        out.append(f"{qui} {'starts' if un else 'start'} just outside the first frame and {'enters' if un else 'enter'} the "
                   "frame naturally during the shot, walking in or revealed by a smooth camera move, as in real life.")
    if figurants(pl):
        out.append("Extras such as ground staff or passers-by keep to their own tasks in the background; the named characters "
                   "lead the action.")
    return " ".join(out)


def parole_en(dit, qui, duree):
    """Quand la personne parle, aux instants du son envoyé."""
    from . import pas_a_pas as PAP
    fin = min(float(duree), PAP.DEBUT_PAROLE + (float((dit.get("dite") or {}).get("duree") or 0) or PAP.duree_estimee(dit["texte"])))
    phrase = dit["texte"].replace('"', "'")
    return (f"Speech, from {PAP.DEBUT_PAROLE:g}s to {fin:.1f}s, during the action above: {qui} says, in French: \"{phrase}\", the face turned to the camera "
            "and the lips clearly visible all along the sentence.")


def consigne_muse(seq, pl, params=None, traduire=True):
    """1.4.159 (Philippe, 19/12 : « consigne COURTE » ; « éviter la négation, une IA ne comprend pas la négation ») : la
    consigne de Muse Video 2 au format du guide de Kent Dhani, une ligne par partie : format et look ; qui et où ; ce qui se
    passe, minuté, avec la réplique exacte ; caméra ; lumière ; son. Tout est dit par l'affirmative ; seules les règles
    indispensables restent (mêmes visages, tenues et accessoires ; surfaces sans écriture). « film scene » : dialogue et
    ambiance, sans musique. Les @Image / @Audio sont nommés par generateurs_video.texte_muse."""
    rangs = {p["nom"].lower(): i for i, p in enumerate(seq["personnages"])}
    lettre = lambda n: f"Character {chr(65 + rangs[n.lower()])}"          # noqa: E731
    d = int(pl.get("duree") or DUREE_PLAN)
    f = "vertical 9:16" if seq.get("format") == "9:16" else "widescreen"
    sv = (seq.get("style_visuel") or {}).get("en")
    lignes = [f"A film scene, {f}, " + (sv.rstrip(".") if sv else "live action, natural colours, real textures") + "."]
    vus = [n for n in visibles(seq, pl) if n.lower() in rangs]
    li = lieu_du_plan(seq, pl)
    ou = _anglais(li.get("description") or li["nom"], traduire).rstrip(".") if li else ""
    if vus:
        noms = [lettre(n) for n in vus]
        qui = noms[0] if len(noms) == 1 else ", ".join(noms[:-1]) + " and " + noms[-1]
        if figurants(pl):                                   # 1.4.163 : figurants acceptés en arrière-plan
            lignes.append(f"{qui} {'is' if len(vus) == 1 else 'are'} the main {'character' if len(vus) == 1 else 'characters'} "
                          "of this shot" + (f", in {ou}" if ou else "") + ".")
        else:
            lignes.append(f"{qui} {'is' if len(vus) == 1 else 'are'} the only {'person' if len(vus) == 1 else 'people'} in this "
                          "shot" + (f", in {ou}" if ou else "") + ".")
    elif ou:
        lignes.append(f"In {ou}.")
    if seq.get("montage") and pl.get("coupe"):
        lignes.append("Close-up insert on hands, feet or an object, as written below.")
    elif pl.get("visages"):
        face = [lettre(x) for x in pl["visages"] if x.lower() in rangs]
        if face:
            lignes.append(", ".join(face) + (" faces" if len(face) == 1 else " face") + " the camera, face clearly visible.")
    action = pl.get("action", "")
    for n, k in rangs.items():
        action = re.sub(r"(?i)\b" + re.escape(n) + r"\b", f"Character {chr(65 + k)}", action)
    action = _anglais(action, traduire)
    if pl.get("precision"):
        action += " " + _anglais(pl["precision"], traduire).rstrip(".") + "."
    dit = pl.get("dit") or {}
    ligne = None
    if dit.get("texte") and (dit.get("qui") or "").lower() in rangs:
        ligne = f'{lettre(dit["qui"])} says, in French: "' + dit["texte"].replace('"', "'") + '"'
    elif seq.get("voix") == "moteur" and pl.get("repliques"):
        ligne = " ".join(f'{lettre(r["qui"]) if (r.get("qui") or "").lower() in rangs else "Someone"} says: "'
                         + r["texte"].replace('"', "'") + '"' for r in pl["repliques"])
    if dit.get("texte") and ligne:
        # 1.4.248 : la parole commence au début du plan, pendant le geste. Ecrite au milieu (« 2.5-5s: … says »), elle contredisait le son envoyé, qui
        # démarre à 0,4 s : les lèvres partaient en retard
        lignes += moments_muse(action, d)
        lignes.append(parole_en(dit, lettre(dit["qui"]), d))
    else:
        lignes += moments_muse(action, d, ligne)
    cadre = cadre_en(seq, pl, lettre)
    if cadre:
        lignes.append(cadre)
    lignes.append("Camera: " + (_anglais(pl["camera"], traduire).rstrip(" ,.") if pl.get("camera")
                                else "steady, at eye level") + ".")
    lignes.append("Light: the light of the place, the same in every second.")
    if ligne:
        lignes.append("Sound: the voices, close and natural, and the ambient sound of the place.")
    else:
        # 1.4.160 (Philippe, 19/12 16h44 : « garde le no speech, sinon tu enlèves l'expression du visage : aucun sourire »)
        # : la formule éprouvée de Kent Dhani ; les visages restent vivants (sourires, regards)
        lignes.append("Sound: no speech, only the ambient sound of the place.")
    cont = continuite(seq, pl)
    if cont:
        en = "; ".join(_anglais(re.sub(r"^[\s•\-\*·]+", "", x).strip().rstrip(".;"), traduire)
                       for x in cont.splitlines() if x.strip())[:MAX_CONTINUITE].rstrip(" ;")
        lignes.append("The same in every shot of the film: " + en + ".")
    lignes.append("Signs, screens and labels stay plain and blank.")
    return "\n".join(lignes)


def consigne_pour(seq, pl, params, moteur_video):
    """La consigne écrite pour CE moteur (celui de la création peut être un autre, ex. comparaison Muse / Grok)."""
    if moteur_muse(seq, params, moteur_video) or moteur_happywan(moteur_video, params):      # 1.4.245 : HappyWan se lit comme Muse
        return consigne_muse(seq, pl, params)
    if moteur_video and moteur_video not in ("locale", "flow"):
        from . import generateurs_video as GV
        if (GV.modele(moteur_video, params) or {}).get("fournisseur") == "xai":
            return consigne_grok(seq, pl, params)
    return consigne(seq, pl, params, courte=False if moteur_muse(seq, params) else None)


def consigne_grok(seq, pl, params=None, traduire=True):
    """1.4.54 (Philippe, 06/12, essais de la marina et conseils de Grok : « ne réécris pas trop le visage dans le prompt, laisse
    les références faire le travail » ; un manteau écrit contre un pull sur l'image : l'image gagne, ou le texte abîme le
    visage) : la consigne pour Grok tient en quelques phrases. La scène est celle de la première image ; chaque personne
    garde sa description (1.4.55) ; tout est dit par l'affirmative."""
    rangs = {p["nom"].lower(): i for i, p in enumerate(seq["personnages"])}
    lettre = lambda n: f"Character {chr(65 + rangs[n.lower()])}"          # noqa: E731
    i = seq["plans"].index(pl) if pl in seq["plans"] else 0
    f = "vertical 9:16" if seq.get("format") == "9:16" else "widescreen 16:9"
    morceaux = [f"Cinematic shot, {f}."]
    depart = bool(pl.get("image") and os.path.exists(pl["image"])) or i > 0
    if depart:
        morceaux.append("Animate the exact scene of the first frame: same place, same light, same people, same clothes."
                        if not pl.get("entrent") else
                        "Animate the exact scene of the first frame: same place, same light; the people of the first frame keep "
                        "their faces and clothes.")
    else:
        li = lieu_du_plan(seq, pl)
        if li:
            morceaux.append("Setting: " + _anglais(li.get("description") or li["nom"], traduire) + ".")
    # 1.4.55 (Philippe, 06/12 12h54 : « on envoie les images, mais la description doit être dans le prompt sinon on a un
    # souci ») : chaque personne du plan garde sa description (texte et images disent la même chose : la vérification des
    # fiches y veille avant de payer)
    for n in pl.get("personnages") or []:
        p = next((x for x in seq["personnages"] if x["nom"].lower() == n.lower()), None)
        if p:
            morceaux.append(fiche_personnage(dict(p, _rang=rangs[p["nom"].lower()]), params, traduire).rstrip(".") + ".")
    action = pl.get("action", "")
    for n, k in rangs.items():
        action = re.sub(r"(?i)\b" + re.escape(n) + r"\b", f"Character {chr(65 + k)}", action)
    action = _anglais(action, traduire)
    if pl.get("precision"):
        action += " Important: " + _anglais(pl["precision"], traduire).rstrip(".") + "."
    morceaux.append("Action: " + action.rstrip(".") + ".")
    cadre = cadre_en(seq, pl, lettre)
    if cadre:
        morceaux.append(cadre)
    face = [lettre(x) for x in (pl.get("visages") or []) if x.lower() in rangs]
    if seq.get("montage") and pl.get("coupe"):
        morceaux.append("Close-up insert shot: tight framing on hands, feet, a door, a wheel or a detail, as written in Action.")
    elif face:
        morceaux.append(", ".join(face) + (" faces" if len(face) == 1 else " face") + " the camera, face clearly visible.")
    if pl.get("camera"):
        morceaux.append("Camera: " + _anglais(pl["camera"], traduire).rstrip(" ,.") + ".")
    dit = pl.get("dit") or {}
    if dit.get("texte") and (dit.get("qui") or "").lower() in rangs:
        morceaux.append(f"{lettre(dit['qui'])} talks to the camera calmly, face and mouth clearly visible, natural mouth "
                        "movements.")
    elif seq.get("voix") == "moteur" and pl.get("repliques"):
        morceaux.append(" ".join(f'{lettre(r["qui"])} says: "{r["texte"]}".' if (r.get("qui") or "").lower() in rangs else
                                 f'Someone says: "{r["texte"]}".' for r in pl["repliques"]) + " Natural lip sync.")
    elif seq.get("voix") == "aucune":
        morceaux.append("No speech; faces stay natural and expressive.")
    sv = (seq.get("style_visuel") or {}).get("en")
    if sv:
        morceaux.append("Visual style: " + sv.rstrip(".") + ".")
    cont = continuite_en(seq, traduire, pl)
    if cont:
        morceaux.append(cont)
    morceaux.append("Realistic, natural motion, slow and physically plausible.")
    return " ".join(morceaux)


def consigne(seq, pl, params=None, traduire=True, courte=None):
    """Consigne détaillée du plan pour un générateur vidéo, en anglais, autonome (chaque plan est généré seul).
    courte (1.4.54) : None = courte quand le moteur de la création est Grok ; False = la consigne détaillée."""
    if courte is None and moteur_muse(seq, params):           # 1.4.159
        return consigne_muse(seq, pl, params, traduire)
    if courte or (courte is None and moteur_grok(seq, params)):
        return consigne_grok(seq, pl, params, traduire)
    rangs = {p["nom"].lower(): i for i, p in enumerate(seq["personnages"])}
    persos = []
    for n in pl.get("personnages") or []:
        p = next((x for x in seq["personnages"] if x["nom"].lower() == n.lower()), None)
        if p:
            persos.append(fiche_personnage(dict(p, _rang=rangs[p["nom"].lower()]), params, traduire))
    li = lieu_du_plan(seq, pl)
    action = pl.get("action", "")
    for n, i in rangs.items():                       # les prénoms deviennent « Character A » : le moteur ne voit pas de nom
        action = re.sub(r"(?i)\b" + re.escape(n) + r"\b", f"Character {chr(65 + i)}", action)
    action = _anglais(action, traduire)
    if pl.get("precision"):                         # 0.9.98 : correction demandée par le correcteur
        action += " Important: " + _anglais(pl["precision"], traduire).rstrip(".") + "."
    f = "vertical 9:16" if seq.get("format") == "9:16" else "widescreen 16:9"
    morceaux = [f"Cinematic shot, {f}, about {int(pl.get('duree') or DUREE_PLAN)} seconds."]
    if seq.get("montage") and pl.get("coupe"):       # 1.3.11 : plan de coupe, aucun visage
        morceaux.append("Close-up insert shot (cutaway): tight framing on hands, feet, a door, a wheel or a detail, as written in "
                        "Action. Only hands and details fill the frame; the faces stay out of the frame.")
    elif seq.get("montage") and isinstance(pl.get("visages"), list):
        dos = [f"Character {chr(65 + rangs[n.lower()])}" for n in visibles(seq, pl) if n.lower() in rangs
               and n.lower() not in {x.lower() for x in pl["visages"]}]
        if dos:                                      # 1.3.11 : au plus deux visages de face, les autres de dos ou de loin
            face = ", ".join(f"Character {chr(65 + rangs[x.lower()])}" for x in pl["visages"] if x.lower() in rangs)
            morceaux.append(("Only " + face + " show their face. " if face else "") + ", ".join(dos) +
                            " stay with their back to the camera or far in the background.")
    if seq.get("mode") == "scenes":                  # 1.3.5 : une scène entière, d'une traite
        morceaux.append("One continuous take. The events of Action happen once each, in the order written, at a natural "
                        "pace; things written in the same sentence happen at the same time. Vehicles keep their exact real "
                        "shape and parts (doors, stairs, wheels where they are on the first frame).")
    if li:
        morceaux.append("Setting: " + _anglais(li.get("description") or li["nom"], traduire) + ".")
    if persos:
        morceaux.append(" ".join(x.rstrip(".") + "." for x in persos))
    morceaux.append("Action: " + action.rstrip(".") + ".")
    cadre = cadre_en(seq, pl, lambda n: f"Character {chr(65 + rangs[n.lower()])}")      # 1.4.163
    if cadre:
        morceaux.append(cadre)
    vus = {n.lower() for n in visibles(seq, pl)}
    caches = [f"Character {chr(65 + i)}" for n, i in rangs.items() if n not in vus]
    if caches and seq["personnages"]:               # 0.9.86 : continuité, ceux qui sont sortis ne reviennent pas
        hors = _anglais(pl.get("hors_champ") or "", traduire).rstrip(".")
        # 1.4.161 (Philippe : « une IA ne comprend pas la négation ») : on dit qui EST là, et où sont les autres
        presents = [f"Character {chr(65 + i)}" for n, i in rangs.items() if n in vus]
        morceaux.append(("The people in this shot are exactly: " + ", ".join(presents) + ". " if presents else "") +
                        ", ".join(caches) + (" are elsewhere" if len(caches) > 1 else " is elsewhere") +
                        (f" ({hors})" if hors else "") + ".")
    if pl.get("camera"):
        morceaux.append("Camera: " + _anglais(pl["camera"], traduire).rstrip(".") + ".")
    dit = pl.get("dit") or {}
    if dit.get("texte") and (dit.get("qui") or "").lower() in rangs:
        # 1.4.37 : « elle dit : … » : la personne parle face à nous ; sa voix et ses lèvres sont posées ensuite par PhilCut
        morceaux.append(f"Character {chr(65 + rangs[dit['qui'].lower()])} talks to the camera, face and mouth clearly "
                        "visible, natural mouth movements and expressions; clean picture.")
    elif seq.get("voix") == "aucune":                # 0.9.68 : histoire sans voix
        morceaux.append("No speech; faces stay natural and expressive.")      # 1.4.161 : « no speech », admis
    elif seq.get("voix") == "moteur" and pl.get("repliques"):     # le moteur fait parler : il reçoit les répliques telles quelles
        lignes = " ".join(f'Character {chr(65 + rangs[r["qui"].lower()])} says: "{r["texte"]}".' if (r.get("qui") or "").lower() in rangs else
                          f'Someone says: "{r["texte"]}".' for r in pl["repliques"])
        morceaux.append(lignes + " Natural lip sync, clean picture.")
    elif pl.get("repliques"):
        morceaux.append("The characters talk briefly (lips moving), clean picture.")
    morceaux.append("One single simple action, slow and natural, physically plausible: people walk around the furniture and the "
                    "tables; a steady camera, or the camera move written in Camera.")
    if images_du_plan(seq, pl):
        morceaux.append("The people and the place look exactly like in the starting image.")
    sv = (seq.get("style_visuel") or {}).get("en")
    if sv:                                           # 1.4.12 : le style visuel de la bibliothèque (décrit, jamais copié)
        morceaux.append("Visual style of the whole sequence: " + sv.rstrip(".") + ".")
    cont = continuite_en(seq, traduire, pl)
    if cont:                                         # 1.4.34 : la feuille de continuité (ce qui ne doit pas changer)
        morceaux.append(cont)
    morceaux.append("Same characters with the same facial features (face shape, eyes, nose, mouth), hair, clothes and accessories, "
                    "expressions following the acting, and the same light as the other "
                    "shots of this sequence. Realistic, high detail, natural motion, clean picture with plain surfaces, "
                    "invented people.")
    return " ".join(morceaux)


# 1.4.34 (Philippe, 02/12 : « la chaise en cuir passe du marron au noir alors qu'on n'a rien demandé ») : la feuille de
# continuité est la liste de ce qui ne doit pas changer (objets, couleurs, matières, tenues, bijoux, états). L'IA l'écrit en
# regardant l'image validée, l'utilisateur la corrige, et elle part avec la consigne de chaque plan.
MAX_CONTINUITE = 900


def continuite(seq, pl=None):
    """Le texte de la feuille de continuité, dans la langue de l'utilisateur ("" s'il n'y en a pas). 1.4.231 (Philippe, 30/12 : l'ordinateur
    ouvert ou fermé) : un plan peut changer l'état d'un objet : sa feuille vaut pour lui et pour les suivants ; ceux d'avant gardent la leur."""
    if pl is not None:
        rang = next((k for k, x in enumerate(seq.get("plans") or []) if x is pl), -1)
        for x in reversed((seq.get("plans") or [])[:rang + 1]):
            if x.get("continuite"):
                return x["continuite"].strip()
    c = seq.get("continuite")
    return ((c.get("texte") if isinstance(c, dict) else c) or "").strip()


def continuite_en(seq, traduire=True, pl=None):
    """La phrase de continuité ajoutée à chaque consigne, en anglais ; "" sans feuille."""
    t = continuite(seq, pl)
    if not t:
        return ""
    lignes = [re.sub(r"^[\s•\-\*·]+", "", x).strip().rstrip(".;") for x in t.splitlines()]
    lignes = [x for x in lignes if x]
    en = "; ".join(_anglais(x, traduire) for x in lignes)[:MAX_CONTINUITE].rstrip(" ;")
    return ("Continuity sheet of the whole sequence, checked on the validated images: " + en + ". All of this stays exactly "
            "the same through the whole shot, apart from what Action changes; whatever is hidden for a moment comes back "
            "exactly the same.")


def consigne_courte(seq, pl, params=None, traduire=True):
    """0.9.96 : la consigne d'un plan dans un calcul continu (Kling : 512 caractères par plan) : l'action d'abord, puis qui
    n'est pas là, la caméra, la parole. Les visages, tenues et objets sont tenus par les éléments, le décor par l'image."""
    rangs = {p["nom"].lower(): i for i, p in enumerate(seq["personnages"])}
    action = pl.get("action", "")
    for n, i in rangs.items():
        action = re.sub(r"(?i)\b" + re.escape(n) + r"\b", f"Character {chr(65 + i)}", action)
    morceaux = ["Action: " + _anglais(action, traduire).rstrip(".") + "."]
    vus = {n.lower() for n in visibles(seq, pl)}
    caches = [f"Character {chr(65 + i)}" for n, i in rangs.items() if n not in vus]
    if caches and seq["personnages"]:
        presents = [f"Character {chr(65 + i)}" for n, i in rangs.items() if n in vus]
        morceaux.append(("In the shot: only " + ", ".join(presents) + ".") if presents else
                        "The shot shows the place and the details of the Action.")
    if pl.get("camera"):
        morceaux.append("Camera: " + _anglais(pl["camera"], traduire).rstrip(".") + ".")
    if seq.get("voix") == "aucune":
        morceaux.append("No speech.")
    morceaux.append("Natural, physically plausible motion, continuous with the previous shot. Clean picture.")
    if pl.get("precision"):                     # 0.9.98 : correction demandée (correcteur), en tête de ce qu'il faut tenir
        morceaux.insert(1, "Important: " + _anglais(pl["precision"], traduire).rstrip(".") + ".")
    return " ".join(morceaux)


CONSIGNE_AMELIORER = """You improve a prompt for an AI video generator. Keep EXACTLY, word for word, every "Character X: ..." description
and the "Setting:" sentence (continuity between shots). Make the action, camera movement, lighting, lens and atmosphere more
precise and cinematic, in English, under 110 words. Keep ONE single simple, slow, physically plausible action (people walk around
furniture, never through objects); never add a second action. Never add a real person's name, a known character or a logo. Answer with the
prompt only.

Prompt:
{c}"""


def ameliorer(texte, params, niveau="locale"):
    r = _demander(params, "You are a cinematographer writing prompts for video generators.", CONSIGNE_AMELIORER.format(c=texte), niveau,
                  max_jetons=600)
    r = (r if isinstance(r, str) else str(r)).strip().strip('"')
    for p in re.findall(r"Character [A-Z]:[^.]*\.", texte):              # garde-fou : les fiches restent intactes
        if p not in r:
            r = p + " " + r
    return r or texte


# ------------------------------------------------------------------ fichiers et fabrication
def dossier(seq):
    from .config import dossier_donnees
    d = os.path.join(dossier_donnees(), "sequences", time.strftime("%Y%m%d_%H%M%S", time.localtime(seq.get("cree") or time.time())))
    os.makedirs(d, exist_ok=True)
    return d


def en_cours(limite=12):
    """1.1.13 : les créations de l'assistant gardées sur ce poste (plus récente d'abord) : [(chemin, séquence)]. Après un arrêt
    (erreur, fermeture, mise à jour), on les reprend là où elles en étaient : fiches, images clefs et plans faits compris."""
    from .config import dossier_donnees
    racine = os.path.join(dossier_donnees(), "sequences")
    out = []
    if not os.path.isdir(racine):
        return out
    fichiers = []
    for nom in os.listdir(racine):                   # 1.4.7 (Philippe, 29/11) : la dernière modifiée d'abord, pas la dernière créée
        ch = os.path.join(racine, nom, "sequence.json")
        try:
            fichiers.append((os.path.getmtime(ch), ch))
        except OSError:
            continue
    for modif, ch in sorted(fichiers, reverse=True):
        try:
            with open(ch, encoding="utf-8") as f:
                seq = json.load(f)
        except (OSError, ValueError):
            continue
        if isinstance(seq, dict) and seq.get("assistant") and seq.get("plans"):
            seq["_modifiee"] = modif
            out.append((ch, seq))
        if len(out) >= limite:
            break
    return out


def resume_en_cours(seq):
    faits = sum(1 for p in seq.get("plans", []) if p.get("fichier") and os.path.exists(p["fichier"]))
    t = time.strftime("%d/%m %H:%M", time.localtime(seq.get("cree") or 0))
    m = time.strftime("%d/%m %H:%M", time.localtime(seq.get("_modifiee") or seq.get("cree") or 0))
    h = " ".join((seq.get("histoire") or "").split())
    return _("modifiée le {m} (créée le {t}) · {h} · {n} plans, {f} faits", m=m, t=t,
             h=(h[:60] + "…") if len(h) > 60 else h, n=len(seq["plans"]), f=faits)


def enregistrer(seq):
    seq.pop("_modifiee", None)
    chemin = os.path.join(dossier(seq), "sequence.json")
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(seq, f, ensure_ascii=False, indent=1)
    return chemin


def visibles(seq, pl):
    """Noms des personnages qu'on VOIT dans le plan. 0.9.86 : une fois la continuité établie (`visibles_fixes`), une liste
    vide veut dire « personne » (la voiture qui démarre, les passagères déjà dedans) ; avant, vide = tout le monde."""
    noms = [n for n in pl.get("personnages") or [] if n.strip()]
    if noms or pl.get("visibles_fixes"):
        return noms
    return [x["nom"] for x in seq["personnages"]]


def lieu_du_plan(seq, pl):
    """1.4.24 (Philippe, 01/12 : le « Bureau Phimax » choisi n'était pas repris aux plans 2 et 3) : le lieu du plan, même
    écrit autrement (« bureau », « le bureau Phimax ») ; un plan sans lieu reconnu prend le seul lieu de la création."""
    lieux = seq.get("lieux") or []
    if not lieux:
        return None

    def photo(x):
        return bool((x.get("planche") and os.path.exists(x["planche"])) or any(os.path.exists(i) for i in x.get("images") or []))
    # 1.4.29 (Philippe, 01/12 : lieu ajouté mais « pas repris ») : un lieu inventé sans photo, laissé par l'IA à côté du lieu
    # choisi, ne lui passe plus devant : le seul lieu qui a une photo gagne
    seul = [x for x in lieux if photo(x)]
    seul = seul[0] if len(seul) == 1 else None
    nom = (pl.get("lieu") or "").strip()
    if nom:
        from .assistant_creation import relier_noms
        n = (relier_noms([nom], [x["nom"] for x in lieux]) or [""])[0]
        li = next((x for x in lieux if x["nom"].lower() == n.lower()), None)
        if li and not photo(li) and seul is not None and relier_noms([li["nom"]], [seul["nom"]])[0] == seul["nom"]:
            return seul                              # « bureau » inventé et « Bureau Phimax » choisi : le même endroit
        if li:
            return li
    return lieux[0] if len(lieux) == 1 else seul


def de_quoi_composer(seq, pl, references=True):
    """Y a-t-il de quoi composer l'image de départ ? 1.4.233 : la fiche suffit pour un personnage inventé (ses photos ne comptent plus depuis la
    1.4.231, et l'image n'était plus composée), et pour tout moteur qui ne reçoit pas les fiches (il inventerait la personne)."""
    vus = {n.lower() for n in visibles(seq, pl)}
    return bool(images_du_plan(seq, pl)) or any(p.get("planche") and os.path.exists(p["planche"]) and (p.get("images") or not references)
                                                for p in seq["personnages"] if p["nom"].lower() in vus)


def images_du_plan(seq, pl):
    """Images de référence utiles au plan : celles des personnages présents, puis celles du lieu (au plus 4)."""
    from . import images_fiche
    out = []
    noms = visibles(seq, pl)
    for n in noms:
        p = next((x for x in seq["personnages"] if x["nom"].lower() == n.lower()), None)
        out += images_fiche.photos(p or {})
    li = lieu_du_plan(seq, pl)
    if li and li.get("planche") and os.path.exists(li["planche"]):
        out.append(li["planche"])                 # 0.9.88 : la planche du lieu (quatre vues) en premier
    out += [i for i in (li or {}).get("images") or [] if os.path.exists(i)]
    return out[:4]


# 1.4.27 (Philippe, 01/12 : « la directrice est déjà derrière l'écran ») : sans état de départ écrit, l'image de départ était
# composée d'après l'action du plan et montrait donc l'action en cours, voire finie.
AVANT_L_ACTION = (" THE IMAGE SHOWS THE VERY FIRST INSTANT of the shot, BEFORE THE ACTION BEGINS: everything described in Action "
                  "is still to come. Whoever enters, arrives or walks to a place in the Action stands at the entrance, in the "
                  "doorway, far from the destination. Whoever sits down, stands up, opens, takes, picks up or switches on "
                  "something in the Action is still in the pose before that gesture, and the object is still closed, "
                  "untouched, in its place.")


def _legendes(seq, refs, rp, lieux, i, gros=None):
    """1.4.28 : ce qu'est chaque image de référence, dit à Gemini juste avant elle. gros (1.4.34) : {gros plan: Character X}."""
    fiche = {im[0]: n for n, im in rp}
    gros = gros or {}
    photo = {x: f"Character {chr(65 + k)}" for k, p in enumerate(seq["personnages"]) for x in p.get("images") or []}
    avant = seq["plans"][i - 1] if i > 0 else {}
    out = []
    for r in refs:
        if r in gros:
            out.append(f"close-up of {gros[r]}: reproduce exactly this face (or this detail): same features, eyes, mouth, "
                       "hair, skin, jewellery. Take only the face from it; the place comes from the place image.")
        elif r in fiche:
            out.append(f"model sheet of {fiche[r]}: the face, hair, body and OUTFIT of this person, to reproduce exactly. "
                       "Take only the person from it; the place comes from the place image.")
        elif os.path.basename(r).endswith("_casting.png"):
            out.append("cast sheet: every labelled Character with face, hair, body and OUTFIT, to reproduce exactly. Take only "
                       "the people from it; the place comes from the place image.")
        elif r in lieux[:1]:
            out.append("THE PLACE of the shot: this exact room or location (walls, materials, colours, furniture, windows, "
                       "layout). The image is set HERE, nowhere else.")
        elif r in lieux:
            out.append("another view of THE PLACE of the shot.")
        elif r in (avant.get("image"), avant.get("image_fin")):
            out.append("the previous scene: same place, same light, same outfits.")
        elif r in photo:
            out.append(f"photo of {photo[r]}: the face and hair of this person.")
        else:
            out.append("")
    return out


def depart_est_photo(seq, i):
    """1.4.163 : l'image de départ du plan i est une vraie photo (ou une image de rush), pas une image composée par l'IA."""
    pl = seq["plans"][i]
    f = pl.get("image") or ""
    if not (f and os.path.exists(f)):
        return False
    nom = os.path.basename(f).lower()
    return not (nom.startswith(f"plan{i + 1:02d}_") or nom.startswith("plan") and "_depart" in nom)


def retoucher_depart_photo(seq, i, params, texte):
    """1.4.163 (Philippe, 19/12 : « sous Nano Banana 3 il ne refait que ce qu'on lui dit de refaire ») : la vraie photo de
    départ est retouchée, pas recomposée : tout reste (cadrage, visages, lumière) sauf ce qui est demandé ; les fiches des
    personnes du plan sont jointes, pour que celles qu'on ajoute aient leur vrai visage. Renvoie le chemin de la nouvelle
    image (l'ancienne reste dans « images_avant »)."""
    from . import ia
    pl = seq["plans"][i]
    photo = pl["image"]
    voulus = {n.lower() for n in (pl.get("entrent") or [])} | {n.lower() for n in visibles(seq, pl)}
    persos = [p for p in seq.get("personnages") or [] if p["nom"].lower() in voulus and p.get("planche")
              and os.path.exists(p["planche"]) and (p["nom"].lower() in texte.lower() or p["nom"].lower()
                                                    in {n.lower() for n in pl.get("entrent") or []})]
    refs = [photo] + [p["planche"] for p in persos][:6]
    legendes = ["THE REAL PHOTO TO EDIT"] + [f"reference sheet of {p['nom']}" for p in persos][:6]
    qui = (" The people added look exactly like their reference sheets: the same face, hair, body and outfit, at the right "
           "scale for their distance from the camera.") if persos else ""
    consigne = ("Edit Reference image 1, a real photo. Keep it exactly as it is: the same framing, the same people with the "
                "same faces, expressions and clothes, the same place, light and colours, the same sharpness. Change only "
                "this: " + _anglais(texte, True).rstrip(".") + "." + qui + " Photorealistic, seamless.")
    donnees = ia.generer_image_refs(params, consigne, refs, legendes=legendes)
    sortie = os.path.join(dossier(seq), f"plan{i + 1:02d}_depart_retouche_{int(time.time() * 1000) % 10 ** 9}.png")
    with open(sortie, "wb") as f:
        f.write(donnees)
    pl.setdefault("images_avant", []).append(photo)
    pl["image"] = sortie
    pl["fichier"] = ""
    return sortie


def image_depart(seq, i, params, moteur_image="gemini", precision=""):
    """Image de départ du plan i, composée à partir des images de référence (Gemini : personnages et lieu réunis ;
    IA de ce poste : image du lieu retravaillée). Renvoie le chemin, ou "" s'il n'y a rien pour la composer."""
    pl = seq["plans"][i]
    # 1.4.28 (Philippe, 01/12 : jupe de la fiche devenue pantalon) : la fiche est celle de la carte, quel que soit son nom
    # de fichier ; avant, on la reconnaissait à « planche_ » dans le nom, et celle de la bibliothèque (« planche.png ») était
    # écartée : seules les photos partaient, sans la tenue
    fiches = {p["planche"] for p in seq["personnages"] if p.get("planche") and os.path.exists(p["planche"])}
    # 1.4.34 : la fiche et le gros plan de chaque carte visible, pris à la carte elle-même (le gros plan passe désormais
    # avant la fiche dans les images jointes à la vidéo : on ne peut plus reconnaître la fiche à sa place)
    vus_bas = {n.lower() for n in visibles(seq, pl)}
    cartes_vues = [(f"Character {chr(65 + k)}", p) for k, p in enumerate(seq["personnages"]) if p["nom"].lower() in vus_bas]
    cartes_vues.sort(key=lambda x: x[1].get("genre") == "objet")
    rp = [(n, [p["planche"]]) for n, p in cartes_vues if p.get("planche") in fiches]
    portraits = [(n, gros_plans(p)[0]) for n, p in cartes_vues if gros_plans(p)]
    planches = [im[0] for _n, im in rp]
    # 1.4.25 (banc d'essai ; Philippe, 01/12 : plans 2 et 3 hors du Bureau Phimax) : le décor ne vient QUE du lieu ; avant,
    # les photos des personnes passaient avant lui et la limite de 4 images faisait sauter la planche du lieu
    li = lieu_du_plan(seq, pl)
    lieux = [x for x in ([li.get("planche")] if li else []) + list((li or {}).get("images") or [])
             if x and os.path.exists(x) and x not in planches]
    if len(planches) > 2:                            # 1.3.3 : toutes les fiches sur une seule image (voir casting)
        c = casting(rp, os.path.join(dossier(seq), f"plan{i + 1:02d}_casting.png"))
        planches = [c] if c else planches
    if not planches:                                 # pas de fiche : les images des personnes servent
        planches = [x for x in images_du_plan(seq, pl) if x not in lieux][:2]
    # les gros plans (visage, détail) prennent les places qui restent : fiches et lieu d'abord, comme avant
    # 1.4.52 : avec 8 images (Gemini récent), le gros plan de chacun part aussi quand les fiches sont réunies en casting
    from . import ia
    from .assistant_creation import compositeur
    composeur = compositeur(seq, params)
    place = ia.max_refs_image(params, composeur) if moteur_image == "gemini" else 4
    gp = [x for _n, x in portraits if x not in planches and x not in lieux] if (len(rp) <= 2 or place >= 8) else []
    refs = (planches[:3] + lieux[:1] + gp + planches[3:] + lieux[1:])[:place]
    etat = pl.get("etat_depart") or ""
    texte = consigne(seq, pl, params) + (
        (" THE IMAGE SHOWS THE VERY FIRST INSTANT of the shot, before anything described in Action has happened: "
         + _anglais(etat, True).rstrip(".") + ".") if etat else AVANT_L_ACTION) + (
        (" Precisely, at the start (this changes positions and poses only; the place, the faces and the outfits stay the same): "
         + _anglais(precision, True)) if precision else "")
    if lieux:                                        # 1.4.28 : une correction (« près de la porte ») faisait redessiner la pièce
        texte += (" The place reference image shows THE room or place of this shot: keep exactly its walls, materials, colours, "
                  "furniture, windows and layout; the whole image is set in this same room. If the framing must show a part that the "
                  "reference leaves out (a door, a corner), extend the SAME room in the same style.")
    if lieux and (rp or planches):                   # 1.4.29 (Philippe : « on réunit les choses, pas de notion de profondeur »)
        texte += (" Stage the people INSIDE the place like a film still, standing in it: correct scale against the furniture "
                  "and the doors at their distance from the camera, feet on the floor, coherent perspective, contact shadows, "
                  "the light of the place on them. The camera stands where Camera says; the people look where the Action makes them "
                  "look, at ease, like a candid film still.")
    if rp:
        texte += (" Outfits exactly as on the model sheets, full-body view: same garments (skirt stays a skirt, trousers stay "
                  "trousers), same colours, same shoes, same jewellery.")
    # ce qui est envoyé, pour le montrer sous l'image : on voit tout de suite si la fiche ou le lieu manquait
    vus = [p["nom"] for p in seq["personnages"] if p.get("planche") in planches or
           any(x in planches for x in p.get("images") or [])]
    if len(rp) > 2:
        vus = [p["nom"] for p in seq["personnages"] if p.get("planche") in fiches and p["nom"].lower() in
               {n.lower() for n in visibles(seq, pl)}]
    from .images_fiche import signature
    pl["depart_de"] = {p["nom"]: signature(p) for _n, p in cartes_vues if p.get("genre") != "objet"}      # 1.4.231
    pl["depart_envoye"] = vus + ([li["nom"]] if li and lieux else [])
    if seq.get("pas_a_pas"):                         # 1.4.27 : rien de ce que font les plans suivants n'est déjà arrivé
        suite = [(x.get("action") or "").strip() for x in seq["plans"][i + 1:i + 4] if (x.get("action") or "").strip()]
        if suite:
            texte += (" These moments come only LATER in the sequence; at this instant they are still ahead (objects still "
                      "closed, untouched, in their place; the people still standing or on their way): "
                      + " / ".join(_anglais(x, True) for x in suite) + ".")
    if i > 0 and seq.get("mode") == "scenes":        # même décor, même lumière que la scène d'avant
        avp = seq["plans"][i - 1]
        av = avp.get("image_fin") if avp.get("image_fin") and not avp.get("sans_fin") else avp.get("image")
        if av and os.path.exists(av) and av not in lieux and av not in planches:
            refs = (planches[:2] + lieux[:1] + [av] + gp + planches[2:] + lieux[1:])[:place]  # le lieu reste toujours
            texte += " Same place, same light and same outfits as the previous scene (the reference photo of the place)."
    sortie = os.path.join(dossier(seq), f"plan{i + 1:02d}_depart_{int(time.time() * 1000) % 10 ** 9}.png")
    if moteur_image == "gemini":
        if not refs:
            png = ia.generer_image(params, "First frame of this video shot, photorealistic still image: " + texte,
                                   format_=seq.get("format", "16:9"))
        else:
            png = ia.generer_image_refs(params, "Compose the first frame of this video shot as one photorealistic still image. "
                                                "Use the reference images for the people's appearance (a cast sheet shows several "
                                                "of them, each labelled with its Character letter: every one of them appears as "
                                                "drawn, EXACTLY ONCE) and the place; the people of the image are exactly the listed "
                                                "Characters, the place photos give only the place. " + texte, refs,
                                    format_=seq.get("format", "16:9"),
                                    legendes=_legendes(seq, refs, rp, lieux, i, dict((x, n) for n, x in portraits)),
                                    moteur=composeur)
        with open(sortie, "wb") as f:
            f.write(png)
        return sortie
    from . import creatif
    L, H = (512, 912) if seq.get("format") == "9:16" else (912, 512)
    init = next((r for r in refs if r in sum(((x.get("images") or []) for x in seq["lieux"]), [])), None)
    creatif.image(texte, sortie, params, largeur=L, hauteur=H, init=init, force=0.6)
    return sortie


# ------------------------------------------------------------------ 0.9.72 : personnage fidèle d'un plan à l'autre
CONSIGNE_PLANCHE = ("If the reference photo shows several people, draw ONLY the one person matching the description below. Character model sheet of EXACTLY that same person as in the reference images: same face, same hairstyle, same "
                    "body, same outfit. Four views side by side on a plain light grey background: front view, three-quarter view, "
                    "side profile, full body standing. Even soft studio light, photorealistic, sharp, clean plain picture. "
                    # 1.1.23 (Philippe, 23/11 23h38) : la photo ne montre souvent que le haut : l'IA complète la tenue
                    "If the reference photos show only part of the body, complete the rest of the outfit (trousers or skirt, shoes) "
                    "naturally, matching the visible clothes, the description and the scene; the face stays exactly the same (same features, eyes, nose, mouth, hair). {d}")

# 1.4.159 (Philippe, 19/12, d'après les fiches du court-métrage KAAMOS) : la fiche « format Muse » : une image, 3 cases (visage
# de face ; corps de face sans tête, pour ne pas doubler le visage ; dos entier), fond gris neutre uni, lumière plate sans
# aucune ombre. Tout est dit par l'affirmative (Philippe : « une IA ne comprend pas la négation »).
FICHE_MUSE_FOND = ("The background of all three panels is one flat 18% neutral grey field, the same value at every pixel from "
                   "corner to corner, a pure colour field around the figure. Completely flat, even, shadowless light from one "
                   "huge soft source at the camera with equal fill from left, right, above and below: both sides of the face "
                   "at exactly the same brightness, catalogue-flat, low contrast; form is read from bone structure, hair "
                   "strands and fabric folds. All shading stays on the subject and ends cleanly at its silhouette; the grey "
                   "field around it stays perfectly uniform. Skin and clothes at their true natural colours, matte velvety "
                   "skin with real pores and fine hair, real fabric weave. Even sharpness edge to edge, 50 mm lens, soft "
                   "natural film grain, a real photograph. All surfaces plain, the image free of lettering.")
CONSIGNE_PLANCHE_MUSE = (
    "A three-panel character reference sheet in one horizontal frame, three equal vertical panels side by side with a thin "
    "clean separation, the same person in the same outfit in all three. {qui}{d}\n"
    "LEFT PANEL: a tight chest-up face lock, the face filling the panel, the head square and level to the camera, both ears "
    "equally visible, the eyes straight into the lens, a neutral expression with relaxed closed lips; every facial plane at "
    "maximum detail.\n"
    "CENTER PANEL: the full body from the shoulders down to the shoes, seen straight from the front, shoulders and hips square "
    "and level, arms relaxed at the sides, feet parallel; the outfit worn by an invisible body with full volume and natural "
    "drape, the collar an empty dark opening, generous empty grey space above the shoulders, the figure at the scale of a "
    "normal full-body portrait.\n"
    "RIGHT PANEL: the full body from the top of the head down to the shoes, seen straight from behind, shoulders and hips "
    "square and level, arms at the sides, feet parallel.\n" + FICHE_MUSE_FOND)
CONSIGNE_OBJET_MUSE = (
    "A prop reference sheet for a film: ONE single object shown three times side by side at the same scale in one horizontal "
    "frame: on the left a straight front view, in the centre a three-quarter view, on the right a straight side profile; the "
    "object alone in the frame. {d}\n" + FICHE_MUSE_FOND.replace("the figure", "the object").replace("the face", "the object")
    .replace("Skin and clothes", "Materials").replace("matte velvety skin with real pores and fine hair, real fabric weave",
                                                       "real materials with their true wear"))


def format_fiche(seq, p, params=None):
    """« muse » si la fiche doit être au format Muse (moteur de la création, ou demandé pour cette fiche), sinon ""."""
    # 1.4.164 (Philippe, 20/12 : « les modèles sans tête, pas bon ; l'histoire d'avant, avec corps et gros plan, il suffit de
    # nommer les images ») : l'ancien format pour tous les moteurs ; le format Muse ne sert plus que s'il est demandé
    return "muse" if p.get("format_fiche") == "muse" else ""


PRIX_PLANCHE_SECOURS = 0.04      # Seedream 4.5 Edit (fal.ai), relevé le 23/11/2026


def planche_secours(params, consigne, refs):
    """1.1.23 (choix de Philippe, 23/11 23h40) : Gemini refuse souvent de redessiner un vrai visage ; Seedream 4.5 (fal.ai),
    qui accepte les photos de référence, fait alors la fiche. Octets de l'image."""
    from . import generateurs_video as GV
    cle = GV.clef(params, "fal")
    if not cle:
        raise ValueError(_("Pas de clef fal.ai pour la fiche de secours (Préférences › IA › Connecter une IA)."))
    urls = [GV.televerser(cle, GV.assez_grande(i)) for i in refs[:4]]
    res = GV.demande_fal(cle, REG.modele("image_seedream", params),
                         {"prompt": consigne, "image_urls": urls, "image_size": {"width": 2560, "height": 1440}, "num_images": 1})
    url = next((x.get("url") for x in res.get("images") or [] if isinstance(x, dict) and x.get("url")), None)
    if not url:
        raise ValueError(_("Seedream n'a pas rendu de fiche : {r}", r=str(res)[:200]))
    import urllib.request
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "PhilCut"}), timeout=180) as r:
        donnees = r.read()
    try:
        from .credit_ia import noter_depense
        noter_depense("fal", PRIX_PLANCHE_SECOURS)
    except Exception:      # noqa: BLE001
        pass
    return donnees


def personnes_sans_fiche(seq):
    """1.1.23 : les personnes (pas les objets) vues dans au moins un plan à faire, sans fiche : la vidéo ne part pas sans elles
    (choix de Philippe : une vraie photo seule ne donne ni le profil ni la tenue entière)."""
    noms = set()
    for pl in seq["plans"]:
        if pl.get("fichier") and os.path.exists(pl["fichier"]):
            continue
        noms |= {n.lower() for n in visibles(seq, pl)}
    return [p["nom"] for p in seq["personnages"] if p["nom"].lower() in noms and p.get("genre") != "objet"
            and not (p.get("planche") and os.path.exists(p["planche"]))]


def planche_lieu(seq, li, params):
    """Planche d'un lieu (0.9.88) : quatre vues du même endroit, même lumière (large, côté, vers l'entrée, détail), d'après ses
    photos (réel, ou inspiré) ou sa description (inventé). Elle sert de décor aux images clefs."""
    from . import ia
    mode = li.get("mode") or ("reel" if li.get("images") else "invente")
    refs = [i for i in li.get("images") or [] if os.path.exists(i)] if mode != "invente" else []
    d = li.get("en") or _anglais((li.get("description") or "").strip(), True)
    if not refs and not d:
        raise ValueError(_("Ajoutez d'abord une photo ou une description du lieu « {n} ».", n=li.get("nom") or "?"))
    base = ("Location reference sheet: the SAME place shown in four views in a 2x2 grid: wide establishing view, view from "
            "the side, view toward the entrance or exit, close detail of materials. Same light and time of day in all four, "
            "photorealistic, the empty place, clean plain picture. ")
    if refs and mode == "reel":
        png = ia.generer_image_refs(params, base + "Exactly the place of the reference photos: same layout, furniture, materials, "
                                    "colours and light. " + d, refs[:4])
    elif refs:
        png = ia.generer_image_refs(params, base + "A place INSPIRED by the reference photos (same mood and style, new place) : " + d,
                                    refs[:4])
    else:
        png = ia.generer_image(params, base + "An invented place: " + d)
    sortie = os.path.join(dossier(seq), "lieu_" + re.sub(r"[^\w-]+", "_", li.get("nom") or "lieu")[:30] + ".png")
    with open(sortie, "wb") as f:
        f.write(png)
    li["planche"] = sortie
    return sortie


SOUS_LES_PIEDS = " A purely photographic, wordless picture: below the feet, only the bare plain floor continues to the edge."


def planche_personnage(seq, p, params):
    """Fiche du personnage (0.9.72) : une planche face, trois quarts, profil, en pied, d'après ses images (Gemini). Une image
    se contrôle bien mieux qu'une vidéo : c'est elle que le moteur « Référence » garde ensuite à l'identique."""
    from . import ia, images_fiche
    mode = p.get("mode") or ("reel" if p.get("images") else "invente")
    refs = [i for i in p.get("images") or [] if os.path.exists(i)] if mode != "invente" else []
    avant, avait_fiche = gros_plans(p), bool(p.get("planche") and os.path.exists(p["planche"]))
    # 1.4.231 (Philippe, 30/12) : un personnage inventé dont seule la tenue change garde son visage, celui de sa fiche actuelle
    garde_visage = ""
    if mode == "invente" and p.get("genre") != "objet":
        garde_visage = p.get("visage_de") or (p["planche"] if avait_fiche and not _tenue_de_la_fiche(p) else "")
        garde_visage = garde_visage if garde_visage and os.path.exists(garde_visage) else ""
        refs = [garde_visage] if garde_visage else []
    d = p.get("en") or _anglais((p.get("description") or "").strip(), True)      # 0.9.89 : mots anglais du catalogue
    if not refs and not d:
        raise ValueError(_("Ajoutez d'abord une image ou une description du personnage « {n} ».", n=p.get("nom") or "?"))
    allure = jeu_du_style(p.get("style", ""), params)       # « à la manière de » : une allure, jamais un visage
    if allure and not refs:
        d = "; ".join(x for x in (d, allure) if x)
    tenue = p.get("tenue") or {}                            # 0.9.88 : la tenue choisie remplace celle des photos
    t_en = tenue.get("en") or _anglais(tenue.get("description", ""), True)
    t_img = tenue.get("image") if tenue.get("image") and os.path.exists(tenue.get("image")) else ""
    if t_en:
        d = "; ".join(x for x in (d, "OUTFIT to wear (replaces the clothes of the photos and of the description): " + t_en +
                                  (", exactly as in the last reference images (outfit, jewellery, shoes)" if t_img else "")) if x)
    if t_img:
        from .harmoniser import _details_tenue
        plus = _details_tenue(params, tenue)[1:]            # 1.4.224 : bijoux, chaussures et lunettes de près, si la tenue a été harmonisée
        # 1.4.231 (Philippe, 30/12 : « la photo jeune n'est pas envoyée ») : trois photos seulement partaient ; toutes celles qui tiennent
        refs = refs[:max(3, ia.max_refs_image(params) - 1 - len(plus))] + [t_img] + plus
    if mode == "inspire" and refs and p.get("genre") != "objet":
        d = ("A person who LOOKS LIKE the person in the reference photos (same face and features, recognisable), adapted as "
             "described: " + d + ". Where the description differs from the photos (age, hair, marks on the skin, build), the DESCRIPTION "
             "wins") if d else "A person who looks like the person in the reference photos"
    # 1.4.231 : l'image de la tenue comptait comme une photo : « exactement cette personne » au lieu d'un visage inventé
    tenue_seule = mode == "invente" and p.get("genre") != "objet" and bool(refs) and not garde_visage
    muse = format_fiche(seq, p, params) == "muse"
    if muse and p.get("genre") == "objet":
        consigne_objet = CONSIGNE_OBJET_MUSE.format(d=d.rstrip(".") + ".")
        png = ia.generer_image_refs(params, "The object of the reference image. " + consigne_objet, refs) \
            if refs else ia.generer_image(params, consigne_objet)
    elif muse:
        qui = ("The person is exactly the person of the reference images: the same face, bone structure, eyes, nose, "
               "mouth, hair, skin and build. If a reference shows several people, the sheet shows only the person matching "
               "the description. Where a photo shows only part of the body, the rest of the outfit continues it naturally. "
               if refs and not tenue_seule else "An invented person, a real and particular face. " +
               ("The reference images show only the OUTFIT to wear. " if tenue_seule else ""))
        consigne = CONSIGNE_PLANCHE_MUSE.format(qui=qui, d=("Description: " + d.rstrip(".") + ".") if d else "")
        try:
            png = ia.generer_image_refs(params, consigne, refs) if refs else ia.generer_image(params, consigne)
        except ia.ErreurIA as e:
            if not refs or getattr(e, "delai", False) or "injoignable" in str(e) or "timed out" in str(e) \
                    or not params.get("clef_fal"):
                raise
            png = planche_secours(params, consigne, refs)
    elif p.get("genre") == "objet":                            # 0.9.79 : un objet qui revient (véhicule…) a aussi sa fiche
        consigne_objet = ("Reference sheet of ONE object: " + d + ". Four views side by side on a plain light grey background: "
                          "front, three-quarter, side, rear. Even soft studio light, photorealistic, sharp, the object alone, plain "
                          "unbranded surfaces.")
        png = ia.generer_image_refs(params, "Only the object described, as seen in the reference image. " + consigne_objet, refs) \
            if refs else ia.generer_image(params, consigne_objet)
    elif tenue_seule:
        png = ia.generer_image_refs(params, "Character model sheet of an INVENTED person (a new, unknown face): " + d + ". The reference images "
                                    "show only the OUTFIT to wear, exactly as it is; the face, the hair and the body come from the description "
                                    "alone. Four views side by side on a plain light grey background: front view, three-quarter view, side "
                                    "profile, full body standing. Even soft studio light, photorealistic, sharp, clean plain picture." +
                                    SOUS_LES_PIEDS, refs)
    elif refs:
        consigne = CONSIGNE_PLANCHE.format(d=("Description: " + d) if d else "") + SOUS_LES_PIEDS
        try:
            png = ia.generer_image_refs(params, consigne, refs)
        except ia.ErreurIA as e:
            # 1.1.23 : Gemini a refusé (vrai visage, IMAGE_OTHER…) : Seedream en secours, si une clef fal.ai existe
            if getattr(e, "delai", False) or "injoignable" in str(e) or "timed out" in str(e) or not params.get("clef_fal"):
                raise
            from .journal import ecrire
            ecrire("assistant", f"fiche de « {p.get('nom')} » : Gemini a refusé ({e}), Seedream en secours")
            png = planche_secours(params, consigne, refs)
    else:                                   # 0.9.77 : personnage inventé (le chauffeur) : sa fiche le fixe pour tous les plans
        png = ia.generer_image(params, "Character model sheet of an INVENTED person (a new, unknown face): " + d +
                               ". Four views side by side on a plain light grey background: front view, three-quarter view, side "
                               "profile, full body standing. Even soft studio light, photorealistic, sharp, clean plain picture." + SOUS_LES_PIEDS)
    sortie = os.path.join(dossier(seq), "planche_" + re.sub(r"[^\w-]+", "_", p.get("nom") or "perso")[:30] + ".png")
    with open(sortie, "wb") as f:
        f.write(png)
    try:                                                    # 1.4.227 : « FRONT VIEW », « BACK VIEW » écrits sous les vues
        from .mots_fiche import effacer
        effacer(sortie)
    except Exception:      # noqa: BLE001 : la fiche est payée, elle reste telle quelle
        pass
    p["planche"] = sortie
    p["planche_tenue"] = tenue.get("id", "")           # 0.9.88 : une autre tenue demandera une nouvelle fiche
    p["planche_format"] = "muse" if muse else ""
    p.pop("visage_de", None)
    if mode in images_fiche.NEUFS and p.get("genre") != "objet" and not garde_visage and (mode == "invente" or avait_fiche):
        images_fiche.fiche_refaite(p, avant)
    return sortie


def fiches_a_refaire_muse(seq):
    """Les personnes et objets dont la fiche existe mais n'est pas au format Muse."""
    return [p for p in seq.get("personnages") or [] if p.get("planche") and os.path.exists(p["planche"])
            and p.get("planche_format") != "muse"
            and ([x for x in p.get("images") or [] if os.path.exists(x)] or (p.get("description") or "").strip())]


def refaire_fiches_muse(seq, params, progression=None, arret=lambda: False, en_meme_temps=4):
    """1.4.159 : refait au format Muse les fiches faites avant ; l'ancienne fiche reste à côté (« _avant_muse »).
    1.4.163 (Philippe, 19/12 : « 11 min pour refaire les fiches, étrange et long », barre bloquée à 0 %) : les fiches sont
    faites en même temps (4 au plus), la barre dit fiche par fiche ce qui est fini et ce qui est en cours, et le temps de
    chacune est noté au journal."""
    import shutil, threading, time as _t
    from concurrent.futures import ThreadPoolExecutor, as_completed
    from .journal import ecrire
    liste = fiches_a_refaire_muse(seq)
    if not liste:
        return 0
    verrou = threading.Lock()
    etat = {"faites": [], "en_cours": [], "t0": _t.monotonic()}

    def dire():
        if not progression:
            return
        n = len(liste)
        texte = _("Fiches au format Muse : {f} sur {n} faites", f=len(etat["faites"]), n=n)
        if etat["en_cours"]:
            texte += " — " + _("en cours : {l}", l=", ".join(etat["en_cours"][:4]))
        texte += f" ({int(_t.monotonic() - etat['t0'])} s)"
        progression(min(0.99, (len(etat["faites"]) + 0.15 * len(etat["en_cours"])) / n), texte)

    def une(p):
        if arret():
            raise InterruptedError()
        with verrou:
            etat["en_cours"].append(p["nom"])
            dire()
        t0 = _t.monotonic()
        vieux = p["planche"]
        garde = os.path.splitext(vieux)[0] + "_avant_muse" + os.path.splitext(vieux)[1]
        shutil.copy2(vieux, garde)
        p.setdefault("planches_avant", []).append(garde)
        p["format_fiche"] = "muse"
        try:
            planche_personnage(seq, p, params)
        finally:
            with verrou:
                etat["en_cours"].remove(p["nom"])
        ecrire("assistant", f"fiche Muse de « {p['nom']} » : {_t.monotonic() - t0:.0f} s")
        with verrou:
            etat["faites"].append(p["nom"])
            dire()

    dire()
    with ThreadPoolExecutor(max_workers=max(1, min(int(en_meme_temps), len(liste)))) as ex:
        travaux = [ex.submit(une, p) for p in liste]
        erreur = None
        for f in as_completed(travaux):
            try:
                f.result()
            except Exception as e:      # noqa: BLE001 : les autres fiches continuent ; la première erreur est rendue
                erreur = erreur or e
    if erreur is not None:
        raise erreur
    progression and progression(1.0, "")
    return len(liste)


def fiches_autre_format(seq, params, moteur_video):
    """1.4.163 (Philippe, 19/12 : « quand on change de moteur vidéo, reposer la question de relancer ») : les fiches qui ne sont
    pas au format du moteur `moteur_video` (Muse : trois cases ; les autres : l'ancien format). [(personne, gratuit)] : gratuit
    quand l'ancienne fiche au bon format est gardée à côté et se remet telle quelle."""
    vers_muse = False                      # 1.4.164 : l'ancien format pour tous les moteurs
    out = []
    for p in seq.get("personnages") or []:
        if not (p.get("planche") and os.path.exists(p["planche"])):
            continue
        muse = p.get("planche_format") == "muse"
        if vers_muse and not muse:
            out.append((p, False))
        elif not vers_muse and muse:
            avant = [x for x in p.get("planches_avant") or [] if x.endswith(("_avant_muse.png", "_avant_muse.jpg"))
                     and os.path.exists(x)]
            out.append((p, bool(avant)))
    return out


def fiches_au_format(seq, params, moteur_video, progression=None, arret=lambda: False):
    """Met les fiches au format du moteur : vers Muse, refaites (en même temps) ; vers un autre moteur, l'ancienne fiche
    gardée est remise (gratuit), sinon refaite à l'ancien format. Renvoie le nombre de fiches payées."""
    import shutil
    payees = 0
    liste = fiches_autre_format(seq, params, moteur_video)
    for k, (p, gratuit) in enumerate(liste):
        if arret():
            raise InterruptedError()
        progression and progression(k / max(1, len(liste)), _("Fiche de « {n} » à l'ancien format", n=p["nom"]))
        p["format_fiche"] = ""
        actuelle = p["planche"]
        garde_muse = os.path.splitext(actuelle)[0] + "_muse" + os.path.splitext(actuelle)[1]
        shutil.copy2(actuelle, garde_muse)
        p.setdefault("planches_avant", []).append(garde_muse)
        avant = [x for x in p.get("planches_avant") or [] if x.endswith(("_avant_muse.png", "_avant_muse.jpg"))
                 and os.path.exists(x)]
        if gratuit and avant:
            shutil.copy2(avant[-1], actuelle)
            p["planche_format"] = ""
        else:
            planche_personnage(seq, p, params)
            payees += 1
    progression and progression(1.0, "")
    return payees


_GROUPE = re.compile(r"(?i)\b(?:les deux|les trois|deux|trois|couple|groupe|elles|ils|both|two|three|group|everyone)\b")


def groupes_suspects(seq):
    """Personnages qui semblent être plusieurs personnes (« Les deux ») : un élément du moteur = une seule personne,
    sinon les visages se mélangent."""
    return [p["nom"] for p in seq["personnages"] if _GROUPE.search(p.get("nom") or "")]


def sans_planche(seq, indices):
    """Personnages présents dans ces plans, avec des images, mais sans planche encore."""
    noms = {n.lower() for i in indices for n in (seq["plans"][i].get("personnages") or [x["nom"] for x in seq["personnages"]])}
    return [p for p in seq["personnages"] if p["nom"].lower() in noms and not (p.get("planche") and os.path.exists(p["planche"])
                                                                             and _tenue_de_la_fiche(p))
            and ([x for x in p.get("images") or [] if os.path.exists(x)] or (p.get("description") or "").strip())]


def _tenue_de_la_fiche(p):
    """La fiche a-t-elle été faite avec la tenue demandée maintenant ? (une fiche sans tenue choisie reste bonne)"""
    voulue = (p.get("tenue") or {}).get("id", "")
    return not voulue or voulue == p.get("planche_tenue", "")


def planches_manquantes(seq, pl, params, moteur_video):
    """Avant un plan au moteur « Référence » : la planche des personnages qui n'en ont pas encore (si demandé, clef Gemini)."""
    if moteur_video in ("locale", "flow") or not (seq.get("image_fin_auto", True) and params.get("clef_gemini")):
        return
    from . import generateurs_video as GV
    if not (GV.modele(moteur_video, params) or {}).get("references"):
        return
    k = seq["plans"].index(pl)
    for p in sans_planche(seq, [k]):
        planche_personnage(seq, p, params)


def _photo_de_groupe(seq, chemin):
    """L'image est-elle partagée par plusieurs personnages (photo de groupe d'où sortent les découpes) ?"""
    return sum(1 for p in seq["personnages"] if chemin in (p.get("images") or [])) > 1


IMAGES_EXT = (".png", ".jpg", ".jpeg", ".webp")


def gros_plans(p):
    """1.4.34 (Philippe, 02/12 : « des gros plans, des photos figées, pour que l'IA ne change rien ») : les gros plans d'une
    carte (visage d'une personne, détail d'un objet, point particulier d'un lieu) : ceux de la carte, puis ceux rangés dans
    la bibliothèque à côté de sa fiche (toujours à jour, même ajoutés après le choix de la carte)."""
    from .images_fiche import ecartes, fiche_json
    cote = ecartes(p, fiche_json(p))                         # 1.4.231 : ceux d'une ancienne fiche restent de côté
    out = [x for x in p.get("gros_plans") or [] if x and os.path.exists(x)]
    for ref in [p.get("planche")] + list(p.get("images") or []):
        d = os.path.dirname(ref or "")
        if d and os.path.isfile(os.path.join(d, "fiche.json")):
            try:
                ici = [n for n in sorted(os.listdir(d)) if n.startswith("gros_plan") and n.lower().endswith(IMAGES_EXT)
                       and not n.endswith(("_512.png", "_cadre.png")) and os.path.join(d, n) not in cote]      # 1.4.225 : copies d'envoi laissées là par les versions d'avant
                from .harmoniser import ROLE
                video = [n for n in ici if n.startswith(ROLE)]      # 1.4.224 : harmonisées, elles partent à la place des autres
                if video:
                    out = [x for x in out if os.path.dirname(x) != d]
                out += [os.path.join(d, n) for n in video or ici]
            except OSError:
                pass
            break
    return [x for x in dict.fromkeys(out) if x not in cote]


def limite_references(m, avec_image=True):
    """Ce qu'un moteur vidéo accepte comme images jointes : None (seulement l'image de départ), ou
    {"genre": "elements", "max": cartes, "par": images par carte} ou {"genre": "images", "max": images}."""
    m = m or {}
    if m.get("ref_images"):
        return {"genre": "images", "max": int(m.get("max_images", 10)) - (1 if avec_image else 0)}
    if m.get("references"):
        mx = int(m.get("max_elements", 4))
        if avec_image:
            mx = min(mx, int(m.get("max_elements_images", 3)))
        return {"genre": "elements", "max": mx, "par": 4}
    return None


def _images_une_a_une(seq):
    """Le moteur de la création reçoit-il des images une à une (et non quelques « éléments » comptés, comme Kling O3) ?"""
    from . import generateurs_video as GV
    m = seq.get("moteur")
    return bool(m and m not in ("locale", "flow") and (GV.modele(m) or {}).get("ref_images"))


def references_proposees(seq, pl, avec_image=True):
    """Tout ce qu'on peut joindre au plan pour que rien ne change, dans l'ordre d'utilité :
    [{"carte", "label" (Character A…), "role" (gros_plan, fiche, photo, lieu), "image", "objet", "propose"}].
    « propose » : ce que PhilCut joint si l'utilisateur ne choisit pas. Les personnes d'abord ; le gros plan du visage avant
    la fiche (sur la fiche à quatre vues en pied, le visage est minuscule) ; un objet et le lieu ne sont proposés que sans
    image de départ (ils y sont déjà ; leur fiche à plusieurs vues était recopiée telle quelle par le moteur)."""
    from . import images_fiche
    out = []
    noms = [n.lower() for n in visibles(seq, pl)]
    for k, p in enumerate(seq["personnages"]):
        if p["nom"].lower() not in noms:
            continue
        objet = p.get("genre") == "objet"
        label = f"Character {chr(65 + k)}"
        autres = [i for i in p.get("images") or [] if os.path.exists(i)]
        if p.get("decoupe") and os.path.exists(p["decoupe"]):
            autres = [p["decoupe"]] + [i for i in autres if i != p["decoupe"] and i != p.get("image_source")
                                       and not _photo_de_groupe(seq, i)]
        gp = gros_plans(p)
        suite = [("gros_plan", x) for x in gp]
        if p.get("planche") and os.path.exists(p["planche"]):
            suite.append(("fiche", p["planche"]))
        suite += [("photo", x) for x in autres if x not in gp and x != p.get("planche")]
        a_part = images_fiche.photos_a_part(p)                  # 1.4.231 : un visage inventé n'envoie jamais ses photos de lui-même
        for rang, (role, image) in enumerate(dict.fromkeys(suite)):
            out.append({"carte": p["nom"], "label": label, "role": role, "image": image, "objet": objet,
                        "propose": rang < 4 and not (objet and avec_image) and not (a_part and role == "photo")})
        out += [{"carte": p["nom"], "label": label, "role": "avant", "image": x, "objet": objet, "propose": False}
                for x in sorted(images_fiche.ecartes(p)) if os.path.exists(x)]
    out.sort(key=lambda x: x["objet"])
    li = lieu_du_plan(seq, pl)
    if li:
        vues = ([li["planche"]] if li.get("planche") and os.path.exists(li["planche"]) else []) + [
            i for i in li.get("images") or [] if os.path.exists(i)]
        # 1.4.231 (Philippe, 30/12 : « le lieu coché d'office, je veux bien, je pensais que ça l'était ») : une vue du lieu part, pour un
        # moteur qui reçoit des images une à une (Muse, Seedance). Une vraie vue d'abord : la planche à quatre vues a été recopiée
        # telle quelle par un moteur (1.4.34) ; elle ne part que s'il n'y a rien d'autre
        toutes = list(dict.fromkeys(gros_plans(li) + vues))
        simples = [x for x in toutes if x != li.get("planche")]
        d_office = (simples or toutes)[:1] if _images_une_a_une(seq) else []
        for image in toutes:
            out.append({"carte": li["nom"], "label": "The place", "role": "lieu", "image": image, "objet": True,
                        "propose": image in d_office})
    # 1.4.228 (Philippe, 28/12 : « le bureau a changé, j'aurais pu imposer le bureau ») : sans photo du lieu, le début du plan 1 le montre
    plans = seq.get("plans") or []
    k = next((n for n, x in enumerate(plans) if x is pl), 0)
    deja = {x["image"] for x in out} | {pl.get("image")}
    for av in plans[:k]:
        im = av.get("image")
        if im and im not in deja and os.path.exists(im) and (lieu_du_plan(seq, av) or {}).get("nom") == (li or {}).get("nom"):
            out.append({"carte": (li or {}).get("nom") or _("Le lieu, vu au plan {n}", n=plans.index(av) + 1), "label": "The place", "role": "lieu",
                        "image": im, "objet": True, "propose": False})      # des gens y sont : seulement si on la coche
            break
    # 1.4.245 : les images du film (faites ou prises pour cette vidéo), rangées d'après le texte
    from . import images_film as IF
    for e in IF.du_plan(seq, pl):
        if not e.get("carte"):                       # celle d'une carte est déjà partie avec sa fiche
            out.append({"carte": e["nom"], "label": IF.etiquette(e), "role": "film", "image": e["image"], "objet": True, "propose": True})
    return out


def references_dans_la_limite(seq, pl, limite, choix, avec_image=True):
    """(oui, pourquoi pas) : les images cochées tiennent-elles dans ce que le moteur accepte ?"""
    if not limite:
        return True, ""
    prop = [x for x in references_proposees(seq, pl, avec_image) if x["image"] in (choix or [])]
    if limite["genre"] == "images":
        if len(prop) > limite["max"]:
            return False, _("Ce moteur reçoit au plus {m} images jointes : {n} sont cochées.", m=limite["max"], n=len(prop))
        return True, ""
    cartes = {}
    for x in prop:
        cartes.setdefault(x["carte"], []).append(x)
    if len(cartes) > limite["max"]:
        return False, _("Ce moteur reçoit au plus {m} personnes, objets ou lieux à la fois : {n} sont cochés ({l}).",
                        m=limite["max"], n=len(cartes), l=", ".join(cartes))
    trop = [c for c, xs in cartes.items() if len(xs) > limite["par"]]
    if trop:
        return False, _("Au plus {m} images pour « {c} ».", m=limite["par"], c=trop[0])
    return True, ""


def references_du_plan(seq, pl, sans_objets=False):
    """1.4.34 : ce que l'utilisateur a coché dans « Images jointes… » (pl["refs"]) fait foi ; sinon la proposition de PhilCut."""
    prop = references_proposees(seq, pl, avec_image=sans_objets)
    choix = pl.get("refs")
    if isinstance(choix, list):
        gardees = [x for x in prop if x["image"] in choix]
    else:
        gardees = [x for x in prop if x["propose"]]
    out = {}
    for x in gardees:
        out.setdefault(x["label"], []).append(x["image"])
    return [(label, images[:4]) for label, images in out.items()]


def references_pour_grok(seq, i, refs, avec_depart):
    """1.4.54 (conseil de Grok, 06/12 : « mets tes photos en références ; pas besoin de remettre la femme si elle est déjà très
    bien sur l'image de départ ») : avec une image de départ, les personnes qui ENTRENT dans le plan passent d'abord, avec
    toutes leurs images ; celles déjà sur l'image de départ gardent une seule image (leur gros plan), sauf si l'utilisateur
    a choisi lui-même les images jointes."""
    if not avec_depart or i <= 0:
        return refs
    from . import pas_a_pas as PAP
    rangs = {p["nom"].lower(): k for k, p in enumerate(seq["personnages"])}
    entrent = {f"Character {chr(65 + rangs[n.lower()])}" for n in PAP.revenants(seq, i) if n.lower() in rangs}
    choisi = isinstance(seq["plans"][i].get("refs"), list)
    devant = [(l, im) for l, im in refs if l in entrent]
    autres = [(l, im if choisi else im[:1]) for l, im in refs if l not in entrent]
    return devant + autres


def derniere_image(video, sortie):
    """La dernière image exacte d'une vidéo : le plan suivant démarre dessus (raccord parfait)."""
    from . import moteur
    moteur.lancer(["-y", "-sseof", "-1", "-i", video, "-update", "1", "-q:v", "2", sortie])     # chaque image écrase la précédente : reste la dernière
    if not os.path.exists(sortie):
        moteur.lancer(["-y", "-i", video, "-update", "1", "-q:v", "2", sortie])
    return sortie if os.path.exists(sortie) else ""


def depart_enchaine(seq, i):
    """Image de départ du plan i prise à la fin du plan i-1 déjà fabriqué, si l'enchaînement est demandé (par défaut)."""
    if i <= 0 or not seq["plans"][i].get("enchainer", True):
        return ""
    av = seq["plans"][i - 1]
    if av.get("image_fin") and os.path.exists(av["image_fin"]) and not av.get("sans_fin") and seq.get("ancrer_visages", True):
        return av["image_fin"]            # 0.9.77 : image propre, visages d'après la fiche ; la vidéo y est arrivée
    f = av.get("fichier")
    if not (f and os.path.exists(f)):
        return ""
    return derniere_image(f, os.path.join(dossier(seq), f"plan{i + 1:02d}_depart_enchaine.png"))


def forme_image(chemin):
    """1.4.6 : "16:9", "9:16" ou "1:1" d'après la taille de l'image ; "" si elle ne se lit pas."""
    try:
        from PIL import Image
        with Image.open(chemin) as im:
            L, H = im.size
    except Exception:                                # noqa: BLE001
        return ""
    return "16:9" if L > H * 1.15 else "9:16" if H > L * 1.15 else "1:1"


def format_des_rushes(seq):
    """1.4.6 (Philippe, 29/11 : les rushes en paysage, les images préparées en portrait car le projet était en 9:16) :
    la forme des images réelles de la séquence, "" s'il n'y en a pas."""
    r = seq.get("raccord") or {}
    for c in (seq.get("image_rush"), r.get("image_debut"), r.get("image_fin")):
        if c and os.path.exists(c):
            f = forme_image(c)
            if f in ("16:9", "9:16"):
                return f
    return ""


def retirer_hors_format(seq):
    """Les images préparées qui n'ont pas la forme de la séquence sont mises de côté (fichiers gardés) : « Préparer les
    images » les refait. Les images réelles des rushes ne sont jamais touchées. Rend le nombre d'images retirées."""
    fmt = seq.get("format", "16:9")
    reelles = {v for v in (seq.get("raccord") or {}).values() if isinstance(v, str)} | {seq.get("image_rush")}
    n = 0
    for pl in seq.get("plans") or []:
        for k in ("image", "image_fin"):
            c = pl.get(k)
            if c and c not in reelles and not (k == "image_fin" and pl.get("fin_reelle")) and os.path.exists(c) \
                    and forme_image(c) not in ("", fmt):
                pl[k] = ""
                n += 1
    return n


def image_connue_avant(seq, i):
    """La dernière image réelle ou validée avant la fin du plan i : son départ, sinon l'image clef précédente, sinon la
    première image du plan 1 (0.9.87 : base d'une image clef quand le plan part de la vidéo d'avant, pas encore faite)."""
    for k in range(i, -1, -1):
        pl = seq["plans"][k]
        if k < i and pl.get("image_fin") and os.path.exists(pl["image_fin"]) and not pl.get("sans_fin"):
            return pl["image_fin"]
        if pl.get("image") and os.path.exists(pl["image"]):
            return pl["image"]
    return ""


def casting(refs_plan, sortie, hauteur=640):
    """1.3.3 (Philippe, 25/11 21h20 : l'hôtesse devenait un agent de piste) : le moteur d'images ne prend que quelques images
    de référence ; au-delà de trois personnes, les dernières fiches étaient laissées de côté et l'IA copiait une personne de
    la photo du lieu. Toutes les fiches des personnes du plan tiennent donc sur UNE image, chacune marquée « Character X »
    comme dans la consigne."""
    from PySide6.QtGui import QImage, QPainter, QColor, QFont
    from PySide6.QtCore import Qt, QRectF
    cases = []
    for nom, imgs in refs_plan:
        q = QImage(imgs[0]) if imgs else QImage()
        if not q.isNull():
            cases.append((nom, q.scaledToHeight(hauteur, Qt.SmoothTransformation)))
    if not cases:
        return ""
    bande = int(hauteur * 0.09)
    L = sum(q.width() for _n, q in cases) + 12 * (len(cases) + 1)
    planche = QImage(L, hauteur + bande + 24, QImage.Format_RGB32)
    planche.fill(QColor("#ffffff"))
    p = QPainter(planche)
    f = QFont()
    f.setPixelSize(int(bande * 0.7))
    f.setBold(True)
    p.setFont(f)
    p.setPen(QColor("#000000"))
    x = 12
    for nom, q in cases:
        p.drawImage(x, 12, q)
        p.drawText(QRectF(x, 12 + hauteur, q.width(), bande), Qt.AlignCenter, nom)
        x += q.width() + 12
    p.end()
    planche.save(sortie)
    return sortie


def image_arrivee(seq, i, params, depart=None, precision=""):
    """Image d'arrivée du plan i (0.9.72) : la pose quand l'action est finie, composée d'après l'image de départ et les
    références. Le moteur doit la rejoindre : il ne peut plus faire traverser la table ni changer de visage en route."""
    precision = precision or seq["plans"][i].get("precision_fin", "")      # 0.9.98 : correction d'une image clef
    from . import ia
    pl = seq["plans"][i]
    rp = references_du_plan(seq, pl)
    fiches = [x for _n, im in rp for x in im[:1]]
    if not (depart and os.path.exists(depart)):
        depart = image_connue_avant(seq, i)          # 0.9.87 : image clef : la dernière image réelle connue sert de décor
    li = lieu_du_plan(seq, pl)                       # 1.4.25 : le décor ne vient que du lieu (pas des photos des personnes)
    lieux = [x for x in ([li.get("planche")] if li else []) + list((li or {}).get("images") or [])
             if x and os.path.exists(x) and x not in fiches and x != depart]
    fin = (seq.get("raccord") or {}).get("image_fin")
    if len(fiches) > 2:                              # 1.3.3 : toutes les fiches sur une seule image, aucune n'est perdue
        planche = casting(rp, os.path.join(dossier(seq), f"plan{i + 1:02d}_casting.png"))
        fiches = [planche] if planche else fiches[:3]
    refs = fiches[:3] + ([depart] if depart and os.path.exists(depart) else []) + lieux[:1]
    if fin and os.path.exists(fin) and fin not in refs and i < len(seq["plans"]) - 1:
        refs.append(fin)                             # relier deux rushes : tenues et lumière de l'image d'après
    action = consigne(seq, pl, params)
    fmt = seq.get("format", "16:9")                  # 1.3.9 : format imposé
    png = (ia.generer_image_refs if refs else lambda prm, c, r=None, format_=None: ia.generer_image(prm, c, format_=format_))(
        params, "KEY IMAGE of a video sequence: the exact state of the scene at the END of this shot, action completely finished "
                "(final pose, physically plausible). The first reference images are the character and object sheets (a cast sheet "
                "shows several of them side by side, each labelled with its Character letter): every face, hairstyle, outfit and "
                "object must match them exactly, and every character of the shot must appear as on the sheets. The people of the "
                "image are exactly the characters of the story; the place photos give only the place (their staff and "
                "passers-by stay out). The next reference images are REAL photos of the place: keep "
                "their decor, materials, light and lens exactly; the camera framing follows the Camera line (it may move, widen or "
                "come closer). People are where the story says at that moment: whoever got into a vehicle or left is out of the frame, at their "
                "new place. EACH CHARACTER APPEARS EXACTLY ONCE in the image: the start image shows the beginning of the "
                "shot, so whoever has moved is drawn ONLY at the new place (each person once, a single copy). One "
                "photorealistic still image, clean picture. " + action +
        ((" Precisely, at the end: " + _anglais(precision, True)) if precision else ""), refs[:5], format_=fmt)
    sortie = os.path.join(dossier(seq), f"plan{i + 1:02d}_arrivee_{int(time.time() * 1000) % 10 ** 9}.png")
    with open(sortie, "wb") as f:
        f.write(png)
    pl["image_fin"] = sortie
    return sortie


def image_arrivee_locale(seq, i, params, depart=None, precision=""):
    """0.9.86 : arrivée faite sur ce poste (gratuite) : l'image de départ retravaillée d'après l'action ; les visages sont
    moins fidèles qu'avec Gemini."""
    from . import creatif
    pl = seq["plans"][i]
    texte = "Last frame of this shot, action finished. " + consigne(seq, pl, params) + \
        ((" Precisely, at the end: " + _anglais(precision, True)) if precision else "")
    L, H = (512, 912) if seq.get("format") == "9:16" else (912, 512)
    sortie = os.path.join(dossier(seq), f"plan{i + 1:02d}_arrivee_{int(time.time() * 1000) % 10 ** 9}.png")
    creatif.image(texte, sortie, params, largeur=L, hauteur=H, init=depart if depart and os.path.exists(depart) else None,
                  force=0.6)
    pl["image_fin"] = sortie
    return sortie


# ------------------------------------------------------------------ 0.9.73 : images vues et validées avant la vidéo
def departs_faits(seq, i):
    """1.4.247 : les images de départ déjà faites pour le plan i, la plus récente d'abord, sans celle qui est posée : on y revient sans repayer."""
    pl, d = seq["plans"][i], dossier(seq)
    out = [os.path.join(d, n) for n in os.listdir(d) if re.match(rf"plan{i + 1:02d}_depart_(?!enchaine)\w+\.(?:png|jpg)$", n)]
    out += list(pl.get("images_avant") or []) + ([seq.get("image_rush")] if i == 0 else [])
    ici = os.path.normcase(os.path.abspath(pl.get("image") or ""))
    vus, sortie = {ici}, []
    for c in sorted((c for c in out if c and os.path.isfile(c)), key=os.path.getmtime, reverse=True):
        k = os.path.normcase(os.path.abspath(c))
        if k not in vus:
            vus.add(k)
            sortie.append(c)
    return sortie


def depart_prevu(seq, i):
    """L'image par laquelle le plan i commencera : la sienne, sinon (enchaîné) l'arrivée du plan précédent, ou la vraie
    dernière image de sa vidéo si elle est faite."""
    pl = seq["plans"][i]
    if pl.get("image") and os.path.exists(pl["image"]):
        return pl["image"]
    if i > 0 and pl.get("enchainer", True):
        av = seq["plans"][i - 1]
        if av.get("image_fin") and os.path.exists(av["image_fin"]) and not av.get("sans_fin") and seq.get("ancrer_visages", True):
            return av["image_fin"]
        if av.get("fichier") and os.path.exists(av["fichier"]):
            return depart_enchaine(seq, i)
    return ""


def preparer_images(seq, i, params, quoi=("depart", "arrivee"), precision="", force=False):
    """Compose (Gemini) l'image de départ et/ou d'arrivée du plan i ; une image refaite n'est plus validée."""
    pl = seq["plans"][i]
    par = seq.get("images_par") or "gemini"
    if par == "gemini" and seq.get("image_fin_auto", True) and params.get("clef_gemini"):
        for p in sans_planche(seq, [i]):                  # la fiche du personnage d'abord : les deux images s'en servent
            planche_personnage(seq, p, params)
    if "depart" in quoi and (force or precision or not (i > 0 and pl.get("enchainer", True) and depart_prevu(seq, i))):
        pl["image"] = image_depart(seq, i, params, "gemini" if par == "gemini" else "locale",
                                   precision if quoi == ("depart",) else "")
    if "arrivee" in quoi:
        if par == "gemini":
            image_arrivee(seq, i, params, depart_prevu(seq, i) or None, precision if quoi == ("arrivee",) else "")
        else:
            image_arrivee_locale(seq, i, params, depart_prevu(seq, i) or None, precision if quoi == ("arrivee",) else "")
    pl["images_ok"] = False
    return pl


def images_a_verifier(seq, indices, params, moteur_video):
    """Plans dont les images doivent être vues avant la vidéo (moteur Référence avec image d'arrivée demandée)."""
    from . import generateurs_video as GV
    if moteur_video in ("locale", "flow") or not (GV.modele(moteur_video, params) or {}).get("references"):
        return []
    if not (seq.get("image_fin_auto", True) and params.get("clef_gemini")):
        return []
    return [i for i in indices if not seq["plans"][i].get("images_ok") and not seq["plans"][i].get("fichier")]


def moteur_du_plan(seq, pl, params, moteur_video):
    """1.4.164 : un plan peut avoir son propre moteur (le plan d'ouverture qui part d'une vraie photo : Muse « image »)."""
    m = pl.get("moteur")
    if m and moteur_video not in ("locale", "flow"):
        from . import generateurs_video as GV
        if GV.modele(m, params):
            return m
    return moteur_video


MOTEUR_OUVERTURE = "muse-2"          # Muse « image vers vidéo » : part exactement de l'image donnée
DUREE_OUVERTURE = 5


def ouverture_possible(seq, i, params, moteur_video):
    """1.4.164 (Philippe, 20/12 : Muse a soit une image de départ exacte, soit des fiches, jamais les deux ; choix : « un court
    plan depuis le selfie d'abord ») : le plan i part d'une vraie photo et sera fait par Muse avec fiches."""
    from . import generateurs_video as GV
    pl = seq["plans"][i]
    if pl.get("moteur") or pl.get("ouverture_vue") or not moteur_muse(seq, params, moteur_video):
        return False
    if not (GV.modele(moteur_video, params) or {}).get("references"):
        return False
    return depart_est_photo(seq, i)


def ajouter_ouverture(seq, i):
    """Ajoute avant le plan i un court plan qui part exactement de la vraie photo (Muse « image »), avec ceux qui sont
    dessus ; le plan i garde la photo comme simple référence (mêmes personnes, même lieu) et suit avec les fiches.
    Renvoie le plan ajouté."""
    pl = seq["plans"][i]
    photo = pl["image"]
    absents = {n.lower() for n in pl.get("entrent") or []}
    dessus = [n for n in visibles(seq, pl) if n.lower() not in absents
              and next((p for p in seq["personnages"] if p["nom"].lower() == n.lower()), {}).get("genre") != "objet"]
    qui = (dessus[0] if len(dessus) == 1 else ", ".join(dessus[:-1]) + " et " + dessus[-1]) if dessus else ""
    action = ((qui + (" sourit" if len(dessus) == 1 else " sourient") + " comme sur la photo, bouge" +
               ("" if len(dessus) == 1 else "nt") + " naturellement, puis regarde" + ("" if len(dessus) == 1 else "nt") +
               " vers la suite de la scène.") if qui else "La photo prend vie : léger mouvement naturel de la scène.")
    ouverture = plan(action, dessus, duree=DUREE_OUVERTURE)
    ouverture.update(image=photo, moteur=MOTEUR_OUVERTURE, ouverture=True, sans_fin=True)
    if pl.get("lieu"):
        ouverture["lieu"] = pl["lieu"]
    pl.update(image="", photo_ref=photo, ouverture_vue=True)
    pl.pop("entrent", None)
    seq["plans"].insert(i, ouverture)
    return ouverture


def photo_en_reference(seq, i):
    """L'autre choix : pas de plan d'ouverture ; la photo sert seulement à reconnaître les personnes et le lieu."""
    pl = seq["plans"][i]
    pl.update(photo_ref=pl["image"], image="", ouverture_vue=True)
    pl.pop("entrent", None)


def fabriquer_plan(seq, i, params, moteur_video, progression=None, arret=lambda: False):
    """Plan i en vidéo. moteur_video : "locale" (IA de ce poste) ou l'identifiant d'un générateur cloud (votre clef).
    Flow se fait à la main (voir le dialogue). Renvoie le chemin du MP4."""
    pl = seq["plans"][i]
    moteur_video = moteur_du_plan(seq, pl, params, moteur_video)
    texte = pl.get("consigne") or consigne_pour(seq, pl, params, moteur_video)
    sortie = os.path.join(dossier(seq), f"plan{i + 1:02d}_{int(time.time())}.mp4")
    image = pl.get("image") if pl.get("image") and os.path.exists(pl["image"]) else None
    ref = False
    if moteur_video not in ("locale", "flow"):
        from . import generateurs_video as GV
        ref = bool((GV.modele(moteur_video, params) or {}).get("references"))
    if image is None and ref:
        image = depart_enchaine(seq, i) or None              # 0.9.72 : le plan démarre sur la dernière image du précédent
    # 1.4.167 : comme en 1.4.163 (l'essai réussi du 20/12 au soir)
    if image is None and seq.get("image_auto", True) and moteur_video not in ("locale", "flow") \
            and params.get("clef_gemini") and de_quoi_composer(seq, pl, ref):
        # 0.9.70 : sans image de départ, le moteur réinvente le personnage ; on compose d'abord l'image avec ses références
        progression and progression(0.02)
        image = image_depart(seq, i, params, "gemini")
        pl["image"] = image
    if moteur_video == "locale":
        from . import creatif
        L, H = (272, 480) if seq.get("format") == "9:16" else (480, 272)
        creatif.video(texte, sortie, params, init=image, secondes=min(5.0, float(pl.get("duree") or 5)), largeur=L, hauteur=H,
                      progression=progression, arret=arret)
    elif ref:
        texte, son_grok = parole_grok(seq, pl, texte, moteur_video, params)
        fin = pl.get("image_fin") if pl.get("image_fin") and os.path.exists(pl["image_fin"]) else None
        if fin is None and seq.get("image_fin_auto", True) and params.get("clef_gemini") and not pl.get("sans_fin") \
                and not (GV.modele(moteur_video, params) or {}).get("suite"):      # « Suite » : pas d'image d'arrivée
            progression and progression(0.04)
            fin = image_arrivee(seq, i, params, image)
        refs = references_du_plan(seq, pl, sans_objets=bool(image))
        instants = None
        if (GV.modele(moteur_video, params) or {}).get("fournisseur") == "xai":
            refs = references_pour_grok(seq, i, refs, bool(image))
            instants = [(x.get("image"), x.get("t", 0)) for x in (pl.get("instants") or [])]
        elif moteur_muse(seq, params, moteur_video) or moteur_happywan(moteur_video, params):
            # 1.4.159 (Philippe, 19/12 : « l'image du plan et celle du plan suivant ») : les moments épinglés et l'arrivée
            # (ou, sans elle, l'image du plan suivant) partent comme images intermédiaires
            instants = [(x.get("image"), x.get("t", 0)) for x in (pl.get("instants") or [])]
            suivant = seq["plans"][i + 1] if i + 1 < len(seq["plans"]) else {}
            if fin is None and suivant.get("image") and os.path.exists(suivant["image"]) and not pl.get("sans_fin"):
                fin = suivant["image"]
            if pl.get("photo_ref") and os.path.exists(pl["photo_ref"]) and image is None:
                image = pl["photo_ref"]
        plus = {"instants": instants} if instants else {}
        mime = None
        if fait_les_levres(GV.modele(moteur_video, params)):       # 1.4.157 : la voix gardée de la personne qui parle
            texte, voix_ = parole_muse(seq, pl, texte, params, i)
            if voix_:
                plus["voix"] = voix_
                mime = next((v[1] for v in voix_ if len(v) > 2), None)
        suite = bool((GV.modele(moteur_video, params) or {}).get("suite"))
        if suite and (mime or image is None):
            # la copie exacte de notre son (lèvres) ne marche pas en prolongation (guide Meta) ; sans image, rien à suivre :
            # ce plan passe par Muse avec fiches, l'image de départ imposée dans la consigne
            suite, moteur_video = False, "muse-2-ref"
        if suite:
            # 1.4.165 : la suite exacte : les 4 dernières secondes du plan d'avant (ou l'image de départ tenue), puis Muse
            # continue à partir de la dernière image, avec les fiches
            avant = seq["plans"][i - 1].get("fichier") if i > 0 and not pl.get("image") else None
            texte = GV.positiver(texte)
            GV.noter_envoi(moteur_video, texte, int(pl.get("duree") or DUREE_PLAN), image, refs, None, plus.get("voix"))
            GV.suite_muse(params, texte, sortie, int(pl.get("duree") or DUREE_PLAN), seq.get("format", "16:9"), image,
                          avant if avant and os.path.exists(avant) else None, refs, plus.get("voix"), progression, arret)
            return sortie
        petite = petite_definition(seq, GV.modele(moteur_video, params))
        if petite:
            plus["resolution"] = petite
        GV.generer(params, moteur_video, texte, sortie, int(pl.get("duree") or DUREE_PLAN), seq.get("format", "16:9"), image,
                   progression, arret, son=seq.get("voix") == "moteur" or son_grok or bool(seq.get("longue")),
                   references=refs, image_fin=fin, **plus)
        if mime:
            # 1.4.158 : Muse a fait bouger les lèvres sur notre phrase ; on garde ses images et on remet notre son, le même à
            # chaque prise
            brut = sortie[:-4] + "_muse.mp4"
            os.replace(sortie, brut)
            GV.remettre_son(brut, mime, sortie)
            pl.update(levres=sortie, parole_wav=mime, mime_muse=True)
    else:
        texte, son_grok = parole_grok(seq, pl, texte, moteur_video, params)
        GV.generer(params, moteur_video, texte, sortie, int(pl.get("duree") or DUREE_PLAN), seq.get("format", "16:9"), image,
                   progression, arret, son=seq.get("voix") == "moteur" or son_grok)
    return sortie


def _a_du_son(chemin):
    from . import moteur
    return bool(chemin and os.path.exists(chemin) and (moteur.sonder(chemin) or {}).get("audio"))


def parole_grok(seq, pl, texte, moteur_video, params=None):
    """1.4.45 (Philippe, 03/12 : « Grok fait parler » oui, « Elle dit… » oui) : quand « Elle dit… » est confié à Grok, la phrase
    part dans la consigne (rubrique Script) et Grok fabrique la voix et les lèvres avec l'image. (consigne, avec son ?)"""
    dit = pl.get("dit") or {}
    if not (dit.get("par_grok") and dit.get("texte")):
        return texte, False
    from . import generateurs_video as GV
    if (GV.modele(moteur_video, params) or {}).get("fournisseur") != "xai":
        return texte, False
    rangs = {p["nom"].lower(): i for i, p in enumerate(seq.get("personnages") or [])}
    qui = f"Character {chr(65 + rangs[dit['qui'].lower()])}" if (dit.get("qui") or "").lower() in rangs else "The person"
    phrase = dit["texte"].replace('"', "'")
    return (texte.rstrip() + f' Script: {qui} speaks to the camera in French, natural conversational tone: "{phrase}" '
            "The lip movements are perfectly synchronized with the spoken words; natural blinking and micro-expressions."), True


def comparer_moteurs(seq, i, params, moteurs, progression=None, arret=lambda: False, fabriquer=None, deja=None):
    """1.4.157 (Philippe, 19/12 : comparer Grok et Muse sur la scène la plus dure) : le plan i fabriqué par chaque moteur, puis
    une vidéo côte à côte (à gauche le premier, à droite le second, nom écrit dessus). Le plan n'est pas changé :
    `garder_comparaison` met la version choisie. Renvoie {"fichiers": {moteur: chemin}, "comparaison": chemin}."""
    import copy as _copy
    from . import generateurs_video as GV, moteur
    av = progression or (lambda f, t="": None)
    fab = fabriquer or fabriquer_plan
    pl = seq["plans"][i]
    fichiers = {}
    for k, mv in enumerate(moteurs):
        if arret():
            raise InterruptedError()
        if (deja or {}).get(mv) and os.path.exists(deja[mv]):   # 1.4.163 : la prise déjà faite par ce moteur sert telle quelle
            fichiers[mv] = deja[mv]
            continue
        nom = (GV.modele(mv, params) or {}).get("nom", mv)
        av(k / (len(moteurs) + 0.3), _("Plan {n} par {m}…", n=i + 1, m=nom))
        s2 = _copy.deepcopy(seq)
        s2["plans"][i]["fichier"] = ""
        fichiers[mv] = fab(s2, i, params, mv, lambda f, *_a, k=k: av((k + float(f)) / (len(moteurs) + 0.3), ""), arret)
    av(0.95, _("Côte à côte…"))
    cote = os.path.join(dossier(seq), f"plan{i + 1:02d}_comparaison_moteurs_{int(time.time())}.mp4")
    entrees, filtres = [], []
    for k, mv in enumerate(moteurs):
        entrees += ["-i", fichiers[mv]]
        nom = ((GV.modele(mv, params) or {}).get("nom", mv)).split(" (")[0].split(" :")[0][:28].replace(":", " ").replace("'", " ")
        police = _police_titre()
        txt = (f",drawtext=fontfile='{police}':text='{nom}':x=16:y=16:fontsize=26:fontcolor=white:box=1:boxcolor=black@0.55:"
               f"boxborderw=8") if police else ""
        filtres.append(f"[{k}:v]fps=24,scale=-2:540,setsar=1{txt}[v{k}]")
    filtres.append("".join(f"[v{k}]" for k in range(len(moteurs))) + f"hstack=inputs={len(moteurs)}:shortest=1[v]")
    args = ["-y", "-v", "error"] + entrees + ["-filter_complex", ";".join(filtres), "-map", "[v]"]
    if (moteur.sonder(fichiers[moteurs[-1]]) or {}).get("audio"):
        args += ["-map", f"{len(moteurs) - 1}:a:0", "-c:a", "aac"]
    moteur.lancer(args + ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", cote])
    pl["comparaison"] = {"fichiers": fichiers, "comparaison": cote, "quand": time.time()}
    av(1.0, "")
    return pl["comparaison"]


def _police_titre():
    from .titres import dossier_polices
    f = os.path.join(dossier_polices(), "Poppins-SemiBold.ttf")
    if not os.path.exists(f):
        f = next((os.path.join(dossier_polices(), n) for n in sorted(os.listdir(dossier_polices())) if n.endswith(".ttf")), "")
    return f.replace("\\", "/").replace(":", "\\:") if f else ""


def garder_comparaison(seq, i, moteur_video):
    """La version de ce moteur devient la vidéo du plan ; l'autre (et l'ancienne) restent dans les prises."""
    pl = seq["plans"][i]
    c = pl.get("comparaison") or {}
    f = (c.get("fichiers") or {}).get(moteur_video)
    if not (f and os.path.exists(f)):
        raise ValueError(_("Cette version n'est plus là."))
    autres = [x for x in (c.get("fichiers") or {}).values() if x != f and os.path.exists(x)]
    if pl.get("fichier") and os.path.exists(pl["fichier"]) and pl["fichier"] != f:
        autres.append(pl["fichier"])
    pl["prises"] = [x for x in list(dict.fromkeys((pl.get("prises") or []) + autres)) if os.path.exists(x) and x != f]
    pl.update(fichier=f, verdict=None, moteur_garde=moteur_video, fait_par=moteur_video)
    c["choisi"] = moteur_video
    return f


def parole_muse(seq, pl, texte, params=None, i=None):
    """La phrase de « Elle dit… » pour Muse Video 2. (consigne, voix)
    - 1.4.158 (Philippe, 19/12 : « voix non reproductible si on refait la scène ») : avec params et i, la phrase est d'abord
      dite une fois par PhilCut avec la voix de la fiche (gardée tant que le texte et la voix ne changent pas) ; Muse fait
      bouger les lèvres dessus (« mimer ») et notre son est remis ensuite : la même voix à chaque prise.
    - sans params (prolonger : Muse ne sait pas copier le son en prolongeant) : 1.4.157, la phrase dans la consigne et la voix
      gardée en référence ; Muse refait la voix.
    Les lèvres ne bougent que sur un visage inventé, le sien, ou celui d'une personne d'accord."""
    dit = pl.get("dit") or {}
    if not dit.get("texte"):
        return texte, []
    from . import pas_a_pas as PAP
    if dit.get("qui") and not PAP.visage_permis(seq, dit["qui"]):
        return texte, []
    rangs = {p["nom"].lower(): k for k, p in enumerate(seq.get("personnages") or [])}
    # 1.4.159 : le même nom que sur les images (« Character A »), pour que Muse relie la voix au bon visage
    qui = f"Character {chr(65 + rangs[dit['qui'].lower()])}" if (dit.get("qui") or "").lower() in rangs \
        else (dit.get("qui") or "The person")
    phrase = dit["texte"].replace('"', "'")
    deja = f'"{phrase}"' in texte
    ch = (dit.get("voix") or {}).get("chemin")
    if params is not None and i is not None:
        wav = phrase_a_mimer(seq, i, params)
        return (texte if deja else texte.rstrip() + f' {qui} speaks in French, facing the camera, lips clearly visible: '
                f'"{phrase}"'), [(qui, wav, "mimer")]
    voix = [(qui, ch)] if ch and os.path.exists(ch) else []
    return (texte if deja else texte.rstrip() + f' {qui} says, in French, facing the camera, lips clearly visible: '
            f'"{phrase}"'), voix


def fait_les_levres(m):
    """Ce moteur reçoit notre voix et fait les lèvres dessus en fabriquant le plan (Muse Video 2 ; 1.4.248 : Seedance 2.6 aussi)."""
    return bool((m or {}).get("references") and ((m or {}).get("muse") or (m or {}).get("seedance26")))


def phrase_a_mimer(seq, i, params):
    """La phrase du plan i dite avec la voix de la fiche, commencée après un court silence (DEBUT_PAROLE), en WAV ; refaite
    seulement si le texte ou la voix ont changé (même son à chaque prise)."""
    from . import pas_a_pas as PAP, moteur
    pl = seq["plans"][i]
    dit = pl["dit"]
    cle = PAP.clef_dite(dit, params)
    gm = dit.get("mime") or {}
    if gm.get("cle") == cle and gm.get("wav") and os.path.exists(gm["wav"]):
        wav, dp = "", float(gm["duree"])
    else:
        wav, dp = PAP.dire_texte(seq, i, params)
    PAP.refuser_incomplete(dit)
    dv = float(pl.get("duree") or DUREE_PLAN)
    if PAP.DEBUT_PAROLE + dp > dv + 0.05:             # 1.4.248 : la fin était coupée sans rien dire
        raise ValueError(_("La phrase dure {p} s et ne tient pas dans ce plan de {d} s : rien n'a été envoyé ni payé. « Elle dit… » › « Durée du plan » : {n} s.",
                           p=f"{dp:.1f}".replace(".", ","), d=f"{dv:g}", n=PAP.duree_pour(dp)))
    if not wav:
        return gm["wav"]
    cale = os.path.join(dossier(seq), f"plan{i + 1:02d}_phrase_muse_{time.time_ns() // 1000}.wav")
    ms = int(PAP.DEBUT_PAROLE * 1000)
    moteur.lancer(["-y", "-v", "error", "-i", wav, "-af", f"adelay={ms}|{ms}", "-ac", "1", "-ar", "48000", cale])
    dit["mime"] = {"cle": cle, "wav": cale, "duree": dp}
    return cale


# ------------------------------------------------------------------ 0.9.90 : séquences continues
MAX_CONTINU = 15          # secondes d'un seul calcul (Kling O3)
MAX_PLANS_CONTINU = 6     # plans d'un seul calcul


def continu_possible(seq, moteur_video, params):
    """Plusieurs plans d'un même moment peuvent-ils se faire d'un seul calcul ? (moteur « multi », réglage oui)"""
    if moteur_video in ("locale", "flow") or not seq.get("continu", params.get("sequence_continue", True)):
        return False
    from . import generateurs_video as GV
    return bool((GV.modele(moteur_video, params) or {}).get("multi"))


def _depart_fixe(pl):
    return bool(pl.get("image") and os.path.exists(pl["image"]) and not pl.get("image_enchainee"))


def groupe_continu(seq, i, a_faire, moteur_video, params):
    """Les plans faits d'un seul calcul à partir du plan i : ceux qui suivent, enchaînés, à faire, sans image de départ à
    eux, jusqu'à la prochaine image clef (exclue), 15 s et 6 plans au plus. Un seul plan si ce n'est pas possible.
    1.1.13 (Philippe, 22/11 20h56 : fal 422 « End Image Url is not supported with Multi Prompt ») : Kling O3 refuse une image
    d'arrivée avec plusieurs consignes ; un plan qui a une image clef (ou une fin réelle) est donc toujours fait seul, il part
    de la vraie dernière image du groupe d'avant et arrive sur son image clef."""
    groupe = [i]
    if not continu_possible(seq, moteur_video, params):
        return groupe
    from . import generateurs_video as GV
    maxi = int((GV.modele(moteur_video, params) or {}).get("max_continu") or MAX_CONTINU)    # 1.4.240 : HappyWan, 45 s d'un calcul
    plans = seq["plans"]
    total = int(plans[i].get("duree") or DUREE_PLAN)
    if plans[i].get("clef") or plans[i].get("fin_reelle"):
        return groupe
    k = i + 1
    while k < len(plans) and k in a_faire and len(groupe) < MAX_PLANS_CONTINU:
        pl = plans[k]
        d = int(pl.get("duree") or DUREE_PLAN)
        if not pl.get("enchainer", True) or _depart_fixe(pl) or total + d > maxi:
            break
        if pl.get("clef") or pl.get("fin_reelle"):
            break                                    # une image clef ferme le moment : ce plan sera fait seul
        groupe.append(k)
        total += d
        k += 1
    return groupe


def groupes_continus(seq, indices, moteur_video, params):
    """Les indices à faire, rangés en groupes (chacun d'un seul calcul)."""
    reste, out = sorted(indices), []
    while reste:
        g = groupe_continu(seq, reste[0], reste, moteur_video, params)
        out.append(g)
        reste = [x for x in reste if x not in g]
    return out


def references_du_groupe(seq, indices, sans_objets=False):
    """Les personnes et objets de tous les plans du groupe (quatre au plus), chacun une seule fois."""
    out, vus = [], set()
    for i in indices:
        for nom, images in references_du_plan(seq, seq["plans"][i], sans_objets):
            if nom not in vus:
                vus.add(nom)
                out.append((nom, images))
    return out if _images_une_a_une(seq) else out[:4]       # 1.4.245 : quatre « éléments » chez Kling O3 ; les autres comptent des images


def decouper_video(video, durees, sortie_de):
    """Coupe la vidéo d'un groupe en ses plans (durées voulues, mises à l'échelle de la durée réelle). [chemins]"""
    from . import moteur
    vraie = float((moteur.sonder(video) or {}).get("duree") or 0) or float(sum(durees))
    k = vraie / max(0.1, float(sum(durees)))
    out, t = [], 0.0
    for n, d in enumerate(durees):
        d = float(d) * k
        f = sortie_de(n)
        moteur.lancer(["-y", "-ss", f"{t:.3f}", "-i", video, "-t", f"{d:.3f}", "-c:v", "libx264", "-crf", "15", "-preset",
                       "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", f])
        out.append(f)
        t += d
    return out


def fabriquer_groupe(seq, indices, params, moteur_video, progression=None, arret=lambda: False):
    """0.9.90 : les plans `indices` (un même moment) d'un seul calcul : départ = vraie fin de la vidéo d'avant (ou image
    du premier plan), arrivée = image clef du dernier s'il en a une, une consigne et une durée par plan ; la vidéo est
    ensuite coupée en ses plans. Les gestes s'enchaînent sans arrêt entre les plans. Renvoie [chemins]."""
    if len(indices) == 1:
        return [fabriquer_plan(seq, indices[0], params, moteur_video, progression, arret)]
    from . import generateurs_video as GV
    premier, dernier = seq["plans"][indices[0]], seq["plans"][indices[-1]]
    image = premier.get("image") if premier.get("image") and os.path.exists(premier["image"]) else None
    if image is None:
        image = depart_enchaine(seq, indices[0]) or None
    if image is None and seq.get("image_auto", True) and params.get("clef_gemini") and de_quoi_composer(seq, premier):
        progression and progression(0.02)
        image = image_depart(seq, indices[0], params, "gemini")
        premier["image"] = image
    fin = dernier.get("image_fin") if dernier.get("image_fin") and os.path.exists(dernier["image_fin"]) \
        and not dernier.get("sans_fin") else None
    if fin is None and (dernier.get("clef") or dernier.get("fin_reelle")) and seq.get("image_fin_auto", True) \
            and params.get("clef_gemini") and not dernier.get("sans_fin"):
        progression and progression(0.04)
        fin = image_arrivee(seq, indices[-1], params)
    multi = [(consigne_courte(seq, seq["plans"][i], params), int(seq["plans"][i].get("duree") or DUREE_PLAN)) for i in indices]
    ident = f"{indices[0] + 1:02d}-{indices[-1] + 1:02d}_{int(time.time())}"
    video = os.path.join(dossier(seq), f"plans{ident}.mp4")
    GV.generer(params, moteur_video, multi[0][0], video, sum(d for _t, d in multi), seq.get("format", "16:9"), image,
               progression, arret, son=seq.get("voix") == "moteur", references=references_du_groupe(seq, indices, sans_objets=bool(image)),
               image_fin=fin, multi=multi)
    fichiers = decouper_video(video, [d for _t, d in multi],
                              lambda n: os.path.join(dossier(seq), f"plan{indices[n] + 1:02d}_{int(time.time())}_{n}.mp4"))
    for i, f in zip(indices, fichiers):
        seq["plans"][i]["fichier"] = f
        seq["plans"][i]["groupe"] = ident
    return fichiers


def plans_du_groupe_apres(seq, i):
    """Le plan i et ceux qui le suivent dans son calcul continu (à refaire avec lui : ils partent de sa fin)."""
    g = seq["plans"][i].get("groupe")
    if not g:
        return [i]
    return [k for k in range(i, len(seq["plans"])) if seq["plans"][k].get("groupe") == g]


def voix_du_plan(seq, i, params, moteur_voix="local"):
    """Répliques du plan i dites avec la manière de parler de chaque personnage : [(décalage s, wav)]."""
    from . import diction as D, moteur
    pl = seq["plans"][i]
    out, t = [], 0.4
    for k, r in enumerate(pl.get("repliques") or []):
        p = next((x for x in seq["personnages"] if x["nom"].lower() == (r.get("qui") or "").lower()), {})
        wav = os.path.join(dossier(seq), f"plan{i + 1:02d}_replique{k + 1}.wav")
        D.dire(r["texte"], wav, params, maniere_de_parler(p, params) if p else "naturel", moteur_voix, voix=p.get("voix") or None)
        out.append((round(t, 2), wav))
        t += float((moteur.sonder(wav) or {}).get("duree") or 2.0) + 0.35
    return out


def prix_total(seq, moteur_video, params):
    if moteur_video in ("locale", "flow"):
        return 0.0
    from . import generateurs_video as GV
    m = GV.modele(moteur_video, params)
    if not m:
        return 0.0
    if petite_definition(seq, m):
        m = dict(m, prix_s=m["prix_petit"]["480p"])
    son = seq.get("voix") == "moteur"
    from .recettes_ia import PRIX_GEMINI
    auto = seq.get("image_auto", True) and params.get("clef_gemini")
    fin = bool(m.get("references")) and seq.get("image_fin_auto", True) and params.get("clef_gemini")
    return round(sum(GV.prix(m, int(p.get("duree") or DUREE_PLAN), son) +
                     (PRIX_GEMINI["image"] if auto and not p.get("image") and de_quoi_composer(seq, p) else 0.0) +
                     (PRIX_GEMINI["image"] if fin and not p.get("image_fin") else 0.0)
                     for p in seq["plans"] if not p.get("fichier")), 2)


def plans_avec_son(seq):
    """Les plans fabriqués dont la vidéo a un son (celui du moteur vidéo)."""
    return [pl for pl in seq.get("plans") or [] if pl.get("fichier") and os.path.exists(pl["fichier"]) and _a_du_son(pl["fichier"])]


def monter(projet, seq, t):
    """Pose les plans fabriqués l'un après l'autre à l'instant t (la suite du film est décalée) et les répliques sur la
    piste Voix au bon moment. Renvoie (nombre de plans posés, durée totale)."""
    from . import moteur, prolonger
    from .projet import fin_clip
    debut, n = t, 0
    for pl in seq["plans"]:
        f = pl.get("fichier")
        if not (f and os.path.exists(f)):
            continue
        ci = prolonger.poser(projet, {"debut": t, "piste": "video"}, f, "debut", (pl.get("action") or "")[:40])
        if not ci:
            continue
        # 1.4.167 (Philippe, 20/12 : « quand je pose dans le film le son est enlevé, ce devrait être une option ») :
        # seq["garder_son"] garde le son fabriqué avec la vidéo (ambiance) sur tous les plans
        if not seq.get("garder_son") and seq.get("voix") != "moteur" \
                and not (pl.get("levres") and pl.get("fichier") == pl.get("levres")) \
                and not ((pl.get("dit") or {}).get("par_grok") and not (pl.get("dit") or {}).get("voix_dessus_ok")
                         and _a_du_son(pl.get("fichier"))):
            ci["muet"] = True                        # 1.4.37 : un plan qui parle (lèvres calées) garde sa voix                        # 0.9.68 : seul « voix du moteur » garde le son fabriqué avec la vidéo
        for decal, wav in pl.get("voix") or []:
            if os.path.exists(wav):
                m = projet.ajouter_media(wav, moteur.sonder(wav))
                m["nom"] = _("Réplique")
                projet.ajouter_clip(m["id"], "voix", ci["debut"] + float(decal))
        t = fin_clip(ci)
        n += 1
    return n, t - debut


CONSIGNE_DEPART = (
    "Tu vérifies un plan vidéo avant qu'on paie sa fabrication. L'image jointe est la PREMIÈRE image du plan : le moteur vidéo "
    "partira exactement d'elle, puis fera l'action. Action du plan : « {action} ». La vidéo peut-elle commencer par cette image "
    "et faire l'action de façon continue, sans saut ni coupe ? Exemple d'erreur : l'action commence par « entre dans la pièce » "
    "alors que l'image montre déjà la personne au fond de la pièce, à son bureau. Sois exigeant sur la position de départ des "
    "personnes et des objets, pas sur les détails. {fiches}"
    "Réponds seulement en JSON : {{\"ok\": true/false, \"pourquoi\": \"une phrase courte en français, vide si ok\", "
    "\"absents\": [\"les noms de la liste ci-dessus qu'on ne voit pas sur l'image\"], \"action_proposee\": \"l'action "
    "réécrite en français pour partir de cette image (même intention, mêmes personnes nommées), vide si ok\"}}")

FICHES_DEPART = (
    "Personnes qui ont une fiche (le moteur reçoit leur image et sait les dessiner) : {noms}. Comme dans la vraie vie, l'une "
    "d'elles peut être hors de l'image de départ et entrer dans le champ pendant le plan (en marchant, ou révélée par un "
    "mouvement de caméra) : ce n'est PAS une erreur ; mets-la seulement dans « absents ». Des figurants sans fiche (agents, "
    "passants) peuvent rester à l'arrière-plan : ce n'est pas une erreur non plus. Si tu proposes une action, garde toutes ces "
    "personnes avec exactement ces noms, ne les remplace jamais par d'autres (figurants, équipage…), et préfère des personnes "
    "déjà sur place (« qui se tenaient près de… ») à une entrée compliquée (sortir d'un véhicule ou d'un bâtiment, descendre "
    "un escalier). ")


def depart_et_action(params, image, action, noms=()):
    """1.4.71 : {ok, pourquoi, action_proposee, absents} : l'image de départ et l'action vont-elles ensemble ? (une lecture)
    1.4.163 (Philippe, 19/12 : l'hôtesse et le pilote remplacés par des agents de piste dans l'action proposée, puis blocage en
    boucle) : `noms` = les personnes du plan qui ont une fiche ; une absente de l'image entre dans le champ (pas une erreur) ;
    une action proposée qui perd l'un de ces noms est écartée."""
    from . import ia
    noms = [n for n in noms or [] if n]
    fiches = FICHES_DEPART.format(noms=", ".join(noms)) if noms else ""
    r = ia.demander(params, CONSIGNE_DEPART.format(action=action.strip(), fiches=fiches), "Voici l'image de départ.",
                    images=[image], json_attendu=True, max_jetons=500)
    if isinstance(r, str):
        r = ia.lire_json(r)
    r = r if isinstance(r, dict) else {}
    absents = [n for n in noms if any(str(a).strip().lower() == n.lower() for a in (r.get("absents") or []))]
    proposee = str(r.get("action_proposee") or "")[:400]
    garder = [n for n in noms if re.search(r"(?i)\b" + re.escape(n.split()[-1]) + r"\b", action or "")]
    if proposee and any(not re.search(r"(?i)\b" + re.escape(n.split()[-1]) + r"\b", proposee) for n in garder):
        proposee = ""                                    # une proposition qui perd un personnage n'est jamais offerte
    ok = bool(r.get("ok", True))
    pourquoi = str(r.get("pourquoi") or "")[:300]
    if not ok and not proposee and absents and not pourquoi.strip():
        ok = True
    return {"ok": ok, "pourquoi": pourquoi, "action_proposee": proposee, "absents": absents}
