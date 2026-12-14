"""Compatibility import for the MedCare backend module."""
import sys

from medcare_backend import admin_api

sys.modules[__name__] = admin_api
