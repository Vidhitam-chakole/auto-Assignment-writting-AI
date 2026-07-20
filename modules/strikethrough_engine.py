import random
from PIL import ImageDraw

def introduce_spelling_mistake(word):
    """Simulates a spelling mistake by swapping two adjacent characters in a word."""
    if len(word) < 4:
        return word
    # Pick a random index that isn't the first or last character to swap
    idx = random.randint(1, len(word) - 2)
    word_list = list(word)
    word_list[idx], word_list[idx+1] = word_list[idx+1], word_list[idx]
    return "".join(word_list)

def draw_strikethrough(draw_obj, rect, color, opacity=255):
    """Draws a messy pen scribble/cross-out over a word's rectangular bounding box.
    rect: (x, y, w, h) - top-left x, top-left y, width, height in pixels
    color: BGR or RGB tuple
    """
    x, y, w, h = rect
    
    # Calculate a realistic ink color with alpha
    ink_color = (color[0], color[1], color[2], int(opacity))
    
    # Choose a strike-through style:
    # 0: Single messy line
    # 1: Double messy lines
    # 2: Zig-zag scribble
    style = random.choice([0, 1, 2])
    
    # Calculate pen stroke thickness relative to font height
    thickness = max(2, int(h * 0.08))
    
    if style == 0:
        # Single messy line across
        start_x = x - random.uniform(2, 5)
        end_x = x + w + random.uniform(2, 5)
        start_y = y + h/2.0 + random.uniform(-h*0.1, h*0.1)
        end_y = y + h/2.0 + random.uniform(-h*0.1, h*0.1)
        draw_obj.line([(start_x, start_y), (end_x, end_y)], fill=ink_color, width=thickness)
        
    elif style == 1:
        # Double messy lines
        # Line 1 (left to right)
        start_x1 = x - random.uniform(3, 6)
        end_x1 = x + w + random.uniform(3, 6)
        start_y1 = y + h*0.4 + random.uniform(-h*0.08, h*0.08)
        end_y1 = y + h*0.4 + random.uniform(-h*0.08, h*0.08)
        draw_obj.line([(start_x1, start_y1), (end_x1, end_y1)], fill=ink_color, width=thickness)
        
        # Line 2 (right to left, slightly lower)
        start_x2 = x - random.uniform(2, 5)
        end_x2 = x + w + random.uniform(2, 5)
        start_y2 = y + h*0.6 + random.uniform(-h*0.08, h*0.08)
        end_y2 = y + h*0.6 + random.uniform(-h*0.08, h*0.08)
        draw_obj.line([(end_x2, end_y2), (start_x2, start_y2)], fill=ink_color, width=thickness)
        
    else:
        # Zig-zag scribble
        points = []
        n_segments = random.randint(4, 7)
        segment_width = w / n_segments
        
        # Generate points in a zig-zag pattern
        for idx in range(n_segments + 1):
            curr_x = x - 2 + (idx * segment_width) + random.uniform(-2, 2)
            # Alternate high and low points
            if idx % 2 == 0:
                curr_y = y + h*0.3 + random.uniform(-h*0.08, h*0.08)
            else:
                curr_y = y + h*0.7 + random.uniform(-h*0.08, h*0.08)
            points.append((curr_x, curr_y))
            
        # Draw the continuous scribble line
        draw_obj.line(points, fill=ink_color, width=thickness, joint='round')
