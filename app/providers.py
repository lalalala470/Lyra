"""Stateless adapters for the built-in cloud presets. No credentials on disk."""
import http.client
import json
import re

ROUTES = {
    'openai': ('api.openai.com', '/v1/chat/completions'),
    'deepseek': ('api.deepseek.com', '/chat/completions'),
    'doubao': ('ark.cn-beijing.volces.com', '/api/v3/chat/completions'),
    'claude': ('api.anthropic.com', '/v1/messages'),
    'gemini': ('generativelanguage.googleapis.com', '/v1beta/models/{model}:generateContent'),
}
JPEG = 'data:image/jpeg;base64,'


def prepare(data):
    name = data['provider']
    if name not in ROUTES:
        raise ValueError('无法识别服务商，请重新选择。')
    if data.get('remote') is not True:
        raise ValueError('尚未允许远程请求。')
    model = data['model'].strip()
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._:-]{0,127}', model):
        raise ValueError('请填写模型 ID 或方舟接入点 ID，不要填写网址。')
    host, path = ROUTES[name]
    path = path.format(model=model)
    if data.get('endpoint') != 'https://' + host + path:
        raise ValueError('服务商与授权地址不匹配，请重新设置。')
    key = data.get('key', '').strip()
    if not re.fullmatch(r'[!-~]{1,2048}', key):
        raise ValueError('请检查该服务商的 API 密钥，不能包含空格或换行。')
    prompt, images = data['prompt'], data['images']
    if not isinstance(prompt,str) or not prompt.strip():
        raise ValueError('缺少提问内容。')
    if not isinstance(images,list) or len(images)>2 or any(not i.startswith(JPEG) for i in images):
        raise ValueError('仅支持一至两张 JPEG 画面。')
    if images and (data.get('vision') is not True or (name=='deepseek' and model=='deepseek-v4-pro')):
        raise ValueError('当前设置仅允许文字，请取消附图。')
    headers = {'Content-Type':'application/json'}
    if name == 'claude':
        headers.update({'x-api-key':key, 'anthropic-version':'2026-10-21'})
        parts = [{'type':'image','source':{'type':'base64','media_type':'image/jpeg',
                                            'data':i[len(JPEG):]}} for i in images]
        parts.append({'type':'text','text':prompt})
        payload = {'model':model,'max_tokens':1600 if data.get('guide') else 3072,
                   'messages':[{'role':'user','content':parts}]}
    elif name == 'gemini':
        headers['x-goog-api-key'] = key
        parts = [{'inlineData':{'mimeType':'image/jpeg','data':i[len(JPEG):]}} for i in images]
        parts.append({'text':prompt})
        payload = {'contents':[{'role':'user','parts':parts}]}
        if data.get('guide'):
            payload['generationConfig'] = {'responseMimeType':'application/json'}
    else:
        headers['Authorization'] = 'Bearer ' + key
        parts = [{'type':'image_url','image_url':{'url':i}} for i in images]
        parts.append({'type':'text','text':prompt})
        payload = {'model':model,'messages':[{'role':'user','content':parts if images else prompt}],
                   'stream':False}
        if name=='deepseek' and data.get('guide'):
            payload['thinking'] = {'type':'disabled'}
        if name in ('deepseek','openai') and data.get('guide'):
            payload['response_format'] = {'type':'json_object'}
    return host, path, headers, payload


def number(value):
    return value if type(value)==int and 0<=value<2**53 else None


def unpack(name, result, usage):
    u = result.get('usageMetadata' if name=='gemini' else 'usage')
    u = u if isinstance(u,dict) else {}
    total = None
    if name=='claude':
        text = ''.join(p['text'] for p in result.get('content',[]) if p.get('type')=='text')
        incoming, outgoing = number(u.get('input_tokens')), number(u.get('output_tokens'))
        cached = number(u.get('cache_read_input_tokens'))
        if incoming is not None:
            incoming += (cached or 0) + (number(u.get('cache_creation_input_tokens')) or 0)
    elif name=='gemini':
        candidates = result.get('candidates') or [{}]
        parts = candidates[0].get('content',{}).get('parts',[])
        text = ''.join(p.get('text','') for p in parts if not p.get('thought'))
        incoming, outgoing = number(u.get('promptTokenCount')), number(u.get('candidatesTokenCount'))
        if outgoing is not None:
            outgoing += number(u.get('thoughtsTokenCount')) or 0
        cached, total = number(u.get('cachedContentTokenCount')), number(u.get('totalTokenCount'))
    else:
        text = result['choices'][0]['message']['content']
        incoming, outgoing = number(u.get('prompt_tokens')), number(u.get('completion_tokens'))
        total = number(u.get('total_tokens'))
        details = u.get('prompt_tokens_details')
        cached = number(details.get('cached_tokens')) if isinstance(details,dict) else number(u.get('prompt_cache_hit_tokens'))
    if not isinstance(text,str) or not text.strip():
        raise ValueError('模型没有返回可显示的文字，请检查输入内容和模型设置。')
    if total is None and None not in (incoming,outgoing):
        total = number(incoming+outgoing)
    if total is not None and usage is not None:
        usage.update(total=total,input=number(incoming),output=number(outgoing),cached=cached)
    return text.strip()


def ask(data, usage=None):
    host, path, headers, payload = prepare(data)
    conn = http.client.HTTPSConnection(host,timeout=75)
    try:
        conn.request('POST',path,json.dumps(payload,ensure_ascii=False).encode(),headers)
        response = conn.getresponse()
        if response.status!=200:
            hint = {400:'检查密钥、模型 ID 和识图能力，可尝试仅文字。',401:'请核对当前服务商的 API 密钥。',
                    402:'请检查账户余额。',403:'请检查模型调用权限和服务地区。',
                    404:'请核对模型 ID 或方舟接入点 ID。',429:'请检查额度或稍后再试。'}.get(response.status,'请检查模型服务。')
            raise ValueError(f'模型返回 HTTP {response.status}。{hint}')
        return unpack(data['provider'],json.loads(response.read(2000000)),usage)
    finally:
        conn.close()
