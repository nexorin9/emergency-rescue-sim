# Emergency Rescue Room Multi-Dimensional Resource Coordination Simulation System

## Project Overview

A discrete event simulation (DES) based system for emergency rescue room multi-dimensional resource coordination. It reads/generates time data for all stages of emergency rescue (triage, waiting, treatment, examination, transfer), constructs patient flow, nurse workload, and equipment occupancy Gantt charts in parallel, and automatically outputs bottleneck analysis reports and multi-scenario comparisons. Provides quantitative evidence for emergency department head nurses and outpatient offices on "how much time can be saved by adjusting configuration".

## Core Features

- **Data Loading**: Supports simulated data generation (based on Faker de-identified) and real data import (Excel/CSV)
- **SimPy Simulation Engine**: Discrete event simulation for patient flow through the entire process
- **Multi-Dimensional Gantt Charts**: Parallel visualization of patient flow, nurse workload, and equipment occupancy
- **Bottleneck Analysis**: Automatically identifies waiting times and bottleneck resources at each stage
- **Multi-Scenario Comparison**: Supports comparative analysis of multiple configuration scenarios
- **Streamlit Dashboard**: Web interface for interactive analysis
- **CLI Tool**: Command-line batch queries and report generation

## Tech Stack

- Python 3.10+
- SimPy (Discrete Event Simulation)
- Plotly (Gantt Chart Visualization)
- Streamlit (Web Dashboard)
- Click (CLI Framework)
- Pandas/NumPy (Data Processing)
- Faker (Simulated Data Generation)

## Quick Start

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Run Simulation

```bash
# Run simulation with default configuration
python -m emergency_rescue_sim simulate --patients 50

# Use YAML configuration file
python -m emergency_rescue_sim simulate --config data/default_config.yaml

# Generate Gantt chart
python -m emergency_rescue_sim gantt --type multi

# Run bottleneck analysis
python -m emergency_rescue_sim analyze

# Generate complete report
python -m emergency_rescue_sim report
```

### Start Web Dashboard

```bash
streamlit run src/emergency_rescue_sim/dashboard.py
```

## Project Structure

```
emergency-rescue-sim/
├── README.md
├── requirements.txt
├── buymeacoffee.png
├── .gitignore
├── data/                    # Sample data and configuration
├── src/emergency_rescue_sim/
│   ├── __init__.py
│   ├── __main__.py
│   ├── config.py           # Configuration management
│   ├── models.py           # Data models
│   ├── data_loader.py      # Data loading/generation
│   ├── engine.py           # SimPy simulation engine
│   ├── reports.py          # Gantt chart and report generation
│   ├── cli.py              # CLI commands
│   └── dashboard.py        # Streamlit dashboard
└── tests/                   # Unit tests
```

## Usage Examples

### CLI Simulation

```bash
# Basic simulation
python -m emergency_rescue_sim simulate --beds 5 --nurses 8 --patients 100

# Multi-scenario comparison
python -m emergency_rescue_sim compare --scenario-file data/sample_scenarios.yaml
```

### Sample Data

The project provides sample data and pre-configured scenarios for direct use in demonstrations and testing:

#### Sample Patient Data

`data/sample_patients.csv` contains 50 simulated patient records with fields:
- `patient_id`: Patient ID
- `arrival_time`: Arrival time
- `triage_time`: Triage time (minutes)
- `treatment_time`: Treatment time (minutes)
- `examination_time`: Examination time (minutes)
- `transfer_time`: Transfer time (minutes)
- `priority`: Priority (1=critical, 2=urgent, 3=routine, 4=minor)

#### Regenerate Sample Data

```bash
cd data
python generate_sample_data.py --n-patients 100 --seed 123
```

Parameters:
- `--n-patients / -n`: Number of patients (default 50)
- `--seed / -s`: Random seed (default 42)
- `--arrival-rate / -a`: Average arrival interval in minutes (default 2.0)

#### Default Configuration

`data/default_config.yaml` contains standard resource configuration:
- Beds: 3
- Nurses: 5
- Equipment: 4 ECG monitors, 2 ventilators, 2 defibrillators, 6 infusion pumps
- Simulation patients: 50

#### Predefined Comparison Scenarios

`data/sample_scenarios.yaml` contains three predefined scenarios:

| Scenario | Beds | Nurses | ECG Monitors | Ventilators | Defibrillators | Infusion Pumps |
|----------|------|--------|--------------|-------------|----------------|----------------|
| Conservative | 2 | 3 | 2 | 1 | 1 | 2 |
| Standard | 3 | 5 | 4 | 2 | 2 | 6 |
| Expanded | 5 | 8 | 6 | 3 | 3 | 10 |

Using comparison scenarios:
```bash
python -m emergency_rescue_sim compare --scenario-file data/sample_scenarios.yaml --runs-per-scenario 3
```

### Python API

```python
from emergency_rescue_sim import EmergencySimulationEngine, load_config

# Load configuration
config = load_config('data/default_config.yaml')

# Run simulation
engine = EmergencySimulationEngine(config)
result = engine.run_simulation(n_patients=50)

# Get results
print(f"Average stay time: {result.get_avg_stay_time()}")
print(f"Bottleneck stage: {result.get_bottleneck()}")
```

## Development

### Run Tests

```bash
pytest tests/ -v
```

### Code Lint

```bash
ruff check src/
```

## License

MIT License
