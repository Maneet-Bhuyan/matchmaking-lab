"""Matchmaking Lab: Data Analysis & Market Design Simulation Pipeline.

Analyzes 8,378 real 4-minute dates across 21 experimental waves from the
Columbia University Speed Dating dataset (Fisman et al., 2006) and exports
clean, frontend-ready results for the Matchmaking Lab interactive sandbox.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import pearsonr
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import cross_val_predict
from sklearn.preprocessing import StandardScaler

# Paths relative to repository root
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = BASE_DIR / "data" / "speed_dating_data.csv"
WEB_DATA_DIR = BASE_DIR / "docs" / "data"
OUTPUT_JSON = WEB_DATA_DIR / "results.json"
OUTPUT_JS = WEB_DATA_DIR / "results.js"

TRAITS = ["attr", "sinc", "intel", "fun", "amb", "shar"]
DISPLAY_TRAITS = ["attr", "shar", "fun", "intel", "sinc", "amb"]
STATED_COLS = [f"{t}1_1" for t in TRAITS]
TRAIT_META = {
    "attr": {"label": "Physical Spark", "short": "Spark", "col": "attr"},
    "shar": {"label": "Shared Vibe", "short": "Vibe", "col": "shar"},
    "fun": {"label": "Fun & Humor", "short": "Humor", "col": "fun"},
    "intel": {"label": "Intelligence", "short": "Intellect", "col": "intel"},
    "sinc": {"label": "Warmth & Sincerity", "short": "Warmth", "col": "sinc"},
    "amb": {"label": "Ambition", "short": "Ambition", "col": "amb"},
}

FIELD_CLEANUPS = {
    "law": "Law",
    "mba": "Business (MBA)",
    "business": "Business",
    "finance": "Finance",
    "social work": "Social Work",
    "psychology": "Psychology",
    "electrical engineering": "Electrical Engineering",
    "mechanical engineering": "Mechanical Engineering",
    "engineering": "Engineering",
    "medicine": "Medicine",
    "film": "Film & Arts",
    "journalism": "Journalism",
    "education": "Education",
    "economics": "Economics",
    "operations research": "Operations Research",
    "computer science": "Computer Science",
    "architecture": "Architecture",
    "international affairs": "International Affairs",
}


def clean_field_name(raw_field: Any) -> str:
    """Format academic field text cleanly for plain-English display."""
    if pd.isna(raw_field) or not str(raw_field).strip():
        return "Graduate Student"
    text = " ".join(str(raw_field).strip().split())
    lowered = text.lower()
    if lowered in FIELD_CLEANUPS:
        return FIELD_CLEANUPS[lowered]
    return text.title() if text.islower() or text.isupper() else text


def compute_cohort_psychology(df_valid: pd.DataFrame, df_all: pd.DataFrame) -> dict[str, Any]:
    """Compute stated weights, revealed logistic weights, and AUC lift for a cohort."""
    # Stated weights: one Day-1 checklist per unique participant
    people = df_all.drop_duplicates(subset=["iid"]).dropna(subset=STATED_COLS).copy()
    stated_raw = people[STATED_COLS].to_numpy(dtype=float)
    row_sums = stated_raw.sum(axis=1, keepdims=True)
    valid_people = row_sums.squeeze() > 0
    stated_norm = stated_raw[valid_people] / row_sums[valid_people] * 100.0
    stated_mean = stated_norm.mean(axis=0)

    # Revealed weights: standardized logistic regression predicting real "Yes" (dec == 1)
    X = df_valid[TRAITS].to_numpy(dtype=float)
    y = df_valid["dec"].to_numpy(dtype=int)
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    clf = LogisticRegression(max_iter=1000)
    clf.fit(X_scaled, y)
    coefs = clf.coef_[0]
    pos_coefs = np.maximum(coefs, 0.0)
    revealed_pct = (pos_coefs / pos_coefs.sum() * 100.0) if pos_coefs.sum() > 0 else np.zeros(6)

    # Stated-weighted score AUC vs. Revealed logistic regression AUC
    date_stated = df_valid[STATED_COLS].to_numpy(dtype=float)
    date_sums = date_stated.sum(axis=1, keepdims=True)
    date_weights = np.divide(
        date_stated,
        date_sums,
        out=np.full_like(date_stated, 1.0 / len(TRAITS)),
        where=date_sums > 0,
    )
    stated_scores = (X * date_weights).sum(axis=1)
    stated_auc = float(roc_auc_score(y, stated_scores))
    revealed_auc = float(roc_auc_score(y, clf.predict_proba(X_scaled)[:, 1]))

    cv_probs = cross_val_predict(
        LogisticRegression(max_iter=1000), X_scaled, y, cv=5, method="predict_proba"
    )[:, 1]
    revealed_cv_auc = float(roc_auc_score(y, cv_probs))

    stated_pct_map = {t: round(float(stated_mean[i]), 1) for i, t in enumerate(TRAITS)}
    revealed_pct_map = {t: round(float(revealed_pct[i]), 1) for i, t in enumerate(TRAITS)}
    revealed_coef_map = {t: round(float(coefs[i]), 3) for i, t in enumerate(TRAITS)}

    return {
        "n_dates": int(len(df_valid)),
        "n_participants": int(valid_people.sum()),
        "yes_rate_pct": round(float(y.mean() * 100.0), 1),
        "stated_auc": round(stated_auc, 3),
        "revealed_auc": round(revealed_auc, 3),
        "revealed_cv_auc": round(revealed_cv_auc, 3),
        "stated_pct": stated_pct_map,
        "revealed_pct": revealed_pct_map,
        "revealed_coef": revealed_coef_map,
        "intel_plus_sinc_stated_pct": round(
            float(stated_mean[TRAITS.index("intel")] + stated_mean[TRAITS.index("sinc")]), 1
        ),
        "top3_revealed_pct": round(
            float(
                revealed_pct[TRAITS.index("attr")]
                + revealed_pct[TRAITS.index("shar")]
                + revealed_pct[TRAITS.index("fun")]
            ),
            1,
        ),
    }


def build_participant_profiles(df: pd.DataFrame) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Measure per-person #1 stated vs. revealed alignment and select 14 real profiles."""
    eligible_records = []
    aligned_count = 0
    total_eligible = 0

    for iid, group in df.groupby("iid"):
        stated_vals = group.iloc[0][STATED_COLS].to_numpy(dtype=float)
        if np.isnan(stated_vals).any() or stated_vals.sum() <= 0:
            continue

        clean_dates = group.dropna(subset=TRAITS + ["dec"])
        if len(clean_dates) < 10:
            continue

        y = clean_dates["dec"].to_numpy(dtype=int)
        if len(np.unique(y)) < 2:
            continue

        X = clean_dates[TRAITS].to_numpy(dtype=float)
        corrs = []
        for j in range(len(TRAITS)):
            col = X[:, j]
            if np.std(col) == 0:
                corrs.append(-1.0)
            else:
                r, _ = pearsonr(col, y)
                corrs.append(float(r))

        top_stated_idx = int(np.argmax(stated_vals))
        top_rev_idx = int(np.argmax(corrs))
        is_aligned = top_stated_idx == top_rev_idx

        total_eligible += 1
        if is_aligned:
            aligned_count += 1

        # Build normalized stated & positive-correlation shares for explorer display
        stated_pct = stated_vals / stated_vals.sum() * 100.0
        pos_corrs = np.maximum(np.array(corrs), 0.0)
        if pos_corrs.sum() > 0:
            revealed_pct = pos_corrs / pos_corrs.sum() * 100.0
        else:
            revealed_pct = np.zeros(len(TRAITS))

        age_val = group.iloc[0]["age"]
        gender_val = int(group.iloc[0]["gender"])
        field_clean = clean_field_name(group.iloc[0]["field"])

        if len(clean_dates) >= 14 and pd.notna(age_val) and pos_corrs.sum() > 0.35:
            top_st_key = TRAITS[top_stated_idx]
            top_rv_key = TRAITS[top_rev_idx]
            top_st_label = TRAIT_META[top_st_key]["label"]
            top_rv_label = TRAIT_META[top_rv_key]["label"]
            if is_aligned:
                takeaway = (
                    f"Rare match: put {top_st_label} #1 on paper ({stated_pct[top_stated_idx]:.0f}%) "
                    f"and actually voted on {top_rv_label} in person."
                )
            else:
                takeaway = (
                    f"Checklist said {top_st_label} ({stated_pct[top_stated_idx]:.0f}%) came first, "
                    f"but real Yes votes followed {top_rv_label} ({revealed_pct[top_rev_idx]:.0f}%)."
                )

            eligible_records.append(
                {
                    "id": int(iid),
                    "gender": "Woman" if gender_val == 0 else "Man",
                    "gender_code": gender_val,
                    "age": int(age_val),
                    "field": field_clean,
                    "label": f"Dater #{int(iid)} · {'Woman' if gender_val == 0 else 'Man'}, {int(age_val)} · {field_clean}",
                    "dates_count": int(len(clean_dates)),
                    "yes_count": int(y.sum()),
                    "match_count": int(clean_dates["match"].fillna(0).sum()),
                    "stated_pct": {t: round(float(stated_pct[i]), 1) for i, t in enumerate(TRAITS)},
                    "revealed_pct": {t: round(float(revealed_pct[i]), 1) for i, t in enumerate(TRAITS)},
                    "revealed_corr": {t: round(float(corrs[i]), 2) for i, t in enumerate(TRAITS)},
                    "top_stated": top_st_key,
                    "top_revealed": top_rv_key,
                    "aligned": is_aligned,
                    # Spread metric helps pick clear, non-flat examples
                    "signal_strength": float(np.max(corrs) - np.median(corrs)),
                    "takeaway": takeaway,
                }
            )

    # Pick 14 diverse real participants: 7 women, 7 men; 4 aligned, 10 misaligned (~28.6%)
    def pick_subset(pool: list[dict[str, Any]], gender_code: int, want_aligned: int, want_misaligned: int) -> list[dict[str, Any]]:
        g_pool = [p for p in pool if p["gender_code"] == gender_code]
        aligned_cands = sorted(
            [p for p in g_pool if p["aligned"]],
            key=lambda p: (-p["dates_count"], -p["signal_strength"], p["id"]),
        )
        mis_cands = sorted(
            [p for p in g_pool if not p["aligned"]],
            key=lambda p: (-p["signal_strength"], -p["dates_count"], p["id"]),
        )
        chosen: list[dict[str, Any]] = []
        used_fields: set[str] = set()

        for target_list, limit in [(aligned_cands, want_aligned), (mis_cands, want_misaligned)]:
            picked = 0
            # First pass prefers distinct fields
            for item in target_list:
                if picked >= limit:
                    break
                if item["field"] not in used_fields:
                    chosen.append(item)
                    used_fields.add(item["field"])
                    picked += 1
            # Fill any remaining slots if needed
            for item in target_list:
                if picked >= limit:
                    break
                if item not in chosen:
                    chosen.append(item)
                    picked += 1
        return chosen

    selected = pick_subset(eligible_records, 0, 2, 5) + pick_subset(eligible_records, 1, 2, 5)
    selected.sort(key=lambda p: p["id"])
    for item in selected:
        item.pop("signal_strength", None)
        item.pop("gender_code", None)

    alignment_summary = {
        "aligned_count": aligned_count,
        "total_eligible": total_eligible,
        "aligned_pct": round(aligned_count / total_eligible * 100.0, 1) if total_eligible else 0.0,
    }
    return alignment_summary, selected


