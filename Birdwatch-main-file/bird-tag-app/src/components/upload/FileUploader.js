// src/components/upload/FileUploader.js
import React, { useState, useCallback } from 'react';
import apiService from '../../services/apiService';

const FileUploader = () => {
  const [dragActive, setDragActive] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState({});
  const [uploadedFiles, setUploadedFiles] = useState([]);
  const [errors, setErrors] = useState([]);

  // Handle drag events
  const handleDrag = useCallback((e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  }, []);

  // Handle drop
  const handleDrop = useCallback((e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);

    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFiles(Array.from(e.dataTransfer.files));
    }
  }, []);

  // Handle file input change
  const handleFileInput = (e) => {
    if (e.target.files && e.target.files[0]) {
      handleFiles(Array.from(e.target.files));
    }
  };

  // Process uploaded files
  const handleFiles = async (files) => {
    setErrors([]);
    setUploading(true);

    // Validate files
    const validFiles = [];
    const validationErrors = [];

    for (const file of files) {
      const validation = apiService.validateFile(file);
      if (validation.valid) {
        validFiles.push(file);
      } else {
        validationErrors.push(`${file.name}: ${validation.error}`);
      }
    }

    if (validationErrors.length > 0) {
      setErrors(validationErrors);
    }

    if (validFiles.length === 0) {
      setUploading(false);
      return;
    }

    // Upload valid files
    try {
      for (const file of validFiles) {
        const fileId = `${file.name}_${Date.now()}`;
        
        // Initialize progress
        setUploadProgress(prev => ({
          ...prev,
          [fileId]: { fileName: file.name, progress: 0, status: 'uploading' }
        }));

        const result = await apiService.uploadFile(file, (progress) => {
          setUploadProgress(prev => ({
            ...prev,
            [fileId]: { fileName: file.name, progress, status: 'uploading' }
          }));
        });

        // Update progress based on result
        if (result.success) {
          setUploadProgress(prev => ({
            ...prev,
            [fileId]: { fileName: file.name, progress: 100, status: 'completed' }
          }));

          setUploadedFiles(prev => [...prev, {
            id: fileId,
            ...result,
            category: apiService.getFileCategory(file.name)
          }]);

          // Remove from progress after 3 seconds
          setTimeout(() => {
            setUploadProgress(prev => {
              const newProgress = { ...prev };
              delete newProgress[fileId];
              return newProgress;
            });
          }, 3000);

        } else {
          setUploadProgress(prev => ({
            ...prev,
            [fileId]: { fileName: file.name, progress: 0, status: 'failed' }
          }));

          setErrors(prev => [...prev, `${file.name}: ${result.error}`]);
        }
      }
    } catch (error) {
      setErrors(prev => [...prev, `Upload failed: ${error.message}`]);
    } finally {
      setUploading(false);
    }
  };

  const clearErrors = () => setErrors([]);

  const getFileIcon = (category) => {
    switch (category) {
      case 'image':
        return '🖼️';
      case 'video':
        return '🎥';
      case 'audio':
        return '🎵';
      default:
        return '📄';
    }
  };

  const uploadAreaStyle = {
    border: dragActive ? '2px dashed #4F46E5' : '2px dashed #D1D5DB',
    backgroundColor: dragActive ? '#EEF2FF' : '#F9FAFB',
    padding: '40px',
    textAlign: 'center',
    borderRadius: '8px',
    cursor: uploading ? 'not-allowed' : 'pointer',
    opacity: uploading ? 0.5 : 1,
    transition: 'all 0.2s'
  };

  const progressBarStyle = (progress, status) => ({
    width: '100%',
    height: '8px',
    backgroundColor: '#E5E7EB',
    borderRadius: '4px',
    overflow: 'hidden',
    marginTop: '8px'
  });

  const progressFillStyle = (progress, status) => ({
    height: '100%',
    width: `${progress}%`,
    backgroundColor: status === 'completed' ? '#10B981' : status === 'failed' ? '#EF4444' : '#3B82F6',
    transition: 'width 0.3s ease'
  });

  return (
    <div style={{ maxWidth: '800px', margin: '0 auto', padding: '20px' }}>
      <h2 style={{ fontSize: '24px', fontWeight: 'bold', marginBottom: '24px' }}>Upload Files</h2>
      
      {/* Upload Area */}
      <div
        style={uploadAreaStyle}
        onDragEnter={handleDrag}
        onDragLeave={handleDrag}
        onDragOver={handleDrag}
        onDrop={handleDrop}
        onClick={() => !uploading && document.getElementById('file-input').click()}
      >
        <input
          id="file-input"
          type="file"
          multiple
          accept=".jpg,.jpeg,.png,.bmp,.webp,.mp4,.avi,.mov,.mkv,.mp3,.wav,.ogg,.flac"
          onChange={handleFileInput}
          style={{ display: 'none' }}
          disabled={uploading}
        />
        
        <div style={{ fontSize: '48px', marginBottom: '16px' }}>
          {dragActive ? '📤' : '📁'}
        </div>
        
        <div>
          <p style={{ fontSize: '18px', fontWeight: '500', color: '#374151', marginBottom: '8px' }}>
            {dragActive ? 'Drop files here' : 'Drag & drop files here'}
          </p>
          <p style={{ fontSize: '14px', color: '#6B7280', marginBottom: '4px' }}>
            Or click to browse files
          </p>
          <p style={{ fontSize: '12px', color: '#9CA3AF' }}>
            Supports: Images, Videos, Audio (max 100MB each)
          </p>
        </div>
      </div>

      {/* Upload Progress */}
      {Object.keys(uploadProgress).length > 0 && (
        <div style={{ marginTop: '24px' }}>
          <h3 style={{ fontSize: '18px', fontWeight: '500', marginBottom: '16px' }}>Upload Progress</h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
            {Object.entries(uploadProgress).map(([fileId, { fileName, progress, status }]) => (
              <div key={fileId} style={{ 
                backgroundColor: 'white', 
                border: '1px solid #E5E7EB', 
                borderRadius: '8px', 
                padding: '16px',
                boxShadow: '0 1px 3px rgba(0, 0, 0, 0.1)'
              }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px' }}>
                  <span style={{ fontSize: '14px', fontWeight: '500', color: '#374151' }}>{fileName}</span>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <span style={{ fontSize: '14px', color: '#6B7280' }}>{progress}%</span>
                    {status === 'completed' && <span style={{ color: '#10B981' }}>✓</span>}
                    {status === 'failed' && <span style={{ color: '#EF4444' }}>✗</span>}
                  </div>
                </div>
                <div style={progressBarStyle(progress, status)}>
                  <div style={progressFillStyle(progress, status)} />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Error Messages */}
      {errors.length > 0 && (
        <div style={{ 
          marginTop: '24px', 
          backgroundColor: '#FEF2F2', 
          border: '1px solid #FECACA', 
          borderRadius: '8px', 
          padding: '16px' 
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
            <h4 style={{ fontWeight: '500', color: '#991B1B', marginBottom: '8px' }}>Upload Errors:</h4>
            <button 
              onClick={clearErrors}
              style={{ 
                color: '#DC2626', 
                background: 'none', 
                border: 'none', 
                fontSize: '20px', 
                cursor: 'pointer',
                padding: '0'
              }}
            >
              ×
            </button>
          </div>
          <ul style={{ fontSize: '14px', color: '#7F1D1D', margin: 0, paddingLeft: '20px' }}>
            {errors.map((error, index) => (
              <li key={index} style={{ marginBottom: '4px' }}>• {error}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Uploaded Files */}
      {uploadedFiles.length > 0 && (
        <div style={{ marginTop: '32px' }}>
          <h3 style={{ fontSize: '18px', fontWeight: '500', marginBottom: '16px' }}>
            Successfully Uploaded ({uploadedFiles.length})
          </h3>
          <div style={{ 
            display: 'grid', 
            gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', 
            gap: '16px' 
          }}>
            {uploadedFiles.map((file) => (
              <div key={file.id} style={{ 
                backgroundColor: '#F0FDF4', 
                border: '1px solid #BBF7D0', 
                borderRadius: '8px', 
                padding: '16px' 
              }}>
                <div style={{ display: 'flex', alignItems: 'flex-start' }}>
                  <div style={{ flex: 1 }}>
                    <div style={{ display: 'flex', alignItems: 'center', marginBottom: '8px' }}>
                      <span style={{ fontSize: '20px', marginRight: '8px' }}>{getFileIcon(file.category)}</span>
                      <h4 style={{ 
                        fontWeight: '500', 
                        color: '#166534', 
                        fontSize: '14px', 
                        margin: 0,
                        wordBreak: 'break-word'
                      }}>
                        {file.fileName}
                      </h4>
                    </div>
                    <div style={{ fontSize: '12px', color: '#15803D', lineHeight: '1.4' }}>
                      <p style={{ margin: '2px 0' }}>Size: {(file.size / 1024 / 1024).toFixed(2)} MB</p>
                      <p style={{ margin: '2px 0' }}>Bucket: {file.bucket}</p>
                      <p style={{ margin: '2px 0' }}>Category: {file.category}</p>
                      <p style={{ margin: '2px 0' }}>Uploaded: {new Date(file.uploadTime).toLocaleTimeString()}</p>
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Info Card */}
      <div style={{ 
        marginTop: '32px', 
        backgroundColor: '#EFF6FF', 
        border: '1px solid #BFDBFE', 
        borderRadius: '8px', 
        padding: '16px' 
      }}>
        <h4 style={{ fontWeight: '500', color: '#1E40AF', marginBottom: '8px' }}>How it works:</h4>
        <ol style={{ fontSize: '14px', color: '#1E3A8A', margin: 0, paddingLeft: '20px' }}>
          <li style={{ marginBottom: '4px' }}>Select or drag files to upload</li>
          <li style={{ marginBottom: '4px' }}>App requests presigned URL from your Lambda</li>
          <li style={{ marginBottom: '4px' }}>Files upload directly to S3 buckets</li>
          <li>S3 triggers process the uploaded files</li>
        </ol>
      </div>
    </div>
  );
};

export default FileUploader;