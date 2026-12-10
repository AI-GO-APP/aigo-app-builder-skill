"""Offline tests: workspace config validation in aigo_auth.py."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from aigo_auth import validate_config


class ValidateConfigTest(unittest.TestCase):
    def test_blank_email_is_not_reported_missing(self):
        # setup-workspace writes "email": "" and login reads AIGO_EMAIL from .env, not this field
        cfg = {'schema': 2, 'base_url': 'https://demo.ai-go.app', 'email': '', 'default_app': '', 'apps': {}}
        self.assertEqual(validate_config(cfg), [])

    def test_blank_base_url_is_still_reported(self):
        cfg = {'schema': 2, 'base_url': '', 'email': '', 'default_app': '', 'apps': {}}
        self.assertEqual(validate_config(cfg), ['base_url'])


if __name__ == '__main__':
    unittest.main()
