import json
from gemini_live_matrix import Flow, OUT, case

source = json.loads((OUT / 'temporal_change.json').read_text(encoding='utf-8'))
flow = Flow('http_guards')
flow.cid = source['conversation_id']
flow.report.update(conversation_id=flow.cid, real_gemini=False,
    scope='Real HTTP guards only; invalid/unauthorized requests must not call a model')
before = flow.snapshot()
cid = case(before)['case_id']
code, _ = flow.request('GET', '/doctor/notifications')
flow.check('Doctor inbox requires login', code == 401)
code, _ = flow.request('POST', f'/doctor/conversations/{flow.cid}/cases/{cid}/accept')
flow.check('Anonymous client cannot take doctor control', code == 401)
code, _ = flow.request('POST', flow.path + '/messages', {'content':'Thiếu mã tin nhắn.'})
flow.check('Missing message ID rejected', code == 422)
code, _ = flow.request('POST', flow.path + '/messages', {'message_id':'invalid_blank', 'content':'  '})
flow.check('Blank message rejected', code == 422)
code, _ = flow.request('POST', flow.path + '/messages/msg_001/retry', {'retry_id':'stale_live_retry'})
flow.check('Stale/nonfailed turn cannot be retried', code == 409)
flow.check('Rejected requests leave clinical session unchanged', before == flow.snapshot())
flow.finish()
print(json.dumps(flow.report['checks'],ensure_ascii=False),flush=True)
