import json
import boto3
import logging
from typing import Dict, List, Any, Optional
from decimal import Decimal

"""
SAMPLE_POST_REQUEST=

POST /search
Content-Type: application/json

{
  "crow": 3,
  "pigeon": 2,
  "operation": "AND"
}

SAMPLE_OUTPUT={
  "status": "success",
  "count": 4,
  "operation": "OR",
  "method": "POST",
  "buckets": {
    "raw": "birdnet-raw-media-svem0003",
    "thumbnails": "birdnet-processed-thumbnail-svem0003"
  },
  "links": [
    {
      "url": "https://birdnet-processed-thumbnail-svem0003.s3.us-east-1.amazonaws.com/thumbnails/crows_4.jpg",
      "type": "thumbnail",
      "full_url": "https://birdnet-raw-media-svem0003.s3.us-east-1.amazonaws.com/crows_4.jpg",
      "file_type": "image",
      "species_count": {"Crow": 5}
    },
    {
      "url": "https://birdnet-processed-thumbnail-svem0003.s3.us-east-1.amazonaws.com/thumbnails/myna_1.jpg",
      "type": "thumbnail",
      "full_url": "https://birdnet-raw-media-svem0003.s3.us-east-1.amazonaws.com/myna_1.jpg",
      "file_type": "image",
      "species_count": {"Myna": 1}
    }
  ]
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
        
        # Handle CORS preflight requests
        if event.get('httpMethod') == 'OPTIONS':
            return generate_response(200,'')
        
        if event.get('httpMethod') != 'POST':
            return generate_error_response(405, 'Method not allowed. Only POST requests are supported.')

        # Parse POST JSON body
        search_tags, operation = parse_post_body(event.get('body'))
        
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


def parse_post_body(body: Optional[str]):
    """
    Parse POST request JSON body.
    
    Supported formats:
    1. {"crow": 3, "pigeon": 2, "operation": "AND"}
    2. {"tags": {"crow": 3, "pigeon": 2}, "operation": "OR"}
    3. {"tags": [{"species": "crow", "count": 3}, {"species": "pigeon", "count": 2}], "operation": "AND"}
    """
    operation = "AND"  # Default operation
    search_tags = {}
    
    logger.info(f"POST body: {body}")

    if not body:
        logger.warning("Empty POST body")
        return search_tags, operation

    try:
        data = json.loads(body)
        logger.info(f"Parsed JSON: {data}")

        # Extract operation if provided
        if 'operation' in data:
            operation = data['operation'].upper()
            if operation not in ['AND', 'OR']:
                logger.warning(f"Invalid operation '{operation}', defaulting to AND")
                operation = "AND"

        # Format 1: Direct species mapping {"crow": 3, "pigeon": 2}
        if 'tags' not in data:
            for key, value in data.items():
                if key != 'operation':  # Skip the operation key
                    try:
                        count = int(value)
                        if count > 0:
                            species_formatted = key
                            search_tags[species_formatted] = count
                            logger.info(f"POST: Added search criteria: {species_formatted} : {count}")
                        else:
                            logger.warning(f"Invalid count for {key}: {count} (must be > 0)")
                    except (ValueError, TypeError):
                        logger.warning(f"Invalid count value for {key}: {value}")

        # Format 2: Nested tags object {"tags": {"crow": 3, "pigeon": 2}}
        elif isinstance(data['tags'], dict):
            for species, count in data['tags'].items():
                try:
                    count_int = int(count)
                    if count_int > 0:
                        species_formatted = species
                        search_tags[species_formatted] = count_int
                        logger.info(f"POST: Added search criteria: {species_formatted} : {count_int}")
                    else:
                        logger.warning(f"Invalid count for {species}: {count_int} (must be > 0)")
                except (ValueError, TypeError):
                    logger.warning(f"Invalid count value for {species}: {count}")

        # Format 3: Array format {"tags": [{"species": "crow", "count": 3}]}
        elif isinstance(data['tags'], list):
            for tag_obj in data['tags']:
                if isinstance(tag_obj, dict) and 'species' in tag_obj and 'count' in tag_obj:
                    try:
                        species = tag_obj['species']
                        count = int(tag_obj['count'])
                        if count > 0:
                            species_formatted = species
                            search_tags[species_formatted] = count
                            logger.info(f"POST: Added search criteria: {species_formatted} : {count}")
                        else:
                            logger.warning(f"Invalid count for {species}: {count} (must be > 0)")
                    except (ValueError, TypeError, KeyError) as e:
                        logger.warning(f"Invalid tag object: {tag_obj}, error: {e}")
                else:
                    logger.warning(f"Invalid tag object format: {tag_obj}")

        logger.info(f"POST: Parsed {len(search_tags)} search criteria: {search_tags}")
        logger.info(f"POST: Operation type: {operation}")

    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in POST body: {e}")
        raise ValueError("Invalid JSON format in request body")

    return search_tags, operation


def search_files(search_tags: Dict[str, int], operation: str):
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
        
        for item in all_items:
            # Extract data from new DynamoDB structure
            file_id = item.get('file_id', '')
            file_type = item.get('file_type', 'image')
            tag_species_count = item.get('tag_species_count', {})
            thumbnail_url = item.get('thumbnail_url', '')
            full_url = item.get('full_url', '')
            
            if not file_id or not tag_species_count:
                logger.debug(f"Skipping item with missing data: {file_id}")
                continue
            
            # Convert DynamoDB Decimal objects to regular numbers
            species_counts = convert_decimals(tag_species_count)
            
            logger.debug(f"File {file_id}: species counts = {species_counts}")
            
            # Check if this file meets the search criteria
            meets_criteria = False
            
            if operation == "AND":
                # AND operation, check both criterias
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
                
            else:  # OR operation
                # OR operation check at least one criteria met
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
    """
    Format the response with corresponding URLs
    """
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


def generate_response(status_code: int, body: str):
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Headers': 'Content-Type,X-Amz-Date,Authorization,X-Api-Key,X-Amz-Security-Token',
            'Access-Control-Allow-Methods': 'POST,OPTIONS'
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