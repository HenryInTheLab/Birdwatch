import boto3
import json
from io import BytesIO
import numpy as np
import re
import tempfile
from datetime import datetime

from ultralytics import YOLO
import supervision as sv
import cv2 as cv
import os
from collections import Counter

sns = boto3.client('sns')
s3_client = boto3.client('s3')
dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('birdnet-media')
uuid_table = dynamodb.Table('birdnet-uuid')

TOPIC_ARN = 'arn:aws:sns:us-east-1:884169658666:bird-detection'
thumbnail_destination_bucket = 'birdnet-processed-thumbnail-group45'
annotated_data_destination_bucket = 'birdnet-annotated-media-group45'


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


def handle_image(image_bytes, annotated_img_destination_bucket, thumbnail_destination_bucket, key, img_source_bucket):
    try:
        # Generate annotated image, tag and thumbnail
        annotated_img_bytes, img_tag, thumbnail_bytes = image_prediction(image_bytes, result_filename=None)

        # Create annotated image key
        annotated_img_key = f"annotated_images/{os.path.basename(key)}"
        # Upload annotated image to destination bucket
        s3_client.put_object(Bucket=annotated_img_destination_bucket, Key=annotated_img_key, Body=annotated_img_bytes, ContentType='image/jpeg')
        
        try:
            # Create thumbnail key (you can customize this)
            thumbnail_key = f"thumbnails/{os.path.basename(key)}"
            # Upload thumbnail to destination bucket
            s3_client.put_object(Bucket=thumbnail_destination_bucket, Key=thumbnail_key, Body=thumbnail_bytes, ContentType='image/jpeg')
        except Exception as e:
            print(f"Error: {e}")
            return {
                'statusCode': 500,
                'body': json.dumps('Failed to generate thumbnail.')
            }

        # Store entry in DB
        try:
            print("KEY", key)
            user_uuid = key.split("_")[0]
            print("Key uuid extraction successful:", user_uuid)
            user_email = get_email_from_uuid(user_uuid)
            print("[USER EMAIL]", user_email)
            if isinstance(user_email, str):
                db_entry = {
                    "file_id" : key,
                    "file_type" : "image",
                    "tag_species_count" : img_tag,
                    "species_tag" : list(img_tag.keys()),
                    "thumbnail_url": f"https://{thumbnail_destination_bucket}.s3.us-east-1.amazonaws.com/thumbnails/{key}" if img_tag != {} else "",
                    "full_url" : f"https://{annotated_img_destination_bucket}.s3.us-east-1.amazonaws.com/annotated_images/{key}",
                    "created_at": datetime.utcnow().isoformat() + "Z",
                    "email" : user_email
                }
                print("[DB ENTRY]", db_entry)
                try:
                    table.put_item(Item = db_entry)
                    print("[PUT SUCCESS] Image data was successfully put in DB!")
                except Exception as e:
                    print("[FAILED] exception: ", e)
                    return {
                        'statusCode':404,
                        'body':"Im cooked. DB Entry failed."
                    }
                try:
                    # Publish to SNS
                    for species_value in list(img_tag.keys()):
                        print("[PUBLISH THIS VALUE]]",species_value)
                        img_full_url = f"https://{annotated_img_destination_bucket}.s3.us-east-1.amazonaws.com/annotated_images/{key}"
                        sns.publish(
                            TopicArn=TOPIC_ARN,
                            Message= f"A new {species_value} image was uploaded! image_url: {img_full_url}",
                            Subject="BirdNet Update",
                            MessageAttributes={
                                "speciesSubscription": {
                                    "DataType": "String.Array",
                                    "StringValue": json.dumps(species_value)
                                }
                            }
                        )
                    print("PUBLISH SUCCESSFUL")
                except Exception as e:
                    print("PUBLISH FAILED: ", e)

                return {
                    'statusCode': 200,
                    'body': json.dumps(f"Image processed. Result:{img_tag}. Annotated image generated and saved to {annotated_img_destination_bucket}/{annotated_img_key}. Thumbnail generated and saved to {thumbnail_destination_bucket}/{annotated_img_key}."),
                    'file_tag': img_tag
                }
            else:
                print("[PUT UNSUCCESSFULL] Image data was NOT put in DB!")
                return {
                    'statusCode': 500,
                    'body': json.dumps('UUID not associated with email. Failed to save entry to DB but annotated image and thumbnail generated and saved.')
                }
        except:
            print("[PUT UNSUCCESSFULL] GET EMAIL FAILED")
            return {
                    'statusCode': 500,
                    'body': json.dumps('Failed to save entry to DB but annotated image and thumbnail generated and saved.')
                }

    except Exception as e:
        print(f"Error: {e}")
        return {
            'statusCode': 500,
            'body': json.dumps('Failed to generate annotated image.')
        }


