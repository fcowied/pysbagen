"""Build the optional noise kernel without requiring NumPy at build time."""

from setuptools import Extension, setup

setup(ext_modules=[
    Extension("pysbagen._core._noise", ["pysbagen/_core/_noise.c"], optional=True),
])
