# HERMES — Detecting Low-Quality Radio Transmissions on Martian Missions

A gradient-boosted classifier that predicts UHF communication link degradation between Mars surface assets and Earth, using rover telemetry combined with real-time solar particle flux measurements.

Research paper: *HERMES: An XGBoost Approach to Detecting Low-Quality Radio Transmissions on Martian Missions* — Tummala, Bhatia, Chun. See [`mars_parsing/`](mars_parsing) for the code.

## What it does

Space weather (solar energetic particle events, coronal mass ejections) perturbs Mars's ionosphere and degrades UHF signal quality between rovers and orbital relays. HERMES predicts *when* that degradation will happen by combining:
- **UHF communication logs** from NASA's Mars Exploration Rovers Opportunity and Spirit (Doppler frequency shift + data-quality flags), from the NASA Planetary Data System
- **Solar particle flux** across 224 energy channels from the ACE spacecraft's Solar Isotope Spectrometer (SIS), reduced to the top 20 most informative channels

Four classifiers are trained and compared on this merged dataset:

| Model | Accuracy | Precision | Recall | F1 | AP Score |
|---|---|---|---|---|---|
| **HERMES (XGBoost)** | **0.875** | **0.860** | **0.931** | **0.894** | **0.961** |
| Random Forest | 0.849 | 0.849 | 0.891 | 0.870 | 0.930 |
| TensorFlow NN | 0.823 | 0.804 | 0.908 | 0.853 | 0.922 |
| Logistic Regression | 0.712 | 0.702 | 0.848 | 0.768 | 0.734 |

The dominant predictive feature is the Doppler frequency shift itself, followed by specific ACE/SIS energy channels — consistent with the physical mechanism (ionospheric electron-density enhancements from particle flux directly perturb UHF propagation).

## Repo layout

Development explored three planetary targets before settling on Mars (the one the paper is about). Only `mars_parsing/` is the final pipeline; the lunar directions are kept for reference under `archive/`, not deleted:

| Path | Status | Contents |
|---|---|---|
| `mars_parsing/` | **Final — this is HERMES** | The full data pipeline and model described in the paper |
| `archive/ce4_parsing/`, `archive/ce5_parsing/` | Superseded | Earlier exploration using Chang'e 4/5 lunar radio data instead of Mars rover UHF — abandoned direction, not part of the published paper |
| `archive/simulation.py` | Unrelated scratch | A standalone numerical simulation unrelated to HERMES |

### `mars_parsing/` — the HERMES pipeline

| Stage | Script | Purpose |
|---|---|---|
| 1. Geometry/kernels | `download_spice_kernels.py` | Downloads MER SPICE kernels (clock, ephemeris, frames) into `MER_minimal_kernels/` |
| 2. Raw data | `download_mars_data.py` | Scrapes NASA PDS Geosciences Node for MER ODF/UHF archive files |
| 3. Parsing | `parse_odf.py`, `parse_odf_uhf.py` | Extract structured records from raw ODF binary files → `odf_ramp_group14_combined.csv`, `uhfd_combined.csv` |
| 4. Geometry derivation | `derive_metrics.py` | SPICE-based rover/spacecraft geometry and light-time calculations → `odf_with_latlon.csv` |
| 5. Link analysis | `get_link_margin.py` | Computes transmission link margin and estimated rover position from ODF data |
| 6. Merge | `merge_uhf.py`, `merge_sis.py` | Time-aligns UHF communication records with ACE/SIS particle flux → `merged_sis_uhf_all.csv` |
| 7. Train + evaluate | `train_model.py` | **The paper's model.** Trains Random Forest, Logistic Regression, XGBoost (HERMES), and a TensorFlow NN on `merged_sis_uhf_all.csv`; produces every figure in the paper (confusion matrices, ROC/PR curves, feature importance, correlation heatmap, learning curves) |

`mars_parsing/archive/` holds two superseded drafts kept for reference: an early `evaluate_model.py` that expects a placeholder `uhf_data.csv` and was never finished (superseded by the complete `train_model.py`), and an earlier version of `derive_metrics.py` called `save_metrics.py` (has a swapped Spirit/Opportunity NAIF ID mapping — `derive_metrics.py` is the corrected version).

## Setup

```bash
pip install pandas numpy scikit-learn xgboost tensorflow matplotlib seaborn spiceypy requests beautifulsoup4
```

## Running the pipeline

```bash
cd mars_parsing
python download_spice_kernels.py
python download_mars_data.py
python parse_odf.py
python parse_odf_uhf.py
python derive_metrics.py
python get_link_margin.py
python merge_uhf.py
python merge_sis.py
python train_model.py    # trains all 4 models, writes every results figure
```

`merged_sis_uhf_all.csv` (the final training dataset) is already present in this checkout, so `train_model.py` can be run directly without redoing steps 1–6.