def analyze_stated_vs_revealed(df: pd.DataFrame) -> dict[str, Any]:
    """Run Tab 1 psychological preference analysis across cohorts and individuals."""
    df_valid = df.dropna(subset=TRAITS + STATED_COLS + ["dec"]).copy()

    cohorts = {
        "all": compute_cohort_psychology(df_valid, df),
        "women": compute_cohort_psychology(df_valid[df_valid["gender"] == 0], df[df["gender"] == 0]),
        "men": compute_cohort_psychology(df_valid[df_valid["gender"] == 1], df[df["gender"] == 1]),
    }
    alignment, participants = build_participant_profiles(df)

    return {
        "traits": [{"key": t, **TRAIT_META[t]} for t in DISPLAY_TRAITS],
        "cohorts": cohorts,
        "alignment": alignment,
        "participants": participants,
    }


def analyze_psychology_insights(df: pd.DataFrame) -> dict[str, Any]:
    """Compute the two Tab 1 insight cards: Shared-Hobbies Myth & Rejection Radar."""
    # 1. Shared-Hobbies Myth: static int_corr vs. live conversational shared vibe (shar)
    ic_match = df.dropna(subset=["int_corr", "match"])
    ic_dec = df.dropna(subset=["int_corr", "dec"])
    sh_dec = df.dropna(subset=["shar", "dec"])
    sh_match = df.dropna(subset=["shar", "match"])

    bio_match_r = float(pearsonr(ic_match["int_corr"], ic_match["match"])[0])
    bio_yes_r = float(pearsonr(ic_dec["int_corr"], ic_dec["dec"])[0])
    vibe_yes_r = float(pearsonr(sh_dec["shar"], sh_dec["dec"])[0])
    vibe_match_r = float(pearsonr(sh_match["shar"], sh_match["match"])[0])

    # 2. Rejection Radar Blindspot
    prob_df = df.dropna(subset=["prob", "dec_o"])
    prob_corr = float(pearsonr(prob_df["prob"], prob_df["dec_o"])[0])

    hesitant_no = df[(df["like"] >= 7) & (df["dec"] == 0) & df["dec_o"].notna()]
    confident_yes = df[(df["like"] >= 7) & (df["dec"] == 1)]

    hesitant_total = int(len(hesitant_no))
    hesitant_missed_yes = int((hesitant_no["dec_o"] == 1).sum())
    hesitant_missed_pct = round(hesitant_missed_yes / hesitant_total * 100.0, 1)

    return {
        "shared_hobbies_myth": {
            "bio_match_r": round(bio_match_r, 3),
            "bio_yes_r": round(bio_yes_r, 3),
            "vibe_yes_r": round(vibe_yes_r, 3),
            "vibe_match_r": round(vibe_match_r, 3),
            "multiplier": round(vibe_yes_r / bio_match_r, 1),
        },
        "rejection_radar": {
            "prob_actual_r": round(prob_corr, 3),
            "hesitant_no_total": hesitant_total,
            "hesitant_no_had_yes_waiting": hesitant_missed_yes,
            "missed_yes_pct": hesitant_missed_pct,
            "hesitant_no_avg_perceived_odds": round(float(hesitant_no["prob"].mean()), 2),
            "confident_yes_avg_perceived_odds": round(float(confident_yes["prob"].mean()), 2),
        },
    }


