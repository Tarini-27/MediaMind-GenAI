"""Current OpenRouter client and Unicode tokenization; no legacy media uploader."""
import json,math,os,time,unicodedata,urllib.error,urllib.request
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field

class Config(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    provider:Literal['openrouter']='openrouter'
    extraction_model:str='google/gemini-3.1-flash-lite'
    embedding_model:str='openai/text-embedding-3-small'
    timeout_seconds:int=Field(default=120,ge=1,le=180)
    attempts:int=Field(default=3,ge=1,le=3)

def unicode_tokens(text):
    """Keep Unicode combining marks attached to Devanagari and other words."""
    normalized = unicodedata.normalize('NFKC', text).casefold()
    return ''.join(ch if unicodedata.category(ch)[0] in 'LMN' else ' ' for ch in normalized).split()

class OpenRouter:
    def __init__(self, config, key='', trace=None):
            self.config = config
            self.key = key or os.environ.get('OPENROUTER_API_KEY', '')
            self.trace = trace if trace is not None else []

    def request(self, endpoint, payload):
            if not self.key:
                raise ValueError('OpenRouter key required. Use --prompt-key or OPENROUTER_API_KEY.')
            for attempt in range(self.config.attempts):
                started = time.monotonic()
                event = {'kind': 'provider_call', 'endpoint': endpoint, 'model': payload['model'], 'attempt': attempt + 1}
                try:
                    request = urllib.request.Request('https://openrouter.ai/api/v1/' + endpoint,
                        data=json.dumps(payload).encode(), headers={
                            'Authorization': 'Bearer ' + self.key, 'Content-Type': 'application/json'})
                    with urllib.request.urlopen(request, timeout=self.config.timeout_seconds) as response:
                        result = json.load(response)
                    if not isinstance(result, dict) or result.get('error'):
                        raise ValueError('Provider returned an error or invalid response.')
                    usage = result.get('usage') or {}
                    event.update(ok=True, usage={k: usage[k] for k in
                        ('input_tokens', 'output_tokens', 'prompt_tokens', 'completion_tokens', 'total_tokens', 'cost') if k in usage})
                    return result
                except urllib.error.HTTPError as error:
                    code = error.code
                    error.close()
                    event.update(ok=False, http_status=code)
                    if code not in (429, 500, 502, 503, 504) or attempt + 1 == self.config.attempts:
                        raise ValueError(f'OpenRouter HTTP {code}; check credits, model permissions and media support.') from None
                except (urllib.error.URLError, TimeoutError):
                    event.update(ok=False, error='NETWORK_ERROR')
                    if attempt + 1 == self.config.attempts:
                        raise ValueError('OpenRouter network request failed after bounded retries.') from None
                except (ValueError, TypeError):
                    event.update(ok=False, error='INVALID_PROVIDER_RESPONSE')
                    raise ValueError('OpenRouter returned an invalid or unsuccessful response.') from None
                finally:
                    event['elapsed_seconds'] = round(time.monotonic() - started, 3)
                    self.trace.append(event)
                time.sleep(2 ** (attempt + 1))

    def embed(self, texts):
            result = self.request('embeddings', {'model': self.config.embedding_model, 'input': texts})
            try:
                items = sorted(result['data'], key=lambda r: r['index'])
                if [i['index'] for i in items] != list(range(len(texts))):
                    raise ValueError('Missing or repeated embedding indexes.')
                vectors = [r['embedding'] for r in items]
                validate_vectors(vectors, len(texts))
                return vectors
            except (KeyError, TypeError, ValueError):
                raise ValueError('Embedding response has invalid indexes, dimensions or values.') from None

def validate_vectors(vectors, count):
    if len(vectors) != count or not vectors or not isinstance(vectors[0], list) or not vectors[0]:
        raise ValueError('Missing embeddings.')
    width = len(vectors[0])
    for vector in vectors:
        if not isinstance(vector, list) or len(vector) != width or not all(
            type(v) in (int, float) and math.isfinite(v) for v in vector):
            raise ValueError('Invalid embedding values or inconsistent dimensions.')
        if not any(vector):
            raise ValueError('Zero embeddings are not searchable.')
