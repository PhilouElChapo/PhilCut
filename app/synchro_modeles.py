"""1.4.220 (Philippe, 27/12 : « oui, mais si case cochée, et case copie automatique quand PhilCut ne fait rien ; peut-on envoyer par
morceaux ») : les modèles de voix appris (environ 400 Mo) vers le lieu de synchronisation, et retour sur les autres postes.
- Rien ne part sans la case « synchro_modeles ». Avec « synchro_modeles_repos », seulement quand PhilCut est au repos.
- Google Drive : morceaux de 1 Mo ; l'arrêt se fait entre deux morceaux, et la suite reprend au même endroit, même après une fermeture.
- Les autres lieux (NAS, pCloud, OneDrive…) reçoivent chaque modèle d'un seul tenant.
- Rien n'est jamais supprimé, ni ici ni là-bas."""
import datetime
import json
import os
import posixpath
import threading

from . import distant, miroir
from .langue import _

MORCEAU = 4 * 262_144                 # 1 Mo (multiple de 256 Ko, exigé par le Drive) : environ 10 s sur une ligne ADSL
_VERROU = threading.Lock()


def voulu(params):
    return bool((params or {}).get("synchro_modeles", False))


def _racines(compte):
    base = miroir.dossier_miroir(compte)
    return os.path.join(base, "PhilCut"), os.path.join(base, "modeles.json")


