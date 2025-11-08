import requests
import re
import dns.resolver
import hashlib
import time
import random
from datetime import datetime
from models import db, MonitoringResult, DNSRecord
import socket
from urllib.parse import urlparse

class WebsiteMonitor:
    def __init__(self, timeout=10):
        self.timeout = timeout
        self.session = requests.Session()
        # 常见浏览器UA池，降低被安全设备识别为脚本的概率
        self._ua_pool = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Edg/121.0 Chrome/121.0 Safari/537.36'
        ]
        # 默认保持连接，减少握手频次
        self.session.headers.update({
            'Connection': 'keep-alive'
        })

    def _build_headers(self):
        # 生成接近真实浏览器的请求头，并进行UA轮换
        return {
            'User-Agent': random.choice(self._ua_pool),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Cache-Control': 'no-cache',
            'Upgrade-Insecure-Requests': '1'
        }
    
    def check_connectivity(self, url):
        """检查网页连通性"""
        start_time = time.time()
        # 轻微随机抖动，避免批量请求呈现同步特征
        try:
            time.sleep(random.uniform(0.05, 0.25))
        except Exception:
            pass
        try:
            # HEAD优先，降低页面体积请求带来的拦截概率
            head_resp = self.session.head(
                url,
                timeout=self.timeout,
                allow_redirects=True,
                headers=self._build_headers()
            )
            head_rt = time.time() - start_time

            # 如果站点不支持HEAD或返回异常，再回退GET
            response = None
            response_time = None
            if head_resp.status_code in (405, 500):
                get_start = time.time()
                response = self.session.get(
                    url,
                    timeout=self.timeout,
                    allow_redirects=True,
                    headers=self._build_headers()
                )
                response_time = time.time() - get_start
            else:
                response = head_resp
                response_time = head_rt
            
            # 根据状态码判断结果
            if response.status_code == 200:
                status = 'success'
                message = '网站访问正常'
            elif 300 <= response.status_code < 400:
                status = 'warning'
                message = f'重定向: {response.status_code}'
            elif response.status_code in (401, 403):
                # 访问受限通常表示服务可达但有鉴权/防护限制
                status = 'warning'
                message = f'访问受限: {response.status_code}'
            elif 400 <= response.status_code < 500:
                status = 'error'
                message = f'客户端错误: {response.status_code}'
            else:
                status = 'error'
                message = f'服务器错误: {response.status_code}'
            
            return {
                'status': status,
                'status_code': response.status_code,
                'response_time': round(response_time, 3),
                'message': message
            }
            
        except requests.exceptions.Timeout:
            return {
                'status': 'error',
                'status_code': None,
                'response_time': self.timeout,
                'message': '连接超时'
            }
        except requests.exceptions.ConnectionError:
            # 尝试使用HEAD回退，有些站点限制GET但允许HEAD
            try:
                head_start = time.time()
                head_resp = self.session.head(url, timeout=self.timeout, allow_redirects=True, headers=self._build_headers())
                head_rt = time.time() - head_start
                if head_resp.status_code < 500:
                    status = 'warning' if head_resp.status_code != 200 else 'success'
                    message = f'HEAD可达: {head_resp.status_code}'
                    return {
                        'status': status,
                        'status_code': head_resp.status_code,
                        'response_time': round(head_rt, 3),
                        'message': message
                    }
            except Exception:
                pass
            return {
                'status': 'error',
                'status_code': None,
                'response_time': None,
                'message': '连接失败'
            }
        except requests.exceptions.SSLError as e:
            # SSL 证书验证失败，尝试忽略验证
            try:
                response = self.session.get(url, timeout=self.timeout, allow_redirects=True, verify=False, headers=self._build_headers())
                response_time = time.time() - start_time
                # 对响应码分类
                if response.status_code == 200:
                    status = 'warning'
                    msg_detail = 'SSL证书验证失败，已忽略'
                elif response.status_code in (401, 403):
                    status = 'warning'
                    msg_detail = f'访问受限: {response.status_code}（SSL忽略）'
                elif 300 <= response.status_code < 400:
                    status = 'warning'
                    msg_detail = f'重定向: {response.status_code}（SSL忽略）'
                else:
                    status = 'error'
                    msg_detail = f'服务器错误: {response.status_code}（SSL忽略）'
                return {
                    'status': status,
                    'status_code': response.status_code,
                    'response_time': round(response_time, 3),
                    'message': msg_detail
                }
            except Exception as e_inner:
                return {
                    'status': 'error',
                    'status_code': None,
                    'response_time': None,
                    'message': f'SSL证书错误且无法忽略: {str(e_inner)}'
                }
        except Exception as e:
            return {
                'status': 'error',
                'status_code': None,
                'response_time': None,
                'message': f'未知错误: {str(e)}'
            }
    
    def check_dns_hijacking(self, url, dns_server='8.8.8.8', asset_id=None):
        """检查DNS劫持"""
        try:
            # 解析域名
            domain = urlparse(url).netloc
            if not domain:
                domain = url.split('/')[0]
            # 去掉端口
            domain = domain.split(':')[0]
            
            # 如果目标是IP地址，则跳过DNS检查并视为正常
            ipv4_match = re.match(r'^\d{1,3}(?:\.\d{1,3}){3}$', domain)
            if ipv4_match:
                parts = domain.split('.')
                if all(0 <= int(p) <= 255 for p in parts):
                    return {
                        'status': 'success',
                        'initial_ip': domain,
                        'current_ip': domain,
                        'is_hijacked': False,
                        'message': '目标为IP地址，DNS检查跳过'
                    }
            
            # 设置DNS服务器
            resolver = dns.resolver.Resolver()
            resolver.nameservers = [dns_server]
            
            # 获取当前IP地址
            try:
                answers = resolver.resolve(domain, 'A')
                current_ips = [str(answer) for answer in answers]
            except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer, dns.resolver.Timeout) as e:
                return {
                    'status': 'warning',
                    'initial_ip': None,
                    'current_ip': None,
                    'is_hijacked': None,
                    'message': f'DNS解析异常: {str(e)}'
                }
            
            # 检查是否已存在DNS记录
            dns_record = None
            try:
                if asset_id is not None:
                    dns_record = DNSRecord.query.filter_by(domain=domain, asset_id=asset_id).first()
                else:
                    dns_record = DNSRecord.query.filter_by(domain=domain).first()
            except Exception:
                dns_record = DNSRecord.query.filter_by(domain=domain).first()
            
            if not dns_record:
                # 首次解析，保存初始IP
                dns_record = DNSRecord(
                    asset_id=asset_id if asset_id is not None else DNSRecord.asset_id.default.arg if hasattr(DNSRecord.asset_id, 'default') else None,
                    domain=domain,
                    initial_ip=current_ips[0] if current_ips else '',
                    current_ip=current_ips[0] if current_ips else '',
                    dns_server=dns_server,
                    is_hijacked=False
                )
                # 仅在提供asset_id时保存，防止数据库约束错误
                if asset_id is not None:
                    db.session.add(dns_record)
                    db.session.commit()
                
                return {
                    'status': 'success',
                    'initial_ip': current_ips[0] if current_ips else '',
                    'current_ip': current_ips[0] if current_ips else '',
                    'is_hijacked': False,
                    'message': '首次DNS解析成功'
                }
            else:
                # 对比IP地址
                initial_ip = dns_record.initial_ip
                current_ip = current_ips[0] if current_ips else ''
                is_hijacked = initial_ip != current_ip
                
                # 更新记录
                dns_record.current_ip = current_ip
                dns_record.is_hijacked = is_hijacked
                dns_record.updated_at = datetime.utcnow()
                db.session.commit()
                
                if is_hijacked:
                    # 对CDN切换等场景防止误报，改为warning并提示人工核验
                    return {
                        'status': 'warning',
                        'initial_ip': initial_ip,
                        'current_ip': current_ip,
                        'is_hijacked': True,
                        'message': f'IP变化（可能为CDN），从 {initial_ip} 到 {current_ip}，请人工核验'
                    }
                else:
                    return {
                        'status': 'success',
                        'initial_ip': initial_ip,
                        'current_ip': current_ip,
                        'is_hijacked': False,
                        'message': 'DNS解析正常'
                    }
                
        except Exception as e:
            return {
                'status': 'warning',
                'initial_ip': None,
                'current_ip': None,
                'is_hijacked': None,
                'message': f'DNS检查出现异常: {str(e)}'
            }
    
    def check_page_tampering(self, url, check_type='content', reference_content=None):
        """检查页面篡改"""
        try:
            response = self.session.get(url, timeout=self.timeout, allow_redirects=True, headers=self._build_headers())
            
            if response.status_code != 200:
                # 对403/401改为warning，其他错误仍为error
                status = 'warning' if response.status_code in (401, 403) else 'error'
                return {
                    'status': status,
                    'is_tampered': None,
                    'message': f'无法获取页面: {response.status_code}'
                }
            
            current_content = response.text
            
            if check_type == 'hash':
                # 使用哈希值检查
                current_hash = hashlib.md5(current_content.encode('utf-8')).hexdigest()
                
                if not reference_content:
                    return {
                        'status': 'success',
                        'is_tampered': False,
                        'current_hash': current_hash,
                        'reference_hash': None,
                        'message': '首次检查，保存哈希值作为参考'
                    }
                else:
                    is_tampered = current_hash != reference_content
                    if is_tampered:
                        return {
                            'status': 'error',
                            'is_tampered': True,
                            'current_hash': current_hash,
                            'reference_hash': reference_content,
                            'message': '页面内容被篡改'
                        }
                    else:
                        return {
                            'status': 'success',
                            'is_tampered': False,
                            'current_hash': current_hash,
                            'reference_hash': reference_content,
                            'message': '页面内容正常'
                        }
            
            elif check_type == 'content':
                # 内容对比检查
                if not reference_content:
                    return {
                        'status': 'success',
                        'is_tampered': False,
                        'current_content_length': len(current_content),
                        'reference_content_length': None,
                        'message': '首次检查，保存内容作为参考'
                    }
                else:
                    # 简单的内容相似度检查
                    current_length = len(current_content)
                    ref_length = len(reference_content)
                    
                    # 如果长度差异超过10%，认为可能被篡改
                    length_diff = abs(current_length - ref_length) / max(current_length, ref_length)
                    is_tampered = length_diff > 0.1
                    
                    if is_tampered:
                        return {
                            'status': 'error',
                            'is_tampered': True,
                            'current_content_length': current_length,
                            'reference_content_length': ref_length,
                            'length_difference': f'{length_diff:.1%}',
                            'message': '页面内容长度变化较大，可能被篡改'
                        }
                    else:
                        return {
                            'status': 'success',
                            'is_tampered': False,
                            'current_content_length': current_length,
                            'reference_content_length': ref_length,
                            'length_difference': f'{length_diff:.1%}',
                            'message': '页面内容正常'
                        }
            
            else:
                return {
                    'status': 'error',
                    'is_tampered': None,
                    'message': '不支持的检查类型'
                }
                
        except Exception as e:
            return {
                'status': 'error',
                'is_tampered': None,
                'message': f'页面检查失败: {str(e)}'
            }
    
    def get_ip_address(self, url):
        """获取URL对应的IP地址"""
        try:
            domain = urlparse(url).netloc
            if not domain:
                domain = url.split('/')[0]
            
            ip_address = socket.gethostbyname(domain)
            return ip_address
        except Exception:
            return None

