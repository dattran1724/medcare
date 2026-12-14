import json
from pathlib import Path

root = Path('docs/gemini_live_flow_20261212')
summary, lines = [], ['KIỂM THỬ API THẬT — GEMINI / ATLAS / TAVILY',
    'Ngày 2026-12-12. Bệnh nhân và nội dung bác sĩ là dữ liệu kiểm thử giả lập; phản hồi AI là từ Gemini thật.',
    'Không thay agent, provider, RAG hoặc state. Khoảng cách giữa lượt gọi Gemini tối thiểu 20 giây; có nhiều hội thoại chạy đồng thời. Nhóm http_guards chỉ kiểm tra HTTP, không gọi model.', '']
for path in sorted(root.glob('*.json')):
    if path.name in {'provider_probe.json', 'summary.json'}:
        continue
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, dict) or 'requests' not in data:
        continue
    requests = data.get('requests', [])
    lines += ['=' * 70, path.stem, 'Hội thoại: ' + str(data.get('conversation_id')), '']
    result = dict(scenario=path.stem, outcome=data.get('outcome', 'PASS' if data.get('completed') else
                  'FAILED_NO_USER_CONCLUSION' if 'saved_history' in data else 'RUNNING_OR_INCOMPLETE'),
                  conversation_id=data.get('conversation_id'), requests=len(requests), ai_messages=0,
                  agent2_statuses=[], agent3_decisions=[], rag_sources=[], errors=[], checks=data.get('checks', []))
    for entry in requests:
        if entry['method'] != 'POST':
            continue
        body, response = entry.get('input'), entry.get('response', {})
        if 'response' not in entry:
            lines += ['ĐANG CHỜ: ' + entry['path'], '']
            continue
        output = response.get('output', response)
        lines += [entry['method'] + ' ' + entry['path'], 'HTTP ' + str(entry.get('http_status')) + ' — ' + str(entry.get('elapsed_seconds')) + ' giây',
                  'INPUT: ' + json.dumps(body, ensure_ascii=False),
                  'STATUS: ' + str(output.get('status')) + ' | NEXT: ' + str(output.get('next_action'))]
        text = output.get('response_text') or output.get('draft_response') or (
            output.get('summary') if output.get('purpose') == 'DOCTOR_SUMMARY' else None)
        if text:
            audience = 'TÓM TẮT NỘI BỘ CHO BÁC SĨ' if output.get('purpose') == 'DOCTOR_SUMMARY' else 'AI'
            lines += [audience + ':', text]
            result['ai_messages'] += audience == 'AI'
        elif response.get('user_notice'):
            lines += ['THÔNG BÁO: ' + response['user_notice']]
        if output.get('error'):
            result['errors'].append(output['error'])
            lines += ['LỖI: ' + json.dumps(output['error'], ensure_ascii=False)]
        if entry['path'].endswith('/consultation'):
            result['agent2_statuses'].append(dict(purpose=output.get('purpose'), status=output.get('status')))
            if output.get('safety_check'):
                result['agent3_decisions'].append(output['safety_check'].get('decision'))
            if output.get('evidence_review'):
                lines += ['ĐÁNH GIÁ NGUỒN: ' + json.dumps(output['evidence_review'], ensure_ascii=False)]
            if output.get('conflict_impacts'):
                lines += ['ẢNH HƯỞNG CONFLICT: ' + json.dumps(output['conflict_impacts'], ensure_ascii=False)]
        for source in output.get('rag_sources', []):
            if source not in result['rag_sources']:
                result['rag_sources'].append(source)
        rag = response.get('rag')
        if rag:
            lines += ['RAG AGENT 1: ' + str(rag.get('status')) + ' / ' + str(rag.get('retrieval_source'))]
        lines += ['']
    lines += ['KẾT QUẢ KIỂM TRA: ' + json.dumps(data.get('checks', []), ensure_ascii=False),
              'OUTCOME: ' + str(result['outcome']), '']
    summary.append(result)
(root / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
(root / 'transcripts.txt').write_text('\n'.join(lines), encoding='utf-8')
print(json.dumps([{k:r[k] for k in ('scenario','outcome','requests','ai_messages','agent2_statuses','agent3_decisions')} for r in summary], ensure_ascii=False))
