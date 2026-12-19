"""1.4.163 (Philippe, 19/12 : « Essai impossible : No module named 'pkg_resources' ») : remplaçant de pkg_resources pour les
moteurs sur ce poste. setuptools 81 et plus ne fournit plus pkg_resources ; certaines bibliothèques anciennes l'importent
encore pour lire un numéro de version ou un fichier de données. PhilCut écrit ce fichier sous le nom « pkg_resources.py »
dans un dossier à part et ne l'ajoute au chemin du moteur qu'après un échec dû à ce module manquant."""
import importlib.metadata as _md
import os as _os
import sys as _sys


class DistributionNotFound(Exception):
    pass


class VersionConflict(Exception):
    pass


class _Distribution:
    def __init__(self, nom):
        try:
            self.version = _md.version(nom)
        except _md.PackageNotFoundError as e:
            raise DistributionNotFound(nom) from e
        self.project_name = self.key = nom

    def __repr__(self):
        return f"{self.project_name} {self.version}"


def get_distribution(nom):
    nom = str(nom).split("=")[0].split("<")[0].split(">")[0].strip()
    return _Distribution(nom)


def require(*noms):
    return [get_distribution(n) for n in noms]


def _dossier(paquet):
    m = _sys.modules.get(paquet) or __import__(paquet)
    return _os.path.dirname(getattr(m, "__file__", "") or "")


def resource_filename(paquet, chemin):
    return _os.path.join(_dossier(paquet), *str(chemin).split("/"))


def resource_exists(paquet, chemin):
    return _os.path.exists(resource_filename(paquet, chemin))


def resource_stream(paquet, chemin):
    return open(resource_filename(paquet, chemin), "rb")


def resource_string(paquet, chemin):
    with resource_stream(paquet, chemin) as f:
        return f.read()


def resource_listdir(paquet, chemin):
    return _os.listdir(resource_filename(paquet, chemin))


def parse_version(v):
    try:
        from packaging.version import Version
        return Version(str(v))
    except Exception:      # noqa: BLE001
        return tuple(int(x) if x.isdigit() else x for x in str(v).replace("-", ".").split("."))


def iter_entry_points(groupe, nom=None):
    try:
        eps = _md.entry_points(group=groupe)
    except TypeError:
        eps = _md.entry_points().get(groupe, [])
    return [e for e in eps if nom is None or e.name == nom]


def declare_namespace(_nom):
    return None


working_set = []
