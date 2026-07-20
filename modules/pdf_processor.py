import os
import fitz  # PyMuPDF
import pdfplumber
import pytesseract
import numpy as np
import cv2
import config

class PDFProcessor:
    def __init__(self):
        pass

    def process_pdf(self, pdf_path):
        """Processes the input PDF. Checks if digital or scanned,
        and returns a list of pages, where each page contains structured blocks of text.
        """
        # First, try to open with pdfplumber to check if there is digital text
        with pdfplumber.open(pdf_path) as pdf:
            pages_data = []
            for page_idx, page in enumerate(pdf.pages):
                words = page.extract_words()
                
                # If very few words are extracted, treat this page (or the whole document) as scanned
                if len(words) < 15:
                    print(f"Page {page_idx + 1} has very little text ({len(words)} words). Using OCR fallback.")
                    page_data = self._ocr_page(pdf_path, page_idx)
                else:
                    page_data = self._process_digital_page(page, page_idx)
                
                pages_data.append(page_data)
                
        return pages_data

    def _process_digital_page(self, plumber_page, page_idx):
        """Processes a digital PDF page and extracts text structure."""
        words = plumber_page.extract_words()
        if not words:
            return {'page_num': page_idx, 'blocks': []}
            
        # Page size
        page_width = float(plumber_page.width)
        
        # Sort words: primarily by top vertical coordinate (line-by-line), secondarily by x0 (left-to-right)
        # We group words into lines by checking if they share a similar vertical baseline
        lines = []
        current_line = []
        current_top = None
        
        # Sort words primarily by top position
        sorted_words = sorted(words, key=lambda w: w['top'])
        
        for w in sorted_words:
            if current_top is None:
                current_top = w['top']
                current_line.append(w)
            elif abs(w['top'] - current_top) < 4.0: # threshold for same line (in points)
                current_line.append(w)
            else:
                # End of line, sort horizontally and add
                current_line = sorted(current_line, key=lambda wl: wl['x0'])
                lines.append(current_line)
                current_line = [w]
                current_top = w['top']
                
        if current_line:
            current_line = sorted(current_line, key=lambda wl: wl['x0'])
            lines.append(current_line)
            
        # Group lines into blocks (paragraphs/headings/lists)
        blocks = []
        current_block_lines = []
        last_y = None
        last_line_height = None
        
        # Simple median font size calculation to identify headings
        font_sizes = [w['size'] for w in words if 'size' in w]
        median_size = np.median(font_sizes) if font_sizes else 11.0
        
        for idx, line in enumerate(lines):
            # Calculate line properties
            line_top = min(w['top'] for w in line)
            line_bottom = max(w['bottom'] for w in line)
            line_height = line_bottom - line_top
            line_text = " ".join(w['text'] for w in line)
            
            x0 = line[0]['x0']
            x1 = line[-1]['x1']
            
            # Determine if this line starts a new block
            start_new_block = False
            
            if last_y is not None:
                gap = line_top - last_y
                # If gap is significantly larger than line height (e.g. > 1.6x), it's a paragraph break
                expected_gap = (last_line_height or line_height) * 1.5
                if gap > expected_gap:
                    start_new_block = True
                    
            # Check if line looks like a list item (starts with bullet, digit + dot, etc.)
            first_word = line[0]['text'].strip()
            is_bullet = first_word in ['•', '*', '-', 'o', '+'] or \
                        (first_word.endswith('.') and first_word[:-1].isdigit()) or \
                        (first_word.startswith('(') and first_word.endswith(')'))
            
            if is_bullet:
                start_new_block = True
                
            # Check if font size is significantly larger (heading)
            avg_font_size = np.mean([w['size'] for w in line if 'size' in w]) if any('size' in w for w in line) else median_size
            is_heading = avg_font_size > (median_size + 2.5)
            
            if is_heading:
                start_new_block = True
                
            if start_new_block and current_block_lines:
                # Save previous block
                blocks.append(self._create_block(current_block_lines, median_size, page_width))
                current_block_lines = []
                
            current_block_lines.append((line, line_text, x0, x1, avg_font_size, is_bullet, is_heading))
            last_y = line_bottom
            last_line_height = line_height
            
        if current_block_lines:
            blocks.append(self._create_block(current_block_lines, median_size, page_width))
            
        return {'page_num': page_idx, 'blocks': blocks}

    def _create_block(self, block_lines, median_font_size, page_width):
        """Creates a structured text block from lines."""
        # Check if the block is a heading or list
        # If any line in the block is a heading, treat the block as a heading
        is_heading = any(line_info[6] for line_info in block_lines)
        is_bullet = any(line_info[5] for line_info in block_lines)
        
        # Combine text
        # If it's a paragraph, we join the lines with spaces to let the layout engine wrap them.
        # If it's a list or heading, we preserve the line breaks.
        if is_heading or is_bullet:
            text = "\n".join(line_info[1] for line_info in block_lines)
            block_type = 'heading' if is_heading else 'list_item'
        else:
            text = " ".join(line_info[1] for line_info in block_lines)
            block_type = 'paragraph'
            
        # Calculate average font size and indentation
        avg_font_size = np.mean([line_info[4] for line_info in block_lines])
        indent = block_lines[0][2] # x0 of first line
        
        # Check alignment (based on first line center)
        first_x0 = block_lines[0][2]
        last_x1 = block_lines[0][3]
        line_center = (first_x0 + last_x1) / 2.0
        page_center = page_width / 2.0
        
        alignment = 'left'
        if abs(line_center - page_center) < 15.0 and len(block_lines[0][1]) < 60:
            alignment = 'center'
        elif abs(last_x1 - (page_width - first_x0)) < 15.0 and last_x1 > page_width * 0.7:
            # If right edge matches margin
            pass
            
        return {
            'type': block_type,
            'text': text,
            'indent': indent,
            'font_size': avg_font_size,
            'alignment': alignment
        }

    def _ocr_page(self, pdf_path, page_idx):
        """Renders the specified PDF page to an image and runs OCR via pytesseract."""
        doc = fitz.open(pdf_path)
        page = doc[page_idx]
        
        # Render to 200 DPI
        pix = page.get_pixmap(dpi=config.DPI)
        img_data = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.w, pix.n)
        
        # Convert to BGR then Grayscale for OCR
        if pix.n == 4:
            img_bgr = cv2.cvtColor(img_data, cv2.COLOR_RGBA2BGR)
        else:
            img_bgr = cv2.cvtColor(img_data, cv2.COLOR_RGB2BGR)
        img_gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
        
        # Run Tesseract OCR (with layout data)
        try:
            data = pytesseract.image_to_data(img_gray, output_type=pytesseract.Output.DICT)
        except Exception as e:
            print(f"Error calling pytesseract: {e}. Please ensure Tesseract OCR is installed and added to your PATH.")
            # Return empty page block
            return {'page_num': page_idx, 'blocks': []}
            
        # Group words by block_num, par_num, line_num
        blocks_dict = {}
        
        n_items = len(data['text'])
        for i in range(n_items):
            conf = float(data['conf'][i])
            text = data['text'][i].strip()
            
            if conf < 30.0 or not text:
                continue # ignore low confidence or empty text
                
            block_num = data['block_num'][i]
            par_num = data['par_num'][i]
            line_num = data['line_num'][i]
            left = data['left'][i]
            top = data['top'][i]
            width = data['width'][i]
            height = data['height'][i]
            
            key = (block_num, par_num)
            if key not in blocks_dict:
                blocks_dict[key] = {}
                
            if line_num not in blocks_dict[key]:
                blocks_dict[key][line_num] = []
                
            blocks_dict[key][line_num].append({
                'text': text,
                'left': left,
                'top': top,
                'width': width,
                'height': height
            })
            
        # Reconstruct structural blocks in points coordinates
        scale = config.SCALE_FACTOR
        page_width_pt = pix.w / scale
        
        blocks = []
        
        # Sort blocks by vertical position
        sorted_keys = sorted(blocks_dict.keys(), key=lambda k: min(min(w['top'] for w in line) for line in blocks_dict[k].values()))
        
        for k in sorted_keys:
            par_lines = blocks_dict[k]
            # Sort lines in this paragraph
            sorted_line_keys = sorted(par_lines.keys())
            
            line_texts = []
            block_lefts = []
            block_heights = []
            
            for l_key in sorted_line_keys:
                line_words = sorted(par_lines[l_key], key=lambda w: w['left'])
                line_texts.append(" ".join(w['text'] for w in line_words))
                block_lefts.append(line_words[0]['left'] / scale)
                block_heights.extend(w['height'] / scale for w in line_words)
                
            if not line_texts:
                continue
                
            avg_font_size = np.mean(block_heights) if block_heights else 11.0
            
            # Simple check for heading: if paragraph is short and font size is large
            is_heading = len(line_texts) == 1 and avg_font_size > 14.0
            is_bullet = line_texts[0].strip().startswith(('•', '*', '-', 'o', '+')) or \
                        (line_texts[0].split()[0].endswith('.') and line_texts[0].split()[0][:-1].isdigit()) if line_texts[0].split() else False
            
            if is_heading or is_bullet:
                text = "\n".join(line_texts)
                block_type = 'heading' if is_heading else 'list_item'
            else:
                text = " ".join(line_texts)
                block_type = 'paragraph'
                
            # Alignment check
            indent = min(block_lefts)
            alignment = 'left'
            
            blocks.append({
                'type': block_type,
                'text': text,
                'indent': indent,
                'font_size': avg_font_size if avg_font_size > 6 else 11.0,
                'alignment': alignment
            })
            
        return {'page_num': page_idx, 'blocks': blocks}
