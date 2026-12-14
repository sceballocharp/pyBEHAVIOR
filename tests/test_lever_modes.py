"""Hardware-free checks of the actual runtime methods, without importing NI/Tk GUI dependencies."""
import ast
import os
import math
import random
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from types import MethodType, SimpleNamespace
import unittest
from unittest.mock import Mock, mock_open, patch

from protocol_generator import PASSIVE_KEYS
from gui_validation import validate_setting

ROOT = Path(__file__).resolve().parents[1]


def load_methods(filename, names):
    source = (ROOT / filename).read_text(encoding="utf-8")
    compile(source, filename, "exec")
    tree = ast.parse(source)
    nodes = [node for node in ast.walk(tree)
             if isinstance(node, ast.FunctionDef) and node.name in names]
    namespace = {"os": os, "math": math, "APP_DIR": str(ROOT), "PASSIVE_KEYS": PASSIVE_KEYS,
                 "validate_setting": validate_setting}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), filename, "exec"), namespace)
    return namespace


class Var:
    def __init__(self, value="1"):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


NAMES = {
    "check_lever_trigger_sample", "evaluate_active_lever_trial",
    "finish_active_lever_trial", "is_lever_release_success",
    "is_lever_bonus_release", "apply_imported_parameters",
    "select_lever_release_mode",
}
RUNTIME = load_methods("pyBEHAVIOR_v9.py", NAMES)


class LeverHarness:
    def __init__(self, mode):
        self.lever_require_release = Var(mode == "bonus")
        self.lever_bonus_pulses = Var("3")
        self.lever_req_rel_window = Var(mode == "window")
        self.active_high_start_s = 0.0
        self.active_trial_start_s = 0.0
        self.active_trial_index = 1
        self.active_lever_low_start_s = None
        self.active_lever_cutoff_s = None
        self.dmts_nonmatch_fa_noise = Var(False)
        self.next_trial_allowed_time_s = 4
        self.active_lever_release_armed = False
        self.irfork_was_high = True
        self.row = {"trial": 1, "HIT": 0, "MISS": 0}
        self.rewards = []
        self.plot_queue = Mock()
        self.reward_decided = False

    def __getattr__(self, name):
        if name.startswith("is_"):
            return lambda: name == "is_lever_task"
        if name.startswith(("update_", "write_", "store_", "end_", "play_", "apply_trial_", "set_trial_")) or name == "log":
            return Mock()
        value = Var()
        setattr(self, name, value)
        return value

    def get_active_trial_row(self):
        return self.row

    def get_lever_hold_time_s(self):
        return 1.0

    def get_lever_release_window_s(self):
        return 0.25

    def get_lever_release_debounce_s(self):
        return 0.05

    def parse_int(self, var, default):
        return int(var.get())

    def maybe_send_go_reward(self, row, hold_s, start_s=None, reward_count=1, bonus_release=False):
        if not self.reward_decided:
            self.rewards.append(reward_count)
            self.reward_decided = True

    def clear_active_trial(self):
        self.active_trial_index = None

    def release(self, when):
        self.check_lever_trigger_sample(when, 0, 1)
        self.check_lever_trigger_sample(when + 0.051, 0, 1)


for name in NAMES:
    setattr(LeverHarness, name, RUNTIME[name])


