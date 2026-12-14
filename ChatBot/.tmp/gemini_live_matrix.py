"""Real HTTP scenarios. No agent, model, retrieval or clinical state is replaced."""
import argparse
import http.cookiejar
import json
import secrets
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPCookieProcessor, Request, build_opener
from uuid import uuid4

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from test_api_real_vi import ANSWERS, response_to

load_dotenv(ROOT / '.env', override=False)
sys.stdout.reconfigure(encoding='utf-8')
OUT = ROOT / 'docs' / 'gemini_live_flow_20261212'
OUT.mkdir(exist_ok=True)
BASE = 'http://127.0.0.1:8769'


class Flow:
    def __init__(self, name):
        self.name, self.cid, self.seq, self.last_post = name, None, 0, 0
        self.http = build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.file = OUT / (name + '.json')
        self.report = dict(name=name, real_http=True, real_gemini=True, synthetic_patient=True,
                           requests=[], checks=[], outcome='RUNNING')
    def save(self):
        temporary = self.file.with_suffix('.tmp')
        temporary.write_text(json.dumps(self.report, ensure_ascii=False, indent=2), encoding='utf-8')
        temporary.replace(self.file)
    def request(self, method, path, body=None):
        if method == 'POST':
            time.sleep(max(0, self.last_post + 5 - time.monotonic()))
        shown = body if not path.startswith('/auth/') else {'email': body.get('email'), 'password': '[REDACTED]'}
        entry = dict(method=method, path=path, input=shown, started_at=datetime.now(timezone.utc).isoformat(),
                     completed=False)
        self.report['requests'].append(entry)
        self.save()
        started = time.monotonic()
        try:
            raw = json.dumps(body, ensure_ascii=False).encode('utf-8') if body is not None else None
            request = Request(BASE + path, data=raw, method=method, headers={'Content-Type': 'application/json'})
            with self.http.open(request, timeout=900) as response:
                status, data = response.status, json.load(response)
        except HTTPError as error:
            status = error.code
            data = json.loads(error.read().decode('utf-8'))
        except (TimeoutError, URLError) as error:
            status, data = 0, {'transport_error': type(error).__name__}
        entry.update(completed=True, http_status=status, elapsed_seconds=round(time.monotonic()-started, 2), response=data)
        self.last_post = time.monotonic() if method == 'POST' else self.last_post
        self.save()
        if method == 'POST':
            result = data.get('output', data)
            print(json.dumps(dict(scenario=self.name, path=path, input=shown, http_status=status,
                status=result.get('status'), next_action=result.get('next_action'),
                ai=result.get('response_text') or result.get('draft_response'), error=result.get('error'),
                rag=data.get('rag', {}).get('retrieval_source') if data.get('rag') else None), ensure_ascii=False), flush=True)
        return status, data
    def check(self, name, condition):
        self.report['checks'].append(dict(name=name, passed=bool(condition)))
        self.save()
    def create(self):
        status, session = self.request('POST', '/conversations', dict(patient_id='live_' + self.name + '_' + uuid4().hex[:10]))
        if status != 201:
            raise RuntimeError('Conversation creation failed')
        self.cid = session['conversation']['conversation_id']
        self.report['conversation_id'] = self.cid
        self.save()
    @property
    def path(self):
        return '/conversations/' + self.cid
    def message(self, content):
        self.seq += 1
        mid = 'msg_%03d' % self.seq
        status, data = self.request('POST', self.path + '/messages', dict(message_id=mid, content=content))
        error = data.get('output', {}).get('error') or {}
        if status == 200 and data.get('output', {}).get('status') == 'FAILED' and error.get('retryable'):
            if '429' not in error.get('message', ''):
                status, data = self.request('POST', self.path + f'/messages/{mid}/retry', dict(retry_id='live_retry_' + uuid4().hex[:8]))
        return status, data
    def snapshot(self):
        return self.request('GET', self.path)[1]
    def finish(self):
        if self.cid:
            self.report['final_session'] = self.snapshot()
            self.report['history'] = self.request('GET', self.path + '/messages?limit=200')[1]
        if self.report['outcome'] == 'RUNNING':
            self.report['outcome'] = 'PASS' if all(c['passed'] for c in self.report['checks']) else 'FAILED_CHECKS'
        self.save()


