"""
reCAPTCHA Verification Module

Verifies Google reCAPTCHA tokens v3 to protect against bots.
"""

import logging
import urllib.request
import urllib.parse
import json
from typing import Optional

logger = logging.getLogger()

RECAPTCHA_VERIFY_URL = 'https://www.google.com/recaptcha/api/siteverify'
RECAPTCHA_TIMEOUT = 5
MIN_SCORE_V3 = 0.5


def verify_recaptcha_token(token: str, secret: str, min_score: float = MIN_SCORE_V3) -> bool:
    """
    Verify a reCAPTCHA token with Google's API.
    
    Args:
        token: reCAPTCHA response token from frontend
        secret: reCAPTCHA secret key
        min_score: Minimum acceptable score for v3 (0.0 to 1.0)
        
    Returns:
        True if verification succeeds, False otherwise
    """
    if not token or not secret:
        logger.warning("Missing reCAPTCHA token or secret")
        return False
    
    try:
        data = urllib.parse.urlencode({
            'secret': secret,
            'response': token
        }).encode('utf-8')
        
        logger.debug("Verifying reCAPTCHA token with Google API")
        req = urllib.request.Request(RECAPTCHA_VERIFY_URL, data=data, method='POST')
        
        with urllib.request.urlopen(req, timeout=RECAPTCHA_TIMEOUT) as response:
            result = json.loads(response.read().decode('utf-8'))
        
        logger.debug(f"reCAPTCHA verification result: {result}")
        
        if not result.get('success', False):
            error_codes = result.get('error-codes', [])
            logger.warning(f"reCAPTCHA verification failed: {error_codes}")
            return False
        
        score = result.get('score')
        if score is not None:
            logger.info(f"reCAPTCHA v3 score: {score}")
            if score < min_score:
                logger.warning(f"reCAPTCHA score {score} below threshold {min_score}")
                return False
        
        logger.info("reCAPTCHA verification successful")
        return True
        
    except urllib.error.HTTPError as e:
        logger.error(f"HTTP error verifying reCAPTCHA: {e.code} {e.reason}")
        return False
        
    except urllib.error.URLError as e:
        logger.error(f"Network error verifying reCAPTCHA: {str(e)}")
        return False
        
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON response from reCAPTCHA API: {str(e)}")
        return False
        
    except Exception as e:
        logger.exception("Unexpected error verifying reCAPTCHA")
        return False
