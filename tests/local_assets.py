"""Inspect the public checkpoints before fixing revisions in local builds."""
from pathlib import Path
from hashlib import sha256
import tempfile

import onnx
from uz_assets import fetch

for repo in ('qirol4006/Whisper-3-turbo-uzbek','ruzikajon/xorazm-whisper-turbo','k2-fsa/OmniVoice','Alex13/sherpa-onnx-gigaam-uzbek-600m'):
    meta=fetch('https://huggingface.co/api/models/'+repo)
    print('Source',repo,meta['sha'], [x['rfilename'] for x in meta['siblings'] if 'adapter' not in x['rfilename']][:30],flush=True)
info=fetch('https://pypi.org/pypi/omnivoice/json')['info']
print('Model library',info['version'],[x for x in info['requires_dist'] if 'extra' not in x],flush=True)
with tempfile.TemporaryDirectory() as d:
    for file in ['tokens.txt','model.int8.onnx']:
        path=Path(d)/file
        fetch(f"https://huggingface.co/{repo}/resolve/{meta['sha']}/{file}",path)
        with path.open('rb') as stream:
            import hashlib
            print('Asset',file,path.stat().st_size,hashlib.file_digest(stream,'sha256').hexdigest(),flush=True)
        if file.endswith('.txt'):
            print('Model alphabet',repr(path.read_text()))
        else:
            graph=onnx.load(path,load_external_data=False)
            print('Model meta',[(x.key,x.value[:110]) for x in graph.metadata_props])
            for x in [*graph.graph.input,*graph.graph.output]:
                print('Model spec',x.name,x.type.tensor_type.elem_type,[d.dim_value or d.dim_param for d in x.type.tensor_type.shape.dim])
