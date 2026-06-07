import boto3
import json

bucket_name = 'birdnet-processed-thumbnail-svem0003'
s3 = boto3.resource('s3')

def lambda_handler(event, context):
    my_bucket = s3.Bucket(bucket_name)
    urls = []

    for obj in my_bucket.objects.all():
        url = boto3.client('s3').generate_presigned_url(
            ClientMethod='get_object',
            Params={"Bucket":bucket_name, 'Key':obj.key},
            ExpiresIn=600
        )
        urls.append(url)

    return {
        'statusCode': 200,
        'body': str(urls)
    }