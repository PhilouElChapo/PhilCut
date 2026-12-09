"""Essai réel du moteur « Labo sur ce poste » (1.4.73) avant de le mettre au catalogue de l'IA locale (garde-fou G4).

  python outils_dev/essai_labo.py MOTEUR labo.json MODELES SORTIE

- voixchant_local (Seed-VC, modèle chant f0 44 kHz) : une phrase d'exemple de Seed-VC (locuteur anonyme) prend le timbre
  d'un autre locuteur anonyme ; le fichier doit durer comme la source et ne pas être muet ;
- lumiere_local (IC-Light fc) : une boule grise détourée, éclairée « de la gauche » puis « de la droite » : son côté
  éclairé doit changer de côté, et le contour (transparence) rester le même.
Sur le processeur (machine de GitHub), en peu de pas : c'est un essai de bon fonctionnement, pas de qualité.
"""
import json, os, subprocess, sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import moteur_labo as ML  # noqa: E402


def roles(labo, cle, dossier):
    m = json.load(open(labo, encoding="utf-8"))[cle]
    if ML.telecharger(labo, cle, dossier) != 0:
        raise SystemExit(1)
    return [x for f in m["fichiers"] for x in ("--modele", f"{f['role']}={os.path.join(dossier, f['nom'])}")]


def lancer(moteur, args):
    cmd = [sys.executable, os.path.join(moteur, "philcut_labo.py")] + args
    print(" ".join(cmd[:4]), "…", flush=True)
    p = subprocess.run(cmd, cwd=moteur, text=True, capture_output=True)
    print(p.stdout[-6000:])
    print(p.stderr[-4000:])
    if p.returncode != 0 or "PHILCUT_ERREUR" in p.stdout:
        raise SystemExit(f"échec : {cmd[2:4]}")


def essai_voix(moteur, labo, modeles, sortie, exemples):
    import numpy as np
    import soundfile as sf
    src, ref = os.path.join(exemples, "source", "source_s1.wav"), os.path.join(exemples, "reference", "s1p1.wav")
    out = os.path.join(sortie, "voixchant_local.wav")
    lancer(moteur, ["voix", "--source", src, "--reference", ref, "--sortie", out, "--pas", "10", "--ressemblance", "0.7"]
           + roles(labo, "voixchant_local", os.path.join(modeles, "voixchant_local")))
    a, sr = sf.read(out)
    d_src = sf.info(src).duration
    d = len(a) / sr
    rms = float(np.sqrt(np.mean(np.square(a))))
    print(f"voix : {d:.2f} s (source {d_src:.2f} s), {sr} Hz, niveau {rms:.4f}")
    assert abs(d - d_src) < 0.6, "durée différente de la source"
    assert rms > 0.005, "voix muette"


def essai_lumiere(moteur, labo, modeles, sortie):
    import numpy as np
    from PIL import Image
    n = 384
    y, x = np.mgrid[0:n, 0:n]
    r = np.hypot(x - n / 2, y - n / 2)
    alpha = (r < n * 0.38).astype(np.uint8) * 255
    gris = np.full((n, n, 3), 150, np.uint8)
    e = os.path.join(sortie, "boule.png")
    Image.fromarray(np.dstack([gris, alpha]), "RGBA").save(e)
    rr = roles(labo, "lumiere_local", os.path.join(modeles, "lumiere_local"))
    cotes = {}
    for d in ("gauche", "droite"):
        out = os.path.join(sortie, f"lumiere_local_{d}.png")
        lancer(moteur, ["lumiere", "--image", e, "--sortie", out, "--direction", d, "--consigne", "warm sunset light",
                        "--pas", "8", "--cote", "384"] + rr)
        im = np.array(Image.open(out).convert("RGBA")).astype(np.float32)
        assert (im[..., 3] == alpha).all(), "contour changé"
        lum = im[..., :3].mean(-1)
        dedans = alpha > 0
        g = lum[:, : n // 2][dedans[:, : n // 2]].mean()
        dr = lum[:, n // 2:][dedans[:, n // 2:]].mean()
        cotes[d] = g - dr
        print(f"lumière {d} : moitié gauche {g:.1f}, moitié droite {dr:.1f}")
    assert cotes["gauche"] > cotes["droite"], "la lumière ne change pas de côté"


def main(moteur, labo, modeles, sortie, exemples):
    moteur, labo, modeles, sortie, exemples = (os.path.abspath(x) for x in (moteur, labo, modeles, sortie, exemples))
    os.makedirs(sortie, exist_ok=True)
    lancer(moteur, ["--verifier"])
    essai_voix(moteur, labo, modeles, sortie, exemples)
    essai_lumiere(moteur, labo, modeles, sortie)
    print("::notice::essai réel réussi : voixchant_local, lumiere_local")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:6]))