def handle_video(video_bytes, annotated_video_destination_bucket, key, vid_source_bucket):
    try:
        # Create variable storing S3 URL
        url = f'https://{vid_source_bucket}.s3.us-east-1.amazonaws.com/{key}'

        # Generate annotated image, tag and thumbnail
        annotated_vid_bytes, video_tag = video_prediction(video_bytes, result_filename=None)

        # Ensure BytesIO is at the start
        annotated_vid_bytes.seek(0)

        # Create annotated image key
        annotated_vid_key = f"annotated_videos/{os.path.basename(key)}"
        # Upload annotated image to destination bucket
        s3_client.put_object(Bucket=annotated_video_destination_bucket, Key=annotated_vid_key, Body=annotated_vid_bytes, ContentType='video/mp4')

        # Store entry in DB
        try:
            print("KEY", key)
            user_uuid = key.split("_")[0]
            print("Key uuid extraction successful:", user_uuid)
            user_email = get_email_from_uuid(user_uuid)
            print("[USER EMAIL]", user_email)
            if isinstance(user_email, str):
                db_entry = {
                    "file_id" : key,
                    "file_type" : "video",
                    "tag_species_count" : video_tag,
                    "species_tag" : list(video_tag.keys()),
                    "thumbnail_url": "",
                    "full_url" : f"https://{annotated_video_destination_bucket}.s3.us-east-1.amazonaws.com/annotated_videos/{key}",
                    "created_at": datetime.utcnow().isoformat() + "Z",
                    "email" : user_email
                }
                print("[DB ENTRY]", db_entry)
                try:
                    table.put_item(Item = db_entry)
                    print("[PUT SUCCESS] Image data was successfully put in DB!")
                except Exception as e:
                    print("[FAILED] exception: ", e)
                    return {
                        'statusCode':404,
                        'body':"Im cooked. DB Entry failed."
                    }
                
                # Publish to SNS
                for species_value in list(video_tag.keys()):
                        print("[PUBLISH THIS VALUE]]",species_value)
                        video_full_url = f"https://{annotated_video_destination_bucket}.s3.us-east-1.amazonaws.com/annotated_videos/{key}"
                        sns.publish(
                            TopicArn=TOPIC_ARN,
                            Message= f"A new {species_value} video was uploaded! video_url: {video_full_url}",
                            Subject="BirdNet Update",
                            MessageAttributes={
                                "speciesSubscription": {
                                    "DataType": "String.Array",
                                    "StringValue": json.dumps(species_value)
                                }
                            }
                        )

                return {
                        'statusCode': 200,
                        'body': json.dumps(f"Video processed. Result:{video_tag}. Annotated video generated and saved to {annotated_video_destination_bucket}/{annotated_vid_key}."),
                        'file_tag': video_tag
                    }
            else:
                return {
                    'statusCode': 500,
                    'body': json.dumps('UUID not associated with email. Failed to save entry to DB but annotated video saved.')
                }
        except:
            return {
                    'statusCode': 500,
                    'body': json.dumps('Failed to save entry to DB but annotated video saved.')
                }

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

    # Get image dimensions
    h, w = img.shape[:2]

    # Calculate optimal thickness for boxes and text based on image resolution
    thickness = sv.calculate_optimal_line_thickness(resolution_wh=(w, h))
    text_scale = sv.calculate_optimal_text_scale(resolution_wh=(w, h))

    # Set up color palette for annotations
    color_palette = sv.ColorPalette.from_matplotlib('magma', 10)

    # Create box and label annotators
    box_annotator = sv.BoxAnnotator(thickness=thickness, color=color_palette)
    label_annotator = sv.LabelAnnotator(color=color_palette, text_scale=text_scale, 
                                        text_thickness=thickness, 
                                        text_position=sv.Position.TOP_LEFT)

    # Run the model on the image
    result = model(img)[0]
    json_result = {}

    # Convert YOLO result to Detections format
    detections = sv.Detections.from_ultralytics(result)

    # Filter detections based on confidence threshold and check if any exist
    if detections.class_id is not None:
        detections = detections[(detections.confidence > confidence)]

        # Create labels for the detected objects
        labels = [f"{class_dict[cls_id]} {conf*100:.2f}%" for cls_id, conf in 
                  zip(detections.class_id, detections.confidence)]
        
        # Count species
        counts = Counter(detections.class_id)
        for cls_id, count in counts.items():
            class_name = class_dict[cls_id]
            json_result[class_name.lower()] = count                

        # Annotate the image with boxes and labels
        box_annotator.annotate(img, detections=detections)
        label_annotator.annotate(img, detections=detections, labels=labels)

    # Encode image to bytes
    success, buffer = cv.imencode('.jpg', img)
    if not success:
        raise Exception("Could not encode annotated image.")

    # Generate thumbnail for associated image.
    try:
        thumbnail_bytes = generate_thumbnail(img)
    except Exception as e:
        print(f"Error: {e}")
        return {
            'statusCode': 500,
            'body': json.dumps('Failed to generate thumbnail. Thus, annotated image not saved either.')
        }
    
    # Return all data.
    return buffer.tobytes(), json_result, thumbnail_bytes


