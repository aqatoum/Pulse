"""PULSE research engine (Prototype v0.1).

Population-level statistical early-warning on aggregated laboratory indicators.
It never diagnoses individuals and never recommends treatment.

Modules (each independently testable):
    io           read CSV / Excel, suggest column mapping
    validation   data-quality checks (missing, duplicates, invalid dates, outliers)
    aggregation  weekly / monthly aggregation with explicit missing periods
    baseline     calibration/monitoring split and baseline estimation
    injection    optional synthetic shift injection (monitoring window only)
    detectors    EWMA, CUSUM, experimental Hybrid OR
    metrics      evaluation metrics against a known ground truth
    descriptive  descriptive statistics
    interpret    plain Arabic explanation of a finished analysis
    scenarios    ten labelled synthetic test scenarios
    pipeline     end-to-end analysis
    export       CSV / JSON / Excel / HTML report
    synthetic    labelled synthetic Hb example data
"""

ENGINE_VERSION = "0.1.0"
