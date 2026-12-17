#!/usr/bin/env python3
"""Population statistics and plots across all experiment trials of a drug.

Python port of ``neuropharmacology_population.m``.

The input Excel file contains one sheet per experiment trial for a given
drug, in the same format as for ``neuropharmacology_trials.py``. Every
electrode of every trial is pooled, and the mean and standard error of the
mean are computed at each sampling time for peak power, peak frequency and
area under curve.

Outputs:
    <output_xl_file_name>.xlsx, sheet <drug>_pop : population time series
        (Ref Time, means, s.e.m) and the number of slices and animals
    <drug file>_population.png : all three parameters, with 95% error bars
    <drug file>_population_peak_power.png, _peak_freq.png, _auc.png

With ``population_stats=False`` the population values are instead read back
from an earlier population Excel file and only plotted.

Usage::

    python neuropharmacology_population.py --file NBQX --drug NBQX
    python neuropharmacology_population.py --file NBQX --drug NBQX --norm

Author: Pradeep Dheerendra, School of Neurology, Institute of Neuroscience,
Newcastle University, Newcastle-upon-Tyne, UK
(C) Copyright 2014 Newcastle University. Python port 2026.
Released under the GNU GPL v3 (see LICENSE).
"""

import argparse
import os
import time as _time

import numpy as np

from neuropharma_utils import (COL, annotation_box, neuropharma_collate_trials,
                               neuropharma_population_stats, new_population,
                               np_annotate, np_xlswrite_w_header, trial_time_axis,
                               xl_read_numeric, xl_sheet_names, xlswrite)

# number of standard deviations for plotting error bars
N_STDS = 1.96

# number of parameters per recording
NUM_PARAMS = 3

# number of time columns before the parameters in the excel sheet
TIME_COL_OFFSET = 1

PARAMS = ["peak_power", "peak_freq", "auc"]
FILE_SUFFIX = {"peak_power": "_population_peak_power",
               "peak_freq": "_population_peak_freq",
               "auc": "_population_auc"}


