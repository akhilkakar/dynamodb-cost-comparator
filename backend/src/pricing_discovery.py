import boto3
import logging
from typing import Dict, Any, List, Optional
from decimal import Decimal
import json

logger = logging.getLogger()

class PricingDiscoveryError(Exception):
    """Raised when pricing discovery fails."""
    pass


def discover_usagetype_map(location: str) -> Dict[str, Any]:
    """
    Discover DynamoDB pricing usagetype codes for any AWS region dynamically.
    """
    logger.info(f"Starting pricing discovery for location: {location}")
    pricing = boto3.client("pricing", region_name="us-east-1")

    # Fetch all DynamoDB pricing products for the given location
    filters = [
        {"Type": "TERM_MATCH", "Field": "ServiceCode", "Value": "AmazonDynamoDB"},
        {"Type": "TERM_MATCH", "Field": "location", "Value": location},
    ]

    products = []
    paginator = pricing.get_paginator("get_products")
    for page in paginator.paginate(ServiceCode="AmazonDynamoDB", Filters=filters):
        products.extend(page["PriceList"])

    if not products:
        raise PricingDiscoveryError(f"No pricing data found for {location}")

    # Detect the region prefix dynamically, e.g., APS2, APS3, USW2, EUW1
    region_prefix = detect_region_prefix(products)
    if not region_prefix:
        raise PricingDiscoveryError(f"Could not detect region prefix for {location}")
    logger.info(f"Detected region prefix: {region_prefix}")

    # Define usage type patterns dynamically based on region prefix
    usage_patterns = {
        "provisioned": {
            "read": [f"{region_prefix}-ReadCapacityUnit-Hrs", "DDB-ReadCapacityUnit"],
            "write": [f"{region_prefix}-WriteCapacityUnit-Hrs", "DDB-WriteCapacityUnit"]
        },
        "ondemand": {
            "read": [f"{region_prefix}-ReadRequestUnits", "DDB-ReadRequestUnits"],
            "write": [f"{region_prefix}-WriteRequestUnits", "DDB-WriteRequestUnits"]
        }
    }

    # Retrieve pricing for all four usage types
    pricing_map = {"provisioned": {}, "ondemand": {}}
    for mode, ops in usage_patterns.items():
        for op_type, usage_candidates in ops.items():
            price = _get_price(pricing, "AmazonDynamoDB", usage_candidates, location)
            if price is None:
                raise PricingDiscoveryError(
                    f"Could not find {mode} {op_type} pricing for {location}"
                )
            pricing_map[mode][f"{op_type}Price"] = price
            pricing_map[mode][f"{op_type}Usagetype"] = usage_candidates[0]

    logger.info(f"✅ Successfully discovered pricing for {location}")
    return pricing_map


def detect_region_prefix(products: List[str]) -> Optional[str]:
    """Detects region prefix (e.g. APS2, APS3, USW2) from usagetype in product list."""
    for product_json in products:
        try:
            product = json.loads(product_json)
            usagetype = product.get("product", {}).get("attributes", {}).get("usagetype", "")
            if "-" in usagetype:
                prefix = usagetype.split("-")[0]
                if len(prefix) in [3, 4]:  # Typical region prefix length
                    return prefix
        except Exception:
            continue
    return None


def _get_price(pricing, service_code, usage_type_candidates, location) -> Optional[Decimal]:
    """Try multiple usagetype candidates until one returns a valid price."""
    for usage_match in usage_type_candidates:
        try:
            resp = pricing.get_products(
                ServiceCode=service_code,
                Filters=[
                    {"Type": "TERM_MATCH", "Field": "usagetype", "Value": usage_match},
                    {"Type": "TERM_MATCH", "Field": "location", "Value": location},
                ],
                MaxResults=1,
            )
            if resp.get("PriceList"):
                item = json.loads(resp["PriceList"][0])
                term = next(iter(item["terms"]["OnDemand"].values()))
                dim = next(iter(term["priceDimensions"].values()))
                price = Decimal(dim["pricePerUnit"]["USD"])
                logger.info(f"✅ Found {usage_match} in {location}: ${price}")
                return price
        except Exception as e:
            logger.debug(f"❌ Error fetching {usage_match}: {e}")
    logger.warning(f"⚠️ No match found for {usage_type_candidates} in {location}")
    return None


if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO)
    if len(sys.argv) < 2:
        print("Usage: python pricing_discovery.py <region-name>")
        sys.exit(1)
    region = sys.argv[1]
    try:
        result = discover_usagetype_map(region)
        print(json.dumps({k: {kk: str(vv) for kk, vv in v.items()} for k, v in result.items()}, indent=2))
    except PricingDiscoveryError as e:
        print(f"ERROR: {str(e)}")
        sys.exit(1)
