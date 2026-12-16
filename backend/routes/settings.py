"""设置模块：读写大模型配置（前端可填，保存到本地 .env）。"""

from flask import Blueprint, current_app, jsonify, request

from config import save_env

settings_bp = Blueprint('settings', __name__, url_prefix='/api/settings')


@settings_bp.route('', methods=['GET'])
def get_settings():
    """返回配置状态（不返回完整 Key，避免泄露）。"""
    key = current_app.config.get('LLM_API_KEY', '') or ''
    masked = (key[:4] + '****' + key[-4:]) if len(key) > 8 else ''
    return jsonify({
        'configured': bool(current_app.config.get('LLM_BASE_URL') and key),
        'baseUrl': current_app.config.get('LLM_BASE_URL', ''),
        'model': current_app.config.get('LLM_MODEL', ''),
        'apiKeyMasked': masked,
    })


@settings_bp.route('', methods=['PUT'])
def save_settings():
    data = request.get_json(silent=True) or {}
    base_url = (data.get('baseUrl') or '').strip()
    api_key = (data.get('apiKey') or '').strip()
    model = (data.get('model') or '').strip()

    if not base_url or not model:
        return jsonify({'message': '访问地址和模型名不能为空'}), 400

    updates = {'LLM_BASE_URL': base_url, 'LLM_MODEL': model}
    # apiKey 留空则保留原有 Key（避免把真实 Key 回传前端后被清空）
    if api_key:
        updates['LLM_API_KEY'] = api_key
    elif not current_app.config.get('LLM_API_KEY'):
        return jsonify({'message': '请填写 API Key'}), 400

    save_env(updates)
    # 更新当前进程配置，运行时立即生效
    for k, v in updates.items():
        current_app.config[k] = v

    return jsonify({'success': True})