def _lire(chemin):
    try:
        with open(chemin, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _ecrire(chemin, etat):
    with open(chemin + ".tmp", "w", encoding="utf-8") as f:
        json.dump(etat, f, indent=1)
    os.replace(chemin + ".tmp", chemin)


def signature(chemin):
    s = os.stat(chemin)
    return [s.st_size, s.st_mtime_ns]


def locaux(racine):
    out = {}
    for d, sous, fichiers in os.walk(racine):
        sous[:] = [x for x in sous if x != "_corbeille"]
        for n in fichiers:
            if n.endswith(miroir.LOURDS):
                out[os.path.relpath(os.path.join(d, n), racine).replace(os.sep, "/")] = os.path.join(d, n)
    return out


def _distants(e, base):
    """{rel: (taille, date, md5)} des modèles rangés là-bas, dans la bibliothèque de voix."""
    out, voix = {}, posixpath.join(base, "creations_partagees/voix")
    for ident, x in e.modifies(voix).items():
        if x[2]:
            for n, f in e.modifies(posixpath.join(voix, ident)).items():
                if n.endswith(miroir.LOURDS) and not f[2]:
                    out[f"creations_partagees/voix/{ident}/{n}"] = (f[0], f[1], f[3] if len(f) > 3 else "")
    return out


def _date(iso):
    try:
        return datetime.datetime.fromisoformat(str(iso).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def a_faire(ici, la, etat):
    """[(« envoyer » | « recevoir », rel)] ; range dans `etat` ce qui est déjà identique."""
    out = []
    for rel in sorted(set(ici) | set(la)):
        s = etat.get(rel) or {}
        sig = signature(ici[rel]) if rel in ici else None
        d = la.get(rel)
        fait = s.get("fait")
        if d is None:
            if not fait:                                   # déjà envoyé puis retiré là-bas : on ne le renvoie pas de force
                out.append(("envoyer", rel))
            elif fait != sig:
                out.append(("envoyer", rel))
        elif sig is None:
            if not fait:                                   # il a été ici puis retiré : on ne le ramène pas
                out.append(("recevoir", rel))
        elif fait == sig and s.get("date") == d[1]:
            continue
        elif d[0] == sig[0] and (not d[2] or d[2] == miroir._md5(ici[rel])):
            etat[rel] = {"fait": sig, "date": d[1]}
        elif fait == sig:
            out.append(("recevoir", rel))                  # changé là-bas seulement
        elif fait or sig[1] / 1e9 > _date(d[1]):
            out.append(("envoyer", rel))
        else:
            out.append(("recevoir", rel))
    return out


def _envoyer(e, chemin, dp, s, garder, libre, dire):
    sig = signature(chemin)
    total = sig[0]
    if not hasattr(e, "session_morceaux"):
        dire(0, total)
        e.envoyer(chemin, dp)
        return True
    fait = 0
    if s.get("session") and s.get("sig") == sig:
        try:
            fait = e.morceau(s["session"], b"", 0, total)
        except distant.ErreurDistant:
            if e.dernier_code is None:                     # réseau absent : la session est peut-être encore bonne
                raise
            s.pop("session", None)                         # session périmée : on repart de zéro
    if not s.get("session") or s.get("sig") != sig:
        s.update(session=e.session_morceaux(dp, total), sig=sig)
        fait = 0
    garder()
    with open(chemin, "rb") as f:
        while fait < total:
            dire(fait, total)
            if not libre():
                return False
            f.seek(fait)
            n = e.morceau(s["session"], f.read(min(MORCEAU, total - fait)), fait, total)
            if n <= fait:
                raise distant.ErreurDistant(_("Le Drive n'avance plus : nouvel essai plus tard."))
            fait = n
    return signature(chemin) == sig                        # réappris pendant l'envoi : le nouveau partira ensuite


def _recevoir(e, dp, cible, d, libre, dire):
    """Le modèle arrive à part, il est contrôlé, puis il prend sa place."""
    import hashlib
    from .config import dossier_donnees
    att = os.path.join(dossier_donnees(), "voix_modal")
    os.makedirs(att, exist_ok=True)
    tmp = os.path.join(att, hashlib.sha1((dp + str(d[1])).encode()).hexdigest()[:16] + ".recu")
    if hasattr(e, "lire_morceau"):
        with open(tmp, "ab") as f:
            while f.tell() < d[0]:
                dire(f.tell(), d[0])
                if not libre():
                    return False
                bout = e.lire_morceau(dp, f.tell(), min(MORCEAU, d[0] - f.tell()))
                if not bout:
                    raise distant.ErreurDistant(_("fichier incomplet"))
                f.write(bout)
                f.flush()
    else:
        dire(0, d[0])
        e.telecharger(dp, tmp)
    from .calcul_modal import _sain
    if (d[0] and os.path.getsize(tmp) != d[0]) or (d[2] and miroir._md5(tmp) != d[2]) or not _sain(tmp):
        os.remove(tmp)
        raise distant.ErreurDistant(_("fichier abîmé pendant le trajet"))
    os.makedirs(os.path.dirname(cible), exist_ok=True)
    try:
        os.replace(tmp, cible)
    except OSError:
        import shutil
        shutil.copyfile(tmp, cible)
        os.remove(tmp)
    return True


def avancer(params, compte=None, libre=lambda: True, dire=lambda sens, fait, total: None, emplacement=None):
    """Fait avancer la copie tant que `libre()` est vrai. Renvoie (modèles envoyés, reçus, reste-t-il quelque chose)."""
    compte = compte or miroir.compte_drive(params)
    if not voulu(params) or not compte or not _VERROU.acquire(blocking=False):
        return 0, 0, False
    try:
        racine, fe = _racines(compte)
        etat, base = _lire(fe), miroir.racine_distante(compte)
        ici = locaux(racine)
        if not libre():
            return 0, 0, True
        e = emplacement or distant.emplacement(compte)
        la, envoyes, recus = _distants(e, base), 0, 0
        faire = a_faire(ici, la, etat)
        _ecrire(fe, etat)
        for sens, rel in faire:
            dp, s = posixpath.join(base, rel), etat.setdefault(rel, {})
            if sens == "envoyer":
                ok = _envoyer(e, ici[rel], dp, s, lambda: _ecrire(fe, etat), libre, lambda f, t: dire("envoyer", f, t))
            else:
                ok = _recevoir(e, dp, os.path.join(racine, *rel.split("/")), la[rel], libre, lambda f, t: dire("recevoir", f, t))
            if not ok:
                return envoyes, recus, True
            chemin = os.path.join(racine, *rel.split("/"))
            d = e.modifies(posixpath.dirname(dp)).get(posixpath.basename(dp)) if sens == "envoyer" else la[rel]
            etat[rel] = {"fait": signature(chemin), "date": d[1] if d else ""}
            _ecrire(fe, etat)
            envoyes, recus = envoyes + (sens == "envoyer"), recus + (sens == "recevoir")
            miroir.journal(f"modèle de voix {rel} : {'envoyé' if sens == 'envoyer' else 'reçu'}")
        return envoyes, recus, False
    finally:
        _VERROU.release()


class Repos:
    """PhilCut ne fait rien : aucun calcul, aucune lecture, et la souris n'a pas bougé depuis une minute (ou une autre fenêtre est devant)."""
    ATTENTE = 60.0

    def __init__(self, fenetre):
        import time
        self.f, self.pos, self.depuis = fenetre, None, time.monotonic()

    def regarder(self):
        import time
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QCursor, QGuiApplication
        from . import taches
        maintenant, p = time.monotonic(), QCursor.pos()
        devant = QGuiApplication.applicationState() == Qt.ApplicationActive
        occupe = any(isinstance(t, taches.Tache) and t.isRunning() and not getattr(t, "de_fond", False) for t in list(taches._EN_COURS)) \
            or any(getattr(getattr(ed, "apercu", None), "en_lecture", False) for ed in self.f.editeurs())
        if occupe or (devant and p != self.pos):
            self.depuis = maintenant
        self.pos = p
        return not occupe and (not devant or maintenant - self.depuis >= self.ATTENTE)
