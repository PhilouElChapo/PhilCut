"""Ce qui a servi à créer un fichier par l'IA (0.9.19) : rangé à côté du fichier (« musique.mp3.ia.json »), pour pouvoir
rouvrir l'Atelier IA avec la même phrase, les mêmes paroles, la même durée, et refaire ou modifier la création."""
import json
import os


def chemin_recette(fichier):
    return f"{fichier}.ia.json"


def ecrire(fichier, recette):
    try:
        with open(chemin_recette(fichier), "w", encoding="utf-8") as f:
            json.dump(recette, f, ensure_ascii=False, indent=1)
    except OSError:
        pass


def lire(fichier):
    try:
        with open(chemin_recette(fichier), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError, TypeError):
        return None


def copier(source, cible):
    """Copie le fichier (et sa recette) ; renvoie la cible."""
    import shutil
    shutil.copy2(source, cible)
    if os.path.exists(chemin_recette(source)):
        shutil.copy2(chemin_recette(source), chemin_recette(cible))
    return cible


# ------------------------------------------------------------------ dossier des créations et nettoyage (0.9.20)
DUREES = {0: "Jamais", 30: "30 jours", 45: "45 jours", 90: "90 jours", 365: "1 an"}
DUREE_DEFAUT = 45                # 1.4.245 (Philippe, 01/01/2027 : « ménage tranchons à 45 jours ») ; 90 avant


def duree(params):
    """Le réglage, passé une seule fois de 90 (l'ancienne valeur d'office) à 45 jours."""
    if not params.get("creations_purge_45"):
        params["creations_purge_45"] = True
        if int(params.get("creations_purge_jours", 90) or 0) == 90:
            params["creations_purge_jours"] = DUREE_DEFAUT
    return int(params.get("creations_purge_jours", DUREE_DEFAUT) or 0)


def dossier_sequences():
    from .config import dossier_donnees
    return os.path.join(dossier_donnees(), "sequences")


def dossier():
    from .config import dossier_donnees
    d = os.path.join(dossier_donnees(), "ia_creations")
    os.makedirs(d, exist_ok=True)
    return d


def _fichiers():
    d = dossier()
    for n in os.listdir(d):
        p = os.path.join(d, n)
        if os.path.isfile(p) and not n.endswith(".ia.json") and not n.startswith("_"):
            yield p


def taille():
    """(nombre de créations, octets, recettes comprises)."""
    n = o = 0
    for p in _fichiers():
        n += 1
        o += os.path.getsize(p) + (os.path.getsize(chemin_recette(p)) if os.path.exists(chemin_recette(p)) else 0)
    for d in _sequences():
        n += 1
        o += _poids(d)
    return n, o


def _sequences():
    """1.4.245 : les créations de l'assistant (une par dossier : images, essais, vidéos) : jamais nettoyées jusque-là."""
    r = dossier_sequences()
    return [os.path.join(r, n) for n in sorted(os.listdir(r)) if os.path.isdir(os.path.join(r, n))] if os.path.isdir(r) else []


def _contenu(d):
    return [os.path.join(x, f) for x, _sd, fs in os.walk(d) for f in fs]


def _poids(d):
    return sum(os.path.getsize(f) for f in _contenu(d) if os.path.exists(f))


def en_usage(params=None, projets=()):
    """Chemins de fichiers utilisés par les projets récents (enregistrés) et par les projets ouverts."""
    vus = set()
    chemins = list((params or {}).get("recents") or [])
    for d in dict.fromkeys(os.path.dirname(str(c)) for c in list(chemins)):      # 1.4.245 : et leurs voisins, sortis de la liste des récents
        try:
            chemins += [os.path.join(d, n) for n in os.listdir(d) if n.lower().endswith(".philcut") and os.path.join(d, n) not in chemins] if d else []
        except OSError:
            pass
    for c in chemins:
        if not str(c).lower().endswith(".philcut") or not os.path.exists(c):
            continue
        try:
            with open(c, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            continue
        for m in d.get("medias") or []:
            if m.get("chemin"):
                vus.add(os.path.normcase(os.path.abspath(m["chemin"])))
    for pr in projets:
        for m in getattr(pr, "medias", []) or []:
            if m.get("chemin"):
                vus.add(os.path.normcase(os.path.abspath(m["chemin"])))
    return vus


def _vieilles(jours, utilises, maintenant=None):
    """(fichiers, dossiers de l'assistant) plus vieux que « jours » et qu'aucun projet n'utilise. Un dossier compte d'un bloc : sa dernière
    modification, et un seul de ses fichiers dans un projet le garde en entier."""
    import time
    limite = (maintenant or time.time()) - float(jours) * 86400
    sert = lambda p: os.path.normcase(os.path.abspath(p)) in utilises      # noqa: E731
    fichiers = [p for p in list(_fichiers()) if os.path.getmtime(p) < limite and not sert(p)]
    dossiers = []
    for d in _sequences():
        dedans = _contenu(d)
        if max([os.path.getmtime(f) for f in dedans if os.path.exists(f)] or [os.path.getmtime(d)]) < limite and not any(sert(f) for f in dedans):
            dossiers.append(d)
    return fichiers, dossiers


def prevoir(jours, utilises=frozenset(), maintenant=None):
    """(nombre, octets) que le ménage supprimerait : montré avant le premier."""
    if not jours:
        return 0, 0
    f, d = _vieilles(jours, utilises, maintenant)
    return len(f) + len(d), sum(os.path.getsize(p) for p in f) + sum(_poids(x) for x in d)


def nettoyer(jours, utilises=frozenset(), maintenant=None):
    """Supprime les créations plus vieilles que « jours » qu'aucun projet n'utilise ; renvoie (nombre, octets libérés)."""
    import shutil
    if not jours:
        return 0, 0
    n = o = 0
    fichiers, dossiers = _vieilles(jours, utilises, maintenant)
    for d in dossiers:
        poids = _poids(d)
        shutil.rmtree(d, ignore_errors=True)
        if not os.path.exists(d):
            n, o = n + 1, o + poids
    for p in fichiers:
        for q in (p, chemin_recette(p)):
            if os.path.exists(q):
                o += os.path.getsize(q)
                try:
                    os.remove(q)
                except OSError:
                    continue
        n += 1
    return n, o