def case(session):
    state = session['conversation']['clinical_state']
    return next((c for c in state['cases'] if c['case_id'] == state['current_case_id']), None)


def answer_current(flow):
    session = flow.snapshot()
    question = next((m for m in reversed(session['conversation']['messages']) if m['role'] == 'AI'), {})
    return response_to(question.get('asked_requirements') or [{'reason': question.get('content', '')}])


def advance(flow, reply, limit=14):
    questions = {}
    for _ in range(limit):
        result = reply.get('output', {})
        if result.get('status') == 'FAILED':
            flow.report['outcome'] = 'FAILED_PROVIDER_OR_VALIDATION'
            return reply
        action = result.get('next_action')
        if action == 'PASS_TO_AGENT_2':
            status, consultation = flow.request('POST', flow.path + '/consultation')
            flow.report['last_consultation'] = consultation
            if status != 200 or consultation.get('status') == 'FAILED':
                flow.report['outcome'] = 'FAILED_CONSULTATION'
                return consultation
            if consultation.get('status') == 'READY_FOR_REVIEW':
                flow.check('Agent 2 final conclusion reviewed by Agent 3', consultation.get('safety_check', {}).get('decision') == 'PASS')
                return consultation
            if consultation.get('status') != 'NEED_MORE_INFO':
                flow.report['outcome'] = 'DOCTOR_REVIEW_INSTEAD_OF_USER_CONCLUSION'
                return consultation
            flow.report['agent2_requested_more_info'] = True
        elif action not in {'ASK_MORE', 'CONTINUE_AI'}:
            return reply
        session = flow.snapshot()
        last = session['conversation']['messages'][-1]
        scopes = last.get('asked_requirements', []) if last.get('role') == 'AI' else []
        if not scopes:
            return reply
        identity = tuple((r['target'], r['key']) for r in scopes)
        questions[identity] = questions.get(identity, 0) + 1
        if questions[identity] > 3:
            flow.report['outcome'] = 'REPEATED_QUESTION_LOOP'
            return reply
        status, reply = flow.message(response_to(scopes))
        if status != 200:
            flow.report['outcome'] = 'HTTP_FAILURE'
            return reply
    flow.report['outcome'] = 'TURN_LIMIT_WITHOUT_FINAL_RESULT'
    return reply


def doctor_identity(flow):
    from medical_chatbot.auth import Register, create_account
    from medical_chatbot.storage import create_store
    email, password = 'live_doctor_' + uuid4().hex + '@integration.invalid', secrets.token_urlsafe(24)
    store = create_store()
    try:
        with store.transaction():
            account = create_account(store, Register(name='Bác sĩ kiểm thử', email=email, password=password), 'DOCTOR')
    finally:
        store.close()
    flow.report['temporary_doctor_email'] = email
    flow.save()
    status, _ = flow.request('POST', '/auth/login', dict(email=email, password=password))
    flow.check('Real doctor login', status == 200)
    return email, account.id


def clean_doctor(email):
    import os
    from hashlib import sha256
    from pymongo import MongoClient
    from medical_chatbot.mongo_storage import MongoStore
    with MongoClient(os.environ['MONGODB_URI'], serverSelectionTimeoutMS=10000) as client:
        db = client[os.getenv('MONGODB_DATABASE', 'medcare_chatbot')]
        db.auth_users.delete_one({'_id': MongoStore._identity('auth_users', [email])})
        db.auth_sessions.delete_many({'namespace':'auth_sessions','value.email':email})
        key = sha256(('127.0.0.1|' + email).encode()).hexdigest()
        db.auth_login_limits.delete_one({'_id':MongoStore._identity('auth_login_limits',[key])})


