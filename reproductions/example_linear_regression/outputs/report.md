# Reproduction Report: Ordinary Least Squares Linear Regression

**Authors:** Carl Friedrich Gauss, Adrien-Marie Legendre

**Overall Status:** PASS
**Total Duration:** 2.6s

## Metrics Comparison

| Metric | Expected | Actual | Delta (%) | Status |
|--------|----------|--------|-----------|--------|
| r2_score | 0.9500 | 0.9957 | 4.8% | PASS |
| mse | 0.2500 | 0.2335 | 6.6% | PASS |

## Pipeline Steps

- [OK] **generate_data** (0.2s)
- [OK] **train_model** (2.5s)
- [OK] **evaluate** (0.0s)
