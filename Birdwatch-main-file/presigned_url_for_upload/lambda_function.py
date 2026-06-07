import boto3
from botocore.exceptions import ClientError
from botocore.config import Config
import re
import json

IMG_N_VID_BUCKET = "birdnet-raw-img-n-video-group45"
AUDIO_BUCKET = "birdnet-raw-audio-group45"

ASSUMED_EVENT_BODY = {
    "key": "path/to/your/file.jpg", # we only use ./file_name.jpg
    "type": "type"
}

# def generate_presigned_url(s3_client, client_method, method_parameters, expires_in):
#     """
#     Generate a presigned Amazon S3 URL that can be used to perform an action.
#     """
#     try:
#         print(f"Client method: {client_method}")
#         print(f"Method parameters: {method_parameters}")
#         print(f"Expires in: {expires_in}")
#         url = s3_client.generate_presigned_url(
#             ClientMethod=client_method,
#             Params=method_parameters,
#             ExpiresIn=expires_in
#         )
#     except ClientError as e:
#         print(f"Couldn't get a presigned URL for client method '{client_method}'. Error: {e}")
#         raise
#     return url

def lambda_handler(event, context):
    print("[EVENT]", event)

    headers = {
        'Content-Type': 'application/json',
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Headers': 'Content-Type,X-Amz-Date,Authorization,X-Api-Key,X-Amz-Security-Token',
        'Access-Control-Allow-Methods': 'POST,OPTIONS'
    }

    try:
        body_dict = json.loads(event['body'])
    except Exception as e:
        print("[ERROR] Invalid JSON body:", e)
        return {
            "statusCode": 400,
            "body": "Invalid JSON in body"
        }

    key = body_dict.get('key')
    expires_in = body_dict.get("expires_in", 1000)

    if not key:
        return {
            "statusCode": 400,
            "body": "Missing 'key' in request body"
        }

    image_check_pattern = r'(?i)\.(bmp|dib|jpe?g|jp2|png|pbm|pgm|ppm|sr|ras|tiff?|webp)$'
    video_check_pattern = r'(?i)\.(mp4|avi|mov|mkv|flv|wmv|webm|mpe?g|3gp|ogv|asf)$'
    audio_check_pattern = r'(?i)\.(mp3|wav|ogg|flac|amr|m4a|webm)$'

    if re.search(image_check_pattern, key) or re.search(video_check_pattern, key):
        bucket = IMG_N_VID_BUCKET
    elif re.search(audio_check_pattern, key):
        bucket = AUDIO_BUCKET
    else:
        return {
            "statusCode": 400,
            "body": "Unsupported file type"
        }

    config = Config(
        signature_version='v4',
        region_name='us-east-1'
    )

    s3_client = boto3.client("s3", config=config)

    
    try:
        print(f"[DEBUG] Generating PUT presigned URL with Signature V4")
        print(f"[DEBUG] Bucket: {bucket}")
        print(f"[DEBUG] Key: {key}")
        print(f"[DEBUG] Expires in: {expires_in}")


        url = s3_client.generate_presigned_url(
            'put_object',
            Params={
                'Bucket': bucket,
                'Key': key
            },
            ExpiresIn=expires_in,
            HttpMethod='PUT'
        )
        print(f"[SUCCESS] Generated PUT presigned URL for {key}")
        print(f"[URL_LENGTH] {len(url)} characters")
        print(f"[URL_PREFIX] {url[:200]}...")
        
        if 'X-Amz-Algorithm' in url and 'X-Amz-Credential' in url and 'X-Amz-Signature' in url:
            print("[SUCCESS] ✅ URL uses Signature Version 4 (correct for PUT)")
        elif 'AWSAccessKeyId' in url and 'Signature' in url:
            print("[ERROR] ❌ URL uses Signature Version 2 (won't work for PUT)")
            return {
                "statusCode": 500,
                "headers": headers,
                "body": json.dumps({
                    "error": "Generated URL uses old signature version",
                    "fix": "Force Signature Version 4 in S3 client config"
                })
            }
        else:
            print("[WARNING] URL signature format unknown")

        return {
            "statusCode": 200,
            "headers": headers,
            "body": json.dumps({
                "url": url,
                "bucket": bucket,
                "key": key,
                "method": "PUT",
                "signature_version": "v4"
            }),
            "isBase64Encoded": False
        }
    except Exception as e:
        print(f"[ERROR] Presigned URL generation failed: {e}")
        return {
            "statusCode": 500,
            "error": str(e)
            }