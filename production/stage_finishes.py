"""Split leading KTX2 buffers from glTF Transform's compressed GLB for progressive loading."""
from pathlib import Path
import json
import struct
import sys

source = Path(sys.argv[1])
target = Path(sys.argv[2])
data = source.read_bytes()
length, kind = struct.unpack_from('<I4s',data,12)
assert kind == b'JSON'
model = json.loads(data[20:20+length])
length2, kind2 = struct.unpack_from('<I4s',data,20+length)
assert kind2 == b'BIN\x00'
binary = bytes(data[28+length:28+length+length2])
texture_views = sorted(image['bufferView'] for image in model['images'])
views = model['bufferViews']
assert texture_views == list(range(len(texture_views)))
assert all(x.get('buffer', 0) == 0 for x in views[:len(texture_views)])
first_geometry = min(
    view['extensions']['EXT_meshopt_compression']['byteOffset']
    if 'EXT_meshopt_compression' in view.get('extensions',{}) else view.get('byteOffset',0)
    for view in views[len(texture_views):]
)
assert all(view.get('byteOffset',0)+view['byteLength'] <= first_geometry for view in views[:len(texture_views)])
assert first_geometry % 4 == 0
finishes = {}
for material in model['materials']:
    normal = material.pop('normalTexture',None)
    if not normal:
        continue
    texture = model['textures'][normal['index']]
    image = model['images'][texture['extensions']['KHR_texture_basisu']['source']]
    finish = image['name']+'.ktx2'
    finishes[material['name']] = {'asset':finish,'strength':normal.get('scale',1)}
    view = views[image['bufferView']]
    offset = view.get('byteOffset',0)
    (target.parent/finish).write_bytes(binary[offset:offset+view['byteLength']])
for view in views[len(texture_views):]:
    if view.get('buffer',0) == 0:
        view['byteOffset'] = view.get('byteOffset',0)-first_geometry
    compressed = view.get('extensions',{}).get('EXT_meshopt_compression')
    if compressed and compressed.get('buffer',0) == 0:
        compressed['byteOffset'] = compressed.get('byteOffset',0)-first_geometry
for accessor in model['accessors']:
    assert 'sparse' not in accessor
    if 'bufferView' in accessor:
        accessor['bufferView'] -= len(texture_views)
model['bufferViews'] = views[len(texture_views):]
model['buffers'][0]['byteLength'] -= first_geometry
for key in ('images','textures','samplers'):
    model.pop(key,None)
for key in ('extensionsUsed','extensionsRequired'):
    model[key].remove('KHR_texture_basisu')
model['asset']['extras'] = {'finishes':finishes}
encoded = json.dumps(model,ensure_ascii=False,separators=(',',':')).encode('utf-8')
encoded += b' '*(-len(encoded)%4)
geometry = binary[first_geometry:]
glb = struct.pack('<4sII',b'glTF',2,28+len(encoded)+len(geometry))
glb += struct.pack('<I4s',len(encoded),b'JSON')+encoded
glb += struct.pack('<I4s',len(geometry),b'BIN\x00')+geometry
target.write_bytes(glb)
