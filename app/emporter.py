"""1.4.245 (Philippe, 01/01/2027) : « une fonction qui donne une synchro sur disque externe, pour qu'une fois le programme installé on importe le
fichier sur l'autre ordinateur pour tout retrouver ». Tout PhilCut dans un dossier : ses données, les projets et leurs vidéos d'origine.

Emporter ne retire rien de ce poste ; le refaire sur le même disque ne copie que ce qui a changé. Reprendre ajoute ce qui manque et n'écrase
rien. Les clefs et mots de passe ne sont JAMAIS copiés (ils reviennent par le Drive, chiffrés) : le manifeste le dit."""
import hashlib
import json
import os
import shutil
import sys
import time

from .langue import _

NOM = "PhilCut_emporte"
PARTAGE = ("creations_partagees", "tampons", "apprentissage", "mes_points.json", "effets_perso.json")
# jamais emportés : secrets, copies de synchronisation, caches et restes qui se refont
SAUF = {"parametres.json", "coffre.json", "coffre.cle", "identifiants.json", "secrets", "miroir", "cache", "cache_gl", "proxys", "tmp_etalonnage",
        "mise_a_jour", "journaux", "session.json", "tuiles_osm", "depenses_ia.json", "copies_avant_reprise"}
LOURDS = ("ia", "outils", "hyperframes", "remotion", "motion")      # modèles, Blender, moteurs : se retéléchargent
ENTETE = {"philcut_emporte": 1}


class Arret(Exception):
    pass


def partage(params):
    from .bibliotheque import dossier_philcut_drive
    from .config import dossier_donnees
    return dossier_philcut_drive(params) or dossier_donnees()


def _fichiers(racine):
    if os.path.isfile(racine):
        yield racine, ""
        return
    for d, sous, fs in os.walk(racine):
        sous[:] = [s for s in sous if s != "__pycache__"]
        for f in fs:
            if not f.endswith((".tmp", ".part")):
                p = os.path.join(d, f)
                yield p, os.path.relpath(p, racine)


def projets(params, ouverts=()):
    """Les projets récents, leurs voisins de dossier et ceux qui sont ouverts."""
    L = [str(c) for c in list(params.get("recents") or []) + [c for c in ouverts if c]]
    for d in dict.fromkeys(os.path.dirname(c) for c in list(L)):
        try:
            L += [os.path.join(d, n) for n in sorted(os.listdir(d)) if n.lower().endswith(".philcut")]
        except OSError:
            pass
    return [c for c in dict.fromkeys(os.path.abspath(c) for c in L) if c.lower().endswith(".philcut") and os.path.isfile(c)]


def _plat(p):
    return str(p).replace("\\", "/").rstrip("/").lower()


