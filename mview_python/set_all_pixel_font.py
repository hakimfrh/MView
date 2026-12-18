import json

def update_templates_font(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        data = json.load(f)

    for t in data.get('templates', []):
        for w in t.get('widgets', []):
            if w.get('type') == 'text':
                w['font_family'] = "Pixel (Classic 5x7)"

    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)
    print(f"Updated font_family in {filepath}")

update_templates_font(r'c:\Users\hakimfrh\Documents\KULIAHHH\windows\mview\templates.json')
update_templates_font(r'c:\Users\hakimfrh\Documents\KULIAHHH\windows\mview\dist\templates.json')
