"""1.4.34 (Philippe, 02/12) : les gros plans de la bibliothèque : un bouton pour le visage (ou le détail), repris d'une image
de la fiche, d'une photo, d'un rush, ou dessiné ; plusieurs possibles ; les IA les reçoivent en premier."""
import os, sys, tempfile, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from PySide6.QtWidgets import QPushButton, QWidget
from app import bibliotheque_creations as B, sequence_ia as Q


def _png(nom, l=800, h=600, c=(150, 120, 100)):
    from PIL import Image
    f = os.path.join(tempfile.mkdtemp(), nom)
    Image.new("RGB", (l, h), c).save(f)
    return f


def _dialogue(genre, fichiers=None):
    from app.dialogues_bibliotheque_creations import DialogueBibliothequeCreations
    ed = QWidget()
    ed.params = {"clef_gemini": "essai"}
    d = DialogueBibliothequeCreations(ed)
    d._test_oui = True
    d.nouveau(genre)
    app.processEvents()
    if fichiers:
        d.enregistrer(fichiers)
    return d


class TestGrosPlans(unittest.TestCase):
    def test_un_bouton_pour_chaque_type(self):
        for g in ("personnage", "musicien", "objet", "tenue", "lieu"):
            d = _dialogue(g)
            textes = [b.text() for b in d.findChildren(QPushButton)]
            for t in ("Gros plan depuis une image de la fiche…", "Gros plan : une photo…", "Gros plan d'un rush…"):
                self.assertIn(t, textes, g)
            self.assertEqual(any(t.startswith("Dessiner le gros plan") for t in textes), g != "lieu", g)
            d.hide()
        d = _dialogue("voix")
        self.assertNotIn("Gros plan : une photo…", [b.text() for b in d.findChildren(QPushButton)])

    def test_gros_plan_recadre_et_garde(self):
        d = _dialogue("personnage", {"planche": _png("planche.png", 1536, 768), "image1": _png("photo.png")})
        e = d.courante
        d._test_boite = [0.2, 0.1, 0.5, 0.6]
        d.gros_plan_depuis(e["fichiers"]["image1"])
        d.gros_plan_depuis(e["fichiers"]["planche"])                  # plusieurs possibles
        e = d.courante
        gp = d._gros_plans(e)
        self.assertEqual([r for r, _p in gp], ["gros_plan1", "gros_plan2"])
        from PIL import Image
        l, h = Image.open(gp[0][1]).size
        self.assertLess(l, 800, "c'est bien le cadre, pas la photo entière")
        self.assertEqual([r for r, _p in d._photos(e)], ["image1"], "un gros plan n'est pas compté parmi les photos")
        # la carte de l'assistant et les images jointes
        carte = B.vers_carte(e, {"type": "personne"})
        self.assertEqual(len(carte["gros_plans"]), 2)
        self.assertEqual(len(carte["images"]), 1)
        p = dict(Q.personnage("X", ""), planche=carte["planche"], images=carte["images"])
        self.assertEqual(Q.gros_plans(p), [x for _r, x in gp], "retrouvés à côté de la fiche, même ajoutés après")
        # retirer
        d.retirer_photo("gros_plan1")
        self.assertEqual([r for r, _p in d._gros_plans(d.courante)], ["gros_plan2"])
        self.assertEqual(len(Q.gros_plans(p)), 1)

    def test_gros_plan_dessine_par_gemini(self):
        from app import ia
        recus = {}

        def faux(params, consigne, refs, format_=None, **k):
            recus.update(consigne=consigne, refs=list(refs), format=format_)
            return open(_png("rendu.png", 512, 512), "rb").read()
        anc = ia.generer_image_refs
        ia.generer_image_refs = faux
        try:
            d = _dialogue("personnage", {"planche": _png("planche.png", 1536, 768)})
            d.gros_plan_dessine()
            fin = time.time() + 10
            while time.time() < fin and not d._gros_plans(d.courante):
                app.processEvents()
                time.sleep(0.02)
        finally:
            ia.generer_image_refs = anc
        self.assertEqual(len(d._gros_plans(d.courante)), 1)
        self.assertEqual(recus["format"], "1:1")
        self.assertIn("close-up portrait of EXACTLY the person", recus["consigne"])
        self.assertTrue(recus["refs"][0].endswith("planche.png"))

    def test_personne_reelle_sans_accord(self):
        d = _dialogue("personnage", {"image1": _png("photo.png")})
        d.extra["mode"].setCurrentIndex(d.extra["mode"].findData("reel"))
        d.gros_plan_dessine()
        self.assertIn("accord", d.etat.text())
        self.assertEqual(d._gros_plans(d.courante), [])


if __name__ == "__main__":
    unittest.main()
