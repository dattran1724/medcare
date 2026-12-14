import json
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai

load_dotenv('.env', override=False)
output = Path('docs/gemini_live_flow_20261212')
output.mkdir(parents=True, exist_ok=True)
model = os.getenv('GEMINI_MODEL', 'gemini-2.5-flash-lite').strip()
report = {'scope': 'One real Gemini availability request; no mocked provider', 'model': model,
          'configured_provider': os.getenv('LLM_PROVIDER', 'gemini'),
          'atlas_configured': bool(os.getenv('MONGODB_URI')), 'tavily_configured': bool(os.getenv('TAVILY_API_KEY'))}
started = time.monotonic()
try:
    with genai.Client(api_key=os.environ['GEMINI_API_KEY'], http_options={
            'timeout': 30000, 'retry_options': {'attempts': 1}}) as client:
        response = client.models.generate_content(model=model, contents='Return JSON {"ok":true}.',
            config={'temperature': 0, 'response_mime_type': 'application/json', 'max_output_tokens': 64})
    report.update(status='AVAILABLE', response=response.text)
except Exception as error:
    report.update(status='UNAVAILABLE', http_status=getattr(error, 'code', None), error_type=type(error).__name__)
    details = getattr(error, 'response_json', {}) or {}
    if isinstance(details, dict):
        status = details.get('error', details)
        if isinstance(status, dict):
            report['provider_status'] = status.get('status')
            report['quota_details'] = [item for item in status.get('details', [])
                if 'QuotaFailure' in str(item.get('@type', '')) or 'RetryInfo' in str(item.get('@type', ''))]
report['elapsed_seconds'] = round(time.monotonic() - started, 2)
(output / 'provider_probe.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(report, ensure_ascii=False))
