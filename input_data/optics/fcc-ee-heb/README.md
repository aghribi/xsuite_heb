# The Mad-X files are stored in the folder optics (for the case 2 Ips and 4 IPs).

# How to run booster generator
In a console, run the command:
usage: python HEB_ring.py [-h] [-t TITLE] [-b BASENAME] [-g GEOMETRY_FILE] [--RF_file RF_FILE] [-w WRK_DIR] [-p PATTERN_SIMP]
                   [-m {0,1,2,3}] [-tol TOLERANCE] [--round {0,1}] [--sec_tune [SEC_TUNE [SEC_TUNE ...]]]
                   [--sec_RF [SEC_RF [SEC_RF ...]]] [--ds_QS DS_QS] [--length_SSS LENGTH_SSS]
                   [--length_SSS2 LENGTH_SSS2]
                   [--length_cell_sec LENGTH_CELL_SEC LENGTH_CELL_SEC LENGTH_CELL_SEC LENGTH_CELL_SEC LENGTH_CELL_SEC LENGTH_CELL_SEC LENGTH_CELL_SEC LENGTH_CELL_SEC]
                   [--length_cell_ms_sec LENGTH_CELL_MS_SEC LENGTH_CELL_MS_SEC LENGTH_CELL_MS_SEC LENGTH_CELL_MS_SEC LENGTH_CELL_MS_SEC LENGTH_CELL_MS_SEC LENGTH_CELL_MS_SEC LENGTH_CELL_MS_SEC]
                   [--ncells_ms NCELLS_MS]
                   [--betxmax_sec BETXMAX_SEC BETXMAX_SEC BETXMAX_SEC BETXMAX_SEC BETXMAX_SEC BETXMAX_SEC BETXMAX_SEC BETXMAX_SEC]
                   [--betymax_sec BETYMAX_SEC BETYMAX_SEC BETYMAX_SEC BETYMAX_SEC BETYMAX_SEC BETYMAX_SEC BETYMAX_SEC BETYMAX_SEC]
                   [--betxmax_dis BETXMAX_DIS BETXMAX_DIS BETXMAX_DIS BETXMAX_DIS BETXMAX_DIS BETXMAX_DIS BETXMAX_DIS BETXMAX_DIS]
                   [--betymax_dis BETYMAX_DIS BETYMAX_DIS BETYMAX_DIS BETYMAX_DIS BETYMAX_DIS BETYMAX_DIS BETYMAX_DIS BETYMAX_DIS]
                   [--dxmax_dis DXMAX_DIS DXMAX_DIS DXMAX_DIS DXMAX_DIS DXMAX_DIS DXMAX_DIS DXMAX_DIS DXMAX_DIS]
                   [--dxmin_dis DXMIN_DIS DXMIN_DIS DXMIN_DIS DXMIN_DIS DXMIN_DIS DXMIN_DIS DXMIN_DIS DXMIN_DIS]
                   [--insertion_seq INSERTION_SEQ INSERTION_SEQ INSERTION_SEQ INSERTION_SEQ INSERTION_SEQ INSERTION_SEQ INSERTION_SEQ INSERTION_SEQ]
                   [--insertion_str INSERTION_STR INSERTION_STR INSERTION_STR INSERTION_STR INSERTION_STR INSERTION_STR INSERTION_STR INSERTION_STR]
                   [--file_seq [FILE_SEQ [FILE_SEQ ...]]] [--file_str [FILE_STR [FILE_STR ...]]]
                   [--file_ele [FILE_ELE [FILE_ELE ...]]] [--file_aperture [FILE_APERTURE [FILE_APERTURE ...]]]
                   [--file_macros [FILE_MACROS [FILE_MACROS ...]]] [--ncells_ds NCELLS_DS]
                   [--ncells_match_ds NCELLS_MATCH_DS] [--ncells_arc_ds NCELLS_ARC_DS] [--ndip_cell NDIP_CELL]
                   [--ndip_cell_ds NDIP_CELL_DS]
                   [input_file]

positional arguments:
  input_file            the input file

