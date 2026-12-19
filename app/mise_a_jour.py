"""Mises a jour de PhilCut.

Deux sources possibles (Parametres) :
 - "github"  : derniere version publiee sur GitHub (Releases du depot PhilCut) ;
 - "dossier" : un fichier PhilCut_version.json depose dans <Drive>/PhilCut,
               pratique pour mettre a jour toutes ses machines sans Internet direct.

Application :
 - version portable : le nouveau zip est decompresse puis recopie par-dessus le programme
   une fois PhilCut ferme (le dossier 'donnees' et portable.txt sont conserves) ;
 - version installee : l'installateur se lance en mode silencieux ;
 - Linux : simple avertissement pour l'instant.
"""
import json, os, re, subprocess, sys, tempfile, time, urllib.error, urllib.request, zipfile
from .config import VERSION, est_portable, dossier_programme
from .langue import _

DEPOT = "PhilouElChapo/PhilCut"


def _v(t):
    return tuple(int(x) for x in t.lstrip("vV").split(".") if x.isdigit())


class _SansRedirection(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def _statut(url):
    """(code HTTP, adresse de redirection) sans suivre la redirection."""
    from .reseau import ouvrir
    try:
        with ouvrir(urllib.request.Request(url, method="HEAD", headers={"User-Agent": "PhilCut"}), 10,
                    _SansRedirection) as r:
            return r.status, r.headers.get("Location", "")
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Location", "") if e.headers else ""


def _depuis_page(nom):
    """Sans l'API de GitHub (limitee a 60 demandes par heure et par adresse Internet : vite atteint avec deux postes
    derriere la meme box) : la page « derniere version » redirige vers .../tag/vX.Y.Z."""
    code, ou = _statut(f"https://github.com/{DEPOT}/releases/latest")
    tag = (ou or "").rstrip("/").rsplit("/", 1)[-1]
    if code not in (301, 302, 303, 307, 308) or not tag.lower().startswith("v"):
        raise ValueError(f"GitHub {code}")
    paquet = f"https://github.com/{DEPOT}/releases/download/{tag}/{nom}"
    code, _ou = _statut(paquet)
    if code == 404:
        paquet = None                                       # version annoncee, paquet pas encore depose
    elif code not in (200, 301, 302, 303, 307, 308):
        raise ValueError(f"GitHub {code}")
    return tag, paquet, ""


def chercher(params):
    """Version plus recente : (version, paquet, notes). A jour : None.
    Sinon un dict : {"preparation": version} (publiee, paquet en cours de fabrication) ou {"erreur": texte}
    (pas de reponse : on ne pretend plus que tout est a jour)."""
    source = params.get("maj_source", "github")
    nom = "PhilCut_portable.zip" if est_portable() else "PhilCut_Setup.exe"
    try:
        from .bibliotheque import dossier_philcut_drive
        dd = dossier_philcut_drive(params) if source == "dossier" else None
        if dd:
            p = os.path.join(dd, "PhilCut_version.json")
            with open(p, encoding="utf-8") as f:
                info = json.load(f)
            version = info["version"]
            paquet = os.path.join(dd, info["portable" if est_portable() else "installateur"])
            notes = info.get("notes", "")
        else:
            try:
                req = urllib.request.Request(f"https://api.github.com/repos/{DEPOT}/releases/latest",
                                             headers={"User-Agent": "PhilCut", "Accept": "application/vnd.github+json"})
                from .reseau import ouvrir
                with ouvrir(req, 10) as r:
                    info = json.load(r)
                version = info["tag_name"]
                paquet = next((a["browser_download_url"] for a in info.get("assets", []) if a["name"] == nom), None)
                notes = info.get("body", "")
            except Exception:                               # noqa: BLE001 (limite de l'API, panne passagere)
                version, paquet, notes = _depuis_page(nom)
        if _v(version) > _v(VERSION):
            if not paquet:
                return {"preparation": version.lstrip("vV")}
            return version, paquet, notes
    except Exception as e:                                  # noqa: BLE001
        return {"erreur": str(e) or e.__class__.__name__}
    return None


def dossier_telechargement():
    """1.4.163 : un dossier fixe, pour reprendre un téléchargement coupé au lieu de tout recommencer."""
    from .config import dossier_donnees
    d = os.path.join(dossier_donnees(), "mise_a_jour")
    os.makedirs(d, exist_ok=True)
    return d


def recuperer(paquet, progression=None, arret=lambda: False, essais=6, attente=lambda s: time.sleep(s), ouvrir=None):
    """Telecharge le paquet (ou le prend dans le dossier synchronise). progression(fait, total).
    1.4.163 (Philippe, 19/12 : « paquet incomplet » pendant une coupure du réseau) : le téléchargement reprend là où il s'est
    arrêté (demande « Range »), plusieurs fois s'il le faut, en attendant que le réseau revienne ; un téléchargement coupé
    reste sur le disque et reprend au prochain essai."""
    if os.path.exists(paquet):
        return paquet
    if ouvrir is None:
        from .reseau import ouvrir
    nom = os.path.basename(paquet.split("?")[0])
    version = re.search(r"/download/([^/]+)/", paquet)
    dest = os.path.join(dossier_telechargement(), (version.group(1) + "_" if version else "") + nom)
    for vieux in os.listdir(os.path.dirname(dest)):       # anciens téléchargements d'autres versions : retirés
        if vieux != os.path.basename(dest) and vieux.endswith(nom):
            try:
                os.remove(os.path.join(os.path.dirname(dest), vieux))
            except OSError:
                pass
    total, derniere = 0, None
    for essai in range(max(1, essais)):
        if arret():
            raise RuntimeError("annule")
        fait = os.path.getsize(dest) if os.path.exists(dest) else 0
        if total and fait >= total:
            break
        entetes = {"User-Agent": "PhilCut"}
        if fait:
            entetes["Range"] = f"bytes={fait}-"
        try:
            req = urllib.request.Request(paquet, headers=entetes)
            with ouvrir(req, 60) as r:
                code = getattr(r, "status", None) or r.getcode()
                longueur = int(r.headers.get("Content-Length") or 0)
                if fait and code == 206:
                    total = fait + longueur
                    mode = "ab"
                else:                                        # le serveur repart du début
                    total, fait, mode = longueur, 0, "wb"
                with open(dest, mode) as f:
                    while True:
                        if arret():
                            raise RuntimeError("annule")
                        b = r.read(1 << 20)
                        if not b:
                            break
                        f.write(b)
                        fait += len(b)
                        if progression:
                            progression(fait, total)
            if not total or fait >= total:
                break
        except RuntimeError:
            raise
        except Exception as e:                               # noqa: BLE001 (réseau coupé : on attend et on reprend)
            derniere = e
            if essai < essais - 1:
                attente(min(60, 5 * (essai + 1)))
    if os.path.exists(dest) and fichier_valide(dest):
        return dest
    if derniere is not None:
        raise RuntimeError(_("téléchargement interrompu (réseau coupé ?) ; il reprendra là où il s'est arrêté au prochain "
                             "essai"))
    try:
        os.remove(dest)                                      # fichier abîmé : on repartira de zéro
    except OSError:
        pass
    raise RuntimeError(_("paquet incomplet : il sera téléchargé de nouveau au prochain essai"))


def fichier_valide(f):
    if f.lower().endswith(".zip"):
        try:
            with zipfile.ZipFile(f) as z:
                return "PhilCut.exe" in z.namelist()
        except zipfile.BadZipFile:
            return False
    return os.path.getsize(f) > 10_000_000


def debloquer():
    """Windows marque les fichiers sortis d'un zip telecharge (« Mark of the Web ») : d'ou l'avertissement
    « L'editeur n'a pas pu etre verifie » a chaque lancement. PhilCut ayant deja ete lance par
    l'utilisateur, on retire cette marque de ses propres fichiers (comme Proprietes > Debloquer)."""
    if not possible():
        return 0
    n = 0
    for base, _d, fichiers in os.walk(dossier_programme()):
        for f in fichiers:
            if f.lower().endswith((".exe", ".dll", ".pyd")):
                try:
                    os.remove(os.path.join(base, f) + ":Zone.Identifier")
                    n += 1
                except OSError:
                    pass
    return n


def possible():
    return sys.platform == "win32" and getattr(sys, "frozen", False)


def appliquer(fichier):
    """Lance la mise a jour a partir du paquet deja telecharge ; PhilCut doit se fermer juste apres."""
    if not possible():
        return False
    prog = dossier_programme()
    attente = (f":attente\r\ntasklist /FI \"PID eq {os.getpid()}\" | find \"{os.getpid()}\" >nul && (timeout /t 1 >nul & goto attente)\r\n")
    if fichier.lower().endswith(".exe"):
        # L'installateur attend que PhilCut soit fermé (plus de fermeture forcée par Windows pendant l'arrêt), puis on relance.
        script = os.path.join(tempfile.mkdtemp(), "maj_philcut.bat")
        with open(script, "w", encoding="mbcs") as f:
            f.write("@echo off\r\n" + attente
                    + f'start "" /wait "{fichier}" /SILENT /SUPPRESSMSGBOXES /NORESTART\r\n'
                    + f'start "" "{os.path.join(prog, "PhilCut.exe")}"\r\n')
        subprocess.Popen(["cmd", "/c", script], creationflags=0x08000000, close_fds=True)
        return True
    tmp = tempfile.mkdtemp()
    with zipfile.ZipFile(fichier) as z:
        z.extractall(tmp)
    script = os.path.join(tmp, "maj_philcut.bat")
    with open(script, "w", encoding="mbcs") as f:
        f.write("@echo off\r\n"
                "echo Mise a jour de PhilCut...\r\n" + attente +
                f'robocopy "{tmp}" "{prog}" /E /R:5 /W:1 /XD donnees /XF portable.txt maj_philcut.bat >nul\r\n'
                f'start "" "{os.path.join(prog, "PhilCut.exe")}"\r\n')
    subprocess.Popen(["cmd", "/c", script], creationflags=0x08000000, close_fds=True)
    return True
