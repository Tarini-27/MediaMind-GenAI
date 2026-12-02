"""Portable ASR adapter. Heavy backends load only for media containing speech."""
import os, platform
from functools import lru_cache
from pathlib import Path

MLX_MODEL='mlx-community/whisper-large-v3-turbo'


def backend():
    return 'mlx' if platform.system()=='Darwin' and platform.machine().lower()=='arm64' else 'faster-whisper'


@lru_cache(maxsize=2)
def faster_model(model):
    from faster_whisper import WhisperModel
    return WhisperModel(model,device='cpu',compute_type='int8')


def transcribe(audio,language,root):
    if backend()=='mlx':
        try:
            import mlx_whisper
            local=Path(root)/'data/models/whisper-large-v3-turbo'
            model=str(local) if local.is_dir() else MLX_MODEL
            result=mlx_whisper.transcribe(audio,path_or_hf_repo=model,language=language,
                word_timestamps=True,verbose=False,condition_on_previous_text=False,
                temperature=(0.0,0.2),hallucination_silence_threshold=1.0)
            return result,MLX_MODEL
        except (ImportError,OSError):
            # Intel Macs/Windows/Linux always use the CPU backend; an unavailable
            # MLX installation can use it too. Do not turn provider failures into quotes.
            pass
    model=os.environ.get('FASTER_WHISPER_MODEL','large-v3-turbo')
    segments,info=faster_model(model).transcribe(audio,language=language,word_timestamps=True,
        condition_on_previous_text=False,temperature=(0.0,0.2))
    rows=[]
    for segment in segments:
        rows.append({'text':segment.text,'start':segment.start,'end':segment.end,
            'avg_logprob':segment.avg_logprob,'no_speech_prob':segment.no_speech_prob,
            'words':[{'word':w.word,'start':w.start,'end':w.end,'probability':w.probability}
                     for w in (segment.words or [])]})
    return {'language':info.language,'segments':rows},'faster-whisper/'+model
