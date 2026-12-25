"""1.4.124 (Philippe, 13/12 21h34) : l'assistante qui pilote PhilCut, étendue au motion design, à la bibliothèque, au pantin,
à la Fabrique musique et au clip : elle trouve et règle leurs éléments par leurs noms exacts, ne clique jamais ce qui paie."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import aide_pilote as AP, aide_pilotage as APG


class AssistanteFenetres(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from app.fenetre import Fenetre
        cls.f = Fenetre()
        cls.f.bienvenue = lambda *a, **k: None
        cls.ed = cls.f.nouveau_projet("16:9")

    def _ouvrir(self, d):
        d.show()
        app.processEvents()
        self.addCleanup(d.close)
        return d

    def _faire(self, cible):
        r = AP.faire(cible)
        self.assertIsNotNone(r, cible)
        return r

    def test_motion_design(self):
        from app.dialogues_motion_libre import DialogueMotionLibre
        d = self._ouvrir(DialogueMotionLibre(self.ed))
        self._faire({"champ": "Description", "valeur": "Un avion jaune atterrit puis s'éclate en pièces"})
        self.assertIn("avion jaune", d.description.toPlainText())
        self._faire({"liste": "Style", "valeur": "Shorts animés"})
        self._faire({"bouton": "Bruitages placés par l'IA", "valeur": False})
        self.assertFalse(d.bruitages.isChecked())
        self._faire({"bouton": "Pièces 3D par l'IA d'après le dessin (OmniPart, 0,20 $ par sujet)", "valeur": True})
        self.assertTrue(APG.est_payant({"bouton": "✨ Construire l'animation (environ 0,12 $)"}))

    def test_bibliotheque(self):
        from app.dialogues_bibliotheque_creations import DialogueBibliothequeCreations
        d = self._ouvrir(DialogueBibliothequeCreations(self.ed))
        self._faire({"liste": "Afficher", "valeur": "Voix"})
        self._faire({"champ": "Chercher…", "valeur": "Maxime"})
        self.assertTrue(AP.visible({"bouton": "Nouveau…"}))

    def test_fabrique_musique(self):
        from app.dialogues_musique_ia import DialogueFabriqueMusique
        d = self._ouvrir(DialogueFabriqueMusique(self.ed, self.ed.params))
        self._faire({"champ": "Phrase", "valeur": "une chanson rock sur le pilote Maxime"})
        self._faire({"bouton": "Sans paroles", "valeur": False})                 # une chanson : avec paroles
        self._faire({"liste": "Puis rechantée avec", "valeur": "La voix créée par le moteur"})
        self._faire({"bouton": "Sans paroles", "valeur": True})
        self.assertTrue(d.instrumental.isChecked())
        self.assertFalse(d.ma_voix.isEnabled())
        self.assertFalse(APG.est_payant({"bouton": "Créer la musique"}))       # gratuit, sur ce poste

    def test_pantin(self):
        from app.dialogues_pantin import DialoguePantin
        d = self._ouvrir(DialoguePantin(self.ed))
        self._faire({"onglet": "Mouvements"})
        self._faire({"onglet": "Visage"})
        self._faire({"onglet": "Personnages"})
        self.assertTrue(AP.visible({"bouton": "+ Nouveau personnage…"}))

    def test_clip(self):
        from app.dialogues_clip_groupe import DialogueClipGroupe
        d = self._ouvrir(DialogueClipGroupe(self.ed))
        self._faire({"liste": "Lieu", "valeur": "Concert sur scène"})
        self.assertTrue(APG.est_payant({"bouton": "Fabriquer les plans"}))

    def test_consigne_connait_les_fenetres(self):
        for mot in ("Motion design IA", "Puis rechantée avec", "Fabriquer les plans", "pantin", "Afficher"):
            self.assertIn(mot, APG.CONSIGNE_PILOTE)


if __name__ == "__main__":
    unittest.main()
