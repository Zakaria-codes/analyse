"""
Moteur d'analyse des séries temporelles — Mobility Insights Casablanca–Settat.

Implémente sans mélanger les fréquences mensuelles et annuelles :
  - Préparation de séries régulières avec respect strict stock vs flux
  - Variations MoM, YoY, CAGR, moyennes mobiles (3, 6, 12 mois), écart-type et CV mobiles
  - Indices Base 100, pente de tendance OLS, accélération, volatilité, pics et creux
  - Corrélation mobile entre deux séries alignées
  - Décompositions Additive, Multiplicative (si strictement positive) et STL (si n >= 24)
  - Fonctions d'autocorrélation ACF et PACF
  - Tests de stationnarité ADF (Dickey–Fuller augmenté) et KPSS + différenciation
  - Détection de ruptures structurelles croisées avec les événements vérifiés.
"""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np
import pandas as pd
from statsmodels.tsa.stattools import acf, adfuller, kpss, pacf

try:
    from statsmodels.tsa.seasonal import STL as _SM_STL
    from statsmodels.tsa.seasonal import seasonal_decompose as _sm_seasonal_decompose
except ImportError:
    _SM_STL = None
    _sm_seasonal_decompose = None

from src.indicator_registry import get_indicator_spec
from src.statistical_reliability import compute_reliability_profile
from src.statistical_validation import detect_reconstructed_seasonality


def prepare_regular_time_series(
    clean_df: pd.DataFrame,
    indicator_key: str,
    frequency: str = "MS",
) -> dict[str, Any]:
    """
    Agrège proprement une extraction nettoyée en série temporelle régulière mensuelle ('MS')
    ou annuelle ('YS'), en respectant la classification stock vs flux.
    """
    spec = get_indicator_spec(indicator_key)
    if clean_df.empty or "_date" not in clean_df.columns or "_value" not in clean_df.columns:
        return {
            "series_df": pd.DataFrame(columns=["date", "value", "event"]),
            "frequency": frequency,
            "n_observed": 0,
            "n_expected": 0,
            "missing_periods": 0,
            "completeness_pct": 0.0,
            "reliability": compute_reliability_profile(clean_df),
            "seasonality_audit": detect_reconstructed_seasonality(clean_df),
            "warnings": ["Aucune observation disponible pour construire la série temporelle."],
        }

    work = clean_df.dropna(subset=["_date", "_value"]).sort_values("_date").copy()
    if work.empty:
        return {
            "series_df": pd.DataFrame(columns=["date", "value", "event"]),
            "frequency": frequency,
            "n_observed": 0,
            "n_expected": 0,
            "missing_periods": 0,
            "completeness_pct": 0.0,
            "reliability": compute_reliability_profile(clean_df),
            "seasonality_audit": detect_reconstructed_seasonality(clean_df),
            "warnings": ["Dates ou valeurs manquantes après nettoyage."],
        }

    # Règle d'agrégation stricte : ne jamais sommer un stock ni un taux
    agg_fn = "sum" if spec.valid_aggregation == "sum" else ("last" if spec.valid_aggregation == "last" else "mean")

    if frequency == "YS":
        work["_period"] = pd.to_datetime(work["_date"].dt.year.astype(str) + "-01-01")
    else:
        work["_period"] = work["_date"].dt.to_period("M").dt.to_timestamp()

    has_event = "Evenement_Reel_Verifie" in work.columns
    if has_event:
        def _join_events(s: pd.Series) -> str:
            vals = [str(v).strip() for v in s.dropna().unique() if str(v).strip() and str(v).strip().lower() != "nan"]
            return " ; ".join(vals[:2])

        grouped = work.groupby("_period", as_index=False).agg(
            value=("_value", agg_fn),
            n_records=("_value", "count"),
            event=("Evenement_Reel_Verifie", _join_events),
        )
    else:
        grouped = work.groupby("_period", as_index=False).agg(
            value=("_value", agg_fn),
            n_records=("_value", "count"),
        )
        grouped["event"] = ""

    grouped = grouped.rename(columns={"_period": "date"}).sort_values("date").reset_index(drop=True)

    # Grille régulière complète pour mesurer les trous sans jamais imputer silencieusement
    full_idx = pd.date_range(grouped["date"].min(), grouped["date"].max(), freq="YS" if frequency == "YS" else "MS")
    reg = pd.DataFrame({"date": full_idx}).merge(grouped, on="date", how="left")
    reg["event"] = reg["event"].fillna("")

    n_obs = int(reg["value"].notna().sum())
    n_exp = int(len(reg))
    missing = n_exp - n_obs
    comp_pct = round((n_obs / n_exp) * 100.0, 1) if n_exp > 0 else 0.0

    ts_warnings: list[str] = []
    if missing > 0:
        ts_warnings.append(
            f"{missing} période(s) manquante(s) détectée(s) sur la plage {reg['date'].min().strftime('%Y-%m')} → {reg['date'].max().strftime('%Y-%m')} (complétude {comp_pct} %)."
        )
    seas_audit = detect_reconstructed_seasonality(work)
    if frequency == "MS" and seas_audit["has_reconstructed_seasonality"]:
        ts_warnings.append(
            f"Attention : {seas_audit['reconstructed_pct']} % des points mensuels proviennent d'une désagrégation ou estimation "
            "(ne pas interpréter la saisonnalité reconstruite comme un comportement mensuel directement mesuré)."
        )

    return {
        "series_df": reg,
        "frequency": frequency,
        "agg_rule": agg_fn,
        "n_observed": n_obs,
        "n_expected": n_exp,
        "missing_periods": missing,
        "completeness_pct": comp_pct,
        "reliability": compute_reliability_profile(work),
        "seasonality_audit": seas_audit,
        "warnings": ts_warnings,
    }


