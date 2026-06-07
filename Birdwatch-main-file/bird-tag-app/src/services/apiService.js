// Enhanced apiService.js with automatic token refresh
import authService from './authService';

class ApiService {
    constructor() {
        this.baseURL = process.env.REACT_APP_API_BASE_URL || 'https://fu6b19bd54.execute-api.us-east-1.amazonaws.com/birdnet-application';
    }

    // Helper to get auth headers with valid token
    async getAuthHeaders(useIdToken = false) {
        try {
        // Try to get valid token (will refresh if needed)
        const token = useIdToken 
            ? await authService.getValidIdToken()
            : await authService.getValidAccessToken();
        
        console.log(`Using ${useIdToken ? 'ID' : 'Access'} token:`, token ? 'Present' : 'Missing');
        
        if (token) {
            const tokenInfo = authService.getTokenInfo(token);
            console.log('Token info:', tokenInfo);
        }

        return {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'Origin': window.location.origin,
            ...(token && { 'Authorization': `Bearer ${token}` })
        };
        } catch (error) {
        console.error('Error getting auth headers:', error);
        return {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'Origin': window.location.origin
        };
        }
    }

    async getUserEmail() {
        try {
            const email = await authService.getUserEmail();
            console.log('📧 Got user email:', email);
            return email;
        } catch (error) {
            console.error('❌ Failed to get user email:', error);
            return null;
        }
    }

    // Get presigned URL for file upload
    async getPresignedUrl(fileName, fileType) {
        try {
        console.log('=== ATTEMPTING PRESIGNED URL REQUEST ===');

        const email = await this.getUserEmail();
        if (!email) {
            throw new Error('User email not found. Please ensure you are logged in.');
        }
        
        // First try with Access Token
        console.log('Trying with Access Token...');
        let headers = await this.getAuthHeaders(false); // Access token
        let result = await this.makePresignedUrlRequest(fileName, fileType, email, headers, 'Access Token');
        
        if (result.success) {
            return result;
        }
        
        // If Access Token fails, try with ID Token
        console.log('Access Token failed, trying with ID Token...');
        headers = await this.getAuthHeaders(true); // ID token
        result = await this.makePresignedUrlRequest(fileName, fileType, email, headers, 'ID Token');
        
        return result;

        } catch (error) {
        console.error('Failed to get presigned URL:', error);
        return {
            success: false,
            error: error.message
        };
        }
    }

    // Helper method to make the actual request
    async makePresignedUrlRequest(fileName, fileType, email, headers, tokenType) {
        try {
        const requestBody = {
            key: fileName,
            type: fileType,
            email: email
        };
        
        console.log(`=== ${tokenType.toUpperCase()} REQUEST ===`);
        console.log('Headers:', headers);
        console.log('URL:', `${this.baseURL}/birdnet-generate-upload-presigned-url`);
        console.log('Body:', requestBody);
        
        const response = await fetch(`${this.baseURL}/birdnet-generate-upload-presigned-url`, {
            method: 'POST',
            headers,
            mode: 'cors',
            body: JSON.stringify(requestBody)
        });

        console.log(`${tokenType} Response status:`, response.status);
        console.log(`${tokenType} Response headers:`, Object.fromEntries(response.headers.entries()));

        if (response.ok) {
            const data = await response.json();
            console.log(`✅ ${tokenType} SUCCESS!`);
            
            return {
            success: true,
            url: data.url,
            bucket: data.bucket,
            key: fileName
            };
        } else {
            const errorText = await response.text();
            console.error(`❌ ${tokenType} failed:`, response.status, errorText);
            
            return {
            success: false,
            error: `${tokenType} failed: ${response.status} - ${errorText}`,
            status: response.status
            };
        }

        } catch (error) {
        console.error(`${tokenType} request error:`, error);
        return {
            success: false,
            error: `${tokenType} request failed: ${error.message}`
        };
        }
    }
// Corrected uploadFileToS3 method that matches your Lambda's presigned URL
async uploadFileToS3(presignedUrl, file, onProgress = null) {
  try {
    console.log('=== S3 UPLOAD (NO CONTENT-TYPE) ===');
    console.log('File:', file.name, 'Size:', file.size, 'Type:', file.type);
    console.log('Presigned URL (first 100 chars):', presignedUrl.substring(0, 100) + '...');
    
    const url = new URL(presignedUrl);
    console.log('URL Components:', {
        host: url.host,
        pathname: url.pathname,
        hasCredential: url.searchParams.has('X-Amz-Credential'),
        hasSignature: url.searchParams.has('X-Amz-Signature'),
        hasSecurityToken: url.searchParams.has('X-Amz-Security-Token'),
        algorithm: url.searchParams.get('X-Amz-Algorithm'),
        expires: url.searchParams.get('X-Amz-Expires')
    });
    if (onProgress) onProgress(0);

    const response = await fetch(presignedUrl, {
      method: 'PUT',
      headers: {
        'Content-Type': file.type
      },
      body: file
    });

    if (onProgress) onProgress(100);

    console.log('S3 Response status:', response.status);
    console.log('S3 Response statusText:', response.statusText);

    if (response.ok) {
      console.log('✅ S3 upload successful for:', file.name);
      return {
        success: true,
        message: 'File uploaded successfully to S3'
      };
    } else {
      let errorText = '';
      try {
        errorText = await response.text();
        console.error('❌ S3 Error Response:', errorText);
      } catch (e) {
        console.error('Could not read S3 error response');
      }

      return {
        success: false,
        error: `S3 upload failed: ${response.status} ${response.statusText} - ${errorText}`
      };
    }

  } catch (error) {
    console.error('❌ S3 upload error:', error);
    return {
      success: false,
      error: `S3 upload failed: ${error.message}`
    };
  }
}

