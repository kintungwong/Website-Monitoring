from flask import request, jsonify
import secrets

# 简易用户与令牌管理（可后续接入数据库）
USERS = {
    # 用户名: {password, role, display_name, must_change_password}
    'admin': {'password': 'admin123', 'role': '管理员', 'display_name': '系统管理员', 'must_change_password': True},
    'operator': {'password': 'operator123', 'role': '操作员', 'display_name': '业务操作员', 'must_change_password': True},
    'auditor': {'password': 'auditor123', 'role': '审计员', 'display_name': '审计员', 'must_change_password': True},
}

TOKENS = {}

def generate_token(username: str) -> str:
    token = secrets.token_hex(16)
    user = USERS.get(username)
    TOKENS[token] = {
        'username': username,
        'role': user['role'] if user else None,
        'display_name': user['display_name'] if user else username,
    }
    return token

def verify_token(token: str):
    return TOKENS.get(token)

def extract_bearer_token() -> str:
    auth = request.headers.get('Authorization', '')
    if auth.startswith('Bearer '):
        return auth.split(' ', 1)[1].strip()
    return None

def require_auth_response():
    return jsonify({'error': '未授权访问，请先登录'}), 401

# 密码强度校验：不少于8位，包含大小写字母、数字与符号
def is_strong_password(pwd: str) -> bool:
    if not isinstance(pwd, str):
        return False
    if len(pwd) < 8:
        return False
    has_upper = any(c.isupper() for c in pwd)
    has_lower = any(c.islower() for c in pwd)
    has_digit = any(c.isdigit() for c in pwd)
    has_symbol = any(not c.isalnum() for c in pwd)
    return has_upper and has_lower and has_digit and has_symbol