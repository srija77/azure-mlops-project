# Fabric Data Pipeline — Setup Guide

Create this pipeline in **Fabric UI** (app.fabric.microsoft.com).
These pipelines cannot be deployed via code — this file is a reference.

## Prerequisites

1. Create Fabric workspace: `mlops-energy`
2. Create Lakehouse: `energy_data`
3. Upload raw data to Lakehouse → Files/raw/:
   - `DAM_combined_23_25.csv`
   - `RTM_combined_23_25.csv`
   - `calendar.csv`
   - `generation.csv`
   - `weather/` folder (all city CSVs)
4. Import the 4 notebooks from `fabric/notebooks/`

## Pipeline: `energy-data-pipeline`

### Activities (in order):

| # | Type | Name | Config |
|---|---|---|---|
| 1 | **Notebook Activity** | `run-bronze` | Notebook: `01_bronze_ingestion` → Lakehouse: `energy_data` |
| 2 | **Notebook Activity** | `run-silver` | Notebook: `02_silver_cleaning` → Lakehouse: `energy_data` |
| 3 | **Notebook Activity** | `run-gold` | Notebook: `03_gold_feature_engineering` → Lakehouse: `energy_data` |
| 4 | **Notebook Activity** | `train-model` | Notebook: `04_train_model` → Lakehouse: `energy_data` |

### Connect activities:
`run-bronze` → `run-silver` → `run-gold` → `train-model` (sequential)

### Schedule:
- **Trigger**: On-demand (or daily at 06:00 UTC for production)

## Data Flow

```
Files/raw/                        Bronze Tables              Silver Tables           Gold Table
├── DAM_combined_23_25.csv    →   bronze_dam             →   silver_dam          ┐
├── RTM_combined_23_25.csv    →   bronze_rtm             →   silver_rtm          ├→  gold_training_dataset
├── weather/*.csv             →   bronze_weather          →   silver_weather_avg  │
├── calendar.csv              →   bronze_calendar         →   silver_calendar     │
└── generation.csv            →   bronze_generation       ────────────────────────┘
                                                                                    ↓
                                                                              04_train_model
                                                                                    ↓
                                                                           MLflow model registry
```

## Tables Created

| Layer | Table | Description |
|---|---|---|
| Bronze | `bronze_dam` | Raw DAM data with ingestion timestamp |
| Bronze | `bronze_rtm` | Raw RTM data with ingestion timestamp |
| Bronze | `bronze_weather` | Raw weather data (all cities) |
| Bronze | `bronze_calendar` | Raw calendar/events data |
| Bronze | `bronze_generation` | Raw generation data |
| Silver | `silver_dam` | Cleaned DAM with standardized columns |
| Silver | `silver_rtm` | Cleaned RTM with standardized columns |
| Silver | `silver_weather_avg` | Hourly weather averages across cities |
| Silver | `silver_calendar` | Cleaned calendar with parsed dates |
| Gold | `gold_training_dataset` | All features joined, engineered, ready for ML |
