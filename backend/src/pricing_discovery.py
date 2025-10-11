"""
AWS Pricing Discovery Module

Discovers DynamoDB pricing information using the AWS Price List Query API.
Handles regional variations in usagetype naming and provides caching.
"""

import boto3
import logging
from typing import Dict, Any, List, Optional
from decimal import Decimal

logger = logging.getLogger()


class PricingDiscoveryError(Exception):
    """Raised when pricing discovery fails."""
    pass


def discover_usagetype_map(location: str) -> Dict[str, Any]:
    """
    Discover DynamoDB pricing usagetype codes for a specific location.
    
    Args:
        location: AWS region display name (e.g., "Asia Pacific (Sydney)")
        
    Returns:
        Dictionary containing provisioned and ondemand pricing info
        
    Raises:
        PricingDiscoveryError: If pricing information cannot be found
    """
    logger.info(f"Starting pricing discovery for location: {location}")
    
    try:
        pricing = boto3.client('pricing', region_name='us-east-1')
        
        filters = [
            {
                'Type': 'TERM_MATCH',
                'Field': 'ServiceCode',
                'Value': 'AmazonDynamoDB'
            },
            {
                'Type': 'TERM_MATCH',
                'Field': 'location',
                'Value': location
            }
        ]
        
        products = []
        paginator = pricing.get_paginator('get_products')
        
        for page in paginator.paginate(ServiceCode='AmazonDynamoDB', Filters=filters):
            products.extend(page['PriceList'])
        
        logger.info(f"Found {len(products)} pricing products for {location}")
        
        if not products:
            logger.warning(f"No exact match for {location}, attempting partial match")
            products = get_products_partial_match(pricing, location)
        
        if not products:
            raise PricingDiscoveryError(f"No pricing data found for location: {location}")
        
        pricing_map = parse_pricing_products(products, location)
        validate_pricing_map(pricing_map, location)
        
        logger.info(f"Successfully discovered pricing for {location}")
        return pricing_map
        
    except Exception as e:
        logger.error(f"Pricing discovery failed: {str(e)}")
        raise PricingDiscoveryError(f"Failed to discover pricing: {str(e)}")


def get_products_partial_match(pricing: Any, location: str) -> List[Dict]:
    """Attempt to find products with partial location match."""
    products = []
    paginator = pricing.get_paginator('get_products')
    
    filters = [
        {
            'Type': 'TERM_MATCH',
            'Field': 'ServiceCode',
            'Value': 'AmazonDynamoDB'
        }
    ]
    
    location_lower = location.lower()
    
    for page in paginator.paginate(ServiceCode='AmazonDynamoDB', Filters=filters):
        for product_json in page['PriceList']:
            import json
            product = json.loads(product_json)
            
            product_location = product.get('product', {}).get('attributes', {}).get('location', '')
            if location_lower in product_location.lower():
                products.append(product_json)
                
                if len(products) > 100:
                    break
    
    return products


def parse_pricing_products(products: List[str], location: str) -> Dict[str, Any]:
    """Parse pricing products and extract usagetype codes and prices."""
    import json
    
    pricing_map = {
        'provisioned': {},
        'ondemand': {}
    }
    
    for product_json in products:
        product = json.loads(product_json)
        
        attributes = product.get('product', {}).get('attributes', {})
        terms = product.get('terms', {})
        
        usagetype = attributes.get('usagetype', '')
        group = attributes.get('group', '')
        product_location = attributes.get('location', '')
        
        if product_location != location:
            continue
        
        if 'Storage' in group or 'Data' in group:
            continue
        
        capacity_mode = identify_capacity_mode(usagetype, attributes)
        operation_type = identify_operation_type(usagetype, attributes)
        
        if not capacity_mode or not operation_type:
            continue
        
        price = extract_price_from_terms(terms)
        if price is None:
            continue
        
        key = f"{operation_type}Usagetype"
        price_key = f"{operation_type}Price"
        
        mode_key = 'provisioned' if capacity_mode == 'provisioned' else 'ondemand'
        
        if key not in pricing_map[mode_key]:
            pricing_map[mode_key][key] = usagetype
            pricing_map[mode_key][price_key] = price
            logger.debug(f"Found {mode_key} {operation_type}: {usagetype} = ${price}")
    
    return pricing_map


def identify_capacity_mode(usagetype: str, attributes: Dict[str, Any]) -> Optional[str]:
    """Identify whether a usagetype is Provisioned or On-Demand."""
    group = attributes.get('group', '').lower()
    usagetype_lower = usagetype.lower()
    
    if 'capacityunit' in usagetype_lower or 'provisioned' in group:
        return 'provisioned'
    
    if 'requestunits' in usagetype_lower or 'payperrequest' in usagetype_lower or 'ondemand' in group:
        return 'ondemand'
    
    return None


def identify_operation_type(usagetype: str, attributes: Dict[str, Any]) -> Optional[str]:
    """Identify whether a usagetype is for reads or writes."""
    usagetype_lower = usagetype.lower()
    
    if 'read' in usagetype_lower:
        return 'read'
    elif 'write' in usagetype_lower:
        return 'write'
    
    return None


def extract_price_from_terms(terms: Dict[str, Any]) -> Optional[Decimal]:
    """Extract the price per unit from pricing terms."""
    try:
        on_demand = terms.get('OnDemand', {})
        
        if not on_demand:
            return None
        
        offer_term = next(iter(on_demand.values()), {})
        price_dimensions = offer_term.get('priceDimensions', {})
        price_dim = next(iter(price_dimensions.values()), {})
        price_per_unit = price_dim.get('pricePerUnit', {})
        usd_price = price_per_unit.get('USD', '0')
        
        return Decimal(usd_price)
        
    except (StopIteration, KeyError, ValueError) as e:
        logger.debug(f"Could not extract price: {str(e)}")
        return None


def validate_pricing_map(pricing_map: Dict[str, Any], location: str) -> None:
    """Validate that all required pricing types were discovered."""
    required_fields = {
        'provisioned': ['readUsagetype', 'readPrice', 'writeUsagetype', 'writePrice'],
        'ondemand': ['readUsagetype', 'readPrice', 'writeUsagetype', 'writePrice']
    }
    
    missing = []
    
    for mode, fields in required_fields.items():
        for field in fields:
            if field not in pricing_map[mode]:
                missing.append(f"{mode}.{field}")
    
    if missing:
        raise PricingDiscoveryError(
            f"Incomplete pricing data for {location}. Missing: {', '.join(missing)}"
        )


if __name__ == '__main__':
    import sys
    import json
    
    logging.basicConfig(level=logging.INFO)
    
    if len(sys.argv) < 2:
        print("Usage: python pricing_discovery.py <region-name>")
        print("Example: python pricing_discovery.py 'Asia Pacific (Sydney)'")
        sys.exit(1)
    
    region = sys.argv[1]
    
    try:
        result = discover_usagetype_map(region)
        print(json.dumps({
            k: {
                kk: str(vv) if isinstance(vv, Decimal) else vv
                for kk, vv in v.items()
            }
            for k, v in result.items()
        }, indent=2))
    except PricingDiscoveryError as e:
        print(f"ERROR: {str(e)}")
        sys.exit(1)
