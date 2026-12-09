"""1.4.82 (Philippe, 09/12/2026, « garde ceci en règle générale ») : chaque fois qu'on pose des boutons, on vérifie qu'on les
voit tous dans la fenêtre et que ce qui est écrit dessus n'est pas coupé. Police agrandie (écran à 125-150 %) et fenêtre de
1024 × 768."""
import os
import tempfile
import unittest

import commun
app = commun.application()
from PySide6.QtGui import QFont
_AVANT = QFont(app.font())        # police agrandie le temps de ces essais seulement (pytest importe tous les fichiers d'abord)
import cv2
import numpy as np
from app import moteur
from app.widgets import debordements

D = tempfile.mkdtemp()


def _verifier(test, d, nom, largeur=1024, hauteur=768, onglets=None):
    d.resize(min(largeur, d.width() or largeur), min(hauteur, d.height() or hauteur))
    d.show()
    app.processEvents()
    pages = range(onglets.count()) if onglets is not None else [None]
    for i in pages:
        if i is not None:
            onglets.setCurrentIndex(i)
            app.processEvents()
        f = debordements(d)
        test.assertEqual(f, [], f"{nom}{'' if i is None else ' › ' + onglets.tabText(i)} : {f}")


class Debordements(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        f = QFont(_AVANT)
        f.setPointSizeF(12)
        app.setFont(f)
        from app.config import Parametres
        pa = Parametres()
        pa.update(bienvenue_vue=True, maj_auto=False, synchro=False)
        pa.enregistrer()
        from app.fenetre import Fenetre
        cls.f = Fenetre()
        cls.f.show()
        cls.ed = cls.f.nouveau_projet("16:9")
        v = commun.video_test(D, "a.mp4", duree=3)
        m = cls.ed.projet.ajouter_media(v, moteur.sonder(v))
        cls.c = cls.ed.ajouter_a_la_timeline(m["id"])

    @classmethod
    def tearDownClass(cls):
        app.setFont(_AVANT)

    def test_atelier_image(self):
        from app.dialogues_atelier_image import DialogueAtelierImage
        src = os.path.join(D, "i.png")
        cv2.imwrite(src, np.full((600, 900, 3), 120, np.uint8))
        d = DialogueAtelierImage(None, src, None, {})
        _verifier(self, d, "Atelier image", 1280, 800, d.onglets)
        _verifier(self, d, "Atelier image", 1024, 768, d.onglets)
        d.close()

    def test_labo_grok(self):
        from app.dialogues_labo_grok import DialogueLaboGrok
        d = DialogueLaboGrok(self.f, self.f.params)
        _verifier(self, d, "Labo Grok")
        d.close()

    def test_dialogues_du_plan(self):
        from app.dialogues_plan_ia import DialogueEffetObjet, DialogueMiseAuPoint, DialoguePersonnages
        from app.dialogues_recherche_rushes import DialogueRechercheRushes
        for nom, fab in (("Effet sur un objet", lambda: DialogueEffetObjet(self.ed, self.c)),
                         ("Mise au point", lambda: DialogueMiseAuPoint(self.ed, self.c)),
                         ("Visages", lambda: DialoguePersonnages(self.ed, self.c, "nets")),
                         ("Beauté", lambda: DialoguePersonnages(self.ed, self.c, "beaute")),
                         ("Silhouette", lambda: DialoguePersonnages(self.ed, self.c, "silhouette")),
                         ("Chercher dans les rushes", lambda: DialogueRechercheRushes(self.ed))):
            d = fab()
            for t in getattr(d, "taches", []):
                t.wait(30000)
            app.processEvents()
            _verifier(self, d, nom)
            d.close()

    def test_vitesse_et_export(self):
        from app.dialogues_video import DialogueExport, DialogueVitesse
        d = DialogueVitesse(self.ed, self.c)
        _verifier(self, d, "Vitesse")
        d.close()
        d = DialogueExport(self.ed, self.ed.projet, self.ed.params)
        _verifier(self, d, "Export")
        d.close()


if __name__ == "__main__":
    unittest.main()
