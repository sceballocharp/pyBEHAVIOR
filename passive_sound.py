"""Sound-bank conventions shared by the protocol generator and acquisition."""

SAMPLE_RATE = 192000
PLAYBACK_MODES = ("Single cell", "Cell range")


def protocol_playback_mode(params, *, passive):
    """Keep the range of a Passive protocol saved before playback modes existed."""
    if "SoundSequenceMode" in params:
        return params["SoundSequenceMode"]
    first = params.get("StartSeq", "1")
    if passive and params.get("EndSeq", first) == first:
        return "Single cell"
    return "Cell range"


def get_passive_sound(bank, sound_id):
    """Return one waveform from a MATLAB cell array or a numeric column bank."""
    import numpy as np

    sounds = np.asarray(bank)
    if sound_id < 1:
        raise IndexError(sound_id)
    if sounds.dtype == object:
        selected = sounds.flat[sound_id - 1]
    elif sounds.ndim <= 1 and sound_id == 1:
        selected = sounds
    elif sounds.ndim == 2:
        selected = sounds[:, sound_id - 1]
    else:
        raise IndexError(sound_id)
    return np.asarray(selected, dtype=float).reshape(-1)