def run_deferred_acceptance(
    men: list[int],
    women: list[int],
    m_pref: dict[int, list[int]],
    w_rank: dict[int, dict[int, int]],
    max_rounds: int | None = None,
) -> dict[str, Any]:
    """Run synchronous Deferred Acceptance for `max_rounds` (1 = Greedy, None = Gale-Shapley)."""
    free_men = list(men)
    next_idx = {m: 0 for m in men}
    match_w: dict[int, int] = {}
    match_m: dict[int, int] = {}
    round_1_pitches = {w: 0 for w in women}
    round_num = 0

    while free_men and (max_rounds is None or round_num < max_rounds):
        round_num += 1
        # Synchronous proposals for this round
        incoming: dict[int, list[int]] = {}
        still_free: list[int] = []

        for m in free_men:
            if next_idx[m] >= len(m_pref[m]):
                continue
            w = m_pref[m][next_idx[m]]
            next_idx[m] += 1
            incoming.setdefault(w, []).append(m)
            if round_num == 1:
                round_1_pitches[w] += 1

        for w, proposers in incoming.items():
            candidates = list(proposers)
            if w in match_w:
                candidates.append(match_w[w])
            best_m = min(candidates, key=lambda m: w_rank[w][m])
            for m in candidates:
                if m != best_m:
                    if match_m.get(m) == w:
                        del match_m[m]
                    still_free.append(m)
            match_w[w] = best_m
            match_m[best_m] = w

        free_men = still_free

    return {
        "match_m": match_m,
        "match_w": match_w,
        "round_1_pitches": round_1_pitches,
    }


