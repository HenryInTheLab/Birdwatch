"""
Lambda handler goes here
"""
import json
import os
import tempfile
import boto3
import urllib.parse
import librosa
import logging
import soundfile as sf
import base64
from typing import Dict, List, Any, Tuple, Optional
from decimal import Decimal

from birdnet_analyzer.analyze.core import analyze
destination_bucket_name = "birdnet-audio-results-group45"

os.environ['NUMBA_CACHE_DIR'] = '/tmp/numba_cache'
os.environ['NUMBA_DISABLE_JIT'] = '0'

logger = logging.getLogger()
logger.setLevel(logging.INFO)

s3_client = boto3.client('s3')
dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('birdnet-media')

AUDIO_EXTENSIONS = ['.mp3', '.wav', '.ogg', '.flac', '.amr', '.m4a', '.webm']

def is_audio_file(key):
    """
    check if uploaded file is audio file
    """
    _, ext = os.path.splitext(key)
    return ext.lower() in AUDIO_EXTENSIONS

def to_wav(input_file,output_file,target_sr = 48000):
    """
    convert other format into .wav format for consistency
    """
    try:
        logger.info(f"Converting {input_file} to .wav file")
        
        # load librosa to handle the processing
        audio_data, sample_rate = librosa.load(
            input_file,
            sr=target_sr,
            mono=True,
            res_type='kaiser_fast'
        )

        # save the processed sound file
        sf.write(output_file, audio_data, target_sr, format='WAV', subtype='PCM_16')

        logger.info(f"Successfully converted to WAV: {output_file}")
        logger.info(f"Audio specs - Duration: {len(audio_data)/target_sr:.2f}s, Sample rate: {target_sr}Hz")
        
        return True

    except Exception as e:
        logger.error(f"Audio conversion failed: {str(e)}")
        return False


def is_s3_event(event: Dict) -> bool:
    # Check if it's s3 event
    return (
        'Records' in event and 
        len(event['Records']) > 0 and 
        's3' in event['Records'][0]
    )

def is_api_gateway_event(event: Dict) -> bool:
    # Check if it's APIGW POST event
    return (
        'httpMethod' in event or
        'requestContext' in event or
        'headers' in event
    )

def lambda_handler(event, context):
    """
    Lambda Handler separate the processing stream
    """
    try:
        logger.info(f"Received event: {json.dumps(event, default=str)}")
        
        # Determine event type and route accordingly
        if is_s3_event(event):
            logger.info("Processing S3 event")
            return handle_s3_event(event, context)
        elif is_api_gateway_event(event):
            logger.info("Processing API Gateway event")
            return handle_api_gateway_event(event, context)
        else:
            logger.warning("Unknown event type")
            return generate_error_response(400, "Unknown event type")
            
    except Exception as e:
        logger.error(f"Unexpected error in main handler: {str(e)}")
        return generate_error_response(500, f'Internal server error: {str(e)}')