def compute_time_series_metrics(
    series_df: pd.DataFrame,
    frequency: str = "MS",
) -> dict[str, Any]:
    """
    Calcule les dynamiques temporelles complètes :
    MoM, YoY, CAGR, moyennes/écarts-types/CV mobiles, Base 100, pente, accélération, volatilité, pics/creux.
    """
    if series_df.empty or "value" not in series_df.columns:
        return {"enriched_df": pd.DataFrame(), "kpis": {}}

    df = series_df.sort_values("date").copy()
    v = pd.to_numeric(df["value"], errors="coerce")
    df["value"] = v

    yoy_lag = 12 if frequency == "MS" else 1
    df["mom_pct"] = v.pct_change(1, fill_method=None) * 100.0 if frequency == "MS" else np.nan
    df["yoy_pct"] = v.pct_change(yoy_lag, fill_method=None) * 100.0
    df["diff_1"] = v.diff(1)
    df["diff_seasonal"] = v.diff(yoy_lag)

    df["ma_3"] = v.rolling(3, min_periods=2).mean()
    df["ma_6"] = v.rolling(6, min_periods=3).mean() if frequency == "MS" else np.nan
    df["ma_12"] = v.rolling(12, min_periods=6).mean() if frequency == "MS" else np.nan
    df["rolling_std_6"] = v.rolling(6, min_periods=3).std(ddof=1) if frequency == "MS" else np.nan
    df["rolling_std_12"] = v.rolling(12, min_periods=6).std(ddof=1) if frequency == "MS" else np.nan
    df["rolling_cv_12"] = np.where(
        df["ma_12"].notna() & (df["ma_12"] > 0),
        (df["rolling_std_12"] / df["ma_12"]) * 100.0,
        np.nan,
    )

    valid = df.dropna(subset=["value"])
    base_val = None
    pos_valid = valid[valid["value"] > 0]
    if not pos_valid.empty:
        base_val = float(pos_valid["value"].iloc[0])
        df["base_100"] = (v / base_val) * 100.0
    else:
        df["base_100"] = np.nan

    kpis: dict[str, Any] = {
        "n_valid": int(len(valid)),
        "start_date": valid["date"].min().strftime("%Y-%m") if not valid.empty else None,
        "end_date": valid["date"].max().strftime("%Y-%m") if not valid.empty else None,
        "first_value": float(valid["value"].iloc[0]) if not valid.empty else None,
        "last_value": float(valid["value"].iloc[-1]) if not valid.empty else None,
        "total_change_pct": None,
        "cagr_pct": None,
        "trend_slope_per_year": None,
        "trend_r2": None,
        "growth_acceleration": None,
        "historical_volatility_pct": None,
        "peak_date": None,
        "peak_value": None,
        "trough_date": None,
        "trough_value": None,
        "mean_yoy_pct": float(df["yoy_pct"].dropna().mean()) if df["yoy_pct"].notna().any() else None,
        "mean_mom_pct": float(df["mom_pct"].dropna().mean()) if df["mom_pct"].notna().any() else None,
    }

    if len(valid) >= 2:
        v0, v1 = float(valid["value"].iloc[0]), float(valid["value"].iloc[-1])
        d0, d1 = valid["date"].iloc[0], valid["date"].iloc[-1]
        years_span = (d1 - d0).days / 365.25
        if v0 != 0:
            kpis["total_change_pct"] = float(((v1 - v0) / abs(v0)) * 100.0)
        if years_span >= 0.75 and v0 > 0 and v1 > 0:
            kpis["cagr_pct"] = float(((v1 / v0) ** (1.0 / years_span) - 1.0) * 100.0)

        # Pente de tendance linéaire (unités / an) et accélération (2e moitié vs 1re moitié)
        t_years = (valid["date"] - d0).dt.days.to_numpy(dtype=float) / 365.25
        y_arr = valid["value"].to_numpy(dtype=float)
        if not np.isclose(np.std(t_years), 0.0) and not np.isclose(np.std(y_arr), 0.0):
            slope, intercept = np.polyfit(t_years, y_arr, 1)
            y_hat = intercept + slope * t_years
            ss_res = float(np.sum((y_arr - y_hat) ** 2))
            ss_tot = float(np.sum((y_arr - np.mean(y_arr)) ** 2))
            kpis["trend_slope_per_year"] = float(slope)
            kpis["trend_r2"] = float(1.0 - ss_res / ss_tot) if ss_tot > 0 else 0.0

            if len(valid) >= 6:
                mid = len(valid) // 2
                s1, _ = np.polyfit(t_years[:mid], y_arr[:mid], 1)
                s2, _ = np.polyfit(t_years[mid:], y_arr[mid:], 1)
                kpis["growth_acceleration"] = float(s2 - s1)

        # Volatilité historique (écart-type des variations YoY ou MoM)
        ret = df["yoy_pct"].dropna() if df["yoy_pct"].notna().sum() >= 3 else df["mom_pct"].dropna()
        if len(ret) >= 2:
            kpis["historical_volatility_pct"] = float(ret.std(ddof=1))

        idx_max = valid["value"].idxmax()
        idx_min = valid["value"].idxmin()
        kpis["peak_date"] = df.loc[idx_max, "date"].strftime("%Y-%m")
        kpis["peak_value"] = float(df.loc[idx_max, "value"])
        kpis["trough_date"] = df.loc[idx_min, "date"].strftime("%Y-%m")
        kpis["trough_value"] = float(df.loc[idx_min, "value"])

    return {"enriched_df": df, "kpis": kpis}