class LeverModeTests(unittest.TestCase):
    def test_reward_test_flag_is_captured_in_trial_log(self):
        methods = load_methods("pyBEHAVIOR_v9.py", {"create_trial"})
        methods["datetime"] = datetime
        app = Mock()
        app.trial_index = 0
        app.braincodec_sequence_loaded = False
        app.is_dmts_task.return_value = False
        app.is_tac_task.return_value = False
        app.parse_float.return_value = 1000
        app.trial_rows, app.parameter_rows = [], []
        params = defaultdict(lambda: "0", LeverRewardTestTrials=1)
        app.get_current_parameters.return_value = params
        methods["create_trial"](app, 10, 0, 1, 1, trial_type_id=2, trial_type="Lever-Test")
        params["LeverRewardTestTrials"] = 0
        self.assertEqual(app.trial_rows[0]["lever_reward_test_trials"], 1)
        self.assertEqual(app.parameter_rows[0]["LeverRewardTestTrials"], 1)
        methods["create_trial"](app, 10, 2, 1, 1, trial_type_id=2, trial_type="Lever-Test")
        self.assertEqual(app.trial_rows[1]["lever_reward_test_trials"], 0)

    def test_enabled_test_trials_follow_go_reward_rules(self):
        methods = load_methods("pyBEHAVIOR_v9.py", {"maybe_send_go_reward", "get_classic_go_reward_delay_s", "get_reward_output_side"})
        methods["random"] = SimpleNamespace(random=lambda: 0.75)
        for mode, release, probability, output, pulses in [
            ("simple", 1.5, 1, True, 1), ("simple", 1.5, 0.5, True, 0),
            ("window", 1.1, 1, True, 1), ("window", 1.1, 0.5, True, 0),
            ("window", 1.5, 1, True, 0), ("bonus", 0.74, 1, True, 0),
            ("bonus", 1.0, 0, True, 3), ("bonus", 1.5, 0.5, True, 0),
            ("bonus", 1.5, 1, True, 1), ("bonus", 1.0, 1, False, 0),
        ]:
            with self.subTest(mode=mode, release=release, probability=probability, output=output):
                app = LeverHarness(mode)
                app.row.update(TrialType="2 Lever-Test", lever_reward_test_trials=1)
                app.lever_reward_test_trials = Var(False)  # Live edit cannot change this trial.
                app.active_reward_decided = False
                app.reward_go = Var(probability)
                app.trigger_output_on_crossing = Var(output)
                app.parse_float = lambda var, default: float(var.get())
                app.send_reward_pulses = Mock()
                for name in ("maybe_send_go_reward", "get_classic_go_reward_delay_s", "get_reward_output_side"):
                    setattr(app, name, MethodType(methods[name], app))
                app.evaluate_active_lever_trial(min(1.0, release - 0.001))
                app.release(release)
                self.assertEqual([c.args[0] for c in app.send_reward_pulses.call_args_list], [pulses] if pulses else [])

    def test_single_cell_plays_only_the_selected_go_or_test_cell(self):
        methods = load_methods("pyBEHAVIOR_v9.py", {"start_active_lever_trial", "play_next_lever_sound"})
        for sound_id, trial_type, cutoff in [(4, "1 Lever-GO", 2), (10, "2 Lever-Test", None)]:
            with self.subTest(trial_type=trial_type):
                app = LeverHarness("bonus")
                app.row.update(sound_id=sound_id, TrialType=trial_type)
                app.sound_sequence_mode = Var("Single cell")
                app.start_trial_state_interval = Mock()
                app.play_sound_on_crossing = Var(True)
                app.play_loaded_sound = Mock(return_value=2)
                methods["start_active_lever_trial"](app, 0, 1)
                for when in (0, 2, 3):
                    methods["play_next_lever_sound"](app, when)
                app.play_loaded_sound.assert_called_once_with(
                    sound_id=sound_id, from_worker=True, start_s=0, stim_trigger=True,
                )
                self.assertEqual(app.active_lever_cutoff_s, cutoff)

    def test_lever_weighted_selection_and_trial_sound_snapshot(self):
        methods = load_methods("pyBEHAVIOR_v9.py", {"choose_lever_trial", "start_active_lever_trial", "play_next_lever_sound"})
        rng = random.Random(123)
        methods.update(math=math, random=rng)
        app = LeverHarness("bonus")
        app.lever_go_sound_id, app.lever_test_sound_id = Var("1"), Var("10")
        app.lever_go_weight, app.lever_test_weight = Var("0.8"), Var("0.2")
        app.parse_float = lambda v, default: float(v.get())
        app.parse_int = lambda v, default: int(v.get())
        choose = lambda: methods["choose_lever_trial"](app)
        draws = [choose() for _ in range(10000)]
        self.assertEqual(set(draws), {(1, 1, "Lever-GO"), (10, 2, "Lever-Test")})
        self.assertTrue(1800 < sum(d[1] == 2 for d in draws) < 2200)
        for go, test, expected in [(1, 0, 1), (0, 1, 10), (0, 0, 1), (-1, 1, 1), (float("nan"), 1, 1)]:
            app.lever_go_weight.set(go)
            app.lever_test_weight.set(test)
            self.assertEqual(choose()[0], expected)
        app.row["sound_id"] = 10
        app.row["TrialType"] = "2 Lever-Test"
        app.start_trial_state_interval = Mock()
        methods["start_active_lever_trial"](app, 0, 1)
        app.lever_test_sound_id.set(30)  # Active trial keeps its selected sound.
        app.play_sound_on_crossing = Var(True)
        app.lever_sound_gap_s = 0.5
        app.play_loaded_sound = Mock(return_value=0.1)
        for when in (0, 0.6, 1.2):
            methods["play_next_lever_sound"](app, when)
        self.assertEqual([c.kwargs["sound_id"] for c in app.play_loaded_sound.call_args_list], [10, 11, 12])
        self.assertTrue(all(c.kwargs["stim_trigger"] for c in app.play_loaded_sound.call_args_list))

    def test_test_trials_never_reward_in_any_mode(self):
        methods = load_methods("pyBEHAVIOR_v9.py", {"maybe_send_go_reward"})
        for mode, release in [("simple", 1.5), ("window", 1.1), ("bonus", 1.0), ("bonus", 1.5)]:
            with self.subTest(mode=mode, release=release):
                app = LeverHarness(mode)
                app.row["TrialType"] = "2 Lever-Test"
                app.active_reward_decided = False
                app.send_reward_pulses = Mock()
                app.maybe_send_go_reward = MethodType(methods["maybe_send_go_reward"], app)
                app.evaluate_active_lever_trial(min(1.0, release - 0.001))
                app.release(release)
                self.assertEqual(app.row["HIT"], 1)
                self.assertTrue(app.active_reward_decided)
                app.send_reward_pulses.assert_not_called()

    def test_go_sequence_cutoff_uses_inclusive_final_clip_end(self):
        methods = load_methods("pyBEHAVIOR_v9.py", {"start_active_lever_trial", "play_next_lever_sound"})
        for release, expected_hit in [(None, 0), (2.199, 1), (2.2, 1), (2.201, 0)]:
            with self.subTest(release=release):
                app = LeverHarness("bonus")
                app.row.update(sound_id=4, TrialType="1 Lever-GO")
                app.lever_end_sound_id = Var(6)
                app.parse_int = lambda v, default: int(v.get())
                app.start_trial_state_interval = Mock()
                methods["start_active_lever_trial"](app, 0, 1)
                app.lever_end_sound_id.set(99)
                app.play_sound_on_crossing = Var(True)
                app.lever_sound_gap_s = 0.5
                app.play_loaded_sound = Mock(return_value=0.2)
                app.play_next_lever_sound = MethodType(methods["play_next_lever_sound"], app)
                for when in (0, 1, 2):
                    app.check_lever_trigger_sample(when, 2, 1)
                self.assertEqual([c.kwargs["sound_id"] for c in app.play_loaded_sound.call_args_list], [4, 5, 6])
                self.assertEqual(app.active_lever_cutoff_s, 2.2)
                self.assertIsNone(app.active_lever_next_sound_time_s)
                self.assertEqual(app.rewards, [])
                if release is None:
                    app.check_lever_trigger_sample(2.2, 2, 1)
                    app.release(3)
                else:
                    app.release(release)
                self.assertEqual(app.row["HIT"], expected_hit)
                self.assertEqual(app.row["MISS"], 1 - expected_hit)
                self.assertEqual(app.rewards, [1] if expected_hit else [])
                self.assertIsNone(app.active_trial_index)

    def test_cutoff_preserves_hold_only_hit_and_rejects_unconfirmed_release(self):
        for mode, expected_hit in [("simple", 1), ("bonus", 0)]:
            with self.subTest(mode=mode):
                app = LeverHarness(mode)
                app.active_lever_cutoff_s = 1.2
                app.check_lever_trigger_sample(1.0, 2, 1)
                app.check_lever_trigger_sample(1.19, 0, 1)
                app.check_lever_trigger_sample(1.21, 2, 1)
                self.assertEqual(app.row["HIT"], expected_hit)
                self.assertEqual(app.rewards, [1] if expected_hit else [])
                self.assertIsNone(app.active_trial_index)

    def test_no_release_noise_plays_only_for_enabled_cutoff_miss(self):
        for enabled, mode, release, should_play in [
            (True, "bonus", None, True),
            (False, "bonus", None, False),
            (True, "bonus", 1.49, False),
            (True, "simple", None, False),
        ]:
            with self.subTest(enabled=enabled, mode=mode, release=release):
                app = LeverHarness(mode)
                app.dmts_nonmatch_fa_noise.set(enabled)
                app.active_lever_cutoff_s = 1.5
                app.play_fa_noise = Mock(return_value=0.6)
                app._last_fa_noise_playback = {"path": "noise.wav", "gain": 1.25, "repeats": 3}
                app.check_lever_trigger_sample(1.0, 2, 1)
                if release is None:
                    app.check_lever_trigger_sample(1.5, 2, 1)
                    app.check_lever_trigger_sample(1.6, 2, 1)
                else:
                    app.release(release)
                if should_play:
                    app.play_fa_noise.assert_called_once_with(from_worker=True, start_s=1.5)
                    self.assertEqual(app.row["punishment_sound_repeats"], 3)
                else:
                    app.play_fa_noise.assert_not_called()

    def test_legacy_import_clears_test_settings(self):
        app = LeverHarness("bonus")
        app.lever_test_weight = Var("1")
        app.lever_reward_test_trials = Var("1")
        app.generate_sequence = Mock()
        app.apply_imported_parameters({"TaskType": "Lever", "GoSoundId": "3"})
        self.assertEqual(app.lever_test_weight.get(), "0")
        self.assertEqual(app.lever_reward_test_trials.get(), "0")
        self.assertEqual(app.lever_go_weight.get(), "1")
        self.assertEqual(app.lever_test_sound_id.get(), "10")
        self.assertEqual(app.lever_go_sound_id.get(), "3")
        self.assertEqual(app.lever_end_sound_id.get(), "6")
        app.apply_imported_parameters({"TaskType": "Lever", "GoSoundId": "2",
                                       "StartSeq": "4", "EndSeq": "8",
                                       "LeverTestSoundId": "12", "LeverGoWeight": "0.8", "LeverTestWeight": "0.2", "LeverRewardTestTrials": "1"})
        self.assertEqual(app.lever_go_sound_id.get(), "4")
        self.assertEqual(app.lever_end_sound_id.get(), "8")
        self.assertEqual(app.lever_reward_test_trials.get(), "1")
        self.assertEqual(app.lever_test_weight.get(), "0.2")
        self.assertEqual(app.lever_test_sound_id.get(), "12")

    def test_generator_exports_lever_selection(self):
        methods = load_methods("protocol_generator.py", {"write_dat"})
        values = {"LeverGoSoundId": "1", "EndSeq": "6", "LeverTestSoundId": "10", "LeverGoWeight": "0.8", "LeverTestWeight": "0.2", "LeverRewardTestTrials": "1"}
        parameters = [SimpleNamespace(key=k, default=v) for k, v in values.items()]
        with patch("builtins.open", mock_open()) as output, patch("os.makedirs"):
            methods["write_dat"]("check.dat", values, parameters)
            written = "".join(c.args[0] for c in output().write.call_args_list)
        self.assertEqual(written, "StartSeq=1\nEndSeq=6\nLeverTestSoundId=10\nLeverGoWeight=0.8\nLeverTestWeight=0.2\nLeverRewardTestTrials=1\n")

    def test_bonus_probability_and_other_modes(self):
        methods = load_methods("pyBEHAVIOR_v9.py", {
            "maybe_send_go_reward", "get_classic_go_reward_delay_s", "get_reward_output_side",
        })
        methods["random"] = SimpleNamespace(random=lambda: 0.75)
        cases = [
            # mode, release time, RewardGo, output enabled, expected pulses
            ("bonus", 0.75, 0.5, True, 3),
            ("bonus", 1.25, 0.5, True, 3),
            ("bonus", 1.0, 0, True, 3),
            ("bonus", 1.0, 0, True, 1, 1),
            ("bonus", 1.0, 0, True, 5, 5),
            ("bonus", 1.5, 0, True, 0, 5),
            ("bonus", 1.5, 0.5, True, 0),
            ("bonus", 1.5, 0.8, True, 1),
            ("bonus", 1.5, 0, True, 0),
            ("bonus", 1.0, 0.5, False, 0),
            ("bonus", 0.74, 1, True, 0),
            ("simple", 1.5, 0.5, True, 0),
            ("simple", 1.5, 1, True, 1),
            ("window", 1.1, 0.5, True, 0),
            ("window", 1.1, 1, True, 1),
        ]
        for mode, release, probability, enabled, pulses, *bonus_pulses in cases:
            with self.subTest(mode=mode, release=release, probability=probability, enabled=enabled, bonus_pulses=bonus_pulses):
                app = LeverHarness(mode)
                app.row["TrialType"] = "Lever"
                app.active_reward_decided = False
                app.reward_go = Var(probability)
                app.trigger_output_on_crossing = Var(enabled)
                app.parse_float = lambda var, default: float(var.get())
                app.send_reward_pulses = Mock()
                for name in ("maybe_send_go_reward", "get_classic_go_reward_delay_s", "get_reward_output_side"):
                    setattr(app, name, MethodType(methods[name], app))
                app.evaluate_active_lever_trial(min(1.0, release - 0.001))
                if bonus_pulses:
                    app.lever_bonus_pulses.set(str(bonus_pulses[0]))
                app.release(release)
                self.assertEqual(app.row["HIT"], int(release >= 0.75))
                if pulses:
                    app.send_reward_pulses.assert_called_once()
                    self.assertEqual(app.send_reward_pulses.call_args.args[0], pulses)
                    self.assertEqual(app.send_reward_pulses.call_args.kwargs["reward_side"], "left")
                else:
                    app.send_reward_pulses.assert_not_called()

    def test_window_boundaries_and_single_reward(self):
        for release, hit in [(0.99, False), (1.0, True), (1.1, True), (1.25, True), (1.26, False), (3, False)]:
            with self.subTest(release=release):
                app = LeverHarness("window")
                app.evaluate_active_lever_trial(release - 0.001)
                self.assertEqual(app.rewards, [])
                app.release(release)
                self.assertEqual(app.row["HIT"], int(hit))
                self.assertEqual(app.row["MISS"], int(not hit))
                self.assertEqual(app.rewards, [1] if hit else [])
                self.assertIsNone(app.active_trial_index)

    def test_confirmation_after_window_and_brief_dip(self):
        app = LeverHarness("window")
        app.release(1.24)  # Confirmed at 1.291, but release began inside window.
        self.assertEqual(app.row["HIT"], 1)
        app = LeverHarness("window")
        app.check_lever_trigger_sample(0.8, 0, 1)
        app.check_lever_trigger_sample(0.82, 2, 1)
        self.assertEqual(app.active_trial_index, 1)
        app.release(1.1)
        self.assertEqual(app.row["HIT"], 1)

    def test_existing_modes(self):
        for mode, release, hit, rewards in [
            ("simple", 0.9, 0, []), ("simple", 1.5, 1, [1]),
            ("bonus", 0.74, 0, []), ("bonus", 0.75, 1, [3]),
            ("bonus", 1.25, 1, [3]), ("bonus", 1.5, 1, [1]),
        ]:
            with self.subTest(mode=mode, release=release):
                app = LeverHarness(mode)
                app.evaluate_active_lever_trial(min(1.0, release - 0.001))
                self.assertEqual(app.rewards, [1] if mode == "simple" and release >= 1 else [])
                app.release(release)
                self.assertEqual(app.row["HIT"], hit)
                self.assertEqual(app.rewards, rewards)

    def test_import_compatibility_and_conflicts(self):
        for params, bonus, window in [
            ({"LeverRequireRelease": "1"}, "1", "0"),
            ({"LeverRequireRelease": "1", "LeverReqRelBonus": "0"}, "0", "0"),
            ({"LeverReqRelBonus": "1", "LeverReqRelWindow": "1"}, "0", "1"),
            ({"LeverReqRelWindow": "1", "LeverReqRelBonus": "1"}, "0", "1"),
        ]:
            app = LeverHarness("window")
            app.apply_imported_parameters(params)
            self.assertEqual(app.lever_require_release.get(), bonus)
            self.assertEqual(app.lever_req_rel_window.get(), window)

    def test_gui_selection(self):
        app = LeverHarness("bonus")
        app.lever_req_rel_window.set(True)
        app.select_lever_release_mode("window")
        self.assertFalse(app.lever_require_release.get())
        app.lever_require_release.set(True)
        app.select_lever_release_mode("bonus")
        self.assertFalse(app.lever_req_rel_window.get())

    def test_generator_import_and_export(self):
        g = load_methods("protocol_generator.py", {"load_dat", "alias_for_loaded_key", "write_dat", "sync_lever_release_mode"})
        g["filedialog"] = SimpleNamespace(askopenfilename=lambda **kwargs: "check.dat")
        for values, expected in [
            ({"LeverRequireRelease": "1"}, ("1", "0")),
            ({"LeverReqRelBonus": "1", "LeverReqRelWindow": "1"}, ("0", "1")),
            ({"LeverReqRelWindow": "1", "LeverReqRelBonus": "1"}, ("0", "1")),
        ]:
            app = Mock()
            app.variables = {"LeverReqRelBonus": Var("0"), "LeverReqRelWindow": Var("1")}
            app.alias_for_loaded_key = lambda *args: g["alias_for_loaded_key"](app, *args)
            g["read_dat"] = lambda path: dict(TaskType="Lever", **values)
            g["load_dat"](app)
            self.assertEqual(tuple(v.get() for v in app.variables.values()), expected)
        app.variables["LeverReqRelBonus"].set("1")
        g["sync_lever_release_mode"](app, "LeverReqRelBonus")
        self.assertEqual(app.variables["LeverReqRelWindow"].get(), "0")
        with patch("builtins.open", mock_open()) as output, patch("os.makedirs"):
            g["write_dat"]("check.dat", {"LeverReqRelWindow": "1"}, [SimpleNamespace(key="LeverReqRelWindow", default="0")])
            output().write.assert_called_once_with("LeverReqRelWindow=1\n")


if __name__ == "__main__":
    unittest.main()
