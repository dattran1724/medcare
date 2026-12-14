"""Compatibility import for the MedCare backend module."""
import sys

from medcare_backend import api

sys.modules[__name__] = api
