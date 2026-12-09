#!/usr/bin/env python3
"""
Export processed radar data (raw samples, range lines, RD maps) to .npy / .csv / .svg.

HOW TO RUN
----------
VS Code : edit the RUN CONFIG block below and press Run. No arguments needed.
Terminal: any argument you pass overrides the RUN CONFIG value, e.g.

    python3 save_report_data.py --list
    python3 save_report_data.py -d integration_noFilt_180s -o range_dB
    python3 save_report_data.py -d integration_allFilt_30s -o range_dB range_dBc --source zeroDopp --dwell 30
    python3 save_report_data.py -d integration_allFilt_15s_24Hz -o range_dBFS --source zeroDopp --dwell 1
    python3 save_report_data.py -d integration_noFilt_180s -o range_dB range_dBFS --source chirp --chirp-index 100
    python3 save_report_data.py -d integration_noFilt_180s -o range_dB --zero-pad 4 --first-return 5000
    python3 save_report_data.py -d loopBack_distance_3pt7 -o raw --name raw=loopback_raw_samples
    python3 save_report_data.py -d integration_noFilt_180s -o range_dB --csv-dir ./tmp_csv

OUTPUT TYPES
------------
    raw        first N raw ADC samples of the first bin file
    range_dB   range line in dB
    range_dBc  range line in dBc (normalised to the value at DBC_REF_FREQ)
    range_dBFS range line in dBFS (relative to a full-scale sinusoid, see to_dBFS)
    rd         range-Doppler map plot saved as .svg

RANGE SOURCE (for range_dB / range_dBc / range_dBFS)
----------------------------------------------------
    chirp      single chirp:   sb_mat[CHIRP_INDEX]
    zeroDopp   range-Doppler:  rd_mat[N_rows // 2]  (zero-Doppler row)

FILENAME LABELS
---------------
    ZEROPAD / FSTRET (--zero-pad / --first-return) only fill the {zeroPad} and
    {firstReturn} placeholders in the filenames. They do not change processing;
    make sure they match the settings DataAnalysis actually used.
"""

# ----- Imports -----
import argparse
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt

sys.path.append(str(Path.cwd()))
from utils import *  # noqa: F401,F403
from DataAnalysis import DataAnalysis



# =============================================================================
# DATASETS  (add a new measurement with one line)
# =============================================================================
@dataclass(frozen=True)
class Dataset:
    timestamp: str
    sub_dir: str = 'harmonics'
    note: str = ''


