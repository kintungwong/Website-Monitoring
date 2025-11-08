from flask import Blueprint, request, jsonify
from auth_utils import USERS, TOKENS, generate_token, verify_token, extract_bearer_token, is_strong_password

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/auth/login', methods=['POST'])
def login():
    data = request.get_json() or {}
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()
    role = data.get('role')  # 期望角色：管理员/操作员/审计员

    if not username or not password or not role:
        return jsonify({'error': '请填写账号、密码并选择角色'}), 400

    user = USERS.get(username)
    if not user:
        return jsonify({'error': '账号不存在'}), 400

    if user['password'] != password:
        return jsonify({'error': '密码错误'}), 400

    if user['role'] != role:
        return jsonify({'error': '角色不匹配，请确认选择的角色'}), 400

    token = generate_token(username)
    return jsonify({
        'success': True,
        'token': token,
        'user': {
            'username': username,
            'role': user['role'],
            'display_name': user['display_name'],
            'must_change_password': user.get('must_change_password', False),
        }
    })

@auth_bp.route('/auth/logout', methods=['POST'])
def logout():
    token = extract_bearer_token()
    if token and token in TOKENS:
        TOKENS.pop(token, None)
    return jsonify({'success': True})

@auth_bp.route('/auth/me', methods=['GET'])
def me():
    token = extract_bearer_token()
    if not token:
        return jsonify({'error': '未登录'}), 401
    user = verify_token(token)
    if not user:
        return jsonify({'error': '令牌无效或已过期'}), 401
    # 附加 must_change_password 信息
    u = USERS.get(user.get('username'))
    mcp = bool(u.get('must_change_password')) if u else False
    full_user = {
        'username': user.get('username'),
        'role': user.get('role'),
        'display_name': (u and u.get('display_name')) or user.get('display_name'),
        'must_change_password': mcp,
    }
    return jsonify({'success': True, 'user': full_user})

@auth_bp.route('/auth/change-password', methods=['POST'])
def change_password():
    token = extract_bearer_token()
    if not token:
        return jsonify({'error': '未登录'}), 401
    user = verify_token(token)
    if not user:
        return jsonify({'error': '令牌无效或已过期'}), 401

    data = request.get_json() or {}
    current_password = (data.get('current_password') or '').strip()
    new_password = (data.get('new_password') or '').strip()

    if not current_password or not new_password:
        return jsonify({'error': '请填写当前密码与新密码'}), 400
    username = user.get('username')
    u = USERS.get(username)
    if not u:
        return jsonify({'error': '账号不存在'}), 400
    if u.get('password') != current_password:
        return jsonify({'error': '当前密码不正确'}), 400
    if not is_strong_password(new_password):
        return jsonify({'error': '新密码不符合要求：至少8位，包含大小写字母、数字与符号'}), 400

    # 更新密码并取消首次修改要求
    u['password'] = new_password
    u['must_change_password'] = False

    return jsonify({'success': True})