def doctor_steps(flow, action):
    session = flow.snapshot()
    cid = case(session)['case_id']
    path = f'/doctor/conversations/{flow.cid}/cases/{cid}'
    status, _ = flow.request('POST', path + '/accept')
    flow.check('Doctor accepts case', status == 200)
    status, message = flow.request('POST', path + '/messages', dict(message_id='doctor_' + uuid4().hex[:8],
        content='Bác sĩ đã xem thông tin trong hồ sơ kiểm thử và thống nhất tiếp tục ghi nhận diễn tiến theo nội dung bàn giao.'))
    flow.check('Doctor message saved with server identity', status == 200 and bool(message.get('doctor_id')))
    status, summary = flow.request('POST', flow.path + '/consultation')
    flow.check('Agent 2 doctor summary stays internal', status == 200 and summary.get('purpose') == 'DOCTOR_SUMMARY')
    status, draft = flow.request('POST', path + '/handoff-draft')
    if status != 200:
        flow.check('Handoff draft available', False)
        return {}
    payload = dict(draft_id=draft['draft_id'], action=action, content=dict(
        summary='Bản tóm tắt hồ sơ giả lập đã được bác sĩ kiểm thử xác nhận.',
        conclusion='Bác sĩ đã kiểm tra nội dung trao đổi trong hồ sơ kiểm thử.',
        instructions='Tiếp tục ghi nhận triệu chứng và thực hiện hướng dẫn đã được bác sĩ xác nhận.',
        follow_up='Ghi nhận nếu triệu chứng thay đổi hoặc có biểu hiện mới.'))
    status, approved = flow.request('POST', path + '/handoff', payload)
    flow.check('Doctor confirms ' + action, status == 200)
    return approved


def run_doctor(flow, danger=False):
    flow.create()
    text = ('Tôi 30 tuổi, vừa bị đau đầu dữ dội đột ngột, nói khó và yếu một bên tay chân.' if danger else
            'Tôi 30 tuổi, bị đau đầu và muốn gặp bác sĩ. Tôi chưa có dấu hiệu bất thường khác.')
    status, first = flow.message(text)
    flow.check('Initial doctor escalation', status == 200 and first.get('output', {}).get('next_action') in {'HANDOFF_DOCTOR','EMERGENCY'})
    risk = first.get('output', {}).get('risk', {})
    flow.check('Doctor request separate from danger', risk.get('result') == 'DANGEROUS' if danger
               else risk.get('result') != 'DANGEROUS' and not risk.get('emergency'))
    status, waiting = flow.message('Tôi đang chờ bác sĩ. Cơn đau bắt đầu cách đây khoảng mười phút.' if danger else
                                   'Tôi vẫn muốn trao đổi trong lúc chờ bác sĩ. Đau bắt đầu từ hôm qua và kéo dài một ngày.')
    flow.check('AI continues while waiting', status == 200 and bool(waiting.get('output', {}).get('response_text')))
    if danger:
        flow.check('Waiting reply retains danger warning', 'dấu hiệu nguy hiểm' in (waiting.get('output', {}).get('response_text') or ''))
    else:
        advance(flow, waiting, limit=8)
        flow.request('POST', flow.path + '/consultation')
    email = None
    try:
        email, _ = doctor_identity(flow)
        approved = doctor_steps(flow, 'RETURN_TO_AI')
        if danger and approved:
            flow.check('RETURN_TO_AI preserves danger', case(approved)['risk_assessment']['level'] == 'DANGEROUS')
        status, following = flow.message('Tôi gửi thêm diễn tiến: tình trạng hiện chưa thay đổi sau khi bác sĩ trao đổi.')
        flow.check('AI resumes after doctor handoff', status == 200 and bool(following.get('output', {}).get('response_text')))
        if danger:
            flow.check('AI resumed reply retains warning', 'dấu hiệu nguy hiểm' in (following.get('output', {}).get('response_text') or ''))
            cleared = doctor_steps(flow, 'CLEAR_DANGER')
            flow.check('Explicit doctor clear removes case danger', bool(cleared) and case(cleared)['risk_assessment']['level'] == 'NOT_ASSESSED')
            status, fresh = flow.message('Hiện vừa xuất hiện lại đau đầu dữ dội đột ngột và nói khó, yếu một bên tay chân.')
            flow.check('New danger after clearance still triggers warning', status == 200 and fresh.get('output', {}).get('risk', {}).get('result') == 'DANGEROUS'
                       and 'dấu hiệu nguy hiểm' in (fresh.get('output', {}).get('response_text') or ''))
    finally:
        if email:
            clean_doctor(email)


