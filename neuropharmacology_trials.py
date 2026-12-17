#!/usr/bin/env python3
"""Plot each experiment trial of a drug from its Excel sheet.

Python port of ``neuropharmacology_trials.m``.

The Excel file contains one sheet per experiment trial for a given drug.
Assumptions on the format of the data recorded in each sheet:

- temporal dimension along a column, i.e. number of rows = samples
- 1st column: time of the day when the data was recorded
- other columns: 3 parameters per electrode (peak power, peak frequency,
  area under curve), arranged column wise

One PNG plot is saved per trial, with one column of subplots per electrode.
Readings that are stable (within 10% over the last three readings) are
circled.

Usage::

    python neuropharmacology_trials.py --file NBQX
    python neuropharmacology_trials.py --file NBQX --norm

Author: Pradeep Dheerendra, School of Neurology, Institute of Neuroscience,
Newcastle University, Newcastle-upon-Tyne, UK
(C) Copyright 2014 Newcastle University. Python port 2026.
Released under the GNU GPL v3 (see LICENSE).
"""

import argparse
import os

import numpy as np

from neuropharma_utils import (COL, YLABELS, annotation_box, neuropharma_stability,
                               trial_time_axis, xl_read_numeric, xl_sheet_names)

# number of parameters per recording
NUM_PARAMS = 3

# number of time columns before the parameters in the excel sheet
TIME_COL_OFFSET = 1

# stability tolerance 10%
TOLERANCE = 0.1

PARAMS = ["peak_power", "peak_freq", "auc"]


def neuropharmacology_trials(data_path="data/", out_path="results/",
                             xl_file_name="NBQX", only_sheet="",
                             enable_normalization=False, file_extension="png",
                             line_width=1, font_size=7, col=COL):
    """Save one plot per experiment trial (sheet) of an Excel file.

    Parameters
    ----------
    data_path : str
        Folder where the data is present.
    out_path : str
        Output folder for the plots.
    xl_file_name : str
        Name of the input Excel file, without the .xlsx extension.
    only_sheet : str
        Name of the only sheet to process; '' processes all sheets.
    enable_normalization : bool
        Normalize each parameter as a percentage of the control (first)
        reading.
    file_extension : str
        Plot file type.
    line_width : float
        Width of lines in the plots.
    font_size : float
        Font size for the labels and titles.
    col : list of 3 colours
        Colours for peak power, peak frequency and AUC.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    os.makedirs(out_path, exist_ok=True)

    # ---------------- process excel file ----------------
    input_file_name = os.path.join(data_path, xl_file_name + ".xlsx")
    if not os.path.isfile(input_file_name):
        print("Error: " + input_file_name + " does not exists")
        print(" ")
        return

    list_of_sheets = xl_sheet_names(input_file_name)
    if list_of_sheets is None:
        print("Error: " + input_file_name + " is not a valid input file")
        print(" ")
        return
    print("Sheets present in " + input_file_name + " :")
    print(list_of_sheets)

    if not list_of_sheets:
        print("Nothing to process")
        print(" ")
        return

    # ---------------- perform for each sheet ----------------
    for sheet_name in list_of_sheets:
        if only_sheet not in ("", sheet_name):
            print("Skipping sheet: " + sheet_name)
            continue

        print("Processing sheet: " + sheet_name)
        data = xl_read_numeric(input_file_name, sheet_name)
        if data.size == 0:
            print("No data")
            continue

        # time scale in minutes from the time of day column
        time = trial_time_axis(data[:, 0])

        # number of electrodes in this experiment trial
        num_electrodes = (data.shape[1] - TIME_COL_OFFSET) // NUM_PARAMS

        hfig, axes = plt.subplots(NUM_PARAMS, num_electrodes, figsize=(8, 6),
                                  squeeze=False)

        for electrode in range(num_electrodes):
            for p, param in enumerate(PARAMS):
                ax = axes[p, electrode]

                # extract the parameter values from the excel data
                values = data[:, TIME_COL_OFFSET + electrode * NUM_PARAMS + p].copy()

                # normalize w.r.t control reading
                if enable_normalization:
                    values = values / values[0] * 100

                # stability: readings that are stable are circled
                stable_val = values * neuropharma_stability(values, TOLERANCE)
                mark = stable_val != 0

                ax.plot(time, values, ".-", color=col[p], linewidth=line_width,
                        markersize=4)
                ax.plot(time[mark], stable_val[mark], "o", color=col[p],
                        markerfacecolor="none")

                # annotation of the plot
                ax.autoscale(enable=True, axis="both", tight=True)
                ax.grid(True, linestyle=":")
                if p == 0:
                    ax.set_title("Electrode %d" % (electrode + 1), fontsize=font_size)
                if p == NUM_PARAMS - 1:
                    ax.set_xlabel("Time (in mins)", fontsize=font_size)
                if electrode == 0:
                    ax.set_ylabel(YLABELS[param][1 if enable_normalization else 0],
                                  fontsize=font_size)

        hfig.subplots_adjust(top=0.9, hspace=0.4, wspace=0.35)

        # super title for entire plot
        annotation_box(hfig, [.35, .96, .3, .035], xl_file_name, font_size + 2)

        # save the generated plot
        out_file_name = os.path.join(out_path, xl_file_name + "_" + sheet_name)
        if enable_normalization:
            out_file_name += "_norm"
        hfig.savefig(out_file_name + "." + file_extension, dpi=150)
        plt.close(hfig)

        print("Done")

    print(" ")
    print('Output plots saved in folder: "' + out_path + '"')


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Plot each experiment trial (Excel sheet) of a drug.")
    p.add_argument("--data-path", default="data/", help="folder with the data")
    p.add_argument("--out-path", default="results/", help="output folder")
    p.add_argument("--file", default="NBQX",
                   help="input Excel file name without .xlsx")
    p.add_argument("--sheet", default="", help="only process this sheet")
    p.add_argument("--norm", action="store_true",
                   help="normalize w.r.t the control (first) reading")
    p.add_argument("--ext", default="png", help="plot file type")
    a = p.parse_args(argv)
    neuropharmacology_trials(data_path=a.data_path, out_path=a.out_path,
                             xl_file_name=a.file, only_sheet=a.sheet,
                             enable_normalization=a.norm, file_extension=a.ext)


if __name__ == "__main__":
    main()
