import sys
sys.path.insert(0, '.')
from engine.canvas import Canvas128x64
from engine.template_manager import TemplateManager
from engine.widget_base import WidgetContext
from core.hardware_monitor import SystemState
from core.media_controller import MediaState
from PIL import Image, ImageFont

orig_init = Canvas128x64._init_fonts

def patched_init(self):
    for size in [7, 8, 9, 10, 11, 12, 14, 16, 20, 24]:
        try:
            self._fonts[size] = ImageFont.truetype("C:/Windows/Fonts/tahoma.ttf", size)
        except Exception:
            self._fonts[size] = ImageFont.load_default()

Canvas128x64._init_fonts = patched_init

tm = TemplateManager()
ctx = WidgetContext(
    system=SystemState(
        cpu_percent=45.0, cpu_temp=58.0, cpu_freq_mhz=3450.0, cpu_count=12,
        gpu_percent=62.0, gpu_temp=60.0, gpu_name="AMD Radeon Graphics",
        vram_percent=45.0, vram_used_gb=3.6, vram_total_gb=8.0,
        ram_percent=68.0, ram_used_gb=10.8, ram_total_gb=16.0,
        disk_percent=72.0, net_down_kbs=1240.0, net_up_kbs=340.0,
        ping_ms=28, uptime_str="03:45:12"
    ),
    media=MediaState(
        title="Midnight City", artist="M83", is_playing=True, volume_percent=75
    ),
    audio_mic={"peak": 0.45, "bands": [0.5]*64},
    audio_output={"peak": 0.82, "bands": [0.7]*64},
    timestamp=1700000000
)

for idx, tmpl in enumerate(tm.templates):
    c = Canvas128x64()
    for w in tmpl.widgets:
        w.render(c, ctx)
    clean_name = tmpl.name.replace(" ", "_").replace("&", "and")
    c.image.resize((512, 256), Image.NEAREST).save(f"tahoma_tmpl_{idx}_{clean_name}.png")
    print(f"Rendered [{idx}] with Tahoma -> tahoma_tmpl_{idx}_{clean_name}.png")
