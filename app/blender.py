"""Blender pour le brouillon 3D (1.4.88). PhilCut s'en sert sans fenêtre (rendu en arrière-plan).

Demande de Philippe (10/12) : « rien à faire à la main », la version portable de PhilCut reste portable : Blender est
téléchargé par PhilCut (version portable officielle de blender.org, environ 400 Mo) dans son dossier des IA, sur demande, la
taille annoncée. Un Blender déjà installé sur le poste est utilisé s'il est assez récent.
"""
import os
import re
import shutil
import subprocess
import sys

from .langue import _

VERSIONS = ("5.3.1", "5.3.0", "5.2.0", "5.1.1", "5.0.1")       # la plus récente d'abord ; la première trouvée est prise
VERSION_MINI = (4, 2)
TAILLE_MO = 400                 # 425 Mo pour la 5.3.1 Windows (essai du 10/12)
MIROIRS = ("https://download.blender.org/release", "https://mirrors.ocf.berkeley.edu/blender/release")


def _systeme():
    if sys.platform.startswith("win"):
        return "windows"
    return "macos" if sys.platform == "darwin" else "linux"


def nom_archive(version, systeme=None):
    s = systeme or _systeme()
    if s == "windows":
        return f"blender-{version}-windows-x64.zip"
    if s == "linux":
        return f"blender-{version}-linux-x64.tar.xz"
    return ""


def adresse(version, systeme=None, miroir=MIROIRS[0]):
    a, b = version.split(".")[:2]
    nom = nom_archive(version, systeme)
    return f"{miroir}/Blender{a}.{b}/{nom}" if nom else ""


def dossier():
    from . import packs_ia as P
    return os.path.join(P.dossier(), "blender")


def _exe_dans(d):
    nom = "blender.exe" if _systeme() == "windows" else "blender"
    p = os.path.join(d, nom)
    return p if os.path.isfile(p) else ""


def _installes_poste():
    """Les Blender déjà installés sur le poste (Program Files, PATH)."""
    out = []
    if _systeme() == "windows":
        for racine in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", "")):
            base = os.path.join(racine, "Blender Foundation") if racine else ""
            if base and os.path.isdir(base):
                for v in sorted(os.listdir(base), reverse=True):
                    e = _exe_dans(os.path.join(base, v))
                    if e:
                        out.append(e)
    w = shutil.which("blender")
    if w:
        out.append(w)
    return out


def _version_de(exe):
    try:
        r = subprocess.run([exe, "-b", "--factory-startup", "--version"], capture_output=True, text=True, errors="replace",
                           timeout=60, **_options())
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(r"Blender\s+(\d+)\.(\d+)", r.stdout or "")
    return (int(m.group(1)), int(m.group(2))) if m else None


def trouver(params=None):
    """Le chemin de Blender utilisable, ou "" : celui choisi dans les réglages, celui de PhilCut, puis celui du poste."""
    choisi = (params or {}).get("blender_chemin") or ""
    if choisi and os.path.isfile(choisi):
        return choisi
    d = dossier()
    if os.path.isdir(d):
        for v in sorted(os.listdir(d), reverse=True):
            e = _exe_dans(os.path.join(d, v))
            if e:
                return e
    for e in _installes_poste():
        v = _version_de(e)
        if v and v >= VERSION_MINI:
            return e
    return ""


CLE = "blender"                    # 1.4.90 : dans la file des téléchargements, comme les IA (Préférences › IA locale)


def nom():
    return _("Blender {v} (brouillon 3D, logiciel libre)", v=VERSIONS[0])


def taille_octets():
    return TAILLE_MO * 1024 * 1024 + 25 * 1024 * 1024


def installe_ici():
    """Le Blender téléchargé par PhilCut (dans son dossier), ou "" : c'est le seul que PhilCut peut retirer."""
    d = dossier()
    if os.path.isdir(d):
        for v in sorted(os.listdir(d), reverse=True):
            e = _exe_dans(os.path.join(d, v))
            if e:
                return e
    return ""


def supprimer():
    """Retire le Blender de PhilCut (jamais celui installé à part sur le poste)."""
    shutil.rmtree(dossier(), ignore_errors=True)


