"""Graphiques de restitution Ciblage -> sortie/ciblage_top5.png et sortie/ciblage_factures_atypiques.png

    uv pip install matplotlib      # une fois
    python modele/graphiques_ciblage.py

Lit en lecture seule : MLflow (expérience « ciblage »), sortie/comparaison_cheque_energie.csv,
staging.stg_paiements. Ne modifie rien.
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")                     # pas d'écran sur le VPS : on écrit des fichiers
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import PercentFormatter

from druides import lire

SORTIE = Path("sortie")
SEUIL_KWH = 5                              # même seuil que le test dbt ciblage_montants_aberrants
GRIS, BLEU, ROUGE, ENCRE = "#9aa7b0", "#235a76", "#ad4a2d", "#2b3a42"


def pct(x):
    return f"{x * 100:.2f} %".replace(".", ",")


def style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e8e8e8", linewidth=0.8)
    ax.set_axisbelow(True)


# ------------------------------------------------------------------ données
def essais_mlflow():
    """Les 3 essais du dernier entraînement (le plus récent de chaque nom de run)."""
    import mlflow
    mlflow.set_tracking_uri("sqlite:///mlflow/mlflow.db")
    runs = mlflow.search_runs(experiment_names=["ciblage"], order_by=["start_time DESC"])
    runs = runs[runs["metrics.precision_top_5"].notna()]
    nom = runs.get("tags.mlflow.runName", pd.Series(index=runs.index, dtype=str)).fillna("")
    runs = runs.assign(nom=nom).drop_duplicates("nom").head(3)   # le dernier passage de chaque essai

    def libelle(n):
        n = n.lower()
        if "commune" in n or "contexte" in n or "type" in n:
            return "Avec commune et type de client"
        if "ticket" in n or "contact" in n:
            return "Facturation + nombre de tickets"
        if "factur" in n:
            return "Facturation seule"
        return n or "essai"

    runs["libelle"] = runs["nom"].map(libelle)
    print("runs MLflow utilisés :", dict(zip(runs["nom"], runs["metrics.precision_top_5"].round(4))))
    return runs[["libelle", "metrics.precision_top_5", "metrics.prevalence"]].rename(
        columns={"metrics.precision_top_5": "precision", "metrics.prevalence": "prevalence"})


def champion():
    """Nom du run promu (alias champion), pour le colorer ; None si introuvable."""
    try:
        import mlflow
        from mlflow.tracking import MlflowClient
        mlflow.set_tracking_uri("sqlite:///mlflow/mlflow.db")
        c = MlflowClient()
        v = c.get_model_version_by_alias("ciblage-risque", "champion")
        return c.get_run(v.run_id).data.metrics.get("precision_top_5")
    except Exception:  # noqa: BLE001
        return None


# ------------------------------------------------------------------ figure 1
def figure_top5(essais, cheque, precision_champion):
    ordre = ["Facturation seule", "Facturation + nombre de tickets", "Avec commune et type de client"]
    essais = essais.set_index("libelle").reindex([o for o in ordre if o in set(essais.libelle)]
                                                  + [l for l in essais.libelle if l not in ordre])
    if precision_champion is None:      # à défaut : le meilleur des essais éligibles (sans commune)
        eligibles = essais.drop(index="Avec commune et type de client", errors="ignore")
        precision_champion = eligibles["precision"].max()

    fig, (g, d) = plt.subplots(1, 2, figsize=(15, 5.5), gridspec_kw={"width_ratios": [1.45, 1]})
    fig.suptitle("Ciblage · efficacité du classement et composition du top 5 %",
                 x=0.02, ha="left", fontsize=18, fontweight="bold")

    y = range(len(essais))[::-1]
    couleurs = [BLEU if abs(p - precision_champion) < 1e-9 else GRIS for p in essais["precision"]]
    g.barh(list(y), essais["precision"], color=couleurs, height=0.8)
    for yi, p in zip(y, essais["precision"]):
        g.text(p + 0.004, yi, pct(p), va="center", fontweight="bold", color=ENCRE, fontsize=12)
    g.set_yticks(list(y), essais.index, fontsize=12)
    prevalence = essais["prevalence"].iloc[0]
    g.axvline(prevalence, color="#56636b", linestyle="--", linewidth=1.5,
              label=f"Impayés dans la cohorte : {pct(prevalence)}")
    g.set_xlim(0, max(essais["precision"]) * 1.2)
    g.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    g.set_title("Précision parmi les 5 % premiers en validation", loc="left", fontweight="bold", fontsize=13)
    g.legend(loc="upper center", bbox_to_anchor=(0.8, -0.08), frameon=False)
    g.spines[["top", "right"]].set_visible(False)

    pop = cheque.set_index("groupe")
    lignes = [("population", "Population scorée", GRIS), ("top_5", "Top 5 %", ROUGE)]
    for i, (cle, nom, coul) in enumerate(lignes):
        r = pop.loc[cle]
        d.bar(i, r.part_beneficiaires_observes, color=coul, width=0.55)
        d.text(i, r.part_beneficiaires_observes + 0.01,
               f"{pct(r.part_beneficiaires_observes)} · {int(r.beneficiaires_observes)} clients",
               ha="center", fontweight="bold", fontsize=12)
    d.set_xticks([0, 1], [f"{nom}\n{int(pop.loc[cle].effectif):,} clients".replace(",", " ")
                          for cle, nom, _ in lignes], fontsize=11)
    d.set_ylim(0, max(pop.part_beneficiaires_observes) * 1.18)
    d.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    d.set_title("Clients avec un chèque énergie observé", loc="left", fontweight="bold", fontsize=13)
    style(d)

    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(SORTIE / "ciblage_top5.png", dpi=150)
    plt.close(fig)


# ------------------------------------------------------------------ figure 2
def figure_atypiques(f):
    f = f[(f.montant > 0) & (f.consommation_kwh > 0)].copy()
    f["prix_kwh"] = f.montant.astype(float) / f.consommation_kwh
    f["atypique"] = f.prix_kwh > SEUIL_KWH
    f["mois"] = pd.to_datetime(f.date_emission).dt.to_period("M").dt.to_timestamp()
    parmois = f.groupby("mois").agg(n=("atypique", "size"), atyp=("atypique", "sum"))
    parmois["part"] = parmois.atyp / parmois.n
    pire = parmois.part.idxmax()

    fig, (g, d) = plt.subplots(1, 2, figsize=(15, 6))
    fig.suptitle("Factures atypiques · Ciblage", x=0.03, ha="left", fontsize=18, fontweight="bold")

    g.bar(parmois.index, parmois.part, width=20, color=[ROUGE if p > 0.5 else GRIS for p in parmois.part])
    r = parmois.loc[pire]
    g.annotate(f"{int(r.atyp):,} sur {int(r.n):,}".replace(",", " "), xy=(pire, r.part),
               xytext=(15, 12), textcoords="offset points", color=ROUGE, fontweight="bold", fontsize=12,
               arrowprops={"arrowstyle": "-", "color": ROUGE})
    g.set_ylim(0, 1.15)
    g.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    g.set_ylabel(f"Part des factures au-delà de {SEUIL_KWH} €/kWh")
    g.set_title(f"Le lot de {pire:%m/%Y}", loc="left", fontweight="bold", fontsize=13)
    g.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%m/%Y"))
    style(g)

    normales, atyp = f[~f.atypique], f[f.atypique]
    d.scatter(normales.consommation_kwh, normales.montant.astype(float), s=6, alpha=0.25, color=BLEU,
              label="Autres factures")
    d.scatter(atyp.consommation_kwh, atyp.montant.astype(float), s=6, alpha=0.4, color=ROUGE,
              label=f"Factures signalées (> {SEUIL_KWH} €/kWh)")
    d.set_xscale("log"), d.set_yscale("log")
    rapport = atyp.prix_kwh.median() / normales.prix_kwh.median() if len(atyp) else float("nan")
    d.set_title(f"Le prix au kWh du lot vaut {rapport:.0f} fois le normal", loc="left",
                fontweight="bold", fontsize=13)
    d.set_xlabel("Consommation facturée (kWh)")
    d.set_ylabel("Montant facturé dans l'API (€)")
    d.legend(frameon=False, markerscale=3)
    d.grid(color="#eeeeee", linewidth=0.8)
    d.spines[["top", "right"]].set_visible(False)

    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(SORTIE / "ciblage_factures_atypiques.png", dpi=150)
    plt.close(fig)
    print(f"lot {pire:%m/%Y} : {int(r.atyp)} factures atypiques sur {int(r.n)} ; "
          f"prix médian {atyp.prix_kwh.median():.2f} €/kWh contre {normales.prix_kwh.median():.2f}")


def main():
    SORTIE.mkdir(exist_ok=True)
    figure_top5(essais_mlflow(), pd.read_csv(SORTIE / "comparaison_cheque_energie.csv"), champion())
    print("-> sortie/ciblage_top5.png")
    figure_atypiques(lire("select date_emission, montant, consommation_kwh from staging.stg_paiements"))
    print("-> sortie/ciblage_factures_atypiques.png")


if __name__ == "__main__":
    main()