    // Complete upload process: get presigned URL + upload file
    async uploadFile(file, onProgress = null) {
        try {
        // Step 1: Get presigned URL
        const presignedResult = await this.getPresignedUrl(file.name, file.type);

        console.log('Presigned URL result:', presignedResult);
        
        if (!presignedResult.success) {
            return presignedResult;
        }

        console.log('Got presigned URL for:', file.name);

        // Step 2: Upload file to S3
        const uploadResult = await this.uploadFileToS3(
            presignedResult.url, 
            file, 
            onProgress
        );

        if (uploadResult.success) {
            return {
            success: true,
            fileName: file.name,
            bucket: presignedResult.bucket,
            key: presignedResult.key,
            size: file.size,
            type: file.type,
            uploadTime: new Date().toISOString(),
            message: 'File uploaded successfully to S3'
            };
        }

        return uploadResult;

        } catch (error) {
        console.error('Upload process failed:', error);
        return {
            success: false,
            error: error.message
        };
        }
    }

    async generateUserUUID(email){
        try{

            console.log('=== GENERATING UUID FOR USER ===');
            console.log('Email:', email);
            const authHeaders = await this.getAuthHeaders(true);

            const requestBody = {
                email: email
            };

            console.log('Request body:', requestBody);
            console.log('Headers:', authHeaders);
            console.log('URL:', `${this.baseURL}/birdnet-generate-uuid`);
            
            const response = await fetch(`${this.baseURL}/birdnet-generate-uuid`, {
                method: 'POST',
                headers: authHeaders,
                mode: 'cors',
                body: JSON.stringify(requestBody)
            });

            console.log('UUID Generation Response status:', response.status);
            console.log('UUID Generation Response headers:', Object.fromEntries(response.headers.entries()));

            if (response.ok) {
                const data = await response.json();
                console.log('✅ UUID Generation SUCCESS!');
                console.log('Response data:', data);
                
                return {
                    success: true,
                    uuid: data.uuid,
                    message: data.message
                };
            } else {
                const errorText = await response.text();
                console.error('❌ UUID Generation failed:', response.status, errorText);
            
            // Handle specific error cases
            if (response.status === 409) {
                return {
                success: false,
                error: 'User UUID already exists',
                status: response.status
                };
            }
            
            return {
                success: false,
                error: `UUID generation failed: ${response.status} - ${errorText}`,
                status: response.status
            };
            }


        } catch (error) {
            console.error('UUID generation request error:', error);
            return {
                success: false,
                error: `UUID generation failed: ${error.message}`
            };

        }
    }

    // Validate file before upload
    validateFile(file) {
        const maxSize = 100 * 1024 * 1024; // 100MB
        
        // File size check
        if (file.size > maxSize) {
        return {
            valid: false,
            error: `File size ${(file.size / 1024 / 1024).toFixed(1)}MB exceeds 100MB limit`
        };
        }

        // File type check (matches your Lambda patterns)
        const imagePattern = /\.(bmp|dib|jpe?g|jp2|png|pbm|pgm|ppm|sr|ras|tiff?|webp)$/i;
        const videoPattern = /\.(mp4|avi|mov|mkv|flv|wmv|webm|mpe?g|3gp|ogv|asf)$/i;
        const audioPattern = /\.(mp3|wav|ogg|flac|amr|m4a|webm)$/i;

        const fileName = file.name.toLowerCase();
        
        if (!imagePattern.test(fileName) && !videoPattern.test(fileName) && !audioPattern.test(fileName)) {
        return {
            valid: false,
            error: 'Unsupported file type. Please upload images, videos, or audio files.'
        };
        }

        return { valid: true };
    }

    // Get file category (matches your Lambda logic)
    getFileCategory(fileName) {
        const imagePattern = /\.(bmp|dib|jpe?g|jp2|png|pbm|pgm|ppm|sr|ras|tiff?|webp)$/i;
        const videoPattern = /\.(mp4|avi|mov|mkv|flv|wmv|webm|mpe?g|3gp|ogv|asf)$/i;
        const audioPattern = /\.(mp3|wav|ogg|flac|amr|m4a|webm)$/i;

        const name = fileName.toLowerCase();
        
        if (imagePattern.test(name)) return 'image';
        if (videoPattern.test(name)) return 'video';
        if (audioPattern.test(name)) return 'audio';
        return 'unknown';
    }
}

export default new ApiService();