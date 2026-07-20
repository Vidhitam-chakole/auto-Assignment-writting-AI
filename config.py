import os

# Page size: A4 (in points: 1 pt = 1/72 inch)
PAGE_WIDTH_PT = 595.27
PAGE_HEIGHT_PT = 841.89

# Resolution for rendering PDFs to images
DPI = 200
SCALE_FACTOR = DPI / 72.0  # Points to Pixels multiplier

# Warped image size at 200 DPI (A4)
WARPED_WIDTH = int(PAGE_WIDTH_PT * SCALE_FACTOR)   # 1654
WARPED_HEIGHT = int(PAGE_HEIGHT_PT * SCALE_FACTOR) # 2339

# Margins on the template page (in points)
MARGIN_LEFT_PT = 40.0
MARGIN_RIGHT_PT = 40.0
MARGIN_TOP_PT = 60.0
MARGIN_BOTTOM_PT = 60.0

# Grid layout: 8 columns and 10 rows per page = 80 cells per page
COLS = 8
ROWS = 10
CELLS_PER_PAGE = COLS * ROWS

PRINTABLE_WIDTH_PT = PAGE_WIDTH_PT - MARGIN_LEFT_PT - MARGIN_RIGHT_PT  # 515.27 pt
PRINTABLE_HEIGHT_PT = PAGE_HEIGHT_PT - MARGIN_TOP_PT - MARGIN_BOTTOM_PT # 721.89 pt

CELL_WIDTH_PT = PRINTABLE_WIDTH_PT / COLS  # 64.4 pt
CELL_HEIGHT_PT = PRINTABLE_HEIGHT_PT / ROWS # 72.2 pt

# Positions of registration marks (black solid squares) at the four corners (in points)
# Formatted as (x, y)
REG_MARKS_PT = [
    (20.0, 20.0),                     # Top-Left
    (PAGE_WIDTH_PT - 20.0, 20.0),      # Top-Right
    (20.0, PAGE_HEIGHT_PT - 20.0),     # Bottom-Left
    (PAGE_WIDTH_PT - 20.0, PAGE_HEIGHT_PT - 20.0) # Bottom-Right
]
REG_MARK_SIZE_PT = 15.0  # Size of registration square

# Character template elements
UPPERCASE = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
LOWERCASE = "abcdefghijklmnopqrstuvwxyz"
DIGITS = "0123456789"
PUNCTUATION = ".,?!:;-_'\"()[]{}@&#+-=/*$"

BIGRAMS = [
    'th', 'he', 'in', 'er', 'an', 're', 'on', 'at', 'en', 'es', 
    'ed', 'te', 'ti', 'or', 'st', 'nd', 'ou', 'to', 'it', 'is', 'of'
]

TRIGRAMS = ['ing', 'ion', 'tion', 'ent', 'and', 'the', 'for', 'tha']

WORDS = [
    'the', 'and', 'to', 'of', 'in', 'is', 'it', 'you', 'that', 
    'he', 'was', 'for', 'on', 'are', 'as', 'with', 'his', 'they'
]

def generate_template_items():
    """Generates the list of (display_label, string_value, variation_idx) for the grid cells."""
    items = []
    
    # Uppercase: A-Z, 4 variations each
    for char in UPPERCASE:
        for var in range(4):
            items.append((f"{char} ({var+1})", char, var))
            
    # Lowercase: a-z, 4 variations each
    for char in LOWERCASE:
        for var in range(4):
            items.append((f"{char} ({var+1})", char, var))
            
    # Digits: 0-9, 4 variations each
    for char in DIGITS:
        for var in range(4):
            items.append((f"{char} ({var+1})", char, var))
            
    # Punctuation: 3 variations each
    for char in PUNCTUATION:
        for var in range(3):
            items.append((f"{char} ({var+1})", char, var))
            
    # Bigrams: 3 variations each
    for bg in BIGRAMS:
        for var in range(3):
            items.append((f"{bg} ({var+1})", bg, var))
            
    # Trigrams/Suffixes: 3 variations each
    for tg in TRIGRAMS:
        for var in range(3):
            items.append((f"{tg} ({var+1})", tg, var))
            
    # Common words: 3 variations each
    for w in WORDS:
        for var in range(3):
            items.append((f"{w} ({var+1})", w, var))
            
    return items

ITEMS = generate_template_items()
# Total cells = 104 (UP) + 104 (LOW) + 40 (DIG) + 69 (PUNCT) + 63 (BI) + 24 (TRI) + 54 (WORD) = 458 cells.
# At 80 cells per page, we need ceil(458/80) = 6 pages.

def char_to_hex_str(s):
    """Encodes a string to a safe hex representation for directory/file names."""
    return s.encode('utf-8').hex()

def hex_str_to_char(h):
    """Decodes a hex representation back to its string value."""
    try:
        return bytes.fromhex(h).decode('utf-8')
    except Exception:
        return h

# Paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LIBRARY_DIR = os.path.join(BASE_DIR, 'handwriting_library')
UPLOAD_DIR = os.path.join(BASE_DIR, 'uploads')
OUTPUT_DIR = os.path.join(BASE_DIR, 'outputs')

for d in [LIBRARY_DIR, UPLOAD_DIR, OUTPUT_DIR]:
    os.makedirs(d, exist_ok=True)
