from flask import Blueprint, request, jsonify
from models import db, Asset, MonitoringResult, DNSRecord
from datetime import datetime
import re

api_bp = Blueprint('api', __name__)

# 资产管理相关路由
@api_bp.route('/assets', methods=['GET'])
def get_assets():
    """获取所有资产列表"""
    try:
        # 支持按系统类型筛选
        system_type = request.args.get('system_type')
        query = Asset.query
        
        if system_type:
            query = query.filter_by(system_type=system_type)
        
        assets = query.all()
        return jsonify({
            'success': True,
            'data': [asset.to_dict() for asset in assets],
            'total': len(assets)
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@api_bp.route('/assets', methods=['POST'])
def create_asset():
    """创建新资产"""
    try:
        data = request.get_json()
        
        # 验证必填字段
        if not data.get('name') or not data.get('url'):
            return jsonify({
                'success': False,
                'error': '名称和URL是必填字段'
            }), 400
        
        # 验证URL格式
        if not is_valid_url(data['url']):
            return jsonify({
                'success': False,
                'error': '无效的URL格式'
            }), 400
        
        asset = Asset(
            name=data['name'],
            url=data['url'],
            ip_address=data.get('ip_address'),
            system_type=data.get('system_type')
        )
        
        db.session.add(asset)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'data': asset.to_dict(),
            'message': '资产创建成功'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@api_bp.route('/assets/<int:asset_id>', methods=['GET'])
def get_asset(asset_id):
    """获取单个资产详情"""
    try:
        asset = Asset.query.get_or_404(asset_id)
        
        # 获取相关的监测数据
        recent_results = MonitoringResult.query.filter_by(
            asset_id=asset_id
        ).order_by(MonitoringResult.created_at.desc()).limit(10).all()
        
        dns_record = DNSRecord.query.filter_by(asset_id=asset_id).first()
        
        asset_data = asset.to_dict()
        asset_data['monitoring_results'] = [result.to_dict() for result in recent_results]
        asset_data['dns_record'] = dns_record.to_dict() if dns_record else None
        
        return jsonify({
            'success': True,
            'data': asset_data
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@api_bp.route('/assets/<int:asset_id>', methods=['PUT'])
def update_asset(asset_id):
    """更新资产信息"""
    try:
        asset = Asset.query.get_or_404(asset_id)
        data = request.get_json()
        
        # 更新字段
        if 'name' in data:
            asset.name = data['name']
        if 'url' in data:
            if not is_valid_url(data['url']):
                return jsonify({
                    'success': False,
                    'error': '无效的URL格式'
                }), 400
            asset.url = data['url']
        if 'ip_address' in data:
            asset.ip_address = data['ip_address']
        if 'system_type' in data:
            asset.system_type = data['system_type']
        
        asset.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({
            'success': True,
            'data': asset.to_dict(),
            'message': '资产更新成功'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@api_bp.route('/assets/<int:asset_id>', methods=['DELETE'])
def delete_asset(asset_id):
    """删除资产"""
    try:
        asset = Asset.query.get_or_404(asset_id)
        # 先删除关联的监控结果与DNS记录，避免外键/非空约束错误
        MonitoringResult.query.filter_by(asset_id=asset_id).delete(synchronize_session=False)
        DNSRecord.query.filter_by(asset_id=asset_id).delete(synchronize_session=False)
        db.session.delete(asset)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '资产删除成功'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

# 批量删除资产
@api_bp.route('/assets/batch-delete', methods=['POST'])
def batch_delete_assets():
    """批量删除资产"""
    try:
        data = request.get_json() or {}
        ids = data.get('ids', [])
        if not isinstance(ids, list) or not ids:
            return jsonify({'success': False, 'error': '请提供要删除的资产ID列表'}), 400

        deleted_count = 0
        errors = []

        for i, asset_id in enumerate(ids):
            try:
                # 先删除关联数据
                MonitoringResult.query.filter_by(asset_id=asset_id).delete(synchronize_session=False)
                DNSRecord.query.filter_by(asset_id=asset_id).delete(synchronize_session=False)
                asset = Asset.query.get(asset_id)
                if not asset:
                    errors.append(f'ID {asset_id}: 未找到资产')
                    continue
                db.session.delete(asset)
                deleted_count += 1
            except Exception as e:
                errors.append(f'ID {asset_id}: {str(e)}')

        db.session.commit()

        return jsonify({
            'success': True,
            'data': {
                'deleted_count': deleted_count,
                'error_count': len(errors),
                'errors': errors
            },
            'message': f'批量删除完成，成功{deleted_count}个，失败{len(errors)}个'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

# 批量导入功能
@api_bp.route('/assets/batch', methods=['POST'])
def batch_import_assets():
    """批量导入资产"""
    try:
        data = request.get_json()
        assets_data = data.get('assets', [])
        
        if not assets_data:
            return jsonify({
                'success': False,
                'error': '没有提供资产数据'
            }), 400
        
        success_count = 0
        error_count = 0
        errors = []
        
        for i, asset_data in enumerate(assets_data):
            try:
                # 验证必填字段
                if not asset_data.get('name') or not asset_data.get('url'):
                    error_count += 1
                    errors.append(f'第{i+1}行: 名称和URL是必填字段')
                    continue
                
                # 验证URL格式
                if not is_valid_url(asset_data['url']):
                    error_count += 1
                    errors.append(f'第{i+1}行: 无效的URL格式')
                    continue
                
                # 检查是否已存在相同的URL
                existing = Asset.query.filter_by(url=asset_data['url']).first()
                if existing:
                    error_count += 1
                    errors.append(f'第{i+1}行: URL已存在')
                    continue
                
                asset = Asset(
                    name=asset_data['name'],
                    url=asset_data['url'],
                    ip_address=asset_data.get('ip_address'),
                    system_type=asset_data.get('system_type')
                )
                
                db.session.add(asset)
                success_count += 1
                
            except Exception as e:
                error_count += 1
                errors.append(f'第{i+1}行: {str(e)}')
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'data': {
                'success_count': success_count,
                'error_count': error_count,
                'total_count': len(assets_data),
                'errors': errors
            },
            'message': f'批量导入完成，成功{success_count}个，失败{error_count}个'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

# 辅助函数
def is_valid_url(url):
    """验证URL格式"""
    regex = re.compile(
        r'^(?:http|ftp)s?://'  # http:// or https://
        r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+(?:[A-Z]{2,6}\.?|[A-Z0-9-]{2,}\.?)|'  # domain...
        r'localhost|'  # localhost...
        r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # ...or ip
        r'(?::\d+)?'  # optional port
        r'(?:/?|[/?]\S+)$', re.IGNORECASE)
    return re.match(regex, url) is not None