DATASETS = {
    # noise Comparison
    'PSU-noise_ampBuckLDO':               Dataset('2026-09-02_103322', 'PSU_noiseComparisons'),
    'PSU-noise_LM317_final':              Dataset('2026-09-14_153917', 'PSU_noiseComparisons'),

    # --- Loopback ---
    'loopBack_distance_3pt7':             Dataset('2026-10-15_093328'),

    # --- Repeatability ---
    'repeatability_warmSystem':           Dataset('2026-09-14_153852', 'repeatability'),
    'repeatability_coldSystem':           Dataset('2026-09-14_165434', 'repeatability'),
    
    'repeatability_warmSystem_setup2':    Dataset('2026-10-28_122805', 'reliability'),
    'repeatability_coldSystem_setup2':    Dataset('2026-10-28_121818', 'reliability'), # good for showing different noise floor colour in rd map (bin0 vs bin1)
    'repeatability_warmSystem_setup0':    Dataset('2026-10-28_113454', 'reliability'),
    'repeatability_warmSystem_setup1':    Dataset('2026-10-28_091010', 'reliability'),


    # --- Integration, no filter ---
    'integration_noFilt_15s':             Dataset('2026-10-13_113925'),
    'integration_noFilt_30s':             Dataset('2026-10-13_114001'),
    'integration_noFilt_180s':            Dataset('2026-10-13_114749'),

    # --- Integration, pre-amp filter ---
    'integration_preAmpFilt_15s':         Dataset('2026-10-13_132131'),
    'integration_preAmpFilt_30s':         Dataset('2026-10-13_132211'),
    'integration_preAmpFilt_180s':        Dataset('2026-10-13_132449'),

    # --- Integration, all filters ---
    'integration_allFilt_15s':            Dataset('2026-10-15_093328'),
    'integration_allFilt_30s':            Dataset('2026-10-15_094809'),
    'integration_allFilt_180s':           Dataset('2026-10-15_094954'),

    'integration_allFilt_fixedChirp_180s' : Dataset('2026-10-17_150517'),

    # --- RD Map Data ---
    'rdMap_16_180s_sessA_3pt7':                Dataset('2026-10-17_150517', 'rdMap'), # same as integration_allFilt_fixedChirp_180s

    'rdMap_16_180s_sessB_3pt7':                Dataset('2026-10-27_143710', 'rdMap'),
    'rdMap_24_180s_sessB_3pt7':                Dataset('2026-10-27_143300', 'rdMap'),
    

    # --- Integration, all filters, before mounting ---
    'integration_allFilt_15s_preMount':   Dataset('2026-10-13_134704'),
    'integration_allFilt_30s_preMount':   Dataset('2026-10-13_134736'),
    'integration_allFilt_180s_preMount':  Dataset('2026-10-13_134826'),

    # --- examples of slight change in profile due slight changes in converter gain
    'control_1'   :                         Dataset('2026-10-27_120901', 'dBFS'), # adjusted converter data until it closely resembled integration_allFilt_fixedChirp_180s
    'minRxGain' :                           Dataset('2026-10-27_122833', 'dBFS'), 
    'moreRxGain' :                          Dataset('2026-10-27_123631', 'dBFS'),
    'control_2':                            Dataset('2026-10-27_125237', 'dBFS'), # adjusted to get close to integration_allFilt_fixedChirp_180s again
    'moreTxGain' :                          Dataset('2026-10-28_091010', 'dBFS'),

    # --- Vary Tone Level ---
    # used control_2 (Dataset('2026-10-27_125237', 'dBFS')), but noise from converter was too close to my hardware's noise floor, and so it was rising up with integration in control and 3dB attenuation 
    'varyTone_control':                     Dataset('2026-10-27_125237', 'dBFS'),
    'varyTone_3dB'      :                   Dataset('2026-10-27_161258', 'dBFS'),
    'varyTone_10dB'     :                   Dataset('2026-10-27_130944', 'dBFS'),
    'varyTone_20dB'     :                   Dataset('2026-10-27_132550', 'dBFS'),
    'varyTone_30dB'     :                   Dataset('2026-10-27_132031', 'dBFS'),

    # --- Vary Tone Level, adjusted TX to not hit converter noise floor ---
    'varyTone_control_moreTxGain':          Dataset('2026-10-28_091010', 'dBFS'),
    'varyTone_3dB_moreTxGain':          Dataset('2026-10-28_102411', 'dBFS'),
    'varyTone_10dB_moreTxGain':          Dataset('2026-10-28_102819', 'dBFS'),
    'varyTone_20dB_moreTxGain':          Dataset('2026-10-28_104420', 'dBFS'),
    'varyTone_30dB_moreTxGain':          Dataset('2026-10-28_103857', 'dBFS'),

    'varyTone_20dB_moreTxGain_200s':     Dataset('2026-10-28_111916', 'dBFS'),
    'varyTone_10dB_moreTxGain_200s':    Dataset('2026-10-28_112542', 'dBFS'),
    'varyTone_3dB_moreTxGain_200s':     Dataset('2026-10-28_113044', 'dBFS'),
    'varyTone_control_moreTxGain_200s': Dataset('2026-10-28_113454', 'dBFS'),

    # --- Misc ---
    'integration_allFilt_15s_24Hz':         Dataset('2026-10-15_104327'),
    'terminated_adc_180s':                  Dataset('2026-10-16_160927'),

    'minTx-midRx_control_1':                   Dataset('2026-10-29_141356', 'minTx_medRx/control'),
    'minTx-midRx_control_2':                   Dataset('2026-10-29_141714', 'minTx_medRx/control'),
    'minTx-midRx_control_3':                   Dataset('2026-10-29_142032', 'minTx_medRx/control'),
    'minTx-midRx_control_4':                   Dataset('2026-10-29_142350', 'minTx_medRx/control'),
    'minTx-midRx_control_5':                   Dataset('2026-10-29_142708', 'minTx_medRx/control'),
    'minTx-midRx_control_6':                   Dataset('2026-10-29_143026', 'minTx_medRx/control'),

    'minTx-midRx_control_2_1':                   Dataset('2026-10-29_153611', 'minTx_medRx/control_2'),
    'minTx-midRx_control_2_2':                   Dataset('2026-10-29_153929', 'minTx_medRx/control_2'),
    'minTx-midRx_control_2_3':                   Dataset('2026-10-29_154247', 'minTx_medRx/control_2'),

    'minTx-midRx_3dB_1':                   Dataset('2026-10-29_143838', 'minTx_medRx/3dB'),
    'minTx-midRx_3dB_2':                   Dataset('2026-10-29_144156', 'minTx_medRx/3dB'),
    'minTx-midRx_3dB_3':                   Dataset('2026-10-29_144514', 'minTx_medRx/3dB'),
    'minTx-midRx_3dB_4':                   Dataset('2026-10-29_144832', 'minTx_medRx/3dB'),
    'minTx-midRx_3dB_5':                   Dataset('2026-10-29_145150', 'minTx_medRx/3dB'),
    'minTx-midRx_3dB_6':                   Dataset('2026-10-29_145508', 'minTx_medRx/3dB'),

    'minTx-midRx_3dB_2_1':                   Dataset('2026-10-29_152343', 'minTx_medRx/3dB_2'),
    'minTx-midRx_3dB_2_2':                   Dataset('2026-10-29_152701', 'minTx_medRx/3dB_2'),
    'minTx-midRx_3dB_2_3':                   Dataset('2026-10-29_153019', 'minTx_medRx/3dB_2'),

    'minTx-midRx_10dB_1':                   Dataset('2026-10-29_150102', 'minTx_medRx/10dB'),
    'minTx-midRx_10dB_2':                   Dataset('2026-10-29_150420', 'minTx_medRx/10dB'),
    'minTx-midRx_10dB_3':                   Dataset('2026-10-29_150738', 'minTx_medRx/10dB'),
    'minTx-midRx_10dB_4':                   Dataset('2026-10-29_151056', 'minTx_medRx/10dB'),
    'minTx-midRx_10dB_5':                   Dataset('2026-10-29_151414', 'minTx_medRx/10dB'),
    'minTx-midRx_10dB_6':                   Dataset('2026-10-29_151732', 'minTx_medRx/10dB'),

    'minTx-midRx_lpf_control_1':            Dataset('2026-10-31_175549', 'minTx_medRx/lpf_control'),
    'minTx-midRx_lpf_control_2':            Dataset('2026-10-31_175916', 'minTx_medRx/lpf_control'),
    'minTx-midRx_lpf_control_3':            Dataset('2026-10-31_180300','minTx_medRx/lpf_control'),
    'minTx-midRx_lpf_control_4':            Dataset('2026-10-31_180623','minTx_medRx/lpf_control'),
    'minTx-midRx_lpf_control_5':            Dataset('2026-10-31_180953','minTx_medRx/lpf_control'),

    'minTx-midRx_lpf_control_2_1':            Dataset('2026-10-31_181430', 'minTx_medRx/lpf_control_2'),
    'minTx-midRx_lpf_control_2_2':            Dataset('2026-10-31_181748', 'minTx_medRx/lpf_control_2'),
    'minTx-midRx_lpf_control_2_3':            Dataset('2026-10-31_182106','minTx_medRx/lpf_control_2'),
    'minTx-midRx_lpf_control_2_4':            Dataset('2026-10-31_182439','minTx_medRx/lpf_control_2'),
    'minTx-midRx_lpf_control_2_5':            Dataset('2026-10-31_182757','minTx_medRx/lpf_control_2'),
    
    'minTx-midRx_lpf_control_3_1':            Dataset('2026-10-31_183619', 'minTx_medRx/lpf_control_3'),
    'minTx-midRx_lpf_control_3_2':            Dataset('2026-10-31_183937', 'minTx_medRx/lpf_control_3'),
    'minTx-midRx_lpf_control_3_3':            Dataset('2026-10-31_184255','minTx_medRx/lpf_control_3'),
    'minTx-midRx_lpf_control_3_4':            Dataset('2026-10-31_184613','minTx_medRx/lpf_control_3'),
    'minTx-midRx_lpf_control_3_5':            Dataset('2026-10-31_184931','minTx_medRx/lpf_control_3'),
    
    'minTx-midRx_lpf_3dB_1_1':            Dataset('2026-10-31_185412','minTx_medRx/lpf_3dB_1'),
    'minTx-midRx_lpf_3dB_1_2':            Dataset('2026-10-31_185730','minTx_medRx/lpf_3dB_1'),
    'minTx-midRx_lpf_3dB_1_3':            Dataset('2026-10-31_190048','minTx_medRx/lpf_3dB_1'),
    'minTx-midRx_lpf_3dB_1_4':            Dataset('2026-10-31_190406','minTx_medRx/lpf_3dB_1'),
    'minTx-midRx_lpf_3dB_1_5':            Dataset('2026-10-31_190724','minTx_medRx/lpf_3dB_1'),
    
    'minTx-midRx_lpf_3dB_2_1':            Dataset('2026-10-31_191125','minTx_medRx/lpf_3dB_2'),
    'minTx-midRx_lpf_3dB_2_2':            Dataset('2026-10-31_191443','minTx_medRx/lpf_3dB_2'),
    'minTx-midRx_lpf_3dB_2_3':            Dataset('2026-10-31_191801','minTx_medRx/lpf_3dB_2'),
    'minTx-midRx_lpf_3dB_2_4':            Dataset('2026-10-31_192119','minTx_medRx/lpf_3dB_2'),
    'minTx-midRx_lpf_3dB_2_5':            Dataset('2026-10-31_192437','minTx_medRx/lpf_3dB_2'),
    
    'minTx-midRx_lpf_10dB_1_1':            Dataset('2026-10-31_192913','minTx_medRx/lpf_10dB_1'),
    'minTx-midRx_lpf_10dB_1_2':            Dataset('2026-10-31_193231','minTx_medRx/lpf_10dB_1'),
    'minTx-midRx_lpf_10dB_1_3':            Dataset('2026-10-31_193549','minTx_medRx/lpf_10dB_1'),
    'minTx-midRx_lpf_10dB_1_4':            Dataset('2026-10-31_193907','minTx_medRx/lpf_10dB_1'),
    'minTx-midRx_lpf_10dB_1_5':            Dataset('2026-10-31_194225','minTx_medRx/lpf_10dB_1'),
    
    'minTx-midRx_lpf_10dB_2_1':            Dataset('2026-10-31_194752','minTx_medRx/lpf_10dB_2'),
    'minTx-midRx_lpf_10dB_2_2':            Dataset('2026-10-31_195110','minTx_medRx/lpf_10dB_2'),
    'minTx-midRx_lpf_10dB_2_3':            Dataset('2026-10-31_195428','minTx_medRx/lpf_10dB_2'),
    'minTx-midRx_lpf_10dB_2_4':            Dataset('2026-10-31_195746','minTx_medRx/lpf_10dB_2'),
    'minTx-midRx_lpf_10dB_2_5':            Dataset('2026-10-31_200104','minTx_medRx/lpf_10dB_2'),
    
    'minTx-midRx_lpf_5dB':                  Dataset('2026-10-31_201008','minTx_medRx/lpf_5dB'),
    'minTx-midRx_lpf_15dB':                 Dataset('2026-10-31_200609','minTx_medRx/lpf_15dB'),
    'minTx-midRx_lpf_20dB':                 Dataset('2026-10-31_201404','minTx_medRx/lpf_20dB'),

    'minTx-midRx_lpf_control_repeat_1':       Dataset('2026-11-03_123750','minTx_medRx/lpf_control_repeat'),
    'minTx-midRx_lpf_control_repeat_2':       Dataset('2026-11-03_124108','minTx_medRx/lpf_control_repeat'),
    'minTx-midRx_lpf_control_repeat_3':       Dataset('2026-11-03_124426','minTx_medRx/lpf_control_repeat'),
    'minTx-midRx_lpf_control_repeat_4':       Dataset('2026-11-03_124744','minTx_medRx/lpf_control_repeat'),
    'minTx-midRx_lpf_control_repeat_5':       Dataset('2026-11-03_125102','minTx_medRx/lpf_control_repeat'),

    'minTx-midRx_lpf_control_3_repeat_1':       Dataset('2026-11-03_131519','minTx_medRx/lpf_control_3_repeat'),
    'minTx-midRx_lpf_control_3_repeat_2':       Dataset('2026-11-03_131837','minTx_medRx/lpf_control_3_repeat'),
    'minTx-midRx_lpf_control_3_repeat_3':       Dataset('2026-11-03_132155','minTx_medRx/lpf_control_3_repeat'),
    'minTx-midRx_lpf_control_3_repeat_4':       Dataset('2026-11-03_132513','minTx_medRx/lpf_control_3_repeat'),
    'minTx-midRx_lpf_control_3_repeat_5':       Dataset('2026-11-03_132831','minTx_medRx/lpf_control_3_repeat'),

    # 'minTx-midRx_lpf_control_warmRP-coldConv':       Dataset('2026-11-03_144312','minTx_medRx/lpf_control_warmRP-coldConv'),
    'minTx-midRx_lpf_control_warmRP-coldConv':       Dataset('2026-11-03_144630','minTx_medRx/lpf_control_warmRP-coldConv'),

    'minTx-midRx_lpf_42dB':       Dataset('2026-11-03_150632','minTx_medRx/lpf_42dB'),

    'highSample_adc_tsweep0p5_dec32': Dataset('2026-11-27_105224', 'highSample_adcMeasurements'),
    'highSample_adc_tsweep524u_dec8': Dataset('2026-11-27_105502', 'highSample_adcMeasurements'),
    'highSample_adc_tsweep524u_dec16': Dataset('2026-11-27_114546', 'highSample_adcMeasurements'),

    'fl16_control1_1' : Dataset('2026-12-03_162447', 'final_loopback_16/control'),
    'fl16_control1_2' : Dataset('2026-12-03_162750', 'final_loopback_16/control'),
    'fl16_control1_3' : Dataset('2026-12-03_163051', 'final_loopback_16/control'),
    'fl16_control1_4' : Dataset('2026-12-03_163351', 'final_loopback_16/control'),
    'fl16_control1_5' : Dataset('2026-12-03_163651', 'final_loopback_16/control'),

    'fl16_control2_1' : Dataset('2026-12-03_180423', 'final_loopback_16/control_2'),
    'fl16_control2_2' : Dataset('2026-12-03_180728', 'final_loopback_16/control_2'),
    'fl16_control2_3' : Dataset('2026-12-03_181029', 'final_loopback_16/control_2'),
    'fl16_control2_4' : Dataset('2026-12-03_181329', 'final_loopback_16/control_2'),
    'fl16_control2_5' : Dataset('2026-12-03_181629', 'final_loopback_16/control_2'),

    'fl16_3dB1_1' : Dataset('2026-12-03_165100', 'final_loopback_16/3dB'),
    'fl16_3dB1_2' : Dataset('2026-12-03_165403', 'final_loopback_16/3dB'),
    'fl16_3dB1_3' : Dataset('2026-12-03_165703', 'final_loopback_16/3dB'),
    'fl16_3dB1_4' : Dataset('2026-12-03_170004', 'final_loopback_16/3dB'),
    'fl16_3dB1_5' : Dataset('2026-12-03_170304', 'final_loopback_16/3dB'),

    'fl16_3dB2_1' : Dataset('2026-12-03_174729', 'final_loopback_16/3dB_2'),
    'fl16_3dB2_2' : Dataset('2026-12-03_175032', 'final_loopback_16/3dB_2'),
    'fl16_3dB2_3' : Dataset('2026-12-03_175332', 'final_loopback_16/3dB_2'),
    'fl16_3dB2_4' : Dataset('2026-12-03_175633', 'final_loopback_16/3dB_2'),
    'fl16_3dB2_5' : Dataset('2026-12-03_175933', 'final_loopback_16/3dB_2'),

    'fl16_5dB1_1' : Dataset('2026-12-03_170849', 'final_loopback_16/5dB'),
    'fl16_5dB1_2' : Dataset('2026-12-03_171152', 'final_loopback_16/5dB'),
    'fl16_5dB1_3' : Dataset('2026-12-03_171452', 'final_loopback_16/5dB'),
    'fl16_5dB1_4' : Dataset('2026-12-03_171752', 'final_loopback_16/5dB'),
    'fl16_5dB1_5' : Dataset('2026-12-03_172053', 'final_loopback_16/5dB'),

    'fl16_5dB2_1' : Dataset('2026-12-03_173052', 'final_loopback_16/5dB_2'),
    'fl16_5dB2_2' : Dataset('2026-12-03_173355', 'final_loopback_16/5dB_2'),
    'fl16_5dB2_3' : Dataset('2026-12-03_173655', 'final_loopback_16/5dB_2'),
    'fl16_5dB2_4' : Dataset('2026-12-03_173955', 'final_loopback_16/5dB_2'),
    'fl16_5dB2_5' : Dataset('2026-12-03_174256', 'final_loopback_16/5dB_2'),

    'noFilt'        : Dataset('2026-12-04_154717', 'noFilter'),

    'coolRP_control_1'  :   Dataset('2026-12-04_162356', 'coolRP/control1'),
    'coolRP_control_2'  :   Dataset('2026-12-04_162659', 'coolRP/control1'),
    'coolRP_control_3'  :   Dataset('2026-12-04_162959', 'coolRP/control1'),
    'coolRP_control_4'  :   Dataset('2026-12-04_163300', 'coolRP/control1'),
    'coolRP_control_5'  :   Dataset('2026-12-04_163600', 'coolRP/control1'),

    'coolRP_control2_1'  :   Dataset('2026-12-04_170512', 'coolRP/control2'),
    'coolRP_control2_2'  :   Dataset('2026-12-04_170815', 'coolRP/control2'),
    'coolRP_control2_3'  :   Dataset('2026-12-04_171116', 'coolRP/control2'),
    'coolRP_control2_4'  :   Dataset('2026-12-04_171416', 'coolRP/control2'),
    'coolRP_control2_5'  :   Dataset('2026-12-04_171716', 'coolRP/control2'),

    'coolRP_control3_1'  :   Dataset('2026-12-04_172243', 'coolRP/control3'),
    'coolRP_control3_2'  :   Dataset('2026-12-04_172546', 'coolRP/control3'),
    'coolRP_control3_3'  :   Dataset('2026-12-04_172846', 'coolRP/control3'),
    'coolRP_control3_4'  :   Dataset('2026-12-04_173147', 'coolRP/control3'),
    'coolRP_control3_5'  :   Dataset('2026-12-04_173447', 'coolRP/control3'),

}




