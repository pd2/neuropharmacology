"""Helper functions for the neuropharmacology analysis scripts.

Python port of the MATLAB helpers:

    neuropharma_stability.m        -> neuropharma_stability()
    neuropharma_collate_trials.m   -> neuropharma_collate_trials()
    neuropharma_population_stats.m -> neuropharma_population_stats()
    np_xlswrite_w_header.m         -> np_xlswrite_w_header()
    np_annotate.m                  -> np_annotate()

plus Excel reading / writing equivalents of MATLAB's xlsfinfo, xlsread and
xlswrite, built on openpyxl.

Author: Pradeep Dheerendra, School of Neurology, Institute of Neuroscience,
Newcastle University, Newcastle-upon-Tyne, UK
(C) Copyright 2014 Newcastle University. Python port 2026.
Released under the GNU GPL v3 (see LICENSE).
"""

import datetime
import os
import re

import numpy as np
import openpyxl
from openpyxl.utils import column_index_from_string

# colours for: Peak power, peak freq, AUC
COL = [(1, 0, 0),      # red
       (0, 0.75, 0),   # dark green
       (0, 0, 1)]      # blue

# y-axis labels for each parameter: (without normalization, with normalization)
YLABELS = {
    "peak_power": (r"Peak power ($\mu$V$^2$/Hz)", "Normalized Peak power %"),
    "peak_freq": ("Peak Frequency (Hz)", "Normalized Peak Frequency %"),
    "auc": (r"AUC ($\mu$V$^2$/Hz*kHz)", "Normalized AUC %"),
}

_EXCEL_EPOCH = datetime.datetime(1899, 12, 30)


# ---------------------------------------------------------------------------
# Excel input / output
# ---------------------------------------------------------------------------
def xl_sheet_names(file_name):
    """List the sheets of an Excel file (like MATLAB's xlsfinfo).

    Returns None if the file is not a valid Excel file.
    """
    try:
        wb = openpyxl.load_workbook(file_name, read_only=True)
    except Exception:
        return None
    names = wb.sheetnames
    wb.close()
    return names


def _cell_to_number(value):
    """Convert a cell value to the number Excel stores (NaN for text/empty)."""
    if value is None or isinstance(value, (bool, str)):
        return np.nan
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, datetime.datetime):
        return (value - _EXCEL_EPOCH).total_seconds() / 86400
    if isinstance(value, datetime.date):
        return float((value - _EXCEL_EPOCH.date()).days)
    if isinstance(value, datetime.time):
        return (value.hour * 3600 + value.minute * 60 + value.second
                + value.microsecond / 1e6) / 86400
    if isinstance(value, datetime.timedelta):
        return value.total_seconds() / 86400
    return np.nan


def xl_read_numeric(file_name, sheet_name):
    """Read the numeric data of a sheet (like MATLAB's ``xlsread``).

    Text and empty cells become NaN, and leading/trailing rows and columns
    with no numeric data are removed. Times are returned as fractions of a
    day, as stored by Excel.
    """
    wb = openpyxl.load_workbook(file_name, data_only=True, read_only=True)
    try:
        rows = [[_cell_to_number(v) for v in row]
                for row in wb[sheet_name].iter_rows(values_only=True)]
    finally:
        wb.close()
    if not rows:
        return np.zeros((0, 0))
    width = max(len(r) for r in rows)
    data = np.array([r + [np.nan] * (width - len(r)) for r in rows], dtype=float)

    valid = ~np.isnan(data)
    if not valid.any():
        return np.zeros((0, 0))
    r_idx = np.flatnonzero(valid.any(axis=1))
    c_idx = np.flatnonzero(valid.any(axis=0))
    return data[r_idx[0]:r_idx[-1] + 1, c_idx[0]:c_idx[-1] + 1]


def _to_cell_value(v):
    if isinstance(v, (np.floating, np.integer)):
        v = v.item()
    if isinstance(v, float) and np.isnan(v):
        return None
    return v


def xlswrite(outfile, values, sheet=1, cell="A1"):
    """Write a 2-D block of values into a sheet (like MATLAB's ``xlswrite``).

    The file and sheet are created if needed; other cells and sheets are
    kept. ``sheet`` is a sheet name or a 1-based sheet number.
    """
    if os.path.isfile(outfile):
        wb = openpyxl.load_workbook(outfile)
    else:
        wb = openpyxl.Workbook()
        wb.remove(wb.active)

    if isinstance(sheet, str):
        ws = wb[sheet] if sheet in wb.sheetnames else wb.create_sheet(sheet)
    else:
        while len(wb.sheetnames) < sheet:
            wb.create_sheet("Sheet%d" % (len(wb.sheetnames) + 1))
        ws = wb.worksheets[sheet - 1]

    m = re.fullmatch(r"([A-Za-z]+)(\d+)", cell)
    col0 = column_index_from_string(m.group(1).upper())
    row0 = int(m.group(2))

    values = np.atleast_2d(np.array(values, dtype=object))
    for i, row in enumerate(values):
        for j, v in enumerate(row):
            ws.cell(row=row0 + i, column=col0 + j, value=_to_cell_value(v))
    wb.save(outfile)
    return True


