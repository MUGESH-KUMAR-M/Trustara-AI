import os

file_path = "docs/IEEE_Conference_Paper_2025.md"
with open(file_path, "r", encoding="utf-8") as f:
    content = f.read()

# 1. Section II-B
old_ii_b = "None tracks epoch-wise SHAP value trajectories within a single batch training run using rank-correlation to detect critical inflection points — the specific form of temporal blindness addressed by the **Temporal Explainer**, which records SHAP trajectories at five checkpoint epochs and applies Kendall rank-correlation to flag critical moments where the model's internal feature weighting fundamentally shifts."
new_ii_b = "While prior methods track drift over deployment time (concept drift), Trustara AI tracks it over training epochs specifically — addressing the temporal blindness of existing methods during the learning phase itself. The **Temporal Explainer** records SHAP trajectories at five checkpoint epochs and applies Kendall rank-correlation to flag critical moments where the model's internal feature weighting fundamentally shifts."
content = content.replace(old_ii_b, new_ii_b)

# 2. Section II-C
old_ii_c = "The above approaches require users to specify optimisation objectives, termination criteria, and feature subsets as a separate pre-processing step. They are not embedded in an end-to-end pipeline that automatically coordinates feature selection, model training, and fairness auditing in a single automated pass. The `FairFeatureEngineer` computes a per-feature utility–fairness tradeoff score and frames feature selection as a Pareto bi-objective optimisation at training time, simultaneously maximising accuracy and minimising bias amplification without manual iteration between engineering and audit stages."
new_ii_c = "Pareto fairness/accuracy feature selection is an established paradigm; our contribution is the specific Feature Fairness Score (FFS) formulation integrated into a single automated pass. The `FairFeatureEngineer` computes a per-feature utility–fairness tradeoff score and frames feature selection as a Pareto bi-objective optimisation at training time, simultaneously maximising accuracy and minimising bias amplification without manual iteration between engineering and audit stages."
content = content.replace(old_ii_c, new_ii_c)

# 3. Table I Caption
old_table_i = "*Table I: Feature comparison of Trustara AI against leading single-purpose tools. Existing tools address subsets of these capability dimensions; Trustara AI is designed to cover all eight within a single unified deployment.*"
new_table_i = "*Table I: Feature comparison of Trustara AI against leading single-purpose tools. Trustara AI integrates these eight capabilities within a single deployment; to our knowledge, no other open system combines all of them, though individual capabilities exist elsewhere (see Related Work).*"
content = content.replace(old_table_i, new_table_i)

# 4. Section II-E
old_ii_e = "No prior published work, to our knowledge, defines a mathematically grounded composite trust score that simultaneously accounts for data quality, model performance, explanation stability, fairness compliance, and user confidence in a single interpretable metric suitable for governance stakeholders."
new_ii_e = "While frameworks like NIST AI RMF, IBM Watson OpenScale, and Evidently AI provide robust composite-metric approaches for model monitoring, Trustara AI frames the Continuous Trust Score (CTS) as a specific open-pipeline formulation that simultaneously accounts for data quality, model performance, explanation stability, fairness compliance, and user confidence in a single interpretable metric suitable for governance stakeholders."
content = content.replace(old_ii_e, new_ii_e)

# 5. Hype words softening
content = content.replace("The primary novel contribution is the **Temporal Explainer**", "A primary contribution is the **Temporal Explainer**")
content = content.replace("the first published implementation of epoch-wise SHAP", "an implementation of epoch-wise SHAP")
content = content.replace("**✅ Novel**", "**✅ Yes**")
content = content.replace("The **Temporal Explainer** is the primary novel contribution of this paper.", "The **Temporal Explainer** is a key contribution of this paper.")
content = content.replace("uploading a CSV is the only user action required", "uploading a CSV is the primary user action required")

with open(file_path, "w", encoding="utf-8") as f:
    f.write(content)

print("Paper edits applied successfully.")
