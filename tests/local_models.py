"""Exercise actual local checkpoints on public and synthetic speech, with no user data."""
import sys
from pathlib import Path
from io import BytesIO
import soundfile as sf
from scipy.signal import resample_poly
import math
import numpy as np
import transformers

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from native_models import LocalModels, BASE


def raw(wave):
    x,sr=sf.read(wave,dtype="float32",always_2d=True)
    g=math.gcd(sr,16000)
    return resample_poly(x.mean(axis=1),16000//g,sr//g).astype("<f4").tobytes()


if __name__=="__main__":
    key=sys.argv[1]
    models=LocalModels("cpu")
    print("Model versions",models.torch.__version__,transformers.__version__,flush=True)
    if key=="voice":
        data=models.execute(models.speak,"Bugun Samarqandda havo juda yaxshi.","nilufar_uz",1.,32)
        wave,sr=sf.read(BytesIO(data))
        assert sr==24000 and len(wave)>sr and .01<np.mean(wave**2)**.5<.5
        print("PASS OmniVoice",len(wave)/sr,sr,flush=True)
    else:
        samples=raw(BASE/"webapp/uz.wav")
        result=models.execute(models.hear,samples,"khorezm" if key=="khorezm" else "general")
        print("Result",key,result["text"][:150],flush=True)
        assert result['text'] and result['chunks']
        if key=="uz":
            result=models.execute(models.hear,samples,"general","Toshkent, Samarqand")
            print("Result with context",result["text"][:150],flush=True)
            assert result['text']
        print("PASS",key,flush=True)
