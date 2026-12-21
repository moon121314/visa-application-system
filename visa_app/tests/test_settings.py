from django.test import SimpleTestCase

from config.settings import _env_flag


class EnvironmentFlagTests(SimpleTestCase):
    def test_common_true_values_are_supported(self):
        for value in ("true", "TRUE", "1", "yes", "on"):
            with self.subTest(value=value):
                self.assertTrue(_env_flag(value))

    def test_unknown_or_missing_values_are_false_by_default(self):
        for value in (None, "", "false", "0", "no", "off", "unexpected"):
            with self.subTest(value=value):
                self.assertFalse(_env_flag(value))
