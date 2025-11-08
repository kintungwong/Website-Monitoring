# 网站监测系统

一个功能全面的网站资产管理和监控解决方案，支持资产批量导入、多维度监控、数据统计和报告导出。

## 功能特性

### 资产管理
- ✅ 网站基本信息管理（URL、系统名称、IP地址）
- ✅ 资产分类和标记
- ✅ 资产CRUD操作（创建、读取、更新、删除）
- ✅ 批量导入支持（URL列表、数据格式验证、导入记录追溯）

### 核心监控功能
- ✅ **网络连通性监控**
  - 自定义超时时间和轮询周期
  - HTTP状态码识别
  - 响应时间记录
- ✅ **DNS劫持监控**
  - DNS服务器指定
  - IP地址对比
  - 记录保持
- ✅ **页面篡改监控**
  - 内容/特征值验证
  - 基线对比
  - 快照保持

### 高级监控功能
- ✅ 高危/中危漏洞检测
- ✅ 敏感词/文件监控
- ✅ 黑链/网页木马检测

### 数据统计和报告
- ✅ 自动统计监控指标（可用性异常、DNS劫持告警、篡改事件、漏洞、敏感信息命中）
- ✅ 按资产类型、监控维度、时间范围筛选数据
- ✅ 单个资产监控趋势显示
- ✅ 数据导出（CSV、JSON格式）
- ✅ 综合监控报告生成

### 用户界面
- ✅ 现代化Web界面
- ✅ 数据可视化
- ✅ 实时状态更新
- ✅ 响应式设计

## 技术架构

### 后端
- **框架**: Flask (Python)
- **数据库**: SQLite (默认，可扩展为PostgreSQL)
- **ORM**: SQLAlchemy
- **迁移**: Flask-Migrate

### 前端
- **技术**: HTML5, CSS3, JavaScript (原生)
- **UI设计**: 现代化渐变设计
- **交互**: AJAX异步通信

### 依赖库
```
Flask==2.3.2
Flask-SQLAlchemy==3.0.5
Flask-Migrate==4.0.4
requests==2.31.0
dnspython==2.4.0
psycopg2-binary==2.9.7
```

## 快速开始

### 1. 环境要求
- Python 3.7+
- Windows操作系统（或Linux/macOS，需要调整启动脚本）

### 2. 安装依赖
```bash
cd backend
pip install -r requirements.txt
```

### 3. 初始化数据库
```bash
cd backend
python
>>> from app import app, db
>>> with app.app_context():
...     db.create_all()
>>> exit()
```

### 4. 启动系统
双击运行 `start_system.bat` 或使用命令行：
```bash
start_system.bat
```

### 5. 访问系统
- **前端界面**: http://localhost:8080
- **API文档**: http://localhost:5000

## 使用说明

### 资产管理
1. 点击"资产管理"标签页
2. 点击"添加资产"按钮添加新的网站资产
3. 填写资产信息（名称、URL、IP地址、系统类型）
4. 查看资产列表，可以进行编辑或删除操作

### 批量导入
1. 点击"批量导入"标签页
2. 拖拽包含URL列表的文件到指定区域，或点击选择文件
3. 也可以直接在文本框中粘贴URL列表（每行一个URL）
4. 点击"导入数据"按钮开始批量导入
5. 查看导入结果和错误信息

### 监控管理
1. 点击"监控管理"标签页
2. 查看所有资产的监控状态
3. 点击"开始"按钮启动对特定资产的监控
4. 点击"停止"按钮停止监控
5. 点击"手动检查"按钮立即执行一次检查

### 报告导出
1. 点击"报告导出"标签页
2. 选择要导出的数据类型：
   - 资产列表
   - 监控结果
   - 综合报告
3. 选择导出格式（CSV或JSON）
4. 系统会自动下载相应的文件

## API端点

### 资产管理
- `GET /api/assets` - 获取所有资产
- `POST /api/assets` - 创建新资产
- `GET /api/assets/<id>` - 获取特定资产
- `PUT /api/assets/<id>` - 更新资产
- `DELETE /api/assets/<id>` - 删除资产
- `POST /api/assets/batch` - 批量导入资产

