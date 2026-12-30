# Epidemiologic transition in Amazonia and the Guianas
Reconstructed analysis of the 1990–2023 study by Mathieu Nacher. French Guiana registry comparisons extend to 2024. The complete archive is for private replication. Review source redistribution terms before posting data, abstracts or outputs. The code-only edition needs the files listed in manifest.csv under data/.

## Run
Extract the ZIP first. With Python 3.12 and a terminal open in this folder, run
```
python -m pip install -r requirements.txt
python run.py
```
On Windows, py can replace python. Keep assertions enabled. Close the output workbook before rerunning. The analysis runs offline after dependencies are installed. It overwrites results in results/. The archive/ directory in the full edition holds historical search scripts for provenance only. They are not invoked or tested here. Rerunning live searches would change the candidate set.

## Recovered sources and outputs
* The two submission supplements come from Amazonia_two_submission_packages.zip, folder 2_Epidemiologic_Transition. S1 provides final decisions. Transition_001-301.xlsx provides original records and first-pass coding. Join by ID. The 139 initially included regional records have the detailed pattern analysis. Later additions are omitted from this analysis. Counts are records, not unique studies. The pipeline does not rerun AI classification, recover missing upstream deduplication logs or assess validity of decisions.
* Eight IHME GBD 2023 ZIP files retain their citation files. Export identifiers are in the names. 44335a15 is age-standardised mortality, cd223a9d death counts, 6f05aabd DALY counts, 98db2b2c crude DALY rates, c63de8e1 injury mortality by sex, 35d79ee5 early-life mortality, 708d68bc healthy life expectancy at the 0–6 day age group and 162b47ef annual total fertility. The 15 locations include six national comparators. No regional average is calculated.
* GBD fractional changes and supplied bounds become percentages. TFR is births per woman. Relative NCD share is percentage change in the proportion of deaths attributed to NCDs. NCD_CMNN_factor is a multiplier. No new uncertainty intervals were estimated for derived ratios. CMNN includes communicable, maternal, neonatal and nutritional causes.
* Three original spreadsheets from CEPIDC_transition.zip provide French Guiana all-age deaths, infant deaths and all-cause ESP2013 rates per 100,000. CepiDc_Guyane_Causes.xlsx supplies the recovered Source rates matrix. Cause proxies are rebuilt from its codes, not from individual death records. Annual all-cause rates are used independently of rounded component sums. Sensitivity compares 2022–24 and 2001–03 means. INSEE_transition.zip supplied the births workbook. Infant rates use summed deaths divided by resident live births times 1,000 for 2015–24.
* The 23 workbook tabs are also CSV files. Six new plots show selected comparisons. This is a numerical replication, not a reconstruction of the map or the narrative review. S2 audit tests 484 entries including bounds against displayed precision. It checks consistency with the archived supplement, not independent source validity. The UN comparison rows and published age-specific French Guiana infant rates are copied from S2 and excluded from verification. The original UN file and the underlying study data for those infant rates were not recovered.
* manifest.csv records SHA-256 fingerprints of the supplied inputs. Compare to the Inputs worksheet after a run. S2 audit flags differences and returns a nonzero exit code for failed comparisons.
