"""13 — Méthodologie et sources."""

from __future__ import annotations

import streamlit as st

from ui.chart_theme import render_dataframe, styled_table
from ui.components import callout_box, page_footer, section_header
from ui.data_context import get_official_sources_df
from ui.layouts import render_standard_page_shell


def render_page() -> None:
    ctx = render_standard_page_shell(
        category="DONNÉES & TRANSPARENCE",
        title="13 — Méthodologie et sources",
        objective=(
            "Cadre scientifique, règles anti-double comptage, distinction stocks vs flux, "
            "statuts de fiabilité et inventaire complet des 18 sources officielles."
        ),
        show_active_filters=False,
        require_non_empty=False,
    )
    if ctx is None:
        return
    df_full, _ = ctx
    min_y = int(df_full["Annee"].min())
    max_y = int(df_full["Annee"].max())

    section_header("Architecture et périmètre de la base consolidée")
    st.markdown(
        f"""
        - **Périmètre géographique** : Région Casablanca–Settat (9 préfectures et provinces canoniques, corridors métropolitains) et référentiels nationaux de cadrage.
        - **Couverture historique** : **{min_y}–{max_y}** (**{len(df_full):,}** observations mensuelles · **48 variables** · **16 segments**).
        - **Immutabilité** : le dataset source `mobilite_casa_settat_final.csv` est conservé strictement intact.
        """.replace(",", " ")
    )

    c1, c2 = st.columns(2, gap="medium")
    with c1:
        callout_box(
            "Règles anti-double comptage",
            "Les flux de voyageurs et de véhicules ne sont jamais additionnés. Le segment TCSP Combiné (Tramway + Busway), "
            "les totaux régionaux (Casablanca–Settat / Grand Casablanca) et les benchmarks nationaux (ONCF / ADM) sont isolés des sommes locales.",
        )
    with c2:
        callout_box(
            "Distinction Stocks vs Flux & Zéros pré-ouverture",
            "Les variables de stock (population, parc automobile, linéaire réseau, flotte) ne sont jamais sommées entre mois. "
            "Les 49 zéros antérieurs à l'ouverture d'une infrastructure sont exclus des moyennes sans jamais imputer NaN → 0.",
            warning=True,
        )

    section_header("Garde-fous scientifiques intégrés")
    st.markdown(
        r"""
        1. **Neutralisation des colonnes macro diffusées (broadcast)** : les indicateurs macroéconomiques et démographiques (`IPC_Transport_Base2017`, `IPC_Carburants_Base2017`, `Taux_Chomage_Pct`, `PIB_Regional_MDH`, `Population_Totale`) sont lus exclusivement sur leur segment natif en analyse statistique.
        2. **Correction documentaire d'unité** : `PIB_Regional_MDH` contient la part du PIB régional dans le PIB national (`31,3 %` à `32,3 %`) et est étiqueté `% du PIB national` dans les analyses.
        3. **Saisonnalité mesurée vs reconstruite** : les séries mensuelles issues de désagrégation (`Mixte_Reelle_Estimee`) ou de modélisation (`Estimee_Modele`) sont signalées explicitement face aux séries mensuelles directement observées (`Contexte_Economique_IPC`, `Bus_Casa` partiel, `Trafic_Routier_Postes_Permanents` partiel, `Securite_Routiere` partiel).
        4. **Validation temporelle & inférence** : les corrélations sont comparées en niveau vs différence première ($\Delta_1$) avec correction FDR (Benjamini–Hochberg) ; les régressions utilisent un split chronologique strict (80/20) sans fuite du futur ; les décompositions STL exigent $n \ge 24$ mois continus.
        5. **Précision géospatiale (SIG)** : toutes les géométries (limites administratives, lignes Tramway T1–T4, Busway BW1–BW2, réseau ONCF, autoroutes A3/A31) proviennent d'OpenStreetMap / Geofabrik vérifiés en WGS84 (EPSG:4326) et les tampons d'accessibilité sont calculés en projection métrique UTM 29N (EPSG:32629) et étiquetés comme distances à vol d'oiseau.
        """
    )

    section_header("Inventaire et registre de vérification des sources (MI-008)")
    callout_box(
        "Transparence sur l'état de vérification primaire",
        "Les 18 libellés ci-dessous proviennent de la colonne `Source_Reference` du jeu de données consolidé. "
        "Les fichiers sources primaires (PDF/tableaux bruts HCP, NARSA, Casa Transports, ONCF, ADM) ne sont pas "
        "archivés dans ce dépôt : le statut est donc qualifié de « Source étiquetée — vérification primaire en attente » "
        "dans `SOURCE_REGISTER.csv`, tandis que les couches géographiques OpenStreetMap/Geofabrik sont vérifiées localement.",
        warning=True,
    )
    from pathlib import Path
    import pandas as pd

    reg_path = Path(__file__).resolve().parents[1] / "SOURCE_REGISTER.csv"
    if reg_path.exists():
        reg_df = pd.read_csv(reg_path)
        render_dataframe(styled_table(reg_df), height=540)
    else:
        official_df = get_official_sources_df()
        render_dataframe(styled_table(official_df), height=540)

    page_footer(min_y, max_y)


render_page()