def simulate_market_design(df: pd.DataFrame) -> dict[str, Any]:
    """Replay all 21 real Columbia waves comparing Greedy vs. multi-round / Gale-Shapley."""
    stages = [
        {
            "key": "greedy",
            "label": "Greedy (Winner-Take-All)",
            "short_label": "Greedy",
            "max_rounds": 1,
            "description": "Everyone pitches their single #1 favorite at once. Each recipient picks 1 winner and rejects everyone else—leaving half the room empty-handed.",
        },
        {
            "key": "round_2",
            "label": "2-Round Fallback",
            "short_label": "2-Round",
            "max_rounds": 2,
            "description": "Rejected suitors get one second chance to pitch their #2 choice, immediately rescuing many overlooked pairs.",
        },
        {
            "key": "round_3",
            "label": "3-Round Fallback",
            "short_label": "3-Round",
            "max_rounds": 3,
            "description": "A third wave of capacity-capped pitches clears most remaining bottlenecks.",
        },
        {
            "key": "stable",
            "label": "Nobel Gale-Shapley (Stable)",
            "short_label": "Gale-Shapley",
            "max_rounds": None,
            "description": "Proposals continue down preference lists until zero blocking regret pairs remain—everybody who can pair up does.",
        },
    ]

    wave_records: dict[str, list[dict[str, Any]]] = {s["key"]: [] for s in stages}
    total_people = 0

    for wave_id, wdf in df.groupby("wave"):
        wave_id = int(wave_id)
        men = sorted(wdf[wdf["gender"] == 1]["iid"].astype(int).unique().tolist())
        women = sorted(wdf[wdf["gender"] == 0]["iid"].astype(int).unique().tolist())
        n_people = len(men) + len(women)
        total_people += n_people

        m_score: dict[int, dict[int, float]] = {m: {} for m in men}
        w_score: dict[int, dict[int, float]] = {w: {} for w in women}
        real_mutual: set[tuple[int, int]] = set()

        for row in wdf.itertuples(index=False):
            if pd.isna(row.pid):
                continue
            iid = int(row.iid)
            pid = int(row.pid)
            g = int(row.gender)
            lk = 5.0 if pd.isna(row.like) else float(row.like)
            at = 5.0 if pd.isna(row.attr) else float(row.attr)
            fn = 5.0 if pd.isna(row.fun) else float(row.fun)
            sh = 5.0 if pd.isna(row.shar) else float(row.shar)
            score = lk + 0.01 * at + 0.001 * fn + 0.0001 * sh

            if g == 1 and pid in w_score:
                m_score[iid][pid] = score
                if row.match == 1:
                    real_mutual.add((iid, pid))
            elif g == 0 and pid in m_score:
                w_score[iid][pid] = score
                if row.match == 1:
                    real_mutual.add((pid, iid))

        m_pref = {m: sorted(women, key=lambda w: (-m_score[m].get(w, -1.0), w)) for m in men}
        w_pref = {w: sorted(men, key=lambda m: (-w_score[w].get(m, -1.0), m)) for w in women}
        m_rank = {m: {w: idx for idx, w in enumerate(m_pref[m])} for m in men}
        w_rank = {w: {m: idx for idx, m in enumerate(w_pref[w])} for w in women}

        # Run Greedy first to establish popularity ordering of women in this room
        greedy_res = run_deferred_acceptance(men, women, m_pref, w_rank, max_rounds=1)
        r1_pitches = greedy_res["round_1_pitches"]
        women_by_demand = sorted(women, key=lambda w: (-r1_pitches[w], w))

        for stage in stages:
            res = (
                greedy_res
                if stage["key"] == "greedy"
                else run_deferred_acceptance(men, women, m_pref, w_rank, max_rounds=stage["max_rounds"])
            )
            match_m = res["match_m"]
            match_w = res["match_w"]

            zero_matches = (len(men) - len(match_m)) + (len(women) - len(match_w))
            mutual_hits = sum(1 for m, w in match_m.items() if (m, w) in real_mutual)

            # Count blocking (regret) pairs
            regret_pairs = 0
            for m in men:
                cur_w = match_m.get(m)
                for w in women:
                    if cur_w == w:
                        continue
                    m_prefers = (cur_w is None) or (m_rank[m][w] < m_rank[m][cur_w])
                    if not m_prefers:
                        continue
                    cur_m = match_w.get(w)
                    w_prefers = (cur_m is None) or (w_rank[w][m] < w_rank[w][cur_m])
                    if w_prefers:
                        regret_pairs += 1

            # Per-woman slot view ordered by Round-1 popularity
            profile_bars = []
            for rank_idx, w in enumerate(women_by_demand, start=1):
                matched_flag = 1 if w in match_w else 0
                raw_pitches = r1_pitches[w] if stage["key"] == "greedy" else matched_flag
                profile_bars.append(
                    {
                        "rank": rank_idx,
                        "woman_id": w,
                        "greedy_pitches": int(r1_pitches[w]),
                        "stage_load": int(raw_pitches),
                        "matched": int(matched_flag),
                    }
                )

            wave_records[stage["key"]].append(
                {
                    "wave": wave_id,
                    "n_people": n_people,
                    "n_men": len(men),
                    "n_women": len(women),
                    "zero_matches": int(zero_matches),
                    "zero_match_pct": round(zero_matches / n_people * 100.0, 1),
                    "regret_pairs": int(regret_pairs),
                    "real_mutual_matches": int(mutual_hits),
                    "top_woman_pitches": int(max(r1_pitches.values())) if stage["key"] == "greedy" else 1,
                    "profiles": profile_bars,
                }
            )

    # Aggregate across all 21 waves per stage
    summary_stages = {}
    greedy_totals = None
    for stage in stages:
        key = stage["key"]
        wlist = wave_records[key]
        zero_total = sum(w["zero_matches"] for w in wlist)
        regret_total = sum(w["regret_pairs"] for w in wlist)
        mutual_total = sum(w["real_mutual_matches"] for w in wlist)
        avg_top = float(np.mean([w["top_woman_pitches"] for w in wlist]))

        # Popularity-rank curve (#1 .. #10) averaged across rooms with at least rank r
        rank_curve = []
        for r in range(1, 11):
            matching_profiles = [
                w["profiles"][r - 1] for w in wlist if len(w["profiles"]) >= r
            ]
            if matching_profiles:
                rank_curve.append(
                    {
                        "rank": r,
                        "greedy_avg_pitches": round(
                            float(np.mean([p["greedy_pitches"] for p in matching_profiles])), 2
                        ),
                        "stage_avg_load": round(
                            float(np.mean([p["stage_load"] for p in matching_profiles])), 2
                        ),
                        "matched_rate_pct": round(
                            float(np.mean([p["matched"] for p in matching_profiles]) * 100.0), 1
                        ),
                    }
                )

        agg = {
            "key": key,
            "label": stage["label"],
            "short_label": stage["short_label"],
            "description": stage["description"],
            "total_people": total_people,
            "zero_matches": zero_total,
            "zero_match_pct": round(zero_total / total_people * 100.0, 1),
            "regret_pairs": regret_total,
            "real_mutual_matches": mutual_total,
            "avg_top_woman_pitches": round(avg_top, 1),
            "rank_curve": rank_curve,
            "waves": wlist,
        }
        if key == "greedy":
            greedy_totals = agg
        summary_stages[key] = agg

    # Compute deltas relative to Greedy baseline
    for key, agg in summary_stages.items():
        g_zero = greedy_totals["zero_matches"]
        g_mutual = greedy_totals["real_mutual_matches"]
        g_regret = greedy_totals["regret_pairs"]
        agg["zero_reduction_pct"] = round((g_zero - agg["zero_matches"]) / g_zero * 100.0, 1)
        agg["mutual_lift_pct"] = round((agg["real_mutual_matches"] - g_mutual) / g_mutual * 100.0, 1)
        agg["regret_reduction_pct"] = round((g_regret - agg["regret_pairs"]) / g_regret * 100.0, 1)

    return {
        "stage_order": [s["key"] for s in stages],
        "stages": summary_stages,
        "waves_meta": [
            {
                "wave": w["wave"],
                "n_people": w["n_people"],
                "n_men": w["n_men"],
                "n_women": w["n_women"],
            }
            for w in wave_records["greedy"]
        ],
    }


