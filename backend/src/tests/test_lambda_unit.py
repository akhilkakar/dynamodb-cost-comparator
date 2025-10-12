"""
Unit tests for Lambda function.
"""

import json
import pytest
from decimal import Decimal
from unittest.mock import patch, MagicMock
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from cost_calculator import (
    lambda_handler,
    calculate_provisioned_costs,
    calculate_ondemand_costs,
    success_response,
    error_response
)


@pytest.fixture
def mock_pricing_info():
    """Mock pricing information for tests."""
    return {
        'provisioned': {
            'readUsagetype': 'APS2-ReadCapacityUnit-Hrs',
            'readPrice': Decimal('0.00013'),
            'writeUsagetype': 'APS2-WriteCapacityUnit-Hrs',
            'writePrice': Decimal('0.00065')
        },
        'ondemand': {
            'readUsagetype': 'APS2-IA-ReadRequestUnits',
            'readPrice': Decimal('0.00000025'),
            'writeUsagetype': 'APS2-IA-WriteRequestUnits',
            'writePrice': Decimal('0.00000125')
        }
    }


@pytest.fixture
def sample_event():
    """Sample API Gateway event."""
    return {
        'body': json.dumps({
            'region': 'Asia Pacific (Sydney)',
            'reads': 100,
            'writes': 50,
            'recaptchaToken': 'test-token'
        }),
        'headers': {
            'cloudfront-viewer-country': 'AU'
        }
    }


@pytest.fixture
def lambda_context():
    """Mock Lambda context."""
    context = MagicMock()
    context.function_name = 'test-function'
    context.memory_limit_in_mb = 128
    return context


class TestCalculateProvisionedCosts:
    """Test provisioned cost calculations."""
    
    def test_basic_calculation(self, mock_pricing_info):
        """Test basic provisioned cost calculation."""
        reads = Decimal('100')
        writes = Decimal('50')
        
        result = calculate_provisioned_costs(reads, writes, mock_pricing_info)
        
        assert 'totalMonthlyCostUSD' in result
        assert 'readCost' in result
        assert 'writeCost' in result
        assert 'usagetypes' in result
        
        expected_read_cost = Decimal('100') * Decimal('0.5') * Decimal('0.00013') * 730
        assert result['readCost'] == expected_read_cost
        
        expected_write_cost = Decimal('50') * Decimal('0.00065') * 730
        assert result['writeCost'] == expected_write_cost
        
        assert result['totalMonthlyCostUSD'] == expected_read_cost + expected_write_cost
    
    def test_zero_reads(self, mock_pricing_info):
        """Test with zero reads."""
        result = calculate_provisioned_costs(Decimal('0'), Decimal('50'), mock_pricing_info)
        
        assert result['readCost'] == Decimal('0')
        assert result['writeCost'] > Decimal('0')
    
    def test_zero_writes(self, mock_pricing_info):
        """Test with zero writes."""
        result = calculate_provisioned_costs(Decimal('100'), Decimal('0'), mock_pricing_info)
        
        assert result['readCost'] > Decimal('0')
        assert result['writeCost'] == Decimal('0')


class TestCalculateOndemandCosts:
    """Test on-demand cost calculations."""
    
    def test_basic_calculation(self, mock_pricing_info):
        """Test basic on-demand cost calculation."""
        reads = Decimal('100')
        writes = Decimal('50')
        
        result = calculate_ondemand_costs(reads, writes, mock_pricing_info)
        
        assert 'totalMonthlyCostUSD' in result
        assert 'readCost' in result
        assert 'writeCost' in result
        
        total_seconds = 730 * 3600
        expected_read_cost = Decimal('100') * total_seconds * Decimal('0.5') * Decimal('0.00000025')
        assert result['readCost'] == expected_read_cost
        
        expected_write_cost = Decimal('50') * total_seconds * Decimal('0.00000125')
        assert result['writeCost'] == expected_write_cost


class TestLambdaHandler:
    """Test main Lambda handler."""
    
    @patch('lambda_function.verify_recaptcha_token')
    @patch('lambda_function.get_pricing_for_region')
    @patch('lambda_function.log_metrics')
    def test_successful_calculation(
        self,
        mock_log_metrics,
        mock_get_pricing,
        mock_verify,
        sample_event,
        lambda_context,
        mock_pricing_info
    ):
        """Test successful cost calculation."""
        mock_verify.return_value = True
        mock_get_pricing.return_value = mock_pricing_info
        
        response = lambda_handler(sample_event, lambda_context)
        
        assert response['statusCode'] == 200
        
        body = json.loads(response['body'])
        assert 'provisioned' in body
        assert 'ondemand' in body
        assert 'percentageDifference' in body
        assert body['region'] == 'Asia Pacific (Sydney)'
        
        mock_get_pricing.assert_called_once_with('Asia Pacific (Sydney)')
        mock_log_metrics.assert_called_once()
    
    @patch('lambda_function.verify_recaptcha_token')
    def test_invalid_recaptcha(self, mock_verify, sample_event, lambda_context):
        """Test reCAPTCHA validation failure."""
        mock_verify.return_value = False
        os.environ['RECAPTCHA_SECRET'] = 'test-secret'
        
        response = lambda_handler(sample_event, lambda_context)
        
        assert response['statusCode'] == 403
        body = json.loads(response['body'])
        assert 'error' in body
    
    def test_missing_required_fields(self, lambda_context):
        """Test missing required fields."""
        event = {
            'body': json.dumps({'region': 'Asia Pacific (Sydney)'}),
            'headers': {}
        }
        
        response = lambda_handler(event, lambda_context)
        
        assert response['statusCode'] == 400
        body = json.loads(response['body'])
        assert 'error' in body
    
    def test_invalid_numeric_values(self, lambda_context):
        """Test invalid numeric values."""
        event = {
            'body': json.dumps({
                'region': 'Asia Pacific (Sydney)',
                'reads': 'invalid',
                'writes': 50
            }),
            'headers': {}
        }
        
        response = lambda_handler(event, lambda_context)
        
        assert response['statusCode'] == 400
    
    def test_negative_values(self, lambda_context):
        """Test negative values."""
        event = {
            'body': json.dumps({
                'region': 'Asia Pacific (Sydney)',
                'reads': -100,
                'writes': 50
            }),
            'headers': {}
        }
        
        response = lambda_handler(event, lambda_context)
        
        assert response['statusCode'] == 400


class TestResponseHelpers:
    """Test response helper functions."""
    
    def test_success_response(self):
        """Test success response format."""
        data = {'test': 'value'}
        response = success_response(data)
        
        assert response['statusCode'] == 200
        assert 'Access-Control-Allow-Origin' in response['headers']
        assert json.loads(response['body']) == data
    
    def test_error_response(self):
        """Test error response format."""
        response = error_response(400, 'Test error')
        
        assert response['statusCode'] == 400
        body = json.loads(response['body'])
        assert body['error'] == 'Test error'