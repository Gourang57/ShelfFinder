"""Statistics used by the evaluation, written with the standard library only.

wilson_interval  a 95% confidence interval for a success rate
mcnemar_test     tests whether two methods differ on the same set of queries
"""

import math


def wilson_interval(successes, total, z=1.96):
    """Return the 95% Wilson score interval (low, high) for successes/total.

    Unlike the simple "p +/- 1.96 x standard error" formula, the Wilson
    interval stays between 0 and 1 and behaves well when the success rate is
    close to 0% or 100%, as it often is in this experiment.
    """
    if total == 0:
        return (0.0, 0.0)
    p = successes / total
    denominator = 1 + z**2 / total
    center = (p + z**2 / (2 * total)) / denominator
    margin = z * math.sqrt(p * (1 - p) / total + z**2 / (4 * total**2)) / denominator
    return (max(0.0, center - margin), min(1.0, center + margin))


def mcnemar_test(b, c):
    """McNemar's test for paired yes/no outcomes (McNemar, 1947).

    Every query is searched with both methods, so the results come in pairs.
    Only the pairs where the methods disagree carry information:

        b = queries where only method A succeeded
        c = queries where only method B succeeded

    If both methods were equally good, a disagreement would be equally likely
    to go either way, like tossing a fair coin. Returns the chi-square value
    (with continuity correction) and two p-values: from the chi-square
    distribution with 1 degree of freedom, and from the exact binomial test,
    which is preferred when b + c is small.
    """
    disagreements = b + c
    if disagreements == 0:
        return {"b": b, "c": c, "chi_square": 0.0, "p_chi_square": 1.0, "p_exact": 1.0}

    chi_square = (abs(b - c) - 1) ** 2 / disagreements
    # For 1 degree of freedom, P(X > x) = erfc(sqrt(x / 2)).
    p_chi_square = math.erfc(math.sqrt(chi_square / 2))

    smaller = min(b, c)
    one_tail = sum(math.comb(disagreements, k) for k in range(smaller + 1)) / 2**disagreements
    p_exact = min(1.0, 2 * one_tail)
    return {
        "b": b,
        "c": c,
        "chi_square": chi_square,
        "p_chi_square": p_chi_square,
        "p_exact": p_exact,
    }


def format_p(p):
    """Format a p-value the APA way: no leading zero, and '< .001' for tiny values."""
    if p < 0.001:
        return "< .001"
    return f"= {p:.3f}".replace("0.", ".", 1)
