"""1.4.50 (Philippe, 05/12 22h15, le tarmac : « regarde la consigne et le franglais que ça donne » : « grande aire of béton
gris sous a sky couvert ») : passé la limite du service gratuit, le dictionnaire traduisait mot à mot. Avec une clef d'IA,
la phrase entière est traduite par l'IA, une fois, et gardée sur ce poste."""
import os
import unittest

import commun  # noqa: F401
from app import ia, projet, sequence_ia as Q, traduction_recherche as T


class TestConsigneSansFranglais(unittest.TestCase):
    def setUp(self):
        os.environ["PHILCUT_TRADUIRE_IA"] = "1"
        self.anc = (ia.demander, projet.PARAMS, T.phrase_en_anglais)
        self.envois = []

        def demander(params, consignes, texte, **k):
            self.envois.append(texte)
            return "a wide grey concrete apron under an overcast sky"
        ia.demander = demander
        projet.PARAMS = {"clef_gemini": "essai"}
        T.phrase_en_anglais = lambda t, *a, **k: ("grande aire of béton gris sous a sky couvert", "dictionnaire", ["aire"])
        Q._TRADUCTIONS.clear()

    def tearDown(self):
        os.environ.pop("PHILCUT_TRADUIRE_IA", None)
        ia.demander, projet.PARAMS, T.phrase_en_anglais = self.anc
        Q._TRADUCTIONS.clear()

    def test_l_ia_traduit_quand_le_dictionnaire_bricole(self):
        t = Q._anglais("grande aire de béton gris sous un ciel couvert", True)
        self.assertEqual(t, "a wide grey concrete apron under an overcast sky")
        Q._anglais("grande aire de béton gris sous un ciel couvert", True)
        self.assertEqual(len(self.envois), 1, "une seule demande : la traduction est gardée")

    def test_service_fiable_garde(self):
        T.phrase_en_anglais = lambda t, *a, **k: ("an overcast sky", "service", [])
        self.assertEqual(Q._anglais("un ciel couvert", True), "an overcast sky")
        self.assertEqual(self.envois, [])

    def test_sans_clef_le_dictionnaire_reste(self):
        projet.PARAMS = {}
        self.assertEqual(Q._anglais("un ciel couvert", True), "grande aire of béton gris sous a sky couvert")


if __name__ == "__main__":
    unittest.main()
