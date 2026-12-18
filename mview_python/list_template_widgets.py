import json

with open(r'c:\Users\hakimfrh\Documents\KULIAHHH\windows\mview\templates.json') as f:
    d = json.load(f)

for t in d.get('templates', []):
    print(f"\n==================== TEMPLATE: {t.get('name')} ====================")
    for w in t.get('widgets', []):
        if w.get('type') == 'text':
            print(f"  TEXT: {w.get('name'):<15} (x={w.get('x'):2d}, y={w.get('y'):2d}, w={w.get('w'):3d}, h={w.get('h'):2d}) font_size={w.get('font_size')} template='{w.get('template')}'")
        elif w.get('type') in ('progress_bar', 'graph', 'spectrum'):
            print(f"  {w.get('type').upper()}: {w.get('name'):<10} (x={w.get('x'):2d}, y={w.get('y'):2d}, w={w.get('w'):3d}, h={w.get('h'):2d})")