def _medias(projet):
    try:
        with open(projet, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return []
    return [os.path.abspath(c) for m in d.get("medias") or [] for c in (m.get("original"), m.get("chemin")) if c and os.path.isfile(c)]


def inventaire(params, ouverts=(), videos=True, modeles=False):
    """[(source, chemin dans le dossier emporté)], et le manifeste. Rien n'est copié."""
    from .config import VERSION, dossier_donnees
    D, S = dossier_donnees(), partage(params)
    L = []
    for n in sorted(os.listdir(D)):
        if n in SAUF or n in PARTAGE or n.endswith((".tmp", ".part")) or (n in LOURDS and not modeles):
            continue
        L += [(p, "/".join(["donnees", n] + ([r.replace(os.sep, "/")] if r else []))) for p, r in _fichiers(os.path.join(D, n))]
    for n in PARTAGE:
        if os.path.exists(os.path.join(S, n)):
            L += [(p, "/".join(["partage", n] + ([r.replace(os.sep, "/")] if r else []))) for p, r in _fichiers(os.path.join(S, n))]
    P, M = {}, {}
    for c in projets(params, ouverts):
        P[c] = f"projets/{hashlib.sha1(_plat(os.path.dirname(c)).encode()).hexdigest()[:6]}/{os.path.basename(c)}"
        for m in _medias(c) if videos else []:
            if not any(_plat(m).startswith(_plat(x) + "/") for x in (D, S)):       # ceux de PhilCut partent déjà avec ses données
                M[m] = f"videos/{hashlib.sha1(_plat(os.path.dirname(m)).encode()).hexdigest()[:6]}/{os.path.basename(m)}"
    L += [(a, b) for a, b in list(P.items()) + list(M.items())]
    man = dict(ENTETE, version=VERSION, quand=time.strftime("%Y-%m-%d %H:%M"), poste=params.get("machine", ""), systeme=sys.platform, donnees=D, partage=S,
               projets=P, videos=M, modeles=bool(modeles), clefs=False)
    return L, man


def _vieux(src, dst):
    """Faut-il (re)copier ? Même taille et même date (à 2 s près : disques en FAT) : non."""
    try:
        a, b = os.stat(src), os.stat(dst)
    except OSError:
        return True
    return a.st_size != b.st_size or abs(a.st_mtime - b.st_mtime) > 2.1


def taille(L, cible=""):
    """(octets en tout, octets à copier)."""
    tout = reste = 0
    for p, r in L:
        try:
            o = os.path.getsize(p)
        except OSError:
            continue
        tout += o
        if not cible or _vieux(p, os.path.join(cible, NOM, *r.split("/"))):
            reste += o
    return tout, reste


def _copier(src, dst, arret, avance):
    """Par morceaux, sous un nom provisoire : un disque débranché ne laisse pas de faux fichier."""
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = dst + ".part"
    try:
        with open(src, "rb") as a, open(tmp, "wb") as b:
            while True:
                x = a.read(4 * 1024 * 1024)
                if not x:
                    break
                if arret():
                    raise Arret()
                b.write(x)
                avance(len(x))
        shutil.copystat(src, tmp)
        os.replace(tmp, dst)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def _avance(total, progression):
    fait = [0]

    def f(n, texte=""):
        fait[0] += n
        if progression:
            progression(min(0.99, fait[0] / max(1, total)), texte)
    return f


def emporter(params, cible, ouverts=(), videos=True, modeles=False, progression=None, arret=lambda: False):
    """Renvoie {"dossier", "copies", "octets", "rates": [(fichier, raison)]}."""
    from . import reglages
    L, man = inventaire(params, ouverts, videos, modeles)
    d = os.path.join(cible, NOM)
    os.makedirs(d, exist_ok=True)
    _tout, reste = taille(L, cible)
    libre = shutil.disk_usage(cible).free
    if reste > libre - 50_000_000:
        raise ValueError(_("Il manque de la place sur ce disque : {a} à copier, {b} libres.", a=lisible(reste), b=lisible(libre)))
    av, rates, n, octets = _avance(reste, progression), [], 0, 0
    for p, r in L:
        dst = os.path.join(d, *r.split("/"))
        if not _vieux(p, dst):
            continue
        try:
            _copier(p, dst, arret, lambda k, p=p: av(k, os.path.basename(p)))
            n, octets = n + 1, octets + os.path.getsize(dst)
        except OSError as e:
            gros = os.path.exists(p) and os.path.getsize(p) >= 4 * 1024 ** 3 - 1
            rates.append((p, _("plus de 4 Go : ce disque est sans doute en FAT32, formatez-le en exFAT ou NTFS") if gros else str(e)[:120]))
            if not os.path.isdir(cible):
                raise ValueError(_("Le disque n'est plus là : rebranchez-le et recommencez, ce qui est déjà copié ne le sera pas deux fois.")) from e
    reglages.exporter(os.path.join(d, "reglages.json"), reglages.instantane(params))       # sans aucun secret
    with open(os.path.join(d, "manifeste.json"), "w", encoding="utf-8") as f:
        json.dump(man, f, ensure_ascii=False, indent=1)
    return {"dossier": d, "copies": n, "octets": octets, "rates": rates}


# ------------------------------------------------------------------ l'autre poste
def trouver(dossier):
    """Le dossier emporté : celui qu'on montre, ou celui qu'il contient ; "" sinon."""
    for d in (dossier, os.path.join(dossier or "", NOM)):
        m = lire(d)
        if m:
            return d
    return ""


def lire(d):
    try:
        with open(os.path.join(d, "manifeste.json"), encoding="utf-8") as f:
            m = json.load(f)
        return m if m.get("philcut_emporte") else None
    except (OSError, ValueError, AttributeError):
        return None


def _traducteur(regles):
    """Un chemin de l'ancien poste devient celui du nouveau. regles : [(ancien, nouveau)], dossiers ou fichiers."""
    regles = sorted(((_plat(a), b) for a, b in regles), key=lambda x: -len(x[0]))

    def un(t):
        if len(t) < 4 or ("/" not in t and "\\" not in t):
            return t
        p = _plat(t)
        for a, b in regles:
            if p == a:
                return b
            if p.startswith(a + "/"):
                return os.path.join(b, *[x for x in t.replace("\\", "/")[len(a):].split("/") if x])
        return t

    def tous(x):
        if isinstance(x, str):
            return un(x)
        if isinstance(x, list):
            return [tous(y) for y in x]
        if isinstance(x, dict):
            return {un(k): tous(v) for k, v in x.items()}
        return x
    return tous


def _dedans(racine, rel):
    """Le chemin d'arrivée, jamais hors de son dossier (le manifeste vient d'un disque)."""
    p = os.path.abspath(os.path.join(racine, *str(rel).replace("\\", "/").split("/")))
    if os.path.commonpath([os.path.abspath(racine), p]) != os.path.abspath(racine):
        raise ValueError(_("Dossier emporté illisible."))
    return p


def reprendre(params, dossier, ou, avec_reglages=True, progression=None, arret=lambda: False):
    """Tout retrouver ici. ou : le dossier où ranger projets et vidéos. Renvoie {"ajoutes", "deja", "projets": [chemins], "rates"}."""
    from . import reglages
    from .config import dossier_donnees
    d = trouver(dossier)
    man = lire(d) if d else None
    if not man:
        raise ValueError(_("Ce dossier n'a pas été fait par « Emporter tout PhilCut »."))
    D, S = dossier_donnees(), partage(params)
    regles, a_faire = [(man["donnees"], D), (man["partage"], S)], []
    for a, rel in (man.get("videos") or {}).items():
        src = _dedans(d, rel)
        if os.path.isfile(a) and os.path.isfile(src) and os.path.getsize(a) == os.path.getsize(src):
            continue                                             # même vidéo, déjà à la même place
        dst = _dedans(os.path.join(ou, "Videos"), rel.split("/", 1)[1])
        regles.append((a, dst))
        a_faire.append((src, dst))
    pj = []
    for a, rel in (man.get("projets") or {}).items():
        src, dst = _dedans(d, rel), _dedans(os.path.join(ou, "Projets"), rel.split("/", 1)[1])
        if os.path.isfile(a) and os.path.isfile(src) and not _vieux(src, a):
            pj.append(a)
            continue
        regles.append((a, dst))
        pj.append(dst)
        a_faire.append((src, dst))
    autre = man.get("systeme") != sys.platform
    for bout, racine in (("donnees", D), ("partage", S)):
        r = os.path.join(d, bout)
        for p, rel in _fichiers(r) if os.path.isdir(r) else []:
            tete = rel.replace(os.sep, "/").split("/")
            if tete[0] in SAUF or (autre and tete[0] in LOURDS and "modeles" not in tete):      # les moteurs d'un autre système ne servent pas ici
                continue
            a_faire.append((p, _dedans(racine, rel)))
    a_faire = [(s, t) for s, t in a_faire if os.path.isfile(s)]
    neufs = [(s, t) for s, t in a_faire if not os.path.exists(t)]
    total = sum(os.path.getsize(s) for s, _t in neufs)
    os.makedirs(ou, exist_ok=True)
    for racine in {ou, D}:
        if total > shutil.disk_usage(racine).free - 200_000_000:
            raise ValueError(_("Il manque de la place sur ce poste : {a} à copier, {b} libres.", a=lisible(total), b=lisible(shutil.disk_usage(racine).free)))
    tous, av, rates = _traducteur(regles), _avance(total, progression), []
    for s, t in neufs:
        try:
            if s.lower().endswith((".json", ".philcut")) and os.path.getsize(s) < 60_000_000:
                _recopier_json(s, t, tous)
                av(os.path.getsize(s), os.path.basename(s))
            else:
                _copier(s, t, arret, lambda k, s=s: av(k, os.path.basename(s)))
        except OSError as e:
            rates.append((s, str(e)[:120]))
        if arret():
            raise Arret()
    if avec_reglages:
        try:
            with open(os.path.join(d, "reglages.json"), encoding="utf-8") as f:
                r = json.load(f)
            r["communs"] = {k: v for k, v in (r.get("communs") or {}).items() if not (k == "comptes" and params.get("comptes"))}
            reglages.appliquer(params, tous(r), communs=True, poste=False, secrets=False)
        except (OSError, ValueError):
            rates.append(("reglages.json", _("illisible")))
    pj = [p for p in pj if os.path.isfile(p)]
    params["recents"] = list(dict.fromkeys(list(params.get("recents") or []) + pj))[:50]
    params.enregistrer()
    return {"ajoutes": len(neufs) - len(rates), "deja": len(a_faire) - len(neufs), "projets": pj, "rates": rates}


def _recopier_json(src, dst, tous):
    """Les chemins écrits dans un projet ou une fiche suivent le nouveau poste ; un fichier qui n'est pas du JSON est copié tel quel."""
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    try:
        with open(src, encoding="utf-8") as f:
            d = json.load(f)
    except (ValueError, UnicodeDecodeError):
        shutil.copy2(src, dst)
        return
    neuf = tous(d)
    if neuf == d:
        shutil.copy2(src, dst)
        return
    with open(dst + ".part", "w", encoding="utf-8") as f:
        json.dump(neuf, f, ensure_ascii=False, indent=1)
    shutil.copystat(src, dst + ".part")
    os.replace(dst + ".part", dst)


def lisible(o):
    return f"{o / 1e9:.1f} Go".replace(".", ",") if o >= 1e9 else f"{max(0, round(o / 1e6))} Mo"