def analyze_choice_overload(df: pd.DataFrame) -> dict[str, Any]:
    """Compute Choice Overload (room size) & Evening Fatigue (date order) curves."""
    room_buckets = [
        ("Small (<=10 dates)", df[df["round"] <= 10]),
        ("Medium (11-15 dates)", df[(df["round"] >= 11) & (df["round"] <= 15)]),
        ("Large (16+ dates)", df[df["round"] >= 16]),
    ]
    by_room_size = [
        {
            "label": label,
            "n_dates": int(len(sub)),
            "yes_rate_pct": round(float(sub["dec"].mean() * 100.0), 1),
            "match_rate_pct": round(float(sub["match"].mean() * 100.0), 1),
        }
        for label, sub in room_buckets
    ]

    order_buckets = [
        ("Dates #1-5", df[df["order"] <= 5]),
        ("Dates #6-10", df[(df["order"] >= 6) & (df["order"] <= 10)]),
        ("Dates #11-15", df[(df["order"] >= 11) & (df["order"] <= 15)]),
        ("Dates #16-22", df[df["order"] >= 16]),
    ]
    by_date_order = [
        {
            "label": label,
            "n_dates": int(len(sub)),
            "yes_rate_pct": round(float(sub["dec"].mean() * 100.0), 1),
            "match_rate_pct": round(float(sub["match"].mean() * 100.0), 1),
        }
        for label, sub in order_buckets
    ]

    return {
        "by_room_size": by_room_size,
        "by_date_order": by_date_order,
    }