def handle_s3_event(event, context):
    try:
        logger.info(f"Received event: {json.dumps(event)}")
        # get triggerred event
        s3_event = event['Records'][0]['s3']
        bucket_name = s3_event['bucket']['name']
        object_key = urllib.parse.unquote_plus(s3_event['object']['key'])
        object_size = s3_event['object']['size']
        
        logger.info(f"Processing file: s3://{bucket_name}/{object_key}")

        # extract extension and check if audio
        file_extension = os.path.splitext(object_key.lower())[1]
        if not is_audio_file(object_key):
            print(f"Skipping non-audio file: {object_key}")
            return {
                'statusCode': 200,
                'file_extension': file_extension,
                'supported_extensions': AUDIO_EXTENSIONS,
                'body': json.dumps('File skipped - not an audio file')
            }

        logger.info(f"Audio file detected with extension: {file_extension}")
        logger.info("Creating temporary directories...")

        # create /temp
        with tempfile.TemporaryDirectory() as temp_dir:
            logger.debug(f"Temporary directory created: {temp_dir}")
            # extract directory and maintain same file hierachy
            original_filename = os.path.basename(object_key)
            input_file = os.path.join(temp_dir, original_filename)

            # construct .wav file directory and filename
            wav_filename = os.path.splitext(original_filename)[0] + '.wav'
            wav_file = os.path.join(temp_dir, wav_filename)

            output_dir = os.path.join(temp_dir, 'output')

            try:
                logger.info(f"Downloading s3://{bucket_name}/{object_key} to {input_file}")
                s3_client.download_file(bucket_name, object_key, input_file)
                
                # Verify download
                if not os.path.exists(input_file):
                    raise FileNotFoundError(f"Failed to download file: {input_file}")
                    
                downloaded_size = os.path.getsize(input_file)
                logger.info(f"File downloaded successfully, size: {downloaded_size} bytes")
                
            except Exception as download_error:
                logger.error(f"Failed to download file: {str(download_error)}")
                return {
                    'statusCode': 500,
                    'body': json.dumps({
                        'error': f"Download failed: {str(download_error)}",
                        'file': object_key
                    })
                }
            
            analysis_file = input_file

            if file_extension.lower() != '.wav':
                logger.info(f"Converting {file_extension} to WAV format...")
                
                if to_wav(input_file, wav_file):
                    analysis_file = wav_file  # Use converted WAV file for analysis
                    logger.info("Audio conversion successful, will analyze WAV file")
                else:
                    logger.warning("Audio conversion failed, will attempt analysis with original file")
                    # Continue with original file if conversion fails
            else:
                logger.info("File is already in WAV format, no conversion needed")

            try:
                logger.info("Starting BirdNET analysis...")

                # construct shortcut to maintain original file name
                if analysis_file != input_file:
                    
                    original_name_link = os.path.join(temp_dir, original_filename)
                    if os.path.exists(original_name_link):
                        os.remove(original_name_link)
                    os.symlink(analysis_file, original_name_link)
                    analysis_file = original_name_link
                    logger.info(f"Created symlink: {original_filename} -> {wav_filename}")
                
                # calling analyze function
                analyze(
                    input=analysis_file,
                    output=output_dir,
                    rtype=['csv'], 
                    threads=1,              
                )
            except Exception as analysis_error:
                logger.error(f"BirdNET analysis failed: {str(analysis_error)}")
                logger.error(f"Analysis error type: {type(analysis_error).__name__}")
                raise analysis_error
            
            # extract output 
            output_files = []
            for root, dirs, files in os.walk(output_dir):
                for file in files:
                    file_path = os.path.join(root, file)
                    file_size = os.path.getsize(file_path)
                    output_files.append({
                        'name': file,
                        'path': file_path,
                        'size': file_size
                    })

            results_uploaded = []

            # prepare uploading to targeted bucket
            for output_file in output_files:
                if output_file['name'].endswith(('.csv', '.txt')):
                    try:
                        # Create results path in same bucket
                        result_key = f"results/{object_key.split('/')[-1]}/{output_file['name']}"
                        
                        logger.debug(f"Uploading {output_file['name']} to s3://{destination_bucket_name}/{result_key}")
                        
                        s3_client.upload_file(output_file['path'], destination_bucket_name, result_key) 
                        results_uploaded.append({
                            'key': result_key,
                            'size': output_file['size'],
                            'type': output_file['name'].split('.')[-1]
                        })
                    except Exception as upload_error:
                        logger.error(f"Failed to upload {output_file['name']}: {str(upload_error)}")
                        raise upload_error

    
        return {
                'statusCode': 200,
                'body': json.dumps({
                    'message': 'Analysis completed successfully',
                    'input_file': f's3://{bucket_name}/{object_key}',
                    'input_size_mb': round(object_size/1024/1024, 2),
                    'results_uploaded': results_uploaded,

                })
            }
    except Exception as e:
        logger.error(f"Error processing S3 event: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': str(e),
                'message': 'Failed to process S3 event'
            })
        }