# =============================================================================
# DIRECTORIES  (change these to move where things are saved)
# =============================================================================
NPY_DIR = Path('dataStream/data/coolRP/npy')   # .npy and .svg files
CSV_DIR = Path('dataStream/data/coolRP/csv')  # .csv files for LaTeX
NPY_TO_CSV_SCRIPT = Path('npy_to_csv.py')        

OUTPUT_TYPES = ('raw', 'range_dB', 'range_dBc', 'range_dBFS', 'rd')
RANGE_OUTPUTS = ('range_dB', 'range_dBc', 'range_dBFS')   # outputs that need the range line
RANGE_SOURCES = ('chirp', 'zeroDopp')


# =============================================================================
# FILENAMES
# Default filename (without extension) for each output type.
# Available placeholders: {dataset}, {source}, {dwell}, {zeroPad}, {firstReturn}
#   {source}      -> 'singleChirp' for chirp; 'dwell<value>' (or 'dwellFull' when
#                    dwell is None) for zeroDopp
#   {dwell}       -> dwell value, or 'full' when dwell is None
#   {zeroPad}     -> ZEROPAD (or --zero-pad)
#   {firstReturn} -> FSTRET  (or --first-return)
# The same stem is used for the .npy (NPY_DIR) and the .csv (CSV_DIR).
# =============================================================================
FILENAME_TEMPLATES = {
    'raw':       '{dataset}_raw',
    'range_dB':  '{dataset}_rangeLine_{source}_zeroPad{zeroPad}_firstReturn{firstReturn}_dB',
    'range_dBc': '{dataset}_rangeLine_{source}_zeroPad{zeroPad}_firstReturn{firstReturn}_dBc',
    'range_dBFS': '{dataset}_rangeLine_{source}_zeroPad{zeroPad}_firstReturn{firstReturn}_dBFS',
    'rd':        '{dataset}_rdMap',
}


