import queue
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np
from scipy.io import savemat

import protocol_generator as pg
from pyBEHAVIOR_v9 import BehaviorAcquisitionApp
from test_dmts_protocol_generator import GeneratorHarness, Variable


class PassiveTests(unittest.TestCase):
    def test_v9_overview_plots_gui_reward_delay_from_sound_onset(self):
        rows = [
            {"trial": 1, "TrialType": "1 Passive", "trigger_time_s": "1", "trial_end_s": "4"},
            {"trial": 2, "TrialType": "1 Passive", "trigger_time_s": "5", "trial_end_s": "8"},
        ]
        app = SimpleNamespace(
            running=True, passive_reward_probability=0.5, trigger_output_on_crossing=Variable(True),
            get_reward_pulse_s=lambda: 0.04, passive_lick_recorded_through_s=None,
            passive_lick_onsets=[], full_trigger_pulses=[(2.6, 2.64)],
            active_trial_start_s=None, active_response_end_s=None, active_high_start_s=None,
            start_trial_state_interval=Mock(),
        )
        app.align_trial_to_stimulus = BehaviorAcquisitionApp.align_trial_to_stimulus.__get__(app)
        for row, onset, delay in zip(rows, (1.5, 6), (0.5, 1.5)):
            app.get_active_trial_row = lambda row=row: row
            app.passive_reward_delay_s = delay
            BehaviorAcquisitionApp.start_passive_sound(app, {"started_at": onset}, {"origin": 0})

        canvas = Mock()
        BehaviorAcquisitionApp._draw_passive_lick_panel(app, canvas, rows, 0, 600, 100, 160)
        markers = [call.args for call in canvas.create_line.call_args_list if call.kwargs.get("fill") == "#d97904"]
        np.testing.assert_allclose(markers, [(150, 100, 150, 130), (250, 130, 250, 160)])

    def test_passive_reward_records_hardware_start_instead_of_scheduled_time(self):
        valve = Mock()
        app = SimpleNamespace(
            get_reward_pulse_s=lambda side: 0.04, record_trigger_pulse=Mock(),
            reward_task=valve, connections={"left_reward_output": "port2/line6"},
            acq_start_perf=10, plot_queue=queue.Queue(), reward_pulse_count=0,
        )
        with patch("time.perf_counter", return_value=14.125), patch("time.sleep"):
            end = BehaviorAcquisitionApp.send_output_pulse(
                app, from_worker=True, start_s=4, record_actual_start=True,
            )
        app.record_trigger_pulse.assert_called_once_with(0.04, start_s=4.125)
        self.assertAlmostEqual(end, 4.165)
        self.assertEqual([call.args for call in valve.write.call_args_list], [(True,), (False,)])

    def test_overview_raster_aligns_licks_and_rewards_to_each_trial(self):
        app = SimpleNamespace(passive_lick_onsets=[], passive_lick_high=False,
                              passive_lick_recorded_through_s=None,
                              full_trigger_pulses=[(1.55, 1.59)])
        track = BehaviorAcquisitionApp.track_passive_lick_onsets.__get__(app)
        track([0.9, 1.0, 1.1, 1.2], [0, 0, 0.6, 0.8])
        track([1.3, 1.4, 2.0, 2.5, 3.9], [0.8, 0, 0.5, 0.8, 0])
        track([4.1, 4.2, 5.0, 6.0], [1, 1, 0, 0])
        canvas = Mock()
        rows = [
            {"trial": 2, "TrialType": "1 Passive", "trigger_time_s": "1", "trial_end_s": "2",
             "sound_onset_s": 1.0, "reward_target_s": 1.5},
            {"trial": 3, "TrialType": "1 Passive", "trigger_time_s": "4", "trial_end_s": "6",
             "sound_onset_s": 4.0, "reward_target_s": 5.0},
        ]
        BehaviorAcquisitionApp._draw_passive_lick_panel(app, canvas, rows, 0, 500, 100, 160)
        licks = [call.args for call in canvas.create_line.call_args_list if call.kwargs.get("fill") == "#222222"]
        rewards = [call.args for call in canvas.create_line.call_args_list if call.kwargs.get("fill") == "#d97904"]
        np.testing.assert_allclose(licks, [(10, 100, 10, 130), (10, 130, 10, 160)])
        np.testing.assert_allclose(rewards, [(50, 100, 50, 130), (100, 130, 100, 160)])
        shaded = [call.args for call in canvas.create_rectangle.call_args_list if call.kwargs.get("fill") == "#eeeeee"]
        self.assertEqual(shaded, [(100, 100, 500, 130), (200, 130, 500, 160)])
        self.assertEqual(app.passive_lick_onsets, [1.1, 2.5, 4.1])

    def test_passive_cell_jobs_and_loopback_strip_keep_distinct_markers(self):
        for sound_ids in ((2,), (2, 3, 4)):
            with self.subTest(sound_ids=sound_ids):
                worker = Mock()
                app = SimpleNamespace(
                    plot_canvas=Mock(), is_passive_task=lambda: True, _audio_requests={},
                    connections={"speaker_output": "ao0", "stim_trigger_output": "port0/line7",
                                 "stim_trigger_input": "ai4", "device": "Dev1"},
                    device=Variable("Dev1"), simulation_mode=Variable(False), acq_start_perf=0,
                    get_sound_by_id=lambda sound_id: np.ones(sound_id), get_sound_level_gain=lambda: 1,
                    digital_stim_trigger=Mock(), _ensure_audio_worker=lambda: worker,
                )
                edges = [(-0.2, True), (-0.1, False)]
                for onset, sound_id in enumerate(sound_ids):
                    BehaviorAcquisitionApp.queue_passive_sound(app, sound_id)
                    job = worker.submit.call_args.args[0]
                    self.assertEqual(app._audio_requests[job.token]["passive_sound_id"], sound_id)
                    job.marker()
                    edges.extend(((onset + 0.1, True), (onset + 0.2, False)))
                self.assertEqual(app.digital_stim_trigger.call_count, len(sound_ids))
                BehaviorAcquisitionApp.draw_stim_trigger_strip(app, edges, 0, 4, 20, 400, 180)
                points = np.array(app.plot_canvas.create_line.call_args.args).reshape(-1, 2)
                self.assertEqual(np.count_nonzero(np.diff(points[:, 1]) < 0), len(sound_ids))
                self.assertIn("StimTrigger copy ai4", app.plot_canvas.create_text.call_args.kwargs["text"])

    def test_soundcopy_plot_keeps_both_peaks_in_one_screen_column(self):
        canvas = Mock()
        app = SimpleNamespace(plot_canvas=canvas, connections={"sound_copy_input": "ai2"})
        times = np.arange(10_000) / 1000
        samples = np.zeros(times.size)
        samples[135] = -3
        samples[139] = 4
        BehaviorAcquisitionApp.draw_soundcopy_strip(app, times, samples, 0, 10, 42, 1000, 200)
        self.assertEqual(canvas.create_line.call_count, 2)
        envelope = np.array(canvas.create_line.call_args.args).reshape(-1, 4)
        self.assertEqual(len(envelope), 1000)
        np.testing.assert_allclose(envelope[13], [55.5, 216, 55.5, 260])
        self.assertIn("SoundCopy ai2", canvas.create_text.call_args.kwargs["text"])

    def test_waveform_preview_uses_selected_ids_and_timing(self):
        app = GeneratorHarness()
        app._passive_bank_cache = None
        app.summary_var = Mock()
        app.load_passive_preview_bank = pg.ProtocolGenerator.load_passive_preview_bank.__get__(app)
        app.canvas = Mock()
        app.canvas.winfo_width.return_value = 489
        app.canvas.winfo_height.return_value = 400
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "preview.mat"
            cells = np.empty(3, dtype=object)
            cells[0] = np.full(100, 8.0)
            cells[1] = np.linspace(-1, 1, pg.SAMPLE_RATE // 4)
            cells[2] = np.linspace(-2, 2, pg.SAMPLE_RATE // 2)
            savemat(path, {"Sound": cells})
            for key, value in {
                "Sound_filename": str(path), "PassiveStartSeq": "2", "PassiveEndSeq": "3",
                "PassiveSoundSequenceMode": "Cell range",
                "PassiveSounddelay_s": "0.5", "PassiveSoundGap_s": "0.25",
                "PassiveITI_s": "1", "PassiveITIrandMax_s": "0.5",
                "PassiveRewardDelay_s": "1.75", "PassiveRewardduration_ms": "250",
                "PassiveRewardGo": "0.5",
            }.items():
                app.variables[key].set(value)
            pg.ProtocolGenerator.draw_passive_preview(app)
            labels = [call.kwargs["text"] for call in app.canvas.create_text.call_args_list]
            self.assertIn("2 V", labels)
            self.assertNotIn("8 V", labels)
            self.assertIn("2", labels)
            self.assertIn("3", labels)
            for label in ("ITI", "Sound", "Reward valve", "Trial start"):
                self.assertIn(label, labels)
            onsets = [call.args[0] for call in app.canvas.create_line.call_args_list
                      if call.kwargs.get("dash") == (2, 4)]
            expected_scale = (465 - 100) / 4
            trial_x = 100 + 1.5 * expected_scale
            np.testing.assert_allclose(onsets, [trial_x + 0.5 * expected_scale, trial_x + expected_scale])
            random_iti, fixed_iti, pulse = app.canvas.create_rectangle.call_args_list
            self.assertAlmostEqual(random_iti.args[2] - random_iti.args[0], 0.5 * expected_scale)
            self.assertAlmostEqual(fixed_iti.args[2], trial_x)
            self.assertAlmostEqual(pulse.args[0], trial_x + 2.25 * expected_scale)
            self.assertAlmostEqual(pulse.args[2], 465)
            self.assertGreater(pulse.args[1], fixed_iti.args[3])
            self.assertIn("Reward 50% at sound + 1.75 s (250 ms)", app.summary_var.set.call_args.args[0])
            app.canvas.reset_mock()
            app.variables["PassiveRewardGo"].set("0")
            pg.ProtocolGenerator.draw_passive_preview(app)
            self.assertEqual(app.canvas.create_rectangle.call_count, 2)
            self.assertIn("Reward off", app.summary_var.set.call_args.args[0])

    def test_mat_sound_bank_and_missing_id(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bank.mat"
            cells = np.empty(2, dtype=object)
            cells[0] = np.array([0.1, 0.2])
            cells[1] = np.array([0.3, 0.4, 0.5])
            for bank, expected in ((cells, cells[1]), (np.array([[1, 2], [3, 4]]), [2, 4])):
                with self.subTest(bank=bank):
                    savemat(path, {"Sound": bank})
                    app = SimpleNamespace(
                        sound_file=Mock(), sound_loaded=False, log=Mock(),
                        is_passive_task=lambda: True,
                    )
                    app.sound_file.get.return_value = str(path)
                    app.load_sound_file = BehaviorAcquisitionApp.load_sound_file.__get__(app)
                    read_sound = BehaviorAcquisitionApp.get_sound_by_id.__get__(app)
                    np.testing.assert_array_equal(read_sound(2), expected)
                    self.assertIsNone(read_sound(3))

    def test_protocol_round_trip(self):
        app = GeneratorHarness()
        app.active_behavior = lambda: "Passive"
        app.variables["TriggerTypeDropDown"].set("IRFork")
        for field, value in {
            "Sound_filename": "bank.mat", "PassiveStartSeq": "2",
            "PassiveEndSeq": "4", "PassiveITI_s": "3", "PassiveSoundGap_s": "0.75",
            "PassiveSoundSequenceMode": "Cell range",
            "PassiveSounddelay_s": "0.25", "PassiveRewardDelay_s": "0.375",
            "PassiveRewardGo": "0.8",
        }.items():
            app.variables[field].set(value)
        self.assertEqual(app.validate(), [])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "passive.dat"
            app.save(path)
            settings = pg.read_dat(path)
            self.assertEqual(settings["TaskType"], "Passive")
            self.assertEqual(settings["TriggerTypeDropDown"], "Lick")
            self.assertEqual(settings["StartSeq"], "2")
            self.assertEqual(settings["EndSeq"], "4")
            self.assertEqual(settings["SoundSequenceMode"], "Cell range")
            self.assertEqual(settings["ITI_s"], "3")
            self.assertEqual(settings["Sounddelay_s"], "0.25")
            self.assertEqual(settings["RewardDelay_s"], "0.375")
            self.assertEqual(settings["RewardGo"], "0.8")
            self.assertEqual(settings["PassiveSoundGap_s"], "0.75")
            self.assertNotIn("RewardGoProb", settings)
            app.variables["PassiveStartSeq"].set("5")
            self.assertTrue(app.validate())
            app.load(path)
            self.assertEqual(app.variables["PassiveStartSeq"].get(), "2")
            self.assertEqual(app.variables["PassiveSoundGap_s"].get(), "0.75")
            for gap in ("-1", "nan", "inf"):
                app.variables["PassiveSoundGap_s"].set(gap)
                self.assertTrue(app.validate())
            app.variables["PassiveSoundGap_s"].set("0")
            self.assertEqual(app.validate(), [])
            path.write_text(path.read_text().replace("PassiveSoundGap_s=0.75\n", "")
                            .replace("SoundSequenceMode=Cell range\n", ""))
            app.load(path)
            self.assertEqual(app.variables["PassiveSoundGap_s"].get(), "0.5")
            self.assertEqual(app.variables["PassiveSoundSequenceMode"].get(), "Cell range")

    def test_single_cell_defaults_and_ignores_range_fields(self):
        app = GeneratorHarness()
        app.active_behavior = lambda: "Passive"
        self.assertEqual(app.variables["PassiveSoundSequenceMode"].get(), "Single cell")
        self.assertEqual(app.variables["LeverSoundSequenceMode"].get(), "Cell range")
        app.variables["Sound_filename"].set("bank.mat")
        app.variables["PassiveStartSeq"].set("12")
        app.variables["PassiveEndSeq"].set("")
        app.variables["PassiveSoundGap_s"].set("")
        self.assertEqual(app.validate(), [])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "single.dat"
            app.save(path)
            settings = pg.read_dat(path)
            self.assertEqual(settings["SoundSequenceMode"], "Single cell")
            self.assertEqual(settings["StartSeq"], "12")
            self.assertEqual(settings["EndSeq"], "12")
            self.assertEqual((settings["GoWeight"], settings["NoGoWeight"]), ("1", "0"))

    def test_selecting_passive_sets_weights_and_restores_them_on_exit(self):
        passive = Variable(False)
        weights = Variable("0.4 0.6 0")
        app = SimpleNamespace(
            is_passive_task=passive.get, sequence_weights=weights, trigger_type=Mock(),
            sound_sequence_mode=Mock(), trigger_selector=Mock(),
            update_task_parameter_visibility=Mock(), update_trial_duration=Mock(),
            update_behavior_readouts=Mock(),
        )
        change_task = BehaviorAcquisitionApp.on_task_type_changed.__get__(app)
        passive.set(True)
        change_task()
        self.assertEqual(weights.get(), "1 0")
        change_task()
        passive.set(False)
        change_task()
        self.assertEqual(weights.get(), "0.4 0.6 0")

    def test_started_event_schedules_reward_from_actual_first_sound(self):
        row = {}
        app = SimpleNamespace(
            running=True, active_trial_index=None, active_trial_end_s=None, active_high_start_s=None,
            next_trial_allowed_time_s=2.0, passive_sound_range=(2, 4), passive_sound_gap_s=0.75,
            passive_sound_delay_s=0.25, passive_reward_delay_s=0.375, passive_reward_probability=1.0,
            trial_index=0, max_trials=None, parse_int=Mock(return_value=1),
            draw_trial_iti_s=Mock(return_value=3.0), create_trial=Mock(),
            start_active_trial=Mock(), make_trial_stimulus=Mock(), get_active_trial_row=lambda: row,
            start_trial_state_interval=Mock(),
            set_trial_end_time=Mock(), end_trial_state_interval=Mock(), write_trial_log=Mock(),
            clear_active_trial=Mock(), plot_queue=queue.Queue(),
            queue_passive_sound=Mock(), send_output_pulse=Mock(return_value=None), record_sound_output=Mock(),
            trigger_output_on_crossing=Mock(get=lambda: True), simulation_mode=Mock(get=lambda: False),
            get_reward_pulse_s=lambda: 0.05, get_current_trigger_threshold=lambda: 1.0,
        )
        def start_trial(start, iti, *, start_state):
            self.assertFalse(start_state)
            app.trial_index += 1
            app.active_trial_index = app.trial_index
            app.active_trial_start_s = start
            app.active_trial_base_iti_s = iti
            row["trigger_time_s"] = start

        app.start_active_trial.side_effect = start_trial
        app.align_trial_to_stimulus = BehaviorAcquisitionApp.align_trial_to_stimulus.__get__(app)
        app.clear_active_trial.side_effect = lambda: setattr(app, "active_trial_index", None)
        app.finish_passive_trial = BehaviorAcquisitionApp.finish_passive_trial.__get__(app)
        app.start_passive_sound = BehaviorAcquisitionApp.start_passive_sound.__get__(app)
        app.complete_passive_sound = BehaviorAcquisitionApp.complete_passive_sound.__get__(app)
        app._audio_worker = SimpleNamespace(events=queue.Queue(), busy=False)
        app._audio_requests = {}
        sample = BehaviorAcquisitionApp.check_passive_sample.__get__(app)
        process_audio = BehaviorAcquisitionApp._process_audio_events.__get__(app)

        def audio_event(kind, sound_id, onset, duration=0.5):
            token = str(sound_id)
            app._audio_requests[token] = {
                "passive_sound_id": sound_id, "origin": 10,
                "job": SimpleNamespace(signal=np.zeros(int(duration * 100)), rate=100),
            }
            app._audio_worker.events.put({
                "kind": kind, "token": token, "started_at": 10 + onset, "status": "completed",
            })
            process_audio()

        for timestamp in (0, 1.99, 2, 2.24):
            sample(timestamp)
        app.queue_passive_sound.assert_not_called()
        sample(2.25)
        app.queue_passive_sound.assert_called_once_with(2)
        sample(2.49)
        app.send_output_pulse.assert_not_called()
        audio_event("started", 2, 2.5)
        app.start_trial_state_interval.assert_called_once_with(2.5)
        sample(2.874)
        app.send_output_pulse.assert_not_called()
        sample(2.875)
        self.assertTrue(app.passive_sound_pending)
        app.send_output_pulse.assert_called_once_with(from_worker=True, start_s=2.875, record_actual_start=True)
        audio_event("finished", 2, 2.5)
        for sound_id, onset in [(3, 3.75), (4, 5)]:
            sample(onset)
            audio_event("started", sound_id, onset)
            sample(onset + 0.375)
            audio_event("finished", sound_id, onset)
        sample(5.5)
        sample(8.5)
        self.assertEqual(app.send_output_pulse.call_count, 1)
        self.assertEqual([call.args[0] for call in app.queue_passive_sound.call_args_list], [2, 3, 4])
        self.assertEqual(row, {"ResultType": "Passive", "trigger_time_s": 2, "trial_start_s": 2.5,
                               "sound_onset_s": 2.5, "reward_target_s": 2.875})
        app.set_trial_end_time.assert_called_once_with(row, 5.5)
        app.create_trial.assert_called_once()
        self.assertEqual(app.next_trial_allowed_time_s, 8.5)