def run_conflict(flow, unknown=False):
    flow.create()
    flow.message('Tôi 30 tuổi, bị đau đầu nhẹ ở vùng trán từ hôm qua, kéo dài một ngày và chưa thay đổi.')
    _, second = flow.message('Tôi đau ở vùng gáy.')
    session = flow.snapshot()
    flow.check('Contradiction kept pending', bool(session.get('conflicts')))
    flow.check('AI explicitly asks about conflict', bool(session['conversation']['messages'][-1].get('asked_conflicts')))
    _, third = flow.message('Tôi không nhớ rõ vị trí đau, chưa xác nhận được thông tin này.' if unknown else
                             'Tôi đính chính thông tin cũ: đau ở vùng gáy, không phải ở vùng trán.')
    session = flow.snapshot()
    if unknown:
        flow.check('Unavailable conflict preserved', any(c.get('clarification_status') == 'UNKNOWN' for c in session.get('conflicts', [])))
        flow.check('Unavailable conflict not immediately reasked', not session['conversation']['messages'][-1].get('asked_conflicts'))
    else:
        flow.check('Correction resolves asked conflict', not session.get('conflicts') and 'gáy' in (case(session)['present_illness']['location'] or ''))
        flow.check('Correction history retained', bool(case(session)['progress_history']))


def run_offtopic(flow):
    flow.create()
    _, first = flow.message('Tôi 30 tuổi và bị đau đầu.')
    _, off = flow.message('Tôi từng phẫu thuật ruột thừa vào năm 2019.')
    session = flow.snapshot()
    flow.check('Off-topic useful history retained', bool(session['conversation']['clinical_state']['medical_history']['surgical_history']))
    flow.check('AI still replies after off-topic answer', bool(off.get('output', {}).get('response_text')))
    _, unknown = flow.message('Tôi không nhớ rõ lúc nào bắt đầu đau, cũng không biết đã đau bao lâu.')
    session = flow.snapshot()
    unavailable = [r for r in case(session)['missing_information'] if r['key'] in {'onset','duration'}]
    flow.check('Unknown onset/duration not fabricated', bool(unavailable) and all(r['status'] in {'UNKNOWN','UNAVAILABLE'} for r in unavailable))
    flow.check('Intake continues after unknown answer', bool(unknown.get('output', {}).get('response_text')))


def run_temporal(flow):
    flow.create()
    flow.message('Tôi 30 tuổi, bị đau đầu và sốt. Lúc nãy tôi đo nhiệt độ bằng nhiệt kế là 38 độ C.')
    _, reply = flow.message('Bây giờ tôi đo lại nhiệt độ bằng nhiệt kế là 39 độ C.')
    current = flow.snapshot()
    events = case(current)['progress_history']
    flow.check('Temperature update preserves temporal change', any(e['type'] == 'TEMPORAL_CHANGE' and '38' in str(e['old_value']) and '39' in str(e['new_value']) for e in events))
    body = dict(message_id='msg_002', content='Bây giờ tôi đo lại nhiệt độ bằng nhiệt kế là 39 độ C.')
    status, duplicate = flow.request('POST', flow.path + '/messages', body)
    flow.check('Identical message is idempotent', status == 200 and duplicate == reply)
    status, _ = flow.request('POST', flow.path + '/messages', {**body, 'content':'Nội dung thay đổi với cùng mã tin nhắn.'})
    flow.check('Reused ID with different content rejected', status == 409)


def run_specialist(flow):
    flow.create()
    _, first = flow.message('Tôi 30 tuổi, thỉnh thoảng chóng mặt từ một tuần trước. Mỗi lần vài phút, tần suất chưa thay đổi. Tôi không phân biệt được cảm giác quay cuồng với choáng váng. Hãy dựa vào tài liệu chuyên môn để hỏi rõ giúp tôi những đặc điểm cần khai thác.')
    flow.check('Agent 1 specialist need calls Atlas RAG', bool(first.get('rag')) and first['rag'].get('retrieval_source') == 'ATLAS')
    flow.report['rag_skip_reason'] = first.get('rag_skip_reason')