def lambda_handler(event, context):
    # Get bucket and file name from trigger
    source_bucket = event['Records'][0]['s3']['bucket']['name']
    key = event['Records'][0]['s3']['object']['key']

    image_check_pattern = r'(?i)\.(bmp|dib|jpe?g|jp2|png|pbm|pgm|ppm|sr|ras|tiff?|webp)$'
    video_check_pattern = r'(?i)\.(mp4|avi|mov|mkv|flv|wmv|webm|mpe?g|3gp|ogv|asf)$'

    try:
        # Download image from source bucket
        response = s3_client.get_object(Bucket=source_bucket, Key=key)
        file_bytes = response['Body'].read()

        if re.search(image_check_pattern, key):
            return handle_image( 
                image_bytes=file_bytes,
                annotated_img_destination_bucket=annotated_data_destination_bucket,
                thumbnail_destination_bucket = thumbnail_destination_bucket,
                key=key,
                img_source_bucket = source_bucket
            )
        elif re.search(video_check_pattern, key):
            return handle_video( 
                video_bytes=file_bytes,
                annotated_video_destination_bucket=annotated_data_destination_bucket,
                key=key,
                vid_source_bucket = source_bucket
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

        # Prepare to write output to a temporary file
        output_path = '/tmp/output.mp4'
        out = cv.VideoWriter(output_path, cv.VideoWriter_fourcc(*"mp4v"), fps, (w, h))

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

                labels = [
                    f"{class_dict[cls_id]} {conf*100:.2f}%"
                    for cls_id, conf in zip(detections.class_id, detections.confidence)
                ]
                box_annotator.annotate(frame, detections=detections)
                label_annotator.annotate(frame, detections=detections, labels=labels)

                counts = Counter(detections.class_id)
                for cls_id, count in counts.items():
                    class_name = class_dict[cls_id]
                    if class_name not in json_result or count > json_result[class_name]:
                        json_result[class_name.lower()] = count

            out.write(frame)

        # Finalize video writing
        cap.release()
        out.release()

        # Load the output video into memory buffer
        with open(output_path, 'rb') as f:
            out_buffer = BytesIO(f.read())
        out_buffer.seek(0)
        print("[LOG] Video processing complete!")
        return out_buffer, json_result

    except Exception as e:
        print(f"An error occurred in video prediction function: {e}")
        return None, {}