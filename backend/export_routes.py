from flask import Blueprint, jsonify, request, send_file, Response
import csv
import json
import io
from datetime import datetime, timedelta
from models import db, Asset, MonitoringResult, DNSRecord

export_bp = Blueprint('export', __name__)

def generate_csv(data, headers):
    """生成CSV格式的数据"""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    
    for row in data:
        writer.writerow(row)
    
    output.seek(0)
    return output.getvalue()

def generate_json(data):
    """生成JSON格式的数据"""
    return json.dumps(data, ensure_ascii=False, indent=2)

def generate_excel_html(title, headers, rows):
    """生成可被Excel打开的HTML表格（无需依赖第三方库）"""
    header_html = ''.join([f'<th>{h}</th>' for h in headers])
    rows_html = '\n'.join([
        '<tr>' + ''.join([f'<td>{(c if c is not None else "")}</td>' for c in row]) + '</tr>'
        for row in rows
    ])
    html = f"""
    <html>
      <head>
        <meta charset="utf-8" />
        <style>
          table {{ border-collapse: collapse; width: 100%; }}
          th, td {{ border: 1px solid #999; padding: 6px; text-align: left; }}
        </style>
      </head>
      <body>
        <h2>{title}</h2>
        <table>
          <thead><tr>{header_html}</tr></thead>
          <tbody>
            {rows_html}
          </tbody>
        </table>
      </body>
    </html>
    """
    return html

