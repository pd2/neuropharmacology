# neuropharmacology
MATLAB and Python scripts process the neuropharmacology results documented in an excel sheet

Each excel file is pertaining to 1 drug and each sheet pertains to 1 experiment trial.

### Inputs:
paths to input and output folders, 
excel file name to process
list of drugs to process

### Author :- 
Pradeep D, Institute of Neuroscience, Newcastle University, Newcastle-upon-Tyne, UK

(C) Copyright 2014 - All rights reserved with Newcastle University



These MATLAB scripts perform the following actions:

read the data from an excel file 
* listing 3 parameters - power, frequency, and area under curve values for each electrode as a time series
* listing population data (mean, s.e.m values) of 3 parameters - power, frequency, and area under curve values

plot the results for each parameter either with or without normalization w.r.t control reading 
* One plot per trial  with all electrodes ? data points are circled if they stabilize as per a set tolerance criteria
* One plot for each parameter at population level
* One plot combining all parameters using population data for each drug

Output an Excel sheet for each drug with 
* population data (mean, s.e.m values) for each parameter as a (reference) time series
* Sample size ? number of slices and number of animals

## Python version

A Python port of the MATLAB scripts is included. It produces the same population values as the MATLAB version (Excel output agrees to within 1e-14) and equivalent plots.

| MATLAB | Python |
| --- | --- |
| `neuropharmacology_wrapper.m` | `neuropharmacology_wrapper.py` |
| `neuropharmacology_trials.m` | `neuropharmacology_trials.py` |
| `neuropharmacology_population.m` | `neuropharmacology_population.py` |
| `neuropharma_stability.m`, `neuropharma_collate_trials.m`, `neuropharma_population_stats.m`, `np_xlswrite_w_header.m`, `np_annotate.m` | `neuropharma_utils.py` |

Excel files are read and written with openpyxl, so Microsoft Excel is not needed.

### Requirements

Python 3.7+ with NumPy, Matplotlib and openpyxl:

```
pip install -r requirements.txt
```

### Usage

Process all drugs on the list (edit the configuration at the top of the file to choose the drugs and outputs):

```
python neuropharmacology_wrapper.py
```

Plot each trial of one drug, with or without normalization w.r.t the control reading:

```
python neuropharmacology_trials.py --file NBQX --out-path results/trials
python neuropharmacology_trials.py --file NBQX --out-path results/trials_norm --norm
```

Population statistics, Excel output and plots for one drug:

```
python neuropharmacology_population.py --file NBQX --drug NBQX --out-path results/population --out-file Population
```

Re-plot population data from an earlier population Excel file:

```
python neuropharmacology_population.py --data-path results --from-population-file Population-NBQX --sheet NBQX_pop --file NBQX --out-path results/population
```

Run any script with `--help` for all options. The functions can also be called from Python, e.g. `neuropharmacology_population(...)` returns the population time series and N values.
