"""Report public dependency revisions and verify the Uzbek ASR release assets.
Only retrieve published weights and file metadata. No remote Python models.
"""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile

ASR = 'ali10x/ovoz-stt-v1-220m'
PODCAST = 'islomov/podcasts_tashkent_dialect_youtube_uzbek_speech_dataset'
FLEURS = 'google/fleurs'


def fetch(url, dest=None):
    args = ['curl', '--proto', '=https', '--proto-redir', '=https', '-fsSL',
            '--max-time', '420', '--retry', '2', url]
    if dest is not None:
        subprocess.run(args + ['-o', str(dest)], check=True)
    else:
        return json.loads(subprocess.check_output(args))


def show(repo, model=False):
    meta = fetch('https://huggingface.co/api/' + ('models/' if model else 'datasets/') + repo)
    sha = meta['sha']
    files = [x['rfilename'] for x in meta['siblings']]
    if repo == FLEURS:
        files = [x for x in files if 'uz_uz' in x]
    print('Source', repo, sha, files[:9], flush=True)
    if model:
        with tempfile.TemporaryDirectory() as tmp:
            for name in ('tokens.json', 'features.onnx', 'ctc.int8.onnx'):
                path = Path(tmp) / name
                fetch(f'https://huggingface.co/{repo}/resolve/{sha}/onnx/{name}', path)
                digest = sha256(path.read_bytes()).hexdigest()
                print('Asset', name, path.stat().st_size, digest, flush=True)
                if name == 'tokens.json':
                    print('Model alphabet', path.read_text()[:480])
                if name.endswith('.onnx'):
                    import onnx
                    model_data = onnx.load(path, load_external_data=False)
                    print('Model inputs / outputs', [x.name for x in model_data.graph.input],
                          [x.name for x in model_data.graph.output], flush=True)


if __name__ == '__main__':
    for item in [PODCAST, FLEURS]:
        try:
            show(item)
        except Exception as exc:
            print('WARN', item, type(exc).__name__)
    show(ASR, model=True)
