"""1.4.96 : essai réel du module Modal, en Python et dans un exécutable PyInstaller (Windows et Linux).

Sans compte : un faux jeton est envoyé à Modal ; la réponse attendue est un refus du jeton, ce qui prouve que le module se
charge, que le réseau passe et que Modal répond. Avec le secret MODAL_JETON (identifiant:secret), le vrai jeton est accepté."""
import os
import sys

try:                                     # console Windows : les accents et ✓ s'affichent sans planter
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:      # noqa: BLE001
    pass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(getattr(sys, "_MEIPASS", None) and sys.executable or __file__))))
sys.path.insert(0, getattr(sys, "_MEIPASS", os.getcwd()))
from app import calcul_modal as CM  # noqa: E402

print("module Modal :", "présent" if CM.disponible() else "ABSENT")
ok_faux, t = CM.verifier("ak-fauxfauxfaux:as-fauxfauxfaux")
print("faux jeton :", ok_faux, t)
reussi = CM.disponible() and not ok_faux and "refuse" in t
vrai = os.environ.get("MODAL_JETON", "")
if vrai:
    ok, t2 = CM.verifier(vrai)
    print("vrai jeton :", ok, t2)
    reussi = reussi and ok
print("RESULTAT:", "OK" if reussi else "ECHEC")
sys.exit(0 if reussi else 1)
