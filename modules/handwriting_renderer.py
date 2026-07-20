import os
import random
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageOps, ImageFont
import config
from modules.randomness_engine import RandomnessEngine
from modules.strikethrough_engine import draw_strikethrough
from modules.layout_engine import get_fallback_width_pt

# Helper to load system fonts for handwriting fallback
def get_fallback_font(font_size_px):
    # Try typical Windows informal/handwriting/cursive fonts first, then fallback to standard fonts
    for font_name in ["segoepr.ttf", "segoesc.ttf", "comic.ttf", "arial.ttf"]:
        try:
            # On Windows, system fonts reside in C:\Windows\Fonts
            font_path = os.path.join(os.environ.get("SystemRoot", "C:\\Windows"), "Fonts", font_name)
            return ImageFont.truetype(font_path, int(font_size_px))
        except Exception:
            continue
    return ImageFont.load_default()


# Ink Color Presets (RGB)
INK_COLORS = {
    'blue': (30, 80, 165),
    'black': (45, 45, 48),
    'blue-black': (28, 48, 85),
    'red': (175, 35, 35)
}

def colorize_ink_image(img_pil, target_color):
    """Colorizes an RGBA character image using target_color (RGB tuple)
    while preserving original ink pressure, shading, and texture.
    """
    if target_color is None:
        return img_pil
        
    arr = np.array(img_pil)
    r, g, b, a = arr[:,:,0], arr[:,:,1], arr[:,:,2], arr[:,:,3]
    
    # Calculate grayscale value of pixel (representing original ink intensity)
    gray = (r.astype(float) + g.astype(float) + b.astype(float)) / 3.0
    
    # Shade color based on ink thickness/pressure
    # A dark gray value (low) maps closely to target_color
    # A light gray value (high) maps closely to white
    r_new = (target_color[0] + (255 - target_color[0]) * (gray / 255.0)).astype(np.uint8)
    g_new = (target_color[1] + (255 - target_color[1]) * (gray / 255.0)).astype(np.uint8)
    b_new = (target_color[2] + (255 - target_color[2]) * (gray / 255.0)).astype(np.uint8)
    
    new_arr = cv2.merge([r_new, g_new, b_new, a])
    return Image.fromarray(new_arr)

