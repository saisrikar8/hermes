# HERMES — Predicting Communication Failures on Mars

A machine-learning model that flags when a Mars rover's radio link is likely to be low-quality, by fusing rover communications telemetry with live solar-particle data. HERMES classifies transmission quality so mission planners can anticipate and work around degraded links before data is lost.

## Overview

Every bit of science a Mars rover collects has to cross ~200 million kilometers back to Earth over a fragile radio link — affected by geometry, hardware state, and especially space weather. Bursts of charged particles from the Sun scatter and absorb radio signals, degrading a transmission until data is lost or must be re-sent.

HERMES asks: can we predict low-quality transmissions from the conditions around them? It combines the rover's own UHF link telemetry with solar particle flux from the ACE spacecraft, using NASA SPICE kernels to reconstruct rover geometry and timing, then trains a classifier to distinguish good transmissions from bad ones.

```

Rover UHF Telemetry        ACE SIS Particle Flux
        \                     /
         v                   v
      SPICE Geometry Reconstruction (spiceypy)
                 |
                 v
      Merged, Labeled Dataset
                 |
                 v
      Binary Classifier (XGBoost)
                 |
                 v
      Transmission Quality Prediction

```

## Features

### Data Acquisition
- Downloads Mars Exploration Rover communications data and ACE SIS solar-flux records
- Fetches and loads NASA SPICE kernels for spacecraft ephemeris and orientation

### Geometry Reconstruction
- Uses `spiceypy` to reconstruct rover geometry and timing from SPICE kernels
- Computes link-margin-relevant geometry for each transmission window

### Data Fusion
- Merges rover UHF link telemetry with solar particle flux into a single labeled dataset
- The bet: the interaction of link state and space weather predicts degradation better than either alone

### Classification
- Framed as supervised binary classification of transmission quality
- Compared Random Forest, Logistic Regression, a TensorFlow neural network, and XGBoost
- Exposes feature importance to reveal which signals drive degradation

## Architecture

```
+--------------------+   +--------------------+
| Rover UHF Telemetry|   | ACE SIS Flux       |
+--------------------+   +--------------------+
          \                     /
           v                   v
        +--------------------------+
        | SPICE Geometry (spiceypy)|
        +--------------------------+
                    |
                    v
        +------------------------+
        |   Merged Dataset       |
        +------------------------+
                    |
                    v
        +------------------------+
        |   XGBoost Classifier   |
        +------------------------+
                    |
                    v
        +------------------------+
        | Quality Prediction     |
        +------------------------+
```

## Results

XGBoost (HERMES) won across every metric:

| Model | Accuracy | Precision | Recall | F1 | AP |
|---|---|---|---|---|---|
| **HERMES (XGBoost)** | **0.875** | **0.860** | **0.931** | **0.894** | **0.961** |

87.5% accuracy, 0.894 F1, and a 0.961 average-precision score. The high **recall (0.931)** is the operationally important part: the model catches the large majority of genuinely low-quality transmissions — exactly what an early-warning flag needs, where a missed bad link costs more than a false alarm. XGBoost was the right tool because the features are tabular and heterogeneous (geometry, link telemetry, particle flux) with nonlinear interactions that gradient-boosted trees handle natively, while also exposing feature importance.

## Technologies

* **Language:** Python
* **Concepts:**

  * Gradient Boosting (XGBoost) for Binary Classification
  * Multi-Source Data Fusion
  * Spacecraft Geometry via NASA SPICE / `spiceypy`
  * Feature Importance & Model Comparison
  * Space Weather / RF Link Degradation

## Project Structure

```
download_mars_data.py       # Fetch MER communications data
download_spice_kernels.py   # Fetch NASA SPICE kernels
parse_odf.py                # Parse rover link telemetry
parse_odf_uhf.py            # Parse UHF-specific telemetry
merge_sis.py                # Merge ACE SIS solar flux
merge_uhf.py                # Merge UHF telemetry
get_link_margin.py          # Compute link geometry / margin
derive_metrics.py           # Feature derivation
train_model.py              # XGBoost classifier + baselines
kernels/                    # SPICE clock/ephemeris kernels
MER_minimal_kernels/        # Minimal MER kernel set
```

## Future Improvements

Potential extensions:

* Extend beyond MER to Mars Reconnaissance Orbiter relay and other missions
* Multi-class severity prediction rather than binary good/bad
* Time-series modeling to forecast degradation ahead of a transmission window
* Incorporate additional solar detectors for earlier warning

## Learning Outcomes

This project showed me that fusing complementary data sources beats either alone — telemetry says where things are, solar flux says what the environment is doing, and the predictive signal lives in the combination. It also reinforced matching the model to the data shape: for heterogeneous tabular features, gradient-boosted trees outperformed a neural network, and optimizing for recall mattered more than raw accuracy for an early-warning system.

## Publication

HERMES was published via IEEE (6th International Conference on Big Data, Artificial Intelligence and Internet of Things Engineering / ICBAIE, 2025). Publication listing: [Google Scholar](https://scholar.google.com/citations?user=31gyvjkAAAAJ&hl=en).

---

**Author:** Sai Srikar Tummala
