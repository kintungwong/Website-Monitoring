from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class Asset(db.Model):
    __tablename__ = 'assets'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    url = db.Column(db.String(200), nullable=False)
    ip_address = db.Column(db.String(50))
    system_type = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关联的监测数据
    monitoring_results = db.relationship('MonitoringResult', backref='asset', lazy=True)
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'url': self.url,
            'ip_address': self.ip_address,
            'system_type': self.system_type,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }

class MonitoringResult(db.Model):
    __tablename__ = 'monitoring_results'
    
    id = db.Column(db.Integer, primary_key=True)
    asset_id = db.Column(db.Integer, db.ForeignKey('assets.id'), nullable=False)
    check_type = db.Column(db.String(50), nullable=False)  # connectivity, dns, tampering, etc.
    status = db.Column(db.String(20), nullable=False)  # success, warning, error
    response_time = db.Column(db.Float)
    status_code = db.Column(db.Integer)
    message = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'asset_id': self.asset_id,
            'check_type': self.check_type,
            'status': self.status,
            'response_time': self.response_time,
            'status_code': self.status_code,
            'message': self.message,
            'created_at': self.created_at.isoformat()
        }

class DNSRecord(db.Model):
    __tablename__ = 'dns_records'
    
    id = db.Column(db.Integer, primary_key=True)
    asset_id = db.Column(db.Integer, db.ForeignKey('assets.id'), nullable=False)
    domain = db.Column(db.String(200), nullable=False)
    initial_ip = db.Column(db.String(50), nullable=False)
    current_ip = db.Column(db.String(50))
    dns_server = db.Column(db.String(50), default='8.8.8.8')
    is_hijacked = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'asset_id': self.asset_id,
            'domain': self.domain,
            'initial_ip': self.initial_ip,
            'current_ip': self.current_ip,
            'dns_server': self.dns_server,
            'is_hijacked': self.is_hijacked,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }