"""Calcul GPU « haut de gamme » chez Modal (1.4.96).

Décision de Philippe (11/12, 10 h 42) : « on fait Modal (30 $ de calcul offerts chaque mois, payé à la seconde au-delà),
Windows et Linux ; abandon de Colab, mais l'idée est reprise : une option en plus pour générer un super truc. On fait avec nos
outils, et si on veut un super truc bien léché, on peut utiliser ça. » Puis (11 h 01) : « le jeton Modal, dans Préférences › IA,
comme d'habitude » : rangé dans le coffre du système, jamais en clair.

Le jeton s'écrit « identifiant:secret » (ak-…:as-…), comme celui de Higgsfield. Rien ne part chez Modal sans un clic, prix
(temps de carte graphique) annoncé avant.
"""
from .langue import _

SERVEUR = "https://api.modal.com"


def jeton(texte):
    """« ak-…:as-… » → (identifiant, secret), ou None si la forme ne va pas."""
    t = (texte or "").strip().replace(" ", "")
    if ":" not in t:
        return None
    i, s = t.split(":", 1)
    return (i, s) if i and s else None


def disponible():
    """Le module Modal est-il dans cette version de PhilCut ?"""
    try:
        import modal  # noqa: F401
        return True
    except Exception:       # noqa: BLE001
        return False


def verifier(texte):
    """(bon, message) : le jeton est demandé à Modal (gratuit, quelques secondes)."""
    j = jeton(texte)
    if j is None:
        return False, _("Ecrivez le jeton sous la forme identifiant:secret (ak-…:as-…), comme Modal l'affiche à sa création.")
    if not disponible():
        return False, _("Le module Modal n'est pas encore dans cette version de PhilCut : le jeton est gardé, il servira dès "
                        "la prochaine version.")
    try:
        from modal.client import Client
        Client.verify(SERVEUR, j)
        return True, _("✓ Jeton Modal accepté.")
    except Exception as e:       # noqa: BLE001
        t = str(e)
        if "token" in t.lower() or "auth" in t.lower() or "unauthenticated" in t.lower():
            return False, _("Modal refuse ce jeton : vérifiez l'identifiant et le secret (modal.com › Settings › API Tokens).")
        return False, _("Modal ne répond pas ({e}). Vérifiez la connexion, puis réessayez.", e=t[:160])
