"""Compatibility import for the MedCare backend module."""
import sys

from medcare_backend import doctor_api

sys.modules[__name__] = doctor_api