def source_tag(source: str, dwell) -> str:
    """Filename tag for the range-line source."""
    if source == 'chirp':
        return 'singleChirp'
    if source == 'zeroDopp':
        if dwell is None:
            return 'dwellFull'
        # 30 -> 'dwell30'; a non-integer such as 2.5 -> 'dwell2p5' (no '.' in filenames)
        value = int(dwell) if float(dwell).is_integer() else str(dwell).replace('.', 'p')
        return f'dwell{value}'
    raise ValueError(f"source must be one of {RANGE_SOURCES}, got '{source}'")


# =============================================================================
# RUN CONFIG  (used when running from VS Code / with no terminal arguments)
# =============================================================================
DATASET = 'noFilt'
OUTPUTS = ['range_dBFS']        # any of: 'raw', 'range_dB', 'range_dBc', 'range_dBFS', 'rd'
RANGE_SOURCE = 'zeroDopp'     # 'chirp' (single chirp) or 'zeroDopp' (rd_mat zero-Doppler row)
CHIRP_INDEX = 0             # which chirp (row of sb_mat) to use when RANGE_SOURCE = 'chirp'
DWELL = 1                     # dwell passed to hdf5_to_rd; None = default
DBC_REF_FREQ = 4700           # beat frequency [Hz] used as 0 dBc reference
ADC_FULL_SCALE = 2**13        # full-scale ADC amplitude in counts (14-bit signed), used for dBFS
RAW_SAMPLES = 3072            # number of raw samples to save
ZEROPAD = 1                   # zero-pad factor, used in filenames only
FSTRET = 5000                 # first-return value, used in filenames only
CH = 0
FILENAMES = {}                # exact names override the templates, e.g. {'range_dB': 'my_range_line'}

