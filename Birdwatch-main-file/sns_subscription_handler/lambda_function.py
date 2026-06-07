import boto3
import json

TOPIC_ARN = 'arn:aws:sns:us-east-1:884169658666:bird-detection'
sns = boto3.client('sns', region_name='us-east-1')

ASSUMED_EVENT_BODY = {
    "species": ["species1"], # or ["species1", "species2"]  for multiple
    "email": "address@example.com",
    "user_action": "subscribe" # or "unsubscribe"
}

# Function to find the subscription ARN for a given email address
def get_subscription_arn(email):
    paginator = sns.get_paginator('list_subscriptions_by_topic')
    for page in paginator.paginate(TopicArn=TOPIC_ARN):
        for sub in page['Subscriptions']:
            if sub['Protocol'] == 'email' and sub['Endpoint'].lower() == email.lower():
                # Check if the subscription is pending or confirmed
                if sub['SubscriptionArn'] == 'PendingConfirmation':
                    return 'PendingConfirmation'  # Special case for pending subscriptions
                return sub['SubscriptionArn']
    return None

# Handle subscription logic
def handle_subscription(event, sns, email, TOPIC_ARN):
    species = json.loads(event['body']).get("species")

    filter_policy = {
        "speciesSubscription": species
    }

    # Step 1: List subscriptions and check for an existing confirmed one
    existing_sub_arn = get_subscription_arn(email)
    
    if existing_sub_arn:
        if existing_sub_arn == 'PendingConfirmation':
            return {
                'statusCode': 202,
                'body': f"Subscription pending confirmation for {email}."
            }
        else:
            # Step 2: Update the filter policy if already confirmed
            sns.set_subscription_attributes(
                SubscriptionArn=existing_sub_arn,
                AttributeName='FilterPolicy',
                AttributeValue=json.dumps(filter_policy)
            )
            return {
                'statusCode': 200,
                'body': f"Updated filter policy for existing subscription of {email}."
            }
    else:
        # Step 3: Subscribe the email
        response = sns.subscribe(
            TopicArn=TOPIC_ARN,
            Protocol='email',
            Endpoint=email,
            Attributes={
                'FilterPolicy': json.dumps(filter_policy)
            }
        )
        return {
            'statusCode': 200,
            'body': f"Subscription request sent to {email}. ARN: {response['SubscriptionArn']}"
        }

# Handle unsubscription logic
def handle_unsubscription(event, sns, email, TOPIC_ARN):
    sub_arn = get_subscription_arn(email)
    if sub_arn and sub_arn != 'PendingConfirmation':
        sns.unsubscribe(SubscriptionArn=sub_arn)
        return {'statusCode': 200, 'body': 'Unsubscribed successfully.'}
    elif sub_arn == 'PendingConfirmation':
        return {'statusCode': 400, 'body': 'Subscription not confirmed yet.'}
    else:
        return {'statusCode': 404, 'body': 'Subscription not found.'}

# Main Lambda handler
def lambda_handler(event, context):
    print("[EVENT]", event)

    try:
        body_dict = json.loads(event['body'])
    except Exception as e:
        print("[ERROR] Invalid JSON body:", e)
        return {
            "statusCode": 400,
            "body": "Invalid JSON in body"
        }

    print("[BODY]",body_dict)
    user_action = body_dict.get('user_action')
    email = body_dict.get('email')
    print("[EMAIL]",email)

    if user_action == 'subscribe':
        return handle_subscription(event, sns, email, TOPIC_ARN)
    elif user_action == 'unsubscribe':
        return handle_unsubscription(event, sns, email, TOPIC_ARN)
    else:
        return {'statusCode': 400, 'body': 'Invalid user action'}