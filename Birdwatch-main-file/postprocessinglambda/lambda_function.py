import boto3
import csv
import os
import json
from decimal import Decimal
from datetime import datetime

s3_client = boto3.client('s3')
dynamodb = boto3.resource('dynamodb')

media_table = dynamodb.Table('birdnet-media')
uuid_table = dynamodb.Table('birdnet-uuid')

sns = boto3.client('sns')
TOPIC_ARN = 'arn:aws:sns:us-east-1:884169658666:bird-detection'

def lambda_handler(event, context):
    try:
        bucket = event['Records'][0]['s3']['bucket']['name']
        key = event['Records'][0]['s3']['object']['key']
        if not key.endswith('.BirdNET.results.csv'):
            return {'statusCode': 200, 'body': 'Not a BirdNET result file. Skipping.'}

        print("[KEY VALUE]: ", key)

        region = 'us-east-1'

        # Extract filename (e.g., e5bf6788-bdb8-..._testing_5.mp3)
        file_id = key.split('/')[1].lower()

        # Extract UUID from filename prefix before first "_"
        file_uuid = file_id.split('_')[0]

        # Build the full URL (assuming file is in results/ folder)
        full_url = f"https://{bucket}.s3.{region}.amazonaws.com/results/{file_id}"

        # Download the BirdNET CSV result file
        local_path = f"/tmp/{os.path.basename(key)}"
        s3_client.download_file(bucket, key, local_path)

        # Count species
        tag_species_count = {}
        with open(local_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                species = row['Common name'].strip().lower()
                if species:
                    tag_species_count[species] = tag_species_count.get(species, 0) + 1

        species_tag = list(tag_species_count.keys())
        for species_value in species_tag:
            print("[PUBLISH THIS VALUE]]",species_value)
            sns.publish(
                TopicArn=TOPIC_ARN,
                Message= f"A new {species_value} audio was uploaded! audio url: {full_url}",
                Subject="BirdNet Update",
                MessageAttributes={
                    "speciesSubscription": {
                        "DataType": "String.Array",
                        "StringValue": json.dumps(species_value)
                    }
                }
            )
        # Look up email using UUID
        uuid_response = uuid_table.get_item(Key={'uuid': file_uuid})
        user_email = uuid_response['Item']['email'].lower() if 'Item' in uuid_response else 'unknown@example.com'

        # Store metadata in birdnet-media table
        item = {
            'file_id': file_id,
            'file_type': 'audio',
            'tag_species_count': {k: Decimal(v) for k, v in tag_species_count.items()},
            'species_tag': species_tag,
            'full_url': full_url,
            'created_at': datetime.utcnow().isoformat() + "Z",
            'email': user_email
        }

        media_table.put_item(Item=item)

        return {
            'statusCode': 200,
            'body': f"Processed and inserted data for file {file_id}"
        }

    except Exception as e:
        print(f"[ERROR] {e}")
        return {
            'statusCode': 500,
            'body': f"Error processing {key}: {str(e)}"
        }