class HandwritingRenderer:
    def __init__(self, 
                 library_manager, 
                 paper_style='ruled',       # 'blank' or 'ruled'
                 ink_color='blue-black',    # 'blue', 'black', 'blue-black', 'red', or 'original'
                 background_color='#FAF8F5' # Off-white soft color
                ):
        self.library_manager = library_manager
        self.paper_style = paper_style
        self.ink_color_name = ink_color
        self.target_color = INK_COLORS.get(ink_color) if ink_color in INK_COLORS else None
        self.background_color = background_color
        
        self.available_keys = self.library_manager.get_available_keys()
        self.base_em_height = self.library_manager.get_base_em_height()
        
    def _create_base_page(self):
        """Creates a blank page image at 200 DPI, drawing ruled lines if specified."""
        width_px = config.WARPED_WIDTH
        height_px = config.WARPED_HEIGHT
        scale = config.SCALE_FACTOR
        
        # Base image
        img = Image.new("RGBA", (width_px, height_px), self.background_color)
        draw = ImageDraw.Draw(img)
        
        if self.paper_style == 'ruled':
            # Draw horizontal ruled lines
            # In points, we space them by 24 pt (approx 67 pixels)
            # From margin_top to margin_bottom
            y_start = int(60.0 * scale)
            y_end = int((config.PAGE_HEIGHT_PT - 60.0) * scale)
            spacing = int(24.0 * scale)
            
            line_color = (195, 215, 245, 180) # Soft blue
            margin_line_color = (245, 175, 175, 200) # Soft red
            
            for y in range(y_start, y_end, spacing):
                draw.line([(0, y), (width_px, y)], fill=line_color, width=1)
                
            # Vertical left margin line (at x = 45 pt)
            margin_x = int(45.0 * scale)
            draw.line([(margin_x, 0), (margin_x, height_px)], fill=margin_line_color, width=2)
            
        return img

    def render_pages(self, layout_pages, randomness_engine=None):
        """Renders drawing instructions onto page images."""
        if randomness_engine is None:
            randomness_engine = RandomnessEngine()
            
        rendered_pages = []
        scale = config.SCALE_FACTOR
        
        for page_idx, elements in enumerate(layout_pages):
            page_img = self._create_base_page()
            draw = ImageDraw.Draw(page_img)
            
            # Group elements by word to track bounding boxes for strike-throughs
            # Since layout elements are in order, we can track words
            word_elements = []
            current_word_id = 0
            
            # Helper to draw a single character/chunk element
            for el in elements:
                chunk = el['text']
                x_pt = el['x']
                y_pt = el['y']  # line baseline in points
                font_size = el['font_size']
                is_strikethrough = el['strikethrough']
                
                # Retrieve character variations
                # We can draw the chunk as a whole if available, otherwise char-by-char
                sub_chunks = [chunk] if chunk in self.available_keys else list(chunk)
                
                curr_x_pt = x_pt
                
                word_start_x = int(x_pt * scale)
                word_end_x = word_start_x
                word_min_y = int(y_pt * scale)
                word_max_y = word_min_y
                
                for sub in sub_chunks:
                    # Apply randomness transformations
                    t = randomness_engine.get_char_transforms()
                    
                    # Get variation
                    char_img, baseline_offset, _ = self.library_manager.get_random_variation_img(sub)
                    
                    if char_img is None:
                        # Fallback: Draw using a handwriting system font (e.g. Segoe Print)
                        font_size_px = font_size * scale
                        fb_font = get_fallback_font(font_size_px)
                        
                        # Calculate position aligned with baseline
                        line_baseline_px = y_pt * scale
                        # Informational handwriting fonts baseline is typically around 75% of size
                        y_draw = line_baseline_px - (font_size_px * 0.72)
                        x_draw = curr_x_pt * scale
                        
                        # Apply standard color matching target ink color or default to blue-black
                        ink_rgba = self.target_color + (255,) if self.target_color else (28, 48, 85, 255)
                        
                        # Draw character onto the canvas
                        draw.text((x_draw, y_draw), sub, font=fb_font, fill=ink_rgba)
                        
                        # Measure fallback character width to advance cursor
                        try:
                            left, top, right, bottom = fb_font.getbbox(sub)
                            w_pt = (right - left) / scale
                            if w_pt <= 0:
                                w_pt = get_fallback_width_pt(sub, font_size)
                        except Exception:
                            w_pt = get_fallback_width_pt(sub, font_size)
                            
                        curr_x_pt += w_pt - 0.5  # slide right
                        continue
                        
                    # Colorize
                    char_img = colorize_ink_image(char_img, self.target_color)
                    
                    # Compute size scale factor
                    em_scale = (font_size * scale) / self.base_em_height
                    target_w = int(char_img.width * em_scale * t['scale'])
                    target_h = int(char_img.height * em_scale * t['scale'])
                    
                    if target_w <= 0 or target_h <= 0:
                        continue
                        
                    # Resize
                    resized = char_img.resize((target_w, target_h), Image.Resampling.LANCZOS)
                    
                    # Apply slant (horizontal shear)
                    if abs(t['slant']) > 0.005:
                        # Pad image on left and right to prevent shear cropping
                        pad_w = int(target_w * 0.2) + 2
                        padded = Image.new("RGBA", (target_w + pad_w * 2, target_h), (0,0,0,0))
                        padded.paste(resized, (pad_w, 0))
                        
                        # Affine transform for shearing
                        shear_matrix = (1.0, -t['slant'], 0.0, 0.0, 1.0, 0.0)
                        resized = padded.transform((target_w + pad_w*2, target_h), Image.Transform.AFFINE, shear_matrix, Image.Resampling.BICUBIC)
                        
                        # Crop back to content
                        bbox = resized.getbbox()
                        if bbox:
                            resized = resized.crop(bbox)
                            target_w = resized.width
                            target_h = resized.height
                            
                    # Apply rotation
                    if abs(t['rotation']) > 0.05:
                        resized = resized.rotate(t['rotation'], resample=Image.Resampling.BICUBIC, expand=True)
                        target_w = resized.width
                        target_h = resized.height
                        
                    # Apply darkness/opacity
                    if t['darkness'] < 1.0:
                        r, g, b, a = resized.split()
                        a = a.point(lambda p: int(p * t['darkness']))
                        resized = Image.merge('RGBA', (r, g, b, a))
                        
                    # Compute positioning:
                    # Baseline-snapped bottom Y
                    baseline_offset_scaled = baseline_offset * em_scale
                    line_baseline_px = y_pt * scale
                    
                    bottom_y = line_baseline_px - baseline_offset_scaled + (t['baseline_shift'] * scale)
                    top_y = bottom_y - target_h
                    
                    x_draw = int(curr_x_pt * scale + (t['horiz_jitter'] * scale))
                    y_draw = int(top_y)
                    
                    # Draw onto canvas
                    page_img.paste(resized, (x_draw, y_draw), resized)
                    
                    # Track bounding box coordinates for strikethrough drawing
                    word_end_x = max(word_end_x, x_draw + target_w)
                    word_min_y = min(word_min_y, y_draw)
                    word_max_y = max(word_max_y, y_draw + target_h)
                    
                    # Advance layout cursor for next sub-character
                    sub_w_pt = target_w / scale
                    curr_x_pt += sub_w_pt - 1.0 # Slight overlap
                    
                # If this chunk was marked for strike-through, draw it
                if is_strikethrough and word_end_x > word_start_x:
                    rect_w = word_end_x - word_start_x
                    rect_h = word_max_y - word_min_y
                    
                    # Set color for strike-through (match ink color or default to dark blue)
                    stroke_color = self.target_color or (30, 80, 160)
                    rect = (word_start_x, word_min_y, rect_w, rect_h)
                    
                    draw_strikethrough(draw, rect, stroke_color)
                    
            # Convert canvas to RGB (removes alpha) before exporting
            final_page = page_img.convert("RGB")
            rendered_pages.append(final_page)
            
        return rendered_pages
