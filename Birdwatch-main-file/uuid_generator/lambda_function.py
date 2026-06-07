import uuid
import boto3
import json

dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('birdnet-uuid')

ASSUMED_EVENT_BODY = {
  "body": "{\"email\": \"test@example.com\"}"
}

def lambda_handler(event, context):
    try:
        # Parse body if coming from API Gateway
        body = json.loads(event['body']) if 'body' in event else event

        user_email = body['email']
        user_uuid = str(uuid.uuid4())

        # Check if email already exists
        response = table.scan(
            FilterExpression=boto3.dynamodb.conditions.Attr('email').eq(user_email)
        )
        if response['Items']:
            return {
                'statusCode': 409,
                'body': json.dumps(f"Email already exists in database!: {user_email}")
            }

        # Save new UUID
        table.put_item(Item={"uuid": user_uuid, "email": user_email})

        return {
            'statusCode': 200,
            'body': json.dumps({
                "message": f"UUID generated for {user_email}",
                "uuid": user_uuid
            })
        }

    except Exception as e:
        return {
            'statusCode': 500,
            'body': json.dumps({"error": str(e)})
        }