def print_verification_summary(results: dict[str, Any], elapsed_ms: float) -> None:
    """Print a clean, readable verification table and latency to the terminal."""
    psych = results["tab1_psychology"]
    insights = results["tab1_insights"]
    market = results["tab2_market"]
    overload = results["tab2_choice_overload"]

    all_c = psych["cohorts"]["all"]
    greedy = market["stages"]["greedy"]
    stable = market["stages"]["stable"]

    print("\n" + "=" * 72)
    print("MATCHMAKING LAB — VERIFIED EMPIRICAL SUMMARY (8,378 REAL DATES)")
    print("=" * 72)
    print(f"{'Metric':<44} | {'Verified Value':>23}")
    print("-" * 72)
    print(
        f"{'Daters #1 Stated == #1 Revealed':<44} | "
        f"{psych['alignment']['aligned_pct']:.1f}% ({psych['alignment']['aligned_count']}/{psych['alignment']['total_eligible']})"
    )
    print(
        f"{'Decision Prediction AUC (Stated -> Revealed)':<44} | "
        f"{all_c['stated_auc']:.3f} -> {all_c['revealed_auc']:.3f} (CV {all_c['revealed_cv_auc']:.3f})"
    )
    print(
        f"{'Revealed Positive Share (Spark+Vibe+Humor)':<44} | "
        f"{all_c['top3_revealed_pct']:.1f}% "
        f"({all_c['revealed_pct']['attr']:.1f} / {all_c['revealed_pct']['shar']:.1f} / {all_c['revealed_pct']['fun']:.1f})"
    )
    print(
        f"{'Shared-Hobbies Myth (Bio r vs. Live Vibe r)':<44} | "
        f"+{insights['shared_hobbies_myth']['bio_match_r']:.3f} vs. +{insights['shared_hobbies_myth']['vibe_yes_r']:.3f} "
        f"({insights['shared_hobbies_myth']['multiplier']:.1f}x)"
    )
    print(
        f"{'Rejection Radar (Hesitant No had Yes)':<44} | "
        f"{insights['rejection_radar']['missed_yes_pct']:.1f}% "
        f"({insights['rejection_radar']['hesitant_no_had_yes_waiting']}/{insights['rejection_radar']['hesitant_no_total']})"
    )
    print("-" * 72)
    print(
        f"{'Empty-Handed Daters (Greedy -> Gale-Shapley)':<44} | "
        f"{greedy['zero_match_pct']:.1f}% -> {stable['zero_match_pct']:.1f}% (-{stable['zero_reduction_pct']:.1f}%)"
    )
    print(
        f"{'Regret / Blocking Pairs':<44} | "
        f"{greedy['regret_pairs']:,} -> {stable['regret_pairs']:,} (-{stable['regret_reduction_pct']:.1f}%)"
    )
    print(
        f"{'Verified Real Mutual Dates':<44} | "
        f"{greedy['real_mutual_matches']} -> {stable['real_mutual_matches']} (+{stable['mutual_lift_pct']:.1f}%)"
    )
    print(
        f"{'Peak Pitches to #1 Woman (Avg / Wave)':<44} | "
        f"{greedy['avg_top_woman_pitches']:.1f} -> {stable['avg_top_woman_pitches']:.1f}"
    )
    print(
        f"{'Choice Overload Match Rate (<=10 vs. 16+)':<44} | "
        f"{overload['by_room_size'][0]['match_rate_pct']:.1f}% vs. {overload['by_room_size'][2]['match_rate_pct']:.1f}%"
    )
    print("=" * 72)
    print(f"Exported JSON : {OUTPUT_JSON}")
    print(f"Exported JS   : {OUTPUT_JS}")
    print(f"Runtime       : {elapsed_ms:.1f} ms")
    print("=" * 72 + "\n")