def neuropharmacology_population(data_path="data/", out_path="results/",
                                 drug="NBQX", input_xl_file_name="NBQX",
                                 output_xl_file_name="population",
                                 enable_normalization=False, population_stats=True,
                                 draw_plots=True, write_xl_file=True,
                                 xl_file_name="Population - Physostigmine",
                                 overwrite=False, only_sheet=None,
                                 file_extension="png", line_width=1, font_size=8,
                                 col=COL):
    """Compute, save and plot the population statistics for a drug.

    Parameters
    ----------
    data_path : str
        Folder where the data is present.
    out_path : str
        Output folder for the plots and population Excel file.
    drug : str
        Name of the drug; the output sheet is named '<drug>_pop'.
    input_xl_file_name : str
        Excel file of single trials (without .xlsx). Also used to name the
        plots.
    output_xl_file_name : str
        Name of the output population Excel file (without .xlsx).
    enable_normalization : bool
        Normalize each parameter as a percentage of the control reading.
    population_stats : bool
        True: compute the statistics from the single trials. False: read
        them from the population Excel file ``xl_file_name``.
    draw_plots : bool
        Save the plots.
    write_xl_file : bool
        Save the population values as an Excel file.
    xl_file_name : str
        Population Excel file to read when ``population_stats`` is False.
    overwrite : bool
        Allow writing into an existing sheet of the output Excel file.
    only_sheet : str or None
        Only process this sheet; '' for all. Defaults to '' when computing
        statistics and to 'Kainate_pop' when reading population data.
    file_extension, line_width, font_size, col
        Plot settings.

    Returns
    -------
    dict or None
        The population results, with keys 'peak_power', 'peak_freq', 'auc'
        (each a dict with 'time', 'mean', 'se'), 'n_slices' and 'n_animals'.
    """
    if only_sheet is None:
        only_sheet = "" if population_stats else "Kainate_pop"

    # check sanity of user defined flags
    if population_stats and not draw_plots and not write_xl_file:
        print("Error: No outputs requested. Exiting.. ")
        return None
    if not population_stats and write_xl_file:
        # do not output excel file when reading the final result from excel
        print("Warning: Outputs file disabled.")
        write_xl_file = False
    if not population_stats and not draw_plots:
        print("Error: No plots requested. Exiting.. ")
        return None
    print(" ")

    os.makedirs(out_path, exist_ok=True)

    # ---------------- process input excel file ----------------
    name = input_xl_file_name if population_stats else xl_file_name
    input_file_name = os.path.join(data_path, name + ".xlsx")
    if not os.path.isfile(input_file_name):
        print("Error: Input file " + input_file_name + " does not exists")
        print(" ")
        return None

    list_of_sheets = xl_sheet_names(input_file_name)
    if list_of_sheets is None:
        print("Error: " + input_file_name + " is not a valid input file")
        print(" ")
        return None
    print("Sheets present in " + input_file_name + " :")
    print(list_of_sheets)

    if not list_of_sheets:
        print("Not sheets to process")
        print(" ")
        return None

    pop = {p: {} for p in PARAMS}

    if population_stats:
        # ---------- compute statistics from single trials ----------
        n_slices = 0
        n_animals = 0
        final_sheets = ["Trials"]
        collated = {p: new_population() for p in PARAMS}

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

            num_electrodes = (data.shape[1] - TIME_COL_OFFSET) // NUM_PARAMS
            for electrode in range(num_electrodes):
                for p, param in enumerate(PARAMS):
                    values = data[:, TIME_COL_OFFSET + electrode * NUM_PARAMS + p]
                    if enable_normalization:
                        values = values / values[0] * 100
                    # combine current trial into population data
                    collated[param] = neuropharma_collate_trials(
                        collated[param], time, values)
                n_slices += 1

            final_sheets.append(sheet_name)
            n_animals += 1

        # compute statistical results
        for param in PARAMS:
            pop[param]["time"] = np.array(collated[param]["time"], dtype=np.float32)
            pop[param]["mean"], pop[param]["se"] = neuropharma_population_stats(
                collated[param]["reading"])
    else:
        # ---------- read population data from excel ----------
        found = False
        for sheet_name in list_of_sheets:
            if only_sheet not in ("", sheet_name):
                continue
            print("Processing sheet: " + sheet_name)
            data = xl_read_numeric(input_file_name, sheet_name)
            if data.size == 0:
                print("No data")
                continue

            # reference time (mins), then mean and s.e.m of each parameter
            for p, param in enumerate(PARAMS):
                pop[param]["time"] = data[1:, 0]
                pop[param]["mean"] = data[1:, 1 + p]
                pop[param]["se"] = data[1:, 4 + p]

            # n values for this population
            n_slices = data[0, 8]
            n_animals = data[1, 8]

            # do not continue to process the sheets after a hit
            found = True
            break
        if not found:
            print("Error: sheet '%s' not found in %s" % (only_sheet, input_file_name))
            return None

    # ---------------- save the population results as excel file -----------
    if write_xl_file:
        tic = _time.perf_counter()
        output_file_name = os.path.join(out_path, output_xl_file_name + ".xlsx")
        sheet_name = drug + "_pop"

        # write reference time data
        status, _ = np_xlswrite_w_header(output_file_name, "Ref Time",
                                         pop["peak_power"]["time"], "A",
                                         sheet_name, overwrite)
        if not status:
            print("Error: Write operation failed")
            print(" ")
            return None

        try:
            # population data headers and values
            xlswrite(output_file_name,
                     [["Mean Peak Power", "Mean Peak Freq", "Mean AUC",
                       "s.e.m Peak Power", "s.e.m Peak Freq", "s.e.m AUC"]],
                     sheet_name, "B1")
            xlswrite(output_file_name,
                     np.column_stack([pop[p]["mean"] for p in PARAMS]
                                     + [pop[p]["se"] for p in PARAMS]),
                     sheet_name, "B2")
            # n values for slices and animals
            xlswrite(output_file_name,
                     [["N Slices", n_slices], ["N Animals", n_animals]],
                     sheet_name, "H1")
        except Exception as err:
            print("Error: Write operation failed")
            print(err)
            print(" ")
            return None

        print(" ")
        print('Population data saved in folder: "' + out_path + '"')
        print("Elapsed time is %.6f seconds." % (_time.perf_counter() - tic))

    # ---------------- plots ----------------
    if draw_plots:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        norm_suffix = "_norm" if enable_normalization else ""

        def errorbar(ax, param, p):
            ax.errorbar(pop[param]["time"], pop[param]["mean"],
                        yerr=N_STDS * np.asarray(pop[param]["se"]), fmt="x-",
                        color=col[p], linewidth=line_width, capsize=5)

        def pad_x(ax):
            # keep the end markers and error bar caps inside the axes
            x0, x1 = ax.get_xlim()
            pad = 0.01 * (x1 - x0)
            ax.set_xlim(x0 - pad, x1 + pad)

        # combined figure of all parameters
        hfig_all, axes = plt.subplots(NUM_PARAMS, 1, figsize=(8, 6))

        for p, param in enumerate(PARAMS):
            # subplot in the combined figure
            ax = axes[p]
            errorbar(ax, param, p)
            np_annotate(ax, enable_normalization, param, font_size)
            pad_x(ax)
            ax.set_xlabel("Time (mins)", fontsize=font_size)

            # separate figure for this parameter
            hfig, ax1 = plt.subplots(figsize=(8, 6))
            errorbar(ax1, param, p)
            ax1.set_title("Effect of " + input_xl_file_name)
            np_annotate(ax1, enable_normalization, param, font_size)
            pad_x(ax1)
            ax1.set_xlabel("Time (mins)", fontsize=font_size)
            out_file_name = os.path.join(
                out_path, input_xl_file_name + FILE_SUFFIX[param] + norm_suffix)
            hfig.savefig(out_file_name + "." + file_extension, dpi=150)
            plt.close(hfig)

        # save combined population plot
        hfig_all.subplots_adjust(top=0.92, hspace=0.45)
        annotation_box(hfig_all, [.3, .95, .3, .04], input_xl_file_name, font_size + 2)
        annotation_box(hfig_all, [.6, .95, .3, .03],
                       "N (slices) = %g;  N (animals) = %g" % (n_slices, n_animals),
                       font_size - 1)
        out_file_name = os.path.join(
            out_path, input_xl_file_name + "_population" + norm_suffix)
        hfig_all.savefig(out_file_name + "." + file_extension, dpi=150)
        plt.close(hfig_all)

        print(" ")
        print('Output plots saved in folder: "' + out_path + '"')

    # display only if population data was computed from single trials
    if population_stats:
        print("Num of slices: %d" % n_slices)
        print("Num of animals: %d" % n_animals)

    print("Done")

    result = dict(pop)
    result["n_slices"] = n_slices
    result["n_animals"] = n_animals
    return result


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Population statistics and plots across trials of a drug.")
    p.add_argument("--data-path", default="data/", help="folder with the data")
    p.add_argument("--out-path", default="results/", help="output folder")
    p.add_argument("--drug", default="NBQX", help="drug name (output sheet name)")
    p.add_argument("--file", default="NBQX",
                   help="Excel file of single trials, without .xlsx")
    p.add_argument("--out-file", default="population",
                   help="output population Excel file name, without .xlsx")
    p.add_argument("--norm", action="store_true",
                   help="normalize w.r.t the control (first) reading")
    p.add_argument("--from-population-file", metavar="NAME", default=None,
                   help="plot population data read from this Excel file "
                        "(without .xlsx) instead of computing it")
    p.add_argument("--sheet", default=None,
                   help="only process this sheet (needed with --from-population-file)")
    p.add_argument("--no-plots", action="store_true", help="do not save plots")
    p.add_argument("--no-xl", action="store_true", help="do not write the Excel file")
    p.add_argument("--overwrite", action="store_true",
                   help="allow writing into an existing output sheet")
    a = p.parse_args(argv)

    from_file = a.from_population_file is not None
    neuropharmacology_population(
        data_path=a.data_path, out_path=a.out_path, drug=a.drug,
        input_xl_file_name=a.file, output_xl_file_name=a.out_file,
        enable_normalization=a.norm, population_stats=not from_file,
        draw_plots=not a.no_plots, write_xl_file=not a.no_xl,
        xl_file_name=a.from_population_file if from_file else "",
        overwrite=a.overwrite, only_sheet=a.sheet)


if __name__ == "__main__":
    main()
