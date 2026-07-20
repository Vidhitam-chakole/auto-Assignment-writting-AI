import os
import argparse
import config
from modules.template_generator import generate_template
from modules.library_manager import LibraryManager
from modules.handwriting_extractor import extract_handwriting
from modules.pdf_processor import PDFProcessor
from modules.layout_engine import LayoutEngine
from modules.randomness_engine import RandomnessEngine
from modules.handwriting_renderer import HandwritingRenderer
from modules.pdf_exporter import export_pages_to_pdf

def cmd_generate_template(args):
    path = args.output or os.path.join(config.BASE_DIR, 'handwriting_template.pdf')
    generate_template(path)
    print(f"Generated blank handwriting template at: {path}")

def cmd_extract(args):
    if not os.path.exists(args.template_pdf):
        print(f"Error: Template PDF not found at {args.template_pdf}")
        return
        
    lib = LibraryManager()
    print("Starting handwriting extraction...")
    
    def status_cb(msg):
        print(f"  [Extractor] {msg}")
        
    extracted_cnt = extract_handwriting(args.template_pdf, lib, status_cb)
    print(f"Finished. Extracted {extracted_cnt} variations. Check your library completeness using stats.")
    
    stats = lib.get_completeness_stats()
    print(f"Completeness stats: {stats['total_extracted']} / {stats['total_cells']} cells successfully extracted.")

def cmd_convert(args):
    if not os.path.exists(args.input_pdf):
        print(f"Error: Input PDF not found at {args.input_pdf}")
        return
        
    lib = LibraryManager()
    stats = lib.get_completeness_stats()
    if stats['total_extracted'] == 0:
        print("Error: Handwriting library is empty! Please upload a filled template and run 'extract' first.")
        return
        
    print(f"Parsing input PDF: {args.input_pdf}...")
    processor = PDFProcessor()
    doc_pages = processor.process_pdf(args.input_pdf)
    
    print("Laying out text...")
    layout_eng = LayoutEngine(
        library_manager=lib,
        default_font_size=args.font_size,
        strikethrough_rate=args.strikethrough_rate
    )
    
    rand_eng = RandomnessEngine(
        rotation_max=args.rotation,
        slant_max=args.slant
    )
    
    layout_pages = layout_eng.layout_document(doc_pages, rand_eng)
    
    print("Rendering handwriting...")
    renderer = HandwritingRenderer(
        library_manager=lib,
        paper_style=args.paper_style,
        ink_color=args.ink_color
    )
    
    rendered_pages = renderer.render_pages(layout_pages, rand_eng)
    
    out_path = args.output or os.path.join(config.OUTPUT_DIR, 'handwritten_output.pdf')
    print(f"Saving output PDF to {out_path}...")
    export_pages_to_pdf(rendered_pages, out_path)
    print("Success!")

def main():
    parser = argparse.ArgumentParser(description="PDF to Handwriting CLI Converter")
    subparsers = parser.add_subparsers(dest="command", help="Sub-commands")
    
    # 1. template generator command
    parser_temp = subparsers.add_parser("generate-template", help="Generate a blank handwriting template PDF")
    parser_temp.add_argument("-o", "--output", help="Output path (default: handwriting_template.pdf)")
    
    # 2. extract command
    parser_ext = subparsers.add_parser("extract", help="Extract handwriting from a filled template PDF")
    parser_ext.add_argument("template_pdf", help="Path to filled and scanned template PDF")
    
    # 3. convert command
    parser_conv = subparsers.add_parser("convert", help="Convert digital PDF to handwritten PDF")
    parser_conv.add_argument("input_pdf", help="Path to input digital or scanned PDF")
    parser_conv.add_argument("-o", "--output", help="Output path for handwritten PDF")
    parser_conv.add_argument("--paper-style", choices=['blank', 'ruled'], default='ruled', help="Paper style (default: ruled)")
    parser_conv.add_argument("--ink-color", choices=['blue', 'black', 'blue-black', 'red', 'original'], default='blue-black', help="Ink color (default: blue-black)")
    parser_conv.add_argument("--font-size", type=float, default=13.0, help="Handwriting size in points (default: 13.0)")
    parser_conv.add_argument("--strikethrough-rate", type=float, default=0.015, help="Rate of spelling mistakes & strike-throughs (default: 0.015)")
    parser_conv.add_argument("--rotation", type=float, default=2.0, help="Max letter rotation in degrees (default: 2.0)")
    parser_conv.add_argument("--slant", type=float, default=0.03, help="Max letter slant/shear factor (default: 0.03)")
    
    args = parser.parse_args()
    
    if args.command == "generate-template":
        cmd_generate_template(args)
    elif args.command == "extract":
        cmd_extract(args)
    elif args.command == "convert":
        cmd_convert(args)
    else:
        parser.print_help()

if __name__ == '__main__':
    main()
