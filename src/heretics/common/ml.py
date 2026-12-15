"""Pequeñas utilidades de modelado compatibles con varias versiones de scikit-learn."""
from __future__ import annotations

import inspect

from sklearn.linear_model import LogisticRegression

_HAS_ALPHA = "alpha" in inspect.signature(LogisticRegression).parameters


def logistic(C: float = 1.0, max_iter: int = 2000, **kw) -> LogisticRegression:
    """Regresión logística con regularización L2 de fuerza 1/C.

    scikit-learn >= 1.10 sustituye `C` por `alpha = 1/C`; aquí se usa el que exista.
    """
    if _HAS_ALPHA:
        return LogisticRegression(alpha=1.0 / C, max_iter=max_iter, **kw)
    return LogisticRegression(C=C, max_iter=max_iter, **kw)
