import boto3
import json
from io import BytesIO
import numpy as np
import re
import tempfile
from datetime import datetime
import base64

from ultralytics import YOLO
import supervision as sv
import cv2 as cv
import os
from collections import Counter

dynamodb = boto3.resource('dynamodb')
lambda_client = boto3.client('lambda')
uuid_table = dynamodb.Table('birdnet-uuid')


def generate_thumbnail(img, scale=0.1):
    # Create thumbnail only if larger than 128x128
    h, w = img.shape[:2]
    if h * w > 128 * 128:
        img = cv.resize(img, (0, 0), fx=scale, fy=scale, interpolation=cv.INTER_AREA)

    # Encode image to bytes
    success, buffer = cv.imencode('.jpg', img)
    if not success:
        raise Exception("Could not encode thumbnail image.")
    return buffer.tobytes()

def get_email_from_uuid(uuid):
    try:
        print("[START]")
        response = uuid_table.get_item(
            Key={'uuid': uuid}
        )
        print('[STOP]', response)
        # Check if the item exists in the table
        if 'Item' in response:
            user_email = response['Item']['email']
            return user_email
        else:
            # If the item does not exist
            print('ITEM DOESNT EXISTTTTTT')
            return {
                'statusCode': 404,
                'body': json.dumps({'message': 'UUID not found'})
            }
    except Exception as e:
        print(e)
        return {'statusCode':404,
                'body':"end my suffering"}


def handle_image(image_bytes, email):
    try:
        # Generate annotated image, tag and thumbnail
        img_tag = image_prediction(image_bytes, result_filename=None)

        try:
            response = lambda_client.invoke(
                FunctionName='birdnet-query-search-by-species',
                InvocationType='RequestResponse',
                Payload=json.dumps({
                    "species": list(img_tag.keys()),
                    "email": email
                }).encode('utf-8')  # convert string to bytes
            )
            response_payload = json.loads(response['Payload'].read().decode('utf-8'))
        except Exception as e:
            print(e, "Failed invocation")
        return response_payload

    except Exception as e:
        print(f"Error: {e}")
        return {
            'statusCode': 500,
            'body': json.dumps('Failed to generate image tags for uploaded file.')
        }


def handle_video(video_bytes, email):
    try:
        # Generate tag
        video_tag = video_prediction(video_bytes, result_filename=None)
        try:
            response = lambda_client.invoke(
                FunctionName='birdnet-query-search-by-species',
                InvocationType='RequestResponse',
                Payload=json.dumps({
                    "species": list(video_tag.keys()),
                    "email": email
                }).encode('utf-8')  # convert string to bytes
            )
            response_payload = json.loads(response['Payload'].read().decode('utf-8'))
        except Exception as e:
            print(e, "Failed invocation")
        return response_payload
        
    except Exception as e:
        print(f"Error: {e}")
        return {
            'statusCode': 500,
            'body': json.dumps('Failed to generate annotated video.')
        }


def image_prediction(image_bytes, result_filename=None, confidence=0.5, model="./model.pt"):
    """
    Function to display predictions of a pre-trained YOLO model on a given image.

    Parameters:
        image_bytes (str): Image data as a byte stream.
        result_filename (str): If not None, this is the output filename.
        confidence (float): 0-1, only results over this value are saved.
        model (str): path to the model.
    """
    # Load YOLO model
    model = YOLO(model)
    class_dict = model.names

    # Load image from image bytes
    np_arr = np.frombuffer(image_bytes, np.uint8)
    img = cv.imdecode(np_arr, cv.IMREAD_COLOR)

    # Check if image was loaded successfully
    if img is None:
        print("Couldn't load the image! Please check the image path.")
        return

    # Run the model on the image
    result = model(img)[0]
    json_result = {}

    # Convert YOLO result to Detections format
    detections = sv.Detections.from_ultralytics(result)

    # Filter detections based on confidence threshold and check if any exist
    if detections.class_id is not None:
        detections = detections[(detections.confidence > confidence)]
        
        # Count species
        counts = Counter(detections.class_id)
        for cls_id, count in counts.items():
            class_name = class_dict[cls_id]
            json_result[class_name.lower()] = count
    
    # Return tag data.
    return json_result


def lambda_handler(event, context):
    image_check_pattern = r'(?i)\.(bmp|dib|jpe?g|jp2|png|pbm|pgm|ppm|sr|ras|tiff?|webp)$'
    video_check_pattern = r'(?i)\.(mp4|avi|mov|mkv|flv|wmv|webm|mpe?g|3gp|ogv|asf)$'
    
    try:
        key = event["file_name"]
        file_b64encoded_str = event['b64_string']
        file_bytes = base64.b64decode(file_b64encoded_str)

        uuid = key.split("_")[0]
        email = get_email_from_uuid(uuid)

        if re.search(image_check_pattern, key):
            return handle_image( 
                image_bytes=file_bytes,
                email = email
            )
        elif re.search(video_check_pattern, key):
            return handle_video( 
                video_bytes=file_bytes,
                email = email
            )
        else:
            return {
                'statusCode': 415,
                'body': json.dumps('Invalid file type.')
            }

    except Exception as e:
        print(f"Error: {e}")
        return {
            'statusCode': 500,
            'body': json.dumps('Failed to process file.')
        }
   


def video_prediction(video_bytes, result_filename=None, confidence=0.5, model="./model.pt"):
    try:
        # Save uploaded video to /tmp (AWS Lambda writeable space)
        temp_input_path = '/tmp/temp_video.mp4'
        with open(temp_input_path, 'wb') as temp_file:
            temp_file.write(video_bytes)

        # Extract video info
        video_info = sv.VideoInfo.from_video_path(video_path=temp_input_path)
        w, h, fps = int(video_info.width), int(video_info.height), int(video_info.fps)

        # Calculate thickness and text scale for annotations
        thickness = sv.calculate_optimal_line_thickness(resolution_wh=video_info.resolution_wh)
        text_scale = sv.calculate_optimal_text_scale(resolution_wh=video_info.resolution_wh)

        # Initialize annotators, model, and tracker
        box_annotator = sv.BoxAnnotator(thickness=thickness, color_lookup=sv.ColorLookup.TRACK)
        label_annotator = sv.LabelAnnotator(
            text_scale=text_scale,
            text_thickness=thickness,
            text_position=sv.Position.TOP_LEFT,
            color_lookup=sv.ColorLookup.TRACK
        )
        model = YOLO(model)
        tracker = sv.ByteTrack(frame_rate=fps)
        class_dict = model.names

        # Open video for reading
        cap = cv.VideoCapture(temp_input_path)
        if not cap.isOpened():
            raise Exception("Error: couldn't open the video stream!")

        json_result = {}

        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break

            result = model(frame)[0]
            detections = sv.Detections.from_ultralytics(result)
            detections = tracker.update_with_detections(detections=detections)

            if detections.tracker_id is not None:
                detections = detections[detections.confidence > confidence]
                counts = Counter(detections.class_id)
                for cls_id, count in counts.items():
                    class_name = class_dict[cls_id]
                    if class_name not in json_result or count > json_result[class_name]:
                        json_result[class_name.lower()] = count

        # Finalize video reading
        cap.release()

        print("[LOG] Video processing complete!")
        return json_result

    except Exception as e:
        print(f"An error occurred in video prediction function: {e}")
        return None, {}