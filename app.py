import os
import uuid
import threading
import json

from flask import Flask, request, jsonify, send_file, render_template, send_from_directory

import config
from modules.template_generator import generate_template
from modules.library_manager import LibraryManager
from modules.handwriting_extractor import extract_handwriting
from modules.pdf_processor import PDFProcessor
from modules.layout_engine import LayoutEngine
from modules.randomness_engine import RandomnessEngine
from modules.handwriting_renderer import HandwritingRenderer
from modules.pdf_exporter import export_pages_to_pdf

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 100 MB upload limit

# ─── Shared state ────────────────────────────────────────────────────────────
# Paths for the most recently generated outputs (single-user app)
_last_output_pdf = None        # path to the last handwritten PDF
_last_preview_paths = []       # list of preview JPEG paths (one per page)
_template_pdf_path = os.path.join(config.BASE_DIR, 'handwriting_template.pdf')

# Global library instance
_lib = LibraryManager()


# ─── Helper ──────────────────────────────────────────────────────────────────

def _save_upload(file_obj, subfolder='uploads', suffix='.pdf'):
    """Saves an uploaded FileStorage object and returns its absolute path."""
    os.makedirs(os.path.join(config.BASE_DIR, subfolder), exist_ok=True)
    filename = str(uuid.uuid4()) + suffix
    path = os.path.join(config.BASE_DIR, subfolder, filename)
    file_obj.save(path)
    return path


def _save_page_previews(rendered_images):
    """Saves rendered PIL page images as JPEGs for the web preview.
    Returns a list of URL paths like /preview/<filename>.
    """
    preview_dir = os.path.join(config.BASE_DIR, 'static', 'previews')
    os.makedirs(preview_dir, exist_ok=True)

    # Clean up old previews to save disk space
    for old_file in os.listdir(preview_dir):
        try:
            os.remove(os.path.join(preview_dir, old_file))
        except Exception:
            pass

    url_paths = []
    for idx, img in enumerate(rendered_images):
        fname = f'page_{idx + 1:03d}.jpg'
        fpath = os.path.join(preview_dir, fname)
        # Save a slightly lower-res version for fast preview
        preview_img = img.copy()
        preview_img.thumbnail((900, 1300))
        preview_img.save(fpath, 'JPEG', quality=88)
        url_paths.append(f'/static/previews/{fname}')

    return url_paths


# ─── Routes ──────────────────────────────────────────────────────────────────

@app.route('/')
def index():
    """Serve the main web UI."""
    return render_template('index.html')


@app.route('/download-template')
def download_template():
    """Generate (if needed) and serve the blank handwriting template PDF."""
    global _template_pdf_path
    if not os.path.exists(_template_pdf_path):
        generate_template(_template_pdf_path)
    return send_file(
        _template_pdf_path,
        as_attachment=True,
        download_name='handwriting_template.pdf',
        mimetype='application/pdf'
    )


@app.route('/library-stats')
def library_stats():
    """Return JSON with handwriting library coverage statistics."""
    stats = _lib.get_completeness_stats()
    return jsonify(stats)


@app.route('/upload-template', methods=['POST'])
def upload_template():
    """Accept a filled handwriting template PDF and run the extraction pipeline."""
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400

    file = request.files['file']
    if not file.filename.lower().endswith('.pdf'):
        return jsonify({'error': 'Only PDF files are accepted'}), 400

    # Save uploaded file
    pdf_path = _save_upload(file, suffix='.pdf')

    # Run extraction (blocking — this takes a few seconds)
    log_messages = []

    def status_cb(msg):
        log_messages.append(msg)

    try:
        extracted_count = extract_handwriting(pdf_path, _lib, status_cb)
    except Exception as e:
        return jsonify({'error': f'Extraction failed: {str(e)}'}), 500
    finally:
        # Clean up the uploaded temp file
        try:
            os.remove(pdf_path)
        except Exception:
            pass

    stats = _lib.get_completeness_stats()
    return jsonify({
        'extracted_count': extracted_count,
        'stats': stats,
        'log': log_messages
    })


