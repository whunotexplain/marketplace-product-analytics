import numpy as np
import pandas as pd
from scipy import optimize, stats


def wilson_interval(successes, n, alpha=0.05):
    if n == 0:
        return np.nan, np.nan
    z = stats.norm.ppf(1 - alpha / 2)
    p = successes / n
    denominator = 1 + z**2 / n
    center = (p + z**2 / (2 * n)) / denominator
    half_width = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / denominator
    return center - half_width, center + half_width


def two_proportion_test(x_a, n_a, x_b, n_b, alpha=0.05):
    p_a = x_a / n_a
    p_b = x_b / n_b
    pooled = (x_a + x_b) / (n_a + n_b)
    se_pooled = np.sqrt(pooled * (1 - pooled) * (1 / n_a + 1 / n_b))
    z_stat = (p_b - p_a) / se_pooled if se_pooled > 0 else 0.0
    p_value = 2 * stats.norm.sf(abs(z_stat))
    se_diff = np.sqrt(p_a * (1 - p_a) / n_a + p_b * (1 - p_b) / n_b)
    z_crit = stats.norm.ppf(1 - alpha / 2)
    diff = p_b - p_a
    return {
        "p_a": p_a,
        "p_b": p_b,
        "diff": diff,
        "rel_lift": diff / p_a if p_a > 0 else np.nan,
        "z": z_stat,
        "p_value": p_value,
        "ci_low": diff - z_crit * se_diff,
        "ci_high": diff + z_crit * se_diff,
    }


def power_two_proportions(p_base, p_variant, n_per_group, alpha=0.05):
    diff = abs(p_variant - p_base)
    pooled = (p_base + p_variant) / 2
    se_null = np.sqrt(2 * pooled * (1 - pooled) / n_per_group)
    se_alt = np.sqrt(
        (p_base * (1 - p_base) + p_variant * (1 - p_variant)) / n_per_group
    )
    z_alpha = stats.norm.ppf(1 - alpha / 2)
    return float(stats.norm.cdf((diff - z_alpha * se_null) / se_alt))


def sample_size_per_group(p_base, p_variant, alpha=0.05, power=0.8):
    diff = abs(p_variant - p_base)
    pooled = (p_base + p_variant) / 2
    z_alpha = stats.norm.ppf(1 - alpha / 2)
    z_beta = stats.norm.ppf(power)
    numerator = (
        z_alpha * np.sqrt(2 * pooled * (1 - pooled))
        + z_beta
        * np.sqrt(p_base * (1 - p_base) + p_variant * (1 - p_variant))
    ) ** 2
    return int(np.ceil(numerator / diff**2))


def minimum_detectable_effect(p_base, n_per_group, alpha=0.05, power=0.8):
    def gap(delta):
        return power_two_proportions(p_base, p_base + delta, n_per_group, alpha) - power

    upper = min(1 - p_base, 1.0) - 1e-9
    return float(optimize.brentq(gap, 1e-9, upper))


def bootstrap_diff_ci(x_a, n_a, x_b, n_b, n_boot=10000, alpha=0.05, seed=0):
    rng = np.random.default_rng(seed)
    p_a = rng.binomial(n_a, x_a / n_a, n_boot) / n_a
    p_b = rng.binomial(n_b, x_b / n_b, n_boot) / n_b
    diff = p_b - p_a
    return tuple(np.quantile(diff, [alpha / 2, 1 - alpha / 2]))


def benjamini_hochberg(p_values, alpha=0.05):
    p_values = np.asarray(p_values, dtype=float)
    order = np.argsort(p_values)
    ranked = p_values[order]
    m = len(p_values)
    adjusted = np.minimum.accumulate((ranked * m / np.arange(1, m + 1))[::-1])[::-1]
    adjusted = np.clip(adjusted, 0, 1)
    result = np.empty(m)
    result[order] = adjusted
    return result, result <= alpha


def funnel_table(stage_counts):
    counts = pd.Series(stage_counts).astype(int)
    rows = []
    first = counts.iloc[0]
    for position, (stage, count) in enumerate(counts.items()):
        if position == 0:
            step_cr, low, high = np.nan, np.nan, np.nan
        else:
            previous = counts.iloc[position - 1]
            step_cr = count / previous
            low, high = wilson_interval(count, previous)
        rows.append(
            {
                "stage": stage,
                "count": count,
                "step_cr": step_cr,
                "step_ci_low": low,
                "step_ci_high": high,
                "overall_cr": count / first,
                "drop_off": np.nan if position == 0 else 1 - step_cr,
            }
        )
    return pd.DataFrame(rows).set_index("stage")


def two_proportion_pvalues(x_a, n_a, x_b, n_b):
    x_a = np.asarray(x_a, dtype=float)
    x_b = np.asarray(x_b, dtype=float)
    n_a = np.asarray(n_a, dtype=float)
    n_b = np.asarray(n_b, dtype=float)
    pooled = (x_a + x_b) / (n_a + n_b)
    se = np.sqrt(pooled * (1 - pooled) * (1 / n_a + 1 / n_b))
    diff = x_b / n_b - x_a / n_a
    z_stat = np.divide(diff, se, out=np.zeros_like(diff), where=se > 0)
    return 2 * stats.norm.sf(np.abs(z_stat))


def welch_pvalue(mean_a, var_a, n_a, mean_b, var_b, n_b):
    se_a = var_a / n_a
    se_b = var_b / n_b
    t_stat = (mean_b - mean_a) / np.sqrt(se_a + se_b)
    df = (se_a + se_b) ** 2 / (se_a**2 / (n_a - 1) + se_b**2 / (n_b - 1))
    return 2 * stats.t.sf(np.abs(t_stat), df)
