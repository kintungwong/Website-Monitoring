from flask import Flask, jsonify, send_from_directory, request
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_cors import CORS
import os
import sys
import shutil
import threading
import webbrowser

from models import db  # 导入db实例
from routes import api_bp
from monitoring_routes import monitoring_bp
from export_routes import export_bp
from auth_routes import auth_bp
from auth_utils import extract_bearer_token, verify_token, USERS

app = Flask(__name__)
# 允许跨域并显式允许 Authorization 与 Content-Type 头，避免预检失败
CORS(app, resources={r"/api/*": {"origins": "*"}}, allow_headers=["Content-Type", "Authorization"]) 

# 运行环境路径设置（支持PyInstaller打包）
IS_FROZEN = getattr(sys, 'frozen', False)
EXEC_DIR = os.path.dirname(sys.executable) if IS_FROZEN else os.path.dirname(__file__)
MEIPASS_DIR = getattr(sys, '_MEIPASS', None)

# 前端静态目录定位（打包后从临时资源目录读取）
FRONTEND_DIR = (
    os.path.join(MEIPASS_DIR, 'frontend') if MEIPASS_DIR else os.path.join(os.path.dirname(EXEC_DIR), 'frontend')
)

# 数据目录与数据库路径（打包后使用可写目录）
DATA_DIR = os.path.join(EXEC_DIR, 'data')
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, 'monitoring.db')

# 如首次运行且无数据库，则从资源复制或初始化
if not os.path.exists(DB_PATH):
    try:
        src_base = MEIPASS_DIR if MEIPASS_DIR else os.path.join(os.path.dirname(EXEC_DIR), 'backend')
        src_db = os.path.join(src_base, 'instance', 'monitoring.db')
        if os.path.exists(src_db):
            shutil.copy(src_db, DB_PATH)
        else:
            # 无初始库则稍后通过create_all初始化
            open(DB_PATH, 'a').close()
    except Exception:
        # 任何复制失败均保证空文件存在
        open(DB_PATH, 'a').close()

# 数据库配置
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{DB_PATH}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)  # 初始化db
migrate = Migrate(app, db)

# 注册蓝图
app.register_blueprint(api_bp, url_prefix='/api')
app.register_blueprint(monitoring_bp, url_prefix='/api')
app.register_blueprint(export_bp, url_prefix='/api')
app.register_blueprint(auth_bp, url_prefix='/api')

# 统一API鉴权拦截（排除认证相关与健康检测）
@app.before_request
def protect_api():
    path = request.path
    if path.startswith('/api/'):
        # 放行 CORS 预检请求，避免被鉴权拦截导致浏览器报 Failed to fetch
        if request.method == 'OPTIONS':
            return None
        # 白名单：认证相关接口交由自身处理（避免重复401），健康检查另行提供
        if path.startswith('/api/auth/'):
            return None
        # 令牌校验
        token = extract_bearer_token()
        user = verify_token(token) if token else None
        if not user:
            return jsonify({'error': '未授权访问，请先登录'}), 401
        # 强制首次登录修改密码：非认证接口访问时阻断
        username = user.get('username')
        u = USERS.get(username)
        if u and u.get('must_change_password'):
            return jsonify({'error': '首次登录必须修改密码'}), 403

# 前端页面与静态文件路由
@app.route('/')
def serve_index():
    # 优先提供前端首页
    if os.path.exists(os.path.join(FRONTEND_DIR, 'index.html')):
        return send_from_directory(FRONTEND_DIR, 'index.html')
    return jsonify({'message': '欢迎使用网站监控系统API服务'})

@app.route('/<path:path>')
def serve_static(path):
    target = os.path.join(FRONTEND_DIR, path)
    if os.path.isfile(target):
        return send_from_directory(FRONTEND_DIR, path)
    # 不存在的路径回退到首页（支持前端路由）
    if os.path.exists(os.path.join(FRONTEND_DIR, 'index.html')):
        return send_from_directory(FRONTEND_DIR, 'index.html')
    return jsonify({'error': '资源未找到'}), 404

@app.route('/health')
def health_check():
    return jsonify({'status': 'ok'})

if __name__ == '__main__':
    # 首次运行初始化数据库表结构
    with app.app_context():
        try:
            from models import Asset, MonitoringResult, DNSRecord  # 确保模型加载
            from sqlalchemy import inspect
            inspector = inspect(db.engine)
            existing = inspector.get_table_names()
            if not existing:
                db.create_all()
        except Exception:
            # 忽略初始化异常，保持服务正常启动
            pass

    # 延时打开浏览器
    def _open_browser():
        try:
            webbrowser.open('http://127.0.0.1:5000/', new=2)
        except Exception:
            pass
    threading.Timer(1.0, _open_browser).start()

    app.run(host='127.0.0.1', port=5000, debug=False)