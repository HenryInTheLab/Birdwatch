import json
import boto3
import logging
from typing import Dict, List, Any, Optional
from decimal import Decimal
"""
SAMPLE_GET_REQUEST="https://xxx.us-east-1.amazonaws.com/dev/search?tag1=crow&count1=1&tag2=pigeon&count2=2"

SAMPLE_OUTPUT={
  "statusCode": 200,
  "headers": {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,X-Amz-Date,Authorization,X-Api-Key,X-Amz-Security-Token",
    "Access-Control-Allow-Methods": "GET,OPTIONS"
  },
  "body": "{\"status\": \"success\", \"count\": 1, \"operation\": \"AND\", \"buckets\": {\"raw\": \"birdnet-raw-media-svem0003\", \"thumbnails\": \"birdnet-processed-thumbnail-svem0003\"}, \"links\": [{\"url\": \"https://birdnet-processed-thumbnail-svem0003.s3.us-east-1.amazonaws.com/thumbnails/mixed_birds.jpg\", \"type\": \"thumbnail\", \"full_url\": \"https://birdnet-raw-media-svem0003.s3.us-east-1.amazonaws.com/mixed_birds.jpg\", \"file_type\": \"image\", \"species_count\": {\"Crow\": 3, \"Pigeon\": 2, \"Myna\": 1}}]}"
}

"""


# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Initialize DynamoDB
dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('birdnet-media')

def lambda_handler(event, context):
    try:
        logger.info(f"Event: {json.dumps(event)}")

        if event.get('httpMethod') == 'OPTIONS':
            return generate_response(200,'')

        # Checking correct method
        if event.get('httpMethod') != 'GET':
            return {
                'statusCode': 405,
                'body': json.dumps({'error': 'Method not allowed'})
            }

        query_params = event.get('queryStringParameters')
        logger.info(f"Raw queryStringParameters: {query_params}")
        logger.info(f"Type of queryStringParameters: {type(query_params)}")
        
        # Extract query
        search_tags, operation = parse_get_parameters(query_params)
        if not search_tags:
            return generate_error_response(400, 'No search tags provided.')
        

        logger.info(f"Search tags: {search_tags}")
        logger.info(f"Operation: {operation}")

        # Query DynamoDB
        matching_files = search_files(search_tags, operation)
        
        if not matching_files:
            return generate_response(200, json.dumps({
                'statusCode': 200,
                'count': 0,
                'full_urls': []
            }))
        
        # Format response
        response = format_response(matching_files, operation)

        return generate_response(200, json.dumps(response))

    except Exception as e:
        logger.error(f"Error: {str(e)}")
        return generate_error_response(500, 'Internal server error', str(e))


def parse_get_parameters(query_params: Optional[Dict]):
    """
    Parse the GET parameters from the event object.
    """
    operation = "AND"
    search_tags = {}
    
    logger.info(f"Query parameters: {query_params}")

    if not query_params:
        return search_tags, operation
        
    if 'operation' in query_params:
        operation = query_params['operation'].upper()
    if operation not in ['AND', 'OR']:
        logger.warning(f"Invalid operation '{operation}', defaulting to AND")
        operation = "AND"
    tag_index = 1
    while f'tag{tag_index}' in query_params and f'count{tag_index}' in query_params:
        try:
            species = query_params[f'tag{tag_index}']
            count = int(query_params[f'count{tag_index}'])
            if count > 0:
                search_tags[species] = count
                logger.info(f"Added search criteria: {species} : {count}")
            else:
                logger.warning(f"Invalid count for {species}: {count} (must be > 0)")

        except (ValueError, TypeError, KeyError) as e:
            logger.warning(f"Invalid tag{tag_index}/count{tag_index} pair: {e}")

        
        tag_index += 1
    
    if not search_tags:
        logger.info("No search tags provided")
        return search_tags, operation
    
    logger.info(f"Parsed {len(search_tags)} search criteria: {search_tags}")
    logger.info(f"Operation type: {operation}")

    return search_tags, operation


