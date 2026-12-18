import sys
sys.path.insert(0, '.')
from PIL import Image

# Import the updated canvas after we edit it
# But first let's verify FONT_5X7 covers all characters used in all templates
import json
with open('templates.json') as f:
    d = json.load(f)

all_chars = set()
for t in d['templates']:
    for w in t['widgets']:
        if w.get('type') == 'text':
            all_chars.update(w.get('template', ''))

print("All unique characters in templates:", sorted(list(all_chars)))
