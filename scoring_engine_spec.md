# Scoring Engine Specification

## 1. Objective
Calculate a "Risk Score" (0.0 to 1.0) indicating the likelihood of a severe network event (e.g., link failure, BGP drop) within the next 15 minutes.

## 2. Model Choice
**Algorithm:** XGBoost (Classification/Regression tree)
**Why:** Lightweight, fast inference, highly interpretable (feature importance), suitable for tabular time-series telemetry.

## 3. Input Features (Windowed over 5, 15, and 30 minutes)
- `latency_avg`, `latency_max`, `latency_roc` (Rate of Change)
- `jitter_avg`, `jitter_max`
- `packet_loss_rate`
- `tx_rx_utilization_pct`
- `bgp_update_count` (Spikes indicate instability)

## 4. Outputs
1. **Risk Score:** Probability output from XGBoost.
   - 0.0 - 0.4: Normal
   - 0.4 - 0.7: Warning (Degradation likely)
   - 0.7 - 1.0: Critical (Impact imminent)
2. **Confidence:** Based on the model's prediction probability distribution.
3. **Time-to-Impact:** A secondary regression output estimating minutes until the metric crosses a fatal threshold.
4. **Top Contributing Features:** SHAP values or XGBoost feature importance for the specific inference, explaining *why* the score is high (e.g., "Latency RoC is abnormal").