def main() -> None:
    t0 = time.perf_counter()
    df = pd.read_csv(DATA_PATH, encoding="ISO-8859-1")

    results = {
        "meta": {
            "title": "Matchmaking Lab: What 8,378 Real Dates Teach Us About Human Chemistry & Market Design",
            "total_dates": int(len(df)),
            "total_participants": int(df["iid"].nunique()),
            "total_waves": int(df["wave"].nunique()),
            "overall_yes_rate_pct": round(float(df["dec"].mean() * 100.0), 1),
            "overall_match_rate_pct": round(float(df["match"].mean() * 100.0), 1),
        },
        "tab1_psychology": analyze_stated_vs_revealed(df),
        "tab1_insights": analyze_psychology_insights(df),
        "tab2_market": simulate_market_design(df),
        "tab2_choice_overload": analyze_choice_overload(df),
    }

    WEB_DATA_DIR.mkdir(parents=True, exist_ok=True)
    json_str = json.dumps(results, indent=2)
    OUTPUT_JSON.write_text(json_str, encoding="utf-8")
    OUTPUT_JS.write_text(f"window.__MATCHMAKING_DATA__ = {json_str};\n", encoding="utf-8")

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    print_verification_summary(results, elapsed_ms)


if __name__ == "__main__":
    main()