### 监控管理
- `POST /api/monitor/start/<asset_id>` - 开始监控
- `POST /api/monitor/stop/<asset_id>` - 停止监控
- `GET /api/monitor/status/<asset_id>` - 获取监控状态
- `POST /api/monitor/manual/<asset_id>` - 手动检查
- `GET /api/monitor/results/<asset_id>` - 获取监控结果

### 数据导出
- `GET /api/export/assets` - 导出资产数据
- `GET /api/export/monitoring-results` - 导出监控结果
- `GET /api/export/report` - 导出综合报告
- `GET /api/stats/overview` - 获取系统概览统计

## 监控配置

### 默认监控参数
- **检查间隔**: 60秒
- **超时时间**: 10秒
- **DNS服务器**: 8.8.8.8, 1.1.1.1
- **用户代理**: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36

### 监控类型
- **connectivity**: 网络连通性检查
- **dns**: DNS劫持检查
- **tampering**: 页面篡改检查

## 数据存储

### 数据库结构
- **assets**: 资产信息表
- **monitoring_results**: 监控结果表
- **dns_records**: DNS记录表

### 数据保留
- 监控结果默认保留90天
- DNS记录默认保留30天
- 可通过配置文件调整保留策略

## 故障排除

### 常见问题
1. **端口占用**: 确保5000和8080端口未被其他应用占用
2. **数据库错误**: 检查数据库文件权限和完整性
3. **网络连接**: 确保系统能够访问目标网站

### 日志查看
- Flask日志: 查看后端控制台输出
- 浏览器控制台: F12打开开发者工具查看前端日志

## 扩展开发

### 添加新的监控类型
1. 在 `monitoring.py` 中添加新的监控函数
2. 在 `monitoring_routes.py` 中添加对应的路由
3. 更新前端界面以支持新功能

### 数据库迁移
```bash
flask db init
flask db migrate -m "描述"
flask db upgrade
```

## 安全考虑

- 建议在生产环境中使用HTTPS
- 定期更新系统和依赖库
- 配置适当的防火墙规则
- 对敏感数据进行加密存储

## 许可证

MIT License - 详见LICENSE文件

## 支持

如有问题或建议，请通过以下方式联系：
- 提交Issue
- 发送邮件

---

**注意**: 本系统仅供合法用途，请勿用于未授权的网站监控或测试。

## 附录：单机版一键运行与账号说明

### 单机版（免环境配置）
- 在打包后的目录（dist/）中，双击运行 `网站监测系统.exe`。
- 程序会自动打开浏览器并访问 `http://127.0.0.1:5000/`，前后端均由同一个可执行文件提供服务。
- 运行时会在 `dist/data/monitoring.db` 生成/使用SQLite数据库文件。
- 仓库的 `.gitignore` 已忽略 `dist/`、`build/`、`*.exe`、`*.zip`、`*.db` 等，避免将大体积或敏感文件提交到GitHub。

### 账号与权限管理
- 角色与默认账号：
  - 管理员（admin / admin123）
  - 操作员（operator / operator123）
  - 审计员（auditor / auditor123）
- 当前为演示用途，密码以明文存储在内存字典（`backend/auth_utils.py`）。生产环境建议：
  - 使用密码哈希（例如 `werkzeug.security.generate_password_hash`）
  - 引入数据库管理用户与密码重置流程
  - 开启强密码策略与审计日志

### 打包与发布（PyInstaller）
建议使用下列命令完成单文件打包：
```
python -m PyInstaller 
  --noconsole 
  --onefile 
  --name "网站监测系统" 
  --add-data "frontend;frontend" 
  --add-data "backend/data/monitoring.db;data" 
  backend/app.py
```
打包完成后输出于 `dist/` 目录。可将EXE与使用说明打包为ZIP后，创建GitHub Release发布。

更多详细的产品说明、架构与使用指南，请参见 `docs/产品说明.md`。