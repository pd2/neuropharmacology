#!/usr/bin/env python3
"""Process the neuropharmacology results of a list of drugs.

Python port of ``neuropharmacology_wrapper.m``.

Each Excel file holds the results of one drug, with one sheet per experiment
trial. For each drug on the list (and its washout file, when present), this
script runs the single-trial plots and / or the population statistics, with
and without normalization.

Usage::

    python neuropharmacology_wrapper.py

Edit the configuration below to choose the drugs and outputs.

Author: Pradeep Dheerendra, School of Neurology, Institute of Neuroscience,
Newcastle University, Newcastle-upon-Tyne, UK
(C) Copyright 2014 Newcastle University. Python port 2026.
Released under the GNU GPL v3 (see LICENSE).
"""

import os

from neuropharma_utils import COL
from neuropharmacology_population import neuropharmacology_population
from neuropharmacology_trials import neuropharmacology_trials

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
# flag to enable plotting of single trials
single_trial = True

# flag to enable plotting of population results
population_stats = False

# whether to perform normalization on the parameters
enable_normalization_flags = [False, True]

# washout plots
washout_flags = [False, True]

# flag to convey whether to plot population figures
draw_plots = False

# flag to convey whether to save population values as excel
write_xl_file = True

# name of the output excel file
output_xl_file = "Population"

# flag to specify whether to overwrite on the output excel file
overwrite = False

# list of drugs to process; each drug's data is in data/<drug>.xlsx
drug_list = [
    "Kainate",
    "Pirenzepine",
    "Physostigmine",
    "Scopolamine",
    "DAP5",
    "Atropine",
    "NBQX",
    "Gabazine",
    "Carbachol",
]

# drugs supported, mapped to the name of their input excel file
supported_drugs = {
    "Carbachol": "Carbachol",
    "Carbachol-peak_10": "Carbachol-peak_10",
    "Gabazine": "Gabazine",
    "NBQX": "NBQX",
    "Atropine": "Atropine",
    "DAP5": "DAP5",
    "Scopolamine": "Scopolamine",
    "Kainate": "Kainate",
    "Physostigmine": "Physostigmine",
    "Pirenzepine": "Pirenzepine",
}

# path to the folder where data is present
data_path = "data/"

# path to output folder
out_path_base = "statistics"

# plot file extension type
file_extension = "png"

# colours for: Peak power, peak freq, AUC
col = COL

# width of line in the plots
line_width = 1

# font size for the figure labels
font_size = 8

# name of the sheet within the excel file to process; '' processes all
only_sheet = ""


def main():
    for drug_name in drug_list:
        if drug_name not in supported_drugs:
            print("Drug: " + drug_name + " not on list")
            continue

        for washout in washout_flags:
            input_xl_file_name = supported_drugs[drug_name]
            drug = drug_name

            if washout:
                input_xl_file_name += " - washout"
                # if the file is not found then ignore (washout not always done)
                if not os.path.isfile(os.path.join(data_path,
                                                   input_xl_file_name + ".xlsx")):
                    continue
                drug += "_washout"

            for enable_normalization in enable_normalization_flags:
                norm_suffix = "_norm" if enable_normalization else ""

                if single_trial:
                    neuropharmacology_trials(
                        data_path=data_path,
                        out_path=os.path.join(out_path_base, "trials" + norm_suffix),
                        xl_file_name=input_xl_file_name, only_sheet=only_sheet,
                        enable_normalization=enable_normalization,
                        file_extension=file_extension, line_width=line_width,
                        font_size=font_size, col=col)

                if population_stats:
                    neuropharmacology_population(
                        data_path=data_path,
                        out_path=os.path.join(out_path_base, "population" + norm_suffix),
                        drug=drug, input_xl_file_name=input_xl_file_name,
                        output_xl_file_name=output_xl_file + norm_suffix,
                        enable_normalization=enable_normalization,
                        population_stats=True, draw_plots=draw_plots,
                        write_xl_file=write_xl_file, overwrite=overwrite,
                        only_sheet=only_sheet, file_extension=file_extension,
                        line_width=line_width, font_size=font_size, col=col)


if __name__ == "__main__":
    main()