def compute_rolling_correlation(
    df_a: pd.DataFrame,
    df_b: pd.DataFrame,
    window: int = 12,
    use_diff: bool = False,
) -> pd.DataFrame:
    """Calcule la corrélation mobile sur fenêtre glissante entre deux séries alignées par date."""
    if df_a.empty or df_b.empty:
        return pd.DataFrame(columns=["date", "rolling_corr"])
    merged = (
        df_a[["date", "value"]]
        .rename(columns={"value": "a"})
        .merge(df_b[["date", "value"]].rename(columns={"value": "b"}), on="date", how="inner")
        .dropna()
        .sort_values("date")
    )
    if use_diff:
        merged[["a", "b"]] = merged[["a", "b"]].diff()
        merged = merged.dropna()
    if len(merged) < max(4, window):
        return pd.DataFrame(columns=["date", "rolling_corr"])
    merged["rolling_corr"] = merged["a"].rolling(window, min_periods=max(4, window // 2)).corr(merged["b"])
    return merged[["date", "rolling_corr"]].dropna().reset_index(drop=True)


def _loess_1d(y: np.ndarray, weights: np.ndarray, span: int) -> np.ndarray:
    """Lissage local linéaire (LOESS 1D à noyau tricubique) pondéré en NumPy pur."""
    n = len(y)
    q = max(3, min(n, int(span)))
    x = np.arange(n, dtype=float)
    out = np.empty(n, dtype=float)
    for i in range(n):
        dists = np.abs(x - x[i])
        idx = np.argpartition(dists, q - 1)[:q]
        max_d = float(np.max(dists[idx]))
        if max_d <= 1e-12:
            out[i] = float(y[i])
            continue
        u = dists[idx] / (max_d * 1.0001)
        w = ((1.0 - u ** 3) ** 3) * weights[idx]
        if float(np.sum(w)) <= 1e-12:
            out[i] = float(np.mean(y[idx]))
            continue
        xi = x[idx] - x[i]
        yi = y[idx]
        sw = float(np.sum(w))
        sx = float(np.sum(w * xi))
        sxx = float(np.sum(w * xi * xi))
        sy = float(np.sum(w * yi))
        sxy = float(np.sum(w * xi * yi))
        det = sw * sxx - sx * sx
        if abs(det) <= 1e-12:
            out[i] = sy / sw
        else:
            out[i] = (sxx * sy - sx * sxy) / det
    return out


def _pure_classical_decompose(y: np.ndarray, period: int = 12, model: str = "additive") -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Décomposition classique (moyenne mobile centrée 2xP + extrapolation linéaire des extrémités)."""
    n = len(y)
    s = pd.Series(y, dtype=float)
    if period % 2 == 0:
        trend_s = s.rolling(period, center=True).mean().rolling(2, center=True).mean().shift(-1)
    else:
        trend_s = s.rolling(period, center=True).mean()
    # Extrapolation propre des bords (équivalent extrapolate_trend="freq")
    valid_idx = np.where(trend_s.notna().to_numpy())[0]
    trend = trend_s.to_numpy(dtype=float)
    if len(valid_idx) >= 2:
        k_edge = min(period, len(valid_idx))
        # Bord gauche
        sl_l, ic_l = np.polyfit(valid_idx[:k_edge], trend[valid_idx[:k_edge]], 1)
        for i in range(0, valid_idx[0]):
            trend[i] = ic_l + sl_l * i
        # Bord droit
        sl_r, ic_r = np.polyfit(valid_idx[-k_edge:], trend[valid_idx[-k_edge:]], 1)
        for i in range(valid_idx[-1] + 1, n):
            trend[i] = ic_r + sl_r * i
    else:
        trend = np.full(n, float(np.mean(y)))

    if model == "multiplicative":
        detrended = y / np.where(np.abs(trend) > 1e-12, trend, 1.0)
        seas_avg = np.array([float(np.nanmean(detrended[i::period])) for i in range(period)])
        seas_avg = seas_avg / max(1e-12, float(np.mean(seas_avg)))
        seasonal = np.array([seas_avg[i % period] for i in range(n)])
        resid = y / np.where(np.abs(trend * seasonal) > 1e-12, trend * seasonal, 1.0)
    else:
        detrended = y - trend
        seas_avg = np.array([float(np.nanmean(detrended[i::period])) for i in range(period)])
        seas_avg = seas_avg - float(np.mean(seas_avg))
        seasonal = np.array([seas_avg[i % period] for i in range(n)])
        resid = y - trend - seasonal
    return trend, seasonal, resid


def _moving_avg_centered(arr: np.ndarray, w: int) -> np.ndarray:
    """Moyenne mobile centrée avec réflexion aux bords (pour le filtre passe-bas STL de Cleveland)."""
    if w <= 1:
        return arr.copy()
    s = pd.Series(arr, dtype=float)
    ma = s.rolling(w, center=True, min_periods=1).mean()
    return ma.to_numpy(dtype=float)


def _pure_stl_decompose(y: np.ndarray, period: int = 12, outer_iters: int = 3, inner_iters: int = 2) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Décomposition STL robuste (Cleveland et al. 1990) avec filtre passe-bas exact MA(p)->MA(p)->MA(3)."""
    n = len(y)
    trend = np.zeros(n, dtype=float)
    seasonal = np.zeros(n, dtype=float)
    r_weights = np.ones(n, dtype=float)
    trend_span = int(np.ceil(1.5 * period / (1.0 - 1.5 / max(7, period)))) | 1
    trend_span = max(period + 1, min(n, trend_span))

    for _ in range(outer_iters):
        for _ in range(inner_iters):
            detrended = y - trend
            raw_seas = np.zeros(n, dtype=float)
            for m in range(period):
                sub_idx = np.arange(m, n, period)
                sub_y = detrended[sub_idx]
                sub_w = r_weights[sub_idx]
                if len(sub_idx) >= 4:
                    raw_seas[sub_idx] = _loess_1d(sub_y, sub_w, span=max(3, min(len(sub_idx), 7)))
                else:
                    raw_seas[sub_idx] = float(np.average(sub_y, weights=sub_w)) if np.sum(sub_w) > 0 else float(np.mean(sub_y))
            # Filtre passe-bas canonique de Cleveland : MA(p) -> MA(p) -> MA(3) (préserve 100% du signal périodique)
            lp = _moving_avg_centered(_moving_avg_centered(_moving_avg_centered(raw_seas, period), period), 3)
            seasonal = raw_seas - lp
            deseasonalized = y - seasonal
            trend = _loess_1d(deseasonalized, r_weights, span=trend_span)

        resid = y - trend - seasonal
        h = 6.0 * float(np.median(np.abs(resid)))
        if h > 1e-12:
            u = np.clip(np.abs(resid) / h, 0.0, 1.0)
            r_weights = (1.0 - u ** 2) ** 2
        else:
            r_weights = np.ones(n, dtype=float)

    resid = y - trend - seasonal
    return trend, seasonal, resid


def compute_decomposition(
    series_df: pd.DataFrame,
    method: str = "stl",
    period: int = 12,
    is_reconstructed: bool = False,
) -> dict[str, Any]:
    """
    Exécute une décomposition saisonnière (STL, additive ou multiplicative).
    Refuse proprement la décomposition si n < 2 * period ou si les lacunes sont trop importantes.
    """
    res: dict[str, Any] = {
        "success": False,
        "method": method,
        "period": period,
        "components_df": pd.DataFrame(),
        "seasonal_strength": None,
        "trend_strength": None,
        "message": "",
        "warnings": [],
    }
    if series_df.empty or "value" not in series_df.columns:
        res["message"] = "Série vide : décomposition impossible."
        return res

    df = series_df.sort_values("date").copy()
    s = pd.Series(df["value"].to_numpy(dtype=float), index=pd.DatetimeIndex(df["date"]))
    n_valid = int(s.notna().sum())

    if n_valid < 2 * period:
        res["message"] = (
            f"Données insuffisantes pour une décomposition saisonnière de période {period} "
            f"({n_valid} observations valides < {2 * period} requises)."
        )
        return res

    if np.isclose(s.dropna().std(), 0.0):
        res["message"] = "Série constante (variance nulle) : décomposition sans objet."
        return res

    # Vérifier la longueur maximale d'un trou consécutif
    is_na = s.isna()
    max_gap = int((is_na.groupby((~is_na).cumsum()).cumsum()).max()) if is_na.any() else 0
    if max_gap > 3:
        res["message"] = (
            f"Lacune temporelle trop longue ({max_gap} périodes consécutives manquantes > 3) : "
            "la décomposition saisonnière serait artificiellement biaisée."
        )
        return res

    s_work = s.copy()
    if is_na.any():
        s_work = s_work.interpolate(method="time", limit=3).dropna()
        res["warnings"].append(
            f"{int(is_na.sum())} trou(s) ponctuel(s) (≤ 3 mois) interpolé(s) temporairement pour la décomposition uniquement."
        )

    if len(s_work) < 2 * period:
        res["message"] = f"Série continue insuffisante ({len(s_work)} < {2 * period})."
        return res

    m = method.lower()
    if m == "multiplicative" and (s_work <= 0).any():
        res["message"] = "La décomposition multiplicative requiert des valeurs strictement positives (> 0)."
        return res

    try:
        if m == "stl":
            if _SM_STL is not None:
                stl_fit = _SM_STL(s_work, period=period, robust=True).fit()
                trend = np.asarray(stl_fit.trend, dtype=float)
                seasonal = np.asarray(stl_fit.seasonal, dtype=float)
                resid = np.asarray(stl_fit.resid, dtype=float)
            else:
                trend, seasonal, resid = _pure_stl_decompose(s_work.to_numpy(dtype=float), period=period)
        elif m in ("additive", "multiplicative"):
            if _sm_seasonal_decompose is not None:
                dec = _sm_seasonal_decompose(s_work, model=m, period=period, extrapolate_trend="freq")
                trend = np.asarray(dec.trend, dtype=float)
                seasonal = np.asarray(dec.seasonal, dtype=float)
                resid = np.asarray(dec.resid, dtype=float)
            else:
                trend, seasonal, resid = _pure_classical_decompose(s_work.to_numpy(dtype=float), period=period, model=m)
        else:
            res["message"] = f"Méthode de décomposition non reconnue : {method}"
            return res
    except Exception as exc:
        res["message"] = f"Échec de la décomposition ({exc})."
        return res

    comp = pd.DataFrame(
        {
            "date": s_work.index,
            "observed": s_work.to_numpy(dtype=float),
            "trend": np.asarray(trend, dtype=float),
            "seasonal": np.asarray(seasonal, dtype=float),
            "resid": np.asarray(resid, dtype=float),
        }
    )

    # Forces de tendance et de saisonnalité (Wang, Smith & Hyndman 2006) sur échelle additive
    if m != "multiplicative":
        var_r = float(np.nanvar(comp["resid"]))
        var_sr = float(np.nanvar(comp["seasonal"] + comp["resid"]))
        var_tr = float(np.nanvar(comp["trend"] + comp["resid"]))
        res["seasonal_strength"] = round(max(0.0, 1.0 - var_r / var_sr), 3) if var_sr > 0 else 0.0
        res["trend_strength"] = round(max(0.0, 1.0 - var_r / var_tr), 3) if var_tr > 0 else 0.0

    if is_reconstructed:
        res["warnings"].append(
            "La composante saisonnière reflète en tout ou partie une désagrégation statistique reconstruite, "
            "et non exclusivement une saisonnalité mesurée de façon indépendante."
        )

    res.update(
        {
            "success": True,
            "components_df": comp,
            "message": f"Décomposition {method.upper()} calculée sur {len(comp)} observations.",
        }
    )
    return res


def compute_acf_pacf(series: pd.Series, max_lags: int = 24) -> dict[str, Any]:
    """Calcule les fonctions d'autocorrélation (ACF) et d'autocorrélation partielle (PACF)."""
    clean = pd.to_numeric(series, errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
    n = int(len(clean))
    if n < 10 or np.isclose(clean.std(), 0.0):
        return {
            "success": False,
            "table": pd.DataFrame(columns=["lag", "acf", "pacf", "ci_bound"]),
            "message": f"Effectif insuffisant (n = {n} < 10) ou série constante pour ACF/PACF.",
        }

    nlags = min(max_lags, max(2, n // 2 - 2))
    acf_vals = acf(clean.to_numpy(dtype=float), nlags=nlags, fft=False)
    try:
        pacf_vals = pacf(clean.to_numpy(dtype=float), nlags=nlags, method="ywm")
    except Exception:
        pacf_vals = np.full(nlags + 1, np.nan)

    bound = float(1.96 / np.sqrt(n))
    tbl = pd.DataFrame(
        {
            "lag": np.arange(0, nlags + 1),
            "acf": acf_vals,
            "pacf": pacf_vals,
            "ci_bound": bound,
        }
    )
    return {
        "success": True,
        "n": n,
        "nlags": nlags,
        "ci_bound": bound,
        "table": tbl,
        "message": f"ACF/PACF calculées sur {n} observations (lags 0 à {nlags}).",
    }


def compute_stationarity_tests(series: pd.Series, alpha: float = 0.05) -> dict[str, Any]:
    """
    Exécute les tests ADF (H0: racine unitaire / non stationnaire) et KPSS (H0: stationnaire)
    en niveau et en différence première.
    """
    clean = pd.to_numeric(series, errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
    n = int(len(clean))
    if n < 12 or np.isclose(clean.std(), 0.0):
        return {
            "success": False,
            "message": f"Échantillon insuffisant (n = {n} < 12) ou série constante pour les tests ADF/KPSS.",
        }

    def _run_pair(arr: np.ndarray) -> dict[str, Any]:
        out: dict[str, Any] = {
            "n": int(len(arr)),
            "adf_stat": None,
            "adf_p": None,
            "kpss_stat": None,
            "kpss_p": None,
            "conclusion_fr": "Non testable",
        }
        if len(arr) < 10 or np.isclose(np.std(arr), 0.0):
            return out
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            try:
                adf_res = adfuller(arr, autolag="AIC")
                out["adf_stat"] = float(adf_res[0])
                out["adf_p"] = float(adf_res[1])
            except Exception:
                pass
            try:
                kpss_res = kpss(arr, regression="c", nlags="auto")
                out["kpss_stat"] = float(kpss_res[0])
                out["kpss_p"] = float(kpss_res[1])
            except Exception:
                pass

        ap, kp = out["adf_p"], out["kpss_p"]
        if ap is not None and kp is not None:
            if ap < alpha and kp >= alpha:
                out["conclusion_fr"] = "Série stationnaire (ADF rejette H0, KPSS ne rejette pas H0)."
            elif ap >= alpha and kp < alpha:
                out["conclusion_fr"] = "Série non stationnaire (racine unitaire probable : différenciation recommandée)."
            elif ap < alpha and kp < alpha:
                out["conclusion_fr"] = "Stationnarité autour d'une tendance ou rupture structurelle (ADF et KPSS rejettent tous deux H0)."
            else:
                out["conclusion_fr"] = "Résultat indéterminé (puissance limitée de l'échantillon)."
        return out

    level_res = _run_pair(clean.to_numpy(dtype=float))
    diff_clean = clean.diff().dropna()
    diff_res = _run_pair(diff_clean.to_numpy(dtype=float))

    return {
        "success": True,
        "alpha": alpha,
        "level": level_res,
        "first_diff": diff_res,
    }


def detect_structural_breaks(
    series_df: pd.DataFrame,
    z_threshold: float = 2.5,
    window: int = 6,
) -> pd.DataFrame:
    """
    Détecte les ruptures de niveau / chocs brutaux via Z-score robuste sur les variations
    et les croise avec la colonne `event` (`Evenement_Reel_Verifie`).
    """
    if series_df.empty or "value" not in series_df.columns:
        return pd.DataFrame()

    df = series_df.sort_values("date").dropna(subset=["value"]).copy()
    if len(df) < max(8, window + 2):
        return pd.DataFrame()

    df["diff_1"] = df["value"].diff(1)
    df["pct_change"] = df["value"].pct_change(1, fill_method=None) * 100.0

    # Z-score modifié sur les variations premières (robuste aux valeurs extrêmes)
    d = df["diff_1"].dropna()
    med = float(np.median(d))
    mad = float(np.median(np.abs(d - med)))
    scale = 1.4826 * mad if mad > 1e-12 else float(d.std(ddof=1))
    if scale <= 1e-12:
        return pd.DataFrame()

    df["z_change"] = (df["diff_1"] - med) / scale
    # Écart par rapport à la moyenne mobile précédente
    prev_ma = df["value"].shift(1).rolling(window, min_periods=max(3, window // 2)).mean()
    df["shift_vs_prev_ma_pct"] = np.where(prev_ma > 0, (df["value"] - prev_ma) / prev_ma * 100.0, np.nan)

    breaks = df[df["z_change"].abs() >= z_threshold].copy()
    if breaks.empty:
        return pd.DataFrame()

    breaks["Type de rupture"] = np.where(breaks["z_change"] > 0, "Hausse brutale", "Chute brutale")
    out = pd.DataFrame(
        {
            "Date": breaks["date"].dt.strftime("%Y-%m"),
            "Valeur": breaks["value"].round(2),
            "Variation (%)": breaks["pct_change"].round(1),
            "Écart vs MM préc. (%)": breaks["shift_vs_prev_ma_pct"].round(1),
            "Score Z (variation)": breaks["z_change"].round(2),
            "Type de rupture": breaks["Type de rupture"],
            "Événement vérifié": breaks["event"].replace("", "—"),
        }
    )
    return out.sort_values("Date").reset_index(drop=True)
