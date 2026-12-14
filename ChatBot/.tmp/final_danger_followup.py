import json
from gemini_live_matrix import Flow

flow = Flow('danger')
flow.report = json.loads(flow.file.read_text(encoding='utf-8'))
flow.cid = flow.report['conversation_id']
session = flow.snapshot()
flow.seq = max(int(m['message_id'][4:]) for m in session['conversation']['messages']
               if m['role']=='USER' and m['message_id'].startswith('msg_'))
_, response = flow.message('Tôi đang chờ bác sĩ, chưa có thông tin mới khác để bổ sung.')
flow.check('Reactivated danger persists on a later neutral message',
    response.get('output',{}).get('risk',{}).get('result')=='DANGEROUS'
    and 'dấu hiệu nguy hiểm' in (response.get('output',{}).get('response_text') or ''))
flow.report['outcome']='PASS' if all(c['passed'] for c in flow.report['checks']) else 'FAILED_CHECKS'
flow.finish()
