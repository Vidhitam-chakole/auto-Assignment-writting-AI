import os
import random
from PIL import Image
import config

class LibraryManager:
    def __init__(self, library_dir=config.LIBRARY_DIR):
        self.library_dir = library_dir
        os.makedirs(self.library_dir, exist_ok=True)
        self.cache = {} # Caches loaded (PIL_image, baseline_offset) for performance

    def _get_dir_path(self, s):
        """Gets the directory path for a character/word, using hex-encoding."""
        hex_str = config.char_to_hex_str(s)
        return os.path.join(self.library_dir, hex_str)

    def save_variation(self, s, var_idx, img_pil, baseline_offset):
        """Saves a PIL Image of a handwritten character/word variation along with its baseline offset."""
        dir_path = self._get_dir_path(s)
        os.makedirs(dir_path, exist_ok=True)
        
        # Remove any existing variation file for this index to avoid duplicates
        if os.path.exists(dir_path):
            for f in os.listdir(dir_path):
                if f.startswith(f"var_{var_idx}_offset_"):
                    try:
                        os.remove(os.path.join(dir_path, f))
                    except:
                        pass
                        
        file_path = os.path.join(dir_path, f"var_{var_idx}_offset_{int(round(baseline_offset))}.png")
        img_pil.save(file_path, "PNG")
        
        # Clear cache for this key
        if s in self.cache:
            self.cache.pop(s)

    def _find_variation_file(self, dir_path, var_idx):
        """Finds the filename for a variation index in the directory."""
        if not os.path.isdir(dir_path):
            return None
        for f in os.listdir(dir_path):
            if f.startswith(f"var_{var_idx}_offset_") and f.endswith(".png"):
                return f
        return None

    def get_variations_count(self, s):
        """Returns the number of saved variations for a given string."""
        dir_path = self._get_dir_path(s)
        if not os.path.isdir(dir_path):
            return 0
        files = [f for f in os.listdir(dir_path) if f.startswith("var_") and f.endswith(".png")]
        return len(files)

    def get_variation_img(self, s, var_idx):
        """Loads and returns a specific variation PIL image and its baseline offset."""
        dir_path = self._get_dir_path(s)
        fname = self._find_variation_file(dir_path, var_idx)
        if not fname:
            return None, 0.0
            
        cache_key = (s, var_idx)
        if cache_key in self.cache:
            return self.cache[cache_key]
            
        # Parse baseline offset from filename: var_{var_idx}_offset_{baseline_offset}.png
        try:
            offset_part = fname.split("_offset_")[1]
            baseline_offset = float(offset_part.replace(".png", ""))
        except Exception:
            baseline_offset = 0.0
            
        file_path = os.path.join(dir_path, fname)
        img = Image.open(file_path)
        if img.mode != 'RGBA':
            img = img.convert('RGBA')
            
        result = (img, baseline_offset)
        self.cache[cache_key] = result
        return result

    def get_random_variation_img(self, s, exclude_var_idx=None):
        """Selects a random variation of character/word string 's',
        returns (img, baseline_offset, chosen_var_idx).
        """
        count = self.get_variations_count(s)
        if count == 0:
            return None, 0.0, None
            
        choices = list(range(count))
        if len(choices) > 1 and exclude_var_idx is not None and exclude_var_idx in choices:
            choices.remove(exclude_var_idx)
            
        chosen_var = random.choice(choices)
        img, offset = self.get_variation_img(s, chosen_var)
        return img, offset, chosen_var

    def get_available_keys(self):
        """Returns the set of all string keys available in the library."""
        available = set()
        if not os.path.exists(self.library_dir):
            return available
            
        for d in os.listdir(self.library_dir):
            dir_path = os.path.join(self.library_dir, d)
            if os.path.isdir(dir_path):
                s = config.hex_str_to_char(d)
                if self.get_variations_count(s) > 0:
                    available.add(s)
        return available

    def get_base_em_height(self):
        """Calculates the median height of uppercase characters to serve as a font height reference."""
        heights = []
        for char in config.UPPERCASE:
            dir_path = self._get_dir_path(char)
            if os.path.isdir(dir_path):
                for f in os.listdir(dir_path):
                    if f.endswith('.png'):
                        try:
                            # Extract height from size without fully opening if possible, or open
                            with Image.open(os.path.join(dir_path, f)) as img:
                                heights.append(img.height)
                        except:
                            pass
        if heights:
            import numpy as np
            return float(np.median(heights))
        return 120.0 # Default reference height in pixels at 200 DPI

    def get_completeness_stats(self):
        """Computes current coverage statistics of the handwriting library."""
        # We group items by category
        stats = {
            'uppercase': {'total': 26 * 4, 'found': 0},
            'lowercase': {'total': 26 * 4, 'found': 0},
            'digits': {'total': 10 * 4, 'found': 0},
            'punctuation': {'total': len(config.PUNCTUATION) * 3, 'found': 0},
            'bigrams': {'total': len(config.BIGRAMS) * 3, 'found': 0},
            'trigrams': {'total': len(config.TRIGRAMS) * 3, 'found': 0},
            'words': {'total': len(config.WORDS) * 3, 'found': 0},
            'total_cells': len(config.ITEMS),
            'total_extracted': 0
        }
        
        for display_label, char_str, var_idx in config.ITEMS:
            cnt = self.get_variations_count(char_str)
            if cnt > var_idx:
                stats['total_extracted'] += 1
                
                # Check category
                if char_str in config.UPPERCASE:
                    stats['uppercase']['found'] += 1
                elif char_str in config.LOWERCASE:
                    stats['lowercase']['found'] += 1
                elif char_str in config.DIGITS:
                    stats['digits']['found'] += 1
                elif char_str in config.PUNCTUATION:
                    stats['punctuation']['found'] += 1
                elif char_str in config.BIGRAMS:
                    stats['bigrams']['found'] += 1
                elif char_str in config.TRIGRAMS:
                    stats['trigrams']['found'] += 1
                elif char_str in config.WORDS:
                    stats['words']['found'] += 1
                    
        return stats

    def partition_word(self, word, available_keys=None):
        """Greedily partitions a word into the longest substrings that exist in the library."""
        if available_keys is None:
            available_keys = self.get_available_keys()
            
        if not word:
            return []
            
        if word in available_keys:
            return [word]
            
        partitions = []
        i = 0
        n = len(word)
        
        while i < n:
            matched = False
            for length in range(n - i, 0, -1):
                sub = word[i:i+length]
                is_valid_token = (
                    len(sub) == 1 or 
                    sub in config.BIGRAMS or 
                    sub in config.TRIGRAMS or 
                    sub in config.WORDS
                )
                if is_valid_token and sub in available_keys:
                    partitions.append(sub)
                    i += length
                    matched = True
                    break
            
            if not matched:
                partitions.append(word[i])
                i += 1
                
        return partitions
