"""Compatibility import for the MedCare backend module."""
import sys

from medcare_backend import storage

sys.modules[__name__] = storage
