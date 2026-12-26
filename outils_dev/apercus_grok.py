"""1.4.209 : un vrai exemple de chaque effet de Grok, pour les vignettes des effets tout faits (accord de Philippe, 26/12 10h21 :
« fait par Grok, c'est plus pro, allez, intègre tout cela » ; environ 5 $ annoncés). Clef du secret XAI_API_KEY, jamais affichée.

Chaque exemple : 5 s par Grok Lite à partir d'une image du catalogue (objets, lieux et personnages inventés), rangées en une
planche de 16 images dans catalogue/apercus/<effet>.jpg. Un effet qui a déjà sa planche n'est pas refait. Rien au-delà de MAXI $.

    python outils_dev/apercus_grok.py [--compter] [effet,effet…]
"""
import os
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
import cv2  # noqa: E402
import numpy as np  # noqa: E402
from app import apercu_effets as A, effets_ia as EI, generateurs_video as V  # noqa: E402

MAXI = 5.0                  # le montant accepté ; les nouveaux effets d'abord, le reste attend un autre accord
MODELE = "grok-15-lite"
SECONDES = 5
SORTIE = os.path.join(RACINE, "catalogue", "apercus")
# l'image de départ de chaque effet (catalogue/exemples) ; sinon celle de son thème
IMAGES = {"etf_gateau": "baskets_blanches", "etf_gonfle": "voilier", "etf_degonfle": "montgolfiere", "etf_presse": "citadine", "etf_pate": "sac_main",
          "etf_explose": "montre", "etf_poussiere": "moto", "etf_fumee": "scooter", "etf_or": "moto", "etf_cristal": "voilier",
          "etf_briques": "cabriolet", "etf_levite": "t_jean_baskets", "etf_hologramme": "t_pilote_ligne", "etf_boite_jouet": "t_cuisinier",
          "etf_flashs": "t_smoking", "etf_energie": "t_sport", "etf_ailes": "t_costume_cravate", "etf_dezoom_terre": "villa",
          "etf_tour": "helicoptere", "etf_drone": "chateau", "etf_billets": "cabriolet", "etf_petales": "jardin", "etf_confettis": "place_village",
          "etf_automne": "parc", "etf_orage": "port", "etf_eau": "maison_salon", "etf_flammes": "moto", "etf_aurore": "montagne",
          "etf_fleurs": "place_village", "etf_gel": "terrasse", "g_fond_glace": "montgolfiere", "g_fond_chocolat": "moto", "g_fond_cire": "voilier"}
THEMES = {"ambiance": "campagne", "camera": "chateau", "objet": "moto", "personne": "t_chic_decontracte", "style": "scooter"}


def depart(e, dossier):
    """L'image de départ en 16:9 : un portrait en pied est élargi avec son fond uni."""
    d = os.path.join(RACINE, "catalogue", "exemples")
    nom = next((n for n in (IMAGES.get(e["id"]), THEMES[e["groupe"]], "moto") if n and os.path.exists(os.path.join(d, n + ".jpg"))))
    im = cv2.imread(os.path.join(d, nom + ".jpg"))
    h, w = im.shape[:2]
    if nom.startswith("t_"):
        large = int(h * 16 / 9)
        g = (large - w) // 2
        im = cv2.copyMakeBorder(im, 0, 0, g, large - w - g, cv2.BORDER_REPLICATE)
        for a, b in ((0, g), (w + g, large)):            # les stries du bord étirées deviennent un fond lisse
            im[:, a:b] = cv2.GaussianBlur(im[:, a:b], (0, 0), 14)
    else:
        z = max(16 / 9 / (w / h), 1.0)
        haut = int(h / z)
        y = (h - haut) // 2
        im = im[y:y + haut]
    ch = os.path.join(dossier, e["id"] + ".png")
    cv2.imwrite(ch, cv2.resize(im, (1280, 720), interpolation=cv2.INTER_CUBIC))
    return ch, nom


def main():
    voulus = {x for a in sys.argv[1:] if not a.startswith("--") for x in a.split(",") if x}
    es = [e for e in EI.tous({}) if e["famille"] == "video" and e["moteur"].startswith("grok") and e.get("prompt")
          and (not voulus or e["id"] in voulus) and not os.path.exists(os.path.join(SORTIE, e["id"] + ".jpg"))]
    m = V.modele(MODELE, {})
    prix = V.prix(m, SECONDES, images=1)
    es = sorted(es, key=lambda e: (not e["id"].startswith("etf_"), "fond" not in e["id"]))[:int(MAXI / prix)]
    print(f"{len(es)} exemple(s) à faire, {prix:.2f} $ l'un, environ {prix * len(es):.2f} $ en tout")
    d = tempfile.mkdtemp()
    if "--compter" in sys.argv:
        for e in es:
            print(" ", e["id"], depart(e, d)[1])
        return
    cle = os.environ.get("XAI_API_KEY", "").strip()
    if not cle:
        print("::notice::XAI_API_KEY absent (Settings › Secrets and variables › Actions › Secrets) : rien n'est fait")
        return
    os.makedirs(SORTIE, exist_ok=True)
    rates = 0
    for e in es:
        try:
            src, nom = depart(e, d)
            v = os.path.join(d, e["id"] + ".mp4")
            V.generer({"clef_xai": cle}, MODELE, e["prompt"], v, SECONDES, "16:9", src)
            p = A.planche(A.images_clip(v, 200))
            assert p.shape == (A.H * A.LIGNES, A.L * A.COLONNES, 3) and np.ptp(p) > 40
            cv2.imwrite(os.path.join(SORTIE, e["id"] + ".jpg"), p, [cv2.IMWRITE_JPEG_QUALITY, 80])
            print("ok", e["id"], nom, flush=True)
        except Exception as x:      # noqa: BLE001 : un refus n'arrête pas les autres
            rates += 1
            print(f"::warning::{e['id']} : {str(x)[:200]}", flush=True)
    print(f"::notice::vrais exemples : {len(es) - rates} faits, {rates} ratés")


if __name__ == "__main__":
    main()
