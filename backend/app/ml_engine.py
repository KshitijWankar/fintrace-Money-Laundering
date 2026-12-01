"""Illustrative scoring only. No trained model or SHAP explainer is loaded."""


class FinTraceMLEngine:
    def calculate_shap_values(self, amount, velocity, counterparties, dormancy_days):
        """Legacy method name retained for callers; returns handwritten contributions."""
        values = [round(velocity * 1.85, 1),
                  24.2 if 9500 <= amount < 10000 else round(amount / 1000 * 1.2, 1),
                  round(counterparties * 1.45, 1), round(dormancy_days / 15 * .9, 1), 7.2, -1.4]
        names = ["Hourly transfer activity", "Amount heuristic", "Counterparty count", "Dormancy",
                 "Scenario jurisdiction prior", "Scenario tenure credit"]
        raw = round(12.4 + sum(values), 1)
        return {"base_value": 12.4, "raw_total": raw,
                "features": [{"name": name, "phi": value} for name, value in zip(names, values)],
                "calibrated_risk_score": min(99, max(5, round(raw))),
                "method": "illustrative heuristic", "model_version": "demo-heuristic-v1"}
