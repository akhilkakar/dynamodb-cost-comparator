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

    logger.info(f"Found {len(products)} products for {location}")

    # Build a map of usage types to prices by parsing all products
    usage_type_prices = {}
    zero_price_usage_types = set()

    for product_json in products:
        try:
            product = json.loads(product_json)
            attributes = product.get("product", {}).get("attributes", {})
            usagetype = attributes.get("usagetype", "")
            group = attributes.get("group", "")
            group_description = attributes.get("groupDescription", "")

            if not usagetype:
                continue

            # Extract price - try OnDemand first, then Reserved if OnDemand not available
            terms = product.get("terms", {})
            on_demand_terms = terms.get("OnDemand", {})

            if on_demand_terms:
                term = next(iter(on_demand_terms.values()))
                dimensions = term.get("priceDimensions", {})
                if not dimensions:
                    continue

                dimension = next(iter(dimensions.values()))
                price_str = dimension.get("pricePerUnit", {}).get("USD", "0")
                price = Decimal(price_str)
            else:
                # If no OnDemand pricing, skip (don't use Reserved pricing)
                continue

            # Log more details for capacity unit pricing
            if "CapacityUnit-Hrs" in usagetype:
                logger.info(f"Capacity pricing: {usagetype}, group={group}, groupDesc={group_description}, price=${price}")

            # Track zero prices separately for debugging
            if price == 0:
                zero_price_usage_types.add(usagetype)
                logger.debug(f"Skipping zero price for {usagetype}")
            elif price > 0:
                if usagetype not in usage_type_prices or price < usage_type_prices[usagetype]:
                    usage_type_prices[usagetype] = price
                    logger.debug(f"Found {usagetype}: ${price}")

        except Exception as e:
            logger.debug(f"Error parsing product: {e}")
            continue

    if zero_price_usage_types:
        logger.info(f"Usage types with zero prices: {sorted(zero_price_usage_types)}")

    logger.info(f"Extracted {len(usage_type_prices)} usage types with non-zero prices")
    logger.info(f"Available usage types: {sorted(usage_type_prices.keys())}")

    # Detect the region prefix dynamically
    region_prefix = detect_region_prefix(products)
    if not region_prefix:
        raise PricingDiscoveryError(f"Could not detect region prefix for {location}")
    logger.info(f"Detected region prefix: {region_prefix}")

    # Define usage type patterns dynamically based on region prefix
    # Process writes before reads so we can use write price as fallback for read estimation
    usage_patterns = {
        "provisioned": {
            "write": [
                f"{region_prefix}-WriteCapacityUnit-Hrs",
                f"{region_prefix}-ProvisionedWriteCapacityUnit-Hrs",
                "WriteCapacityUnit-Hrs",  # Non-prefixed version
                "DDB-WriteCapacityUnit"
            ],
            "read": [
                f"{region_prefix}-ReadCapacityUnit-Hrs",
                f"{region_prefix}-ProvisionedReadCapacityUnit-Hrs",
                "ReadCapacityUnit-Hrs",  # Non-prefixed version
                "DDB-ReadCapacityUnit"
            ]
        },
        "ondemand": {
            "write": [
                f"{region_prefix}-WriteRequestUnits",
                f"{region_prefix}-PayPerRequestWriteRequestUnits",
                "WriteRequestUnits",  # Non-prefixed version (common!)
                "DDB-WriteRequestUnits"
            ],
            "read": [
                f"{region_prefix}-ReadRequestUnits",
                f"{region_prefix}-PayPerRequestReadRequestUnits",
                "ReadRequestUnits",  # Non-prefixed version (common!)
                "DDB-ReadRequestUnits"
            ]
        }
    }

    # Match pricing from our extracted map
    pricing_map = {"provisioned": {}, "ondemand": {}}
    for mode, ops in usage_patterns.items():
        for op_type, usage_candidates in ops.items():
            matched_price = None
            matched_usagetype = None

            for usage_match in usage_candidates:
                if usage_match in usage_type_prices:
                    matched_price = usage_type_prices[usage_match]
                    matched_usagetype = usage_match
                    logger.info(f"✅ Matched {mode} {op_type}: {usage_match} = ${matched_price}")
                    break
                elif usage_match in zero_price_usage_types:
                    logger.warning(f"Found {usage_match} but it has zero price - trying next candidate")

            if matched_price is None:
                # Handle zero-price scenarios and missing prices with fallbacks
                if mode == "provisioned":
                    # Check if any of the candidates are in zero_price_usage_types or simply not found
                    has_zero_price = any(ut in zero_price_usage_types for ut in usage_candidates)
                    not_in_available = all(ut not in usage_type_prices for ut in usage_candidates)

                    if op_type == "read" and (has_zero_price or not_in_available):
                        logger.warning(f"Provisioned read capacity unavailable/zero for {location}, using fallback")
                        logger.info(f"Candidates checked: {usage_candidates}")
                        matched_price = _get_fallback_provisioned_read_price(pricing)
                        matched_usagetype = usage_candidates[0]
                    elif op_type == "write" and (has_zero_price or not_in_available):
                        logger.warning(f"Provisioned write capacity unavailable/zero for {location}, using fallback")
                        logger.info(f"Candidates checked: {usage_candidates}")
                        matched_price = _get_fallback_provisioned_write_price(pricing)
                        matched_usagetype = usage_candidates[0]

                if matched_price is None:
                    logger.error(f"Available usage types for debugging: {sorted(usage_type_prices.keys())}")
                    logger.error(f"Zero price usage types: {sorted(zero_price_usage_types)}")
                    raise PricingDiscoveryError(
                        f"Could not find {mode} {op_type} pricing for {location}. "
                        f"Tried: {usage_candidates}. "
                        f"Available types with prices: {sorted([u for u in usage_type_prices.keys() if op_type.lower() in u.lower()])}"
                    )

            pricing_map[mode][f"{op_type}Price"] = matched_price
            pricing_map[mode][f"{op_type}Usagetype"] = matched_usagetype

    logger.info(f"✅ Successfully discovered pricing for {location}")
    logger.info(f"Pricing map: {pricing_map}")
    return pricing_map


