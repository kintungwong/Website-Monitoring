from flask import Blueprint, request, jsonify, send_file
from models import db, Asset, MonitoringResult
from datetime import datetime
import csv
import json
import io
import os

export_bp = Blueprint('export', __name__)

@export_bp.route('/api/export/assets', methods=['GET'])
def export_assets():
    """导出资产数据"""
    try:
        # 获取查询参数
        format_type = request.args.get('format', 'csv')  # csv 或 json
        system_type = request.args.get('system_type')
        
        # 构建查询
        query = Asset.query
        if system_type:
            query = query.filter_by(system_type=system_type)
        
        assets = query.all()
        
        if format_type == 'csv':
            return export_assets_csv(assets)
        elif format_type == 'json':
            return export_assets_json(assets)
        else:
            return jsonify({
                'success': False,
                'error': '不支持的导出格式'
            }), 400
            
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

def export_assets_csv(assets):
    """导出资产数据为CSV格式"""
    output = io.StringIO()
    writer = csv.writer(output)
    
    # 写入表头
    writer.writerow(['ID', '名称', 'URL', 'IP地址', '系统类型', '创建时间', '更新时间'])
    
    # 写入数据
    for asset in assets:
        writer.writerow([
            asset.id,
            asset.name,
            asset.url,
            asset.ip_address or '',
            asset.system_type or '',
            asset.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            asset.updated_at.strftime('%Y-%m-%d %H:%M:%S')
        ])
    
    # 准备文件
    output.seek(0)
    filename = f"assets_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    
    return send_file(
        io.BytesIO(output.getvalue().encode('utf-8')),
        mimetype='text/csv',
        as_attachment=True,
        download_name=filename
    )

def export_assets_json(assets):
    """导出资产数据为JSON格式"""
    data = {
        'export_time': datetime.now().isoformat(),
        'total_count': len(assets),
        'assets': [asset.to_dict() for asset in assets]
    }
    
    output = io.StringIO()
    json.dump(data, output, ensure_ascii=False, indent=2)
    
    filename = f"assets_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    
    return send_file(
        io.BytesIO(output.getvalue().encode('utf-8')),
        mimetype='application/json',
        as_attachment=True,
        download_name=filename
    )

@export_bp.route('/api/export/monitoring-results', methods=['GET'])
def export_monitoring_results():
    """导出监控结果数据"""
    try:
        # 获取查询参数
        format_type = request.args.get('format', 'csv')
        asset_id = request.args.get('asset_id', type=int)
        check_type = request.args.get('check_type')
        time_range = request.args.get('time_range', '24h')
        
        # 构建查询
        query = MonitoringResult.query
        
        if asset_id:
            query = query.filter_by(asset_id=asset_id)
        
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
            elif time_range == '30d':
                start_time = datetime.utcnow() - timedelta(days=30)
            else:
                start_time = datetime.utcnow() - timedelta(hours=24)
            
            query = query.filter(MonitoringResult.created_at >= start_time)
        
        results = query.order_by(MonitoringResult.created_at.desc()).all()
        
        if format_type == 'csv':
            return export_monitoring_results_csv(results)
        elif format_type == 'json':
            return export_monitoring_results_json(results)
        else:
            return jsonify({
                'success': False,
                'error': '不支持的导出格式'
            }), 400
            
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

def export_monitoring_results_csv(results):
    """导出监控结果为CSV格式"""
    output = io.StringIO()
    writer = csv.writer(output)
    
    # 写入表头
    writer.writerow(['ID', '资产ID', '检查类型', '状态', '响应时间(ms)', '状态码', '消息', '创建时间'])
    
    # 写入数据
    for result in results:
        writer.writerow([
            result.id,
            result.asset_id,
            result.check_type,
            result.status,
            f"{result.response_time * 1000:.1f}" if result.response_time else '',
            result.status_code or '',
            result.message or '',
            result.created_at.strftime('%Y-%m-%d %H:%M:%S')
        ])
    
    # 准备文件
    output.seek(0)
    filename = f"monitoring_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    
    return send_file(
        io.BytesIO(output.getvalue().encode('utf-8')),
        mimetype='text/csv',
        as_attachment=True,
        download_name=filename
    )

def export_monitoring_results_json(results):
    """导出监控结果为JSON格式"""
    data = {
        'export_time': datetime.now().isoformat(),
        'total_count': len(results),
        'results': [result.to_dict() for result in results]
    }
    
    output = io.StringIO()
    json.dump(data, output, ensure_ascii=False, indent=2)
    
    filename = f"monitoring_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    
    return send_file(
        io.BytesIO(output.getvalue().encode('utf-8')),
        mimetype='application/json',
        as_attachment=True,
        download_name=filename
    )

@export_bp.route('/api/export/report', methods=['GET'])
def export_comprehensive_report():
    """导出综合报告"""
    try:
        # 获取所有资产和最近的监控结果
        assets = Asset.query.all()
        
        # 获取最近24小时的监控结果
        start_time = datetime.utcnow() - timedelta(hours=24)
        recent_results = MonitoringResult.query.filter(
            MonitoringResult.created_at >= start_time
        ).all()
        
        # 统计数据
        total_assets = len(assets)
        total_checks = len(recent_results)
        
        # 按状态统计
        status_stats = {}
        for result in recent_results:
            status = result.status
            status_stats[status] = status_stats.get(status, 0) + 1
        
        # 按检查类型统计
        type_stats = {}
        for result in recent_results:
            check_type = result.check_type
            type_stats[check_type] = type_stats.get(check_type, 0) + 1
        
        # 生成报告数据
        report_data = {
            'report_time': datetime.now().isoformat(),
            'report_period': '24小时',
            'summary': {
                'total_assets': total_assets,
                'total_checks': total_checks,
                'status_distribution': status_stats,
                'check_type_distribution': type_stats
            },
            'assets': [],
            'detailed_results': []
        }
        
        # 添加资产信息
        for asset in assets:
            asset_data = asset.to_dict()
            
            # 获取该资产的最近监控结果
            asset_results = [r.to_dict() for r in recent_results if r.asset_id == asset.id]
            asset_data['recent_results'] = asset_results
            
            report_data['assets'].append(asset_data)
        
        # 添加详细结果
        report_data['detailed_results'] = [r.to_dict() for r in recent_results]
        
        # 导出为JSON格式
        output = io.StringIO()
        json.dump(report_data, output, ensure_ascii=False, indent=2)
        
        filename = f"comprehensive_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        return send_file(
            io.BytesIO(output.getvalue().encode('utf-8')),
            mimetype='application/json',
            as_attachment=True,
            download_name=filename
        )
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

# 修复导入错误
from datetime import timedelta