import io
import fitz
import config

def export_pages_to_pdf(rendered_images, output_pdf_path):
    """Compiles a list of rendered PIL Images (RGB) into a single print-ready PDF.
    Saves the PDF to the specified output path.
    """
    doc = fitz.open()
    
    for img in rendered_images:
        # Save PIL Image as JPEG bytes in memory with high quality
        img_byte_arr = io.BytesIO()
        img.save(img_byte_arr, format='JPEG', quality=95)
        img_bytes = img_byte_arr.getvalue()
        
        # Create a new A4 page
        page = doc.new_page(width=config.PAGE_WIDTH_PT, height=config.PAGE_HEIGHT_PT)
        
        # Insert the image to cover the entire page
        rect = fitz.Rect(0, 0, config.PAGE_WIDTH_PT, config.PAGE_HEIGHT_PT)
        page.insert_image(rect, stream=img_bytes)
        
    doc.save(output_pdf_path)
    doc.close()
    print(f"Successfully exported handwritten PDF to {output_pdf_path}")
