import boto3
from boto3.dynamodb.conditions import Attr

dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('birdnet-media')

ASSUMED_EVENT_BODY = {
    "thumbnail_urls": [
        "XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX",
        "XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX"
    ],
    "email": "XXXXXXXXXXXXX"
}

def lambda_handler(event, context):
    thumbnail_urls = event.get('thumbnail_urls')
    email = event.get('email')

    if not thumbnail_urls or not email:
        return {
            'statusCode': 400,
            'body': 'Missing thumbnail_urls or email in event object.'
        }

    if not isinstance(thumbnail_urls, list):
        return {
            'statusCode': 400,
            'body': 'thumbnail_urls must be a list of strings.'
        }

    all_full_urls = []
    scan_kwargs = {
        'FilterExpression': Attr('email').eq(email) & Attr('file_type').eq('image')
    }

    start_key = None

    while True:
        if start_key:
            scan_kwargs['ExclusiveStartKey'] = start_key

        response = table.scan(**scan_kwargs)
        items = response.get('Items', [])

        # Filter only entries with thumbnail_url in the given list
        for item in items:
            if item.get('thumbnail_url') in thumbnail_urls:
                full_url = item.get('full_url')
                if full_url:
                    all_full_urls.append(full_url)

        start_key = response.get('LastEvaluatedKey', None)
        if not start_key:
            break

    return {
        'statusCode': 200,
        'count': len(all_full_urls),
        'full_urls': all_full_urls
    }