@export_bp.route('/export/assets', methods=['GET'])
def export_assets():
    """导出资产数据"""
    try:
        format_type = request.args.get('format', 'csv')
        assets = Asset.query.all()
        
        if format_type == 'csv':
            headers = ['ID', '名称', 'URL', 'IP地址', '系统类型', '创建时间', '更新时间']
            data = []
            
            for asset in assets:
                data.append([
                    asset.id,
                    asset.name,
                    asset.url,
                    asset.ip_address or '',
                    asset.system_type or '',
                    asset.created_at.strftime('%Y-%m-%d %H:%M:%S'),
                    asset.updated_at.strftime('%Y-%m-%d %H:%M:%S')
                ])
            
            csv_data = generate_csv(data, headers)
            # 以utf-8-sig加入BOM，避免Excel中文乱码
            bom_bytes = csv_data.encode('utf-8-sig')
            return Response(
                bom_bytes,
                mimetype='text/csv; charset=utf-8',
                headers={
                    'Content-Disposition': f'attachment; filename=assets_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
                }
            )
        elif format_type == 'excel':
            headers = ['ID', '名称', 'URL', 'IP地址', '系统类型', '创建时间', '更新时间']
            rows = []
            for asset in assets:
                rows.append([
                    asset.id,
                    asset.name,
                    asset.url,
                    asset.ip_address or '',
                    asset.system_type or '',
                    asset.created_at.strftime('%Y-%m-%d %H:%M:%S'),
                    asset.updated_at.strftime('%Y-%m-%d %H:%M:%S')
                ])
            html = generate_excel_html('资产列表', headers, rows)
            filename = f"assets_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xls"
            return Response(
                html.encode('utf-8'),
                mimetype='application/vnd.ms-excel; charset=utf-8',
                headers={'Content-Disposition': f'attachment; filename={filename}'}
            )
        
        else:  # JSON
            assets_data = []
            for asset in assets:
                assets_data.append({
                    'id': asset.id,
                    'name': asset.name,
                    'url': asset.url,
                    'ip_address': asset.ip_address,
                    'system_type': asset.system_type,
                    'created_at': asset.created_at.isoformat(),
                    'updated_at': asset.updated_at.isoformat()
                })
            
            json_data = generate_json(assets_data)
            return Response(
                json_data,
                mimetype='application/json; charset=utf-8',
                headers={
                    'Content-Disposition': f'attachment; filename=assets_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json'
                }
            )
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@export_bp.route('/export/monitoring-results', methods=['GET'])
def export_monitoring_results():
    """导出监控结果数据"""
    try:
        format_type = request.args.get('format', 'csv')
        days = int(request.args.get('days', 30))  # 默认导出最近30天的数据
        
        start_date = datetime.utcnow() - timedelta(days=days)
        results = MonitoringResult.query.filter(
            MonitoringResult.created_at >= start_date
        ).order_by(MonitoringResult.created_at.desc()).all()
        
        if format_type == 'csv':
            headers = ['资产ID', '资产名称', '检查类型', '状态', '响应时间', '消息', '检查时间']
            data = []
            
            for result in results:
                asset = Asset.query.get(result.asset_id)
                data.append([
                    result.asset_id,
                    asset.name if asset else '未知',
                    result.check_type,
                    result.status,
                    f"{result.response_time:.3f}" if result.response_time else '',
                    result.message or '',
                    result.created_at.strftime('%Y-%m-%d %H:%M:%S')
                ])
            
            csv_data = generate_csv(data, headers)
            bom_bytes = csv_data.encode('utf-8-sig')
            return Response(
                bom_bytes,
                mimetype='text/csv; charset=utf-8',
                headers={
                    'Content-Disposition': f'attachment; filename=monitoring_results_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
                }
            )
        elif format_type == 'excel':
            headers = ['资产ID', '资产名称', '检查类型', '状态', '响应时间', '消息', '检查时间']
            rows = []
            for result in results:
                asset = Asset.query.get(result.asset_id)
                rows.append([
                    result.asset_id,
                    asset.name if asset else '未知',
                    result.check_type,
                    result.status,
                    f"{result.response_time:.3f}" if result.response_time else '',
                    result.message or '',
                    result.created_at.strftime('%Y-%m-%d %H:%M:%S')
                ])
            html = generate_excel_html('监控结果', headers, rows)
            filename = f"monitoring_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xls"
            return Response(
                html.encode('utf-8'),
                mimetype='application/vnd.ms-excel; charset=utf-8',
                headers={'Content-Disposition': f'attachment; filename={filename}'}
            )
        
        else:  # JSON
            results_data = []
            for result in results:
                asset = Asset.query.get(result.asset_id)
                results_data.append({
                    'asset_id': result.asset_id,
                    'asset_name': asset.name if asset else '未知',
                    'check_type': result.check_type,
                    'status': result.status,
                    'response_time': result.response_time,
                    'message': result.message,
                    'created_at': result.created_at.isoformat()
                })
            
            json_data = generate_json(results_data)
            return Response(
                json_data,
                mimetype='application/json; charset=utf-8',
                headers={
                    'Content-Disposition': f'attachment; filename=monitoring_results_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json'
                }
            )
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@export_bp.route('/export/report', methods=['GET'])
def export_comprehensive_report():
    """导出综合报告"""
    try:
        # 获取基本统计信息
        total_assets = Asset.query.count()
        total_checks = MonitoringResult.query.count()
        
        # 获取最近7天的监控统计
        last_7_days = datetime.utcnow() - timedelta(days=7)
        recent_results = MonitoringResult.query.filter(
            MonitoringResult.created_at >= last_7_days
        ).all()
        
        # 统计各种状态
        status_stats = {}
        for result in recent_results:
            status = result.status
            if status not in status_stats:
                status_stats[status] = 0
            status_stats[status] += 1
        
        # 获取每个资产的监控状态
        asset_monitoring_stats = []
        assets = Asset.query.all()
        
        for asset in assets:
            asset_results = MonitoringResult.query.filter_by(asset_id=asset.id).order_by(MonitoringResult.created_at.desc()).limit(10).all()
            
            if asset_results:
                success_rate = len([r for r in asset_results if r.status == 'success']) / len(asset_results) * 100
                avg_response_time = sum([r.response_time for r in asset_results if r.response_time]) / len([r for r in asset_results if r.response_time]) if any(r.response_time for r in asset_results) else 0
                
                asset_monitoring_stats.append({
                    'asset_name': asset.name,
                    'url': asset.url,
                    'success_rate': round(success_rate, 2),
                    'avg_response_time': round(avg_response_time, 3) if avg_response_time else None,
                    'total_checks': len(asset_results),
                    'last_check': asset_results[0].created_at.strftime('%Y-%m-%d %H:%M:%S')
                })
        
        # 生成报告数据
        report_data = {
            'report_generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'summary': {
                'total_assets': total_assets,
                'total_checks': total_checks,
                'recent_checks_7_days': len(recent_results),
                'status_distribution': status_stats
            },
            'asset_monitoring_details': asset_monitoring_stats,
            'recommendations': generate_recommendations(asset_monitoring_stats)
        }
        
        format_type = request.args.get('format', 'json')
        if format_type == 'excel':
            # 概要信息
            summary_headers = ['总资产', '总检查次数', '最近7天检查数']
            summary_rows = [[
                report_data['summary']['total_assets'],
                report_data['summary']['total_checks'],
                report_data['summary']['recent_checks_7_days']
            ]]
            summary_html = generate_excel_html('综合报告-概要', summary_headers, summary_rows)

            # 资产详情
            detail_headers = ['资产名称', 'URL', '成功率(%)', '平均响应时间', '检查总数', '最近检查时间']
            detail_rows = [
                [d['asset_name'], d['url'], d['success_rate'], d.get('avg_response_time') or '', d['total_checks'], d['last_check']]
                for d in asset_monitoring_stats
            ]
            detail_html = generate_excel_html('综合报告-资产详情', detail_headers, detail_rows)

            combined_html = f"<html><head><meta charset='utf-8' /></head><body>{summary_html}<hr/>{detail_html}</body></html>"
            filename = f"comprehensive_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xls"
            return Response(
                combined_html.encode('utf-8'),
                mimetype='application/vnd.ms-excel; charset=utf-8',
                headers={'Content-Disposition': f'attachment; filename={filename}'}
            )
        elif format_type == 'word':
            # 生成Word（.doc）可阅读的HTML报告（优化表格适配页宽与换行）
            html_parts = []
            html_parts.append("<html><head><meta charset='utf-8'>")
            html_parts.append("<title>综合报告</title>")
            # 调整样式：固定表格布局、缩小内边距、强制长文本换行，设置列宽
            html_parts.append("<style>body{font-family:Arial,\5FAE\8F6F\96C5\9ED1;line-height:1.6;margin:16px;} h1,h2{margin:8px 0;} table{border-collapse:collapse;width:100%;table-layout:fixed;} th,td{border:1px solid #ccc;padding:4px;text-align:left;vertical-align:top;word-wrap:break-word;overflow-wrap:anywhere;word-break:break-all;font-size:12px;} .section{margin-top:12px;} .narrow{font-size:12px} .col-name{width:18%;} .col-url{width:34%;} .col-rate{width:12%;} .col-rt{width:18%;} .col-last{width:18%;}</style>")
            html_parts.append("</head><body>")
            html_parts.append(f"<h1>综合报告（生成时间：{report_data['report_generated_at']}）</h1>")
            # 概要
            html_parts.append("<div class='section'><h2>概要</h2>")
            html_parts.append("<table><thead><tr><th>总资产</th><th>总检查次数</th><th>最近7天检查数</th></tr></thead><tbody>")
            html_parts.append(f"<tr><td>{report_data['summary']['total_assets']}</td><td>{report_data['summary']['total_checks']}</td><td>{report_data['summary']['recent_checks_7_days']}</td></tr>")
            html_parts.append("</tbody></table></div>")
            # 状态分布
            html_parts.append("<div class='section'><h2>状态分布</h2><table><thead><tr><th>状态</th><th>数量</th></tr></thead><tbody>")
            for status, count in report_data['summary']['status_distribution'].items():
                html_parts.append(f"<tr><td>{status}</td><td>{count}</td></tr>")
            html_parts.append("</tbody></table></div>")
            # 资产详情
            html_parts.append("<div class='section'><h2>资产监控详情</h2><table class='narrow'>")
            # 使用colgroup固定列宽，避免Word中列宽超出页边距
            html_parts.append("<colgroup><col class='col-name'><col class='col-url'><col class='col-rate'><col class='col-rt'><col class='col-last'></colgroup>")
            html_parts.append("<thead><tr><th class='col-name'>资产名称</th><th class='col-url'>URL</th><th class='col-rate'>成功率(%)</th><th class='col-rt'>平均响应时间(秒)</th><th class='col-last'>最近检查时间</th></tr></thead><tbody>")
            for asset in report_data['asset_monitoring_details']:
                # 为URL插入软换行标记，避免长链接导致宽度溢出
                url_raw = asset['url'] or ''
                url_display = (url_raw
                               .replace('/', '/<wbr>')
                               .replace('-', '-<wbr>')
                               .replace('.', '.<wbr>')
                               .replace('?', '?<wbr>')
                               .replace('&', '&<wbr>')
                               .replace('=', '=<wbr>'))
                avg_rt = asset['avg_response_time'] if asset['avg_response_time'] is not None else ''
                html_parts.append(f"<tr><td class='col-name'>{asset['asset_name']}</td><td class='col-url'>{url_display}</td><td class='col-rate'>{asset['success_rate']}</td><td class='col-rt'>{avg_rt}</td><td class='col-last'>{asset['last_check']}</td></tr>")
            html_parts.append("</tbody></table></div>")
            # 建议
            html_parts.append("<div class='section'><h2>监控建议</h2><table><thead><tr><th>类型</th><th>对象</th><th>建议</th></tr></thead><tbody>")
            for rec in report_data['recommendations']:
                html_parts.append(f"<tr><td>{rec['type']}</td><td>{rec['asset']}</td><td>{rec['message']}</td></tr>")
            html_parts.append("</tbody></table></div>")
            html_parts.append("</body></html>")

            html_doc = ''.join(html_parts)
            filename = f"comprehensive_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.doc"
            return Response(
                html_doc.encode('utf-8'),
                mimetype='application/msword; charset=utf-8',
                headers={'Content-Disposition': f'attachment; filename={filename}'}
            )
        elif format_type == 'pdf':
            # 使用reportlab生成简洁的PDF综合报告
            try:
                from reportlab.lib.pagesizes import A4
                from reportlab.pdfgen import canvas
                from reportlab.lib import colors
                from reportlab.lib.units import mm
                from reportlab.pdfbase.ttfonts import TTFont
                from reportlab.pdfbase import pdfmetrics
                import tempfile
                import os
                # 创建临时文件
                tmp = tempfile.NamedTemporaryFile(delete=False, suffix='.pdf')
                c = canvas.Canvas(tmp.name, pagesize=A4)
                width, height = A4
                # 注册中文字体（优先使用系统字体），以确保中文可显示
                def _register_cn_font():
                    candidates = [
                        ('SimHei', r'C:\\Windows\\Fonts\\simhei.ttf'),
                        ('MicrosoftYaHei', r'C:\\Windows\\Fonts\\msyh.ttf'),
                        ('MicrosoftYaHei', r'C:\\Windows\\Fonts\\msyh.ttc'),
                        ('SimSun', r'C:\\Windows\\Fonts\\simsun.ttc'),
                    ]
                    for name, path in candidates:
                        if os.path.exists(path):
                            try:
                                pdfmetrics.registerFont(TTFont(name, path))
                                return name
                            except Exception:
                                continue
                    return None
                cn_font = _register_cn_font()
                title_font = cn_font if cn_font else 'Helvetica-Bold'
                text_font = cn_font if cn_font else 'Helvetica'
                
                # 标题
                c.setFont(title_font, 16)
                c.drawString(20*mm, height - 20*mm, "网站监测综合报告")
                c.setFont(text_font, 10)
                c.setFillColor(colors.gray)
                c.drawString(20*mm, height - 26*mm, f"生成时间：{report_data['report_generated_at']}")
                c.setFillColor(colors.black)
                
                y = height - 34*mm
                
                # 概要
                c.setFont(title_font, 12)
                c.drawString(20*mm, y, "概要")
                y -= 8*mm
                c.setFont(text_font, 11)
                c.drawString(20*mm, y, f"总资产：{report_data['summary']['total_assets']}")
                y -= 6*mm
                c.drawString(20*mm, y, f"总检查次数：{report_data['summary']['total_checks']}")
                y -= 6*mm
                c.drawString(20*mm, y, f"最近7天检查数：{report_data['summary']['recent_checks_7_days']}")
                y -= 8*mm
                
                # 状态分布
                c.setFont(title_font, 12)
                c.drawString(20*mm, y, "状态分布")
                y -= 8*mm
                c.setFont(text_font, 10)
                for status, count in report_data['summary']['status_distribution'].items():
                    c.drawString(24*mm, y, f"{status}: {count}")
                    y -= 6*mm
                    if y < 30*mm:
                        c.showPage()
                        width, height = A4
                        y = height - 20*mm
                        c.setFont(text_font, 10)
                
                # 资产详情
                c.setFont(title_font, 12)
                if y < 40*mm:
                    c.showPage(); y = height - 20*mm
                c.drawString(20*mm, y, "资产监控详情（最近10条）")
                y -= 8*mm
                c.setFont(text_font, 9)
                for d in report_data['asset_monitoring_details']:
                    avg_rt = d['avg_response_time'] if d['avg_response_time'] is not None else '-'
                    line = f"名称:{d['asset_name']} | 成功率:{d['success_rate']}% | 平均响应:{avg_rt}s | 最近:{d['last_check']}"
                    c.drawString(22*mm, y, line)
                    y -= 6*mm
                    if y < 30*mm:
                        c.showPage(); y = height - 20*mm; c.setFont(text_font, 9)
                
                # 建议
                c.setFont(title_font, 12)
                if y < 40*mm:
                    c.showPage(); y = height - 20*mm
                c.drawString(20*mm, y, "监控建议")
                y -= 8*mm
                c.setFont(text_font, 10)
                for rec in report_data['recommendations']:
                    c.drawString(22*mm, y, f"[{rec['type']}] {rec['asset']} - {rec['message']}")
                    y -= 6*mm
                    if y < 30*mm:
                        c.showPage(); y = height - 20*mm; c.setFont(text_font, 10)
                
                c.showPage()
                c.save()
                
                filename = f"comprehensive_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
                return send_file(tmp.name, as_attachment=True, download_name=filename, mimetype='application/pdf')
            except Exception as e:
                return jsonify({'error': f'生成PDF失败: {str(e)}'}), 500
        else:
            # 生成JSON格式的报告
            json_data = generate_json(report_data)
            return Response(
                json_data,
                mimetype='application/json; charset=utf-8',
                headers={
                    'Content-Disposition': f'attachment; filename=comprehensive_report_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json'
                }
            )
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def generate_recommendations(asset_stats):
    """生成监控建议"""
    recommendations = []
    
    for asset in asset_stats:
        if asset['success_rate'] < 90:
            recommendations.append({
                'type': 'warning',
                'asset': asset['asset_name'],
                'message': f'资产 "{asset["asset_name"]}" 的成功率较低 ({asset["success_rate"]}%)，建议检查服务状态'
            })
        
        if asset['avg_response_time'] and asset['avg_response_time'] > 5:
            recommendations.append({
                'type': 'performance',
                'asset': asset['asset_name'],
                'message': f'资产 "{asset["asset_name"]}" 的平均响应时间较长 ({asset["avg_response_time"]:.3f}秒)，建议优化性能'
            })
    
    if not recommendations:
        recommendations.append({
            'type': 'info',
            'asset': '系统',
            'message': '所有监控资产运行正常，无需特别关注'
        })
    
    return recommendations

@export_bp.route('/stats/overview', methods=['GET'])
def get_overview_stats():
    """获取系统概览统计"""
    try:
        total_assets = Asset.query.count()
        total_checks = MonitoringResult.query.count()
        
        # 获取状态分布
        status_distribution = {}
        if total_checks > 0:
            status_counts = db.session.query(
                MonitoringResult.status,
                db.func.count(MonitoringResult.id)
            ).group_by(MonitoringResult.status).all()
            
            for status, count in status_counts:
                status_distribution[status] = count
        
        # 获取活跃监控数（最近24小时有检查记录的资产数）
        last_24_hours = datetime.utcnow() - timedelta(hours=24)
        active_monitors = db.session.query(db.func.count(db.distinct(MonitoringResult.asset_id))).filter(
            MonitoringResult.created_at >= last_24_hours
        ).scalar()
        
        return jsonify({
            'data': {
                'total_assets': total_assets,
                'total_checks': total_checks,
                'active_monitors': active_monitors or 0,
                'status_distribution': status_distribution
            }
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500