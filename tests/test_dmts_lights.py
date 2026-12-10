import asyncio
import csv
import importlib.util
from pathlib import Path
import queue
import random
import threading
import tempfile
from types import MethodType, SimpleNamespace
import unittest
from unittest.mock import Mock

from test_lever_modes import load_methods
from test_dmts_trial_start import harness

ROOT = Path(__file__).resolve().parents[1]


def load_module(name, filename):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'braincodec' / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


driver = load_module('dmts_driver', 'dmts_driver.py')
client_module = load_module('dmts_client', 'dmts_client.py')
runner = load_module('remote_runner', 'remote_runner.py')


def config():
    return {'device_id': 'H2-190', 'DMTS stimuli': ['STIM1', 'STIM7', 'STIM10'],
            'STIM1': 'P1N8 P2N8', 'STIM7': 'P5N5', 'STIM10': 'P10N1',
            'GO irradiance (mW/mm2)': 2, 'Pulse duration (ms)': 10,
            'Pulse frequency (Hz)': 50, 'Number of pulses': 1}


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.library = driver.DMTSLibrary(config())
        self.state = driver.DMTSPairState(self.library)

    def prepare(self, sample=7, test=10, token='session-1'):
        return self.state.prepare(token, sample, test, self.library.fingerprint)

    def test_two_triggers_and_no_third_presentation(self):
        self.prepare()
        sample = self.state.claim_trigger()
        self.assertEqual(sample[2:], ('sample', 7))
        self.assertIsNone(self.state.claim_trigger())
        self.state.complete(sample)
        test = self.state.claim_trigger()
        self.assertEqual(test[2:], ('test', 10))
        self.state.complete(test)
        self.assertEqual(self.state.snapshot()['phase'], 'idle')
        self.assertEqual(len(self.state.snapshot()['presentations']), 2)
        self.assertIsNone(self.state.claim_trigger())

    def test_reject_unknown_mixed_blank_duplicate_or_pending(self):
        for sample, test in ((2, 7), (0, 7), (7, 0), (1.0, 7)):
            with self.assertRaises(ValueError):
                self.prepare(sample, test)
        self.prepare(0, 0)
        with self.assertRaises(ValueError):
            self.prepare(token='session-2')
        self.state.reset()
        with self.assertRaises(ValueError):
            self.prepare()

    def test_reset_cancels_inflight_completion(self):
        self.prepare()
        claim = self.state.claim_trigger()
        self.state.reset()
        self.prepare(1, 1, 'session-2')
        self.state.complete(claim)
        self.assertEqual(self.state.snapshot()['phase'], 'waiting_sample')
        self.assertEqual(self.state.snapshot()['presentations'], [])

    def test_fingerprint_catches_intensity_and_cable_difference(self):
        changed = config()
        changed['STIM7 irradiance (mW/mm2)'] = 3
        for library in (driver.DMTSLibrary(changed), driver.DMTSLibrary(config(), False)):
            with self.assertRaises(ValueError):
                self.state.prepare('session-1', 7, 10, library.fingerprint)

    def test_invalid_libraries(self):
        for override in ({'DMTS stimuli': ['STIM1', 'STIM1']}, {'STIM7': 'P11N1'},
                         {'Number of pulses': 1.2}, {'Pulse duration (ms)': 1000}):
            with self.subTest(override=override), self.assertRaises(ValueError):
                driver.DMTSLibrary(dict(config(), **override))


