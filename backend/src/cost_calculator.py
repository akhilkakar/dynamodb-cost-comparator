"""
DynamoDB Cost Calculator Lambda Function

This Lambda function calculates and compares monthly costs for DynamoDB
Provisioned vs On-Demand capacity modes across AWS regions.

Environment Variables:
    RECAPTCHA_SECRET: Google reCAPTCHA secret key for validation
    PRICING_API_REGION: AWS region for Pricing API (default: us-east-1)
    LOG_LEVEL: Logging level (default: INFO)
"""

import json
import os
import logging
from typing import Dict, Any, Optional
from decimal import Decimal

from pricing_discovery import discover_usagetype_map, PricingDiscoveryError
from recaptcha import verify_recaptcha_token

# Configure logging
LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO')
logger = logging.getLogger()
logger.setLevel(LOG_LEVEL)

# Constants
HOURS_PER_MONTH = 730
SECONDS_PER_HOUR = 3600
EVENTUAL_CONSISTENCY_FACTOR = Decimal('0.5')

# In-memory cache for pricing discovery (survives Lambda warm starts)
pricing_cache: Dict[str, Dict[str, Any]] = {}


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Main Lambda handler for DynamoDB cost calculation.
    
    Args:
        event: API Gateway event containing request body
        context: Lambda context object
        
    Returns:
        API Gateway response with calculated costs or error
    """
    logger.info(f"Received event: {json.dumps(event)}")
    
    # Extract viewer country from CloudFront header
    viewer_country = event.get('headers', {}).get('cloudfront-viewer-country', 'Unknown')
    
    try:
        # Parse request body
        body = json.loads(event.get('body', '{}'))
        
        # Extract and validate parameters
        region = body.get('region')
        reads_per_sec = body.get('reads')
        writes_per_sec = body.get('writes')
        recaptcha_token = body.get('recaptchaToken')
        
        # Validate required fields
        if not all([region, reads_per_sec is not None, writes_per_sec is not None]):
            return error_response(400, "Missing required fields: region, reads, writes")
        
        # Validate numeric inputs
        try:
            reads = Decimal(str(reads_per_sec))
            writes = Decimal(str(writes_per_sec))
            
            if reads < 0 or writes < 0:
                return error_response(400, "Reads and writes must be non-negative")
                
        except (ValueError, TypeError):
            return error_response(400, "Invalid numeric values for reads or writes")
        
        # Verify reCAPTCHA token
        recaptcha_secret = os.environ.get('RECAPTCHA_SECRET')
        if recaptcha_secret:
            if not recaptcha_token:
                return error_response(400, "reCAPTCHA token required")
            
            if not verify_recaptcha_token(recaptcha_token, recaptcha_secret):
                logger.warning(f"reCAPTCHA verification failed for request from {viewer_country}")
                return error_response(403, "reCAPTCHA verification failed")
        else:
            logger.warning("RECAPTCHA_SECRET not set - skipping verification")
        
        # Get pricing information for the region
        pricing_info = get_pricing_for_region(region)
        
        # Calculate costs
        provisioned_costs = calculate_provisioned_costs(
            reads, writes, pricing_info
        )
        ondemand_costs = calculate_ondemand_costs(
            reads, writes, pricing_info
        )
        
        # Calculate percentage difference
        if provisioned_costs['totalMonthlyCostUSD'] > 0:
            diff = (ondemand_costs['totalMonthlyCostUSD'] - 
                   provisioned_costs['totalMonthlyCostUSD'])
            percentage_diff = (diff / provisioned_costs['totalMonthlyCostUSD']) * 100
        else:
            percentage_diff = Decimal('0')
        
        # Build response
        response_data = {
            'provisioned': {
                'totalMonthlyCostUSD': float(provisioned_costs['totalMonthlyCostUSD']),
                'readCost': float(provisioned_costs['readCost']),
                'writeCost': float(provisioned_costs['writeCost']),
                'usagetypes': provisioned_costs['usagetypes']
            },
            'ondemand': {
                'totalMonthlyCostUSD': float(ondemand_costs['totalMonthlyCostUSD']),
                'readCost': float(ondemand_costs['readCost']),
                'writeCost': float(ondemand_costs['writeCost']),
                'usagetypes': ondemand_costs['usagetypes']
            },
            'percentageDifference': round(float(percentage_diff), 2),
            'region': region,
            'assumptions': {
                'hoursPerMonth': HOURS_PER_MONTH,
                'eventualConsistencyFactor': float(EVENTUAL_CONSISTENCY_FACTOR),
                'storageExcluded': True
            }
        }
        
        # Log metrics for observability
        log_metrics(region, reads, writes, viewer_country, response_data)
        
        logger.info(f"Successfully calculated costs for region: {region}")
        
        return success_response(response_data)
        
    except PricingDiscoveryError as e:
        logger.error(f"Pricing discovery error: {str(e)}")
        return error_response(500, f"Failed to retrieve pricing information: {str(e)}")
        
    except Exception as e:
        logger.exception("Unexpected error processing request")
        return error_response(500, "Internal server error")


def get_pricing_for_region(region: str) -> Dict[str, Any]:
    """Get pricing information for a specific region, using cache if available."""
    if region in pricing_cache:
        logger.info(f"Using cached pricing for region: {region}")
        return pricing_cache[region]
    
    logger.info(f"Discovering pricing for region: {region}")
    pricing_info = discover_usagetype_map(region)
    pricing_cache[region] = pricing_info
    
    return pricing_info


def calculate_provisioned_costs(
    reads: Decimal,
    writes: Decimal,
    pricing_info: Dict[str, Any]
) -> Dict[str, Any]:
    """Calculate monthly costs for Provisioned capacity mode."""
    prov_pricing = pricing_info['provisioned']
    
    read_rcus = reads * EVENTUAL_CONSISTENCY_FACTOR
    write_wcus = writes
    
    read_price_per_hour = Decimal(str(prov_pricing['readPrice']))
    write_price_per_hour = Decimal(str(prov_pricing['writePrice']))
    
    read_cost = read_rcus * read_price_per_hour * HOURS_PER_MONTH
    write_cost = write_wcus * write_price_per_hour * HOURS_PER_MONTH
    total_cost = read_cost + write_cost
    
    return {
        'totalMonthlyCostUSD': total_cost,
        'readCost': read_cost,
        'writeCost': write_cost,
        'usagetypes': {
            'read': prov_pricing['readUsagetype'],
            'write': prov_pricing['writeUsagetype']
        }
    }


def calculate_ondemand_costs(
    reads: Decimal,
    writes: Decimal,
    pricing_info: Dict[str, Any]
) -> Dict[str, Any]:
    """Calculate monthly costs for On-Demand capacity mode."""
    od_pricing = pricing_info['ondemand']
    
    read_price_per_request = Decimal(str(od_pricing['readPrice']))
    write_price_per_request = Decimal(str(od_pricing['writePrice']))
    
    total_seconds_per_month = SECONDS_PER_HOUR * HOURS_PER_MONTH
    
    total_read_requests = reads * total_seconds_per_month * EVENTUAL_CONSISTENCY_FACTOR
    total_write_requests = writes * total_seconds_per_month
    
    read_cost = total_read_requests * read_price_per_request
    write_cost = total_write_requests * write_price_per_request
    total_cost = read_cost + write_cost
    
    return {
        'totalMonthlyCostUSD': total_cost,
        'readCost': read_cost,
        'writeCost': write_cost,
        'usagetypes': {
            'read': od_pricing['readUsagetype'],
            'write': od_pricing['writeUsagetype']
        }
    }


def log_metrics(
    region: str,
    reads: Decimal,
    writes: Decimal,
    country: str,
    response_data: Dict[str, Any]
) -> None:
    """Log structured metrics for CloudWatch monitoring."""
    import boto3
    
    try:
        cloudwatch = boto3.client('cloudwatch')
        
        cloudwatch.put_metric_data(
            Namespace='DDBCostCalc',
            MetricData=[
                {
                    'MetricName': 'RequestsByCountry',
                    'Value': 1,
                    'Unit': 'Count',
                    'Dimensions': [
                        {'Name': 'Country', 'Value': country}
                    ]
                },
                {
                    'MetricName': 'CalculationRequests',
                    'Value': 1,
                    'Unit': 'Count',
                    'Dimensions': [
                        {'Name': 'Region', 'Value': region},
                        {'Name': 'CapacityMode', 'Value': 'Both'}
                    ]
                }
            ]
        )
        
        logger.info(json.dumps({
            'event': 'calculation_complete',
            'region': region,
            'readsPerSec': float(reads),
            'writesPerSec': float(writes),
            'viewerCountry': country,
            'provisionedCost': response_data['provisioned']['totalMonthlyCostUSD'],
            'ondemandCost': response_data['ondemand']['totalMonthlyCostUSD'],
            'percentageDiff': response_data['percentageDifference']
        }))
        
    except Exception as e:
        logger.warning(f"Failed to emit custom metrics: {str(e)}")


def success_response(data: Dict[str, Any]) -> Dict[str, Any]:
    """Build a successful API Gateway response."""
    return {
        'statusCode': 200,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Headers': 'Content-Type',
            'Access-Control-Allow-Methods': 'POST, OPTIONS'
        },
        'body': json.dumps(data)
    }


def error_response(status_code: int, message: str) -> Dict[str, Any]:
    """Build an error API Gateway response."""
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Headers': 'Content-Type',
            'Access-Control-Allow-Methods': 'POST, OPTIONS'
        },
        'body': json.dumps({'error': message})
    }
