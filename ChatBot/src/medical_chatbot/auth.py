"""Compatibility import for the MedCare backend module."""
import sys

from medcare_backend import auth

sys.modules[__name__] = auth
