"""
机器学习模块测试 - 测试 health_predictor 慢病风险预测接口
"""
import pytest


class TestPredictRisk:
    def test_predict_with_normal_values(self):
        from ml_models.health_predictor import predict_risk
        result = predict_risk({
            'age': 65, 'bmi': 24.0,
            'systolic_bp': 130, 'blood_sugar': 6.0, 'heart_rate': 75,
        })
        assert isinstance(result, dict)
        # 至少包含风险分数
        assert 'high_bp_risk' in result or 'risk_score' in result or 'prediction' in result

    def test_predict_with_critical_values(self):
        from ml_models.health_predictor import predict_risk
        result = predict_risk({
            'age': 80, 'bmi': 32.0,
            'systolic_bp': 180, 'blood_sugar': 14.0, 'heart_rate': 110,
        })
        assert isinstance(result, dict)

    def test_clustering_returns_list(self):
        from ml_models.health_predictor import get_clustering_data
        data = get_clustering_data()
        # 通常返回 list 或 dict
        assert data is not None
        assert isinstance(data, (list, dict))
