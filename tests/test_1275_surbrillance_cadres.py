"""1.4.198 (Philippe, 25/12 : « quand on fait continuer un plan… on a des personnages, des objets, même la sélection par cadre ») : la surbrillance
de l'assistant connaît les personnes et objets encadrés dans l'image, avec la couleur de leur cadre, à l'étape 1 et dans les plans."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from PySide6.QtGui import QColor, QPixmap
from app import sequence_ia as Q, surbrillance as SB


class Cadres(unittest.TestCase):
    def _dialogue(self):
        from app.fenetre import Fenetre
        from app.dialogues_assistant_creation import DialogueAssistant
        self.f = Fenetre()
        self.f.bienvenue = lambda *a, **k: None
        dl = DialogueAssistant(self.f.nouveau_projet("16:9"), None)
        d = tempfile.mkdtemp()
        img = os.path.join(d, "derniere.png")
        px = QPixmap(640, 360)
        px.fill(QColor("#446688"))
        px.save(img)
        dl.image = img
        dl.genre = "video"
        dl.r_suite.setEnabled(True)
        dl.r_suite.setChecked(True)
        return dl, img

    def test_continuer_un_plan(self):
        dl, img = self._dialogue()
        dl.histoire.setPlainText("Le Zpilote pose la main sur le Zcapot. La Zcopilote arrive.")
        dl.suivi_noms.maj()
        self.assertIn("étape 2", dl.l_noms.text())                           # rien d'« inventé » tant qu'on n'a pas encadré
        dl.seq["personnages"] = [
            dict(Q.personnage("Zpilote", "x"), genre="personne", source="image", sur_image=True, boite=[0.1, 0.1, 0.4, 0.9]),
            dict(Q.personnage("Zcapot", "x"), genre="objet", source="image", sur_image=True, boite=[0.5, 0.5, 0.9, 0.9]),
            dict(Q.personnage("Zcopilote", "x"), genre="personne", source="inventer")]
        dl.seq["plans"] = [Q.plan("Le Zpilote pose la main sur le Zcapot.", ["Zpilote"]), Q.plan("La Zcopilote arrive.", ["Zcopilote"])]
        dl._remplir_cartes()
        noms = {n[0]: n for n in dl._noms_des_cartes()}
        self.assertEqual([noms[n][2] for n in ("Zpilote", "Zcapot", "Zcopilote")], [True, True, False])
        self.assertEqual(noms["Zpilote"][3], dl.cartes[0]._couleur)          # la couleur du cadre
        self.assertEqual(dl.suivi_noms.maj(), (["Zpilote", "Zcapot"], ["Zcopilote"]))
        dl._remplir_plans()
        self.assertIn("Zpilote", dl.l_noms_plans.text())
        self.assertIn(noms["Zpilote"][3], dl.noms_colores.html(dl.t_plans.item(0, 0).text()))
        self.assertNotIn(noms["Zcopilote"][3] + ";", dl.noms_colores.html("La Zcopilote arrive."))
        dl.t_plans.resize(700, 300)
        if os.environ.get("VUE"):
            dl.resize(1000, 700)
            dl.pages.setCurrentIndex(2)
            dl.show()
            app.processEvents()
            dl._remplir_plans()
            app.processEvents()
            dl.grab().save(os.environ["VUE"])
        self.assertFalse(dl.t_plans.grab().isNull())                         # le dessin des cases ne tombe pas
        # la carte passe sur une photo absente : plus d'image
        dl.cartes[0].e.update(source="photo", photo="/absente.png")
        self.assertFalse(dl._noms_des_cartes()[0][2])
        dl.hide()

    def test_bibliotheque_nommee_dans_un_plan(self):
        from app import bibliotheque_creations as B
        dl, img = self._dialogue()
        e = B.garder(dl.params, "personnage", "Zdirectrice", "tailleur bleu", {"planche": img}, {"alias": ["Zpatronne"], "accord": True})
        try:
            dl.seq["personnages"] = [dict(Q.personnage("Zpilote", "x"), genre="personne", source="image", sur_image=True,
                                          boite=[0.1, 0.1, 0.4, 0.9])]
            dl.seq["plans"] = [Q.plan("Le Zpilote salue la Zpatronne.", ["Zpilote"]), Q.plan("Le Zpilote part.", ["Zpilote"])]
            dl._remplir_cartes()
            dl._remplir_plans()
            self.assertIn("+ Zdirectrice", dl.l_noms_plans.text())
            dl._joindre_biblio("0")
            self.assertNotIn("+ Zdirectrice", dl.l_noms_plans.text())
            self.assertEqual([p["personnages"] for p in dl.seq["plans"]], [["Zpilote", "Zdirectrice"], ["Zpilote"]])
            p = next(x for x in dl.seq["personnages"] if x["nom"] == "Zdirectrice")
            self.assertTrue(os.path.exists(p["planche"]))
            self.assertIn("Zdirectrice", dl.l_noms_plans.text())
            self.assertIn("Zpatronne</span>", dl.noms_colores.html("la Zpatronne"))        # l'alias prend la couleur
            dl.hide()
        finally:
            B.retirer(dl.params, e)

    def test_html_sur(self):
        d = SB.NomsColores(None, lambda: [("A<b>", ["Marc"], True, "#c98a00")])
        h = d.html("<i> Marc & la Tour")
        self.assertIn("&lt;i&gt;", h)
        self.assertIn(">Marc</span>", h)
        self.assertIn(">Tour</span>", h)

    def test_encre(self):
        self.assertEqual((SB.encre("#ffffff"), SB.encre("#000000")), ("#000000", "#ffffff"))


if __name__ == "__main__":
    unittest.main()
