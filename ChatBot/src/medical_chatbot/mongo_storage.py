"""Compatibility import for the MedCare backend module."""
import sys

from medcare_backend import mongo_storage

sys.modules[__name__] = mongo_storage
