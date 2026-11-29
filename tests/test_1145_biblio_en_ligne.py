"""1.4.9 (Philippe, 29/11) : bibliothèque de créations : style musical, voix et style visuel cherchés en ligne comme pour
créer une musique ; style visuel décrit d'après une image ou une vidéo (jamais un visage)."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from PySide6.QtWidgets import QPushButton, QWidget
from app import assistant_creation as A


def _dialogue(genre):
    from app.dialogues_bibliotheque_creations import DialogueBibliothequeCreations
    ed = QWidget()
    ed.params = {}
    d = DialogueBibliothequeCreations(ed)
    d.nouveau(genre)
    return d


def _boutons(d):
    return [b.text() for b in d.findChildren(QPushButton)]


class TestEnLigne(unittest.TestCase):
    def test_boutons(self):
        for g in ("style_musical", "voix", "style_visuel"):
            d = _dialogue(g)
            self.assertIn("Chercher en ligne…", _boutons(d), g)
            d.hide()
        self.assertIn("D'après une image ou une vidéo…", _boutons(_dialogue("style_visuel")))

    def test_timbre_demande_accord(self):
        d = _dialogue("voix")
        d.chercher_en_ligne("timbre")
        self.assertIn("accord", d.etat.text())

    def test_style_visuel_decrit(self):
        from PIL import Image
        f = os.path.join(tempfile.mkdtemp(), "ref.png")
        Image.new("RGB", (320, 180), (200, 120, 40)).save(f)
        vu = {}

        def faux(params, consigne, texte, images=(), niveau="claude", max_jetons=3000):
            vu["consigne"], vu["images"] = consigne, images
            return {"description": "Lumière chaude de fin de journée, grain léger.", "en": "Warm late-day light, light grain."}
        anc = A.demander
        A.demander = faux
        try:
            d = _dialogue("style_visuel")
            d._test_oui = True
            d.style_visuel_depuis(f)
            import time
            fin = time.time() + 5
            while time.time() < fin and "Lumière" not in d.desc.texte():
                app.processEvents()
                time.sleep(0.02)
        finally:
            A.demander = anc
        self.assertIn("Jamais qui sont les personnes", vu["consigne"])
        self.assertEqual(vu["images"], [f])
        self.assertIn("Lumière chaude", d.desc.texte())


if __name__ == "__main__":
    unittest.main()


class TestVoixOrigine(unittest.TestCase):
    def test_clic_joue_la_voix_d_origine(self):
        from app import bibliotheque_creations as B
        from app.dialogues_mes_voix import DialogueMesVoix
        import wave
        d0 = tempfile.mkdtemp()
        f = os.path.join(d0, "voix.wav")
        with wave.open(f, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b"\0\0" * 1600)
        ed = QWidget()
        ed.params = {}
        B.garder(ed.params, "voix", "Ma chanteuse", "voix claire", {"ecoute_origine": f},
                 {"voix_decrite": {"fr": "voix claire", "en": "clear voice"}})
        dl = DialogueMesVoix(ed, ed.params)
        joue = []
        dl._jouer = joue.append
        it = None
        for i in range(dl.arbre.topLevelItemCount()):
            t = dl.arbre.topLevelItem(i)
            for k in range(t.childCount()):
                x = t.child(k).data(0, 0x0100) or (None, None, None)
                if x[0] == "mienne" and x[2] is None and it is None:
                    it = t.child(k)
        self.assertIsNotNone(it)
        dl.arbre.setCurrentItem(it)
        dl._ecouter(automatique=True)
        self.assertEqual(len(joue), 1)
        self.assertTrue(joue[0].endswith(".wav"))
        self.assertFalse(dl._taches)


class TestTimbre(unittest.TestCase):
    def test_timbre_reference_sans_reel(self):
        from app import voix_familles as VF
        e = {"id": "x", "nom": "Moi", "fichiers": {"voix_seule": "/tmp/v.wav"}, "donnees": {"accord": True}}
        self.assertEqual(VF.choix(e)["reference"], "/tmp/v.wav")
        e["donnees"]["accord"] = False
        self.assertNotIn("reference", VF.choix(e))

    def test_garder_timbre_decrit_la_voix(self):
        import inspect
        from app.dialogues_bibliotheque_creations import DialogueBibliothequeCreations as D
        src = inspect.getsource(D.voix_depuis_morceau)
        self.assertIn('"reel": True, "accord": True, "voix_decrite"', src)


class TestStyleVisuelUtilise(unittest.TestCase):
    def test_consigne_et_choix(self):
        from app import sequence_ia as Q, bibliotheque_creations as B
        from app.fenetre import Fenetre
        from app.dialogues_assistant_creation import DialogueAssistant
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        B.garder(ed.params, "style_visuel", "Film des années 70", "lumière chaude", None,
                 {"style_decrit": {"en": "warm 1970s film look, soft grain"}})
        dl = DialogueAssistant(ed, None)
        self.assertEqual(dl.b_style_visuel.text(), "Aucun (rendu réaliste)")
        dl._test_biblio = "Film des années 70"
        dl.choisir_style_visuel()
        self.assertEqual(dl.b_style_visuel.text(), "Film des années 70")
        s = dl.seq
        s["plans"] = [{"action": "Il marche.", "personnages": [], "duree": 5}]
        self.assertIn("warm 1970s film look", Q.consigne(s, s["plans"][0], {}, traduire=False))
        dl.choisir_style_visuel(aucun=True)
        self.assertNotIn("Visual style", Q.consigne(dl.seq, s["plans"][0], {}, traduire=False))
        dl.hide()


class TestMusiqueEtImages(unittest.TestCase):
    def test_boutons(self):
        self.assertIn("Chercher en ligne…", _boutons(_dialogue("musique")))
        self.assertIn("Image d'un extrait en ligne…", _boutons(_dialogue("lieu")))
        self.assertIn("Image d'un extrait en ligne…", _boutons(_dialogue("image")))

    def test_images_gardees(self):
        import time
        d0 = tempfile.mkdtemp()
        v = commun.video_test(d0, "extrait.mp4", duree=2)
        d = _dialogue("lieu")
        d.images_d_un_extrait(v)
        fin = time.time() + 20
        while time.time() < fin and len((d.courante or {}).get("fichiers") or {}) < 3:
            app.processEvents()
            time.sleep(0.05)
        self.assertEqual(len(d.courante["fichiers"]), 3)


class TestModeleMusique(unittest.TestCase):
    def test_creer_et_mettre_a_jour(self):
        from app import bibliotheque_creations as B
        from app.dialogues_musique_ia import DialogueFabriqueMusique
        d = _dialogue("modele_musique")
        self.assertIn("Préparer dans la Fabrique musique…", _boutons(d))
        ouverts = []

        def fab(fiche=None):
            f = DialogueFabriqueMusique(None, d.params, None, fiche)
            ouverts.append(f)
            return f
        d.ed.fabrique_musique = fab
        d.desc.mettre("anniversaire enjoué")
        d.preparer_modele()
        avant = len(B.lister(d.params, ("modele_musique",)))
        f = ouverts[0]
        self.assertEqual(f.modele_biblio, d.courante["id"])
        f.phrase.setPlainText("anniversaire enjoué, guitares")
        f.garder_modele()
        x = B.lire(d.params, "modele_musique", d.courante["id"])
        self.assertEqual(x["donnees"]["fiche"]["phrase"], "anniversaire enjoué, guitares")
        self.assertEqual(len(B.lister(d.params, ("modele_musique",))), avant)
        f.hide()