def np_xlswrite_w_header(outfile, header, data, column="A", sheet=1, overwrite=False):
    """Write a header and data down a column of a sheet in an Excel file.

    Returns (status, msg): status is True when done, False on failure.
    Refuses to write into an existing sheet unless ``overwrite`` is set.
    """
    if os.path.isfile(outfile):
        list_of_sheets = xl_sheet_names(outfile)
        if list_of_sheets is None:
            print("Error: " + outfile + " is not a valid excel file")
            print(" ")
            return False, "Not a valid excel file"

        input_sheet = sheet if isinstance(sheet, str) else "Sheet%d" % sheet
        if not overwrite and input_sheet in list_of_sheets:
            print("Error: Overwrite is 0 but sheet exists in " + outfile)
            print(" ")
            return False, 'User flag "overwrite" is 0 but sheet within file exists'

    try:
        xlswrite(outfile, [[header]], sheet, column + "1")
        xlswrite(outfile, np.reshape(data, (-1, 1)), sheet, column + "2")
    except Exception as err:  # e.g. file open in Excel
        print("Error: Write operation failed")
        print(err)
        print(" ")
        return False, str(err)
    return True, ""


# ---------------------------------------------------------------------------
# Data processing
# ---------------------------------------------------------------------------
def trial_time_axis(day_fractions):
    """Elapsed time in minutes from the time-of-day column of a trial sheet.

    Handles overnight runs, and is single precision so that sampling times
    from different trials can be matched exactly.
    """
    interval = np.diff(day_fractions)
    time = 24 * 60 * np.cumsum(np.concatenate([[0], interval]))  # data in days
    time = np.mod(time, 24 * 60)  # overnight runs
    return time.astype(np.float32)


def neuropharma_stability(data, tolerance=0.1, return_range=False):
    """Flag readings where the last three values vary within tolerance.

    For every sample t (from the third onwards) the range over the window
    t-2..t is max/min - 1; the sample is stable when it is within the
    tolerance. With several tolerance limits, the output is a sum of
    2**(limit index) for each limit met, like the minterms of a Karnaugh map.

    Parameters
    ----------
    data : array, shape (time,) or (time, parameters)
    tolerance : float or sequence of float
    return_range : bool
        Also return the range value of each window.

    Returns
    -------
    stable : ndarray (float32), same shape as data
    range_var : ndarray (float32), only if return_range
    """
    data = np.asarray(data, dtype=float)
    squeeze = data.ndim == 1
    if squeeze:
        data = data[:, np.newaxis]
    tolerance = np.atleast_1d(tolerance)

    n_len, n_params = data.shape
    stable = np.zeros((n_len, n_params), dtype=np.float32)
    range_var = np.zeros((n_len, n_params), dtype=np.float32)

    with np.errstate(divide="ignore", invalid="ignore"):
        for param in range(n_params):
            for t in range(2, n_len):
                win = data[t - 2:t + 1, param]
                if np.all(np.isnan(win)):
                    val = np.nan
                else:
                    val = np.nanmax(win) / np.nanmin(win) - 1
                range_var[t, param] = val
                for lmt, tol in enumerate(tolerance):
                    if val <= tol:
                        stable[t, param] += 2 ** lmt

    if squeeze:
        stable, range_var = stable[:, 0], range_var[:, 0]
    return (stable, range_var) if return_range else stable


def new_population():
    """Empty population structure for neuropharma_collate_trials()."""
    return {"time": [], "reading": []}


def neuropharma_collate_trials(population_data, cur_time_list, cur_reading):
    """Combine the readings of one trial into the population data.

    Handles sampling instances missing from some trials, sampling instances
    out of sync across trials (kept in time order), and NaN readings (left
    out of the population).

    Parameters
    ----------
    population_data : dict with 'time' (list) and 'reading' (list of lists)
    cur_time_list : array of sampling times of the current trial
    cur_reading : array of readings of the current trial

    Returns
    -------
    dict : the updated population data
    """
    pop_time = list(population_data["time"])
    pop_reading = [list(r) for r in population_data["reading"]]

    for cur_time, reading in zip(np.asarray(cur_time_list, dtype=np.float32),
                                 np.asarray(cur_reading, dtype=float)):
        if np.isnan(reading):
            continue
        if cur_time in pop_time:
            pop_reading[pop_time.index(cur_time)].append(reading)
        else:
            # insert after the last sampling time that is earlier
            new_indx = sum(1 for t in pop_time if t < cur_time)
            pop_time.insert(new_indx, cur_time)
            pop_reading.insert(new_indx, [reading])

    return {"time": pop_time, "reading": pop_reading}


def neuropharma_population_stats(population_readings):
    """Mean and standard error of the mean at each sampling point.

    Returns (output_avg, output_sem) as arrays.
    """
    n = len(population_readings)
    output_avg = np.zeros(n)
    output_sem = np.zeros(n)
    for num, readings in enumerate(population_readings):
        readings = np.asarray(readings, dtype=float)
        output_avg[num] = np.mean(readings)
        # sample standard deviation; 0 for a single reading, as in MATLAB
        sd = np.std(readings, ddof=1) if len(readings) > 1 else 0.0
        output_sem[num] = sd / np.sqrt(len(readings))
    return output_avg, output_sem


# ---------------------------------------------------------------------------
# Plot helpers
# ---------------------------------------------------------------------------
def np_annotate(ax, enable_normalization, param, font_size):
    """Tight axes, grid on and the y-axis label for a parameter."""
    ax.autoscale(enable=True, axis="both", tight=True)
    ax.grid(True, linestyle=":")
    ax.set_ylabel(YLABELS[param][1 if enable_normalization else 0], fontsize=font_size)


def annotation_box(fig, position, text, font_size):
    """Boxed text at a normalized figure position [x, y, w, h], like MATLAB."""
    from matplotlib.patches import Rectangle
    x, y, w, h = position
    fig.add_artist(Rectangle((x, y), w, h, transform=fig.transFigure,
                             fill=False, edgecolor="k", linewidth=0.8))
    fig.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=font_size)
