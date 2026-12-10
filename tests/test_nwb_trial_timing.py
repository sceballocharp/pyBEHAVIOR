"""Exercise the acquisition NWB save path with a real PyNWB round trip."""
from datetime import datetime, timezone
from pathlib import Path
from queue import Queue
import re
import tempfile
from types import MethodType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import h5py
from hdmf.common import DynamicTable, VectorData
import numpy as np
from pynwb import NWBFile, NWBHDF5IO, TimeSeries, validate
from pynwb.epoch import TimeIntervals
from pynwb.file import Subject

from test_lever_modes import Var, load_methods


class NWBTrialTimingTests(unittest.TestCase):
    def test_playback_start_callback_anchors_both_nwb_traces(self):
        names = {"play_loaded_sound", "nwb_contract_trial_anchor_s",
                 "build_contract_trial_type_trace", "build_contract_sound_traces"}
        methods = load_methods("pyBEHAVIOR_v9.py", names)
        methods.update(np=np, nidaqmx=object())
        row = {"trigger_time_s": "1.0", "sound_id": 3, "sound_onset_s": None}
        app = SimpleNamespace(
            acq_start_perf=10, simulation_mode=Var(False), plot_queue=Queue(),
            get_sound_by_id=lambda sound_id: np.ones(1920), get_sound_level_gain=lambda: 1.0,
            record_sound_output=Mock(), get_active_trial_row=lambda: row,
            play_sound_on_ni=Mock(side_effect=lambda signal, rate, **kwargs: kwargs["on_start"]()),
        )
        app.nwb_contract_trial_anchor_s = MethodType(methods["nwb_contract_trial_anchor_s"], app)
        with patch("time.perf_counter", return_value=12.25):
            methods["play_loaded_sound"](app, from_worker=True, sound_id=3, start_s=1.0)
        self.assertEqual(row["sound_onset_s"], 2.25)
        self.assertEqual(app.record_sound_output.call_args.kwargs["start_s"], 2.25)
        values, rate, sound_id = app.record_sound_output.call_args.args
        epochs = [{"start_s": row["sound_onset_s"], "values": values, "fs": rate, "sound_id": sound_id}]
        _, which_sound = methods["build_contract_sound_traces"](app, 4000, 1000, epochs)
        marker = methods["build_contract_trial_type_trace"](app, 4000, 1000, [row], epochs)
        self.assertEqual(np.flatnonzero(which_sound)[0], 2250)
        np.testing.assert_array_equal(np.flatnonzero(marker), [round(2.25 / 0.1)])

    def test_round_trip_preserves_compatibility_paths_and_timing(self):
        names = {
            "save_nwb", "safe_filename_component", "add_nwb_contract_tables",
            "add_nwb_trial_columns", "nwb_optional_trial_time", "get_nwb_contract_trial_rows",
            "nwb_contract_trial_anchor_s", "build_contract_trial_type_trace",
            "validate_nwb_contract_hdf5", "decode_hdf5_string",
        }
        methods = load_methods("pyBEHAVIOR_v9.py", names)
        methods.update(
            h5py=h5py, np=np, re=re, datetime=datetime, timezone=timezone, NWBFile=NWBFile,
            NWBHDF5IO=NWBHDF5IO, TimeSeries=TimeSeries, TimeIntervals=TimeIntervals,
            Subject=Subject, DynamicTable=DynamicTable, VectorData=VectorData, validate=validate,
        )
        complete = {
            "trial": 7, "trigger_time_s": "0.000000", "crossing_duration_s": "1.123456",
            "trial_start_s": 0.05, "sound_onset_s": 0.05,
            "trial_end_s": "1.173456", "punishment_sound_file": "noise.wav",
            "punishment_sound_gain": 0.25, "punishment_sound_repeats": 3,
            "punishment_sound_duration_s": 1.5, "punishment_sound_start_s": 2.7,
            "punishment_sound_end_s": 4.2, "punishment_sound_status": "completed",
        }
        incomplete = {"trial": 8, "trigger_time_s": "2.000000", "trial_end_s": None}
        signal = np.arange(5000, dtype=float)
        parameters = [("literal", "001"), ("Unicode", "été")]
        for rows in ([complete, incomplete], []):
            with self.subTest(rows=len(rows)), tempfile.TemporaryDirectory() as folder:
                messages = []
                app = SimpleNamespace(
                    nwb_saving=False, exp_folder=folder, log=messages.append,
                    user_name=Var("User"), mouse_id=Var("99"), project_name=Var("DMTS"),
                    acq_start_wall_time=1700000000.0, trial_rows=rows,
                    get_behavior_signal_binary_path=lambda: "BehaviorSignal.bin",
                    read_binary_double_trace=lambda path: signal,
                    read_rate_from_parameters=lambda path: 1000.0,
                    get_optional_binary_trace=lambda name, count: None,
                    build_trigger_trace=lambda count, rate: np.zeros(count),
                    build_contract_sound_epochs=lambda count, rate: [],
                    build_contract_sound_traces=lambda count, rate, epochs: (
                        np.zeros(count), np.zeros(count, dtype=int)),
                    get_recorded_soundcopy_trace=lambda count: signal * 2,
                    nwb_contract_hmcf=lambda row: "Hit" if row is complete else "",
                    nwb_contract_trial_type=lambda row: 1,
                    build_nwb_contract_parameters=lambda rate, count: parameters,
                )
                for name in names:
                    setattr(app, name, MethodType(methods[name], app))
                self.assertTrue(app.save_nwb(silent=True), messages)
                path, = Path(folder).glob("*.nwb")
                self.assertEqual(validate(path=str(path)), [])
                with NWBHDF5IO(str(path), "r", load_namespaces=True) as io:
                    nwb = io.read()
                    trials = nwb.trials.to_dataframe()
                    self.assertEqual(list(trials.index), [7] if rows else [])
                    self.assertEqual(nwb.session_start_time.timestamp(), 1700000000.0)
                    self.assertEqual(nwb.subject.subject_id, "99")
                    params = nwb.acquisition["Parameters"].to_dataframe()
                    self.assertEqual(list(zip(params["key"], params["value"])), parameters)
                    np.testing.assert_array_equal(nwb.acquisition["BehaviorSignal"].data[:], signal)
                    np.testing.assert_array_equal(nwb.stimulus["SoundCopy"].data[:], signal * 2)
                    self.assertEqual(nwb.stimulus["SoundCopy"].rate, 1000.0)
                    if rows:
                        self.assertEqual(trials.loc[7, "start_time"], 0.05)
                        self.assertEqual(trials.loc[7, "trigger_time_s"], 0.0)
                        self.assertEqual(trials.loc[7, "stop_time"], 1.173456)
                        self.assertEqual(trials.loc[7, "crossing_duration_s"], 1.123456)
                        self.assertEqual(trials.loc[7, "punishment_sound_end_s"], 4.2)
                        self.assertEqual(trials.loc[7, "punishment_sound_file"], "noise.wav")
                        skipped = nwb.scratch["TrialsWithoutIntervals"].to_dataframe()
                        self.assertEqual(skipped.loc[8, "trigger_time_s"], 2.0)
                        self.assertTrue(np.isnan(skipped.loc[8, "trial_end_s"]))
                with h5py.File(path) as h5:
                    self.assertEqual(h5["acquisition/Parameters/value"].asstr()[:].tolist(),
                                     ["001", "été"])
                    self.assertIn("intervals/trials/HMCF", h5)


if __name__ == "__main__":
    unittest.main()
