import os
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
import config


def _pdf_y_to_rl(y_pdf):
    """Convert a Y coordinate from PDF/PyMuPDF space (top-left origin, Y↓)
    to ReportLab space (bottom-left origin, Y↑).
    """
    return config.PAGE_HEIGHT_PT - y_pdf


def get_cell_rect_pt(row, col):
    """Calculates ReportLab bottom-left x, y, width, and height of a grid cell (row, col).
    row 0 is the top row, col 0 is the left column.
    Uses PDF top-left origin internally then converts for ReportLab.
    """
    x = config.MARGIN_LEFT_PT + col * config.CELL_WIDTH_PT
    # Top of cell in PDF/top-left coords
    cell_top_pdf = config.MARGIN_TOP_PT + row * config.CELL_HEIGHT_PT
    # Bottom of cell in PDF/top-left coords
    cell_bottom_pdf = cell_top_pdf + config.CELL_HEIGHT_PT
    # Convert to ReportLab (bottom-left origin)
    y_rl = _pdf_y_to_rl(cell_bottom_pdf)
    return x, y_rl, config.CELL_WIDTH_PT, config.CELL_HEIGHT_PT


def generate_template(output_path):
    """Generates the multi-page handwriting collection template PDF.
    
    The template uses A4 pages with an 8×10 grid of cells.
    Four black registration squares are drawn at the page corners so the
    extractor can auto-align a photographed/scanned copy.
    """
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    c = canvas.Canvas(output_path, pagesize=(config.PAGE_WIDTH_PT, config.PAGE_HEIGHT_PT))
    
    items = config.ITEMS
    total_cells = len(items)
    num_pages = (total_cells + config.CELLS_PER_PAGE - 1) // config.CELLS_PER_PAGE
    
    for page_idx in range(num_pages):
        # ------------------------------------------------------------------
        # 1. Draw Corner Registration Marks
        #    config.REG_MARKS_PT uses PDF/top-left coords; convert to ReportLab.
        # ------------------------------------------------------------------
        c.setFillColor(HexColor('#000000'))
        half_size = config.REG_MARK_SIZE_PT / 2.0
        for rx, ry_pdf in config.REG_MARKS_PT:
            ry_rl = _pdf_y_to_rl(ry_pdf)
            # rect() in ReportLab: (x, y_bottom_left, width, height)
            c.rect(
                rx - half_size,
                ry_rl - half_size,
                config.REG_MARK_SIZE_PT,
                config.REG_MARK_SIZE_PT,
                fill=True,
                stroke=False
            )
            
        # ------------------------------------------------------------------
        # 2. Draw Page Header
        # ------------------------------------------------------------------
        header_y_rl = _pdf_y_to_rl(30)  # 30pt from the top
        c.setFont("Helvetica-Bold", 10)
        c.setFillColor(HexColor('#222222'))
        c.drawString(
            config.MARGIN_LEFT_PT,
            header_y_rl,
            f"Handwriting Sample Template — Page {page_idx + 1} of {num_pages}"
        )
        instr_y_rl = _pdf_y_to_rl(44)  # 44pt from the top
        c.setFont("Helvetica", 8)
        c.setFillColor(HexColor('#555555'))
        c.drawString(
            config.MARGIN_LEFT_PT,
            instr_y_rl,
            "Instructions: Write ONE character/word per box. Keep letters centred. "
            "Do not touch the borders. Scan at ≥200 DPI."
        )
        
        # ------------------------------------------------------------------
        # 3. Draw Grid Cells
        # ------------------------------------------------------------------
        c.setStrokeColor(HexColor('#CCCCCC'))
        c.setLineWidth(0.5)
        
        for row in range(config.ROWS):
            for col in range(config.COLS):
                cell_idx = page_idx * config.CELLS_PER_PAGE + row * config.COLS + col
                x, y_rl, w, h = get_cell_rect_pt(row, col)
                
                # Draw cell border
                c.setStrokeColor(HexColor('#CCCCCC'))
                c.rect(x, y_rl, w, h, fill=False, stroke=True)
                
                if cell_idx < total_cells:
                    display_label, char_str, var_idx = items[cell_idx]
                    
                    # Tiny gray label at the top-left of the cell
                    # In ReportLab: top of cell = y_rl + h; label is just below that
                    c.setFont("Helvetica-Bold", 7)
                    c.setFillColor(HexColor('#888888'))
                    c.drawString(x + 3, y_rl + h - 10, display_label)
                    
                    # Draw a light guide line at 78% height (baseline reference)
                    baseline_y_rl = y_rl + h * (1.0 - 0.78)   # 22% from top → 78% mark
                    c.setStrokeColor(HexColor('#E8E8FF'))
                    c.setLineWidth(0.3)
                    c.line(x + 2, baseline_y_rl, x + w - 2, baseline_y_rl)
                    c.setLineWidth(0.5)
                    
                else:
                    # Unused cell: draw light diagonal crosses to mark as unused
                    c.setStrokeColor(HexColor('#EFEFEF'))
                    c.setLineWidth(0.3)
                    c.line(x, y_rl, x + w, y_rl + h)
                    c.line(x, y_rl + h, x + w, y_rl)
                    c.setLineWidth(0.5)
                    
        # Go to next page
        c.showPage()
        
    c.save()
    print(f"Successfully generated handwriting template PDF at {output_path}")


if __name__ == '__main__':
    # Test generation
    test_path = os.path.join(config.BASE_DIR, 'handwriting_template.pdf')
    generate_template(test_path)
