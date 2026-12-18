"""Concatenate MATLAB sound banks in playback order."""

import os
from pathlib import Path
from tempfile import NamedTemporaryFile


def merge_sound_files(paths, output):
    import numpy as np
    from scipy.io import loadmat, savemat

    output = Path(output)
    if len(paths) < 2:
        raise ValueError("Select at least two MAT files.")
    if output.suffix.lower() != ".mat":
        raise ValueError("Choose a .mat output file.")
    if output.exists() and any(output.samefile(path) for path in paths):
        raise ValueError("Choose an output different from the input files.")

    sounds = []
    ranges = []
    metadata = {}
    for path in paths:
        try:
            data = loadmat(path)
            bank = data.pop("Sound", None)
            if not isinstance(bank, np.ndarray) or not bank.size or bank.ndim != 2:
                raise ValueError("Expected a nonempty Sound cell array or numeric matrix.")
            first = len(sounds) + 1
            if bank.dtype == object:
                entries = bank.flat
            elif 1 in bank.shape:
                entries = [bank]
            else:
                entries = bank.T
            for entry in entries:
                if (not isinstance(entry, np.ndarray) or entry.dtype.kind not in "iuf"
                        or not entry.size or entry.squeeze().ndim > 1):
                    raise ValueError(f"Invalid waveform at sound ID {len(sounds) + 2 - first}.")
                sounds.append(entry)
            ranges.append((first, len(sounds)))
            count = len(sounds) - first + 1
            for key, values in data.items():
                if key.startswith("__"):
                    continue
                parts = metadata.setdefault(key, [])
                if (isinstance(values, np.ndarray) and values.size == count
                        and values.squeeze().ndim <= 1 and values.dtype.kind in "iufO"):
                    parts.append(values.reshape(1, -1))
        except Exception as exc:
            raise ValueError(f"{path}\n{exc}") from exc

    cells = np.empty((1, len(sounds)), dtype=object)
    for i, waveform in enumerate(sounds):
        cells[0, i] = waveform
    result = {"Sound": cells}
    for key, parts in metadata.items():
        if len(parts) == len(paths):
            result[key] = np.concatenate(parts, axis=1)

    with NamedTemporaryFile(dir=output.parent, delete=False) as handle:
        temp = Path(handle.name)
    try:
        savemat(str(temp), result, appendmat=False)
        os.replace(temp, output)
    finally:
        temp.unlink(missing_ok=True)
    return ranges, sorted(metadata.keys() - result.keys())