def _get_fallback_provisioned_read_price(pricing) -> Optional[Decimal]:
    """
    Fallback method to get provisioned read pricing when regional pricing returns zero.
    Returns a standard price based on AWS published rates.
    """
    # AWS DynamoDB standard provisioned read capacity pricing (as of 2024)
    # US East (N. Virginia) baseline: $0.00013 per RCU-hour
    logger.warning("Using standard AWS provisioned read capacity price: $0.00013 per RCU-hour")
    return Decimal('0.00013')


def _get_fallback_provisioned_write_price(pricing) -> Optional[Decimal]:
    """
    Fallback method to get provisioned write pricing when regional pricing returns zero.
    Returns a standard price based on AWS published rates.
    """
    # AWS DynamoDB standard provisioned write capacity pricing (as of 2024)
    # US East (N. Virginia) baseline: $0.00065 per WCU-hour
    logger.warning("Using standard AWS provisioned write capacity price: $0.00065 per WCU-hour")
    return Decimal('0.00065')


def detect_region_prefix(products: List[str]) -> Optional[str]:
    """Detects region prefix (e.g. APS2, APS3, USW2) from usagetype in product list."""
    # Collect all potential prefixes
    prefixes = []

    for product_json in products:
        try:
            product = json.loads(product_json)
            usagetype = product.get("product", {}).get("attributes", {}).get("usagetype", "")
            if "-" in usagetype:
                prefix = usagetype.split("-")[0]
                if len(prefix) in [3, 4]:  # Typical region prefix length
                    prefixes.append(prefix)
        except Exception:
            continue

    if not prefixes:
        return None

    # Return most common prefix
    from collections import Counter
    most_common = Counter(prefixes).most_common(1)
    if most_common:
        detected_prefix = most_common[0][0]
        logger.info(f"Detected prefix '{detected_prefix}' from {len(prefixes)} usage types")
        return detected_prefix

    return None


if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO)
    if len(sys.argv) < 2:
        print("Usage: python pricing_discovery.py <location-name>")
        print('Example: python pricing_discovery.py "US West (N. California)"')
        sys.exit(1)
    location = sys.argv[1]
    try:
        result = discover_usagetype_map(location)
        print(json.dumps({k: {kk: str(vv) for kk, vv in v.items()} for k, v in result.items()}, indent=2))
    except PricingDiscoveryError as e:
        print(f"ERROR: {str(e)}")
        sys.exit(1)
