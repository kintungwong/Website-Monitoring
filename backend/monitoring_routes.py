from flask import Blueprint, request, jsonify
from models import db, Asset, MonitoringResult
from monitoring import MonitoringService
from datetime import datetime, timedelta
import threading
import time

monitoring_bp = Blueprint('monitoring', __name__)
monitoring_service = MonitoringService()

# 全局变量用于控制监控任务
monitoring_tasks = {}
monitoring_enabled = True

# 监控相关路由
@monitoring_bp.route('/monitor/start/<int:asset_id>', methods=['POST'])
def start_monitoring(asset_id):
    """开始监控指定资产"""
    try:
        asset = Asset.query.get_or_404(asset_id)
        
        # 获取监控配置
        data = request.get_json() or {}
        interval = data.get('interval', 60)  # 默认1分钟
        timeout = data.get('timeout', 10)  # 默认10秒
        
        # 停止现有任务（如果存在）
        if asset_id in monitoring_tasks:
            stop_monitoring_task(asset_id)
        
        # 创建新任务
        task = threading.Thread(
            target=monitor_asset,
            args=(asset_id, asset.url, interval, timeout),
            daemon=True
        )
        
        monitoring_tasks[asset_id] = {
            'task': task,
            'enabled': True,
            'interval': interval,
            'start_time': datetime.utcnow()
        }
        
        task.start()
        
        return jsonify({
            'success': True,
            'message': f'开始监控资产: {asset.name}',
            'interval': interval,
            'timeout': timeout
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@monitoring_bp.route('/monitor/start-all', methods=['POST'])
def start_all_monitoring():
    """开始监控所有资产"""
    try:
        # 获取请求参数
        data = request.get_json() or {}
        interval = data.get('interval', 60)  # 默认60秒
        timeout = data.get('timeout', 10)    # 默认10秒
        
        assets = Asset.query.all()
        if not assets:
            return jsonify({"success": False, "error": "没有找到要监控的资产"}), 404

        started_count = 0
        errors = []

        for asset in assets:
            try:
                # 直接调用 start_monitoring 的逻辑
                if asset.id in monitoring_tasks:
                    stop_monitoring_task(asset.id)
                
                task = threading.Thread(
                    target=monitor_asset,
                    args=(asset.id, asset.url, interval, timeout),  # 使用自定义参数
                    daemon=True
                )
                
                monitoring_tasks[asset.id] = {
                    'task': task,
                    'enabled': True,
                    'interval': interval,
                    'start_time': datetime.utcnow()
                }
                
                task.start()
                started_count += 1
            except Exception as e:
                errors.append(f"资产 {asset.id}: {str(e)}")

        return jsonify({
            "success": True,
            "message": f"成功启动 {started_count} 个监控任务（间隔：{interval}秒，超时：{timeout}秒）。",
            "errors": errors,
            "settings": {
                "interval": interval,
                "timeout": timeout
            }
        })

    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@monitoring_bp.route('/monitor/stop/<int:asset_id>', methods=['POST'])
def stop_monitoring(asset_id):
    """停止监控指定资产"""
    try:
        if asset_id in monitoring_tasks:
            stop_monitoring_task(asset_id)
            
            return jsonify({
                'success': True,
                'message': '监控已停止'
            })
        else:
            return jsonify({
                'success': False,
                'error': '该资产未在监控中'
            }), 404
            
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@monitoring_bp.route('/monitor/status/<int:asset_id>', methods=['GET'])
def get_monitoring_status(asset_id):
    """获取监控状态"""
    try:
        if asset_id in monitoring_tasks:
            task_info = monitoring_tasks[asset_id]
            return jsonify({
                'success': True,
                'data': {
                    'is_monitoring': task_info['enabled'],
                    'interval': task_info['interval'],
                    'start_time': task_info['start_time'].isoformat(),
                    'duration': (datetime.utcnow() - task_info['start_time']).total_seconds()
                }
            })
        else:
            return jsonify({
                'success': True,
                'data': {
                    'is_monitoring': False
                }
            })
            
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@monitoring_bp.route('/monitor/manual/<int:asset_id>', methods=['POST'])
def manual_check(asset_id):
    """手动执行监控检查"""
    try:
        asset = Asset.query.get_or_404(asset_id)
        
        # 执行检查
        results = monitoring_service.perform_full_check(asset_id, asset.url)
        
        # 保存结果
        for check_type, result in results.items():
            if check_type != 'ip_address':  # IP地址不单独保存
                monitoring_service.save_monitoring_result(asset_id, check_type, result)
        
        # 更新资产IP地址
        if results.get('ip_address'):
            asset.ip_address = results['ip_address']
            db.session.commit()
        
        return jsonify({
            'success': True,
            'data': results,
            'message': '手动检查完成'
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@monitoring_bp.route('/monitor/results/<int:asset_id>', methods=['GET'])
def get_monitoring_results(asset_id):
    """获取监控结果"""
    try:
        # 获取查询参数
        check_type = request.args.get('check_type')
        limit = request.args.get('limit', 100, type=int)
        time_range = request.args.get('time_range', '24h')  # 默认24小时
        
        # 构建查询
        query = MonitoringResult.query.filter_by(asset_id=asset_id)
        
        if check_type:
            query = query.filter_by(check_type=check_type)
        
        # 时间范围过滤
        if time_range:
            if time_range == '1h':
                start_time = datetime.utcnow() - timedelta(hours=1)
            elif time_range == '6h':
                start_time = datetime.utcnow() - timedelta(hours=6)
            elif time_range == '24h':
                start_time = datetime.utcnow() - timedelta(hours=24)
            elif time_range == '7d':
                start_time = datetime.utcnow() - timedelta(days=7)
            else:
                start_time = datetime.utcnow() - timedelta(hours=24)
            
            query = query.filter(MonitoringResult.created_at >= start_time)
        
        results = query.order_by(MonitoringResult.created_at.desc()).limit(limit).all()
        
        return jsonify({
            'success': True,
            'data': [result.to_dict() for result in results],
            'total': len(results)
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@monitoring_bp.route('/monitor/stop-all', methods=['POST'])
def stop_all_monitoring():
    """停止所有监控任务"""
    stopped_count = 0
    
    # 获取所有正在运行的任务
    for asset_id in list(monitoring_tasks.keys()):
        try:
            stop_monitoring_task(asset_id)
            stopped_count += 1
        except Exception as e:
            print(f"停止资产 {asset_id} 监控时出错: {str(e)}")
    
    return jsonify({
        "success": True, 
        "message": f"停止了 {stopped_count} 个监控任务。"
    })


# 手动触发检查
def monitor_asset(asset_id, url, interval, timeout):
    """后台监控任务"""
    print(f"开始监控资产 {asset_id}: {url}, 间隔: {interval}秒")
    
    while monitoring_enabled and monitoring_tasks.get(asset_id, {}).get('enabled', False):
        try:
            # 执行检查
            results = monitoring_service.perform_full_check(asset_id, url)
            
            # 保存结果
            for check_type, result in results.items():
                if check_type != 'ip_address':
                    monitoring_service.save_monitoring_result(asset_id, check_type, result)
            
            # 更新资产IP地址
            if results.get('ip_address'):
                from app import app  # 导入app对象
                with app.app_context():
                    asset = Asset.query.get(asset_id)
                    if asset:
                        asset.ip_address = results['ip_address']
                        db.session.commit()
            
            print(f"资产 {asset_id} 检查完成: {datetime.utcnow()}")
            
        except Exception as e:
            print(f"监控资产 {asset_id} 时出错: {str(e)}")
        
        # 等待下一个检查周期
        time.sleep(interval)
    
    print(f"停止监控资产 {asset_id}")

def stop_monitoring_task(asset_id):
    """停止监控任务"""
    if asset_id in monitoring_tasks:
        monitoring_tasks[asset_id]['enabled'] = False
        del monitoring_tasks[asset_id]

# 获取所有资产的最新状态
@monitoring_bp.route('/monitor/latest-status', methods=['GET'])
def get_all_assets_latest_status():
    """获取所有资产的最新状态"""
    try:
        # 获取所有资产
        assets = Asset.query.all()
        latest_status = []
        
        for asset in assets:
            # 优先取“连通性”最新结果，其次DNS，其次篡改，最后才回退到任意最新
            latest_conn = MonitoringResult.query.filter_by(
                asset_id=asset.id, check_type='connectivity'
            ).order_by(MonitoringResult.created_at.desc()).first()
            latest_dns = MonitoringResult.query.filter_by(
                asset_id=asset.id, check_type='dns'
            ).order_by(MonitoringResult.created_at.desc()).first()
            latest_tamp = MonitoringResult.query.filter_by(
                asset_id=asset.id, check_type='tampering'
            ).order_by(MonitoringResult.created_at.desc()).first()
            latest_any = MonitoringResult.query.filter_by(
                asset_id=asset.id
            ).order_by(MonitoringResult.created_at.desc()).first()

            chosen = latest_conn or latest_dns or latest_tamp or latest_any

            if chosen:
                latest_status.append({
                    'asset_id': asset.id,
                    'asset_name': asset.name,
                    'asset_url': asset.url,
                    'ip_address': asset.ip_address,
                    'check_type': chosen.check_type,
                    'status': chosen.status,
                    'response_time': chosen.response_time,
                    'message': chosen.message,  # 修正：使用message而不是error_message
                    'last_check': chosen.created_at.isoformat()
                })
            else:
                # 如果没有监控结果，显示未监控状态
                latest_status.append({
                    'asset_id': asset.id,
                    'asset_name': asset.name,
                    'asset_url': asset.url,
                    'ip_address': asset.ip_address,
                    'check_type': 'N/A',
                    'status': 'unmonitored',
                    'response_time': None,
                    'message': None,
                    'last_check': None
                })
        
        return jsonify({
            'success': True,
            'data': latest_status,
            'total': len(latest_status)
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

# 统计相关路由
@monitoring_bp.route('/stats/overview', methods=['GET'])
def get_stats_overview():
    """获取统计概览"""
    try:
        # 资产统计
        total_assets = Asset.query.count()
        
        # 监控结果统计（最近24小时）
        start_time = datetime.utcnow() - timedelta(hours=24)
        
        recent_results = MonitoringResult.query.filter(
            MonitoringResult.created_at >= start_time
        ).all()
        
        # 按状态统计
        status_stats = {}
        for result in recent_results:
            status = result.status
            if status not in status_stats:
                status_stats[status] = 0
            status_stats[status] += 1
        
        # 按检查类型统计
        type_stats = {}
        for result in recent_results:
            check_type = result.check_type
            if check_type not in type_stats:
                type_stats[check_type] = 0
            type_stats[check_type] += 1

        # 关键检查类型的最新状况统计（24小时内成功/警告/错误数量）
        key_status = {
            'connectivity': {'success': 0, 'warning': 0, 'error': 0},
            'dns': {'success': 0, 'warning': 0, 'error': 0},
            'tampering': {'success': 0, 'warning': 0, 'error': 0}
        }
        for result in recent_results:
            ct = result.check_type
            st = result.status
            # 为避免误导：
            # 1) DNS 的 error 统一视为 warning（解析异常通常非致命）
            # 2) DNS 的 "IP变化"（常见于CDN）视为 success
            st_adj = st
            if ct == 'dns':
                if st == 'error':
                    st_adj = 'warning'
                elif st == 'warning' and (result.message or '').find('IP变化') != -1:
                    st_adj = 'success'
            if ct in key_status and st_adj in key_status[ct]:
                key_status[ct][st_adj] += 1
        
        return jsonify({
            'success': True,
            'data': {
                'total_assets': total_assets,
                'total_checks': len(recent_results),
                'status_distribution': status_stats,
                'check_type_distribution': type_stats,
                'key_status': key_status,
                'time_range': '24h'
            }
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500