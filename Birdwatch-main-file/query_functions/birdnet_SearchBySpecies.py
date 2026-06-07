import boto3
from boto3.dynamodb.conditions import Attr
import json

dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('birdnet-media')

ASSUMED_EVENT_BODY = {
    "species": ["species1", "species2"],
    "email": "test@example.com"
}

def lambda_handler(event, context):
    print("=== Lambda Triggered ===")
    print("[EVENT]", json.dumps(event))

    try:
        body_dict = json.loads(event['body'])
    except Exception as e:
        print("[ERROR] Invalid JSON body:", e)
        return {
            "statusCode": 400,
            "body": "Invalid JSON in body"
        }

    print("[BODY PARSED]", json.dumps(body_dict))
    species_list = body_dict.get('species')
    email = body_dict.get('email')
    print("[EXTRACTED EMAIL]", email)
    print("[EXTRACTED SPECIES LIST]", species_list)

    if not species_list or not email:
        print("[ERROR] Missing required fields.")
        return {
            'statusCode': 400,
            'body': 'Missing species list or email in event object.'
        }

    if not isinstance(species_list, list):
        print("[ERROR] 'species' is not a list.")
        return {
            'statusCode': 400,
            'body': 'species must be a list of strings.'
        }

    # Build filter expression
    try:
        filter_expr = Attr('email').eq(email)
        for sp in species_list:
            print(f"[FILTER] Adding condition for species_tag contains: {sp}")
            filter_expr = filter_expr & Attr('species_tag').contains(sp)
    except Exception as e:
        print("[ERROR] Failed to build filter expression:", e)
        return {
            'statusCode': 500,
            'body': 'Failed to build filter expression.'
        }

    full_urls = []
    scan_kwargs = {
        'FilterExpression': filter_expr,
        'ProjectionExpression': 'full_url'
    }

    print("[SCAN_KWARGS_INITIALIZED]", scan_kwargs)

    start_key = None
    try:
        while True:
            if start_key:
                scan_kwargs['ExclusiveStartKey'] = start_key
                print("[PAGINATION] Using ExclusiveStartKey:", start_key)

            print("[SCAN] Scanning DynamoDB with filter...")
            response = table.scan(**scan_kwargs)

            items = response.get('Items', [])
            print(f"[SCAN RESULT] Retrieved {len(items)} items")

            for item in items:
                full_url = item.get('full_url')
                if full_url:
                    print("[ITEM FOUND] full_url:", full_url)
                    full_urls.append(full_url)
                else:
                    print("[ITEM WARNING] full_url key missing in item:", item)

            start_key = response.get('LastEvaluatedKey', None)
            if not start_key:
                print("[SCAN COMPLETE] No more pages.")
                break
    except Exception as e:
        print("[ERROR] Exception during DynamoDB scan:", e)
        return {
            "statusCode": 500,
            "body": "Error while scanning DynamoDB"
        }

    print("[RESULT] Total URLs found:", len(full_urls))
    return {
        'statusCode': 200,
        'body': json.dumps({
            'count': len(full_urls),
            'full_urls': full_urls
        }),
        'headers': {
            'Access-Control-Allow-Origin': '*'
        }
    }
