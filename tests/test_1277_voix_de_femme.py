"""1.4.200 (Philippe, 25/12) : « Archangel » est une voix de femme, sa variante « Chaude » ne le disait plus et le moteur chantait en homme ;
« Chanter avec ma voix » ne connaissait pas une voix inventée et ne la faisait pas écouter."""
import os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import bibliotheque_creations as B, labo_local as LL, musique_ia as MI, voix_familles as VF
from app.dialogues_musique_ia import DialogueFabriqueMusique

MARCHE = "A powerful military march driven by a large, all-male choir. The section and the unified, declamatory power of the singers"


class Genre(unittest.TestCase):
    def setUp(self):
        self.params, self.d = {}, tempfile.mkdtemp()
        self.son = commun.musique_test(self.d, "x.mp3", duree=3)
        reg = dict(VF.NEUTRES, chaleur=50, souffle=50)
        self.e = VF.garder_principal(self.params, "Z1277 Voix", reg, {"en": "female vocals, alto to mezzo range", "fr": "voix de femme"}, self.son)
        # une variante d'avant la 1.4.200 : faite des seuls curseurs
        en, fr = VF.decrire(VF.appliquer(reg, VF.TYPES["chaude"][1]))
        self.e = B.garder(self.params, "voix", self.e["nom"], "voix de femme", None, {"variantes": [
            {"id": "v1", "nom": "Chaude", "mots": ["chaude"], "reglages": VF.appliquer(reg, VF.TYPES["chaude"][1]), "voix_decrite": {"en": en, "fr": fr}}]}, self.e["id"])
        self.va = VF.variantes(self.e)[0]

    def tearDown(self):
        B.retirer(self.params, self.e)

    def test_la_variante_garde_le_genre(self):
        self.assertNotIn("female", self.va["voix_decrite"]["en"])
        c = VF.choix(self.e, self.va)
        self.assertIn("female vocals", c["voix_decrite"]["en"])
        self.assertIn("warm rich timbre", c["voix_decrite"]["en"])
        self.assertIn("femme", c["voix_decrite"]["fr"])

    def test_la_fiche_d_hier_est_reparee(self):
        f = dict(MI.fiche_vide(), instrumental=False, style="country", inspiration={"caption_en": MARCHE + ", minor key, emotional"},
                 tonalite="Bb major", voix_decrite=dict(self.va["voix_decrite"], fichier="Z1277 Voix › Chaude"))
        c = MI.consigne(f, self.params)["caption"]
        self.assertTrue(c.startswith("female lead vocals"), c)
        self.assertIn("solo female lead vocals only", c)
        self.assertNotRegex(c, r"(?<!fe)\bmale")
        self.assertNotIn("power of", c)
        self.assertNotIn("minor key", c)
        self.assertEqual(MI.genre_voulu(f, self.params), "femme")

    def test_genres(self):
        self.assertEqual(VF.genre_de({"nom": "Archangel Voix Chanteuse", "donnees": {}}), "femme")
        self.assertEqual(VF.genre_de({"nom": "X", "donnees": {"voix_decrite": {"en": VF.decrire({"hauteur": 30})[0]}}}), "")      # un curseur n'est pas un genre
        self.assertEqual(VF.genre_de({"nom": "X", "donnees": {"mesures": {"f0": 120}}}), "homme")
        for h in range(0, 101, 10):
            self.assertEqual(VF.genre_du_texte(VF.decrire({"hauteur": h}, "femme")[0]), "femme")
            self.assertEqual(VF.genre_du_texte(VF.decrire({"hauteur": h}, "homme")[0]), "homme")

    def test_choisi_dans_la_fenetre_et_retenu(self):
        d = DialogueFabriqueMusique(None, self.params)
        d.poser_voix(VF.choix(self.e, self.va))
        self.assertEqual(d.genre_voix.currentData(), "femme")
        d.genre_voix.setCurrentIndex(d.genre_voix.findData("homme"))
        d._genre_choisi()
        self.assertIn("male vocals", d.voix_decrite["en"])
        self.assertNotIn("female", d.voix_decrite["en"])
        e2 = next(x for x in VF.mes_voix(self.params) if x["id"] == self.e["id"])
        self.assertEqual(VF.genre_de(e2, self.va), "homme")
        d.close()

    def test_mauvaise_voix_dite_et_corrigee(self):
        d = DialogueFabriqueMusique(None, self.params)
        d.poser_voix(VF.choix(self.e, self.va))
        f, vu = d.fiche(), []
        d._rechanter = lambda ch, ref: vu.append((ch, ref))
        d._proposer_timbre(f, {"genre_voulu": "femme", "genre_entendu": "homme"}, self.son)
        self.assertIn("⚠", d.info.text())
        b = next(b for b in d.findChildren(type(d.b_creer)) if b.text().startswith("Rechanter avec"))
        b.click()
        self.assertEqual(vu, [(self.son, VF.extrait_de(self.e))])
        d.close()

    def test_genre_entendu(self):
        from app import separation as S
        with mock.patch.object(S, "manquant", lambda p=None: None), mock.patch.object(S, "separer", lambda *a, **k: {"voix": "v"}):
            for hz, g in ((130, "homme"), (260, "femme"), (195, ""), (0, "")):
                with mock.patch.object(LL, "hauteur_mediane", lambda *a, _h=hz: _h):
                    self.assertEqual(MI.genre_entendu(self.son), g)

    def test_chanter_avec_archangel(self):
        """La voix choisie est déjà là, s'écoute, et ne demande pas d'accord ; « ecoute_origine » ne sert jamais."""
        d, vu = DialogueFabriqueMusique(None, self.params), {}
        d.poser_voix(VF.choix(self.e, self.va))
        d.resultat = self.son
        joues = []

        def voir(dl):
            dl._test_ecoute = joues.append
            dl.b_ec_voix.click()
            dl.b_ec_morceau.click()
            vu.update(ref=dl.reference, nom=dl.l_ref.text(), accord=dl.accord.isHidden(), pret=dl.b_essai.isEnabled(), isoler=dl.isoler.isEnabled())
        d._test_chant = voir
        with mock.patch.object(LL, "manque", lambda *a: ""):
            d._chanter()
        self.assertEqual(vu["ref"], VF.extrait_de(self.e))
        self.assertIn("Z1277 Voix › Chaude", vu["nom"])
        self.assertTrue(vu["accord"] and vu["pret"])
        self.assertEqual(joues, [vu["ref"], self.son])
        d.close()

    def test_jamais_chante_puis_origine_interdite(self):
        e = B.garder(self.params, "voix", "Z1277 Muette", "voix de femme", {"ecoute_origine": self.son}, {"voix_decrite": {"en": "female vocals", "fr": "x"}})
        try:
            self.assertEqual(VF.timbre_cree(self.params, {"entree": e["id"]}), "")
            from app.dialogues_chant import DialogueChanter
            dl = DialogueChanter(None, self.params, self.son)
            dl.proposer_extrait(e)
            self.assertIn("jamais chanté", dl.etat.text())
            self.assertFalse(dl.b_tout.isEnabled())
            dl.close()
        finally:
            B.retirer(self.params, e)


if __name__ == "__main__":
    unittest.main()