def search_files(search_tags: Dict[str, int],operation: str):
    try:
        logger.info(f"Searching for files with tags: {search_tags}")

        all_items = []
        last_searched_key = None

        # getting items from dynamodb through multiple times
        while True:
            scan_parameters = {}
            if last_searched_key:
                scan_parameters['ExclusiveStartKey'] = last_searched_key
            
            response = table.scan(**scan_parameters)

            if 'Items' in response:
                all_items.extend(response['Items'])
                last_searched_key = response.get('LastEvaluatedKey')
            
            if not last_searched_key:
                break

        logger.info(f"Scanned {len(all_items)} total rows from DynamoDB")

        matching_files = []
        # extracting the dict
        for item in all_items:
            file_id = item.get('file_id', '')
            file_type = item.get('file_type', 'image')
            tag_species_count = item.get('tag_species_count', {})
            thumbnail_url = item.get('thumbnail_url', '')
            full_url = item.get('full_url', '')

            if not file_id or not tag_species_count:
                logger.debug(f"Skipping item with missing data: {file_id}")
                continue

            species_counts = convert_decimals(tag_species_count)

            logger.debug(f"File {file_id}: species counts = {species_counts}")

            meets_criteria = False

            if operation == "AND":
                # AND operation: ALL criteria must be met
                meets_criteria = True
                
                for required_species, min_count in search_tags.items():
                    # Check if species exists in file AND meets minimum count
                    if required_species in species_counts:
                        actual_count = species_counts[required_species]
                        if actual_count >= min_count:
                            logger.debug(f"AND: File {file_id}: {required_species} has {actual_count} >= {min_count}")
                        else:
                            logger.debug(f"AND: File {file_id}: {required_species} has {actual_count} < {min_count}")
                            meets_criteria = False
                            break
                    else:
                        logger.debug(f"AND: File {file_id}: {required_species} not found in file")
                        meets_criteria = False
                        break
                
            else:  
                # OR operation, checking minimum one criteria met
                meets_criteria = False
                
                for required_species, min_count in search_tags.items():
                    # Check if species exists in file AND meets minimum count
                    if required_species in species_counts:
                        actual_count = species_counts[required_species]
                        if actual_count >= min_count:
                            logger.debug(f"OR: File {file_id}: {required_species} has {actual_count} >= {min_count}")
                            meets_criteria = True
                            break
                        else:
                            logger.debug(f"OR: File {file_id}: {required_species} has {actual_count} < {min_count}")
                    else:
                        logger.debug(f"OR: File {file_id}: {required_species} not found in file")
            
            if meets_criteria:
                matching_files.append({
                    'file_id': file_id,
                    'file_type': file_type,
                    'thumbnail_url': thumbnail_url,
                    'full_url': full_url,
                    'species_counts': species_counts
                })
                
                logger.info(f"{operation} MATCH: {file_id} - {species_counts}")

        logger.info(f"Found {len(matching_files)} files matching {operation} criteria")
        return matching_files

    except Exception as e:
        logger.error(f"Error searching files: {e}")
        raise

def format_response(matching_files: List[Dict[str, Any]], operation: str):

    full_urls = []

    for file in matching_files:
        file_type = file['file_type']
        thumbnail_url = file['thumbnail_url']
        full_url = file['full_url']
        
        if file_type == 'image':
            url = full_url if full_url else thumbnail_url
        elif file_type == 'video':
            url = full_url
        else:
            url = full_url
        
        if url:  
            full_urls.append(url)
    
    return {
        'statusCode': 200,
        'count': len(full_urls),
        'full_urls': full_urls
    }

def convert_decimals(obj):
    if isinstance(obj, list):
        return [convert_decimals(item) for item in obj]
    elif isinstance(obj, dict):
        return {key: convert_decimals(value) for key, value in obj.items()}
    elif isinstance(obj, Decimal):
        return int(obj) if obj % 1 == 0 else float(obj)
    elif isinstance(obj, str) and obj.isdigit():
        return int(obj) 
    else:
        return obj

def generate_response(status_code: int, body: str) :
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Headers': 'Content-Type,X-Amz-Date,Authorization,X-Api-Key,X-Amz-Security-Token',
            'Access-Control-Allow-Methods': 'GET,OPTIONS'
        },
        'body': body
    }

def generate_error_response(status_code: int, message: str, details: str = None):
    error_body = {
        'statusCode': status_code,
        'count': 0,
        'full_urls': [],
        'error': message
    }
    return generate_response(status_code, json.dumps(error_body))
