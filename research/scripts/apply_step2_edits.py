import os

file_path = "docs/IEEE_Conference_Paper_2025.md"
with open(file_path, "r", encoding="utf-8") as f:
    content = f.read()

# 1. Abstract
old_abs = "improves Disparate Impact (DI) from a baseline of 0.308 ± 0.010 to a compliant 0.897 ± 0.045"
new_abs = "improves Disparate Impact (DI) from a baseline of 0.304 ± 0.028 to a compliant 0.849 ± 0.058"
content = content.replace(old_abs, new_abs)

# 2. Table IV lines
old_adult = "| Employment | UCI Adult | 0.308±0.010 | 0.306±0.011 | **0.897±0.045** | ✅ Pass |"
new_adult = "| Employment | UCI Adult | 0.304±0.028 | 0.300±0.019 | **0.849±0.058** | ✅ Pass |"
content = content.replace(old_adult, new_adult)

old_fram = "| Healthcare | Framingham | 0.332±0.126 | 0.170±0.103 | *0.322±0.136* | ❌ Fail (Underperformed) |"
new_fram = "| Healthcare | Framingham | 0.332±0.126 | 0.192±0.146 | *0.322±0.136* | ❌ Fail (Underperformed) |"
content = content.replace(old_fram, new_fram)

old_german = "| Finance | German Credit | 0.263±0.196 | 0.366±0.101 | *0.417±0.273* | ❌ Fail (Degenerate) |"
new_german = "| Finance | German Credit | 0.330±0.258 | 0.366±0.101 | *0.378±0.233* | ❌ Fail (Degenerate) |"
content = content.replace(old_german, new_german)

# 3. Section IV-E text
old_text = "On UCI Adult and COMPAS, the system successfully lifted non-compliant initial models (DI=0.308±0.010, 0.379±0.061) to passing thresholds (DI=0.897±0.045, 0.924±0.034)"
new_text = "On UCI Adult and COMPAS, the system successfully lifted non-compliant initial models (DI=0.304±0.028, 0.379±0.061) to passing thresholds (DI=0.849±0.058, 0.924±0.034)"
content = content.replace(old_text, new_text)

# Also update the Discussion Section V-B text regarding German Credit
old_german_disc = "German DI Active: 0.417 ± 0.273; Framingham DI Active: 0.322 ± 0.136"
new_german_disc = "German DI Active: 0.378 ± 0.233; Framingham DI Active: 0.322 ± 0.136"
content = content.replace(old_german_disc, new_german_disc)

with open(file_path, "w", encoding="utf-8") as f:
    f.write(content)

print("Step 2 edits applied successfully.")
