import argparse
import json

from gemini_live_matrix import ANSWERS, Flow, advance, case, response_to

parser = argparse.ArgumentParser()
parser.add_argument('scenario')
args = parser.parse_args()
flow = Flow(args.scenario)
flow.report = json.loads(flow.file.read_text(encoding='utf-8'))
flow.cid = flow.report['conversation_id']
flow.report['prior_intake_outcome'] = flow.report.get('outcome')
flow.report['outcome'] = 'RUNNING'
flow.report['continued_with_fixed_synthetic_profile'] = True
ANSWERS['aggravating_factors'] = ('Căng thẳng và thiếu ngủ làm cơn đau tăng nhẹ. Tôi không thấy yếu tố nào khác làm đau tăng. '
    'Đi lại, ho, gắng sức, cúi người hoặc đổi tư thế không làm đau tăng.')
if args.scenario == 'conflict_correction':
    ANSWERS['location'] = 'Đau ở vùng gáy, tôi đã đính chính không phải ở trán.'
    ANSWERS['character'] = 'Đau âm ỉ kiểu siết nhẹ vùng gáy, không giật theo nhịp mạch.'
if args.scenario == 'conflict_unknown':
    ANSWERS['location'] = 'Tôi không xác nhận được vị trí đau cụ thể.'
    ANSWERS['character'] = 'Đau âm ỉ kiểu siết nhẹ, không giật theo nhịp mạch.'
if args.scenario == 'offtopic_unknown':
    ANSWERS['surgical_history'] = 'Tôi đã phẫu thuật ruột thừa năm 2019.'
try:
    session = flow.snapshot()
    flow.seq = max((int(m['message_id'][4:]) for m in session['conversation']['messages']
                    if m['role'] == 'USER' and m['message_id'].startswith('msg_')), default=0)
    last = session['conversation']['messages'][-1]
    if last.get('asked_conflicts'):
        asked = set(last['asked_conflicts'])
        targets = {c['proposed']['field'] for c in session['conflicts'] if c['proposed']['fact_id'] in asked}
        if 'present_illness.severity' in targets:
            content = 'Thông tin ban đầu về mức độ đau nhẹ là đúng. Tôi muốn giữ nguyên thông tin mức độ nhẹ đã lưu.'
        elif 'present_illness.course' in targets:
            content = 'Tôi giữ nguyên thông tin diễn tiến đã lưu lúc đầu: tình trạng nhìn chung không thay đổi.'
        else:
            content = 'Tôi không nhớ rõ vị trí đau, chưa thể xác nhận là trán hay gáy. Đây là thông tin tôi không biết.'
    else:
        content = response_to(last.get('asked_requirements') or [{'reason':last.get('content','')}])
    _, reply = flow.message(content)
    final = advance(flow, reply)
    flow.report['continuation_final_status'] = final.get('status') or final.get('output',{}).get('status')
finally:
    flow.finish()
    print(json.dumps({'scenario':args.scenario,'outcome':flow.report['outcome'],
                      'final_status':flow.report.get('continuation_final_status')},ensure_ascii=False),flush=True)