# 监控服务类
class MonitoringService:
    def __init__(self):
        self.monitor = WebsiteMonitor()
    
    def perform_full_check(self, asset_id, url):
        """执行完整的监控检查"""
        results = {}
        
        # 1. 连通性检查
        connectivity_result = self.monitor.check_connectivity(url)
        results['connectivity'] = connectivity_result
        
        # 2. DNS劫持检查
        dns_result = self.monitor.check_dns_hijacking(url, asset_id=asset_id)
        results['dns'] = dns_result
        
        # 3. 页面篡改检查（简化版本）
        tampering_result = self.monitor.check_page_tampering(url)
        results['tampering'] = tampering_result
        
        # 4. 获取IP地址
        ip_address = self.monitor.get_ip_address(url)
        results['ip_address'] = ip_address
        
        return results
    
    def save_monitoring_result(self, asset_id, check_type, result):
        """保存监控结果到数据库"""
        from app import app  # 导入 app 对象
        try:
            with app.app_context():
                monitoring_result = MonitoringResult(
                    asset_id=asset_id,
                    check_type=check_type,
                    status=result['status'],
                    response_time=result.get('response_time'),
                    status_code=result.get('status_code'),
                    message=result.get('message', '')
                )
                
                db.session.add(monitoring_result)
                db.session.commit()
            
            return True
        except Exception as e:
            print(f"保存监控结果失败: {str(e)}")
            return False