optional arguments:
  -h, --help            show this help message and exit
  -t TITLE, --title TITLE
                        file title
  -b BASENAME, --basename BASENAME
                        sequence basename
  -g GEOMETRY_FILE, --geometry_file GEOMETRY_FILE
                        the geometry file
  --RF_file RF_FILE     the RF parameter file
  -w WRK_DIR, --wrk_dir WRK_DIR
                        work directory
  -p PATTERN_SIMP, --pattern_simp PATTERN_SIMP
                        basename for a simplifeid Mad-X file
  -m {0,1,2,3}, --beam_mode {0,1,2,3}
                        Beam mode operation 0: Z, 1: W, 2: H, 3: ttbar
  -tol TOLERANCE, --tolerance TOLERANCE
                        Tolerance for matching macros
  --round {0,1}         0: integer part of target tune is taken into account 1: only the fractional part is considered
  --sec_tune [SEC_TUNE [SEC_TUNE ...]]
                        number of the used insertions for tuning
  --sec_RF [SEC_RF [SEC_RF ...]]
                        number of the used insertions to host RF cavities
  --ds_QS DS_QS         Distance between the quadrupole and the sextupole
  --length_SSS LENGTH_SSS
                        Length of the quadrupole block in the arcs
  --length_SSS2 LENGTH_SSS2
                        Length of the quadrupole block in the insertions
  --length_cell_sec LENGTH_CELL_SEC LENGTH_CELL_SEC LENGTH_CELL_SEC LENGTH_CELL_SEC LENGTH_CELL_SEC LENGTH_CELL_SEC LENGTH_CELL_SEC LENGTH_CELL_SEC
                        Length of the FODO cells of the insertions
  --length_cell_ms_sec LENGTH_CELL_MS_SEC LENGTH_CELL_MS_SEC LENGTH_CELL_MS_SEC LENGTH_CELL_MS_SEC LENGTH_CELL_MS_SEC LENGTH_CELL_MS_SEC LENGTH_CELL_MS_SEC LENGTH_CELL_MS_SEC
                        Length of the matching cells of the insertions
  --ncells_ms NCELLS_MS
                        Number of matching cells in the insertions
  --betxmax_sec BETXMAX_SEC BETXMAX_SEC BETXMAX_SEC BETXMAX_SEC BETXMAX_SEC BETXMAX_SEC BETXMAX_SEC BETXMAX_SEC
                        Maximum horizontal betatron functions in the insertion
  --betymax_sec BETYMAX_SEC BETYMAX_SEC BETYMAX_SEC BETYMAX_SEC BETYMAX_SEC BETYMAX_SEC BETYMAX_SEC BETYMAX_SEC
                        Maximum vertical betatron functions in the insertion
  --betxmax_dis BETXMAX_DIS BETXMAX_DIS BETXMAX_DIS BETXMAX_DIS BETXMAX_DIS BETXMAX_DIS BETXMAX_DIS BETXMAX_DIS
                        Maximum horizontal betatron functions in the arcs
  --betymax_dis BETYMAX_DIS BETYMAX_DIS BETYMAX_DIS BETYMAX_DIS BETYMAX_DIS BETYMAX_DIS BETYMAX_DIS BETYMAX_DIS
                        Maximum vertical betatron functions in the arcs
  --dxmax_dis DXMAX_DIS DXMAX_DIS DXMAX_DIS DXMAX_DIS DXMAX_DIS DXMAX_DIS DXMAX_DIS DXMAX_DIS
                        Maximum dispersion function in the arcs
  --dxmin_dis DXMIN_DIS DXMIN_DIS DXMIN_DIS DXMIN_DIS DXMIN_DIS DXMIN_DIS DXMIN_DIS DXMIN_DIS
                        Minimum dispersion function in the arcs
  --insertion_seq INSERTION_SEQ INSERTION_SEQ INSERTION_SEQ INSERTION_SEQ INSERTION_SEQ INSERTION_SEQ INSERTION_SEQ INSERTION_SEQ
                        Insertion sequence files
  --insertion_str INSERTION_STR INSERTION_STR INSERTION_STR INSERTION_STR INSERTION_STR INSERTION_STR INSERTION_STR INSERTION_STR
                        Insertion strength files
  --file_seq [FILE_SEQ [FILE_SEQ ...]]
                        Additional sequence files
  --file_str [FILE_STR [FILE_STR ...]]
                        Additional strength files
  --file_ele [FILE_ELE [FILE_ELE ...]]
                        Additional element files
  --file_aperture [FILE_APERTURE [FILE_APERTURE ...]]
                        Additional aperture files
  --file_macros [FILE_MACROS [FILE_MACROS ...]]
                        Additional macro files
  --ncells_ds NCELLS_DS
                        number of cells in the dispersion suppressor
  --ncells_match_ds NCELLS_MATCH_DS
                        number of matching cells in the dispersion suppressor
  --ncells_arc_ds NCELLS_ARC_DS
                        number of regular cells in the dispersion suppressor
  --ndip_cell NDIP_CELL
                        number of dipoles per half-cell in the arcs
  --ndip_cell_ds NDIP_CELL_DS
                        number of dipoles per half-cell in the dispersion suppressor
