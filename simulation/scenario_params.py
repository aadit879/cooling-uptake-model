"""Post-2025 parameter scenarios.

Every behavioural parameter gets a x1 / x2 / x3 variant so its effect can be
studied one at a time. Parameters are changed for the WHOLE run, and the
hindcast RMSE is reported alongside the 2050 result, so you can see at once
which parameters move the projection without breaking the past. Those are the
ones worth keeping - a parameter that also moves the hindcast will largely be
cancelled when lambda is refitted.

Two families, because the parameters are not the same kind of quantity:

  RATES   gamma, sigma, lambda, logit beta, comfort drift
          unbounded, so x1 / x2 / x3 is meaningful

  SHARES  v, theta, phi, income scores, ownership effects
          bounded by their own scale, so the comparable move is
          "halfway to the maximum" and "all the way"

Usage from a driver script:

    import simulation_zsp as sz
    import scenario_params as sp
    sp.apply(sz, 'gamma', 'x2')      # one parameter, one variant
    ...run...
    sp.reset(sz)
"""

SCENARIO_START = 2025

RATES = {
    'gamma': ('CLIMATE_SENSITIVITY', 0.4),
}

# name -> (attribute, baseline, maximum)
SHARES = {
    'theta':     ('DECISION_CEILING',        None, 1.00),
    'phi':       ('PORTABLE_FALLBACK_RATE',  0.5,  1.00),
    'income':    ('INCOME_SCORES',           None, 1.00),
    'ownership': ('OWNERSHIP_EFFECTS',       None, 1.00),
}

RATE_VARIANTS = {'x1': 1.0, 'x2': 2.0, 'x3': 3.0}
# Fraction of the way to the maximum. x3 stops at 0.75 deliberately: at
# 1.0 every share collapses to the same value, so owner/renter/social and
# low/mid/high become identical and the tenure and income gradients - two
# of the paper's headline results - disappear.
SHARE_VARIANTS = {'x1': 0.0, 'x2': 0.5, 'x3': 0.75}

_BASELINE = {}


def _snapshot(sz):
    if _BASELINE:
        return
    for attr in ([a for a, _ in RATES.values()]
                 + [a for a, _, _ in SHARES.values()]):
        _BASELINE[attr] = getattr(sz, attr)


def reset(sz):
    """Restore every scenario parameter to its baseline value."""
    _snapshot(sz)
    for attr, val in _BASELINE.items():
        setattr(sz, attr, val)
    sz._DISCOMFORT_CURVES = None


def _towards_max(value, frac, maximum=1.0):
    """Move a share a fraction of the way to its maximum."""
    if isinstance(value, dict):
        return {k: v + frac * (maximum - v) for k, v in value.items()}
    return value + frac * (maximum - value)


def apply(sz, name, variant):
    """Set one parameter to its scenario value. Returns a label."""
    _snapshot(sz)
    if name in RATES:
        attr = RATES[name][0]
        base = _BASELINE[attr]
        mult = RATE_VARIANTS[variant]
        if isinstance(base, dict):
            setattr(sz, attr, {k: v * mult for k, v in base.items()})
        else:
            setattr(sz, attr, base * mult)
        return f'{name} {variant} ({base} -> {getattr(sz, attr)})'

    attr, _, maximum = SHARES[name]
    base = _BASELINE[attr]
    frac = SHARE_VARIANTS[variant]
    setattr(sz, attr, _towards_max(base, frac, maximum))
    return f'{name} {variant} ({base} -> {getattr(sz, attr)})'


ALL = list(RATES) + list(SHARES)