def handle_api_gateway_event(event,context):
    try:
        # Handle CORS preflight
        if event.get('httpMethod') == 'OPTIONS':
            return generate_response(200, '')

        # Check HTTP method
        if event.get('httpMethod') != 'POST':
            return generate_error_response(405, 'Method not allowed. Use POST.')
        
        # Parse request body
        try:
            body = json.loads(event.get('body', '{}'))
        except json.JSONDecodeError:
            return generate_error_response(400, 'Invalid JSON in request body')
        
        file_data = body.get('file')
        filename = body.get('filename', 'audio.wav')

        if not file_data:
            return generate_error_response(400, 'Required parameter not found: file (base64 encoded audio)')
        

        logger.info(f"Decoding audio file: {filename}")
        try:
            file_content = base64.b64decode(file_data)
            logger.info(f"Decoded file size: {len(file_content)} bytes")
        except Exception as e:
            return generate_error_response(400, f'Invalid base64 file content: {str(e)}')
        


        logger.info("Handling BirdNET analysis for API request")

        try:
            detected_species = process_audio_with_birdnet(file_content, filename)
            logger.info(f"BirdNET analysis complete. Detected species: {detected_species}")
        except Exception as e:
            logger.error(f"BirdNET analysis failed: {str(e)}")
            return generate_error_response(422, f'Audio analysis failed: {str(e)}')

        if not detected_species:
            return generate_response(200, json.dumps({
                'statusCode': 200,
                'count': 0,
                'full_urls': []
            }))
        
        logger.info(f"Searching DynamoDB for files with species: {detected_species}")
        try:
            matching_files = search_dynamodb_for_matches(detected_species)
            logger.info(f"Found {len(matching_files)} matching files")
        except Exception as e:
            logger.error(f"DynamoDB search failed: {str(e)}")
            return generate_error_response(500, f'Database search failed: {str(e)}')

        # Format and return response
        response_data = format_api_response(matching_files, detected_species)
        
        logger.info(f"Returning {len(matching_files)} results")
        return generate_response(200, json.dumps(response_data))

    except Exception as e:
        logger.error(f"API Gateway event handling failed: {str(e)}")
        return generate_error_response(500, f'Internal server error: {str(e)}')
    
    
def process_audio_with_birdnet(file_content: bytes, filename: str):
    """
    Processing the submitted file with BirdNET Model for API requests 
    """
    file_extension = os.path.splitext(filename.lower())[1]

    if not is_audio_file(filename):
        raise ValueError(f"Unsupported audio format: {file_extension}")
    
    species_counts = {}

    with tempfile.TemporaryDirectory() as temp_dir:
        logger.info(f"Created temporary directory: {temp_dir}")

        # Save file in /tmp
        original_filename = filename
        input_file = os.path.join(temp_dir, original_filename)

        with open(input_file, 'wb') as f:
            f.write(file_content)

        logger.info(f"Saved audio file: {input_file}")

        # Convert file into .wav format
        wav_filename = os.path.splitext(original_filename)[0] + '.wav'
        wav_file = os.path.join(temp_dir, wav_filename)
        
        analysis_file = input_file
        
        if file_extension.lower() != '.wav':
            logger.info(f"Converting {file_extension} to WAV format...")
            
            if to_wav(input_file, wav_file):
                analysis_file = wav_file
                logger.info("Audio conversion successful, will analyze WAV file")
            else:
                logger.warning("Audio conversion failed, will attempt analysis with original file")
        else:
            logger.info("File is already in WAV format, no conversion needed")

        # Create output directory for BirdNET results
        output_dir = os.path.join(temp_dir, 'output')
        os.makedirs(output_dir, exist_ok=True)
        
        try:
            # Create symlink to maintain original filename
            if analysis_file != input_file:
                original_name_link = os.path.join(temp_dir, original_filename)
                if os.path.exists(original_name_link):
                    os.remove(original_name_link)
                os.symlink(analysis_file, original_name_link)
                analysis_file = original_name_link
                logger.info(f"Created symlink: {original_filename} -> {wav_filename}")
            
            # Run BirdNET analysis
            logger.info("Running BirdNET analyze function")
            analyze(
                input=analysis_file,
                output=output_dir,
                rtype=['csv'],
                threads=1
            )
            
            # Parse results and count species
            species_counts = extract_species_from_csv_results(output_dir)
                        
        except Exception as e:
            logger.error(f"BirdNET processing error: {str(e)}")
            raise

    return species_counts

def extract_species_from_csv_results(output_dir:str):
    unique_species = set()
    
    try:
        for root, dirs, files in os.walk(output_dir):
            for file in files:
                if file.endswith('.csv'):
                    csv_path = os.path.join(root, file)
                    species_list = parse_birdnet_csv(csv_path)
                    
                    # Add unique species to set
                    for species in species_list:
                        unique_species.add(species)
                        
    except Exception as e:
        logger.error(f"Error extracting species from CSV results: {str(e)}")
    
    # Convert to dict with count = 1
    species_counts = {species: 1 for species in unique_species}
    return species_counts

