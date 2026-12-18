import json

def update_templates_file(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        data = json.load(f)

    for t in data.get('templates', []):
        name = t.get('name', '')
        widgets = t.get('widgets', [])

        # 1. Gamer Overclock HUD
        if name == "Gamer Overclock HUD":
            # Filter out HeaderBox and HeaderMask if present
            new_widgets = []
            for w in widgets:
                if w.get('name') in ('HeaderBox', 'HeaderMask', 'MaskInv'):
                    continue
                if w.get('name') == 'HeaderTitle':
                    w['x'] = 0
                    w['y'] = 0
                    w['w'] = 128
                    w['h'] = 9
                    w['font_size'] = 8
                    w['align'] = 'center'
                    w['inverted'] = True
                    new_widgets.append(w)
                elif w.get('name') == 'CenterDivider':
                    w['x'] = 64
                    w['y'] = 10
                    w['w'] = 1
                    w['h'] = 40
                    new_widgets.append(w)
                elif w.get('name') == 'CpuLoadText':
                    w['y'] = 11
                    w['h'] = 8
                    new_widgets.append(w)
                elif w.get('name') == 'CpuLoadBar':
                    w['y'] = 19
                    w['h'] = 4
                    new_widgets.append(w)
                elif w.get('name') == 'CpuTempText':
                    w['y'] = 25
                    w['h'] = 8
                    new_widgets.append(w)
                elif w.get('name') == 'CpuTempBar':
                    w['y'] = 33
                    w['h'] = 4
                    new_widgets.append(w)
                elif w.get('name') == 'CpuClockText':
                    w['y'] = 41
                    w['h'] = 8
                    new_widgets.append(w)
                elif w.get('name') == 'GpuLoadText':
                    w['y'] = 11
                    w['h'] = 8
                    new_widgets.append(w)
                elif w.get('name') == 'GpuLoadBar':
                    w['y'] = 19
                    w['h'] = 4
                    new_widgets.append(w)
                elif w.get('name') == 'GpuTempText':
                    w['y'] = 25
                    w['h'] = 8
                    new_widgets.append(w)
                elif w.get('name') == 'GpuTempBar':
                    w['y'] = 33
                    w['h'] = 4
                    new_widgets.append(w)
                elif w.get('name') == 'GpuVramText':
                    w['y'] = 41
                    w['h'] = 8
                    new_widgets.append(w)
                elif w.get('name') == 'FooterDivider':
                    w['y'] = 50
                    new_widgets.append(w)
                elif w.get('name') in ('RamFooter', 'SysFooter'):
                    w['y'] = 53
                    w['h'] = 8
                    new_widgets.append(w)
                else:
                    new_widgets.append(w)
            t['widgets'] = new_widgets

        # 2. Gamer Telemetry Bar Rack
        elif name == "Gamer Telemetry Bar Rack":
            new_widgets = []
            for w in widgets:
                if w.get('name') in ('HeaderBox', 'HeaderMask', 'MaskInv'):
                    continue
                if w.get('name') == 'HeaderTitle':
                    w['x'] = 0
                    w['y'] = 0
                    w['w'] = 128
                    w['h'] = 9
                    w['font_size'] = 8
                    w['align'] = 'center'
                    w['inverted'] = True
                    new_widgets.append(w)
                elif w.get('name') in ('CpuRowText', 'CpuClockText'):
                    w['y'] = 10
                    w['h'] = 8
                    new_widgets.append(w)
                elif w.get('name') == 'CpuWideBar':
                    w['y'] = 18
                    w['h'] = 4
                    new_widgets.append(w)
                elif w.get('name') in ('GpuRowText', 'GpuVramText'):
                    w['y'] = 24
                    w['h'] = 8
                    new_widgets.append(w)
                elif w.get('name') == 'GpuWideBar':
                    w['y'] = 32
                    w['h'] = 4
                    new_widgets.append(w)
                elif w.get('name') in ('RamRowText', 'PingRowText'):
                    w['y'] = 38
                    w['h'] = 8
                    new_widgets.append(w)
                elif w.get('name') == 'RamWideBar':
                    w['y'] = 46
                    w['h'] = 4
                    new_widgets.append(w)
                elif w.get('name') == 'FooterDivider':
                    w['y'] = 52
                    new_widgets.append(w)
                elif w.get('name') in ('DiskFooter', 'UptimeFooter'):
                    w['y'] = 54
                    w['h'] = 8
                    w['font_size'] = 8
                    new_widgets.append(w)
                else:
                    new_widgets.append(w)
            t['widgets'] = new_widgets

        # 3. Now Playing Studio HUD
        elif name == "Now Playing Studio HUD":
            for w in widgets:
                if w.get('name') == 'BigTitle':
                    w['y'] = 1
                    w['h'] = 15
                    w['font_size'] = 11
                elif w.get('name') == 'Artist':
                    w['y'] = 18
                    w['h'] = 11
                    w['font_size'] = 9
                elif w.get('name') == 'TrackBar':
                    w['y'] = 33
                    w['h'] = 7
                elif w.get('name') in ('StatusTxt', 'VolPercent'):
                    w['y'] = 48
                    w['h'] = 10
                    w['font_size'] = 9
                elif w.get('name') in ('PlayStateIcon', 'VolIcon'):
                    w['y'] = 49

        # 4. Cyberpunk Clock & Battery
        elif name == "Cyberpunk Clock & Battery":
            for w in widgets:
                if w.get('name') == 'BigClock':
                    w['y'] = 4
                    w['h'] = 22
                    w['font_size'] = 16
                elif w.get('name') == 'DateDay':
                    w['y'] = 28
                    w['h'] = 10
                    w['font_size'] = 8
                elif w.get('name') == 'ClockLine':
                    w['y'] = 41
                elif w.get('name') in ('BatteryPC', 'BatteryESP'):
                    w['y'] = 46

        # 5. System Performance Master
        elif name == "System Performance Master":
            for w in widgets:
                if w.get('name') == 'CpuLabel':
                    w['y'] = 1
                    w['h'] = 9
                    w['font_size'] = 8
                elif w.get('name') == 'CpuBar':
                    w['y'] = 2
                    w['h'] = 7
                elif w.get('name') == 'RamLabel':
                    w['y'] = 12
                    w['h'] = 9
                    w['font_size'] = 8
                elif w.get('name') == 'RamBar':
                    w['y'] = 13
                    w['h'] = 7
                elif w.get('name') == 'CpuGraph':
                    w['y'] = 23
                    w['h'] = 24
                elif w.get('name') in ('NetSpeed', 'DiskUsage'):
                    w['y'] = 52
                    w['h'] = 9
                    w['font_size'] = 8

    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)
    print(f"Updated {filepath}")

update_templates_file(r'c:\Users\hakimfrh\Documents\KULIAHHH\windows\mview\templates.json')
update_templates_file(r'c:\Users\hakimfrh\Documents\KULIAHHH\windows\mview\dist\templates.json')
