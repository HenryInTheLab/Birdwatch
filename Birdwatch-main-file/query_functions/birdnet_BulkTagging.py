import boto3
import json
from boto3.dynamodb.conditions import Attr

sns = boto3.client('sns', region_name='us-east-1')
s3_client = boto3.client('s3', region_name='us-east-1')
dynamodb = boto3.resource('dynamodb', region_name='us-east-1')
table = dynamodb.Table('birdnet-media')

def lambda_handler(event, context):
    try:
        user_email = event['email'].strip().lower()
        urls = event['user_query'].get('url', [])
        operation = str(event['user_query'].get('operation'))
        tags = event['user_query'].get('tags', [])

        if isinstance(urls, str):
            urls = [urls]
        if not isinstance(urls, list) or not urls:
            return {'statusCode': 400, 'body': json.dumps("Invalid or empty URL list")}

        tag_species_count = get_extracted_tags(tags)
        if tag_species_count is None:
            return {'statusCode': 400, 'body': json.dumps("Invalid tag format")}

        if operation in ['1', '0']:
            return modify_tags(urls, user_email, tag_species_count, operation)
        else:
            return {'statusCode': 400, 'body': json.dumps("Invalid operation value")}

    except Exception as e:
        return {
            'statusCode': 500,
            'body': json.dumps(f"Unexpected error: {str(e)}")
        }

def get_extracted_tags(tags):
    extracted_tags = {}
    try:
        if isinstance(tags, list):
            for tag in tags:
                key, value = tag.split(',')
                extracted_tags[key.strip().lower()] = int(value.strip())
        elif isinstance(tags, str):
            key, value = tags.split(',')
            extracted_tags[key.strip().lower()] = int(value.strip())
        return extracted_tags
    except:
        return None

def modify_tags(urls, user_email, new_tag_species_count, operation):
    updated_items = []

    for url in urls:
        url = url.strip()
        response = table.scan(FilterExpression=Attr('full_url').eq(url))
        items = response.get('Items', [])

        for item in items:
            item_email = item.get('email', '').strip().lower()
            if item_email != user_email:
                continue

            file_id = item.get('file_id')
            current_tags_raw = item.get('tag_species_count', {})
            parsed_tags = {}

            # Handle inconsistent formats in tag_species_count
            if isinstance(current_tags_raw, str):
                try:
                    current_tags_raw = json.loads(current_tags_raw)
                except:
                    current_tags_raw = {}

            if isinstance(current_tags_raw, dict):
                for k, v in current_tags_raw.items():
                    try:
                        if isinstance(v, dict) and 'N' in v:
                            parsed_tags[k.lower()] = int(v['N'])
                        else:
                            parsed_tags[k.lower()] = int(v)
                    except:
                        continue

            # Merge or remove tags
            if operation == '1':  # Add
                for k, v in new_tag_species_count.items():
                    k = k.lower()
                    parsed_tags[k] = parsed_tags.get(k, 0) + v

            elif operation == '0':  # Remove
                for k, v in new_tag_species_count.items():
                    k = k.lower()
                    if k in parsed_tags:
                        parsed_tags[k] = max(parsed_tags[k] - v, 0)
                parsed_tags = {k: v for k, v in parsed_tags.items() if v > 0}

            # Update DynamoDB with stringified values
            stringified_tags = {k: str(v) for k, v in parsed_tags.items()}
            table.update_item(
                Key={'file_id': file_id},
                UpdateExpression="SET tag_species_count = :t, species_tag = :s",
                ExpressionAttributeValues={
                    ':t': stringified_tags,
                    ':s': list(stringified_tags.keys())
                },
                ReturnValues="UPDATED_NEW"
            )

            print(f"[UPDATE] file_id={file_id}, tags={stringified_tags}")
            updated_items.append(file_id)

    return {
        'statusCode': 200,
        'body': json.dumps(f"Updated tags for: {updated_items}")
    }