@app.route('/convert', methods=['POST'])
def convert():
    """Accept an assignment PDF + settings, run the full pipeline, return preview URLs."""
    global _last_output_pdf, _last_preview_paths

    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400

    file = request.files['file']
    if not file.filename.lower().endswith('.pdf'):
        return jsonify({'error': 'Only PDF files are accepted'}), 400

    # Check library has some content
    stats = _lib.get_completeness_stats()
    if stats['total_extracted'] == 0:
        return jsonify({
            'error': 'Handwriting library is empty. Please upload a filled template first.'
        }), 400

    # Read settings from form
    paper_style       = request.form.get('paper_style', 'ruled')
    ink_color         = request.form.get('ink_color', 'blue-black')
    font_size         = float(request.form.get('font_size', 13.0))
    rotation          = float(request.form.get('rotation', 2.0))
    slant             = float(request.form.get('slant', 0.03))
    strikethrough_rate = float(request.form.get('strikethrough_rate', 0.015))

    # Save uploaded assignment PDF
    pdf_path = _save_upload(file, suffix='.pdf')

    try:
        # 1. Parse document structure
        processor = PDFProcessor()
        doc_pages = processor.process_pdf(pdf_path)

        # 2. Layout
        rand_eng = RandomnessEngine(rotation_max=rotation, slant_max=slant)
        layout_eng = LayoutEngine(
            library_manager=_lib,
            default_font_size=font_size,
            strikethrough_rate=strikethrough_rate
        )
        layout_pages = layout_eng.layout_document(doc_pages, rand_eng)

        if not layout_pages:
            return jsonify({'error': 'No text could be extracted from the PDF.'}), 400

        # 3. Render
        renderer = HandwritingRenderer(
            library_manager=_lib,
            paper_style=paper_style,
            ink_color=ink_color
        )
        rendered_pages = renderer.render_pages(layout_pages, rand_eng)

        # 4. Export PDF
        out_filename = f'handwritten_{uuid.uuid4().hex[:8]}.pdf'
        out_path = os.path.join(config.OUTPUT_DIR, out_filename)
        export_pages_to_pdf(rendered_pages, out_path)
        _last_output_pdf = out_path

        # 5. Save page previews
        _last_preview_paths = _save_page_previews(rendered_pages)

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Conversion failed: {str(e)}'}), 500
    finally:
        try:
            os.remove(pdf_path)
        except Exception:
            pass

    return jsonify({
        'pages': _last_preview_paths,
        'page_count': len(_last_preview_paths)
    })


@app.route('/download-result')
def download_result():
    """Serve the most recently generated handwritten PDF for download."""
    if not _last_output_pdf or not os.path.exists(_last_output_pdf):
        return jsonify({'error': 'No output PDF available yet. Please run a conversion first.'}), 404

    return send_file(
        _last_output_pdf,
        as_attachment=True,
        download_name='handwritten_output.pdf',
        mimetype='application/pdf'
    )


@app.route('/static/previews/<path:filename>')
def serve_preview(filename):
    """Serve preview images from the static/previews directory."""
    preview_dir = os.path.join(config.BASE_DIR, 'static', 'previews')
    return send_from_directory(preview_dir, filename)


# ─── Entry point ─────────────────────────────────────────────────────────────

if __name__ == '__main__':
    # Pre-generate the blank template PDF on startup so the download button works immediately
    if not os.path.exists(_template_pdf_path):
        print('Generating blank handwriting template PDF...')
        generate_template(_template_pdf_path)
        print('Done.')

    print('\n' + '='*55)
    print('  Handwriting PDF Converter')
    print('  Open: http://localhost:5000')
    print('='*55 + '\n')
    app.run(host='0.0.0.0', port=5000, debug=False)