# =============================================================================
# HELPERS
# =============================================================================
def load_dataset(name: str) -> DataAnalysis:
    if name not in DATASETS:
        raise KeyError(f"Unknown dataset '{name}'. Run with --list to see available datasets.")
    ds = DATASETS[name]
    return DataAnalysis(ds.timestamp, sub_dir=ds.sub_dir)


def build_filename(output: str, dataset: str, source: str, dwell, overrides: dict,
                   zero_pad=ZEROPAD, first_return=FSTRET) -> str:
    if output in overrides:
        return overrides[output]
    return FILENAME_TEMPLATES[output].format(
        dataset=dataset,
        source=source_tag(source, dwell),
        dwell='full' if dwell is None else dwell,
        zeroPad=zero_pad,
        firstReturn=first_return,
    )


def npy_to_csv(columns: dict, csv_path: Path) -> None:
    """columns: {column_name: npy_path}, in the order they should appear in the CSV."""
    cmd = [sys.executable, str(NPY_TO_CSV_SCRIPT)]
    for npy_path in columns.values():
        cmd += ['-d', str(npy_path)]
    for col_name in columns:
        cmd += ['-c', col_name]
    cmd += ['-s', str(csv_path)]
    subprocess.run(cmd, check=True)


def save_xy(stem: str, x_name: str, x, y_name: str, y, npy_dir: Path, csv_dir: Path) -> None:
    """Save x and y as .npy files and combine them into one .csv."""
    x_path = npy_dir / f"{stem}_{x_name}.npy"
    y_path = npy_dir / f"{stem}.npy"
    np.save(x_path, x)
    np.save(y_path, y)
    npy_to_csv({x_name: x_path, y_name: y_path}, csv_dir / f"{stem}.csv")
    print(f"  -> {y_path}\n  -> {csv_dir / f'{stem}.csv'}")


