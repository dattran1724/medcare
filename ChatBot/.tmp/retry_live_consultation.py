import json
from gemini_live_matrix import Flow

flow = Flow('conflict_unknown')
flow.report = json.loads(flow.file.read_text(encoding='utf-8'))
flow.cid = flow.report['conversation_id']
flow.report['outcome'] = 'RUNNING'
flow.report['explicit_retry_after_provider_503'] = True
try:
    status, result = flow.request('POST', flow.path + '/consultation')
    flow.report['last_consultation'] = result
    flow.report['continuation_final_status'] = result.get('status')
    flow.report['outcome'] = ('PASS' if status == 200 and result.get('status') == 'READY_FOR_REVIEW'
        and (result.get('safety_check') or {}).get('decision') == 'PASS' else 'RETRY_WITHOUT_FINAL_CONCLUSION')
finally:
    flow.finish()
    print(json.dumps({'scenario':flow.name,'outcome':flow.report['outcome']},ensure_ascii=False),flush=True)
