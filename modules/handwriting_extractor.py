import os
import fitz  # PyMuPDF
import cv2
import numpy as np
from PIL import Image
import config
from modules.library_manager import LibraryManager

def find_registration_mark(image_gray, corner_type, page_width, page_height):
    """Searches a corner region of the page for the black square registration mark.
    corner_type: 'TL', 'TR', 'BL', 'BR'
    Returns (x, y) coordinates of the centroid of the mark, or None if not found.
    """
    h_img, w_img = image_gray.shape
    search_size = 250  # size of search window in pixels
    
    # Define search bounding box based on corner
    if corner_type == 'TL':
        x0, y0, x1, y1 = 0, 0, search_size, search_size
        target_corner = (0, 0)
    elif corner_type == 'TR':
        x0, y0, x1, y1 = w_img - search_size, 0, w_img, search_size
        target_corner = (w_img, 0)
    elif corner_type == 'BL':
        x0, y0, x1, y1 = 0, h_img - search_size, search_size, h_img
        target_corner = (0, h_img)
    elif corner_type == 'BR':
        x0, y0, x1, y1 = w_img - search_size, h_img - search_size, w_img, h_img
        target_corner = (w_img, h_img)
    else:
        return None
        
    crop = image_gray[y0:y1, x0:x1]
    
    # Binarize the crop (ink is black, paper is white)
    _, thresh = cv2.threshold(crop, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    
    # Find contours
    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    best_match = None
    min_dist = float('inf')
    
    # Target size of registration mark at 200 DPI is ~41.6 pixels (15 pt * 200/72)
    # We allow range [20, 65]
    min_size, max_size = 20, 65
    
    for cnt in contours:
        x, y, w, h = cv2.boundingRect(cnt)
        if min_size <= w <= max_size and min_size <= h <= max_size:
            aspect_ratio = float(w) / h
            if 0.75 <= aspect_ratio <= 1.35:
                # Calculate solidity
                area = cv2.contourArea(cnt)
                solidity = area / (w * h)
                if solidity > 0.75:
                    # Centroid of this contour in page coordinates
                    cx = x0 + x + w / 2.0
                    cy = y0 + y + h / 2.0
                    
                    # Calculate distance to actual corner
                    dist = np.sqrt((cx - target_corner[0])**2 + (cy - target_corner[1])**2)
                    if dist < min_dist:
                        min_dist = dist
                        best_match = (cx, cy)
                        
    return best_match

def extract_handwriting(pdf_path, library_manager=None, status_callback=None):
    """Processes the uploaded filled handwriting PDF, aligns the pages,
    segments all character/word cells, and saves them to the library.
    """
    if library_manager is None:
        library_manager = LibraryManager()
        
    # Render PDF pages to images using PyMuPDF
    doc = fitz.open(pdf_path)
    num_pages = len(doc)
    
    items = config.ITEMS
    total_cells = len(items)
    
    scale = config.SCALE_FACTOR
    
    # Define target registration points in pixel coordinates (top-down)
    # TL, TR, BL, BR
    dst_pts = np.float32([
        [config.REG_MARKS_PT[0][0] * scale, config.REG_MARKS_PT[0][1] * scale],
        [config.REG_MARKS_PT[1][0] * scale, config.REG_MARKS_PT[1][1] * scale],
        [config.REG_MARKS_PT[2][0] * scale, config.REG_MARKS_PT[2][1] * scale],
        [config.REG_MARKS_PT[3][0] * scale, config.REG_MARKS_PT[3][1] * scale]
    ])
    
    cells_processed = 0
    cells_extracted = 0
    
    for page_idx in range(num_pages):
        if page_idx >= (total_cells + config.CELLS_PER_PAGE - 1) // config.CELLS_PER_PAGE:
            break # Exceeded the cells we have configured
            
        if status_callback:
            status_callback(f"Processing page {page_idx + 1} of {num_pages}...")
            
        page = doc[page_idx]
        # Render page to high-res pixmap (200 DPI)
        pix = page.get_pixmap(dpi=config.DPI)
        img_data = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.w, pix.n)
        
        # Convert to BGR for OpenCV
        if pix.n == 4:
            img_bgr = cv2.cvtColor(img_data, cv2.COLOR_RGBA2BGR)
        else:
            img_bgr = cv2.cvtColor(img_data, cv2.COLOR_RGB2BGR)
            
        img_gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
        
        # Detect registration marks
        tl = find_registration_mark(img_gray, 'TL', pix.w, pix.h)
        tr = find_registration_mark(img_gray, 'TR', pix.w, pix.h)
        bl = find_registration_mark(img_gray, 'BL', pix.w, pix.h)
        br = find_registration_mark(img_gray, 'BR', pix.w, pix.h)
        
        # Check if all corner marks were found
        if tl and tr and bl and br:
            src_pts = np.float32([tl, tr, bl, br])
            # Compute warp perspective matrix
            M = cv2.getPerspectiveTransform(src_pts, dst_pts)
            # Warp to standard size
            warped = cv2.warpPerspective(img_bgr, M, (config.WARPED_WIDTH, config.WARPED_HEIGHT))
        else:
            missing_marks = []
            if not tl: missing_marks.append("Top-Left")
            if not tr: missing_marks.append("Top-Right")
            if not bl: missing_marks.append("Bottom-Left")
            if not br: missing_marks.append("Bottom-Right")
            warn_msg = f"Warning: Registration marks not found on page {page_idx + 1} ({', '.join(missing_marks)}). Falling back to unwarped image."
            print(warn_msg)
            if status_callback:
                status_callback(warn_msg)
            # Fallback: Resize to warped dimensions
            warped = cv2.resize(img_bgr, (config.WARPED_WIDTH, config.WARPED_HEIGHT))
            
        warped_gray = cv2.cvtColor(warped, cv2.COLOR_BGR2GRAY)
        
        # Extract cells
        for row in range(config.ROWS):
            for col in range(config.COLS):
                cell_idx = page_idx * config.CELLS_PER_PAGE + row * config.COLS + col
                if cell_idx >= total_cells:
                    break
                    
                cells_processed += 1
                display_label, char_str, var_idx = items[cell_idx]
                
                # Compute coordinates of the cell (in pixels)
                cell_x = int((config.MARGIN_LEFT_PT + col * config.CELL_WIDTH_PT) * scale)
                cell_y = int((config.MARGIN_TOP_PT + row * config.CELL_HEIGHT_PT) * scale)
                cell_w = int(config.CELL_WIDTH_PT * scale)
                cell_h = int(config.CELL_HEIGHT_PT * scale)
                
                # Crop cell, avoiding borders and excluding top-left label
                # Tightened crop from 5% to 8% left/right, and 20% top to completely avoid grid borders
                crop_x1 = cell_x + int(cell_w * 0.08)
                crop_x2 = cell_x + int(cell_w * 0.92)
                crop_y1 = cell_y + int(cell_h * 0.20)
                crop_y2 = cell_y + int(cell_h * 0.92)
                
                cell_crop = warped[crop_y1:crop_y2, crop_x1:crop_x2]
                cell_crop_gray = warped_gray[crop_y1:crop_y2, crop_x1:crop_x2]
                
                # Check if cell has significant ink using a fixed threshold.
                # Ink is typically dark (gray value < 200). If we have fewer than 25 dark pixels,
                # the cell is blank/unfilled. This prevents extracting paper noise or grid lines.
                dark_pixel_count = np.sum(cell_crop_gray < 200)
                if dark_pixel_count < 25:
                    continue  # Skip empty cell
                
                # Preprocess cropped cell to find the bounding box of the ink
                # Use Otsu's thresholding to isolate ink
                _, binary = cv2.threshold(cell_crop_gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
                
                # Clean up tiny noise spots
                kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))
                binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel)
                
                # Find bounding box of white pixels (which represent handwritten ink)
                coords = cv2.findNonZero(binary)
                if coords is not None:
                    # Calculate bounding rectangle of ink
                    x, y, w, h = cv2.boundingRect(coords)
                    
                    # Ignore extremely small noise crops (e.g. area < 12 pixels)
                    if w >= 2 and h >= 2 and (w * h) >= 12:
                        # Extract the ink with padding
                        padding = 3
                        x_pad1 = max(0, x - padding)
                        y_pad1 = max(0, y - padding)
                        x_pad2 = min(cell_crop.shape[1], x + w + padding)
                        y_pad2 = min(cell_crop.shape[0], y + h + padding)
                        
                        ink_crop = cell_crop[y_pad1:y_pad2, x_pad1:x_pad2]
                        ink_crop_gray = cell_crop_gray[y_pad1:y_pad2, x_pad1:x_pad2]
                        
                        # Make background transparent:
                        # 1. Stretched grayscale mask
                        bg_level = np.percentile(ink_crop_gray, 95) # estimate paper background level
                        if bg_level < 150: bg_level = 220 # fallback
                        
                        gray_float = ink_crop_gray.astype(float)
                        stretched = np.clip((gray_float / bg_level) * 255.0, 0, 255).astype(np.uint8)
                        
                        # 2. Convert to RGBA
                        # RGB is the original color crop. Alpha is 255 - stretched grayscale
                        # This creates smooth transparent edges where paper was white
                        alpha = 255 - stretched
                        
                        # Clean up low-alpha noise near edges
                        alpha[alpha < 15] = 0
                        
                        # Merge channels
                        b, g, r = cv2.split(ink_crop)
                        rgba = cv2.merge([r, g, b, alpha])
                        
                        # Convert to PIL and save
                        pil_img = Image.fromarray(rgba)
                        
                        # Calculate baseline offset relative to standard baseline position (78% of cell height)
                        cell_baseline_abs = cell_y + int(cell_h * 0.78)
                        crop_bottom_abs = crop_y1 + y_pad2
                        baseline_offset = float(cell_baseline_abs - crop_bottom_abs)
                        
                        library_manager.save_variation(char_str, var_idx, pil_img, baseline_offset)
                        cells_extracted += 1
                        
    if status_callback:
        status_callback(f"Extraction completed. Processed {cells_processed} cells. Successfully extracted {cells_extracted} characters/variations.")
        
    return cells_extracted