def parse_birdnet_csv(csv_path:str):
    species_list = []
    
    try:
        with open(csv_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
            
            # Skip header line
            for line_num, line in enumerate(lines[1:], 2):
                if not line.strip():
                    continue
                    
                try:
                    cols = line.strip().split(',')
                    if len(cols) >= 5:
                        # CSV format: Start (s),End (s),Scientific name,Common name,Confidence,File
                        scientific_name = cols[2].strip()
                        common_name = cols[3].strip()

                        confidence = float(cols[4]) if cols[4] else 0.0
                        
                        if confidence >= 0.5:
                            species_name = common_name if common_name else scientific_name

                            if species_name and is_valid_species_name(species_name):
                                cleaned_name = species_name.strip().lower()
                                species_list.append(cleaned_name)
                                logger.info(f"Valid species detected: '{cleaned_name}' (confidence: {confidence:.3f})")
                        else:
                            logger.debug(f"Filtered out invalid/empty species: '{species_name}'")
                                
                except (ValueError, IndexError) as e:
                    logger.warning(f"Error parsing line {line_num} in {csv_path}: {e}")
                    continue
                    
    except Exception as e:
        logger.error(f"Error reading CSV file {csv_path}: {str(e)}")
    
    return species_list

def is_valid_species_name(name:str):
    """
    Clean species name
    """
    if not name or not isinstance(name, str):
        return False
    
    cleaned = name.strip().lower()
    
    # Filter out invalid entries
    invalid_names = {
        '', '0', '1', '2', '3', '4', '5', '6', '7', '8', '9',
        'unknown', 'noise', 'silence', 'background', 'other',
        'nocall', 'no call', 'none', 'null', 'undefined'
    }
    
    if cleaned in invalid_names:
        return False
    
    # Must not be purely numeric
    if cleaned.isdigit():
        return False
    
    # Must have reasonable length
    if len(cleaned) < 2:
        return False
    
    return True

def search_dynamodb_for_matches(query_species:Dict[str,int]):
    try:
        matching_files = []
        last_evaluated_key = None

        while True:
            scan_params = {}
            if last_evaluated_key:
                scan_params['ExclusiveStartKey'] = last_evaluated_key
            
            response = table.scan(**scan_params)
            
            if 'Items' in response:
                for item in response['Items']:
                    file_match = evaluate_file_match(item, query_species)
                    if file_match:
                        matching_files.append(file_match)
            
            last_evaluated_key = response.get('LastEvaluatedKey')
            if not last_evaluated_key:
                break

        return matching_files

    except Exception as e:
        logger.error(f"DynamoDB scan error: {e}")
        raise

def evaluate_file_match(item: Dict, query_species: Dict[str, int]):
    """
    Check if file has ALL query species with count >= 1 
    """
    file_id = item.get('file_id', '')
    file_type = item.get('file_type', 'image')
    tag_species_count = item.get('tag_species_count', {})
    thumbnail_url = item.get('thumbnail_url', '')
    full_url = item.get('full_url', '')
    created_at = item.get('created_at', '')
    email = item.get('email', '')
    species_tag = item.get('species_tag', [])

    if not file_id or not tag_species_count:
        return None

    file_species_counts = convert_decimals(tag_species_count)
    
    meets_criteria, matching_species = check_match_criteria(query_species, file_species_counts)
    
    if meets_criteria:
        return {
            'file_id': file_id,
            'file_type': file_type,
            'thumbnail_url': thumbnail_url,
            'full_url': full_url,
            'created_at': created_at,
            'email': email,
            'species_tag': species_tag,
            'species_count': file_species_counts,  # Keep this for backward compatibility
            'tag_species_count': file_species_counts,  # Match your format
            'matching_species': matching_species
        }
    
    return None

def check_match_criteria(query_species: Dict[str, int], file_species: Dict[str, int]):

    if not query_species or not file_species:
        return False, []
    
    matching_species = []
    
    for species in query_species.keys():  # Check each species from audio
        if species in file_species and file_species[species] >= 1:
            matching_species.append(species)
    
    # ALL query species must be present in file
    meets_criteria = len(matching_species) == len(query_species)
    
    return meets_criteria, matching_species
        


def format_api_response(matching_files: List[Dict], detected_species: Dict[str, int]) -> Dict:
    """
    Format the final API response
    """
    full_urls = []

    for file in matching_files:
        if file['file_type'] == 'image':
            url = file.get('full_url') or file.get('thumbnail_url', '')
        elif file['file_type'] == 'video':
            url = file.get('full_url', '')
        else:
            url = file.get('full_url', '')
        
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