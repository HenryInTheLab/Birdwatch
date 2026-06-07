import boto3
import json
from boto3.dynamodb.conditions import Attr

dynamodb = boto3.resource('dynamodb')
s3 = boto3.client('s3')

# Replace with your actual table and bucket names
DYNAMO_TABLE_NAME = 'birdnet-media'
IMG_N_VIDEO_BUCKET = 'birdnet-raw-img-n-video-group45'
AUDIO_BUCKET = 'birdnet-raw-audio-group45'
THUMBNAIL_BUCKET = 'birdnet-processed-thumbnail-group45'

table = dynamodb.Table(DYNAMO_TABLE_NAME)

ASSUMED_EVENT_BODY  = {
    "urls": [
        "https://XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX",
        "https://XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX"
    ],
    "email": "example@example.com"
}

ASSUMED_DYNAMODB_SCHEMA = {
 "file_id": "peacock1.jpg",
 "created_at": "2025-06-06T13:05:00Z",
 "email": "develop.srihari@gmail.com",
 "file_type": "image",
 "full_url": "https://place-holder-url-file-id0",
 "species_tag": [
  "Myna",
  "Owl"
 ],
 "tag_species_count": {
  "Myna": "1",
  "Owl": "2"
 },
 "thumbnail_url": "https://place-holder-url"
}

def lambda_handler(event, context):
    urls = event.get('urls', [])
    email = event.get('email')

    if not urls or not email:
        return {
            'statusCode': 400,
            'body': json.dumps("Missing 'urls' or 'email'")
        }

    deleted_files = []
    for url in urls:
        # Scan for item matching full_url and email
        response = table.scan(
            FilterExpression=Attr('full_url').eq(url) & Attr('email').eq(email)
        )
        items = response.get('Items', [])
        if not items:
            continue  # Skip if no match or email mismatch

        item = items[0]  # full_url is assumed unique
        file_id = item['file_id']
        file_type = item['file_type']
        full_url = item['full_url']

        # Delete main file from appropriate bucket
        bucket = IMG_N_VIDEO_BUCKET if file_type in ['image', 'video'] else AUDIO_BUCKET
        key = full_url.split(f"{bucket}/")[-1]
        s3.delete_object(Bucket=bucket, Key=key)

        # Delete thumbnail if it's an image
        if file_type == 'image' and 'thumbnail_url' in item:
            thumb_key = item['thumbnail_url'].split(f"{THUMBNAIL_BUCKET}/")[-1] if item['thumbnail_url'] else None
            if thumb_key:  # only delete if key is non-empty
                    s3.delete_object(Bucket=THUMBNAIL_BUCKET, Key=thumb_key)

        # Delete entry from DynamoDB
        table.delete_item(Key={'file_id': file_id})
        deleted_files.append(full_url)

    return {
        'statusCode': 200,
        'body': json.dumps({
            'message': 'Deletion complete.',
            'deleted': deleted_files
        })
    }
