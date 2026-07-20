import random

class RandomnessEngine:
    def __init__(self, 
                 rotation_max=2.0,          # max degrees to rotate
                 scale_range=(0.95, 1.05),  # font scale multiplier range
                 baseline_shift_max=1.5,    # max pixel vertical shift
                 horiz_jitter_max=1.0,      # max pixel horizontal shift
                 slant_max=0.03,            # max shear factor
                 darkness_range=(0.85, 1.0) # alpha/contrast multiplier
                ):
        self.rotation_max = rotation_max
        self.scale_range = scale_range
        self.baseline_shift_max = baseline_shift_max
        self.horiz_jitter_max = horiz_jitter_max
        self.slant_max = slant_max
        self.darkness_range = darkness_range
        
    def get_char_transforms(self):
        """Returns randomized transformations for a single character drawing operation."""
        return {
            'rotation': random.uniform(-self.rotation_max, self.rotation_max),
            'scale': random.uniform(self.scale_range[0], self.scale_range[1]),
            'baseline_shift': random.uniform(-self.baseline_shift_max, self.baseline_shift_max),
            'horiz_jitter': random.uniform(-self.horiz_jitter_max, self.horiz_jitter_max),
            'slant': random.uniform(-self.slant_max, self.slant_max),
            'darkness': random.uniform(self.darkness_range[0], self.darkness_range[1])
        }
        
    def get_word_spacing_jitter(self, base_spacing):
        """Adds slight randomness to word spacing."""
        # Spacing varies between 90% and 125% of base spacing
        return base_spacing * random.uniform(0.90, 1.25)
        
    def get_line_spacing_jitter(self, base_line_spacing):
        """Adds slight randomness to line spacing."""
        # Line height varies between 96% and 104% of base spacing
        return base_line_spacing * random.uniform(0.96, 1.04)
        
    def get_margin_drift(self):
        """Calculates drift for margins to simulate slightly uneven margins."""
        return random.uniform(-2.5, 2.5)