class HTTPTests(unittest.TestCase):
    def setUp(self):
        self.library = driver.DMTSLibrary(config())
        self.protocol = driver.DMTSPairState(self.library)
        state = runner.BraincodecRunnerState()
        state.experiment = SimpleNamespace(protocol=self.protocol, stopped=False,
            prepare_pair=lambda p: self.protocol.prepare(p['trial_id'], p['sample_id'],
                                                         p['test_id'], p['fingerprint']),
            reset_pair=self.protocol.reset)
        handler = type('QuietHandler', (runner.BraincodecRequestHandler,),
                       {'runner_state': state, 'log_message': lambda *args: None})
        self.server = runner.ThreadingHTTPServer(('127.0.0.1', 0), handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.client = client_module.DMTSLightClient(
            f'http://127.0.0.1:{self.server.server_port}', self.library)
        self.client.connect()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def finish_pair(self):
        for _ in range(2):
            claim = self.protocol.claim_trigger()
            self.protocol.complete(claim)

    def test_match_nonmatch_and_blank_over_actual_http(self):
        for trial_type in (1, 2, 0):
            pair = self.client.prepare(trial_type)
            if trial_type == 1:
                self.assertEqual(pair['sample_id'], pair['test_id'])
            elif trial_type == 2:
                self.assertNotEqual(pair['sample_id'], pair['test_id'])
            else:
                self.assertEqual((pair['sample_id'], pair['test_id']), (0, 0))
            self.client.require_phase(pair, 'waiting_sample')
            self.finish_pair()
            self.client.require_phase(pair, 'idle')

    def test_missing_trigger_and_reset_are_detected(self):
        pair = self.client.prepare(2)
        with self.assertRaises(RuntimeError):
            self.client.require_phase(pair, 'waiting_test')
        self.client.reset()
        with self.assertRaises(RuntimeError):
            self.client.require_phase(pair, 'waiting_sample')

    def test_late_test_completion_across_multiple_trials(self):
        for _ in range(12):
            pair = self.client.prepare(2)
            self.protocol.complete(self.protocol.claim_trigger())
            test = self.protocol.claim_trigger()
            timer = threading.Timer(0.04, self.protocol.complete, args=(test,))
            timer.start()
            try:
                status = self.client.require_phase(pair, 'idle', completion_timeout=0.5)
                self.assertEqual(status['phase'], 'idle')
                self.assertGreater(status['completion_wait_s'], 0)
            finally:
                timer.join()

    def test_stuck_test_has_bounded_timeout(self):
        pair = self.client.prepare(1)
        self.protocol.complete(self.protocol.claim_trigger())
        self.protocol.claim_trigger()
        with self.assertRaisesRegex(RuntimeError, 'timed out completing presenting_test'):
            self.client.require_phase(pair, 'idle', completion_timeout=0.05)

    def test_missing_test_trigger_still_fails_without_waiting(self):
        pair = self.client.prepare(2)
        self.protocol.complete(self.protocol.claim_trigger())
        with self.assertRaisesRegex(RuntimeError, 'got waiting_test'):
            self.client.require_phase(pair, 'idle', completion_timeout=0.5)

    def test_reset_during_completion_wait_still_fails(self):
        pair = self.client.prepare(2)
        self.protocol.complete(self.protocol.claim_trigger())
        self.protocol.claim_trigger()
        timer = threading.Timer(0.04, self.protocol.reset)
        timer.start()
        try:
            with self.assertRaisesRegex(RuntimeError, 'pair identity changed'):
                self.client.require_phase(pair, 'idle', completion_timeout=0.5)
        finally:
            timer.join()


class DriverLoopTests(unittest.IsolatedAsyncioTestCase):
    async def test_held_high_is_one_trigger_and_stop_clears_pair(self):
        exp = driver.ExpDMTSPatterns.__new__(driver.ExpDMTSPatterns)
        exp.library = driver.DMTSLibrary(config())
        exp.protocol = driver.DMTSPairState(exp.library)
        exp.hardware = SimpleNamespace(trig=[0], stop_=Mock(),
                                       fault_reg_a_buffer=[0], fault_reg_b_buffer=[8],
                                       voltages_buffer=[0] * 20)
        exp.voltage_div = 0.026
        exp._trial_numbers = {}
        exp._csv_lock = threading.Lock()
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        exp.csv_log_file = str(Path(temp.name) / 'session.csv')
        exp.control_panel = SimpleNamespace(set_status=Mock())
        exp._stop_requested = False
        exp.stopped = False
        exp._low_seen = False
        exp._observed_generation = -1
        exp._reset_requested = False
        exp._reset_complete = threading.Event()
        exp._log = Mock()
        presented = []

        async def apply(stimulus):
            presented.append(stimulus)
            exp.hardware.voltages_buffer[:] = [65535 if stimulus else 0] * 20
            await asyncio.sleep(0)
        exp._apply = apply
        task = asyncio.create_task(exp.run())
        try:
            exp.prepare_pair({'trial_id': '1', 'sample_id': 7, 'test_id': 10,
                              'fingerprint': exp.library.fingerprint})
            exp.hardware.trig[0] = 1
            await asyncio.sleep(0.03)
            self.assertEqual(exp.protocol.snapshot()['phase'], 'waiting_test')
            self.assertEqual(presented, [7, 0])
            exp.hardware.trig[0] = 0
            await asyncio.sleep(0.005)
            exp.hardware.trig[0] = 1
            await asyncio.sleep(0.03)
            self.assertEqual(presented, [7, 0, 10, 0])
            self.assertEqual(exp.protocol.snapshot()['phase'], 'idle')
            exp.hardware.trig[0] = 0
            await asyncio.to_thread(exp.reset_pair)
            self.assertIsNone(exp.protocol.snapshot()['pair'])
        finally:
            exp.stop_()
            await task
        exp.hardware.stop_.assert_called()
        with open(exp.csv_log_file, newline='', encoding='utf-8') as handle:
            rows = list(csv.reader(handle))
        self.assertEqual([row[1] for row in rows if row and row[0] == 'Presentation:'],
                         ['sample', 'test'])
        self.assertEqual([row[1] for row in rows if row and row[0] == 'Stimulus:'],
                         ['STIM7', 'STIM10'])
        self.assertEqual([row[1] for row in rows if row and row[0] == 'Trial:'], ['1', '1'])
        for index, row in enumerate(rows):
            if row == ['Measured voltages (V):']:
                self.assertEqual(len(rows[index + 1]), 20)
                self.assertAlmostEqual(float(rows[index + 1][0]), 3.33 / 0.026)


class BehaviorTests(unittest.TestCase):
    def test_led_start_skips_sound_file_but_audio_start_keeps_it(self):
        methods = load_methods('pyBEHAVIOR_v9.py', {'session_requires_sound_file'})
        app = SimpleNamespace(is_dmts_task=lambda: True, dmts_light_client=Mock(),
                              play_sound_on_crossing=SimpleNamespace(get=lambda: True),
                              is_tac_pretraining_task=lambda: False,
                              sequence_has_sound=lambda: True)
        check = methods['session_requires_sound_file']
        self.assertFalse(check(app))
        app.dmts_light_client = None
        self.assertTrue(check(app))
        app.play_sound_on_crossing.get = lambda: False
        self.assertFalse(check(app))

    def test_start_failure_closes_files_and_ni_and_allows_retry(self):
        methods = load_methods('pyBEHAVIOR_v9.py', {'start_live'})
        app = SimpleNamespace(running=False,
                              _start_live_session=Mock(side_effect=OSError('folder unavailable')),
                              close_tasks=Mock(), close_behavior_signal_file=Mock(),
                              set_status=Mock(), startup_message=Mock())
        methods['start_live'](app)
        self.assertFalse(app.running)
        app.close_tasks.assert_called_once()
        app.close_behavior_signal_file.assert_called_once()
        self.assertIn('folder unavailable', app.startup_message.call_args.args[0])

    def attach(self, app):
        names = {'prepare_next_dmts_light_trial', 'trigger_dmts_light_phase', 'fail_dmts_light_trial',
                 'extend_dmts_light_timeline', 'shift_dmts_timeline'}
        methods = load_methods('pyBEHAVIOR_v9.py', names)
        methods['prepare_next_dmts_light_trial'].__globals__['random'] = random
        for name, method in methods.items():
            if name in names:
                setattr(app, name, MethodType(method, app))
        app._dmts_light_pending = None
        app._dmts_light_active = None
        app.dmts_light_client = Mock()
        app.dmts_light_client.prepare.return_value = {
            'trial_id': 'one', 'sample_id': 7, 'test_id': 10, 'trial_type': 2, 'fingerprint': 'abc'}
        return app

    def test_prepare_during_iti_and_use_same_ids_at_start(self):
        app = self.attach(harness())
        app.dmts_modality_probabilities = SimpleNamespace(get=lambda: '0 1')
        app.next_trial_allowed_time_s = 2
        app.consume_next_dmts_trial_type.return_value = 2
        app.check_trigger([0, 1], [0, 0])
        app.dmts_light_client.prepare.assert_called_once_with(2)
        app.start_active_dmts_trial.assert_not_called()
        app.check_trigger([2], [0])
        app.start_active_dmts_trial.assert_called_once_with(2, 2, 7, 10)
        app.choose_dmts_trial_sound_ids.assert_not_called()

    def test_ni_failure_marks_error_and_stops(self):
        app = self.attach(harness())
        app.dmts_modality_probabilities = SimpleNamespace(get=lambda: '0 1')
        row = {'trial': 1}
        app.get_active_trial_row = Mock(return_value=row)
        app.send_light_trigger_pulse = Mock(return_value=False)
        app._dmts_light_active = {'trial_id': 'one'}
        self.assertFalse(app.trigger_dmts_light_phase('sample'))
        self.assertEqual(row['ResultType'], 'ERROR')
        self.assertTrue(app.dmts_lapse_stop_requested)
        self.assertIn(('stop_session', None), list(app.plot_queue.queue))

    def test_reward_is_withheld_until_both_presentations_are_confirmed(self):
        from test_dmts_choices import harness as choices_harness
        app, row = choices_harness()
        app = self.attach(app)
        app._dmts_light_test_confirmed = False
        app.finish_active_dmts_reward_period(4)
        app.maybe_send_go_reward.assert_not_called()
        app.maybe_send_pavlov_reward.assert_not_called()
        self.assertEqual(row['ResultType'], 'ERROR')

    def test_late_completion_shifts_full_response_window_and_ignores_early_lick(self):
        from test_dmts_choices import harness as choices_harness
        app, row = choices_harness(minimum=1)
        app = self.attach(app)
        app.dmts_plot_windows = [(1.4, 2.4, 2.5)]
        app._dmts_light_test_confirmed = False
        app.dmts_light_client.require_phase.return_value = {'completion_wait_s': 0.1}
        app.update_active_dmts_trial(1.4, False, False, False, ('left',))
        self.assertEqual(app.active_left_lick_count, 0)
        app.maybe_send_go_reward.assert_not_called()
        self.assertAlmostEqual(app.active_dmts_response_start_s, 1.5)
        self.assertAlmostEqual(app.active_dmts_response_end_s, 2.5)
        self.assertAlmostEqual(app.active_dmts_reward_start_s, 2.6)
        self.assertAlmostEqual(app.active_trial_end_s, 2.64)
        self.assertAlmostEqual(row['dmts_light_timing_extension_s'], 0.1)
        self.assertEqual(row['dmts_light_confirmed'], 1)
        app.update_active_dmts_trial(1.51, False, False, False, ('left',))
        self.assertEqual(app.active_left_lick_count, 1)

    def test_generator_yaml_loads_without_pyyaml(self):
        import json
        methods = load_methods('braincodec/tk_panel.py',
            {'_load_simple_yaml', '_strip_inline_comment', '_parse_scalar_value'})
        methods['_parse_scalar_value'].__func__.__globals__['json'] = json
        panel = SimpleNamespace()
        for name in ('_strip_inline_comment', '_parse_scalar_value'):
            setattr(panel, name, methods[name])
        parsed = methods['_load_simple_yaml'](panel,
            'DMTS stimuli: ["STIM1", "STIM7"]\nPulse duration (ms): 25\n')
        self.assertEqual(parsed['DMTS stimuli'], ['STIM1', 'STIM7'])


class GUITests(unittest.TestCase):
    def test_downloads_both_dmts_logs_once(self):
        from braincodec.tk_panel import BraincodecTkPanel
        panel = SimpleNamespace(_downloaded_remote_logs=set(), add_log_line=Mock(),
                                _download_remote_log=Mock())
        status = {'log_file': 'logs/session.jsonl', 'csv_log_file': 'logs/session.csv'}
        BraincodecTkPanel._download_remote_log_if_available(panel, status)
        BraincodecTkPanel._download_remote_log_if_available(panel, status)
        self.assertEqual([call.args[0] for call in panel._download_remote_log.call_args_list],
                         ['logs/session.jsonl', 'logs/session.csv'])

    def panel_harness(self, stop_pending=False):
        from braincodec.tk_panel import BraincodecTkPanel
        panel = SimpleNamespace(_remote_stop_pending=stop_pending,
            _is_waiting_for_trigger=BraincodecTkPanel._is_waiting_for_trigger,
            _remote_status_text=BraincodecTkPanel._remote_status_text)
        for name in ('set_status', 'set_progress', 'set_info', 'add_log_line',
                     '_stop_remote_status_polling', '_schedule_remote_status_poll',
                     '_download_remote_log_if_available', '_download_health_scan_files_if_available'):
            setattr(panel, name, Mock())
        return panel

    def test_ready_states_stop_background_polling(self):
        from braincodec.tk_panel import BraincodecTkPanel
        for message in ('Waiting for trigger', 'DMTS ready; waiting for pair',
                        'DMTS waiting_sample', 'DMTS waiting_test', 'DMTS idle'):
            panel = self.panel_harness()
            BraincodecTkPanel._handle_remote_response(panel,
                {'status': {'state': 'running', 'last_message': message}}, log_response=False)
            panel._stop_remote_status_polling.assert_called_once()
            panel._schedule_remote_status_poll.assert_not_called()

    def test_loading_and_stop_request_continue_polling(self):
        from braincodec.tk_panel import BraincodecTkPanel
        for state, message, stop_pending in (
                ('loading', 'Loading hardware and driver', False),
                ('running', 'DMTS ready; waiting for pair', True),
                ('stopping', 'Stop requested', True)):
            panel = self.panel_harness(stop_pending)
            BraincodecTkPanel._handle_remote_response(panel,
                {'status': {'state': state, 'last_message': message}}, log_response=False)
            panel._schedule_remote_status_poll.assert_called_once()
            panel._stop_remote_status_polling.assert_not_called()

    def test_automatic_status_reports_error_and_traceback_once(self):
        from braincodec.tk_panel import BraincodecTkPanel
        panel = self.panel_harness()
        body = {'status': {'state': 'error', 'last_message': 'Experiment failed',
                          'error': 'ModuleNotFoundError: dmts_driver',
                          'traceback': 'Traceback: missing driver', 'started_at': 'one'}}
        for _ in range(2):
            BraincodecTkPanel._handle_remote_response(panel, body, log_response=False)
        self.assertEqual(panel.add_log_line.call_count, 2)
        panel.set_info.assert_called_with('ModuleNotFoundError: dmts_driver')

    def test_dmts_panel_config_upload_and_mode_switch(self):
        import tkinter as tk
        from braincodec.tk_panel import BraincodecTkPanel, MODE_DMTS, MODE_SIMPLE
        root = tk.Tk()
        root.withdraw()
        try:
            panel = BraincodecTkPanel(root)
            panel.set_mode(MODE_DMTS)
            import json
            with tempfile.TemporaryDirectory() as folder:
                config_file = Path(folder) / 'config_DMTS_example.yaml'
                config_file.write_text('\n'.join(f'{key}: {json.dumps(value)}'
                                                for key, value in config().items()), encoding='utf-8')
                panel.config_file_var.set(str(config_file))
                self.assertTrue(panel.validate_config_flow())
                self.assertEqual(len(panel._build_upload_payload()['files']), 1)
            panel.trials_file_var.set('')
            self.assertEqual(panel._build_remote_payload()['trials_file'], '')
            self.assertFalse(panel.generate_trials_file())
            self.assertTrue(panel.generated_secondary_entry.instate(['disabled']))
            panel.set_mode(MODE_SIMPLE)
            self.assertFalse(panel.generated_secondary_entry.instate(['disabled']))
        finally:
            root.destroy()


if __name__ == '__main__':
    unittest.main()