# =============================================================================
# COMPUTE
# =============================================================================
def compute_range_line(d: DataAnalysis, source: str = 'chirp', dwell=None, chirp_index: int = CHIRP_INDEX, ch=0):
    """
    Return (beat frequency axis, range line in dB, N_integrated).

    N_integrated is the number of chirps coherently summed into the line:
    1 for a single chirp, the number of slow-time rows for the zero-Doppler row.
    """
    if source == 'chirp':
        # Range FFT of the single requested chirp only (same gating, window and
        # zero-padding as stream_to_rd), so the full slow-time matrix isn't needed.
        r0, r1 = d._range_gate_indices()
        f_beat_axis = d.f_beat_axis[r0:r1]
        N_chirps = d._estimate_total_chirps(d._sorted_bin_files())
        if dwell is not None:
            N_chirps = min(N_chirps, int(dwell // d.sweep_time))
        if not 0 <= chirp_index < N_chirps:
            raise IndexError(f"chirp_index {chirp_index} is out of range: this dwell has {N_chirps} chirps (0..{N_chirps - 1}).")
        window = np.blackman(d.N_data).astype(np.float32)
        line, seen = None, 0
        for block in d.iter_chirp_blocks(ch, max_chirps=chirp_index + 1):
            if chirp_index < seen + block.shape[0]:
                i = chirp_index - seen
                line = d._range_fft_block(block[i:i+1], window, r0, r1)[0]
                break
            seen += block.shape[0]
        if line is None:
            raise IndexError(f"chirp_index {chirp_index} is out of range: only {seen} chirps were read.")
        N_integrated = 1
    elif source == 'zeroDopp':
        rd_mat, range_ax, dopp_ax, f_beat_axis = d.stream_to_rd(dwell=dwell, ch=ch)
        if len(dopp_ax) < 2:
            raise ValueError("Doppler view holds fewer than 2 bins; widen it in qlp_config.json.")
        r = int(np.argmin(np.abs(dopp_ax)))
        line = rd_mat[r][:]
        N_integrated = int(round(1.0 / ((dopp_ax[1] - dopp_ax[0]) * d.sweep_time)))
        del rd_mat
    else:
        raise ValueError(f"source must be one of {RANGE_SOURCES}, got '{source}'")

    y_dB = 20 * np.log10(np.abs(line) + 1e-10)
    return f_beat_axis, y_dB, N_integrated


def to_dBc(f, y_dB, ref_freq: float):
    """Normalise a dB range line to its value at the first bin >= ref_freq."""
    if not np.any(f >= ref_freq):
        raise ValueError(f"Reference frequency {ref_freq} Hz is beyond the frequency axis (max {f.max():.1f} Hz).")
    ref_idx = np.argmax(f >= ref_freq)
    return y_dB - y_dB[ref_idx]


def to_dBFS(y_dB, N_integrated: int, N_data: int, full_scale: float = ADC_FULL_SCALE):
    """
    Reference a dB range line to dBFS.

    0 dBFS = peak FFT magnitude of a full-scale sinusoid:
        full_scale * sum(blackman(N_data)) / 2 * N_integrated
    N_data is the number of real samples per chirp (before zero-padding),
    N_integrated the number of chirps coherently summed (1 for a single chirp).
    """
    ref = 20 * np.log10(full_scale * np.blackman(N_data).sum() / 2 * N_integrated)
    return y_dB - ref


# =============================================================================
# SAVE FUNCTIONS (one per output type)
# =============================================================================
def save_raw(d: DataAnalysis, stem: str, npy_dir: Path, csv_dir: Path, n_samples: int = RAW_SAMPLES):
    data, _ = d.read_bin(0)
    save_xy(stem, 'index', np.arange(n_samples), 'data', data[:n_samples], npy_dir, csv_dir)


def save_range_dB(f, y_dB, stem: str, npy_dir: Path, csv_dir: Path):
    save_xy(stem, 'freq', f, 'dB', y_dB, npy_dir, csv_dir)


def save_range_dBc(f, y_dB, stem: str, npy_dir: Path, csv_dir: Path, ref_freq: float = DBC_REF_FREQ):
    save_xy(stem, 'freq', f, 'dBc', to_dBc(f, y_dB, ref_freq), npy_dir, csv_dir)


def save_range_dBFS(f, y_dB, stem: str, npy_dir: Path, csv_dir: Path,
                    N_integrated: int, N_data: int, full_scale: float = ADC_FULL_SCALE):
    save_xy(stem, 'freq', f, 'dBFS', to_dBFS(y_dB, N_integrated, N_data, full_scale), npy_dir, csv_dir)


def save_rd_map(d: DataAnalysis, stem: str, npy_dir: Path):
    d.hdf5_to_rd_plot()
    out = npy_dir / f"{stem}.svg"
    plt.savefig(out, format='svg', bbox_inches='tight', transparent=True)
    plt.close()
    print(f"  -> {out}")


# =============================================================================
# MAIN
# =============================================================================
def main(dataset: str = DATASET,
         outputs=OUTPUTS,
         source: str = RANGE_SOURCE,
         dwell=DWELL,
         filenames: dict = None,
         npy_dir: Path = NPY_DIR,
         csv_dir: Path = CSV_DIR,
         dbc_ref_freq: float = DBC_REF_FREQ,
         raw_samples: int = RAW_SAMPLES,
         zero_pad=ZEROPAD,
         first_return=FSTRET,
         ch=CH,
         chirp_index: int = CHIRP_INDEX,
         adc_full_scale: float = ADC_FULL_SCALE):

    if source not in RANGE_SOURCES:
        raise ValueError(f"source must be one of {RANGE_SOURCES}, got '{source}'")

    filenames = {**FILENAMES, **(filenames or {})}
    npy_dir, csv_dir = Path(npy_dir), Path(csv_dir)
    npy_dir.mkdir(parents=True, exist_ok=True)
    csv_dir.mkdir(parents=True, exist_ok=True)

    bad = [o for o in outputs if o not in OUTPUT_TYPES]
    if bad:
        raise ValueError(f"Unknown output type(s) {bad}. Choose from {OUTPUT_TYPES}.")

    chirp_info = f" (index {chirp_index})" if source == 'chirp' else ''
    print(f"Dataset: {dataset}  |  outputs: {list(outputs)}  |  source: {source}{chirp_info}  |  dwell: {dwell}")
    d = load_dataset(dataset)

    def stem(output):
        return build_filename(output, dataset, source, dwell, filenames, zero_pad, first_return)

    if 'raw' in outputs:
        print("Saving raw")
        save_raw(d, stem('raw'), npy_dir, csv_dir, raw_samples)

    # Compute the range line once and reuse it for dB, dBc and dBFS
    if any(o in outputs for o in RANGE_OUTPUTS):
        f, y_dB, N_integrated = compute_range_line(d, source=source, dwell=dwell, chirp_index=chirp_index, ch=ch)
        if 'range_dB' in outputs:
            print("Saving range_dB")
            save_range_dB(f, y_dB, stem('range_dB'), npy_dir, csv_dir)
        if 'range_dBc' in outputs:
            print("Saving range_dBc")
            save_range_dBc(f, y_dB, stem('range_dBc'), npy_dir, csv_dir, dbc_ref_freq)
        if 'range_dBFS' in outputs:
            print("Saving range_dBFS")
            save_range_dBFS(f, y_dB, stem('range_dBFS'), npy_dir, csv_dir,
                            N_integrated=N_integrated, N_data=d.N_data, full_scale=adc_full_scale)

    if 'rd' in outputs:
        print("Saving rd map")
        save_rd_map(d, stem('rd'), npy_dir)

    print("Done.")


# =============================================================================
# COMMAND LINE
# =============================================================================
def _parse_number(value: str):
    """'none' -> None, '30' -> 30, '2.5' -> 2.5"""
    if value.lower() == 'none':
        return None
    num = float(value)
    return int(num) if num.is_integer() else num


def _parse_names(pairs):
    names = {}
    for pair in pairs or []:
        if '=' not in pair:
            raise argparse.ArgumentTypeError(f"--name expects OUTPUT=FILENAME, got '{pair}'")
        key, val = pair.split('=', 1)
        if key not in OUTPUT_TYPES:
            raise argparse.ArgumentTypeError(f"Unknown output '{key}' in --name. Choose from {OUTPUT_TYPES}.")
        names[key] = val
    return names


def parse_args(argv=None):
    p = argparse.ArgumentParser(
        description="Export raw / range-line / RD-map data to .npy, .csv and .svg.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument('-d', '--dataset', default=DATASET, help="dataset key from DATASETS")
    p.add_argument('-o', '--outputs', nargs='+', default=OUTPUTS, choices=OUTPUT_TYPES, help="what to save")
    p.add_argument('-s', '--source', default=RANGE_SOURCE, choices=RANGE_SOURCES,
                   help="range line from a single chirp or the rd_mat zero-Doppler row")
    p.add_argument('--chirp-index', type=int, default=CHIRP_INDEX, help="chirp (sb_mat row) used when --source chirp")
    p.add_argument('--dwell', type=_parse_number, default=DWELL, help="dwell passed to hdf5_to_rd ('none' for default)")
    p.add_argument('--zero-pad', type=_parse_number, default=ZEROPAD, help="zero-pad factor used in filenames")
    p.add_argument('--first-return', type=_parse_number, default=FSTRET, help="first-return value used in filenames")
    p.add_argument('--name', nargs='+', metavar='OUTPUT=FILENAME',
                   help="override filename(s), e.g. --name range_dB=foo range_dBc=bar")
    p.add_argument('--npy-dir', type=Path, default=NPY_DIR)
    p.add_argument('--csv-dir', type=Path, default=CSV_DIR)
    p.add_argument('--ref-freq', type=float, default=DBC_REF_FREQ, help="0 dBc reference frequency [Hz]")
    p.add_argument('--adc-full-scale', type=float, default=ADC_FULL_SCALE, help="full-scale ADC amplitude [counts] for dBFS")
    p.add_argument('--raw-samples', type=int, default=RAW_SAMPLES)
    p.add_argument('--list', action='store_true', help="list available datasets and exit")
    return p.parse_args(argv)


if __name__ == '__main__':
    args = parse_args()

    if args.list:
        for key, ds in DATASETS.items():
            print(f"{key:40s} {ds.timestamp}  ({ds.sub_dir}) {ds.note}")
        sys.exit(0)

    main(
        dataset=args.dataset,
        outputs=args.outputs,
        source=args.source,
        dwell=args.dwell,
        filenames=_parse_names(args.name),
        npy_dir=args.npy_dir,
        csv_dir=args.csv_dir,
        dbc_ref_freq=args.ref_freq,
        raw_samples=args.raw_samples,
        zero_pad=args.zero_pad,
        first_return=args.first_return,
        chirp_index=args.chirp_index,
        adc_full_scale=args.adc_full_scale,
    )