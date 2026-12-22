"""
Registre centralisé des indicateurs statistiques — Mobility Insights Casablanca–Settat.

Définit rigoureusement pour chaque variable exploitable du dataset :
  - Libellé français, description, unité de mesure et échelle statistique
  - Classification Stock / Flux / Taux / Indice et méthode d'agrégation valide
  - Segments natifs (empêche le double comptage des variables macro diffusées)
  - Granularités géographique et temporelle
  - Variables mécaniquement dépendantes (à signaler/exclure des corrélations naïves)
  - Fiabilité des sources et limites statistiques documentées.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from src.geo_loader import load_territory_mapping

# Segments composites / benchmarks nationaux exclus par défaut des agrégats régionaux
COMPOSITE_SEGMENTS = frozenset({"TCSP_Casa_Combine"})
NATIONAL_BENCHMARK_SEGMENTS = frozenset({"Train_National_ONCF", "Autoroutes_National_ADM"})
NATIONAL_ZONES = frozenset(
    {
        "Maroc (National)",
        "Morocco (National)",
        "Maroc (Réseau Routier National)",
    }
)
REGIONAL_PARENT_ZONES = frozenset(
    {
        "Casablanca-Settat",
        "Region Casablanca-Settat",
    }
)
HISTORICAL_METRO_ZONES = frozenset(
    {
        "Grand Casablanca",
        "Wilaya Grand Casablanca",
    }
)
INTERPROVINCIAL_ZONES = frozenset(
    {
        "Casablanca - Médiouna - Nouaceur",
    }
)
CASABLANCA_SUBZONES = frozenset(
    {
        "Casablanca - Est",
        "Casablanca - Nord",
        "Casablanca - Sud",
        "Casablanca - Sidi Bernoussi",
    }
)
CANONICAL_9_PROVINCE_IDS = frozenset(
    {
        "casablanca",
        "mohammedia",
        "el_jadida",
        "settat",
        "berrechid",
        "benslimane",
        "nouaceur",
        "mediouna",
        "sidi_bennour",
    }
)
REGIONAL_AGGREGATE_ZONES = REGIONAL_PARENT_ZONES | HISTORICAL_METRO_ZONES | INTERPROVINCIAL_ZONES
BROADCAST_MACRO_COLUMNS = frozenset(
    {
        "IPC_Transport_Base2017",
        "IPC_Carburants_Base2017",
        "PIB_Regional_MDH",
        "Taux_Chomage_Pct",
        "Taux_Activite_Pct",
        "Population_Totale",
    }
)
ROAD_TRAFFIC_SEGMENTS = frozenset({"Autoroute_A3_A31", "Trafic_Routier_Postes_Permanents"})
ADDITIVE_REGIONAL_STOCK_KEYS = frozenset({"population", "vehicle_stock", "network_length"})
# AUD-001 : segments dont les zones présentes (ex. Wilaya Grand Casablanca + Settat + Ben Slimane pour
# Train_Regional_ONCF) constituent une partition additive disjointe et NON un parent écrasant des enfants.
DISJOINT_ADDITIVE_SEGMENTS = frozenset({"Train_Regional_ONCF"})
# AUD-013 : indicateurs économiques régionaux nativement annuels répétés mensuellement sur les lignes IPC
ANNUAL_REPEATED_ECONOMIC_KEYS = frozenset({"gdp_share_pct", "unemployment_rate", "activity_rate"})

RELIABILITY_MODES: dict[str, dict[str, Any]] = {
    "official_only": {
        "label_fr": "1. Officielles & calculées sur réel uniquement",
        "short_label": "Officielles uniquement",
        "statuses": ("Reelle_Officielle", "Calculee_Donnees_Reelles"),
        "description": "Observations directes officielles (RGPH, IPC HCP, comptages directs) et indicateurs calculés sur données réelles.",
    },
    "official_and_mixed": {
        "label_fr": "2. Officielles + Mixtes (bilans officiels désagrégés)",
        "short_label": "Officielles + Mixtes",
        "statuses": ("Reelle_Officielle", "Calculee_Donnees_Reelles", "Mixte_Reelle_Estimee"),
        "description": "Ajoute les séries mensuelles reconstruites conservant strictement les totaux annuels officiels.",
    },
    "all_observations": {
        "label_fr": "3. Toutes les observations (incluant interpolées & estimées)",
        "short_label": "Toutes observations",
        "statuses": (
            "Reelle_Officielle",
            "Calculee_Donnees_Reelles",
            "Mixte_Reelle_Estimee",
            "Interpolee",
            "Estimee_Modele",
        ),
        "description": "Base complète incluant les interpolations intercensitaires PCHIP et les estimations par modèle calibré.",
    },
}

STATUS_FR_LABELS: dict[str, str] = {
    "Reelle_Officielle": "Réelle officielle",
    "Calculee_Donnees_Reelles": "Calculée sur données réelles",
    "Mixte_Reelle_Estimee": "Mixte (bilan réel + désagrégation)",
    "Interpolee": "Interpolée (intercensitaire / série)",
    "Estimee_Modele": "Estimée par modèle calibré",
}

TRANSPORT_FLOW_SEGMENTS = (
    "Tramway_Casa",
    "Busway_Casa",
    "Bus_Casa",
    "TNR_Casa_Settat",
    "Train_Regional_ONCF",
    "Autoroute_A3_A31",
    "Trafic_Routier_Postes_Permanents",
)

PUBLIC_TRANSIT_SEGMENTS = (
    "Tramway_Casa",
    "Busway_Casa",
    "Bus_Casa",
    "TNR_Casa_Settat",
    "Train_Regional_ONCF",
)


@dataclass(frozen=True)
class IndicatorSpec:
    key: str
    column: str
    label_fr: str
    description_fr: str
    unit: str
    stock_or_flow: str  # "flux" | "stock" | "taux" | "indice"
    valid_aggregation: str  # "sum" | "mean" | "last"
    geographic_granularity: str
    temporal_granularity: str
    native_segments: tuple[str, ...]
    exclude_preopening_zeros: bool
    source_reliability: str
    statistical_limitations: str
    mechanically_linked: tuple[str, ...] = ()
    allow_cross_mode_sum: bool = False
    is_heterogeneous_unit: bool = False


INDICATOR_REGISTRY: dict[str, IndicatorSpec] = {
    "daily_flow": IndicatorSpec(
        key="daily_flow",
        column="Usagers_ou_Vehicules_Jour_Estime",
        label_fr="Flux journalier (usagers ou véhicules / jour)",
        description_fr="Fréquentation journalière moyenne estimée : voyageurs/j (TC) ou véhicules/j TMJA (axes routiers).",
        unit="usagers ou véh./j",
        stock_or_flow="flux",
        valid_aggregation="mean",
        geographic_granularity="Réseau urbain / Corridor / Région",
        temporal_granularity="Mensuelle",
        native_segments=TRANSPORT_FLOW_SEGMENTS,
        exclude_preopening_zeros=True,
        source_reliability="Mixte majoritaire (bilans annuels officiels + désagrégation saisonnière empirique) ; TNR et Busway estimés.",
        statistical_limitations="Unités hétérogènes (voyageurs vs véhicules) : ne jamais sommer entre TC et routes ; saisonnalité mensuelle en grande partie reconstruite.",
        mechanically_linked=("Voyageurs_Mois", "Indice_Frequentation_Base100", "Taux_Saturation_Pct"),
        allow_cross_mode_sum=False,
        is_heterogeneous_unit=True,
    ),
    "monthly_passengers": IndicatorSpec(
        key="monthly_passengers",
        column="Voyageurs_Mois",
        label_fr="Voyageurs mensuels (transports collectifs)",
        description_fr="Nombre mensuel de voyageurs transportés sur les réseaux collectifs urbains et ferroviaires.",
        unit="voyageurs/mois",
        stock_or_flow="flux",
        valid_aggregation="sum",
        geographic_granularity="Ville / Corridor / Province ONCF",
        temporal_granularity="Mensuelle",
        native_segments=PUBLIC_TRANSIT_SEGMENTS,
        exclude_preopening_zeros=True,
        source_reliability="Mixte sur Tramway/Bus (totaux annuels officiels conservés), Estimée sur TNR et Busway.",
        statistical_limitations="Exclure impérativement TCSP_Casa_Combine et Train_National_ONCF pour éviter tout double comptage.",
        mechanically_linked=("Usagers_ou_Vehicules_Jour_Estime", "Indice_Frequentation_Base100", "Taux_Saturation_Pct"),
        allow_cross_mode_sum=True,
    ),
    "ridership_index": IndicatorSpec(
        key="ridership_index",
        column="Indice_Frequentation_Base100",
        label_fr="Indice de fréquentation (Base 100)",
        description_fr="Indice normalisé en base 100 permettant de comparer les dynamiques relatives entre modes aux unités différentes.",
        unit="Base 100",
        stock_or_flow="indice",
        valid_aggregation="mean",
        geographic_granularity="Réseau / Corridor / Région",
        temporal_granularity="Mensuelle",
        native_segments=TRANSPORT_FLOW_SEGMENTS,
        exclude_preopening_zeros=True,
        source_reliability="Dérivé des séries de flux mensuels (officielles, mixtes ou modélisées selon le segment).",
        statistical_limitations="Un indice Base 100 ne s'additionne jamais ; la période de référence diffère selon la date d'ouverture du réseau.",
        mechanically_linked=("Usagers_ou_Vehicules_Jour_Estime", "Voyageurs_Mois"),
    ),
    "saturation_rate": IndicatorSpec(
        key="saturation_rate",
        column="Taux_Saturation_Pct",
        label_fr="Taux de saturation (%)",
        description_fr="Rapport entre la charge d'exploitation et la capacité nominale du réseau ou du corridor.",
        unit="%",
        stock_or_flow="taux",
        valid_aggregation="mean",
        geographic_granularity="Ville (Casablanca) / Corridor Casa–Berrechid–Settat",
        temporal_granularity="Mensuelle",
        native_segments=("Tramway_Casa", "Busway_Casa", "TNR_Casa_Settat", "Autoroute_A3_A31"),
        exclude_preopening_zeros=True,
        source_reliability="Mixte sur Tramway/A3–A31, Estimée sur TNR/Busway ; 1 valeur manquante (Tramway 2012-12).",
        statistical_limitations="Corrélation mécanique partielle avec les volumes journaliers à capacité constante ; ne jamais sommer.",
        mechanically_linked=("Usagers_ou_Vehicules_Jour_Estime", "Voyageurs_Mois"),
    ),
    "travel_time": IndicatorSpec(
        key="travel_time",
        column="Temps_Trajet_Moyen_Min",
        label_fr="Temps moyen de trajet (min)",
        description_fr="Durée moyenne d'un trajet de référence sur le réseau ou le corridor.",
        unit="minutes",
        stock_or_flow="taux",
        valid_aggregation="mean",
        geographic_granularity="Ville (Casablanca) / Corridor Casa–Berrechid–Settat",
        temporal_granularity="Mensuelle",
        native_segments=("Tramway_Casa", "Busway_Casa", "TNR_Casa_Settat", "Autoroute_A3_A31"),
        exclude_preopening_zeros=True,
        source_reliability="Seul le corridor Autoroute_A3_A31 présente une variabilité mensuelle (35 valeurs distinctes).",
        statistical_limitations="Quasi-constant (1 valeur unique) sur Tramway (26,67 min), Busway (24,0 min) et TNR (53,0 min) : variance nulle hors A3–A31.",
    ),
    "average_fare": IndicatorSpec(
        key="average_fare",
        column="Tarif_Moyen_MAD",
        label_fr="Tarif moyen (MAD)",
        description_fr="Tarif unitaire moyen ou coût péage/ticket de référence en dirhams marocains.",
        unit="MAD",
        stock_or_flow="taux",
        valid_aggregation="mean",
        geographic_granularity="Réseau / Corridor",
        temporal_granularity="Mensuelle (paliers tarifaires)",
        native_segments=("Tramway_Casa", "Busway_Casa", "Bus_Casa", "TNR_Casa_Settat", "Autoroute_A3_A31"),
        exclude_preopening_zeros=True,
        source_reliability="Tarifs officiels opérateurs (paliers discrets : 1 à 2 valeurs uniques par réseau).",
        statistical_limitations="Variable par paliers à très faible cardinalité : corrélation linéaire fragile sans contrôle des changements structurels.",
    ),
    "network_length": IndicatorSpec(
        key="network_length",
        column="Reseau_Km_Reel",
        label_fr="Linéaire d'infrastructure (km)",
        description_fr="Longueur exploitée du réseau de transport ou du réseau routier classé.",
        unit="km",
        stock_or_flow="stock",
        valid_aggregation="last",
        geographic_granularity="Réseau / Province / Région",
        temporal_granularity="Mensuelle (stock par paliers)",
        native_segments=("Tramway_Casa", "Busway_Casa", "Bus_Casa", "TNR_Casa_Settat", "Autoroute_A3_A31", "Reseau_Routier_Terrestre"),
        exclude_preopening_zeros=True,
        source_reliability="Officielle / Mixte (paliers lors des extensions T1–T4, BW1–BW2, A31).",
        statistical_limitations="Variable de STOCK : ne jamais sommer entre mois ; ne pas mélanger linéaire routier classé et linéaire tramway.",
    ),
    "fleet_size": IndicatorSpec(
        key="fleet_size",
        column="Nombre_Vehicules_Flotte",
        label_fr="Flotte en exploitation (véhicules / rames / taxis)",
        description_fr="Nombre d'unités de matériel roulant en exploitation.",
        unit="unités",
        stock_or_flow="stock",
        valid_aggregation="last",
        geographic_granularity="Ville / Grand Casablanca",
        temporal_granularity="Mensuelle (stock)",
        native_segments=("Tramway_Casa", "Busway_Casa", "Bus_Casa", "Taxi_Casa"),
        exclude_preopening_zeros=True,
        source_reliability="Officielle / Mixte (Casa Transports, Cour des Comptes, Wilaya).",
        statistical_limitations="Variable de STOCK aux unités hétérogènes (rames de tramway vs bus vs taxis) : analyser par mode séparément.",
        mechanically_linked=("Nombre_Taxis",),
        is_heterogeneous_unit=True,
    ),
    "frequency": IndicatorSpec(
        key="frequency",
        column="Frequence_Passage_Heure",
        label_fr="Fréquence de passage (véh. ou trains / heure)",
        description_fr="Cadencement horaire moyen offert sur le réseau en heure de pointe / exploitation.",
        unit="passages/h",
        stock_or_flow="taux",
        valid_aggregation="mean",
        geographic_granularity="Réseau / Corridor",
        temporal_granularity="Mensuelle (paliers d'offre)",
        native_segments=("Tramway_Casa", "Busway_Casa", "TNR_Casa_Settat"),
        exclude_preopening_zeros=True,
        source_reliability="Données d'offre opérateurs (Casa Transports, ONCF).",
        statistical_limitations="Évolue par paliers lors des changements de grille horaire ou d'acquisition de rames.",
    ),
    "revenue_mdh": IndicatorSpec(
        key="revenue_mdh",
        column="Recettes_Transport_MDH",
        label_fr="Recettes de transport (MDH)",
        description_fr="Chiffre d'affaires / recettes d'exploitation publiées en millions de dirhams.",
        unit="MDH",
        stock_or_flow="flux",
        valid_aggregation="mean",
        geographic_granularity="Réseau / National (ONCF, ADM)",
        temporal_granularity="Annuelle répétée mensuellement",
        native_segments=("Tramway_Casa", "Bus_Casa", "Train_National_ONCF", "Autoroutes_National_ADM"),
        exclude_preopening_zeros=True,
        source_reliability="Bilans financiers officiels (ONCF/AMMC, ADM, Cour des Comptes), répétés en paliers annuels.",
        statistical_limitations="Série en paliers annuels (6–7 valeurs uniques sur ONCF/ADM, 1 valeur sur Tramway/Bus) : ne pas sommer sur 12 mois.",
    ),
    "ipc_transport": IndicatorSpec(
        key="ipc_transport",
        column="IPC_Transport_Base2017",
        label_fr="IPC Transport (Base 100 = 2017)",
        description_fr="Indice officiel des Prix à la Consommation — division Transport (HCP).",
        unit="Base 2017",
        stock_or_flow="indice",
        valid_aggregation="mean",
        geographic_granularity="Ville (Casablanca, Settat)",
        temporal_granularity="Mensuelle (2017-01 à 2026-08)",
        native_segments=("Contexte_Economique_IPC",),
        exclude_preopening_zeros=False,
        source_reliability="100 % Réelle officielle (HCP Base de Données Statistiques, 232 obs.).",
        statistical_limitations="Diffusée (broadcast) sur d'autres segments dans le CSV brut : toujours extraire depuis Contexte_Economique_IPC.",
        mechanically_linked=("IPC_Carburants_Base2017",),
    ),
    "ipc_fuel": IndicatorSpec(
        key="ipc_fuel",
        column="IPC_Carburants_Base2017",
        label_fr="IPC Carburants (Base 100 = 2017)",
        description_fr="Indice officiel des Prix à la Consommation — Carburants et lubrifiants (HCP).",
        unit="Base 2017",
        stock_or_flow="indice",
        valid_aggregation="mean",
        geographic_granularity="Ville (Casablanca, Settat)",
        temporal_granularity="Mensuelle (2017-01 à 2026-08)",
        native_segments=("Contexte_Economique_IPC",),
        exclude_preopening_zeros=False,
        source_reliability="100 % Réelle officielle (HCP, 232 obs.).",
        statistical_limitations="Composante majeure de l'IPC Transport (forte colinéarité mécanique avec IPC_Transport_Base2017).",
        mechanically_linked=("IPC_Transport_Base2017",),
    ),
    "unemployment_rate": IndicatorSpec(
        key="unemployment_rate",
        column="Taux_Chomage_Pct",
        label_fr="Taux de chômage régional (%)",
        description_fr="Taux de chômage régional Casablanca–Settat (HCP).",
        unit="%",
        stock_or_flow="taux",
        valid_aggregation="mean",
        geographic_granularity="Région / Ville (rattaché IPC)",
        temporal_granularity="Annuelle/trimestrielle répétée mensuellement",
        native_segments=("Contexte_Economique_IPC",),
        exclude_preopening_zeros=False,
        source_reliability="Indicateur macro HCP diffusé sur plusieurs segments ; lire uniquement depuis le segment natif.",
        statistical_limitations="Valeurs répétées par année/période : faible nombre de degrés de liberté effectifs.",
        mechanically_linked=("Taux_Activite_Pct",),
    ),
    "activity_rate": IndicatorSpec(
        key="activity_rate",
        column="Taux_Activite_Pct",
        label_fr="Taux d'activité régional (%)",
        description_fr="Taux d'activité de la population en âge de travailler (HCP).",
        unit="%",
        stock_or_flow="taux",
        valid_aggregation="mean",
        geographic_granularity="Région / Ville (rattaché IPC)",
        temporal_granularity="Annuelle répétée mensuellement",
        native_segments=("Contexte_Economique_IPC",),
        exclude_preopening_zeros=False,
        source_reliability="Indicateur macro HCP ; lire exclusivement sur son segment natif.",
        statistical_limitations="Valeurs répétées mensuellement ; ne jamais agréger sur l'ensemble des segments du CSV.",
        mechanically_linked=("Taux_Chomage_Pct",),
    ),
    "gdp_share_pct": IndicatorSpec(
        key="gdp_share_pct",
        column="PIB_Regional_MDH",
        label_fr="Part du PIB régional dans le PIB national (%)",
        description_fr="Poids économique de la région Casablanca–Settat dans le PIB national (colonne CSV nommée PIB_Regional_MDH, valeurs 31,3–32,3 %).",
        unit="% du PIB national",
        stock_or_flow="taux",
        valid_aggregation="mean",
        geographic_granularity="Région Casablanca–Settat",
        temporal_granularity="Annuelle répétée mensuellement",
        native_segments=("Contexte_Economique_IPC",),
        exclude_preopening_zeros=False,
        source_reliability="Comptes régionaux HCP (paliers annuels).",
        statistical_limitations="Anomalie de nommage détectée lors de l'audit : l'unité réelle est un pourcentage (31,3–32,3 %), pas des MDH. Très faible variance.",
    ),
    "population": IndicatorSpec(
        key="population",
        column="Population_Totale",
        label_fr="Population totale (RGPH)",
        description_fr="Effectif de population par préfecture/province (recensements RGPH 1960–2024 et interpolations PCHIP).",
        unit="habitants",
        stock_or_flow="stock",
        valid_aggregation="last",
        geographic_granularity="Préfecture / Province / Grand Casablanca",
        temporal_granularity="Mensuelle (98,8 % interpolée PCHIP entre 5 recensements)",
        native_segments=("Contexte_Demographique",),
        exclude_preopening_zeros=False,
        source_reliability="30 points de recensement officiels RGPH + 2 538 interpolations PCHIP.",
        statistical_limitations="Variable de STOCK hautement autocorrélée et interpolée : risque élevé de corrélation fallacieuse avec toute série tendancielle.",
        mechanically_linked=("Population_Urbaine", "Nombre_Menages", "Taux_Urbanisation_Pct"),
    ),
    "urbanization_rate": IndicatorSpec(
        key="urbanization_rate",
        column="Taux_Urbanisation_Pct",
        label_fr="Taux d'urbanisation (%)",
        description_fr="Part de la population urbaine (Grand Casablanca, 1960–2004).",
        unit="%",
        stock_or_flow="taux",
        valid_aggregation="mean",
        geographic_granularity="Grand Casablanca",
        temporal_granularity="Mensuelle (interpolée intercensitaire)",
        native_segments=("Contexte_Demographique",),
        exclude_preopening_zeros=False,
        source_reliability="RGPH HCP + interpolation intercensitaire PCHIP.",
        statistical_limitations="Disponible uniquement sur Grand Casablanca (540 obs., 93,45–95,80 %) : série monotone quasi-déterministe.",
        mechanically_linked=("Population_Totale", "Population_Urbaine"),
    ),
    "vehicle_stock": IndicatorSpec(
        key="vehicle_stock",
        column="Parc_Automobile_Total",
        label_fr="Parc automobile en circulation (stock)",
        description_fr="Stock total de véhicules immatriculés en circulation (Casablanca, Mohammedia, Grand Casa, Maroc).",
        unit="véhicules",
        stock_or_flow="stock",
        valid_aggregation="last",
        geographic_granularity="Province / Grand Casablanca / National",
        temporal_granularity="Paliers pluri-annuels (3 à 6 valeurs uniques par zone)",
        native_segments=("Parc_Automobile",),
        exclude_preopening_zeros=False,
        source_reliability="Mixte NARSA/METL/DRET (paliers historiques avec lacunes).",
        statistical_limitations="Variable de STOCK en paliers : ne jamais sommer entre mois ; préférer Immatriculations_Nouvelles pour l'analyse mensuelle.",
    ),
    "new_registrations": IndicatorSpec(
        key="new_registrations",
        column="Immatriculations_Nouvelles",
        label_fr="Nouvelles immatriculations mensuelles",
        description_fr="Flux mensuel de véhicules nouvellement immatriculés par province/préfecture.",
        unit="véhicules/mois",
        stock_or_flow="flux",
        valid_aggregation="sum",
        geographic_granularity="Province / Préfecture / Sous-zones Casablanca",
        temporal_granularity="Mensuelle (jusqu'à 240 mois continus)",
        native_segments=("Parc_Automobile",),
        exclude_preopening_zeros=False,
        source_reliability="Mixte (totaux annuels officiels NARSA/METL + désagrégation mensuelle).",
        statistical_limitations="Ne jamais sommer Casablanca-Settat avec les provinces individuelles ni doubler Casablanca avec ses 4 sous-zones.",
    ),
    "accidents": IndicatorSpec(
        key="accidents",
        column="Nombre_Accidents",
        label_fr="Accidents corporels de la route",
        description_fr="Nombre mensuel d'accidents corporels enregistrés par territoire.",
        unit="accidents/mois",
        stock_or_flow="flux",
        valid_aggregation="sum",
        geographic_granularity="Province / Préfecture / Région",
        temporal_granularity="Mensuelle (2007–2013 & 2016–2020, lacune 2014–2015)",
        native_segments=("Securite_Routiere",),
        exclude_preopening_zeros=False,
        source_reliability="Réelle officielle (36 obs.) + Mixte NARSA/MTL (384 obs.) + Interpolée (48 obs.).",
        statistical_limitations="Valeurs décimales issues de désagrégations mensuelles ; rupture 2014–2015 et changement de nomenclature territoriale.",
        mechanically_linked=("Nombre_Deces", "Nombre_Blesses_Graves", "Nombre_Blesses_Legers"),
    ),
    "fatalities": IndicatorSpec(
        key="fatalities",
        column="Nombre_Deces",
        label_fr="Décès routiers",
        description_fr="Nombre mensuel de personnes tuées dans des accidents de la route.",
        unit="décès/mois",
        stock_or_flow="flux",
        valid_aggregation="sum",
        geographic_granularity="Province / Préfecture / Région",
        temporal_granularity="Mensuelle (2007–2013 & 2016–2020)",
        native_segments=("Securite_Routiere",),
        exclude_preopening_zeros=False,
        source_reliability="NARSA / MTL / Gendarmerie Royale / HCP.",
        statistical_limitations="Mêmes limites de lacunes temporelles (2014–2015) et de désagrégation que Nombre_Accidents.",
        mechanically_linked=("Nombre_Accidents", "Nombre_Blesses_Graves", "Nombre_Blesses_Legers"),
    ),
    "severe_injuries": IndicatorSpec(
        key="severe_injuries",
        column="Nombre_Blesses_Graves",
        label_fr="Blessés graves routiers",
        description_fr="Nombre mensuel de blessés graves dans les accidents corporels.",
        unit="blessés graves/mois",
        stock_or_flow="flux",
        valid_aggregation="sum",
        geographic_granularity="Province / Préfecture / Région",
        temporal_granularity="Mensuelle (2016–2020 principalement)",
        native_segments=("Securite_Routiere",),
        exclude_preopening_zeros=False,
        source_reliability="MTL / NARSA Bilans Provinciaux.",
        statistical_limitations="Non renseigné sur une partie de la période historique 2007–2013.",
        mechanically_linked=("Nombre_Accidents", "Nombre_Deces", "Nombre_Blesses_Legers"),
    ),
}

INDICATOR_BY_COLUMN: dict[str, IndicatorSpec] = {
    spec.column: spec for spec in INDICATOR_REGISTRY.values()
}


def get_indicator_spec(key_or_column: str) -> IndicatorSpec:
    if key_or_column in INDICATOR_REGISTRY:
        return INDICATOR_REGISTRY[key_or_column]
    if key_or_column in INDICATOR_BY_COLUMN:
        return INDICATOR_BY_COLUMN[key_or_column]
    raise KeyError(f"Indicateur inconnu dans le registre : '{key_or_column}'")


def registry_as_dataframe() -> pd.DataFrame:
    rows = []
    for spec in INDICATOR_REGISTRY.values():
        rows.append(
            {
                "Indicateur": spec.label_fr,
                "Colonne CSV": spec.column,
                "Unité": spec.unit,
                "Nature": spec.stock_or_flow.capitalize(),
                "Agrégation valide": spec.valid_aggregation,
                "Granularité géographique": spec.geographic_granularity,
                "Granularité temporelle": spec.temporal_granularity,
                "Segments natifs": ", ".join(spec.native_segments),
                "Fiabilité": spec.source_reliability,
                "Limites statistiques": spec.statistical_limitations,
            }
        )
    return pd.DataFrame(rows)


def _parse_kpi_flag_tokens(cell_value: Any) -> set[str]:
    """Extrait les noms de colonnes listés dans `KPI_Estimes` ou `KPI_Calcules`."""
    if pd.isna(cell_value):
        return set()
    tokens = [tok.strip() for tok in str(cell_value).split(";") if tok.strip()]
    return {tok.split("(")[0].strip() for tok in tokens if tok.split("(")[0].strip()}


def classify_cell_provenance(
    df: pd.DataFrame,
    column: str,
    native_segments: tuple[str, ...],
) -> pd.Series:
    """
    Détermine le statut effectif au niveau indicateur (cellule) avant filtrage de fiabilité (MI-005),
    harmonisé avec le moteur centralisé `src/provenance.py`.
    Empêche une cellule explicitement marquée dans `KPI_Estimes` ou diffusée en broadcast sur un
    segment non natif de passer le filtre `official_only` malgré `Statut_Donnee == Reelle_Officielle`.
    """
    from src.provenance import classify_cell_provenance_detailed

    detailed = classify_cell_provenance_detailed(df, column, native_segments=native_segments)
    legacy_map = {
        "OFFICIELLE_PRIMAIRE_VERIFIEE": "Reelle_Officielle",
        "OFFICIELLE_DECLAREE_SANS_DOCUMENT": "Reelle_Officielle",
        "CALCULEE_SUR_REELLES": "Calculee_Donnees_Reelles",
        "BILAN_ANNUEL_DESAGREGE": "Mixte_Reelle_Estimee",
        "INTERPOLEE": "Interpolee",
        "MODELISEE": "Estimee_Modele",
        "ZERO_STRUCTUREL_PRE_OUVERTURE": "Zero_Structurel_Pre_Ouverture",
        "INDISPONIBLE": "Non renseigné",
        "NON_APPLICABLE": "Non renseigné",
    }
    cell_status = detailed.map(legacy_map).fillna("Non renseigné")

    # Conserver l'étiquette distincte `Diffusee_Officielle_IPC` lorsque l'IPC est diffusé hors segment natif
    if "Segment" in df.columns and column in ("IPC_Transport_Base2017", "IPC_Carburants_Base2017"):
        seg_series = df["Segment"].fillna("").astype(str).str.strip()
        non_native = ~seg_series.isin(native_segments)
        if non_native.any():
            cell_status = cell_status.where(~non_native, "Diffusee_Officielle_IPC")

    return cell_status


def has_heterogeneous_units(frame: pd.DataFrame, indicator_key: str) -> tuple[bool, str]:
    """Vérifie si une sélection mélange des unités physiques incompatibles (ex: voyageurs/j vs véhicules/j, MI-030)."""
    spec = get_indicator_spec(indicator_key)
    if not spec.is_heterogeneous_unit or frame.empty or "Segment" not in frame.columns:
        return False, ""
    segs = set(frame["Segment"].dropna().astype(str).str.strip().unique())
    if len(segs) <= 1:
        return False, ""
    if spec.key == "daily_flow":
        has_transit = bool(segs & set(PUBLIC_TRANSIT_SEGMENTS))
        has_road = bool(segs & ROAD_TRAFFIC_SEGMENTS)
        if has_transit and has_road:
            return (
                True,
                "Unités hétérogènes incompatibles : la sélection mélange des flux de transports collectifs "
                "(voyageurs/jour) et des flux routiers (véhicules/jour). Filtrer par segment ou séparer les graphiques.",
            )
    elif spec.key == "fleet_size":
        return (
            True,
            "Unités hétérogènes incompatibles : la sélection mélange plusieurs matériels roulants "
            "(rames de tramway, bus, taxis). Filtrer sur un seul mode de transport.",
        )
    return False, ""


def resolve_non_overlapping_geographic_grain(
    frame: pd.DataFrame,
    indicator_key: str,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """
    Sélectionne un grain géographique unique et mutuellement exclusif par période afin d'empêcher
    tout double comptage parent + enfant (MI-001) et toute agrégation arbitraire de stocks (MI-002).
    Invariant par rapport à l'ordre initial des lignes du DataFrame.
    """
    meta: dict[str, Any] = {
        "grain_mode": "empty",
        "rows_dropped_overlap": 0,
        "perimeter_break": False,
        "warnings": [],
    }
    if frame is None or frame.empty:
        return pd.DataFrame() if frame is None else frame.copy(), meta

    spec = get_indicator_spec(indicator_key)
    work = frame.copy()
    if "Zone" in work.columns:
        work["Zone"] = work["Zone"].fillna("").astype(str).str.strip()
    else:
        work["Zone"] = ""
    if "Segment" in work.columns:
        work["Segment"] = work["Segment"].fillna("").astype(str).str.strip()
    else:
        work["Segment"] = ""

    if "territory_id" not in work.columns:
        mapping = load_territory_mapping()
        if not mapping.empty:
            m_sub = mapping[["csv_zone", "territory_id"]].drop_duplicates("csv_zone")
            work = work.merge(m_sub, left_on="Zone", right_on="csv_zone", how="left").drop(columns=["csv_zone"])
        else:
            work["territory_id"] = work["Zone"].str.lower()

    if "_date" not in work.columns:
        return work.sort_values(["Segment", "Zone"]).reset_index(drop=True), {**meta, "grain_mode": "undated"}

    # Tri canonique déterministe (garantit l'invariance à toute permutation des lignes)
    work = work.sort_values(["_date", "Segment", "Zone"]).reset_index(drop=True)
    work["_ym_key"] = work["_date"].dt.to_period("M").dt.to_timestamp()

    kept_parts: list[pd.DataFrame] = []
    grains_used: set[str] = set()
    dropped_rows = 0

    for (_seg, _ym), grp in work.groupby(["Segment", "_ym_key"], sort=True):
        zones_present = set(grp["Zone"].unique())
        if len(zones_present) <= 1:
            kept_parts.append(grp)
            z_only = next(iter(zones_present)) if zones_present else ""
            if z_only in REGIONAL_PARENT_ZONES:
                grains_used.add("regional_parent")
            elif z_only in HISTORICAL_METRO_ZONES:
                grains_used.add("historical_metro")
            else:
                grains_used.add("single_zone")
            continue

        # 0. AUD-001 : segments à partition territoriale additive disjointe (ex. Train_Regional_ONCF :
        # Wilaya Grand Casablanca + Province de Settat + Province de Ben Slimane -> ne PAS éliminer Settat/Ben Slimane)
        if _seg in DISJOINT_ADDITIVE_SEGMENTS:
            kept_parts.append(grp)
            grains_used.add("disjoint_territories")
            continue

        # 1. Parent régional Casablanca-Settat présent -> conserver uniquement le parent régional
        reg_mask = grp["Zone"].isin(REGIONAL_PARENT_ZONES)
        if reg_mask.any():
            kept = grp.loc[reg_mask]
            dropped_rows += int(len(grp) - len(kept))
            kept_parts.append(kept)
            grains_used.add("regional_parent")
            continue

        # 2. Partition complète et mutuellement exclusive des 9 provinces Casablanca-Settat
        prov_mask = (
            ~grp["Zone"].isin(REGIONAL_AGGREGATE_ZONES)
            & ~grp["Zone"].isin(CASABLANCA_SUBZONES)
            & grp["territory_id"].isin(CANONICAL_9_PROVINCE_IDS)
        )
        prov_ids = set(grp.loc[prov_mask, "territory_id"].dropna().unique())
        if prov_ids == CANONICAL_9_PROVINCE_IDS:
            kept = grp.loc[prov_mask]
            dropped_rows += int(len(grp) - len(kept))
            kept_parts.append(kept)
            grains_used.add("partition_9_provinces")
            continue

        # 3. Agrégat métropolitain historique Grand Casablanca présent sans les 9 provinces complètes
        metro_mask = grp["Zone"].isin(HISTORICAL_METRO_ZONES)
        if metro_mask.any():
            kept = grp.loc[metro_mask]
            dropped_rows += int(len(grp) - len(kept))
            kept_parts.append(kept)
            grains_used.add("historical_metro")
            continue

        # 4. Déduplication de chevauchements infra-régionaux (Casablanca direct vs 4 sous-zones ; inter-provincial)
        kept = grp.copy()
        if "Casablanca" in zones_present and (zones_present & CASABLANCA_SUBZONES):
            kept = kept[~kept["Zone"].isin(CASABLANCA_SUBZONES)]
        if (zones_present & INTERPROVINCIAL_ZONES) and (
            set(kept["territory_id"].dropna().unique()) & {"casablanca", "mediouna", "nouaceur"}
        ):
            kept = kept[~kept["Zone"].isin(INTERPROVINCIAL_ZONES)]

        dropped_rows += int(len(grp) - len(kept))
        kept_parts.append(kept)
        grains_used.add("disjoint_territories")

    resolved = pd.concat(kept_parts, ignore_index=True) if kept_parts else work.iloc[0:0].copy()
    resolved = resolved.drop(columns=["_ym_key"], errors="ignore")
    resolved = resolved.sort_values(["_date", "Segment", "Zone"]).reset_index(drop=True)

    warnings_list: list[str] = []
    if dropped_rows > 0:
        warnings_list.append(
            f"Anti-double comptage géographique appliqué : {dropped_rows} ligne(s) redondante(s) parent/enfant "
            "écartée(s) afin de conserver un grain territorial unique par période."
        )
    perimeter_break = "historical_metro" in grains_used and bool(
        grains_used & {"regional_parent", "partition_9_provinces", "single_zone", "disjoint_territories"}
    )
    if perimeter_break:
        if grains_used & {"regional_parent", "partition_9_provinces"}:
            warnings_list.append(
                "Rupture de périmètre administratif détectée dans la série : passage de l'ancien périmètre "
                "Grand Casablanca au périmètre élargi Région Casablanca–Settat (9 préfectures/provinces)."
            )
        else:
            warnings_list.append(
                "Rupture de périmètre géographique détectée dans la série : mélange entre l'ancien agrégat "
                "Grand Casablanca et des territoires isolés non équivalents (ne pas comparer directement les niveaux)."
            )

    grain_label = (
        next(iter(grains_used))
        if len(grains_used) == 1
        else "+".join(sorted(grains_used))
    )
    meta = {
        "grain_mode": grain_label,
        "grains_used": sorted(grains_used),
        "rows_dropped_overlap": dropped_rows,
        "perimeter_break": perimeter_break,
        "is_stock": spec.stock_or_flow == "stock" or spec.valid_aggregation == "last",
        "warnings": warnings_list,
    }
    return resolved, meta


def extract_clean_indicator_frame(
    df: pd.DataFrame,
    indicator_key: str,
    reliability_mode: str = "all_observations",
    exclude_national: bool = True,
    exclude_composite: bool = True,
    exclude_regional_aggregates: bool = False,
    segments: list[str] | None = None,
    zones: list[str] | None = None,
    year_range: tuple[int, int] | None = None,
    months: list[int] | None = None,
    deduplicate_annual_repeated: bool = True,
) -> pd.DataFrame:
    """
    Extrait une vue propre et scientifiquement cohérente pour un indicateur donné :
      - Filtre strictement sur les segments natifs (évite les colonnes macro diffusées)
      - Exclut les benchmarks nationaux et segments composites (anti-double comptage)
      - Applique la provenance au niveau cellule (KPI_Estimes / KPI_Calcules / broadcast)
        AVANT le filtrage par mode de fiabilité (MI-005)
      - Exclut les zéros pré-ouverture lorsque applicable sans jamais imputer NaN -> 0
      - Attache la colonne `territory_id` canonique via territory_mapping.csv.
    """
    spec = get_indicator_spec(indicator_key)
    if spec.column not in df.columns:
        return pd.DataFrame()

    work = df.copy()
    work["Segment"] = work["Segment"].astype(str).str.strip()
    work["Zone"] = work["Zone"].astype(str).str.strip()
    work["Statut_Donnee"] = work["Statut_Donnee"].fillna("Non renseigné").astype(str).str.strip()

    # Restriction aux segments natifs (empêche la lecture des colonnes macro broadcastées)
    work = work[work["Segment"].isin(spec.native_segments)]

    if exclude_composite:
        work = work[~work["Segment"].isin(COMPOSITE_SEGMENTS)]
    if exclude_national:
        work = work[~work["Segment"].isin(NATIONAL_BENCHMARK_SEGMENTS) & ~work["Zone"].isin(NATIONAL_ZONES)]
    if exclude_regional_aggregates:
        work = work[~work["Zone"].isin(REGIONAL_AGGREGATE_ZONES)]

    # Provenance au niveau cellule (MI-005) avant filtrage de fiabilité
    work["_cell_status"] = classify_cell_provenance(work, spec.column, spec.native_segments)

    # Filtrage par mode de fiabilité sur la provenance cellule
    allowed_statuses = RELIABILITY_MODES.get(reliability_mode, RELIABILITY_MODES["all_observations"])["statuses"]
    work = work[work["_cell_status"].isin(allowed_statuses)]

    if segments:
        work = work[work["Segment"].isin(segments)]

    # Date normalisée
    if "Date" in work.columns:
        if not pd.api.types.is_datetime64_any_dtype(work["Date"]):
            work["_date"] = pd.to_datetime(work["Date"].astype(str).str.strip(), format="%Y-%m", errors="coerce")
            if work["_date"].isna().any():
                work["_date"] = work["_date"].fillna(pd.to_datetime(work["Date"], errors="coerce"))
        else:
            work["_date"] = work["Date"]
    else:
        work["_date"] = pd.NaT

    # Territoire canonique attaché avant le filtrage zones pour permettre la résolution d'alias (MI-032)
    mapping = load_territory_mapping()
    if not mapping.empty:
        m_sub = mapping[["csv_zone", "territory_id", "canonical_name", "geographic_level"]].drop_duplicates("csv_zone")
        work = work.merge(m_sub, left_on="Zone", right_on="csv_zone", how="left").drop(columns=["csv_zone"])
    else:
        work["territory_id"] = work["Zone"].str.lower()
        work["canonical_name"] = work["Zone"]
        work["geographic_level"] = "Non classé"

    if zones:
        # AUD-018 : résoudre chaque zone demandée indépendamment (exact OU alias canonique / territory_id)
        # afin qu'une sélection mixte (ex: ["Préfecture de Casablanca", "Settat"]) ne perde aucune entité.
        requested_list = [str(z).strip() for z in zones if str(z).strip()]
        combined_mask = pd.Series(False, index=work.index)
        unresolved: list[str] = []
        resolved_map: dict[str, list[str]] = {}
        for z_req in requested_list:
            z_exact = work["Zone"] == z_req
            if z_exact.any():
                combined_mask = combined_mask | z_exact
                resolved_map[z_req] = sorted(work.loc[z_exact, "Zone"].unique().tolist())
                continue
            matched_ids: set[str] = set()
            if not mapping.empty:
                matched_ids = set(
                    mapping.loc[
                        (mapping["csv_zone"].astype(str).str.strip() == z_req)
                        | (mapping["canonical_name"].astype(str).str.strip() == z_req)
                        | (mapping["territory_id"].astype(str).str.strip() == z_req.lower()),
                        "territory_id",
                    ]
                    .dropna()
                    .unique()
                )
            if not matched_ids:
                # Repli insensible à la casse / préfixe ("Settat" -> "Province de Settat")
                z_low = z_req.lower()
                z_tid = work["territory_id"].fillna("").astype(str).str.lower()
                z_can = work["canonical_name"].fillna("").astype(str).str.lower()
                alias_hit = (z_tid == z_low) | (z_can == z_low) | (z_can.str.endswith(f" {z_low}"))
            else:
                alias_hit = work["territory_id"].isin(matched_ids)
            if alias_hit.any():
                # Si des lignes provinciales directes coexistent avec des sous-zones pour le même territory_id,
                # éviter de doubler la sélection lorsque la demande porte sur la province canonique.
                if "geographic_level" in work.columns:
                    prov_direct = alias_hit & (work["geographic_level"] == "Province/Préfecture")
                    if prov_direct.any():
                        alias_hit = prov_direct
                combined_mask = combined_mask | alias_hit
                resolved_map[z_req] = sorted(work.loc[alias_hit, "Zone"].unique().tolist())
            else:
                unresolved.append(z_req)
        work = work[combined_mask]
        work.attrs["unresolved_zones"] = unresolved
        work.attrs["resolved_zone_map"] = resolved_map

    if year_range is not None and "Annee" in work.columns:
        work = work[pd.to_numeric(work["Annee"], errors="coerce").between(year_range[0], year_range[1])]
    if months and "Mois" in work.columns:
        work = work[pd.to_numeric(work["Mois"], errors="coerce").isin(months)]

    # Conversion numérique sécurisée (sans remplacer NaN par 0)
    work["_value"] = pd.to_numeric(work[spec.column], errors="coerce")
    work["_value"] = work["_value"].replace([np.inf, -np.inf], np.nan)
    work = work[work["_value"].notna()].copy()

    if spec.exclude_preopening_zeros:
        from src.provenance import is_cell_pre_service_structural_zero

        pre_zero_mask = is_cell_pre_service_structural_zero(work, spec.column, native_segments=spec.native_segments)
        work = work[~pre_zero_mask].copy()

    # AUD-013 : les covariables économiques annuelles (PIB_Regional_MDH, Taux_Chomage_Pct, Taux_Activite_Pct)
    # sont répétées sur 12 mois × 2 villes dans Contexte_Economique_IPC. Sans déduplication, leur taille
    # d'échantillon apparente (144, 216, 192) est artificiellement gonflée par ~24× vs les années réelles (6, 9, 8).
    if indicator_key in ANNUAL_REPEATED_ECONOMIC_KEYS and not work.empty and "Annee" in work.columns:
        n_raw_rows = int(len(work))
        yr_series = pd.to_numeric(work["Annee"], errors="coerce")
        within_yr_nunique = work.assign(_yr_tmp=yr_series).groupby("_yr_tmp")["_value"].nunique()
        if deduplicate_annual_repeated:
            work = work.assign(_yr_dedup=yr_series).dropna(subset=["_yr_dedup"]).sort_values(["_yr_dedup", "_date"])
            work = work.drop_duplicates(subset=["_yr_dedup"], keep="first").copy()
            work["Zone"] = "Région Casablanca-Settat (palier annuel)"
            work["territory_id"] = "region_casablanca_settat"
            work["canonical_name"] = "Région Casablanca-Settat"
            work["geographic_level"] = "Région"
            work["_date"] = pd.to_datetime(work["_yr_dedup"].astype(int).astype(str) + "-01-01")
            work = work.drop(columns=["_yr_dedup"])
        work.attrs["native_frequency"] = "YS"
        work.attrs["is_repeated_annual_covariate"] = True
        work.attrs["unique_region_years"] = int(yr_series.dropna().nunique())
        work.attrs["repeated_monthly_rows"] = n_raw_rows
        work.attrs["max_distinct_values_per_year"] = int(within_yr_nunique.max()) if not within_yr_nunique.empty else 0
    else:
        work.attrs["native_frequency"] = spec.temporal_granularity

    return work.sort_values(["_date", "Segment", "Zone"]).reset_index(drop=True)