def installer(progression=None, arret=lambda: False):
    """Télécharge et décompresse Blender dans le dossier de PhilCut ; renvoie le chemin de l'exécutable."""
    from . import packs_ia as P
    if _systeme() == "macos":
        raise RuntimeError(_("Sur Mac, installez Blender depuis blender.org : PhilCut le trouvera."))
    import urllib.request
    derniere = None
    for version in VERSIONS:
        for miroir in MIROIRS:
            url = adresse(version, miroir=miroir)
            try:
                req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "PhilCut"})
                with urllib.request.urlopen(req, timeout=20) as r:
                    taille = int(r.headers.get("Content-Length") or 0)
            except Exception as e:      # noqa: BLE001 : version absente de ce miroir : on essaie la suivante
                derniere = e
                continue
            cible = os.path.join(dossier(), version)
            archive = os.path.join(dossier(), nom_archive(version))
            P._telecharger(url, archive, taille, "", lambda f, *_a: progression and progression(0.9 * f,
                           _("Téléchargement de Blender {v}…", v=version)), arret)
            if progression:
                progression(0.92, _("Décompression de Blender…"))
            if os.path.isdir(cible):
                shutil.rmtree(cible, ignore_errors=True)
            P.extraire(archive, cible)
            try:
                os.remove(archive)
            except OSError:
                pass
            exe = _exe_dans(cible)
            if not exe:
                raise RuntimeError(_("Blender décompressé, mais introuvable dans {d}.", d=cible))
            if _systeme() != "windows":
                os.chmod(exe, 0o755)
            if progression:
                progression(1.0, _("Blender {v} installé.", v=version))
            return exe
    raise RuntimeError(_("Blender introuvable sur blender.org : {e}", e=derniere))


def _options():
    from . import packs_ia as P
    return {k: v for k, v in P._options_processus().items() if k != "preexec_fn"}


def script():
    """Le script lancé par Blender. Dans la version tout-en-un, il est livré comme fichier à part (--add-data), car PyInstaller
    n'y met que du code compilé (erreur de Philippe le 10/12 à 23 h 21 : « blender_scene.py could not be opened »)."""
    ici = os.path.join(os.path.dirname(os.path.abspath(__file__)), "blender_scene.py")
    if os.path.isfile(ici) or not getattr(sys, "frozen", False):
        return ici
    return os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(sys.executable)), "app", "blender_scene.py")


def rendre(scene_json, dossier_sortie, params=None, progression=None, arret=lambda: False, delai=1800):
    if not os.path.isfile(script()):
        raise RuntimeError(_("Le script du brouillon 3D manque dans cette version de PhilCut ({c}) : mettez PhilCut à jour.",
                             c=script()))
    """Rend la scène (fichier JSON déjà vérifié) en images PNG et positions.json dans dossier_sortie."""
    exe = trouver(params)
    if not exe:
        raise RuntimeError(_("Blender n'est pas encore sur ce poste : « Installer Blender » (environ {t} Mo, gratuit).",
                             t=TAILLE_MO))
    cmd = [exe, "-b", "--factory-startup", "-noaudio", "--python-exit-code", "1", "-P", script(), "--", scene_json,
           dossier_sortie, "workbench"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace",
                            stdin=subprocess.DEVNULL, **_options())
    lignes = []
    import time
    debut = time.time()
    try:
        for ligne in proc.stdout:
            lignes.append(ligne.rstrip())
            lignes = lignes[-60:]
            m = re.search(r"PHILCUT_IMAGE (\d+)/(\d+)", ligne)
            if m and progression:
                progression(int(m.group(1)) / max(1, int(m.group(2))),
                            _("Brouillon 3D : image {k} sur {n}", k=m.group(1), n=m.group(2)))
            if arret() or time.time() - debut > delai:
                proc.kill()
                raise InterruptedError()
        code = proc.wait()
    finally:
        if proc.poll() is None:
            proc.kill()
    if code != 0:
        utiles = [x for x in lignes if re.search(r"Error|error|Traceback|PHILCUT_REPLI", x)] or lignes
        raise RuntimeError(_("Blender s'est arrêté : {e}", e="\n".join(utiles[-8:])[-600:]))
    return dossier_sortie
