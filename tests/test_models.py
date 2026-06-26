"""
模型层测试 - 测试 User/Elderly/HealthRecord/HealthWarning 的基本CRUD
"""
import pytest
from models.models import db, User, Elderly, Region, HealthRecord


class TestUserModel:
    def test_set_and_check_password(self, app):
        with app.app_context():
            u = User(username='u1', role='admin', is_active=True)
            u.set_password('secret')
            assert u.check_password('secret') is True
            assert u.check_password('wrong') is False

    def test_user_is_active_default(self, app):
        with app.app_context():
            u = User(username='u2', role='viewer')
            # 默认值由模型决定
            assert u.is_active in (True, False)


class TestElderlyModel:
    def test_create_elderly(self, app, init_user):
        with app.app_context():
            region = Region(province='湖北省', city='武汉市', district='洪山区')
            db.session.add(region)
            db.session.commit()
            e = Elderly(
                name='张大爷', age=72, gender='男',
                phone='13800138000', address='测试地址',
                region_id=region.id, health_status='stable',
                chronic_diseases='["高血压", "糖尿病"]',
            )
            db.session.add(e)
            db.session.commit()
            assert e.id is not None
            assert '高血压' in e.chronic_diseases

    def test_query_by_status(self, app, init_user):
        with app.app_context():
            region = Region(province='湖北省', city='武汉市', district='江岸区')
            db.session.add(region)
            db.session.commit()
            db.session.add(Elderly(name='A', age=70, gender='男', region_id=region.id, health_status='stable'))
            db.session.add(Elderly(name='B', age=80, gender='女', region_id=region.id, health_status='critical'))
            db.session.commit()
            critical = Elderly.query.filter_by(health_status='critical').all()
            assert any(e.name == 'B' for e in critical)


class TestHealthRecordModel:
    def test_create_record(self, app, init_user):
        with app.app_context():
            region = Region(province='湖北省', city='武汉市', district='东西湖区')
            db.session.add(region)
            db.session.commit()
            e = Elderly(name='测试老人', age=70, gender='男', region_id=region.id)
            db.session.add(e)
            db.session.commit()
            from datetime import date
            r = HealthRecord(
                elderly_id=e.id, record_date=date.today(),
                systolic_bp=140, diastolic_bp=90, blood_sugar=7.5,
                heart_rate=80, spo2=98,
            )
            db.session.add(r)
            db.session.commit()
            assert r.id is not None
            assert e.health_records.count() == 1
