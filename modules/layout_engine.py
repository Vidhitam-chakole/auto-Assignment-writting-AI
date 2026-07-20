import random
import config
from modules.randomness_engine import RandomnessEngine
from modules.strikethrough_engine import introduce_spelling_mistake

def get_fallback_width_pt(char, font_size):
    """Fallback width calculations for characters not in the library."""
    if char in 'mwMW':
        return font_size * 0.85
    elif char in 'ijlI1!|.,;:':
        return font_size * 0.35
    elif char in 'fkt()[]{}':
        return font_size * 0.5
    else:
        return font_size * 0.6

class LayoutEngine:
    def __init__(self, 
                 library_manager,
                 margin_left=54.0, 
                 margin_right=54.0, 
                 margin_top=72.0, 
                 margin_bottom=72.0,
                 default_font_size=13.0,
                 line_spacing_ratio=1.5,
                 paragraph_spacing_ratio=1.8,
                 char_spacing_pt=-1.0,  # Negative value means slight overlap for connected handwriting
                 strikethrough_rate=0.015 # 1.5% probability per word
                ):
        self.library_manager = library_manager
        self.margin_left = margin_left
        self.margin_right = margin_right
        self.margin_top = margin_top
        self.margin_bottom = margin_bottom
        self.default_font_size = default_font_size
        self.line_spacing_ratio = line_spacing_ratio
        self.paragraph_spacing_ratio = paragraph_spacing_ratio
        self.char_spacing_pt = char_spacing_pt
        self.strikethrough_rate = strikethrough_rate
        
        # Load library stats
        self.available_keys = self.library_manager.get_available_keys()
        self.base_em_height = self.library_manager.get_base_em_height()
        
    def get_chunk_width_pt(self, chunk, font_size):
        """Calculates the layout width of a text chunk in points."""
        if chunk in self.available_keys:
            # We look at the first variation to get a stable size for layout
            img, _ = self.library_manager.get_variation_img(chunk, 0)
            if img:
                # Proportional width: img_w * (font_size / base_em_height)
                return img.width * (font_size / self.base_em_height)
        
        # Fallback to single characters if chunk is missing
        if len(chunk) > 1:
            return sum(self.get_chunk_width_pt(c, font_size) for c in chunk)
            
        return get_fallback_width_pt(chunk, font_size)

    def get_word_width_pt(self, word, font_size):
        """Calculates the width of a word by partitioning it into library chunks."""
        chunks = self.library_manager.partition_word(word, self.available_keys)
        if not chunks:
            return 0.0
            
        width = 0.0
        for i, chunk in enumerate(chunks):
            width += self.get_chunk_width_pt(chunk, font_size)
            if i > 0:
                width += self.char_spacing_pt
        return width

    def layout_document(self, doc_pages, randomness_engine=None):
        """Lays out the extracted document structure into A4 pages with drawing instructions."""
        if randomness_engine is None:
            randomness_engine = RandomnessEngine()
            
        layout_pages = []
        current_page_elements = []
        
        # Cursor tracking
        current_y = self.margin_top
        
        for input_page in doc_pages:
            for block in input_page['blocks']:
                block_type = block['type']
                text = block['text']
                block_font_size = block.get('font_size', self.default_font_size)
                
                # Check for extreme font sizes and bound them
                if block_type == 'heading':
                    font_size = max(self.default_font_size + 2.0, min(block_font_size, self.default_font_size + 6.0))
                else:
                    font_size = self.default_font_size
                    
                indent = block.get('indent', 0.0)
                # Keep indentation reasonable (relative to left margin)
                # If the original indent is larger than page width * 0.4, clamp it
                indent_pt = min(indent, config.PAGE_WIDTH_PT * 0.3)
                
                # Split text into lines for block headers and list items, or treat as wrapping paragraphs
                if block_type in ['heading', 'list_item']:
                    lines_to_process = text.split('\n')
                else:
                    lines_to_process = [text]
                    
                for line_text in lines_to_process:
                    words = line_text.split()
                    if not words:
                        continue
                        
                    # Preprocess words to inject random strike-through typos
                    processed_words = []
                    for w in words:
                        # Decide if this word should trigger a strike-through mistake
                        # Only apply to standard paragraphs, not headings, and words > 2 chars
                        is_strike = (block_type == 'paragraph' and 
                                     len(w) > 2 and 
                                     random.random() < self.strikethrough_rate)
                        
                        if is_strike:
                            mistake_w = introduce_spelling_mistake(w)
                            processed_words.append({'text': mistake_w, 'strikethrough': True})
                            
                        processed_words.append({'text': w, 'strikethrough': False})
                        
                    # Lay out word sequence
                    line_words_layout = []
                    left_margin = self.margin_left + indent_pt
                    right_boundary = config.PAGE_WIDTH_PT - self.margin_right
                    
                    # Margin drift for hand-drawn page realism
                    left_margin += randomness_engine.get_margin_drift()
                    
                    current_x = left_margin
                    line_height = font_size * self.line_spacing_ratio
                    
                    # Estimate space character width
                    space_width = font_size * 0.38
                    
                    for w_info in processed_words:
                        w_text = w_info['text']
                        is_strikethrough = w_info['strikethrough']
                        
                        w_width = self.get_word_width_pt(w_text, font_size)
                        
                        # Word wrap check
                        if current_x + w_width > right_boundary and current_x > left_margin:
                            # Wrap line:
                            # 1. Align the completed line if center-aligned
                            if block.get('alignment') == 'center':
                                shift = (right_boundary - current_x) / 2.0
                                for el in line_words_layout:
                                    el['x'] += shift
                                    
                            # 2. Add elements to page
                            current_page_elements.extend(line_words_layout)
                            line_words_layout = []
                            
                            # 3. Move cursor down
                            jittered_line_height = randomness_engine.get_line_spacing_jitter(line_height)
                            current_y += jittered_line_height
                            
                            # 4. Check for page break
                            if current_y + line_height > config.PAGE_HEIGHT_PT - self.margin_bottom:
                                layout_pages.append(current_page_elements)
                                current_page_elements = []
                                current_y = self.margin_top
                                
                            current_x = left_margin + randomness_engine.get_margin_drift()
                            
                        # Layout word chunks
                        chunks = self.library_manager.partition_word(w_text, self.available_keys)
                        word_elements = []
                        word_x = current_x
                        
                        for idx, chunk in enumerate(chunks):
                            chunk_w = self.get_chunk_width_pt(chunk, font_size)
                            word_elements.append({
                                'type': 'chunk',
                                'text': chunk,
                                'x': word_x,
                                'y': current_y,
                                'font_size': font_size,
                                'strikethrough': is_strikethrough
                            })
                            word_x += chunk_w + self.char_spacing_pt
                            
                        # Store in line buffer
                        line_words_layout.extend(word_elements)
                        
                        # Advance cursor by word width + word spacing
                        current_x = word_x - self.char_spacing_pt  # remove final char_spacing
                        current_x += randomness_engine.get_word_spacing_jitter(space_width)
                        
                    # Flush remaining words in the line
                    if line_words_layout:
                        if block.get('alignment') == 'center':
                            shift = (right_boundary - current_x) / 2.0
                            for el in line_words_layout:
                                el['x'] += shift
                        current_page_elements.extend(line_words_layout)
                        
                    # Advance cursor for next line
                    current_y += line_height
                    if current_y + line_height > config.PAGE_HEIGHT_PT - self.margin_bottom:
                        if current_page_elements:
                            layout_pages.append(current_page_elements)
                            current_page_elements = []
                        current_y = self.margin_top
                        
                # End of block: add paragraph spacing
                current_y += font_size * self.paragraph_spacing_ratio
                if current_y + (font_size * self.line_spacing_ratio) > config.PAGE_HEIGHT_PT - self.margin_bottom:
                    if current_page_elements:
                        layout_pages.append(current_page_elements)
                        current_page_elements = []
                    current_y = self.margin_top
                    
        # Flush final page
        if current_page_elements:
            layout_pages.append(current_page_elements)
            
        return layout_pages
