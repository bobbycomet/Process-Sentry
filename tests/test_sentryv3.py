import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sentry-pkg/usr/local/bin"))
import sentryv3


class ProcessSentryTests(unittest.TestCase):
    def test_metrics_use_configured_history_size(self):
        metrics = sentryv3.ProcessMetrics(history_size=3)
        for sample in range(5):
            metrics.cpu_history.append(sample)

        self.assertEqual(list(metrics.cpu_history), [2, 3, 4])
        self.assertEqual(metrics.io_history.maxlen, 3)
        self.assertEqual(metrics.mem_history.maxlen, 3)

    def test_available_cpu_count_uses_process_affinity(self):
        for count in (4, 8, 12, 16, 24, 32, 48, 64, 96):
            with self.subTest(count=count):
                with patch.object(
                    sentryv3.os, "sched_getaffinity", return_value=set(range(count))
                ):
                    self.assertEqual(
                        sentryv3.ProcessSentry.available_cpu_count(), count
                    )

    def test_available_cpu_count_falls_back_when_affinity_is_unavailable(self):
        with patch.object(sentryv3.os, "sched_getaffinity", side_effect=OSError):
            with patch.object(sentryv3.psutil, "cpu_count", side_effect=[8, 8]):
                self.assertEqual(sentryv3.ProcessSentry.available_cpu_count(), 8)

    def test_prediction_uses_configured_fraction_of_history(self):
        daemon = sentryv3.ProcessSentry.__new__(sentryv3.ProcessSentry)
        daemon.habits = {}
        daemon.pre_throttle_confidence = 0.75
        daemon.cpu_threshold = 50
        daemon.pattern_match_threshold = 0.75
        daemon.process_metrics = {
            12: sentryv3.ProcessMetrics(history_size=4)
        }
        daemon.process_metrics[12].cpu_history.extend([45, 41, 42, 20])

        self.assertTrue(daemon.should_pre_throttle(12, "worker"))
        daemon.process_metrics[12].cpu_history[-2] = 10
        self.assertFalse(daemon.should_pre_throttle(12, "worker"))

    def test_pid_reuse_does_not_restore_old_priorities(self):
        daemon = sentryv3.ProcessSentry.__new__(sentryv3.ProcessSentry)
        daemon.throttled = {42}
        daemon.process_identities = {42: 100.0}
        daemon.process_metrics = {}
        daemon.process_classes = {}
        daemon.original_priorities = {42: (100.0, 5, (2, 3))}
        daemon.cgroup_members = {}

        class ReusedProcess:
            pid = 42

            def create_time(self):
                return 200.0

            def nice(self, value=None):
                raise AssertionError("must not change the reused PID's priority")

        self.assertFalse(daemon.unthrottle(ReusedProcess()))
        self.assertNotIn(42, daemon.throttled)
        self.assertNotIn(42, daemon.original_priorities)

    def test_cgroup_quota_is_written_as_cpu_equivalents_per_process(self):
        daemon = sentryv3.ProcessSentry.__new__(sentryv3.ProcessSentry)
        daemon.config = {
            "cgroup": {
                "cpu_quota_throttled": 70,
                "cpu_weight_throttled": 100,
                "io_weight_throttled": 10,
            }
        }
        with tempfile.TemporaryDirectory() as directory:
            cgroup = Path(directory)
            for filename in ("cpu.max", "cpu.weight", "io.weight"):
                (cgroup / filename).touch()

            daemon.apply_cgroup_limits(cgroup)

            self.assertEqual((cgroup / "cpu.max").read_text(), "70000 100000\n")
            self.assertEqual((cgroup / "cpu.weight").read_text(), "100\n")
            self.assertEqual((cgroup / "io.weight").read_text(), "default 10\n")

    def test_cgroup_can_be_disabled_without_touching_the_hierarchy(self):
        daemon = sentryv3.ProcessSentry.__new__(sentryv3.ProcessSentry)
        daemon.config = {"cgroup": {"enabled": False}}
        daemon._write_cgroup_status = Mock()

        daemon.setup_cgroup()

        self.assertIsNone(daemon.cgroup_path)
        daemon._write_cgroup_status.assert_called_once_with(
            "fallback_nice_ionice", "disabled by configuration"
        )

    def test_throttle_reports_only_the_transition_into_a_throttled_episode(self):
        daemon = sentryv3.ProcessSentry.__new__(sentryv3.ProcessSentry)
        daemon.advanced = {
            "throttle_nice": 15,
            "throttle_ionice_class": 2,
            "throttle_ionice_priority": 7,
        }
        daemon.cgroup_path = None
        daemon.throttled = set()
        daemon.process_identities = {}
        daemon.original_priorities = {}
        daemon.process_metrics = {}
        daemon.cgroup_members = {}

        class Process:
            pid = 7
            nice_value = 0
            ionice_value = (2, 4)

            def create_time(self):
                return 100.0

            def nice(self, value=None):
                if value is None:
                    return self.nice_value
                self.nice_value = value

            def ionice(self, *values):
                if not values:
                    return self.ionice_value
                self.ionice_value = values

            def name(self):
                return "worker"

        process = Process()
        self.assertTrue(daemon.throttle(process))
        self.assertFalse(daemon.throttle(process))
        self.assertEqual(daemon.original_priorities[7], (100.0, 0, (2, 4)))

    def test_logging_level_is_read_from_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(sentryv3, "LOG_PATH", Path(directory) / "sentry.log"):
                with patch.object(sentryv3.logging, "basicConfig") as basic_config:
                    sentryv3.configure_logging({"logging": {"level": "DEBUG"}})

        self.assertEqual(basic_config.call_args.kwargs["level"], sentryv3.logging.DEBUG)


if __name__ == "__main__":
    unittest.main()
