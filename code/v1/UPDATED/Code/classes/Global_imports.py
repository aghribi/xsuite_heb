import numpy as np
import pandas as pd
import cython as ct
import json
import pickle
import h5py
import time

import matplotlib.pyplot as plt
from glob import glob
import os, sys


# Scipy and Physical constants
import scipy as sp
from scipy.constants import m_e, e, pi, c, hbar, physical_constants, epsilon_0
from scipy.optimize import fsolve, root

# MADx
from cpymad.madx import Madx


# PyHEADTAIL

from PyHEADTAIL.general.element import Element, Printing
import PyHEADTAIL.particles.generators as gen
from PyHEADTAIL.trackers.transverse_tracking import TransverseMap
from PyHEADTAIL.trackers.detuners import Chromaticity, AmplitudeDetuning
from PyHEADTAIL.trackers.longitudinal_tracking import LinearMap, RFSystems
from PyHEADTAIL.impedances.wakes import WakeField, WakeTable
import PyHEADTAIL.impedances.wakes as wakes
from PyHEADTAIL.particles.slicing import UniformBinSlicer
from PyHEADTAIL.radiation.radiation import SynchrotronRadiationTransverse, SynchrotronRadiationLongitudinal

# XSUITE and its libraries
import xsuite
import xpart as xp
import xtrack as xt
import xobjects as xo
import xfields as xf


# IBS library
# from ibs_lib.IBSfunctions import NagaitsevIBS
# from .IBS_library import NIBS


