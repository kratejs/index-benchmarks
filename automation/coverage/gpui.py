import json
from pathlib import Path
from statistics import median
from record import save

data = json.loads(Path('gpui.json').read_text())
if data['window'] != 'gpui' or data['renderer'] != 'native':
    raise ValueError('wrong renderer')
rows = [dict(first_paint_ms=r['startup']['first_paint_ms'],
             working_set_mib=r['startup']['memory']['total_resident_bytes']/1048576,
             input_ms=median(x['input_to_paint_ms'] for x in r['input']['samples']))
        for r in data['rounds']]
save('native','gpui','krate-native-gpui',data['build']['sha'][:10],
     'Krate desktop fixture on Windows x64. Three debug shell launches. Native frame log verifies presentation. Memory is the process tree working set.',
     rows, revision=data['build']['sha'])