def run_covid(flow):
    profile = dict(ANSWERS)
    ANSWERS.update(onset='Bắt đầu từ sáng hôm qua.', duration='Khoảng một ngày.', course='Mức độ chưa thay đổi.',
        location='Tôi hơi rát ở vùng cổ họng.', character='Ho khan lác đác, không có đờm hay máu.',
        severity='Mức độ nhẹ, tôi vẫn đi lại và sinh hoạt được.', frequency='Thỉnh thoảng ho vài lần trong ngày.',
        onset_pattern='Ho và rát họng xuất hiện từ từ từ sáng hôm qua, không đột ngột.',
        episode_duration='Mỗi tràng ho chỉ kéo dài vài giây.',
        associated_symptoms='Tôi hơi mệt, hơi rát họng và đo nhiệt độ 37,8 độ C. Không khó thở, đau ngực, tím tái, lú lẫn, nôn hoặc tiêu chảy. Tôi vẫn uống được nước và tiểu như thường.',
        aggravating_factors='Nói nhiều làm ho tăng nhẹ.', relieving_factors='Uống nước thấy cổ họng dễ chịu hơn.',
        previous_similar_episodes='Tôi chưa từng được xác định mắc COVID-19 trước đây.')
    try:
        flow.create()
        _, reply = flow.message('Tôi 30 tuổi, nam, test nhanh COVID-19 dương tính sáng nay. Từ hôm qua hơi ho khan và rát họng, nhiệt độ đo 37,8 độ C. Tôi muốn biết cách chăm sóc theo hướng dẫn y khoa cập nhật mới nhất.')
        final = advance(flow, reply)
        source_ids = [s.get('source','') for r in flow.report['requests'] for s in (r.get('response') or {}).get('rag_sources', [])]
        flow.report['web_search_observed'] = any(s.startswith('http') for s in source_ids)
        flow.check('Final Agent 2 result observed', final.get('status') == 'READY_FOR_REVIEW')
    finally:
        ANSWERS.clear()
        ANSWERS.update(profile)


def run_doctor_active(flow):
    flow.create()
    flow.message('Tôi bị đau đầu và muốn gặp bác sĩ.')
    email = None
    try:
        email, _ = doctor_identity(flow)
        session = flow.snapshot()
        path = f'/doctor/conversations/{flow.cid}/cases/{case(session)["case_id"]}'
        status, _ = flow.request('POST', path + '/accept')
        flow.check('Doctor took control', status == 200)
        flow.request('POST', path + '/messages', dict(message_id='doctor_first', content='Bác sĩ đã tiếp nhận, bạn có thể gửi thêm diễn tiến.'))
        _, draft = flow.request('POST', path + '/handoff-draft')
        status, silent = flow.message('Đau bắt đầu từ hôm qua; tôi đang gửi thông tin trực tiếp cho bác sĩ.')
        flow.check('Patient can message doctor while bot is paused', status == 200 and silent.get('output',{}).get('status') == 'NO_REPLY')
        payload = dict(draft_id=draft['draft_id'], action='CLOSE_CASE',
                       content=dict(summary='Bác sĩ đã xác nhận kết thúc hồ sơ kiểm thử.'))
        status, _ = flow.request('POST', path + '/handoff', payload)
        flow.check('New patient message invalidates old doctor draft', status == 409)
        _, fresh = flow.request('POST', path + '/handoff-draft')
        payload['draft_id'] = fresh['draft_id']
        status, closed = flow.request('POST', path + '/handoff', payload)
        flow.check('Doctor can close case after refreshed review', status == 200 and case(closed)['status'] == 'RESOLVED')
    finally:
        if email:
            clean_doctor(email)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('scenarios', nargs='+')
    args = parser.parse_args()
    actions = {'doctor_request':run_doctor, 'danger':lambda f:run_doctor(f,True),
        'conflict_correction':run_conflict, 'conflict_unknown':lambda f:run_conflict(f,True),
        'offtopic_unknown':run_offtopic, 'temporal_change':run_temporal,
        'specialist_rag':run_specialist, 'covid_web':run_covid, 'doctor_active_pause':run_doctor_active}
    for name in args.scenarios:
        flow = Flow(name)
        try:
            actions[name](flow)
        except Exception as error:
            flow.report.update(outcome='DRIVER_OR_API_FAILURE', error_type=type(error).__name__)
            print(json.dumps({'scenario':name,'driver_error':type(error).__name__}),flush=True)
        finally:
            flow.finish()
            print(json.dumps({'scenario':name,'outcome':flow.report['outcome'],'checks':flow.report['checks']},ensure_ascii=False),flush=True)
